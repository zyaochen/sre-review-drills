# DRILL-06｜控制回路与运行时｜语言运行时、内核混部与优雅下线五题推演

> 语言运行时与操作系统内核评审中最危险的幻觉，是把容器配额、长连接复用与生命周期钩子当成互不渗透的物理硬墙。生产环境中绝大多数尾延迟毛刺、连环摘除雪崩与发布期 502，恰恰诞生在 JVM/Go 垃圾回收与 L7 健康检查、HTTP/2 多路复用与 TCP 字节流、cgroups 周期配额与多核线程、共享页缓存与混部 I/O、以及控制面异步传播与进程停机之间的缝隙里。

## 核心结论

本篇聚焦「控制回路与运行时」后半程的五道高频生产推演：JVM/Go GC 停顿触发 L7 探针连环摘除雪崩、HTTP/2 单连接多路复用队头阻塞与流槽位耗尽、cgroups v2 CPU 节流（CFS Quota）与 PSI 停顿飙升、在离线混部节点脏页墙与直接内存回收导致在线服务 OOM 驱逐，以及 Kubernetes 滚动发布优雅下线期间的 502 毛刺。这五道题浓缩出五条硬性评审红线：

- **健康检查宽容窗必须大于极端 GC 停顿，反雪崩门槛守住物理饱和底线**：2 秒探测加连续失败 2 次摘除会让 3.2 秒 Full GC STW 击穿 2.5 秒窗口，诱发剩余节点分配率攀升与连环雪崩。稳健方案须配齐 12 秒主动探针窗、65% Panic Threshold 与分代 ZGC 或 Go `GOMEMLIMIT`。
- **HTTP/2 多路复用只解应用层并发，不解 TCP 字节流队头阻塞**：单连承载 70 路流在千分之一丢包下有 80.03% 概率触发跨流重组停摆，并发需求胀至 130.8 路并造成每秒 471 请求积压。数据中心私网与专线用连接分片破局，跨洋弱网再升级 HTTP/3（QUIC）。
- **CFS CPU 节流藏在 100 毫秒切片里，1 分钟均值会彻底撒谎**：`limits.cpu = 2` 下 16 线程处理 300 ms 突发仅 12.5 ms 即烧干配额并冻结 87.5 ms，把任务放大 5.67 倍至 106.25 ms，而 1 分钟平均 CPU 仍显示 30%。须用 `cpu.max.burst` 或去硬限并对齐线程数，切忌盲目扩副本或缩周期。
- **Guaranteed QoS 拦不住共享页缓存与 NVMe 脏页刷盘跨容器传染**：离线 3,200 MiB/s 突写仅 21.30 秒即撞穿 51.2 GiB 脏页墙并留 43.69 秒刷盘尾债，叠加 Direct Reclaim 踢出在线热页引发 45 ms 主缺页与 OOM。混部前须锁死 `vm.dirty_bytes`、离线 `io.max` 与在线 `memory.low`。
- **优雅下线的本质是把控制面异步传播与进程停机强行串行化**：0.2 秒关端口撞上 4.5 秒 EndpointSlice 传播 P99 制造 4.3 秒黑洞，单次 60 Pod 发布即造 61,500 个 502（34.17 倍燃烧率）并腰斩 1,200 笔事务。配 10 s `preStop`、10 s 排空与 45 s 总宽限期，仅增 3.33 分钟即可归零。

| 题号 | 场景命题 | 核心物理与内核约束 | 区分 Staff 级的关键判据 | 对应 SRE 正传 |
|---|---|---|---|---|
| 演练 1 | JVM/Go GC 与探针雪崩 | STW 3.2 s > 2.5 s 探针窗、分配率反比放大、14/11 台底线 | 算清摘 7 台破安全线、摘 10 台达 106.7%，配 12 s 探针 + 65% Panic + ZGC | RT-01 / RT-02 / CTL-08 / RT-20 |
| 演练 2 | HTTP/2 队头阻塞与耗尽 | 1,610 包下 0.1% 丢包 80.03% 连坐、Mathis 上界、130.8 槽 | 拆透字节流连坐，算出 16 分片压至 9.58% 与 QUIC 35.86 ms 边界 | RT-09 / NET-03 / NET-04 / NET-16 |
| 演练 3 | CFS 节流与 PSI 飙升 | 16 线程 12.5 ms 烧光 200 ms、冻结 87.5 ms、放大 5.67x | 识破 30% 均值假象，否决 HPA 与缩 period，定量选 `cpu.max.burst` | SYS-11 / SYS-02 / RT-05 / PLT-11 |
| 演练 4 | 混部脏页墙与在线 OOM | +2,000 MiB/s 21.30 s 撞穿 51.2 GiB 墙、43.69 s 尾债 | 打穿 Guaranteed 幻觉，配 `dirty_bytes=2G` + `io.max=400M/s` + `memory.low` | SYS-03 / SYS-04 / SYS-15 / SYS-16 |
| 演练 5 | 滚动下线 502 竞态 | EndpointSlice P99 4.5 s vs 0.2 s 关端口、61,500 个 502 | 证 `preStop` 共享宽限期，算 10s + 10s + 45s 仅增 3.33 min | RT-17 / NET-15 / PLT-10 / PM-21 |

![运行时与内核五类评审失手都源于把隔离边界当成硬墙](assets/06-runtime-kernel-colocation/fig-01.svg)

---

