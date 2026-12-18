# DRILL-05｜控制回路与运行时｜重试亚稳态、HPA 振荡与熔断器五题推演

> 分布式系统里最危险的故障源，往往潜伏在人们亲手装上去的「自愈机制」之中。重试、自动扩缩容、熔断器、超时与金丝雀门禁本质上都是带增益与时滞的反馈控制器；评审时若只孤立验收单点参数而忽视回路间的乘积放大、相位滞后与统计功效，局部几秒钟的抖动就会被控制器接管并锁死为长达数小时的全站雪崩。

## 核心结论

控制回路与运行时评审的分水岭，在于把保护策略当作闭环动力学系统来建模，拒绝将其简化为静态配置文件审查。本篇围绕五道生产级开放推演——多跳重试亚稳态锁死、HPA 采集与冷启动锯齿振荡、分布式熔断器半开惊群、多层超时未传播活锁，以及低流量金丝雀漏放高并发毒丸——提炼出五条评审红线：

- **重试本质是放大器，防亚稳态须拆掉乘积链并预留降载深度**：三跳链路每跳配 2 次重试，理论上限放大 27 倍；单跳超时率 45% 即可在 20 秒内把到达率推至物理产能的 3.01 倍并锁入亚稳态。触发源消失后仍须入口深度弃载 71.81% 才能打破迟滞环，长期则应收口为边缘单层重试加 10% 预算与客户端自适应限流。
- **自动扩缩容受物理滞后墙约束，缩短控制周期只会加剧锯齿振荡**：指标抓取、同步窗口、云主机冷启与运行时预热合计形成 210 秒控制死区。1:2 `cpu.limit` 突发比例叠加重试会让 K8s HPA 直接过冲 50% 副本；配 30 秒短缩容窗就会在 7–14 分钟自然周期内反复踩空。必须用热节点池削去建机死区、切 RPS 信号，并把缩容稳定窗拉长至总滞后的 1.5 倍以上。
- **分布式熔断器天然相位同步，无抖动限流的半开探测就是二次撞墙**：200 台网关在 1 秒内集体开路后，若采用固定 30 秒冷却与 50 探针，同步半开会向 8,000 RPS 冷启下游砸入 10,000 RPS 探针（125% 过载）陷入无限死循环；而在 8% 慢基线下，仅 10 次样本就会让舰队误跳率高达 99.97%。必须同步收口最小样本（`n >= 100`）、抖动冷却窗、小探针配额与 60 秒线性慢启动。
- **静态独立超时让下游在僵尸请求上空烧 100% 算力**：当网关 200 ms 已返回 504 而下游仍按 1,000 ms 苦算时，65% 慢路径叠加重试会把底层压到 110.42% 过载，把 35% 健康快路径一并饿死致有效吞吐归零。根治之道是全链路透传 `grpc-timeout`、设最低可执行预算短路闸、透传取消帧，并对并行扇出配 P95 Hedged Requests。
- **脱离单机负载对等与统计功效的金丝雀，既拦不住并发毒丸又测不出隐性退化**：1% 流量分摊给 2 台 Pod 让单机仅承压 50 RPS（生产一半），直接绕过 80 RPS 锁死拐点；30,000 样本在 1:1 对照下对 +0.05% 退化功效仅 41.03%，而 10 指标偷看误报率达 40.13%。有效门禁须用 1.3% 单 Pod 压测对等、无副作用影子回放与 mSPRT 分环渐进发布。

| 题号 | 场景命题 | 核心物理与排队约束 | 区分 Staff 级的关键判据 | 对应 SRE 正传 |
|---|---|---|---|---|
| 演练 1 | 多跳重试放大与亚稳态锁死 | 乘积放大 $`A=(1+p+p^2)^3=4.51\times`$、过载退化与 71.81% 逃逸降载深度 | 分清触发效应与维持正反馈，算清迟滞环深度并用边缘单层 10% 预算替代多跳重试 | CTL-03 / CTL-06 / CTL-07 / SRE-15 |
| 演练 2 | 指标滞后与冷启动引发 HPA 振荡 | 总滞后死区 $`T_d=210\text{ s}`$、自然振荡周期 $`7\text{–}14\text{ min}`$、1:2 CPU limit 致 50% 过冲 | 拆解传感与执行两段滞后，否定短缩容窗与高倍 limit，用热池 + RPS 信号 + 315 s 稳窗闭环 | CTL-01 / CTL-04 / CTL-09 / CTL-10 |
| 演练 3 | 分布式熔断误跳与半开惊群 | 二项分布小窗 $`n=10`$ 舰队误跳 99.97%、200 上游同步半开 $`10\text{k}`$ 击穿 $`8\text{k}`$ 冷启下游 | 同时防误开与恢复撞墙，用 $`n\ge 100`$ + $`[20,40]\text{ s}`$ 抖动 + 5 探针 + 60 s 慢启动 | CTL-08 / CTL-02 / RT-05 / PM-14 |
| 演练 4 | 多层超时未传播与僵尸活锁 | 8,612.5 RPS 僵尸流量推高 C 层至 110.42%、480 槽位有效吞吐归零、20 路扇出 P99 达 18.21% | 识破下游空转饿死健康快路径的活锁机理，落地 Deadline 短路闸、取消传播与 P95 Hedged | CTL-07 / CTL-02 / OBS-02 / RT-08 |
| 演练 5 | 金丝雀漏放高并发毒丸 | 单 Pod 50 vs 100 RPS 并发失真、3 万样本功效 41.03%（需 78,390）、10 指标偷看 FWER 40.13% | 强制单 Pod 1.3x 负载对等引爆并发毒丸，以影子回放 + mSPRT 分环将爆炸半径收口 1,538.5 倍 | CTL-14 / CTL-15 / SRE-09 / OBS-16 |

![控制回路五类评审失手点都源于忽视放大增益与相位滞后](assets/05-metastable-control-loops/fig-01.svg)

---

## 演练 1 · 多跳重试放大与亚稳态锁死：20 秒抖动为何拖垮整条链路两小时

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/05.py` 复算）：

- **四层同步调用拓扑**：电商核心下单链路包含四级同步 RPC：边缘网关（$`L_1`$）-> 订单编排（$`L_2`$）-> 库存预占（$`L_3`$）-> 计价与核心账务服务（$`L_4`$）。晚高峰入口稳态流量 $`Q_0 = 20{,}000\text{ RPS}`$。
- **瓶颈容量与基线**：前三级水平冗余充足，瓶颈位于 $`L_4`$。经压测确认 $`L_4`$ 稳态饱和上限 $`C_4 = 30{,}000\text{ RPS}`$（日常利用率 $`\rho_0 = 66.67\%`$），等效基础服务耗时 $`S_4 = 15\text{ ms}`$，稳态平均响应 $`W_0 = 45.0\text{ ms}`$，端到端 P99 SLO 要求 $`\le 250\text{ ms}`$。
- **默认重试配置**：三段上游 RPC 客户端（$`L_1 \to L_2`$、$`L_2 \to L_3`$、$`L_3 \to L_4`$）均沿用框架模板，每跳配 `max_retries = 2`（最多 3 次尝试）、超时 $`100\text{ ms}`$，无重试预算、无退避抖动。
- **故障现象**：20:10 分，$`L_4`$ 底层存储发生 20 秒闪断，服务耗时临时涨 3 倍（$`15\text{ ms} \to 45\text{ ms}`$），三跳单次尝试超时率冲至 $`p = 0.45`$。20:10:20 存储完全恢复，但下单链路持续 100% 报错、$`L_4`$ CPU 锁死 100%，重启实例与临时扩容 20% 均无效。

![多跳重试把局部慢请求锁进亚稳态必须靠降载深度跳出](assets/05-metastable-control-loops/fig-02.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「20:10:20 存储已经彻底恢复，现在是 20:13，系统仍全线 503，研发提议把 $`L_4`$ 滚动重启清内存。前 5 分钟你看哪三组信号定界亚稳态？同意重启吗？第一刀砍哪里？」
- **常见卡点**：初阶工程师看到 $`L_4`$ CPU 100% 易误判为进程死锁或存储未复原，贸然滚动重启会削减存量槽位并加深塌缩；另一类误区是在边缘只限流 20%，忽视了亚稳态的迟滞恢复深度 [[1]](https://sigops.org/s/conferences/hotos/2021/papers/hotos21-s11-bronson.pdf)。
- **观测信号与第一动作**：
  1. 锁定三组铁证：对比边缘 $`L_1`$ 外部入口 RPS 与瓶颈 $`L_4`$ 入站 RPS 之比（确认放大系数超 3 倍）；核验 $`L_4`$ 有效吞吐（Goodput）与锁/GC 开销，确认过载抖动已将有效产能从 30,000 拖垮至 22,500 RPS；检查各跳 `retry_attempt > 0` 占比与服务端队列等待时长 [[2]](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)。
  2. 坚决否决滚动重启，立即执行两步止血：第一时间通过动态开关切断 $`L_2 \to L_3`$ 与 $`L_3 \to L_4`$ 内层重试；若控制面拥塞无法 30 秒内下发开关，则在最外层边缘 $`L_1`$ 执行深度分级弃载（Deep Load Shedding），砍掉至少 72% 非核心流量（入口压至 5,600 RPS 以下），待 $`L_4`$ 队列彻底清空、延迟回落至 45 ms 后再阶梯放量 [[4]](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「产品反对弃载 72%，质问为什么日常 20,000 低于 30,000 产能，砍掉 30% 还救不回来？另有负责人提议把 $`L_4`$ 机器翻倍到 60,000 RPS 一劳永逸。请现场用算术反驳两条路线，给出零增量硬件护栏。」
- **方案对照**：
  - 路线 A（小幅限流 30% 至 14,000 RPS）：亚稳态维持期内哪怕超时率回落至 35%，三跳乘积仍达 3.1928 倍，到达 $`L_4`$ 的流量仍有 44,699 RPS，远超 22,500 过载产能，白白损失 30% 用户却无法让队列斜率转负。
  - 路线 B（单纯翻倍扩容至 60,000 RPS）：三跳理论上限高达 27 倍（540,000 RPS），$`p = 0.45`$ 时实测洪峰已达 90,251.5 RPS，翻倍硬件只能小幅右移触发阈值，无法消灭亚稳态 [[1]](https://sigops.org/s/conferences/hotos/2021/papers/hotos21-s11-bronson.pdf)。
  - 路线 C（边缘单层重试 + 10% 预算 + SRE 自适应限流）：废除 $`L_2, L_3`$ 自动重试，仅在 $`L_1`$ 保留单跳重试且硬限 10% 令牌桶预算 [[5]](https://sre.google/sre-book/handling-overload/)。哪怕下游 100% 失败，最坏到达率也被钉死在 $`22{,}000\text{ RPS}`$（利用率 73.33%），永不击穿 30,000 容量墙；叠加 Google SRE 客户端自适应限流（$`K = 2`$），下游一旦部分降级即由客户端自动本地拒载。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「如何防止明年新接入的第 5 层微服务或新版 App 再次偷偷加上无界重试，把亚稳态重新带回线上？」
- **根治架构**：
  - 协议头透传禁多跳：在 RPC 框架强制携带 `retry-attempt` 标记，任何中间服务收到 `retry-attempt >= 1` 的请求直接禁止二次重试 [[3]](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)。
  - 过载显式语义与 Full Jitter 退避：严格区分可重试的网络重置与禁止重试的过载信号（HTTP 429/503 + `Retry-After`、gRPC `RESOURCE_EXHAUSTED`）；允许重试的错误强制使用 Full Jitter 指数退避消除波峰对齐 [[3]](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)。
  - CoDel 队列与季度亚稳态演练：$`L_4`$ 入口用基于排队驻留时间的 CoDel 队列替代无界 FIFO（驻留超 30 ms 直接丢弃防过载退化）[[16]](https://datatracker.ietf.org/doc/html/rfc8289)；每季度注入 20 秒 3 倍慢延迟，验证触发撤除后 60 秒内能否零人工介入自动退回健康稳态 [[2]](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)。

### 信封背面算术

以下公式与 `spec/calc/05.py` 中 `drill_1_retry_metastable()` 实跑结果逐位一致。

1. **基线稳态与多跳重试上限**（$`Q_0 = 20{,}000`$，$`C_4 = 30{,}000`$，$`S_4 = 15\text{ ms}`$，$`h = 3`$，$`r = 2`$）：

$$\rho_0 = \frac{20{,}000}{30{,}000} = 66.67\%, \qquad W_0 = \frac{15}{1 - 0.6667} = 45.0\text{ ms}$$

$$A_{\max} = (1 + r)^h = 3^3 = 27\times, \qquad Q_{\text{ceiling}} = 20{,}000 \times 27 = 540{,}000\text{ RPS}$$

2. **20 秒触发期（$`p_{\text{trig}} = 0.45`$）乘积放大与队列积压**：

$$E_1(0.45) = 1 + 0.45 + 0.45^2 = 1.6525, \qquad A_{\text{trig}} = 1.6525^3 = 4.5126\times$$

$$Q_{\text{eff,trig}} = 20{,}000 \times 4.5126 = 90{,}251.5\text{ RPS}\;(\rho_{\text{trig}} = 300.84\%)$$

每秒净积压 $`60{,}251.5`$ 请求，20 秒内累计注入 $`1{,}205{,}029.9`$ 个超额积压请求。

3. **亚稳态自维持与迟滞逃逸降载深度**：

过载抖动使 $`L_4`$ 有效产能退化 25% 至 $`C_{4,\text{over}} = 22{,}500\text{ RPS}`$。即便单跳超时率降至 $`p_{\text{lock}} = 0.35`$：

$$E_1(0.35) = 1 + 0.35 + 0.35^2 = 1.4725, \qquad A_{\text{lock}} = 1.4725^3 = 3.1928\times$$

$$Q_{\text{eff,lock}} = 20{,}000 \times 3.1928 = 63{,}855.1\text{ RPS}\;(\text{过载产能的 } 283.80\%)$$

要将到达率压回过载安全水位（$`0.80 \times 22{,}500 = 18{,}000\text{ RPS}`$）下方：

$$Q_{\text{in,max}} = \frac{18{,}000}{3.1928} = 5{,}637.8\text{ RPS}, \qquad \text{弃载深度} = 1 - \frac{5{,}637.8}{20{,}000} = 71.81\%$$

即便对标满血 80%（$`24{,}000\text{ RPS}`$），未切内层重试前仍须将入口压至 $`7{,}517.0\text{ RPS}`$（弃载 $`62.41\%`$）。

4. **单层 10% 预算与 Google SRE 客户端自适应限流**：

$$Q_{\text{eff,budget}} = 20{,}000 \times 1.10 = 22{,}000\text{ RPS}\;(\rho_{\text{budget}} = 73.33\%)$$

在 $`\text{requests} = 20{,}000`$、$`\text{accepts} = 8{,}000`$、$`K = 2`$ 时 [[5]](https://sre.google/sre-book/handling-overload/)：

$$P_{\text{reject}} = \max\!\left(0, \frac{20{,}000 - 2 \times 8{,}000}{20{,}001}\right) = 20.00\%, \qquad Q_{\text{fwd}} = 16{,}000.2\text{ RPS}$$

```text
# spec/calc/05.py --json -> drill_1 复算输出
baseline: rho0=66.67%, W0=45.0ms, max_amp=27x (ceiling=540,000 RPS)
trigger (p=0.45): E1=1.6525 -> amp=4.5126x -> Q_eff=90,251.5 RPS (300.84%, 20s backlog=1,205,029.9)
metastable lock (p=0.35, C_over=22,500): amp=3.1928x -> Q_eff=63,855.1 RPS (283.80%)
recovery shedding: Q_in<=5,637.8 RPS (shed 71.81% vs over; 62.41% vs nominal 24k)
guarded: single-hop 10% budget -> 22,000 RPS (73.33%); SRE K=2 -> P_reject=20.00% (forward 16,000.2 RPS)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 亚稳态定界 | 意识到触发虽已结束但重试让 $`L_4`$ 持续满载，否决盲目重启。 | 对比入口与 $`L_4`$ 入站流量比值，定性指出三跳重试指数级放大。 | 5 分钟内分清触发因素与维持正反馈，算出 $`4.51\times`$ 冲击、$`3.19\times`$ 锁死与 25% 产能退化。 |
| 逃逸止血判断 | 提出临时限流并关闭部分重试释放压力。 | 论证小幅限流 30% 跨不过恢复门槛，主张先断内层重试再边缘深弃载。 | 精确算出 71.81% 逃逸降载深度，设计「断重试 + 深弃载 + 阶梯慢放量」逃逸剧本。 |
| 长期控制架构 | 提出调小重试次数、加退避抖动并设服务端限流。 | 收口为边缘单层重试与 10% 预算，区分 429/503 与可重试网络错。 | 在框架层落地 `retry-attempt` 透传、SRE 自适应限流（$`K=2`$）、CoDel 队列与季度混沌演练。 |