## 演练 1 · JVM/Go GC 停顿与 L7 健康检查连环摘除雪崩：探针越快为何死得越快

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/06.py` 复算）：

- **拓扑与运行时基线**：核心订单定价服务运行 20 个 Java 21 Pod（8 vCPU、内存上限 22 GiB，G1GC `-Xms16g -Xmx16g`，新生代有效空间 $`Y = 6{,}144\text{ MiB}`$）。晚高峰总流量 $`Q_0 = 24{,}000\text{ RPS}`$（单 Pod $`1{,}200\text{ RPS}`$），单请求分配 $`a = 180\text{ KiB}`$（稳态 $`210.9\text{ MiB/s}`$）。单 Pod 80% 安全线 $`C_{\text{safe}} = 1{,}800\text{ RPS}`$，硬饱和上限 $`C_{\text{sat}} = 2{,}250\text{ RPS}`$。
- **L7 健康检查与 SLO**：Envoy 主动健康检查配为 `interval = 2s`、`timeout = 500ms`、`unhealthy_threshold = 2`，且将 Envoy 默认 50% 的 Panic Threshold 显式覆写关闭（`healthy_panic_threshold = 0%`）[[4]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking) [[5]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/panic_threshold)。可用性 SLO 99.99%，P99 $`\le 150\text{ ms}`$。
- **故障触发点**：大促聚合接口分配大量 Humongous 对象叠加并发标记滞后，致 4 个 Pod 同时晋升失败进入 $`T_{\text{stw}} = 3.2\text{ s}`$ Full GC [[1]](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-g1-garbage-collector1.html)。另需同步评估紧邻 Go 服务（活堆 2.4 GiB、上限 8 GiB、分配 320 MiB/s）的 `GOGC` 与 `GOMEMLIMIT` 配置。

![GC 停顿撞上严苛健康检查会把单实例抖动放大成连环摘除雪崩](assets/06-runtime-kernel-colocation/fig-02.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「20:12，定价服务健康实例在 90 秒内从 20 台阶梯状掉到 6 台，全站 503 冲至 70%。登录节点发现所有 Java 进程健在、零 OOMKilled、零重启，仅 Envoy 刷满 `upstream health check timeout`。你前 5 分钟如何快速证明是 GC 与探针共振而非网络故障？第一刀止血怎么做，绝不能做什么？」
- **常见卡点**：初级工程师常顺着「进程没死」去查 CNI 网络或重启 Envoy，甚至执行 `kubectl rollout restart` 重启被摘除 Pod。在雪崩锁死期重启 Java Pod 只会进一步削减存活数，且新 JVM 的类加载、JIT 编译与缓存冷启动会成倍吃光 CPU，彻底拖死恢复。
- **观测信号与第一动作**：
  1. 交叉核对三组信号：比对被摘除 Pod 的 `-Xlog:gc*,safepoint` 中 `Pause Full` 时间戳与 Envoy 摘除事件是否亚秒级吻合；观察存活 Pod 的 QPS、堆分配速率与 Young GC 间隔是否呈现阶梯状收缩；核查宿主机网卡丢包与 TCP 重传排除网络分区。
  2. 第一刀直斩正反馈环：立刻热更新 Envoy 上游集群配置，将 `panic_threshold` 调至 65%（健康实例低于 13 台时忽略摘除标记、把 24,000 RPS 强制重新均摊到全部 20 台）[[5]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/panic_threshold)，同步放宽探针至 `interval = 5s, timeout = 2s, threshold = 3`。流量均摊回 20 台后，单 Pod 分配速率立刻从雪崩态（10 台存活时即已达 421.9 MiB/s、6 台时被 503 限流锁死）跌回 210.9 MiB/s，集群在 15–30 秒内无需重启即可全员翻绿。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「研发担心 12 秒探针窗会拖慢真死机切换，财务又卡死了零增购预算。请现场算清：2.5 秒探针窗怎么把 4 台抖动变成全站锁死？Panic Threshold 的数学安全区间是多少？零增购前提下切分代 ZGC 扛不扛得住？相邻 Go 服务怎么配？」
- **方案对照**：
  - 连环摘除定量链条：旧探针连续失败 2 次仅需 2.5 s 宽容窗，单次 3.2 s Full GC STW 必然触发误摘除。首波摘 4 台剩 16 台，单台负载升至 1,500 RPS、分配率升至 263.7 MiB/s，YGC 周期由 29.13 s 缩至 23.30 s，短命对象过早晋升老年代触发次波 Full GC；摘至 7 台（剩 13 台）时单台达 1,846.2 RPS 击穿 1,800 安全线（分配率 324.5 MiB/s、YGC 缩至 18.93 s）；摘至 10 台时单台冲到 2,400 RPS，达 2,250 饱和上限的 106.67%，集群彻底锁死 [[7]](https://sre.google/sre-book/addressing-cascading-failures/)。真死机本就会返回内核 TCP `RST`，交由被动异常摘除毫秒级踢出，主动探针必须放宽至 12 s 保稳态 [[6]](https://aws.amazon.com/builders-library/implementing-health-checks/)。按物理上限反推：守住饱和线需 11 台（55.0%）、守住安全线需 14 台（70.0%），故 Panic Threshold 设 65% 最优。
  - 零增购切分代 ZGC 与 Go 内存边界：OpenJDK 21 分代 ZGC 将停顿压至亚毫秒级，扣除约 15% 并发 CPU 开销后单 Pod 安全线降至 1,530.0 RPS，20 台总安全容量仍有 30,600.0 RPS（最少仅需 16 台），零加机器即消除秒级 STW [[2]](https://openjdk.org/jeps/439)。相邻 Go 服务在默认 `GOGC=100` 下目标堆 4.8 GiB，每 7.68 s 触发一轮 GC；改为 `GOGC=200` 配合 `GOMEMLIMIT=6.4GiB`（留 1.6 GiB 防 OOM）后，新分配空间扩至 4.0 GiB，GC 周期拉长至 12.80 s，GC 频次降 40.0% 且突发流量不触 OOM [[3]](https://go.dev/doc/gc-guide)。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「未来半年业务持续发版，若新代码引入大对象分配或内存膨胀，如何在探针、发布与网关层建立长效防线？」
- **根治架构**：
  - 严格分层探针语义：`startupProbe` 护航冷启预热；`readinessProbe` 只测进程事件循环、严禁查库且宽容窗大于 P99.99 停顿的 3 倍；`livenessProbe` 容忍时长放宽至 30–60 秒以上，杜绝与就绪探针共振诱发群体杀重启 [[6]](https://aws.amazon.com/builders-library/implementing-health-checks/)。
  - 分配率与停顿入发布门禁：压测与金丝雀强制校验每请求分配字节数（涨幅超 15% 拦停）、ZGC Allocation Stall 与 Go Mark Assist 占比；网关控制面按峰值与饱和线自动校验 `panic_threshold` 落入 55%–70%，每季度用受控 `SIGSTOP` 冻结 25% 实例 4 秒演练防连环摘除。

### 信封背面算术

以下公式与 `spec/calc/06.py` 中 `drill_1_gc_probe_cascade()` 实跑结果逐位一致。

1. **探针宽容窗口判定**：

$$W_{\text{probe}} = (k_{\text{unhealthy}} - 1) \cdot T_{\text{interval}} + T_{\text{timeout}}$$

旧配置 $`W_{\text{bad}} = (2 - 1) \times 2.0 + 0.5 = 2.5\text{ s} < 3.2\text{ s}`$；改造后 $`W_{\text{safe}} = (3 - 1) \times 5.0 + 2.0 = 12.0\text{ s} \gg 3.2\text{ s}`$。

2. **连环摘除下的分配速率与 YGC 周期恶化**：

$$q(k) = \frac{Q_0}{N - k}, \qquad R_{\text{alloc}}(k) = \frac{q(k) \cdot a}{1024}\;(\text{MiB/s}), \qquad T_{\text{ygc}}(k) = \frac{Y}{R_{\text{alloc}}(k)}$$

- $`k = 0`$（20 台）：$`q = 1{,}200.0\text{ RPS}`$，$`R_{\text{alloc}} = 210.9\text{ MiB/s}`$，$`T_{\text{ygc}} = 29.13\text{ s}`$（安全线 $`66.67\%`$）。
- $`k = 4`$（16 台）：$`q = 1{,}500.0\text{ RPS}`$，$`R_{\text{alloc}} = 263.7\text{ MiB/s}`$，$`T_{\text{ygc}} = 23.30\text{ s}`$（安全线 $`83.33\%`$）。
- $`k = 7`$（13 台）：$`q = 1{,}846.2\text{ RPS}`$（破安全线 $`102.56\%`$），$`R_{\text{alloc}} = 324.5\text{ MiB/s}`$，$`T_{\text{ygc}} = 18.93\text{ s}`$。
- $`k = 10`$（10 台）：$`q = 2{,}400.0\text{ RPS}`$（破饱和线 $`106.67\%`$），$`R_{\text{alloc}} = 421.9\text{ MiB/s}`$，$`T_{\text{ygc}} = 14.56\text{ s}`$。

3. **Panic 门槛、分代 ZGC 与 Go 周期算术**：

$$N_{\min,\text{sat}} = \left\lceil \frac{24{,}000}{2{,}250} \right\rceil = 11\;(55.0\%), \qquad N_{\min,\text{safe}} = \left\lceil \frac{24{,}000}{1{,}800} \right\rceil = 14\;(70.0\%)$$

分代 ZGC：$`C_{\text{zgc}} = 1{,}800 \times 0.85 = 1{,}530.0\text{ RPS}`$，20 台总容量 $`30{,}600.0\text{ RPS}`$（最低需 16 台）。Go 服务：

$$T_{\text{gc,100}} = \frac{2.4 \times 1024}{320} = 7.68\text{ s}, \qquad T_{\text{gc,limit}} = \frac{(6.4 - 2.4) \times 1024}{320} = 12.80\text{ s}\;(\text{频次降 } 40.0\%)$$

```text
# spec/calc/06.py --json -> drill_1 复算输出
probe_window: bad=2.5s (< STW 3.2s) vs safe=12.0s
k=0  (20 alive): 1,200.0 RPS, alloc=210.9 MiB/s, YGC=29.13s (66.67% safe / 53.33% sat)
k=4  (16 alive): 1,500.0 RPS, alloc=263.7 MiB/s, YGC=23.30s (83.33% safe / 66.67% sat)
k=7  (13 alive): 1,846.2 RPS, alloc=324.5 MiB/s, YGC=18.93s (102.56% safe / 82.05% sat)
k=10 (10 alive): 2,400.0 RPS, alloc=421.9 MiB/s, YGC=14.56s (133.33% safe / 106.67% sat -> collapse)
panic_threshold: min_sat=11 (55.0%), min_safe=14 (70.0%) -> recommend 65%
ZGC: 1,530.0 RPS/pod, total=30,600.0 RPS (min 16 pods, zero extra machines)
Go: GOGC=100 -> 7.68s vs GOGC=200 + GOMEMLIMIT=6.4GiB -> 12.80s (-40.0% GC frequency)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 故障机理定界 | 核对 GC 日志与 Envoy 日志，定位是 Full GC STW 而非网络故障。 | 阐明摘除放大剩余节点分配率的正反馈，算出 2.5 s 探针窗短于 3.2 s 停顿。 | 手算摘 4/7/10 台对应的分配率与 YGC 收缩，精准钉出 13 台安全线与 10 台 106.7% 死锁点。 |
| 止血与参数护栏 | 建议放宽探针超时并阻止盲目重启 Pod。 | 区分 `livenessProbe` 与 `readinessProbe`，提出启用 Envoy Panic Threshold。 | 反推 55%–70% 区间（取 65%），先靠 Panic 回散稳态，用被动连接错误解决真死机快切。 |
| 运行时长期治本 | 建议优化大对象分配或升级低停顿垃圾回收器。 | 核算分代 ZGC 15% CPU 代价下 20 台总容量 30,600 RPS 仍充裕，实现零增购根治。 | 贯通 JVM 与 Go 模型，用 `GOGC=200` + `GOMEMLIMIT=6.4GiB` 降频 40% 并建分配率门禁。 |