### 致命反模式

- **反模式 1：每层各自配置「看似保守」的 2 次重试**。3 跳串联即是 27 倍放大器，4 跳便是 81 倍；调用深度每加一跳，亚稳态引爆门槛指数塌陷 [[3]](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)。
- **反模式 2：亚稳态锁死期采取小步温柔限流或滚动重启下游**。不跨过迟滞下沿（71.81%）的温柔限流无法让积压斜率转负；滚动重启则会削减有效产能，直接把半死系统推入全黑洞 [[1]](https://sigops.org/s/conferences/hotos/2021/papers/hotos21-s11-bronson.pdf)。
- **反模式 3：对 429 / 503 过载响应继续自动重试**。服务端返回过载码是在发出背压信号，继续重试等于把上游舰队组织成同步内部 DDoS [[6]](https://sre.google/sre-book/addressing-cascading-failures/)。

### 回归 SRE 正传

- [CTL-03｜亚稳态故障：触发与维持效应、迟滞环、重试放大与恢复所需的降载深度](https://zyaochen.github.io/sre-control/03-metastable-failures/)：推导亚稳态双稳态相图与逃逸降载深度。
- [CTL-07｜重试预算与截止时间传播](https://zyaochen.github.io/sre-control/07-retry-budget-deadline/) 与 [CTL-06｜弃载：自适应 LIFO 与 CoDel](https://zyaochen.github.io/sre-control/06-load-shedding/)：落地令牌桶重试预算、客户端自适应限流与 CoDel 队列。
- [SRE-15｜依赖治理：超时、重试预算、熔断、降级与亚稳态故障](https://zyaochen.github.io/sre-runbook/15-dependency-governance/) 与 [PM-13｜Slack 2021 复工瘫痪](https://zyaochen.github.io/outage-anatomy/13-slack-2021-tgw-metastable/)：对照工业界真实复盘剖析控制环路亚稳态。

---

## 演练 2 · 指标滞后、冷启动与 HPA 锯齿振荡：自动扩容为何越扩越抖

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/05.py` 复算）：

- **弹性拓扑与基线**：移动端商品详情 API 部署于 Kubernetes 集群，采用 HPA v2，目标 `targetCPUUtilization = 60%`。单 Pod 配 `cpu.request = 1.0 core`、`cpu.limit = 2.0 cores`（1:2 突发比）。单 Pod 满载 1.0 核线性上限 $`C_{\text{pod,sat}} = 200\text{ RPS}`$（60% 水位承压 $`120\text{ RPS}`$）。日常流量 $`Q_0 = 12{,}000\text{ RPS}`$，基线 $`N_0 = 100`$ Pod。
- **四段控制死区**：线上实测总死区 $`T_d = 210\text{ s}`$（3.50 分钟）：cAdvisor 与 metrics-server 采集聚合 $`\tau_{\text{scrape}} = 30\text{ s}`$；HPA 同步与窗口平均滞后 $`\tau_{\text{sync}} = 30\text{ s}`$；Cluster Autoscaler / Karpenter 拉云主机加拉取 2.4 GB 镜像 $`\tau_{\text{node}} = 90\text{ s}`$；JVM JIT 与本地缓存预热至 Ready $`\tau_{\text{warm}} = 60\text{ s}`$。
- **脉冲与振荡**：整点秒杀制造持续 8 分钟的 2 倍流量脉冲（$`Q_1 = 24{,}000\text{ RPS}`$），随后回落至 $`12{,}000\text{ RPS}`$。FinOps 为省费将 `scaleDown.stabilizationWindowSeconds` 从默认 300 秒砍到 30 秒 [[7]](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)。演练期间前 3.5 分钟疯狂 503，随后直接拉出 300 个 Pod，紧接着剧烈缩容，在连续营销波中呈 7–14 分钟锯齿振荡。

![采集与冷启动总滞后超过半个控制周期必然驱动 HPA 锯齿振荡](assets/05-metastable-control-loops/fig-03.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「Pod 数正在 100 与 300 之间剧烈拉扯，前 3.5 分钟丢了大量请求，后半程一半机器空转。FinOps 提议把 HPA `sync-period` 从 15 秒缩到 5 秒、目标 CPU 降到 50% 以『加快响应』。你采纳吗？前 5 分钟怎么止血？」
- **常见卡点**：误以为振荡源于控制器太慢而盲目提高采样频率与增益。纯滞后环节 $`e^{-s T_d}`$ 带来相移 $`-\omega T_d`$，在物理执行死区 210 秒纹丝不动时强行拉高高频增益，只会把相位裕度打穿为负，加剧发散。
- **观测信号与第一动作**：
  1. 对齐四个时间戳（`Ingress RPS`、`HPA Desired`、`Pod Pending`、`Pod Ready`），量化 210 秒死区中 150 秒卡在建机与预热，证伪「调快 `sync-period` 能救场」。
  2. 止血三步：在活动窗内临时锁定 `minReplicas = 180–200` 冻结缩容、立刻终止振荡；将 `scaleDown.stabilizationWindowSeconds` 恢复至 300 秒以上并限速每分钟最多缩 10% [[7]](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)；网关开启突发削峰保住 20,000 RPS 存量墙。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「流量只涨 2 倍（最优 200 Pod），为何 HPA 扩出 300 Pod（多买 50%）？财务拒绝常备 200 Pod，要求死区砍掉七成以上且以最低冗余消除过冲。请给定量对照。」
- **方案对照**：
  - 过冲根因：K8s HPA 算利用率的基准分母是 `cpu.request`（1.0 核）而非 `cpu.limit`（2.0 核）[[7]](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)。脉冲叠加重试把容器压到 1.80 核（180%），公式 `ceil(100 * 180% / 60%)` 直接算出 300 Pod，过冲 100 Pod（+50.00%）。
  - 优化路线（热节点池 + 预热瘦身 + RPS 信号）：部署低优先级 Pause 占位 Pod 预留 20 个热缓冲槽位，消除 90 秒建机滞后；结合镜像按需拉取与 CDS/AOT 把启动压到 25 秒、流式采集压到 30 秒，总死区从 210 秒降至 55 秒（缩减 73.81%）。20 个热缓冲 Pod 把 100 Pod 饱和上限抬升至 24,000 RPS 实现零丢包，且峰值冗余成本比 100 个过冲 Pod 省 80.00%。同时将伸缩指标从 CPU 切为单 Pod RPS（目标 120 RPS/Pod）或 KEDA 队列深度 [[8]](https://keda.sh/docs/latest/concepts/scaling-deployments/)，24,000 RPS 精准算出 200 Pod，过冲归零。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「若双十一脉冲升级为 10 秒内 5 倍突发（60,000 RPS），哪怕 55 秒死区也来不及反应，控制环路如何分层协同？」
- **根治架构**：
  - 前馈预测 + 反应式残差解耦：有排期与昼夜规律的抬升交由前馈控制器提前 $`\Delta t_{\text{lead}} \ge T_d + 90\text{ s}`$ 预扩；反应式 HPA 仅吸收 $`\pm 20\%`$ 预测残差 [[20]](https://sre.google/workbook/managing-load/)。
  - 快扩慢缩非对称阻尼与准入联动：`scaleUp` 激进快速，`scaleDown` 设 `stabilizationWindowSeconds >= 315 s` 且限速每分钟 10%（30 Pod）；超出热池的极端黑天鹅突发交由入口自适应并发限流瞬时削峰。
  - 防多控制器互扰与反向缩容：禁止同一工作负载混挂 HPA 与 VPA Auto，并对低流量缩容叠加入口错误率守卫，防止网络丢包致流量虚低时误砍健康实例（如 2021 年 Slack 复工事故 [PM-13](https://zyaochen.github.io/outage-anatomy/13-slack-2021-tgw-metastable/) [[9]](https://slack.engineering/slacks-outage-on-january-4th-2021/)）。

### 信封背面算术

以下公式与 `spec/calc/05.py` 中 `drill_2_hpa_oscillation()` 实跑结果逐位一致。

1. **基线副本、最优副本与总控制死区**：

$$N_0 = \frac{12{,}000}{120} = 100\text{ Pod}, \qquad N_{\text{opt}} = \frac{24{,}000}{120} = 200\text{ Pod}$$

$$T_d = 30 + 30 + 90 + 60 = 210\text{ s}\;(3.50\text{ min})$$

2. **时滞振荡周期区间与盲区丢包总量**：

$$T_{\text{osc,min}} = 2 T_d = 420\text{ s}\;(7.00\text{ min}), \qquad T_{\text{osc,quarter}} = 4 T_d = 840\text{ s}\;(14.00\text{ min})$$

$$D_{\text{deadtime}} = (24{,}000 - 100 \times 200) \times 210 = 840{,}000\text{ 请求}$$

3. **1:2 `cpu.limit` 引发的 50% 过冲与回落踩空**：

$$N_{\text{HPA}} = \left\lceil 100 \times \frac{180\%}{60\%} \right\rceil = 300\text{ Pod}\;(\text{过冲 } +100\text{ Pod / }+50.00\%)$$

300 Pod 承接 24,000 RPS 时 CPU 骤跌至 $`40.00\%`$（30 秒短稳窗立即向 200 Pod 猛缩），流量回落 12,000 RPS 后更跌至 $`20.00\%`$。

4. **热池优化、RPS 精准信号与安全缩容参数**：

$$T_{d,\text{opt}} = 15 + 15 + 0 + 25 = 55\text{ s}\;(\text{死区缩减 } 73.81\%\text{，裸缺口压至 } 220{,}000)$$

常备热缓冲 $`\lceil 24{,}000 / 200 \rceil - 100 = 20`$ Pod 实现零丢包，比 100 过冲 Pod 省 $`80.00\%`$ 峰值浪费；切 RPS 信号得 $`\lceil 100 \times 240 / 120 \rceil = 200`$ Pod（0% 过冲）；安全缩容稳定窗须 $`\ge 1.5 T_d = 315\text{ s}`$，速率上限 $`30\text{ Pod/min}`$（10%）。

```text
# spec/calc/05.py --json -> drill_2 复算输出
baseline: N0=100 Pods (12k RPS) -> optimal N_opt=200 Pods (24k RPS)
dead-time: Td=210s (3.50min) -> osc period 420s-840s (7.0-14.0min); deficit=4,000 RPS -> 840,000 dropped
CPU HPA overshoot (limit=2x, U=180%): N_HPA=300 Pods (+100 Pods / +50.00%); lands at 40% CPU -> drops to 20%
optimized: Td_opt=55s (-73.81%, raw drop 220,000); warm buffer=20 Pods (saves 80.00% vs overshoot)
RPS metric: exact 200 Pods (0% overshoot); scaleDown window>=315s, max drain 30 Pods/min
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 振荡归因能力 | 指出缩容窗 30 秒过短与冷启动滞后是振荡主因，否决调快 `sync-period`。 | 拆出四段总死区 210 秒，定位 1:2 `cpu.limit` 造成 300 Pod 过冲。 | 用时滞环路周期（$`7\text{–}14\text{ min}`$）定量解释正弦锯齿并算出 84 万丢包。 |
| 信号与缓冲取舍 | 建议改用 QPS 指标扩容并拉长缩容窗至 300 秒以上。 | 算出 RPS 指标零过冲命中 200 Pod，用热节点池砍掉 90 秒建机滞后。 | 对比 20 Pod 热缓冲（省 80% 算力且零丢包）与 100 Pod 过冲，给出 `Td_opt=55s` 压缩路径。 |
| 多环协同治理 | 知道大促须提前手动预扩容，不单靠 HPA 兜底。 | 设计快扩慢缩非对称策略（315 秒稳窗 + 10%/min 限速）。 | 建立「前馈预测 + 残差 HPA + 入口并发限流」三层架构，消除多控制器打架与反向缩容死锁。 |

### 致命反模式

- **反模式 1：振荡时缩短 HPA `sync-period` 与采集周期**。建机与预热占 210 秒中的 150 秒，加快传感器与控制器频率只会把高频噪声注入环路并放大振幅 [[7]](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)。
- **反模式 2：在 CPU HPA 中配 2–4 倍 `cpu.limit / cpu.request` 突发比**。过载期抢占突发核让利用率虚高至 180%–300%，诱骗 HPA 大幅过冲后再把利用率砸穿触发猛缩。
- **反模式 3：无错误率守卫的纯流量/CPU 缩容**。上游网络丢包致到达流量虚低时，自动缩容会砍掉健康副本，网络恢复后瞬间碾碎残存实例（[PM-13](https://zyaochen.github.io/outage-anatomy/13-slack-2021-tgw-metastable/) 与 [PM-08](https://zyaochen.github.io/outage-anatomy/08-aws-useast1-2021-network-auto/) [[9]](https://slack.engineering/slacks-outage-on-january-4th-2021/)）。

### 回归 SRE 正传

- [CTL-04｜控制器振荡与稳定性：采样周期、PID 与积分饱和、抖动抑制与多控制器互扰](https://zyaochen.github.io/sre-control/04-oscillation-stability/)：推导纯时滞驱动锯齿振荡的相位裕度边界。
- [CTL-09｜自动扩缩控制环](https://zyaochen.github.io/sre-control/09-autoscaling-loops/) 与 [CTL-10｜预测式扩缩与容量缓冲](https://zyaochen.github.io/sre-control/10-predictive-scaling-headroom/)：落地 Pause 热节点池、非对称阻尼与前馈预扩。
- [RT-17｜优雅启动、预热与零中断停机](https://zyaochen.github.io/sre-runtime/17-graceful-shutdown-startup-probes/) 与 [PM-13｜Slack 2021 复工瘫痪](https://zyaochen.github.io/outage-anatomy/13-slack-2021-tgw-metastable/)：压缩预热死区并防范反向缩容灾难。

---

## 演练 3 · 分布式熔断器集体误跳与半开惊群：为何下游修好了却每 30 秒再死一次

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/05.py` 复算）：

- **舰队规模**：上游 $`U = 200`$ 台网关实例，单台稳态 $`120\text{ RPS}`$（合计 $`Q_0 = 24{,}000\text{ RPS}`$），同步调用下游支付风控服务（$`M = 40`$ 台，热态总容量 $`C_{\text{down,warm}} = 40{,}000\text{ RPS}`$，日常利用率 60%）。
- **本地熔断配置**：200 台上游各自运行无中心协调的 Resilience4j / Envoy 风格本地熔断器 [[10]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/circuit_breaking) [[13]](https://resilience4j.readme.io/docs/circuitbreaker)：固定冷却窗 `waitDurationInOpenState = 30 s`（零抖动），半开探针 `permittedNumberOfCallsInHalfOpenState = 50`，通过后瞬间切回 `CLOSED` 放行 100% 流量；此外在低峰或低流量场景下，200 台实例将 `minimumNumberOfCalls` 设为 `10`、`slowCallRateThreshold = 30%`（健康请求本就有 $`p_{\text{slow}} = 8\%`$ 超过 200 ms）。
- **故障现象**：风控缓存发生 4 秒主从切换，200 台网关在 1 秒内集体开路。风控随即恢复上线，但全冷缓存与未预热 JIT 使其冷启承载上限仅剩热态的 20%（$`C_{\text{down,cold}} = 8{,}000\text{ RPS}`$）。此后每隔精确 30 秒，风控集群就瞬间被一波尖峰流量拍死重启，死循环持续 18 分钟。

![分布式熔断防集体误跳与半开惊群须校准口径并限流探测](assets/05-metastable-control-loops/fig-04.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「风控实例进程全活、DB 正常，为何每隔精准 30 秒出现一根垂直尖峰把 40 台风控瞬间打死？前 5 分钟怎么破局，能直接一键关闭熔断器吗？」
- **常见卡点**：排障者常在下游苦查 30 秒定时任务；若粗暴关闭上游熔断器强行闭合，24,000 RPS 满载流量会按 300% 瞬间冲垮 8,000 RPS 冷启下游。
- **观测信号与第一动作**：
  1. 在上游按秒统计 `circuit_breaker_state` 实例计数，确认 200 台的 `OPEN -> HALF_OPEN` 跃迁完全锁相在 1 秒窗内；对照下游入站尖峰逼近 $`200 \times 50 = 10{,}000\text{ RPS}`$，直接击穿 8,000 冷启天花板。
  2. 严禁一键关熔断，立即在路由层挂载阶梯限流护栏（先钉死全局入站 4,000 RPS 即冷启产能 50%，其余走预置降级兜底规则），待探针连续通过且风控缓存命中率爬升后，每 60 秒按 4,000 -> 10,000 -> 18,000 -> 24,000 RPS 阶梯放量 [[12]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/slow_start)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「低流量子区域在下游完全健康时也频繁误跳，研发怀疑是网络抖动。请用概率算术证伪，并给出将半开探针压低两个数量级、同时堵死『闭合瞬间 300% 撞墙』的量化方案。」
- **方案对照**：
  - 小样本二项分布误跳：健康慢调用率 $`p = 8\%`$ 下，`n = 10` 且阈值 30%（命中 $`\ge 3`$ 次）的单机随机误跳概率高达 4.01%，200 台舰队单轮平均误跳 8.02 台、至少 1 台误跳概率高达 99.97%——纯属统计噪声 [[13]](https://resilience4j.readme.io/docs/circuitbreaker)。把 `minimumNumberOfCalls` 提至 `100` 后，单机误跳率骤降至 $`1.32 \times 10^{-10}`$，舰队误跳压至 $`2.63 \times 10^{-8}`$。
  - 两段恢复护栏：第一段将 `waitDurationInOpenState` 改为 $`[20\text{ s}, 40\text{ s}]`$ 均匀抖动（跨度 20 秒）并把单机半开探针从 50 减到 5，全网探测速率从 $`10{,}000\text{ RPS}`$ 暴跌至 $`50.0\text{ RPS}`$（直降 200 倍，仅占冷启产能 0.625%）；第二段在进入 `CLOSED` 后强制走 60 秒线性 Slow Start 爬坡（从 10% 即 2,400 RPS 起步，占冷启产能 30%），彻底消除 300% 阶跃撞墙 [[12]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/slow_start)。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「当上游扩至 2,000 台（10 倍规模）且业务错误码混杂时，本地静态探测与二值熔断如何升级？」
- **根治架构**：
  - 错误口径清洗与舱壁切分：剔除客户端 4xx 与合法业务拒绝，仅计入超时、5xx 与异常慢调用；按接口与核心等级拆分独立熔断舱壁。
  - 从二值开关演进为连续自适应控制：超千台舰队改由分片集中探活广播渐变权重，或在数据面采用自适应并发限制加被动异常摘除（配 `max_ejection_percent` 防全灭护栏）[[11]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/outlier)，消灭 0% 与 100% 剧烈阶跃。
  - 降级契约产品化：每个熔断器必须绑定明确的开路兜底行为（缓存快照、白名单直通、异步队列），拒绝把 504 换成 500 直接甩给用户。

### 信封背面算术

以下公式与 `spec/calc/05.py` 中 `drill_3_circuit_breaker_herd()` 实跑结果逐位一致。

1. **同步半开惊群与无斜坡闭合撞墙**：

$$Q_{\text{probe,herd}} = \frac{200 \times 50}{1.0} = 10{,}000.0\text{ RPS}\;(125.00\%\text{ of } C_{\text{down,cold}})$$

$$\text{闭合瞬间阶跃} = \frac{24{,}000}{8{,}000} = 300.00\%$$

2. **小样本滑动窗口二项分布误跳**（$`p = 0.08`$，阈值 30%）：

$$P_{\text{false}}(n=10) = 1 - \sum_{i=0}^{2}\binom{10}{i}(0.08)^i(0.92)^{10-i} = 4.01\%$$

$$E[\text{误跳}] = 200 \times 4.01\% = 8.02\text{ 台}, \qquad P_{\text{any}} = 1 - (1 - 0.0401)^{200} = 99.97\%$$

样本下限升至 $`n = 100`$（$`X \ge 30`$）后：$`P_{\text{false}} = 1.32 \times 10^{-10}`$，全舰队 $`P_{\text{any}} = 2.63 \times 10^{-8}`$。

3. **抖动限流探测 + 60 秒慢启动斜坡**：

$$Q_{\text{probe,jitter}} = \frac{200 \times 5}{20} = 50.0\text{ RPS}\;(\text{下降 } 200.0\times\text{，仅占冷启 } 0.625\%)$$

$$Q_{\text{ramp,0}} = 24{,}000 \times 10\% = 2{,}400\text{ RPS}\;(\text{占冷启产能 } 30.00\%)$$

```text
# spec/calc/05.py --json -> drill_3 复算输出
herd: 200 * 50 / 1s = 10,000.0 RPS vs 8,000 cold cap (125.00% overload); snap-closed = 300.00%
false trip (p=0.08, thresh=30%): n=10 -> single 4.01%, exp=8.02 nodes, fleet P_any=99.97%
false trip (n=100): single 1.32e-10, fleet P_any=2.63e-08
mitigated: jitter [20s,40s] + 5 probes -> 50.0 RPS (200.0x reduction, 0.625% of cold cap)
slow-start ramp: 10% start = 2,400 RPS (30.00% of cold cap) -> linear to 100% over 60s
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 惊群机理识别 | 定位 30 秒方波源于集体同步半开探测，否决粗暴关闭熔断。 | 算出 10,000 RPS 击穿 8,000 冷启下游及闭合瞬间 300% 过载。 | 同时识破半开惊群与闭合阶跃两重陷阱，现场以阶梯限流加降级安全破局。 |
| 统计口径敏感度 | 指出 `n=10` 过小易误跳，并提出剔除 4xx 业务错。 | 用二项分布算出 `n=10` 舰队误跳 99.97%，抬升 `n=100` 清零。 | 按流量动态设时间窗与样本下限，清晰切分错误类型与业务舱壁。 |
| 分布式收敛设计 | 提出冷却时间加随机抖动、削减探针配额。 | 算出 `[20s,40s]` + 5 探针压低 200 倍至 50 RPS，配 60 秒慢启动。 | 预见千台舰队本地探测瓶颈，演进至集中探活权重下发或连续自适应并发控制。 |

### 致命反模式

- **反模式 1：全舰队写死固定冷却窗且零抖动**。一次下游瞬断成为全局发令枪，将 200 台上游彻底锁相，每隔 30 秒齐步撞墙。
- **反模式 2：把半开当成「一探即满血」的二值闸门**。冷启动下游往往仅剩 20% 有效产能，0% 瞬间切回 100% 必然触发二次雪崩 [[12]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/slow_start)。
- **反模式 3：把 4xx 与合法慢调用混进小样本熔断窗口**。在 `n=10` 窗口下，正常尾部波动即可让舰队误跳率逼近 100%，把无故障系统自锁成全站中断 [[13]](https://resilience4j.readme.io/docs/circuitbreaker)。

### 回归 SRE 正传

- [CTL-08｜熔断与异常摘除的动态行为：半开探测、恢复振荡、摘除上限与负载均衡联动](https://zyaochen.github.io/sre-control/08-circuit-breaker-outlier/)：系统分析半开惊群、恢复振荡与慢启动斜坡。
- [CTL-05｜自适应并发限制](https://zyaochen.github.io/sre-control/05-adaptive-concurrency/) 与 [RT-05｜线程池、工作窃取与进程内舱壁](https://zyaochen.github.io/sre-runtime/05-thread-pools-bulkheads/)：以连续自适应准入与舱壁替代二值熔断。
- [PM-14｜Roblox 2021 73 小时大停机](https://zyaochen.github.io/outage-anatomy/14-roblox-2021-consul-73h/)：对照高频探测与控制面过载互相锁死的公开复盘。

---

## 演练 4 · 多层超时未传播与无用功活锁：上游早已 504，下游还在拼命空烧 CPU

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/05.py` 复算）：

- **四级串联与倒挂超时**：搜索推荐链路为网关（$`G`$）-> 特征聚合（$`A`$）-> 召回排序（$`B`$）-> 精排与存储核心（$`C`$）。客户端与网关硬超时 $`T_G = 200\text{ ms}`$；各跳静态配置呈倒挂漏斗且无 Deadline 传播：$`G \to A = 200\text{ ms}`$、$`A \to B = 500\text{ ms}`$、$`B \to C = 1{,}000\text{ ms}`$。正常耗时 $`L_A = 20\text{ ms}`$、$`L_B = 30\text{ ms}`$、$`L_C = 40\text{ ms}`$（共 $`90\text{ ms}`$）。
- **容量与双峰退化**：入口流量 $`Q_0 = 10{,}000\text{ RPS}`$。$`C`$ 层有 480 个并发槽位，40 ms 正常耗时下饱和上限 $`C_C = 12{,}000\text{ RPS}`$。某天 $`A`$ 层外部特征抖动导致耗时分化：65% 请求在 $`A`$ 层耗去 $`180\text{ ms}`$（剩余预算仅 20 ms，绝无可能跑完 70 ms 的 $`B+C`$），35% 快路径保持 $`30\text{ ms}`$（剩余 170 ms 完全健康）。网关对 50% 超时请求发起一次重试。
- **活锁现象**：按理 35% 快路径（$`3{,}500\text{ RPS}`$）应安然无恙；现实却是 2 分钟内全站成功率跌至 0%，$`C`$ 层 480 槽位与 CPU 100% 满载却无一有效输出。

![上游超时未向深层传播让全链路算力持续空转在僵尸请求上](assets/05-metastable-control-loops/fig-05.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「$`C`$ 层没发版也没硬件坏盘，为什么 $`A`$ 层只慢了 65% 流量却把 $`C`$ 层打满 100%、连 35% 健康快路径一起拖死？前 5 分钟拿什么证据确认僵尸活锁，第一步怎么救出健康流量？」
- **常见卡点**：看到 $`C`$ 层 CPU 100% 极易误诊为底层慢 SQL 或热点 Key，盲目查库或扩容；忽视了 $`C`$ 层正在拼命计算的结果早已被 200 ms 外的网关抛弃 [[6]](https://sre.google/sre-book/addressing-cascading-failures/)。
- **观测信号与第一动作**：
  1. 三组定界证据：在 Trace 中对比 $`C`$ 层 Span 启动时间与根 Span 时间差，确认大批请求进 $`C`$ 时已超 200 ms 死线；对比 $`C`$ 层完成 QPS 与网关 200 OK 有效吞吐（前者满载、后者归零）；确认 $`B \to C`$ 耗时紧贴 1,000 ms 静态上限。
  2. 第一刀止血：立即关闭网关超时重试（把入流从 13,250 压回 10,000 RPS），并在 $`A`$ 层短路降级 65% 慢特征路径（或临时收紧 $`B \to C`$ 超时至 100 ms 并拒绝耗尽预算请求），30 秒内释放 $`C`$ 层 480 槽位救活全部 3,500 RPS 快路径。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「把 $`A \to B`$ 改 100 ms、$`B \to C`$ 改 80 ms 静态配死不行吗？为什么非要做端到端 Deadline 传播？若 $`B`$ 调用 $`C`$ 是 20 路并行扇出，哪怕单分片 P99 达标仍频繁撞 200 ms 死线，这笔尾延迟代价怎么破？」
- **方案对照**：
  - 静态配死 vs 动态 Deadline 传播：静态切片（如 60/60/80 ms）既会误杀前跳很快、后跳偶发慢 90 ms 的健康请求，又拦不住前跳已耗 180 ms 的必死僵尸。采用 `grpc-timeout` 相对剩余时长透传 [[14]](https://grpc.io/blog/deadlines/) 并设 50 ms 最低可执行预算短路闸后，65% 慢请求在 $`A`$ 层原地短路，$`C`$ 层到达率从 13,250 骤降至 4,637.5 RPS（利用率 38.65%，等效总响应耗时含排队 65.2 ms），快路径端到端仅 125.2 ms 全部存活；停重试后利用率更降至 29.17%。
  - 20 路并行扇出与 Hedged Requests：据 Dean 与 Barroso《The Tail at Scale》[[15]](https://research.google/pubs/the-tail-at-scale/)，单分片 1% 慢概率在 20 路扇出下放大为 $`1 - 0.99^{20} = 18.21\%`$（50 路达 39.50%）。引入 P95 触发的 Hedged Requests（对冲请求）仅增加 5% 额外负载，在长尾分布（$`L_{95} \ll L_{99}`$）下可将单分片独立撞尾概率近似从 $`p`$ 压至 $`p^2`$，使 20 路尾延迟命中率跌至 0.200%（改善 91.1 倍），但必须绑定全局对冲预算防共因过载反噬。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「跨多语言、线程池与数据库驱动时，取消信号常在中途断链，上游断了下游 SQL 还在跑 30 秒。如何把 Deadline 与取消链贯通到底层？」
- **根治架构**：
  - 相对时长取代绝对墙钟：严禁跨主机传绝对 Unix 时间戳（NTP 数十毫秒漂移即制造大规模误杀），统一透传相对剩余预算并扣减单跳 RTT 估计 [[14]](https://grpc.io/blog/deadlines/)。
  - 贯通线程与存储驱动：Go 禁用 `context.Background()` 截断请求上下文；Java/Python 将剩余毫秒注入 JDBC `setQueryTimeout` 或 MySQL `MAX_EXECUTION_TIME`；HTTP/2 `RST_STREAM` 取消帧逐跳下传直至底层数据库取消查询。
  - 队列出队前寿命核验：入口队列采用 CoDel 与剩余预算校验，出队瞬间若 `remaining_deadline < min_service_time` 直接丢弃不占线程 [[16]](https://datatracker.ietf.org/doc/html/rfc8289)。

### 信封背面算术

以下公式与 `spec/calc/05.py` 中 `drill_4_deadline_propagation()` 实跑结果逐位一致。

1. **基线能力与双峰剩余预算**：

$$L_{\text{norm}} = 20 + 30 + 40 = 90\text{ ms} < 200\text{ ms}, \qquad C_C = \frac{480}{0.04} = 12{,}000\text{ RPS}$$

慢路径剩余 $`200 - 180 = 20\text{ ms} < 70\text{ ms}`$（必然僵尸）；快路径剩余 $`170\text{ ms}`$（可救活 3,500 RPS）。

2. **无 Deadline 传播下的僵尸活锁**：

$$Q_{\text{in,retry}} = 10{,}000 \times (1 + 0.65 \times 0.50) = 13{,}250.0\text{ RPS}\;(\text{僵尸 } 8{,}612.5\text{ RPS})$$

$$\rho_{C,\text{no\_prop}} = \frac{13{,}250}{12{,}000} = 110.42\% \implies Q_{C,\text{livelock}} = \frac{480}{1.0\text{ s}} = 480.0\text{ RPS},\quad \text{Goodput} = 0.0\text{ RPS}$$

3. **开启 Deadline 传播 + 50 ms 短路闸**：

$$Q_{C,\text{prop}} = 13{,}250 \times 0.35 = 4{,}637.5\text{ RPS}\;(\rho = 38.65\%)$$

$$W_{C,\text{prop}} = \frac{40}{1 - 0.3865} = 65.20\text{ ms}, \qquad L_{\text{fast,e2e}} = 30 + 30 + 65.20 = 125.20\text{ ms} < 200\text{ ms}$$

停掉慢路径重试后，$`C`$ 层负载进一步降至 $`3{,}500.0\text{ RPS}`$（$`\rho = 29.17\%`$）。

4. **并行扇出尾延迟放大与 P95 Hedged 收益**（单分片 $`p = 0.01`$）：

$$P_{\text{slow}}(20) = 1 - 0.99^{20} = 18.21\%, \qquad P_{\text{slow}}(50) = 1 - 0.99^{50} = 39.50\%$$

$$P_{\text{hedged}}(20) = 1 - (1 - 0.0001)^{20} = 0.200\%\;(\text{改善 } 91.1\times)$$

```text
# spec/calc/05.py --json -> drill_4 复算输出
baseline: L=90ms (<200ms), C_cap=12,000 RPS (480 slots @ 40ms)
no propagation: Q_in=13,250.0 RPS (zombie=8,612.5) -> rho_C=110.42% -> livelock 480.0 RPS, goodput=0.0 RPS
with propagation + 50ms gate: Q_C=4,637.5 RPS (rho=38.65%, W_C=65.20ms, e2e=125.20ms<200ms); no-retry rho=29.17%
fan-out tail (p=1%): k=20 -> 18.21%, k=50 -> 39.50%; P95 hedged k=20 -> 0.200% (91.1x better)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 活锁根因定位 | 指出网关 200 ms 已超时而下游 500/1000 ms 仍在空算。 | 用 Trace 时间差与 110.42% 过载说明 65% 僵尸如何饿死 35% 快路径。 | 用 Little 定律量化 480 槽位退化为 480 RPS 全僵尸，先断重试再短路救出快路径。 |
| 传播机制权衡 | 提出用 gRPC Deadline 传播替代静态每跳超时。 | 否决静态切分总和 200 ms 方案，以 50 ms 短路闸将 $`C`$ 压回 38.65%。 | 用相对时长规避时钟漂移，打通 `RST_STREAM`、线程上下文与 SQL 超时取消链。 |
| 扇出尾延迟治理 | 理解并行扇出放大尾延迟概率。 | 算出 20 路 18.21%（50 路 39.50%）并提出 Hedged Requests。 | 量化 P95 对冲以 5% 成本换 91.1 倍改善，并限定对冲预算防共因雪崩。 |

### 致命反模式

- **反模式 1：上游短、下游长的倒挂超时配置**。200/500/1000 ms 在局部变慢时立刻把深层服务变成空烧 100% 算力的僵尸工厂 [[6]](https://sre.google/sre-book/addressing-cascading-failures/)。
- **反模式 2：跨主机传递绝对墙钟时间戳作截止期**。数据中心服务器即便部署 NTP，几十毫秒的时钟偏置仍足以在 200 ms 链路里批量误杀健康请求 [[14]](https://grpc.io/blog/deadlines/)。
- **反模式 3：无预算约束开启全量 Hedged Requests**。面对单机毛刺是利器，面对全集群共因过载则是瞬间翻倍流量的雪崩加速器 [[15]](https://research.google/pubs/the-tail-at-scale/)。

### 回归 SRE 正传

- [CTL-07｜重试预算与截止时间传播](https://zyaochen.github.io/sre-control/07-retry-budget-deadline/)：详述相对剩余超时传播、最低预算短路与取消信号链。
- [CTL-02｜排队论给控制器的约束](https://zyaochen.github.io/sre-control/02-queueing-for-controllers/) 与 [RT-08｜进程内队列、缓冲与背压](https://zyaochen.github.io/sre-runtime/08-inprocess-backpressure-memory-queues/)：剖析槽位饥饿与出队前寿命校验。
- [OBS-02｜OpenTelemetry 埋点与上下文传播](https://zyaochen.github.io/sre-observability/02-otel-sdk-context/)：防止异步跨线程断链，保障 Deadline 与 Trace 贯通。

---

## 演练 5 · 金丝雀低流量漏放高并发毒丸：为何灰度全绿一全量就崩盘

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/05.py` 复算）：

- **生产规模与发布门禁**：核心支付结算服务峰值 $`Q_{\text{prod}} = 10{,}000\text{ RPS}`$，部署 100 台 Pod（单机 $`100\text{ RPS/Pod}`$）。月度 SLO 为 99.85%（总错误预算 0.15%，扣除日常正常 5xx 基线 $`p_0 = 0.10\%`$ 后，30 天剩余变更错误预算为 0.05%，对应 $`12{,}960{,}000`$ 次坏请求）。
- **现行金丝雀配置**：Argo Rollouts [[18]](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/) 每次起 2 台 Canary Pod 与 2 台 Baseline Pod 做 1:1 对照，切入 1% 流量（$`Q_c = 100\text{ RPS}`$）观察 5 分钟（$`n_c = 30{,}000`$ 请求）。期间每 30 秒对 10 个指标各跑一次双侧 $`\alpha = 0.05`$ 固定样本检验，全绿即直推 100%。
- **双毒丸背景**：新版本暗藏两个缺陷：缺陷 A（隐性退化）让 5xx 从 $`0.10\%`$ 涨至 $`0.15\%`$（$`\Delta p = +0.05\%`$，相对涨 50%）；缺陷 B（高并发锁拐点毒丸）在单 Pod 低于 $`80\text{ RPS}`$ 时 0% 额外错误，超过 $`80\text{ RPS}`$ 立刻锁竞争雪崩、5xx 飙至 20%。
- **线上惨剧**：金丝雀 5 分钟全绿放行，推全量 1 分钟后支付 5xx 飙至 20%，人工回滚耗时 10 分钟；同时平时无缺陷版本却屡屡误报回滚。

![金丝雀单靠低流量平均错误率拦不住长尾与高并发毒丸](assets/05-metastable-control-loops/fig-06.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「金丝雀跑满 5 分钟收了 3 万真实请求且全绿，为何一推全量就炸 20% 5xx？研发提议把金丝雀从 5 分钟拉长到 30 分钟，能拦住缺陷 B 吗？漏网的物理根因是什么？」
- **常见卡点**：把「全局流量比例」等同于「单机压力水位」。1% 流量（100 RPS）分摊到 2 台金丝雀 Pod，单机仅承压 50 RPS（生产一半），哪怕跑满 30 天也永远碰不到 80 RPS 锁死阈值 [[17]](https://sre.google/workbook/canarying-releases/)。
- **观测信号与第一动作**：
  1. 立刻走静态版本回滚把旧镜像切回 100%；随即对比 Canary 与全量崩溃期的单 Pod RPS（50 vs 100）、Mutex 阻塞耗时与连接池等待队列，直接戳穿单机负载失真。
  2. 否决「维持 1% 双 Pod 仅拉长时长」，将验证拆为两条独立防线：缺陷 B 靠单机负载对等甚至过载压测引爆，缺陷 A 靠足额样本与严谨序贯检验捕获。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「现场算出三个数：现有 3 万样本 1:1 对照漏放缺陷 A 的概率是多少、80% 功效要多少样本？平时频繁误回滚的统计学根因是什么？怎么在不放大全局爆炸半径下 30 秒引爆缺陷 B？」
- **方案对照**：
  - 统计功效穿帮：检测 +0.05% 增量达 80% 功效，1:1 对照每组需 78,390 样本（单样本对照已知基线亦需 35,737）。现有 30,000 样本功效仅 41.03%，漏放率高达 58.97%。
  - 频繁误回滚根因：10 个独立指标未校正叠加 $`\alpha = 0.05`$，单轮假阳性率即飙至 $`1 - 0.95^{10} = 40.13\%`$；叠加每 30 秒反复偷看 p 值（Peeking），误回滚几乎必然发生 [[19]](https://arxiv.org/abs/1512.04922)。
  - 压测对等与分环提速：缩为 1 台 Canary Pod 灌入 1.3% 流量（130 RPS，生产单机 1.3 倍），30 秒就地引爆缺陷 B，坏请求仅 780 次（烧 0.0060% 月度预算），较全量 10 分钟 1,200,000 次（烧 9.26%）爆炸半径收口 1,538.5 倍。130 RPS 凑齐 78,390 样本需 10.05 分钟；若分环扩至 Ring-1 5%（500 RPS 跑 5 台满载 Pod），仅需 2.61 分钟即达 80% 功效。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「若连 1.3% 真实用户也不允许趟并发毒丸的雷，且要拦截返回 200 OK 但金额算错的静默逻辑退化，发布护栏如何升级？」
- **根治架构**：
  - 生产流量影子镜像前置：在切入任何真实流量前，用网关将 1.3x 单机流量异步镜像至隔离 Canary Pod（写接口必须染色走沙箱/Mock 下游，严禁双写污染真实资金表），零用户损伤验证锁竞争、GC 与 P99。
  - mSPRT 始终有效序贯检验 + 正交指标收敛：用混合序贯概率比检验（mSPRT）替代固定样本检验 [[19]](https://arxiv.org/abs/1512.04922)，允许每 10–30 秒连续评估提前止损且全局严格守住 $`\alpha \le 0.05`$；阻断指标收敛至 3–4 个正交维度（5xx、P99、饱和度/锁等待、业务核心校验）。
  - 业务语义门禁与四环渐进：结合影子响应 Diff 与业务语义拨测堵住只看 5xx 的盲区（对照 2025 年 Anthropic 静默退化事故 [PM-22](https://zyaochen.github.io/outage-anatomy/22-anthropic-2025-silent-degrade/)），严格按 `影子 1.3x -> 1.3% 单机实流 -> 5% 单 AZ -> 25% -> 100%` 自动燃烧率门禁推进 [[18]](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/)。

### 信封背面算术

以下公式与 `spec/calc/05.py` 中 `drill_5_canary_statistical_power()` 实跑结果逐位一致。

1. **单机负载失真与 5 分钟样本量**：

$$\text{RPS}_{\text{prod/Pod}} = 100\text{ RPS}, \qquad \text{RPS}_{\text{canary/Pod}} = \frac{100}{2} = 50\text{ RPS} < 80\text{ RPS}$$

$$n_{5\text{m}} = 100 \times 300 = 30{,}000\;(H_0\text{ 期望错 } 30.0\text{ 次，}H_1\text{ 期望错 } 45.0\text{ 次})$$

2. **80% 功效所需样本量与 30,000 样本漏放率**（$`p_0 = 0.0010`$，$`p_1 = 0.0015`$，$`\bar{p} = 0.00125`$，$`z_{\alpha/2} = 1.9600`$，$`z_\beta = 0.8416`$）：

$$n_{\text{req,1s}} = 35{,}737\text{ 请求}, \qquad n_{\text{req,2s}} = \frac{\left(z_{\alpha/2}\sqrt{2\bar{p}(1-\bar{p})} + z_\beta\sqrt{p_0(1-p_0) + p_1(1-p_1)}\right)^2}{(p_1 - p_0)^2} = 78{,}390\text{ 请求/组}$$

$$\text{Power}(30{,}000) = 41.03\%, \qquad P_{\text{miss}} = 58.97\%, \qquad \text{FWER}_{10} = 1 - 0.95^{10} = 40.13\%$$

3. **单 Pod 1.3x 压测对等与爆炸半径收口**（30 天剩余 0.05% 变更错误预算 = $`12{,}960{,}000`$ 坏请求）：

$$\text{Bad}_{\text{prod,10m}} = 10{,}000 \times 600 \times 0.20 = 1{,}200{,}000\;(9.26\%\text{ 月度预算})$$

$$\text{Bad}_{\text{canary,30s}} = 130 \times 30 \times 0.20 = 780\;(0.0060\%\text{ 月度预算，缩小 } 1{,}538.5\times)$$

凑齐 78,390 样本耗时：130 RPS 需 $`603.0\text{ s}`$（$`10.05\text{ min}`$）；Ring-1 5%（$`500\text{ RPS}`$）仅需 $`156.8\text{ s}`$（$`2.61\text{ min}`$）。

```text
# spec/calc/05.py --json -> drill_5 复算输出
load distortion: prod 100 RPS/Pod vs canary 50 RPS/Pod (<80 RPS lock threshold)
sample size (+0.05% delta, 80% power): 1-sample=35,737; 1:1 2-sample=78,390
at n=30,000 (1% x 5m): power=41.03%, miss=58.97%; 10 uncorrected metrics FWER=40.13%
stressed 1-Pod canary (130 RPS): 30s blast=780 bad reqs (0.0060% budget) vs prod 10m=1,200,000 (9.26%) -> 1,538.5x smaller
time to 78,390 samples: 130 RPS -> 603.0s (10.05m); Ring-1 5% (500 RPS) -> 156.8s (2.61m)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 并发失真洞察 | 发现 1% 分摊给 2 Pod 后单机仅 50 RPS 避开 80 RPS 锁阈值。 | 否决拉长灰度时长，提出单 Pod 灌入 1.3x 负载做压力对等。 | 量化单机 30 秒引爆仅 780 坏请求（爆炸半径缩小 1,538.5 倍），并前置无损影子压测。 |
| 统计检验素养 | 指出 3 万样本对 0.05% 退化检出不足，多指标导致误回滚。 | 算出 1:1 需 78,390 样本（3 万仅 41.03% 功效）与 10 指标 FWER 40.13%。 | 识破反复偷看 p 值的 Peeking 陷阱，落地 mSPRT 始终有效检验与正交指标收敛。 |
| 渐进发布体系 | 提出 1% -> 5% -> 25% -> 100% 分环发布与自动回滚。 | 算出 Ring-1 5%（500 RPS）仅需 2.61 分钟凑齐达标样本。 | 构建「影子 1.3x + 单机压测 + mSPRT 分环 + 语义 Diff + 燃烧率中止」发布闭环。 |

### 致命反模式

- **反模式 1：给 1% 金丝雀起多台 Pod 均匀分流**。单机并发被稀释至生产的一半甚至三分之一，锁争用、连接池泄漏与内存拐点在灰度期全数隐身 [[17]](https://sre.google/workbook/canarying-releases/)。
- **反模式 2：用固定样本检验每 30 秒偷看十几个非正交指标**。假阳性率飙破 40%，最终逼得团队养成手动跳过自动分析门禁的习惯 [[19]](https://arxiv.org/abs/1512.04922)。
- **反模式 3：对非幂等写接口无染色直接镜像生产流量**。扣款与库存扣减若原样双发至生产存储，会直接造成双倍扣款与资金账务污染。

### 回归 SRE 正传

- [CTL-15｜金丝雀的统计判定：样本量与功效、SPRT 与 mSPRT 序贯检验、多重比较与偷看问题](https://zyaochen.github.io/sre-control/15-canary-sequential-testing/)：推导样本量、FWER 膨胀与 mSPRT 实现。
- [CTL-14｜渐进发布控制器](https://zyaochen.github.io/sre-control/14-progressive-delivery-controllers/) 与 [SRE-09｜变更是头号故障源](https://zyaochen.github.io/sre-runbook/09-change-management/)：落地分环模板与自动回滚护栏。
- [OBS-16｜变更感知与自动定界工程](https://zyaochen.github.io/sre-observability/16-change-aware-triage/) 与 [PM-22｜Anthropic 2025 静默劣化](https://zyaochen.github.io/outage-anatomy/22-anthropic-2025-silent-degrade/)：对照静默退化教训补齐业务语义门禁。

---

## 参考文献

[1] Nathan Bronson, Abutalib Aghayev, Aleksey Charapko, and Timothy Zhu, *Metastable Failures in Distributed Systems* (HotOS 2021), [链接](https://sigops.org/s/conferences/hotos/2021/papers/hotos21-s11-bronson.pdf)
[2] Lexiang Huang et al., *Metastable Failures in the Wild* (USENIX OSDI 2022), [链接](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)
[3] AWS Builders' Library, *Timeouts, retries, and backoff with jitter*, [链接](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
[4] AWS Builders' Library, *Using load shedding to avoid overload*, [链接](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)
[5] Google SRE Book, *Chapter 21: Handling Overload*, [链接](https://sre.google/sre-book/handling-overload/)
[6] Google SRE Book, *Chapter 22: Addressing Cascading Failures*, [链接](https://sre.google/sre-book/addressing-cascading-failures/)
[7] Kubernetes Documentation, *Horizontal Pod Autoscaling*, [链接](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
[8] KEDA Documentation, *Scaling Deployments*, [链接](https://keda.sh/docs/latest/concepts/scaling-deployments/)
[9] Slack Engineering, *Slack's Outage on January 4th 2021*, [链接](https://slack.engineering/slacks-outage-on-january-4th-2021/)
[10] Envoy Proxy Documentation, *Circuit Breaking*, [链接](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/circuit_breaking)
[11] Envoy Proxy Documentation, *Outlier Detection*, [链接](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/outlier)
[12] Envoy Proxy Documentation, *Slow Start Mode*, [链接](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/slow_start)
[13] Resilience4j Documentation, *CircuitBreaker*, [链接](https://resilience4j.readme.io/docs/circuitbreaker)
[14] gRPC Official Blog, *gRPC and Deadlines*, [链接](https://grpc.io/blog/deadlines/)
[15] Jeffrey Dean and Luiz André Barroso, *The Tail at Scale* (Communications of the ACM, 2013), [链接](https://research.google/pubs/the-tail-at-scale/)
[16] IETF RFC 8289, *Controlled Delay Active Queue Management*, [链接](https://datatracker.ietf.org/doc/html/rfc8289)
[17] Google SRE Workbook, *Canarying Releases*, [链接](https://sre.google/workbook/canarying-releases/)
[18] Argo Rollouts Documentation, *Analysis & Progressive Delivery*, [链接](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/)
[19] Ramesh Johari, Leo Pekelis, and David J. Walsh, *Always Valid Inference: Bringing Sequential Analysis to A/B Testing* (arXiv:1512.04922, 2015), [链接](https://arxiv.org/abs/1512.04922)
[20] Google SRE Workbook, *Managing Load*, [链接](https://sre.google/workbook/managing-load/)

---

上一篇：[DRILL-04](./04-cache-mq-streaming-overload.md) · [目录](./README.md) · 下一篇：[DRILL-06](./06-runtime-kernel-colocation.md)