### 致命反模式

- **反模式 1：把主动健康检查当毫秒级探测器不断收紧超时**。主动探针用于识别持久故障；压到 2.5 秒只会把偶发 GC 停顿或页回收抖动放大成批量误摘除 [[6]](https://aws.amazon.com/builders-library/implementing-health-checks/)。真死机靠内核 TCP `RST` 与被动摘除亚秒级避开。
- **反模式 2：`livenessProbe` 与 `readinessProbe` 共用短超时与深依赖路径**。集群波峰抖动时 Kubelet 会批量 `SIGKILL` 存活 Pod，叠加 JVM 冷启与 JIT 预热暴击 CPU，把 30 秒抖动拖成半小时连环震荡。
- **反模式 3：Go 容器单方面调高 `GOGC` 却不配 `GOMEMLIMIT`**。突发流量或在途对象翻倍时堆内存毫无刹车地撞穿 `memory.max` 触发 OOM Killer 强杀 [[3]](https://go.dev/doc/gc-guide)。

### 回归 SRE 正传

- [RT-01｜JVM 内存模型与 GC 停顿 SRE：G1、ZGC、堆外内存与容器限额对齐](https://zyaochen.github.io/sre-runtime/01-jvm-memory-gc-sre/)：详述 G1 Humongous 晋升失败与分代 ZGC 预算核对。
- [RT-02｜Go 运行时内存、GC 与 GMP 调度：GOGC、GOMEMLIMIT、大对象与调度器卡顿](https://zyaochen.github.io/sre-runtime/02-go-runtime-gc-scheduler/)：拆解 Pacer、Mark Assist 与 `GOMEMLIMIT` 调优边界。
- [CTL-08｜熔断与异常摘除的动态行为：半开探测、恢复振荡、摘除上限与负载均衡联动](https://zyaochen.github.io/sre-control/08-circuit-breaker-outlier/) 与 [RT-20｜进程级自保、局部降级与安全重启策略](https://zyaochen.github.io/sre-runtime/20-service-degradation-self-healing/)：对照 Panic Threshold 选型与防共振策略。

---

## 演练 2 · HTTP/2 单连接多路复用队头阻塞与连接池耗尽：70 路并发为何在千分之一丢包下锁死

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/06.py` 复算）：

- **拓扑与协议基线**：Region-A 聚合网关（Go gRPC / HTTP/2 客户端）通过跨城专线调用 Region-B 商品详情集群（L4 VIP 后挂 30 台实例）。单网关实例晚高峰发出 $`Q_{\text{cli}} = 2{,}000\text{ RPS}`$，每响应体均值 $`32\text{ KiB}`$（按 1,460 B MSS 切为 $`23`$ 个 TCP 分段），跨城 $`\text{RTT} = 20\text{ ms}`$，后端处理时间 $`S = 15\text{ ms}`$，正常端到端平均延迟 $`L_0 = 35.0\text{ ms}`$。
- **连接池与流上限**：研发为节省端口与握手开销，对 VIP 仅建 $`M = 1`$ 条长连接，服务端依 RFC 9113 通告 `SETTINGS_MAX_CONCURRENT_STREAMS = 100` [[8]](https://datatracker.ietf.org/doc/html/rfc9113)，客户端等待流槽位超时 $`T_{\text{wait}} = 500\text{ ms}`$。静态评审按 $`2{,}000 \times 0.035 = 70 < 100`$ 放行。
- **异常现象**：跨城汇聚光模块轻微劣化，出现仅 $`p = 0.1\%`$（偶发尖峰 $`0.5\%`$）随机丢包。下游 30 台商品节点 CPU 反而跌至 15% 以下、P99 稳在 18 ms 且零 5xx，但上游网关却爆发大面积 `RESOURCE_EXHAUSTED`（等流槽位超时 500 ms）与吞吐暴跌。

![HTTP/2 单连接多路复用在微小丢包下会因 TCP 队头阻塞耗尽并发槽](assets/06-runtime-kernel-colocation/fig-03.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「上游失败率飙到 24%，商品团队甩出 15% CPU 与零错误的后端截图，研发要发紧急热更把 `MAX_CONCURRENT_STREAMS` 调到 1,000。前 5 分钟查哪三组跨层指标定界？能不能放行该热更？」
- **常见卡点**：把客户端槽位枯竭误判为并发上限配小。在底层仍仅用 1 条 TCP 的前提下，调大流上限只是拆掉入口背压阀，让更多请求挤进同一条被重传卡死的字节流里，令连坐概率逼近 100% 并撑爆上游内存。
- **观测信号与第一动作**：
  1. 抓三组证据：用 `ss -tin dst <vip>` 确认 `ESTAB` 连接确实仅 1 条并读取 `retrans`、`lost`、`cwnd` 与乱序缓冲指标；核查下游 30 台商品 Pod 的 QPS 分布确认 L4 粘滞倾斜；核对客户端 `active_streams` 是否钉死 100 且 `stream_acquire_wait_ms` 顶穿 500 ms。
  2. 果断拦截调大流上限，立刻热更客户端将连接分片数从 $`M = 1`$ 扩至 $`M = 16`$（或切客户端直连服务发现），并在两端宿主机开启 TCP BBR 拥塞控制。分片后每连周期发包从 1,610 降至 100.6，连坐概率由 80.03% 跌至 9.58%，总槽位扩至 1,600，10 秒内止血。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「劣化光模块明早才能换，今晚仍有 $`0.1\%`$ 随机丢包（尖峰 $`0.5\%`$）。请现场算透：为什么千分之一丢包就能打死单连？今晚该留在 16 连接分片还是加急切 HTTP/3（QUIC）？」
- **方案对照**：
  - 单连两重物理天花板：一是拥塞窗口上限——CUBIC/Reno 参考 Mathis 上界在 20 ms RTT 与仅 $`0.05\%`$ 丢包时单连上限即跌至 31.86 Mbps（仅 121.5 RPS），$`0.5\%`$ 时跌穿至 10.08 Mbps，远低于 2,000 RPS 所需的 524.29 Mbps；二是 BBR 也绕不开的 TCP 字节流队头阻塞（HOL）——70 路并发流共享单一字节流，35 ms 周期内发送 1,610 个包，$`0.1\%`$ 丢包下整管线至少撞包 1 次的概率高达 80.03%。任一包丢失都会把已抵达的其余 69 路流锁死在内核有序接收缓冲中干等重传（90% 走 1 RTT=20 ms 快速重传、10% 撞 200 ms RTO，期望停顿 38.0 ms），有效延迟飙至 65.41 ms。按 Little 定律瞬时需 130.82 路槽位，顶穿 100 上限，吞吐封死在 1,528.8 RPS，每秒积压 471.2 请求。
  - 16 连接分片 vs HTTP/3（QUIC）：分片至 16 条连接后，单连扛 125 RPS、连坐概率压至 9.58%、延迟收敛至 38.64 ms（每连仅占 4.83 槽），16 条 CUBIC 聚合 Mathis 亦达 509.81 Mbps，10 分钟无痛落地。升级 RFC 9000 QUIC 依托流级独立重传彻底消除跨流连坐，单请求仅受自身 23 个包影响（概率 2.27%），延迟可再压至 35.86 ms [[9]](https://datatracker.ietf.org/doc/html/rfc9000)；但跨城私网专线强切 QUIC 需改造框架、承受缺乏硬件卸载导致的 2–3 倍 UDP CPU 增耗并冒中间防火墙限速风险。最优策略为「数据中心私网与专线用 HTTP/2 分片 + BBR，公网弱网与跨洋高 RTT 入口再上 HTTP/3」。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「下月大促商品集群从 30 台扩到 60 台，若仍走 L4 VIP 维持 16 条长连接，会发生什么隐患？如何制定平台级连接生命周期规范？」
- **根治架构**：
  - 破除 L4 长连接扩容粘滞：L4 仅在建连时选路，扩容出的 30 台新 Pod 一滴流量分不到、老节点直接过载。首选客户端服务发现或 L7 Sidecar 按请求级 P2C 负载均衡；若必须过 L4，服务端强制配置带 ±15% 随机抖动的 `MAX_CONNECTION_AGE`（如 300 s）发 `GOAWAY` 驱动平滑重建 [[8]](https://datatracker.ietf.org/doc/html/rfc9113) [[10]](https://grpc.io/docs/guides/keepalive/)。
  - 连接分片与传输遥测标准：统一 RPC 框架强制单连稳态流占比低于上限 30%，跨城链路默认至少 8–16 分片配 BBR，客户端暴露 `active_streams_ratio` 与底层 Socket 重传率指标，彻底分离传输层卡顿与下游慢。

### 信封背面算术

以下公式与 `spec/calc/06.py` 中 `drill_2_http2_hol_sharding()` 实跑结果逐位一致。

1. **稳态并发、带宽与发包率**：

$$L_0 = 20 + 15 = 35.0\text{ ms}, \qquad N_0 = 2{,}000 \times 0.035 = 70.0 < 100$$

$$B_{\text{req}} = \frac{2{,}000 \times 32 \times 1024 \times 8}{10^6} = 524.29\text{ Mbps}, \qquad K_{\text{pkt}} = \left\lceil \frac{32{,}768}{1{,}460} \right\rceil = 23\text{ pkt/req}$$

单连接发包速率 $`2{,}000 \times 23 = 46{,}000\text{ pkt/s}`$。

2. **Mathis 单连接 TCP 上界参考**：

$$T_{\text{Mathis}} = \frac{1.22 \cdot \text{MSS} \cdot 8}{\text{RTT} \cdot \sqrt{p}}$$

$`p = 0.5\%`$ 时仅 $`10.08\text{ Mbps}`$；$`p = 0.05\%`$ 时仅 $`31.86\text{ Mbps}`$（$`121.5\text{ RPS}`$）。

3. **温和丢包（$`p = 0.1\%`$）下的 TCP 队头阻塞与槽位击穿**：

期望重组停顿 $`E[D_{\text{hol}}] = 0.90 \times 20 + 0.10 \times 200 = 38.0\text{ ms}`$。单连周期包数 $`K_{\text{conn}} = 70 \times 23 = 1{,}610`$：

$$P_{\text{stall,1}} = 1 - (1 - 0.001)^{1610} = 80.03\%, \qquad L_{\text{hol,1}} = 35.0 + 0.8003 \times 38.0 = 65.41\text{ ms}$$

$$N_{\text{req,1}} = 2{,}000 \times 0.06541 = 130.82 > 100, \qquad C_{\text{cap,1}} = \frac{100}{0.06541} = 1{,}528.8\text{ RPS}\;(\text{积压 } 471.2/\text{s})$$

4. **16 连接分片池与 HTTP/3（QUIC）对照**：

每连 $`125\text{ RPS}`$、每周期 $`100.625`$ 包：

$$P_{\text{stall,16}} = 1 - (1 - 0.001)^{100.625} = 9.58\%, \qquad L_{\text{hol,16}} = 35.0 + 0.0958 \times 38.0 = 38.64\text{ ms}$$

每连仅占 $`4.83`$ 槽（总槽位 1,600），16 条 Mathis 合计 $`509.81\text{ Mbps}`$。对比 QUIC（单请求仅 23 包）：

$$P_{\text{loss,quic}} = 1 - (1 - 0.001)^{23} = 2.27\%, \qquad L_{\text{quic}} = 35.0 + 0.0227 \times 38.0 = 35.86\text{ ms}$$

```text
# spec/calc/06.py --json -> drill_2 复算输出
normal: L0=35.0ms, 70.0 streams (<100), BW=524.29 Mbps, 46,000 pkt/s
Mathis ceiling: p=0.5% -> 10.08 Mbps; p=0.05% -> 31.86 Mbps (121.5 RPS)
mild loss p=0.1% (E[stall]=38.0ms):
  1 conn  (1610 pkt/cycle): P_stall=80.03%, L=65.41ms, need 130.82>100, cap=1,528.8 RPS (+471.2/s backlog)
  16 conn (100.6 pkt/cycle): P_stall=9.58%, L=38.64ms, need 4.83/conn (1,600 total slots), 16xMathis=509.81 Mbps
  HTTP/3 QUIC (23 pkt/req): P_loss=2.27%, L=35.86ms (zero cross-stream HOL)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 跨层根因定界 | 指出单条 HTTP/2 连接在丢包下会产生 TCP HOL，解释上下游监控背离。 | 区分应用层多路复用与传输层单字节流，用 `ss -tin` 与重传指标定界并指出 L4 粘滞。 | 算出 1,610 包下 80.03% 连坐率，联立 Mathis 与 Little 定律推导出 130.8 槽击穿与 471/s 积压。 |
| 止血与协议权衡 | 拦住调大 `MAX_CONCURRENT_STREAMS`，提出增加并行连接数。 | 定量算清 16 连接分片收益，给出分片 + BBR 十分钟止血方案。 | 精准权衡私网专线 HTTP/2 分片（38.64 ms）与跨洋弱网 QUIC（35.86 ms、高 CPU/防火墙代价）边界。 |
| 长效连接治理 | 建议配 Keepalive 与定期重连避免倾斜。 | 明确用带抖动的 `MAX_CONNECTION_AGE` + `GOAWAY` 破除 L4 扩容粘滞。 | 固化单连稳态流占比 < 30%、L7/服务发现优先与 Socket 重传遥测为框架默认规范。 |

### 致命反模式

- **反模式 1：迷信单连接并把 `SETTINGS_MAX_CONCURRENT_STREAMS` 暴力拉到 1,000**。单连包速率越高，同一 RTT 内撞包连坐概率越逼近 100%，拉高流上限只是拆掉客户端背压阀、诱发内存暴涨与雪崩。
- **反模式 2：L4 VIP 后跑 HTTP/2 或 gRPC 长连接却不设 `MAX_CONNECTION_AGE`**。L4 仅在建连时哈希选路，扩容出的新副本零流量空转，老副本直接打爆 [[10]](https://grpc.io/docs/guides/keepalive/)。
- **反模式 3：在同机房短 RTT 零丢包链路盲目全量切 HTTP/3（QUIC）**。同机房私网 RTT 低于 0.5 ms，TCP 借助网卡 TSO/GRO 卸载吞吐极高；强上用户态 QUIC 既让 CPU 翻倍又易触发网络设备 UDP 限速。

### 回归 SRE 正传

- [RT-09｜HTTP/1.1、HTTP/2 与 gRPC 客户端运维：长连接失衡、多路复用队头阻塞与保活断流](https://zyaochen.github.io/sre-runtime/09-http-grpc-client-pooling/)：详解连接池分片算术、流控与 Keepalive 陷阱。
- [NET-03｜TCP 传输与拥塞控制：握手挥手、BDP、重传、CUBIC 与 BBR](https://zyaochen.github.io/sre-network/03-tcp-congestion/) 与 [NET-04｜UDP、QUIC 与应用层握手：DNS 全链路、TLS 1.3 与 HTTP/3](https://zyaochen.github.io/sre-network/04-udp-quic-dns-tls/)：对照 Mathis 上界与 QUIC 消除 HOL 细节。
- [NET-16｜南北网关与东西网格：Gateway API、Envoy、Sidecar 与 Ambient Mesh](https://zyaochen.github.io/sre-network/16-gateway-service-mesh/)：落地 L7 请求级负载均衡破除长连粘滞。

---

## 演练 3 · cgroups v2 CPU 节流与 PSI 飙升：平均利用率 30% 为何频繁冻结 87.5 毫秒

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/06.py` 复算）：

- **拓扑与容器配额**：实时风控规则引擎在 64 vCPU 宿主机集群运行 10 个 Pod，配置 `requests.cpu = 2`、`limits.cpu = 2`，在 Linux 5.15+ cgroups v2 中映射为 `cpu.max = 200000 100000`（周期 $`P = 100\text{ ms}`$、每期配额 $`Q = 200\text{ ms}`$）[[11]](https://docs.kernel.org/admin-guide/cgroup-v2.html) [[15]](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)。
- **负载微突发与线程失配**：端到端 P99 SLO 为 $`\le 80\text{ ms}`$。每秒仅约 2 次规则树并行评估微突发（常规累计计算量 300 ms CPU，极端交易 450 ms），1 分钟均值仅 0.60 核（Prometheus CPU 利用率停在 $`30.0\%`$）。但应用未对齐 2 核配额，按 64 核宿主机默认开了 $`W = 16`$ 个并行计算线程。
- **异常表现与争议**：业务 P99 频繁冲至 106 ms 至 203 ms，`/sys/fs/cgroup/cpu.stat` 中 `nr_throttled / nr_periods` 高达 42%，`/sys/fs/cgroup/cpu.pressure` 的 PSI `some avg10` 冲到 28% [[13]](https://docs.kernel.org/accounting/psi.html)。业务方要求 HPA 将副本从 10 个翻倍到 20 个，另有人建议把 CFS 周期缩到 20 ms。

![CPU 节流飙升时应先拆解突发配额周期与 PSI 阻塞而非盲目扩容副本](assets/06-runtime-kernel-colocation/fig-04.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「平均 CPU 才 30%，业务方急着批 HPA 翻倍副本或把 CFS 周期缩到 20 ms。前 5 分钟看哪三个内核计数器定界？为何这两个动作必须立刻拦下？」
- **常见卡点**：只看 1 分钟平均 CPU 曲线无法看见 100 ms 尺度的配额冻结；听过「缩 period 治节流」却不算单次突发总计算量，反把跨周期大突发改得更慢。
- **观测信号与第一动作**：
  1. 锁定三组内核指标：读 `cpu.stat` 的 `nr_throttled`、`nr_periods` 与 `throttled_usec` 算出节流比例与冻结时长；读 `cpu.pressure` 的 PSI `some`/`full` 确认就绪线程卡 CPU 而非 I/O 阻塞 [[13]](https://docs.kernel.org/accounting/psi.html)；核查容器内活跃线程数确认 16 线程挤在 2 核配额里。
  2. 第一刀拦截 HPA 扩副本与缩周期：单请求落到任意 2 核 Pod 仍会 12.5 ms 烧干 200 ms 配额并冻结 87.5 ms，翻倍副本纯烧预算且 P99 纹丝不动。立刻开启 cgroups v2 `cpu.max.burst = 200000`（或宿主机峰值低于 70% 时临时去掉 `limits.cpu` 留 `requests` 映射 `cpu.weight`）[[12]](https://docs.kernel.org/scheduler/sched-bwc.html)，同时收敛多余线程。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「安全团队反对去掉 `limits.cpu` 防风控脚本死循环拖垮同机账务服务。请对 300 ms 突发任务现场对比默认 100 ms、缩 `period` 至 20 ms、仅缩线程至 4 个、以及启 `cpu.max.burst = 200ms` 四种方案的墙钟耗时。」
- **方案对照**：
  - 默认配置（`100ms / 200ms / 16T`）：16 线程 12.5 ms 烧光 200 ms，冻结 87.5 ms，次期 6.25 ms 跑完剩余 100 ms，墙钟达 106.25 ms（纯计算 18.75 ms，放大 5.67 倍）；450 ms 交易跨 3 期冻结 2 次达 203.12 ms（放大 7.22 倍）。
  - 方案 B（缩周期至 `20ms / 40ms`）：单期 2.5 ms 烧光、冻结 17.5 ms，但 300 ms 需跨 8 个周期挨 7 次冻结，总耗时反恶化至 141.25 ms（放大 7.53 倍）。
  - 方案 C（仅缩线程至 4 个、无 burst）：首期 50 ms 烧光、冻结 50 ms，次期 25 ms 完成，总耗时仍达 125.00 ms，照样击穿 80 ms SLO。
  - 方案 A（保留 2 核硬顶 + `cpu.max.burst = 200ms`）：空闲期（70% 闲置）攒满 200 ms 突发桶，单期可用额度达 400 ms，300 ms 突发 18.75 ms 一次跑完零冻结（P99 降 82.35%）[[12]](https://docs.kernel.org/scheduler/sched-bwc.html)；若脚本死循环，200 ms 信用 12.5 ms 耗尽后立刻回归 2 核硬顶，安全与性能兼得。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「集群混存旧内核节点且业务 SLA 分级，如何搭建全平台 CPU 配额与运行时对齐治理体系？」
- **根治架构**：
  - 按信任域三层治理：可信延迟敏感池（宿主机峰值 < 70%）取消硬 `limits.cpu`，靠 `requests` 映射 `cpu.weight` 保底公平；多租户沙箱池升级 Linux 5.15+ 统一注入 `cpu.max.burst = quota`；极敏核心网关启用 CPU Manager `static` 静态绑核独占物理核 [[15]](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)。
  - Webhook 自动核数对齐与看板升级：去掉硬限后运行时会默认读取宿主机 64 核并狂开线程，须通过准入 Webhook 按 `requests.cpu` 合理上限自动注入 `GOMAXPROCS` 与 `-XX:ActiveProcessorCount`；首屏看板将 `nr_throttled` 占比（> 5% 预警）与 PSI `cpu some` 置顶。

### 信封背面算术

以下公式与 `spec/calc/06.py` 中 `drill_3_cgroup_cpu_throttling()` 实跑结果逐位一致。

1. **多线程烧干与强制冻结**：

$$T_{\text{burn}} = \frac{200}{16} = 12.50\text{ ms}, \qquad T_{\text{freeze}} = 100 - 12.50 = 87.50\text{ ms}$$

2. **跨周期突发墙钟放大与均值遮蔽**：

- 300 ms 突发（纯计算 $`18.75\text{ ms}`$）：$`T_{\text{wall,300}} = 100 + 100 / 16 = 106.25\text{ ms}`$（放大 $`5.67\times`$）。
- 450 ms 突发（纯计算 $`28.12\text{ ms}`$）：$`T_{\text{wall,450}} = 200 + 50 / 16 = 203.12\text{ ms}`$（放大 $`7.22\times`$）。
- 每秒 2 次 300 ms 突发均值：$`(2 \times 0.30) / 2.0 = 30.0\%`$。

3. **三种改造方案定量对比（300 ms 突发）**：

- `cpu.max.burst = 200ms`（可用 $`400\text{ ms}`$）：$`T_{\text{burst}} = 300 / 16 = 18.75\text{ ms}`$（降 $`82.35\%`$）。
- `period = 20ms, quota = 40ms`（8 周期、7 冻结）：$`T_{\text{short}} = 7 \times 20 + 20 / 16 = 141.25\text{ ms}`$（放大 $`7.53\times`$，劣化）。
- 仅缩 4 线程（无 burst）：$`T_{\text{4t}} = 100 + 100 / 4 = 125.00\text{ ms}`$。

```text
# spec/calc/06.py --json -> drill_3 复算输出
default (P=100ms, Q=200ms, 16T): burn=12.50ms, freeze=87.50ms, 1m avg util=30.0%
  300ms burst: pure=18.75ms -> wall=106.25ms (2 periods, 1 freeze, 5.67x)
  450ms burst: pure=28.12ms -> wall=203.12ms (3 periods, 2 freezes, 7.22x)
Mitigation A (cpu.max.burst=200ms): 300ms -> 18.75ms (0 freezes, -82.35%)
Mitigation B (period=20ms, Q=40ms): burn=2.50ms, freeze=17.50ms -> 300ms takes 141.25ms (8 periods, 7.53x, WORSE)
Mitigation C (4 threads, no burst): burn=50.00ms, freeze=50.00ms -> 300ms takes 125.00ms
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 现象定界观测 | 指出 1 分钟均值遮蔽突发节流，查 `cpu.stat` 节流计数。 | 联立 `nr_throttled` 与 PSI `cpu some` 定界并当场否决无效 HPA 扩容。 | 手算 16 线程 12.5 ms 烧干、87.5 ms 冻结与 5.67 倍放大的完整时序。 |
| 内核调参取舍 | 知道可放宽或移除 `limits.cpu` 并顾及多租户边界。 | 定量证伪缩 `period` 至 20 ms 更优（反慢至 141.25 ms），引入 `cpu.max.burst`。 | 算出 `burst=200ms` 压回 18.75 ms（-82.35%）兼顾死循环硬顶，并预警去硬限后 64 核线程失控。 |
| 平台级治理 | 建议对齐运行时线程数并配节流告警。 | 设计三类分层 CPU 隔离策略（去硬限权重、burst 硬顶、静态绑核）。 | 建立 Webhook 自动核数注入 + 内核基线升级 + PSI 进主看板与门禁。 |

### 致命反模式

- **反模式 1：见 CPU 节流与 P99 飙升就盲目 HPA 横向翻倍副本**。扩副本不改变单个 Pod 200 ms 配额墙，单次 300 ms 微突发照样在 12.5 ms 后撞墙冻结 87.5 ms，纯烧成倍算力预算。
- **反模式 2：全局把 `cpuCFSQuotaPeriod` 从 100 ms 一刀切缩到 20 ms**。单期配额同步缩至 40 ms，大突发被迫跨 8 期挨 7 次抢占冻结，端到端从 106.25 ms 倒退至 141.25 ms。
- **反模式 3：迷信 Guaranteed QoS 给所有微服务硬配 `requests.cpu == limits.cpu`**。缺乏独占绑核与突发桶的硬 CPU 上限是 100 ms 整倍数尾延迟尖刺的头号制造机 [[15]](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)。

### 回归 SRE 正传

- [SYS-11｜cgroups v2 与资源配额：CPU 节流真相、Memory 水线、I/O 权重与 PSI](https://zyaochen.github.io/sre-system/11-cgroups-v2-psi/)：剖析 `cpu.max`、`cpu.max.burst` 与 PSI 口径。
- [SYS-02｜进程线程与调度器：CFS 到 EEVDF、负载计算、抢占毛刺与 D 状态进程](https://zyaochen.github.io/sre-system/02-process-scheduler/) 与 [RT-05｜线程池、工作窃取与进程内舱壁](https://zyaochen.github.io/sre-runtime/05-thread-pools-bulkheads/)：梳理线程失配与上下文切换代价。
- [PLT-11｜多租户平台隔离与噪声邻居治理：APF 优先级公平、配额超卖、Namespace 边界与虚拟集群](https://zyaochen.github.io/sre-platform/11-multi-tenancy-noisy-neighbors/)：对照多租户分层隔离架构。

---

## 演练 4 · 在离线混部脏页墙与直接内存回收：Guaranteed 在线容器为何惨遭 OOM 驱逐

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/06.py` 复算）：

- **节点硬件与混部布局**：混部宿主机配 64 vCPU、$`256\text{ GiB}`$ 内存与单块 3.84 TB NVMe SSD（持续顺序写上限 $`B_{\text{nvme}} = 1{,}200\text{ MiB/s}`$；空载 4 KiB 随机读 $`0.15\text{ ms}`$，队列被顺序刷盘塞满时飙升 300 倍至 $`45.0\text{ ms}`$）。
- **配额与内核默认值**：节点部署 4 个 Guaranteed 在线 Pod（每 Pod 内存 `requests = limits = 32 GiB`，合计上限 128 GiB；日常常驻 96 GiB 匿名堆 + 24 GiB 热文件/代码页 = $`120\text{ GiB}`$），系统预留 $`6\text{ GiB}`$，夜间混部无 `memory.high` 与 `io.max` 限制的离线 Spark/Flink 容器。节点沿用默认 `vm.dirty_background_ratio = 10%`（$`25.6\text{ GiB}`$）、`vm.dirty_ratio = 20%`（$`51.2\text{ GiB}`$）[[14]](https://docs.kernel.org/admin-guide/sysctl/vm.html)，Kubelet 驱逐线 `memory.available < 4 GiB`。
- **事故现场**：03:00 离线 Shuffle 启动，持 80 GiB 匿名页并以 $`R_{\text{write}} = 3{,}200\text{ MiB/s}`$ 突写本地盘。半分钟内节点 Load 破百，4 个 Guaranteed 在线容器先暴涨逾 135 ms 延迟，随即两台在线容器报 `ExitCode 137 (OOMKilled)` 重启。

![在离线混部下脏页回写与直接内存回收会绕过 CPU 隔离打死在线业务](assets/06-runtime-kernel-colocation/fig-05.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「03:01 在线容器接连 OOMKilled，值班同学要立刻 `kill -9` 离线容器，认为杀完在线延迟就能秒级恢复。前 5 分钟看哪三组内核指标还原传染链？杀掉离线后在线真能立刻恢复吗？还必须补哪一步？」
- **常见卡点**：误信 Guaranteed QoS 等于绝对隔离而去查在线内存泄漏；同时低估了页缓存中滞留的 51.2 GiB 未落盘脏页并不会随进程死亡立刻消失，仍会堵死 NVMe 长达 43.69 秒。
- **观测信号与第一动作**：
  1. 抓三组底层证据：查 `/proc/meminfo` 的 `Dirty`/`Writeback`（核验撞穿 51.2 GiB 脏页墙）与 `ps` 中陷入 D 状态卡在 `balance_dirty_pages` 的在线进程；查 `/proc/vmstat` 的 `pgscan_direct`、`workingset_refault_file` 与在线 PSI `memory.pressure` [[13]](https://docs.kernel.org/accounting/psi.html)；查 `dmesg` 区分全局 OOM 与单容器撞穿 32 GiB `memory.max` 的 cgroup OOM。
  2. 第一动作双管齐下：立即驱逐离线容器、给节点打污点禁新调度，并主动删除离线临时 Shuffle 文件（释放无引用 inode 的未刷盘脏页）；同步提前将该节点在线 Pod 从网关摘流 60 秒，规避 43.69 秒刷盘尾债期间的 I/O 阻塞。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「禁本地盘混部会让夜间利用率跌 22%。请算透：默认 10%/20% 脏页比例如何在半分钟内打死 256 GiB 节点？若允许继续同盘混部，哪三条 cgroups v2 与内核参数能定死安全边界？」
- **方案对照**：
  - 21.30 秒撞墙到在线 OOM 传导链：默认百分比在 256 GiB 机器上膨胀为 25.6 GiB 与 51.2 GiB 巨坑。3,200 MiB/s 突写 8.19 秒撞后台水线，此后 `kworker` 满速 1,200 MiB/s 刷盘但净脏页仍以 2,000 MiB/s 狂涨，再过 13.11 秒（合计 21.30 秒）撞穿 51.2 GiB 脏页墙，所有进程 `write()` 同步阻塞进 D 状态，刷空需 43.69 秒。同时 $`120 + 80 + 51.2 + 6 = 257.2\text{ GiB} > 256\text{ GiB}`$ 顶穿物理内存触发全局 Direct Reclaim，无差别踢出在线 24 GiB 热代码页；线程回读触发主缺页撞上 45 ms 饱和 NVMe，单请求仅 3 次主缺页即加 135 ms 延迟，请求堆积把堆撑穿 32 GiB 触发 ExitCode 137。
  - cgroups v2 三重护栏定量配置：
    1. 宿主机设绝对字节上限 `vm.dirty_background_bytes = 512 MiB`、`vm.dirty_bytes = 2 GiB`，满载刷盘尾债从 43.69 s 压至 1.71 s（降 96.09%）[[14]](https://docs.kernel.org/admin-guide/sysctl/vm.html)。
    2. 升级 cgroups v2（v1 `blkio` 管不住 buffered write），离线父 cgroup 设 `io.max` `wbps = 400 MiB/s`，为在线保底 800 MiB/s（66.67%）持续余量并消灭净脏页累积 [[11]](https://docs.kernel.org/admin-guide/cgroup-v2.html)。
    3. 在线设 `memory.low = 30 GiB × 4 = 120 GiB` 护热页不被回收，离线设 `memory.high = 96 GiB` 自行节流回收，节点稳留 34.0 GiB 缓冲远离 4 GiB 驱逐线 [[11]](https://docs.kernel.org/admin-guide/cgroup-v2.html)。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「若未来混部高带宽向量构建与 AI 语料预处理，还有哪些微架构共享资源会穿透 cgroups v2？如何建自动退避闭环？」
- **根治架构**：
  - 硬件级隔离补齐：物理机共享 L3 Cache 与内存带宽，大吞吐扫描会冲刷在线 LLC 拉低 IPC。需引入 Intel RDT（CAT 限 L3 路数、MBA 限内存带宽）及物理双 NVMe 分盘挂载彻底隔离块队列。
  - PSI 亚秒级本地压制守护：放弃依赖 10 秒周期的 Kubelet 驱逐，本地代理每 500 ms 轮询在线 PSI；一旦在线 `io some avg10 > 5%` 或 `memory some > 3%`，1 秒内折半离线 `io.max` 并压低 `memory.high` 强制让出页缓存，持续 5 秒直接驱逐离线 Pod。

### 信封背面算术

以下公式与 `spec/calc/06.py` 中 `drill_4_colocation_dirty_oom()` 实跑结果逐位一致。

1. **脏页墙撞击倒计时与刷盘尾债**：

$$D_{\text{bg}} = 25.6\text{ GiB}\;(26{,}214.4\text{ MiB}), \qquad D_{\text{wall}} = 51.2\text{ GiB}\;(52{,}428.8\text{ MiB})$$

$$T_{\text{bg}} = \frac{26{,}214.4}{3{,}200} = 8.19\text{ s}, \qquad T_{\text{bg}\to\text{wall}} = \frac{26{,}214.4}{3{,}200 - 1{,}200} = 13.11\text{ s}, \qquad T_{\text{total}} = 21.30\text{ s}$$

$$T_{\text{flush}} = \frac{52{,}428.8}{1{,}200} = 43.69\text{ s}$$

2. **全局内存超卖与主缺页惩罚**：

$$M_{\text{claim}} = 120.0 + 80.0 + 51.2 + 6.0 = 257.2\text{ GiB} > 256.0\text{ GiB}, \qquad \Delta L_{\text{refault}} = 3 \times 45.0 = 135.0\text{ ms}$$

3. **cgroups v2 三重护栏定量收益**：

- `vm.dirty_bytes = 2 GiB`：$`T_{\text{flush,cap}} = 2{,}048 / 1{,}200 = 1.71\text{ s}`$（缩减 $`96.09\%`$）。
- 离线 `io.max = 400 MiB/s`：在线留 $`800.0\text{ MiB/s}`$（$`66.67\%`$），零净脏页增长。
- 在线 `memory.low = 120 GiB` + 离线 `memory.high = 96 GiB`：节点缓冲 $`256 - 120 - 96 - 6 = 34.0\text{ GiB}`$。

```text
# spec/calc/06.py --json -> drill_4 复算输出
dirty wall: bg=25.6 GiB (8.19s), wall=51.2 GiB (+13.11s -> total 21.30s), flush_debt=43.69s
memory claim: 120 + 80 + 51.2 + 6 = 257.2 GiB > 256.0 GiB -> Direct Reclaim + eviction
refault penalty: 3 major faults * 45.0ms = +135.0ms latency spike -> heap growth -> ExitCode 137
guardrails:
  dirty_bytes=2 GiB -> flush=1.71s (-96.09%)
  offline io.max=400 MiB/s -> online headroom=800 MiB/s (66.67%), zero net dirty growth
  online memory.low=120 GiB + offline memory.high=96 GiB -> 34.0 GiB node buffer
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 跨层机理洞察 | 打破 Guaranteed QoS 绝对隔离幻觉，指出共享 I/O 与页缓存会跨容器传染。 | 串起「突写 → 脏页墙 → Direct Reclaim 踢热页 → 主缺页堆积 → 在线 cgroup OOM」因果链。 | 算出 21.30 s 撞墙、43.69 s 刷盘尾债、257.2 GiB 超卖与 3 次主缺页 +135 ms 惩罚。 |
| 应急止血严谨度 | 立即驱逐离线容器阻断继续写入。 | 指出杀离线仍留 43.69 s 尾债，要求摘除该节点在线流量并删离线临时文件释脏页。 | 用 `Dirty`、`pgscan_direct`、`workingset_refault_file` 与 `dmesg` 区分全局与容器 OOM。 |
| 混部隔离方案 | 调低脏页阈值并限制离线 I/O 与内存上限。 | 强调必须升 cgroups v2 才能管住 buffered write，配齐 `dirty_bytes`、`io.max` 与 `memory.low/high`。 | 量化 1.71 s 刷盘（-96.09%）、66.67% I/O 余量与 34 GiB 缓冲，延伸至 RDT 与 PSI 亚秒退避。 |

### 致命反模式

- **反模式 1：把 Guaranteed QoS 当全维度隔离盾牌**。QoS 只管 `oom_score_adj` 与驱逐顺位，丝毫不隔绝全局页缓存、脏页墙与 NVMe 硬件队列 [[15]](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)。
- **反模式 2：在 cgroups v1 用 `blkio` 限制离线缓冲写**。v1 `blkio` 仅管 `O_DIRECT`，所有 buffered write 经由 root cgroup 的 `kworker` 刷盘完全绕过限速，混部必须升 cgroups v2 [[11]](https://docs.kernel.org/admin-guide/cgroup-v2.html)。
- **反模式 3：只调高 Kubelet 驱逐水线却放任 `vm.dirty_ratio = 20%`**。Kubelet 10 秒巡检赶不上 21.30 秒撞穿脏页墙引发的全机 D 状态卡死，内核主动封顶永远先于用户态驱逐。

### 回归 SRE 正传

- [SYS-03｜虚拟内存与回收：页表、TLB、HugePages、Direct Reclaim 与 OOM Killer](https://zyaochen.github.io/sre-system/03-virtual-memory-oom/) 与 [SYS-04｜文件系统与存储 I/O：VFS、脏页回写、io_uring、blk-mq 与 NVMe 尾延迟](https://zyaochen.github.io/sre-system/04-vfs-block-nvme/)：解剖脏页阻塞与 Refault 机理。
- [SYS-15｜Kubelet 资源治理：QoS 分级、WorkingSet 口径、驱逐水线与容器 OOM 归因](https://zyaochen.github.io/sre-system/15-kubelet-qos-eviction/) 与 [SYS-16｜在离线混部与干扰治理：L3 Cache/内存带宽隔离（RDT）、BPF 调度器与算力回收](https://zyaochen.github.io/sre-system/16-colocation-isolation/)：梳理混部全栈软硬件隔离。
- [RT-04｜原生内存分配器与容器 OOM 谜题：glibc malloc、jemalloc、tcmalloc 与 RSS 虚高](https://zyaochen.github.io/sre-runtime/04-native-allocators-offheap/)：区分 WorkingSet 虚高与真实泄漏。

---

## 演练 5 · K8s 滚动发布优雅下线 502 毛刺：EndpointSlice 异步竞态与排空时间预算

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/06.py` 复算）：

- **拓扑与滚动发布基线**：核心支付网关 API 在 5,000 Pod 集群运行 60 个 Pod，晚高峰流量 $`Q_0 = 30{,}000\text{ RPS}`$（单 Pod $`500\text{ RPS}`$），经 Envoy Ingress 与 kube-proxy 转发并启 HTTP/1.1 Keep-Alive 与 HTTP/2 长连接。发布设 `maxUnavailable = 10%`（每波 6 Pod，共 10 波，窗口 10 分钟）。
- **请求耗时与 SLO**：平均耗时 $`L_{\text{avg}} = 40\text{ ms}`$，P99.9 $`3.5\text{ s}`$，P100 银行回调长尾上限 $`L_{\max} = 8.0\text{ s}`$。可用性 SLO 99.99%（允许错误率 $`0.01\%`$，月预算 $`7{,}776{,}000`$ 请求）。
- **现状缺陷**：未配 `preStop`，`terminationGracePeriodSeconds` 用默认 30 s；应用收 `SIGTERM` 仅 0.2 s 即关端口退出。实测 EndpointSlice 同步至全集群数据面 P50 1.2 s、P99 $`T_{\text{prop,99}} = 4.5\text{ s}`$（均值有效滞后 2.25 s）[[16]](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) [[17]](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)，每次发布必爆 502 触发 P1 燃烧率告警。

![K8s 滚动下线 502 毛刺源于 SIGTERM 与 EndpointSlice 异步传播竞态](assets/06-runtime-kernel-colocation/fig-06.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「第 1 波下线 6 个 Pod 就爆 6,150 个 502，研发坚称 K8s 会先摘流量再发信号、一定是 Ingress 出 Bug。前 5 分钟用哪三组证据证伪并立刻安全完成今天发布？」
- **常见卡点**：把 Kubernetes 删除 Pod 误想象为强一致串行事务。实际上 API Server 写 `deletionTimestamp` 后，EndpointSlice 异步传播与 Kubelet 发 `SIGTERM` 彻底并发赛跑，0.2 s 关端口的应用每次都比 4.5 s 路由收敛早到 4.3 s [[16]](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)。
- **观测信号与第一动作**：
  1. 对齐三组铁证：并排比对被删 Pod 退出时间戳（$`t = 0.2\text{ s}`$）与 Envoy 访问日志中最后发往该 IP 报 `502 / UF / UC` 的时间戳（落在 $`0.3\text{ s} \sim 4.5\text{ s}`$）；核查应用尾日志证实约 20 笔在途请求被截断；打开 YAML 指出缺失 `preStop`。
  2. 立刻 `kubectl rollout pause` 止血，不改代码直接在 Deployment 热补 `preStop` 延迟 10 秒、`terminationGracePeriodSeconds: 45` 与 `maxUnavailable: 0, maxSurge: 10%` 后恢复发布，502 立刻清零 [[18]](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「加了 `preStop: sleep 10` 后长连接仍偶发断连，效能团队又担心拖慢发布。请算清：改造前造了多少 502、腰斩多少事务、烧多少倍预算？实现绝对零 502 的三段时序预算怎么定，发布究竟多花几分钟？」
- **方案对照**：
  - 未改造灾难代价：2.05 s 有效黑洞下，单 Pod 造 1,025 个 502，单波 6,150 个，60 Pod 滚完合计 61,500 个 502；10 分钟（1,800 万请求）窗口错误率达 0.3417%，是 99.99% SLO 允许值的 34.17 倍（消耗全月预算 0.79%）；0.2 s 强退同时按 Little 定律腰斩单 Pod 20 笔（合计 1,200 笔）在途支付事务，埋下对账资损隐患。
  - 三段串行契约与长连排空：第一段 `preStop = 10s`（覆盖 2.2 倍传播 P99），期间照常服务存量请求，同时翻 `/readyz` 为 503、HTTP/1.1 带 `Connection: close`、HTTP/2 发 `GOAWAY` 排空长连接 [[8]](https://datatracker.ietf.org/doc/html/rfc9113)；第二段收到 `SIGTERM` 后停 `Accept()`，设 `drain = 10s`（覆盖 8.0 s 最坏长尾 + 2 s 清理）；因 `terminationGracePeriodSeconds` 与 `preStop` 共享从 $`t = 0`$ 起算的计时器 [[18]](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)，下限须 $`\ge 10 + 10 + 10 = 30\text{ s}`$，推荐设 45 s 防 `SIGKILL`。10 波滚动并行执行，全量仅增 $`10 \times 20 = 200\text{ s}`$（3.33 分钟），彻底清零 61,500 个 502。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「若控制面因遥测风暴过载导致 EndpointSlice 同步退化至 15 秒，静态 10 秒 `preStop` 会不会破防？怎么建纵深防御？」
- **根治架构**：
  - 汲取 2024 年 OpenAI 控制面过载教训（见 [PM-21](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/)），叠加三层防御：第一，网关仅针对未触达业务逻辑的连接级失败（`connect-failure,refused-stream`）配 1 次换机重试，严禁对非幂等写 `5xx`/`reset` 重试；第二，数千 Pod 集群由 O(N) iptables 迁移至 IPVS 或 Cilium eBPF Socket LB 压低同步尾延迟，并将 EndpointSlice 同步 P99 > 3 s 接入发布自动熔断闸门；第三，准入策略（Kyverno/OPA）强制校验核心服务配齐 `preStop` 与 `grace >= 45s`，满压滚动零 502 列为上线红线。

### 信封背面算术

以下公式与 `spec/calc/06.py` 中 `drill_5_k8s_graceful_shutdown()` 实跑结果逐位一致。

1. **黑洞窗口、502 总量与在途腰斩**：

$$T_{\text{blackhole,99}} = 4.5 - 0.2 = 4.30\text{ s}, \qquad T_{\text{blackhole,eff}} = 2.25 - 0.2 = 2.05\text{ s}$$

$$E_{\text{pod}} = 500 \times 2.05 = 1{,}025, \qquad E_{\text{wave}} = 6{,}150, \qquad E_{\text{total}} = 61{,}500$$

$$N_{\text{inflight,pod}} = 500 \times 0.04 = 20, \qquad N_{\text{severed,total}} = 20 \times 60 = 1{,}200$$

2. **SLO 燃烧率与预算消耗**：

10 分钟窗口 $`18{,}000{,}000`$ 请求，月度错误预算 $`7{,}776{,}000`$ 请求：

$$r_{\text{win}} = \frac{61{,}500}{18{,}000{,}000} = 0.3417\%, \qquad \text{BurnRate} = \frac{0.3417\%}{0.01\%} = 34.17\times\;(\text{占月预算 } 0.79\%)$$

3. **时序预算与发布时间增量**：

$$T_{\text{grace,min}} = 10\;(\text{preStop}) + 10\;(\text{drain}) + 10\;(\text{缓冲}) = 30\text{ s} \;\Longrightarrow\; \text{推荐 } 45\text{ s}$$

$$\Delta T_{\text{rollout}} = 10 \times (10 + 10) = 200\text{ s} = 3.33\text{ min}$$

```text
# spec/calc/06.py --json -> drill_5 复算输出
race window: prop_p99=4.5s, worst_blackhole=4.3s, eff_blackhole=2.05s
502 count: 1,025/pod, 6,150/wave (6 pods), 61,500 total rollout
in-flight severed: 20/pod, 1,200 total transactions
SLO impact (10m window=18,000,000 req): err_rate=0.3417%, burn_rate=34.17x, 0.79% monthly budget
safe budget: preStop=10s + drain=10s + buf=10s -> min grace=30s (recommend 45s)
rollout time cost: +200s (+3.33 min) across 10 waves -> 502 drops from 61,500 to 0
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 竞态根因诊断 | 阐明删 Pod 时 EndpointSlice 传播与 `SIGTERM` 异步并发，禁立刻关端口。 | 拆清新连撞 502、在途事务腰斩、长连粘滞三类独立失血点。 | 算出 61,500 个 502、34.17x 燃烧率与 1,200 笔腰斩，用 `UF/UC` 日志 5 分钟证伪。 |
| 时序预算配置 | 补加 `preStop`、应用优雅停机与 `maxUnavailable: 0`。 | 点明 `preStop` 共享 `terminationGracePeriodSeconds` 计时，推荐 45 s 防 `SIGKILL`。 | 补齐 `/readyz` 503 + `Connection: close` + `GOAWAY` 排空长连，算出仅增 3.33 min。 |
| 纵深平台防线 | 建议升数据面模式并推广优雅下线模板。 | 配仅限 `connect-failure`/`refused-stream` 的 1 次安全重试抵御控制面抖动。 | 将 EndpointSlice 同步延迟接入发布熔断，靠准入策略与满压演练卡死零 502 红线。 |

### 致命反模式

- **反模式 1：误以为 `preStop` 跑完才开始算 `terminationGracePeriodSeconds`**。若 `preStop 15s + drain 20s` 配默认 30 s 宽限，排空第 15 秒即遭 `SIGKILL` 强杀丢事务 [[18]](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)。
- **反模式 2：在无 Shell 的 Distroless 镜像写 `preStop: ["sh", "-c", "sleep 10"]`**。镜像无 `/bin/sh` 致钩子报错后立刻发 `SIGTERM` 静默失效，须用应用内置命令或 K8s 1.30+ 原生 `preStop.sleep` [[18]](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)。
- **反模式 3：收 `SIGTERM` 后对在途请求直接回 503 或暴力 `RST`**。非幂等支付接口已入状态机却暴力断连，会诱发客户端重放造成重复扣款与资金对账错乱。

### 回归 SRE 正传

- [RT-17｜优雅启动、预热与零中断停机：JIT 预热、端点收敛竞态、SIGTERM 排空预算与探针陷阱](https://zyaochen.github.io/sre-runtime/17-graceful-shutdown-startup-probes/)：完整拆解多语言优雅停机与 `GOAWAY` 排空模板。
- [NET-15｜Kubernetes 服务转发：从 iptables、IPVS、nftables 到 eBPF Socket LB](https://zyaochen.github.io/sre-network/15-k8s-service-ebpf/) 与 [PLT-10｜Kubernetes 舰队升级与 API 弃用治理：原地升级 vs 蓝绿重建、节点滚动排空与 PDB 死锁](https://zyaochen.github.io/sre-platform/10-k8s-fleet-upgrades-lifecycle/)：对照规则同步尾延迟与滚动排空护栏。
- [PM-21｜OpenAI 2024 集群瘫痪：遥测配置压垮 K8s 控制面与集群 DNS 失联](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/)：复盘控制面过载击穿端点同步假设。

---

## 参考文献

[1] OpenJDK Java 21 G1 GC Tuning Guide (https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-g1-garbage-collector1.html)
[2] OpenJDK JEP 439: Generational ZGC (JDK 21) (https://openjdk.org/jeps/439)
[3] Go Official Documentation: A Guide to the Go Garbage Collector (https://go.dev/doc/gc-guide)
[4] Envoy Proxy: Active Health Checking (https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)
[5] Envoy Proxy: Panic Threshold (https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/panic_threshold)
[6] AWS Builders' Library: Implementing Health Checks (https://aws.amazon.com/builders-library/implementing-health-checks/)
[7] Google SRE Book Ch.22: Addressing Cascading Failures (https://sre.google/sre-book/addressing-cascading-failures/)
[8] IETF RFC 9113: HTTP/2 (https://datatracker.ietf.org/doc/html/rfc9113)
[9] IETF RFC 9000: QUIC Transport Protocol (https://datatracker.ietf.org/doc/html/rfc9000)
[10] gRPC Official Guide: Keepalive (https://grpc.io/docs/guides/keepalive/)
[11] Linux Kernel Documentation: Control Group v2 (https://docs.kernel.org/admin-guide/cgroup-v2.html)
[12] Linux Kernel Documentation: CFS Bandwidth Control (https://docs.kernel.org/scheduler/sched-bwc.html)
[13] Linux Kernel Documentation: Pressure Stall Information (PSI) (https://docs.kernel.org/accounting/psi.html)
[14] Linux Kernel Documentation: VM sysctl (/proc/sys/vm/*) (https://docs.kernel.org/admin-guide/sysctl/vm.html)
[15] Kubernetes Documentation: Resource Management for Pods and Containers (https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
[16] Kubernetes Documentation: Pod Lifecycle (https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
[17] Kubernetes Documentation: EndpointSlices (https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
[18] Kubernetes Documentation: Container Lifecycle Hooks (https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)

---

上一篇：[DRILL-05](./05-metastable-control-loops.md) · [目录](./README.md) · 下一篇：[DRILL-07](./07-platform-iac-cold-start.md)
