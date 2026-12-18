# DRILL-01｜全局容灾与边界｜多活切流、单元化路由与灰故障五题推演

> 全局容灾评审中最昂贵的错觉，是用静态平均利用率代替故障瞬态的排队拐点，用名义多活拓扑代替真实的物理故障域边界。决定一次跨可用区或跨地域切流是平稳渡劫还是全站雪崩的，往往在于 5 分钟内能否算清重试放大、连接粘滞、双写碰撞与资源池饥饿这四笔物理约束。

## 核心结论

本篇作为《SRE 架构评审与故障推演》的样板章，聚焦全局容灾与边界层的五道高频生产推演：同城三活切流容量墙、多租户 Cell 热点倾斜与洗牌分片、全球 DNS 排空失效、跨洋双写脑裂收敛，以及单可用区灰故障黑洞。这五道题浓缩了容灾架构评审中最常失手的五条物理红线：

- **静态稳定优先于故障时扩容**：单可用区故障切流叠加客户端重试与缓存冷启动，会在 30 秒内把日常看似宽裕的 60% 利用率推过 100% 容量墙。评审必须先验证不依赖控制面拉新机、仅靠存量资源加入口弃载与重试预算能否扛住瞬态峰值。
- **故障隔离靠组合数学，跨洲拆分忌违背光速**：一致性哈希只均摊租户数量，拦不住大租户突发导致的同 Cell 连坐。中小租户应通过 Shuffle Sharding 压低全连坐概率，头部大租户则应迁移至同区域 Dedicated Cell，强行跨洲打散只会让光速 RTT 直接击穿 P99 SLO。
- **切流排空不能单押权威 DNS 的低 TTL**：公网 ISP 最小 TTL 钳制、过期兜底策略与客户端 HTTP/2 长连接复用会让 5 分钟后的旧区域仍滞留近半数流量。完整排空必须把边缘 L7 主动断连（`GOAWAY`）与数据面 Anycast BGP 撤回或专线透传串联成闭环。
- **跨洋多活按实体不变量定界，追赶速率必须严格大于新写入速率**：全库强一致会被跨洋 RTT 拖死，全库 AP 加 LWW 则会在 2 分钟断缆中制造近百万美元级的静默财务敞口。必须区分强一致/配额桶、CRDT 与 LWW 边界，并为 CDC 回放预留正的净追赶带宽。
- **健康检查全绿加 200 OK 仍可拖垮全站连接池**：当单可用区因底层光模块丢包慢 8 倍而浅探针依然全绿时，按 Little 定律该区会吞掉上游 80% 在途并发槽位并饿死健康区。破局之道是用跨区延迟差分驱动被动异常摘除，并将 `max_ejection_percent` 卡在略大于单区占比而远小于半数的安全区间。

| 题号 | 场景命题 | 核心物理与排队约束 | 区分 Staff 级的关键判据 | 对应 SRE 正传 |
|---|---|---|---|---|
| 演练 1 | 同城三活切流余量评估 | 排队拐点、重试与冷启乘积放大 $`K = 1.3216`$、3 AZ vs 5 AZ 的 N+2 冗余比 | 先控重试预算与入口分级弃载保稳态，再用 5 AZ 分形拓扑降 N+2 成本 44.44% | SRE-10 / SRE-12 / CTL-06 / CTL-07 |
| 演练 2 | 跨洲 Cell 路由倾斜与大租户拆分 | 组合数 $`\binom{N}{k}`$ 重合率、扇出命中概率 $`1-(1-p)^m`$、跨洲 RTT 95 ms | 区分中小租户洗牌隔离与头部租户同区 Dedicated Cell，算清跨洲读带宽与 P99 墙 | SRE-03 / SRE-12 / NET-12 / DATA-11 |
| 演练 3 | 全球 DNS 切流排空失效 | 递归解析器最小 TTL 钳制、RFC 8767 Serve-Stale、长连接指数衰减 $`e^{-t/\tau}`$ | 拆出 DNS 与长连接两层滞留，组合 `GOAWAY` + Anycast 撤回或 0.82 Gbps 边缘透传 | SRE-13 / NET-04 / NET-11 / PM-01 |
| 演练 4 | 跨区域多活双写脑裂收敛 | 热 Key 泊松双边碰撞 $`p^2`$、时钟漂移误判、CDC 净追赶速率 $`R_{\text{cdc}}-W`$ | 按实体不变量三分类定界，识破限速低于写入速率导致永久裂脑的陷阱 | DATA-13 / DATA-07 / DATA-23 / PM-11 |
| 演练 5 | 单可用区灰故障黑洞 | Little 定律 $`N = Q \cdot L`$ 并发膨胀、双峰混合 P99、异常摘除上限共振 | 拒绝深探针连坐，用跨区延迟差分 + 35% 摘除上限区分单区灰故障与公共依赖慢 | CTL-08 / CTL-02 / NET-16 / PM-22 |

![全局容灾五类评审失手点都源于忽略物理与排队边界](assets/01-multi-region-cell-failover/fig-01.svg)

---

## 演练 1 · 同城三活切流余量评估：日常 60% 利用率为何切流即崩

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/01.py` 复算）：

- **拓扑与容量基线**：核心交易网关部署在同城 3 个物理隔离的可用区（AZ-A、AZ-B、AZ-C），后接本地只读缓存与同城多数派存储。晚高峰全站总流量 $`Q_0 = 180{,}000\text{ RPS}`$，每 AZ 日常峰值承接 $`60{,}000\text{ RPS}`$。单 AZ 经全链路压测确认的物理饱和上限为 $`C_{\text{az}} = 100{,}000\text{ RPS}`$（三区名义总容量 $`300{,}000\text{ RPS}`$），日常峰值利用率 $`\rho_0 = 60\%`$。等效基础服务时间 $`S = 8\text{ ms}`$，稳态安全利用率红线 $`\rho_{\text{safe}} = 80\%`$（单 AZ 稳态安全承载 $`80{,}000\text{ RPS}`$）。
- **SLO 与容灾目标**：可用性 SLO 为 99.99%（30 天错误预算 4.32 分钟），端到端 P99 $`\le 120\text{ ms}`$。容灾要求单 AZ 彻底失联时实现 N+1 静态稳定切换，不依赖云控制面临时扩容拉新机 [[1]](https://aws.amazon.com/builders-library/static-stability-using-availability-zones/)。
- **评审矛盾**：业务方认为日常利用率仅 60%、总容量 30 万远大于 18 万峰值，足以轻松扛住单 AZ 故障。本次演练模拟 AZ-C 因供电与光缆双重中断整体掉线；同时合规侧要求下季度论证 N+2（一区检修排空期间另一区突发宕机仍不降级）的最低成本方案。

![三活切流撞穿容量墙时应先控重试弃载而非盲目扩机](assets/01-multi-region-cell-failover/fig-02.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「晚高峰 20:05，AZ-C 断联，GSLB 在 30 秒内将 6 万 RPS 均摊给 AZ-A 和 AZ-B。40 秒内两区 CPU 直接打满 100%，网关队列暴涨，全站 503 飙至 35%。业务方质问：两区合计 20 万容量，全站才 18 万流量，为什么会直接雪崩？你前 5 分钟先看哪三个指标，第一刀砍向哪里？」
- **常见卡点**：初级工程师往往停留在静态除法，第一反应是触发 HPA 或申请紧急扩容，或怀疑 GSLB 切流不均。前者违背静态稳定原则——区域故障时控制面扩容耗时 5–15 分钟甚至因同域拥塞失败 [[1]](https://aws.amazon.com/builders-library/static-stability-using-availability-zones/)；后者忽视了切流瞬态叠加的两股隐形放大力。
- **观测信号与第一动作**：
  1. 锁定三组信号：入口新建请求率与客户端重试标记占比（核验重试放大）；目标区本地缓存命中率跌落与单请求 CPU 耗时增量（核验冷启动折损）；网关等待队列长度与按业务优先级拆分的流量占比。
  2. 第一刀直落入口边界：立刻收紧全局客户端重试预算至 5% 以内并开启退避抖动，切断超时与重试的正反馈 [[3]](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) [[4]](https://sre.google/sre-book/handling-overload/)；同时在最外层执行分级弃载（Load Shedding），果断拒载 20% 低优先级请求（历史账单导出、非实时推荐、后台同步查询），把核心交易稳在安全水位内 [[2]](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「产品总监拒绝在大促期间丢弃任何 20% 流量，且旧版 App 短期改不掉重试逻辑——切流瞬时重试放大 1.18 倍、缓存冷启导致单请求 CPU 上涨 12% 是既成事实。请现场算出：零弃载硬扛 N+1 并守住 80% 红线要买多少机器？如果财务零增量预算，你的折中技术契约怎么定？」
- **方案对照**：
  - 纯硬件兜底路线：在 1.18 倍重试与 1.12 倍冷启叠加下，单 AZ 瞬时等效负载冲到 118,944 RPS。要守住 80% 安全线，单 AZ 必须扩容至 148,680 RPS，三区总容量膨胀至 446,040 RPS，需多买 48.68% 的常备机器，且日常峰值利用率被迫压低到 40.36%。
  - 零增量预算契约路线：通过网关入口 20% 分级弃载（留存 80% 核心流量）加服务端显式过载码配合 SDK 5% 重试预算 [[4]](https://sre.google/sre-book/handling-overload/)，切流前 3 分钟单 AZ 瞬时负载被钉死在 84,672 RPS（利用率 84.67%，远低于 100% 崩溃壁垒），待 3 分钟热 Key 缓存预热完成后回落至 75.60% 稳态安全区，净省 146,040 RPS 常备冗余。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「合规要求明年核心交易升格为 N+2（检修排空一区时再掉一区，仍 100% 承接 18 万峰值且利用率不超 80%）。你会直接在现有 3 AZ 上堆硬件，还是改拓扑？」
- **根治架构**：
  - 拓扑分形打破 N+2 成本魔咒：在 3 AZ 下做 N+2，最坏只剩 1 AZ 存活，总容量需 675,000 RPS（日常利用率仅 26.67%）。若拆分为 5 AZ（或 5 个独立故障域 Cell），失 2 留 3，单 AZ 只需 75,000 RPS，总容量降至 375,000 RPS（日常利用率 48.00%），硬件总量直接节省 44.44%。
  - 消除冷启动与盲区：建立跨 AZ 轻量级 Top 1% 热 Key 元数据异步广播与后台预拉取，把冷启系数压到 1.03 以内；坚持晚高峰真流量季度切流演练，绝不拿凌晨低峰演练当验收依据 [[5]](https://sre.google/sre-book/addressing-cascading-failures/)。

### 信封背面算术

以下公式与 `spec/calc/01.py` 中 `drill_1_tri_az_headroom()` 实跑结果逐位一致。

1. **日常与理想切流的等效响应延迟跃升**（等效单槽服务时间 $`S = 8\text{ ms}`$，M/M/1 总响应耗时含服务与排队 $`W(\rho) = S / (1 - \rho)`$）：

$$W_{\text{daily}} = \frac{8}{1 - 0.60} = 20.0\text{ ms}, \qquad W_{\text{fail,ideal}} = \frac{8}{1 - 0.90} = 80.0\text{ ms}$$

哪怕零重试零冷启，利用率从 60% 升至 90% 已让总响应延迟放大 4 倍（纯排队等待时间 $`\rho S / (1 - \rho)`$ 更从 12.0 ms 暴涨 6 倍至 72.0 ms）。

2. **叠加重试与冷启动后的容量墙击穿**（$`K = 1.18 \times 1.12 = 1.3216`$）：

$$Q_{\text{eff}} = \frac{Q_0}{N - 1} \cdot K = 90{,}000 \times 1.3216 = 118{,}944.0\text{ RPS}, \qquad \rho_{\text{eff}} = 118.94\% > 100\%$$

到达率超出单 AZ 物理上限，队列以每秒 $`18{,}944`$ 个请求线性发散，仅 30 秒就堆积 $`568{,}320`$ 个等待请求，彻底击穿内存与连接池。

3. **硬扛 N+1 与护栏兜底容量反推**：

$$C_{\text{az,req}}(N+1) = \frac{180{,}000 \times 1.3216}{2 \times 0.80} = 148{,}680.0\text{ RPS}, \qquad C_{\text{total}} = 446{,}040.0\text{ RPS}\;(+48.68\%)$$

此时日常最高利用率上限仅 $`60{,}000 / 148{,}680 = 40.36\%`$。启用 5% 重试预算与 20% 入口弃载后：

$$Q_{\text{eff,mit}} = \frac{180{,}000 \times 0.80}{2} \times 1.05 \times 1.12 = 84{,}672.0\text{ RPS}\;(\rho = 84.67\%)$$

缓存预热后回落至 $`72{,}000 \times 1.05 / 100{,}000 = 75.60\%`$，省下 $`146{,}040.0\text{ RPS}`$ 常备容量。

4. **N+2 拓扑对比（稳态 $`K=1`$，$`\rho_{\text{safe}} = 0.80`$）**：

$$C_{\text{total}}(3\text{ AZ}) = 3 \times \frac{180{,}000}{1 \times 0.80} = 675{,}000\text{ RPS}, \qquad C_{\text{total}}(5\text{ AZ}) = 5 \times \frac{180{,}000}{3 \times 0.80} = 375{,}000\text{ RPS}\;(-44.44\%)$$

```text
# spec/calc/01.py --json -> drill_1 复算输出
rho_daily=0.60 (W=20.0ms) -> ideal_fail=0.90 (W=80.0ms)
k_amp=1.3216 -> q_eff=118,944.0 RPS (118.94%, 30s backlog=568,320)
N+1 hard: 148,680/AZ, total 446,040 (+48.68%, daily_max=40.36%)
N+1 guarded: transient 84,672 (84.67%), warm 75.60% (saves 146,040 RPS)
N+2: 3 AZ=675,000 (26.67%) vs 5 AZ=375,000 (48.00%, saves 44.44%)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 瞬态故障定界 | 指出 60% 切流后达 90% 已破 80% 红线，否定「20 万大于 18 万即安全」的静态直觉。 | 识别重试放大与缓存冷启动两股乘数，定性指出等效负载将冲破 100% 物理上限。 | 5 分钟内手算 1.3216 倍综合放大与每秒 18,944 队列斜率，量化 30 秒 56.8 万积压的崩溃时限。 |
| 应急止血策略 | 提出限流保核心接口，警惕不靠 HPA 救急。 | 明确「先控 5% 重试预算 + 再做 20% 分级弃载」顺序，区分 3 分钟预热窗与稳态水位。 | 把弃载点精确前置到最外层网关，配合服务端过载错误码与 SDK 抖动退避切断重试共振。 |
| 长期容量规划 | 知道需增加常备冗余满足 N+1 / N+2。 | 反推出硬扛 N+1 需扩容 48.68%（日常利用率 40.36%），对比护栏省下的 14.6 万 RPS。 | 用拓扑分形算出 5 AZ 做 N+2 比 3 AZ 省 44.44% 硬件，并设计热 Key 预热与高峰期常态演练。 |

### 致命反模式

- **反模式 1：以总容量大于总流量替代静态稳定余量评估**。30 万名义容量承接 18 万峰值在稳态看似宽裕，但单 AZ 宕机直接削去 1/3 容量，叠加瞬态放大后迅速跨过 100% 拐点进入亚稳态——即便故障区恢复，积压队列与重试也会持续锁死服务 [[5]](https://sre.google/sre-book/addressing-cascading-failures/)。
- **反模式 2：在故障切流期依赖自动扩缩容救火**。2021 年 12 月 AWS us-east-1 网络拥塞事故中，该区域的内部网络抖动反而触发大规模自动扩缩容请求，加剧拥塞与控制面过载（见 [PM-08](https://zyaochen.github.io/outage-anatomy/08-aws-useast1-2021-network-auto/)）。容灾必须遵循静态稳定：设计故障范围内不依赖控制面拉新机 [[1]](https://aws.amazon.com/builders-library/static-stability-using-availability-zones/)。
- **反模式 3：只在凌晨低峰跑切流演练**。凌晨流量仅为晚高峰的 20%，三切二后利用率从 12% 升至 18%，排队延迟全无感。此类演练只测通了路由开关，对 80%–120% 临界区的容量墙、冷启与重试风暴毫无检验力。

### 回归 SRE 正传

- [SRE-10｜容量与过载：排队论、利用率与压测](https://zyaochen.github.io/sre-runbook/10-capacity-overload/)：推导利用率拐点、M/M/c 排队延迟曲线与全链路压测红线。
- [CTL-06｜弃载：自适应 LIFO 与 CoDel、优先级与按成本弃载](https://zyaochen.github.io/sre-control/06-load-shedding/) 与 [CTL-07｜重试预算与截止时间传播](https://zyaochen.github.io/sre-control/07-retry-budget-deadline/)：落地边缘分级弃载与全局重试预算。
- [CTL-20｜全局切流作为控制器](https://zyaochen.github.io/sre-control/20-global-traffic-shift-control/) 与 [PM-08｜AWS us-east-1 2021 内部网络拥塞](https://zyaochen.github.io/outage-anatomy/08-aws-useast1-2021-network-auto/)：剖析切流速率与扩缩容反噬教训。

---

## 演练 2 · 跨洲 Cell 路由倾斜与大租户热点拆分：洗牌分片与跨区读放大

### 场景与约束简报

以下为本次单元化路由评审的推演场景与示意参数（所有数值均可由 `spec/calc/01.py` 复算）：

- **单元化拓扑与路由**：多租户 SaaS 平台在核心区域部署 $`N = 16`$ 个独立 Cell（各自包含应用、缓存与数据库分片），承载 $`10{,}000`$ 家企业租户。单 Cell 物理满载 $`20{,}000\text{ RPS}`$，稳态安全线 $`16{,}000\text{ RPS}`$。网关按一致性哈希将每租户静态映射到 1 个 Cell；日常总流量 $`160{,}000\text{ RPS}`$，每 Cell 均摊 $`10{,}000\text{ RPS}`$ 与 625 家租户。
- **突发热点事件**：大租户 T-Big 未报备开启全球闪购，单户流量从 $`2{,}000\text{ RPS}`$ 暴涨至 $`24{,}000\text{ RPS}`$，将宿主 Cell-03 推至 $`32{,}000\text{ RPS}`$（物理上限的 1.60 倍），连坐同单元内其余 624 家无辜租户（连同肇事户 625 家占全平台 6.25%，无辜租户占 6.24%）全部不可用。
- **评审争议**：研发提出两套改动方案——方案甲主张把 16 个 Cell 合并成 4 个 4-Cell 大集群以「池化削峰」；方案乙主张把 T-Big 按用户地域拆散到 US-East 与 EU-West 两个跨洲 Cell（本区聚合查询基线 P99 $`15\text{ ms}`$、本区 RTT $`4\text{ ms}`$，跨洲单次附加 RTT $`95\text{ ms}`$），但租户后台存在大量聚合查询（每次扇出 $`m = 4`$ 路子请求，预计 $`p_{\text{cross}} = 25\%`$ 命中跨洲分片，单响应 $`16\text{ KiB}`$），端到端 SLO 要求 P99 $`\le 50\text{ ms}`$。

![洗牌分片把单租户毒丸的全连坐概率压低至 0.83%](assets/01-multi-region-cell-failover/fig-03.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「T-Big 已把 Cell-03 打到 32,000 RPS，624 家租户工单爆炸，另外 15 个 Cell 利用率全在 50% 左右。前 5 分钟怎么先把 624 家无辜租户救出来？能不能立刻改哈希表把 Cell-03 一半租户在线迁走？」
- **常见卡点**：部分候选人提出给 Cell-03 主库紧急扩容或在线搬迁无辜租户。有状态单元扩容与跨单元迁库耗时数十分钟以上，远水救不了近火；而放开动态路由扩散则会把毒丸流量泄洪到相邻健康单元。
- **观测信号与第一动作**：
  1. 锁定三组信号：路由网关按 `tenant_id` 维度的 Top-10 流量与错误率榜单；Cell-03 内部数据库连接池与 CPU 的租户占用分布；T-Big 的合同配额与网关租户级令牌桶状态。
  2. 第一刀直落无状态路由层：立即对单一肇事租户 T-Big 启用租户级硬限流，将其配额临时压至 8,000 RPS，10 秒内把 Cell-03 压回 16,000 RPS 安全线以下，先让 624 家合规租户全面恢复，再与大客户对齐独立扩容计划 [[7]](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/reducing-scope-of-impact-with-cell-based-architecture.html)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「方案甲要把 16 Cell 合成 4 个 80,000 RPS 大池子，说 24,000 RPS 根本打不爆；你如何反驳？如果改用 Shuffle Sharding（16 选 2），能把全连坐降到多少？再算清方案乙跨洲拆大租户对 50 ms P99 SLO 和跨洋带宽的冲击。」
- **方案对照**：
  - 否决方案甲（大池化扩大爆炸半径）：面对触发慢 SQL 或 OOM 的毒丸租户，4 集群静态池化会把任意两租户共享故障域的概率从 6.25% 放大到 25.0%（2,500 家全灭），属于用故障隔离换局部弹性 [[6]](https://aws.amazon.com/builders-library/workload-isolation-using-shuffle-sharding/)。
  - 采用 Shuffle Sharding 隔离中小租户：从 $`N = 16`$ 个工作单元中为每租户随机抽取 $`k = 2`$ 个专属单元，组合数达 $`\binom{16}{2} = 120`$。毒丸租户打垮其名下 2 个单元时，其他租户完全重合（2 单元全灭）的概率降至 0.8333%（期望仅 83.33 家）；其余 23.33% 仅重合 1 单元的租户（含全重合在内至少重合 1 单元共 24.17%）可由另一个健康单元零中断兜底 [[6]](https://aws.amazon.com/builders-library/workload-isolation-using-shuffle-sharding/)。扩展到 $`N = 32, k = 4`$ 时组合数为 35,960，全连坐率仅 0.00278%（期望 0.28 家）。
  - 否决方案乙（跨洲扇出撞穿光速墙）：4 路扇出、单路 25% 跨洲概率下，68.36% 的聚合请求至少命中 1 次 95 ms 跨洲读，端到端 P99 下界跌至 110 ms（击穿 50 ms SLO），且单租户净占 3.15 Gbps 跨洋专线带宽。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「既然大租户既不能留在共享 Cell 连坐邻居，也不能跨洲拆散击穿 SLO，长期的 Cell 体系、路由层与租户迁移通道该怎么建？」
- **根治架构**：
  - 双层 Cell 体系：中小租户落入共享池，无状态与只读层采用 Shuffle Sharding，有状态存储采用小 Cell 硬封顶（租户数与数据量达阈值即建新 Cell 而非垂直撑大）[[7]](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/reducing-scope-of-impact-with-cell-based-architecture.html)；单户峰值超单 Cell 安全线 20%（如 3,200 RPS）的大租户，提前迁入同区域独立专属 Cell（Dedicated Cell），在同城多 AZ（RTT 1–2 ms）内做水平扩展。
  - 静态稳定薄路由层：租户到 Cell 的映射表推送到边缘路由器本地内存与磁盘快照，严禁每次请求同步查全局控制面库，避免控制面抖动导致 16 个 Cell 同时失联。
  - 常态化租户搬家管道：建设基于 CDC 双写对账的自动化大象租户迁出流水线，每季度用测试租户在生产实跑一次，保证真遇大促热点时分钟级无感迁移。

### 信封背面算术

以下公式与 `spec/calc/01.py` 中 `drill_2_cell_shuffle_sharding()` 实跑结果逐位一致。

1. **单 Cell 过载与静态池化连坐**：

$$Q_{\text{Cell-03}} = (10{,}000 - 2{,}000) + 24{,}000 = 32{,}000\text{ RPS} = 1.60 \times 20{,}000\text{ RPS}$$

单 Cell 连坐 624 家；合并成 4 大集群后，单毒丸连坐率升至 $`1/4 = 25.00\%`$（2,500 家）。

2. **Shuffle Sharding 组合重合概率**：

对 $`N = 16, k = 2`$：

$$\binom{16}{2} = 120, \qquad P_{\text{full}}(16,2) = \frac{1}{120} \approx 0.8333\%\;(\text{期望 } 83.33\text{ 家})$$

$$P_{\ge 1}(16,2) = 1 - \frac{\binom{14}{2}}{\binom{16}{2}} = 1 - \frac{91}{120} \approx 24.17\%, \qquad P_{=1}(16,2) = \frac{\binom{2}{1}\binom{14}{1}}{\binom{16}{2}} = \frac{28}{120} \approx 23.33\%$$

扩容至 $`N = 32, k = 4`$：

$$\binom{32}{4} = 35{,}960, \qquad P_{\text{full}}(32,4) = \frac{1}{35{,}960} \approx 0.00278\%\;(\text{期望 } 0.28\text{ 家})$$

共享至少 2 个单元的概率为 $`\left[\binom{4}{2}\binom{28}{2}+\binom{4}{3}\binom{28}{1}+\binom{4}{4}\right]/35{,}960 = 2{,}381/35{,}960 \approx 6.62\%`$。

3. **跨洲 4 路扇出命中率、P99 墙与带宽**：

$$P_{\text{any\_cross}} = 1 - (1 - 0.25)^4 = 68.36\%, \qquad \text{P99}_{\text{cross}} \ge 15 + 95 = 110\text{ ms}$$

跨洲子请求 $`24{,}000 \times 4 \times 0.25 = 24{,}000\text{ RPS}`$，每响应 $`16\text{ KiB} = 16{,}384\text{ B}`$：

$$B_{\text{cross}} = \frac{24{,}000 \times 16{,}384 \times 8}{10^9} = 3.1457\text{ Gbps}$$

```text
# spec/calc/01.py --json -> drill_2 复算输出
Cell-03 spike=32,000 RPS (1.60x), collateral=624; static 4-cluster=25.0% (2,500)
Shuffle (16,2): C=120, P_full=0.8333% (83.33), P_eq1=23.33%, P_ge1=24.17%
Shuffle (32,4): C=35,960, P_full=0.00278% (0.28), P_ge2=6.62%
Cross-continent (m=4, p=0.25): P_any=68.36%, subreq=24,000 RPS, BW=3.1457 Gbps, P99>=110 ms
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 紧急止血定界 | 快速定位单一肇事租户 T-Big，提出在入口限流保护同单元邻居。 | 明确限流必须落到无状态路由层，当场否定在线迁 624 家租户或紧急扩主库。 | 建立租户配额契约与公平队列隔离，防止被限流大客户通过暴力重试反噬路由层。 |
| 隔离组合算术 | 知道大池化会放大爆炸半径，了解 Cell 与 Shuffle Sharding 概念。 | 现场手算 $`\binom{16}{2}=120`$ 与 0.83% 全连坐率，量化压过静态 4 集群 25% 爆炸面。 | 清晰区分 Shuffle Sharding 适用于无状态/只读副本层，有状态单主层需配合小 Cell 封顶与 Dedicated Cell。 |
| 跨洲物理边界 | 意识到跨洲拆大租户会拖慢延迟、推高专线费用。 | 算出 68.36% 跨洲扇出命中、110 ms P99 下界与 3.15 Gbps 专线消耗。 | 给出同区多 AZ Dedicated Cell + 静态薄路由表 + 常态化 CDC 租户搬家管道的完整方案。 |

### 致命反模式

- **反模式 1：为提升平均利用率把独立 Cell 合并成超级大池**。省下 10% 的容量碎片，却把单次配置失误、慢 SQL 毒丸或未报备大促的爆炸半径从 6.25% 放大至 25%–50% [[7]](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/reducing-scope-of-impact-with-cell-based-architecture.html)。
- **反模式 2：让无状态路由层实时依赖集中式映射数据库**。一旦路由元数据控制面抖动，原本隔离的 16 个 Cell 会同时拒绝转发，单元化隔离形同虚设。
- **反模式 3：忽视扇出倍率把单租户强行跨洲打散**。25% 的单次跨洲概率经 4 路扇出放大成 68.36% 的端到端拖尾，跨地域部署必须遵循整租户亲和（Locality Affinity），避免高频在线事务跨洋拼接。

### 回归 SRE 正传

- [SRE-03｜可用性的乘法、冗余的加法：故障域、相关故障与爆炸半径](https://zyaochen.github.io/sre-runbook/03-failure-domains/)：建立故障域隔离与相关故障定量框架。
- [SRE-12｜多活与单元化：从主备到 cell 架构](https://zyaochen.github.io/sre-runbook/12-multi-active-cells/) 与 [NET-12｜多活与跨地域网络：光速时延下限、同城双活、异地单元化与流量逃逸](https://zyaochen.github.io/sre-network/12-multi-dc-ha/)：详解 Cell 封顶、薄路由层与光速下限。
- [DATA-11｜水平分片与无锁变更：一致性哈希与双写迁移](https://zyaochen.github.io/sre-data/11-sharding-online-ddl/)：提供大租户无损迁出至独立 Cell 的双写对账规范。

---

## 演练 3 · 全球 DNS 切流排空失效：低 TTL 幻觉、长连接粘滞与 Anycast 收敛

### 场景与约束简报

以下为本次全球流量排空推演的场景与示意参数（所有数值均可由 `spec/calc/01.py` 复算）：

- **全球接入与目标**：全球核心 API 平台在 Region-US 与 Region-EU 双活部署，采用权威 GeoDNS 按权重调度。为满足单区故障 5 分钟排空（残余流量 $`< 5\%`$）的 RTO 目标，权威 DNS 记录的 TTL 设为 $`T_{\text{auth}} = 60\text{ s}`$。
- **协议与解析器画像**：Region-EU 晚高峰承载 $`Q_0 = 100{,}000\text{ RPS}`$，其中 $`\beta = 70\%`$ 走 HTTP/2 与 gRPC 长连接复用（未设 `max_connection_age`，自然断连呈均值 $`\tau_{\text{conn}} = 600\text{ s}`$ 的指数分布），30% 为短连接。公网递归解析器对 TTL 的真实遵守分布为三档（示意观测）：$`w_1 = 60\%`$ 遵守 60 秒；$`w_2 = 25\%`$ 被 ISP 递归解析器钳制最小 TTL 至 $`300\text{ s}`$；$`w_3 = 15\%`$ 受企业代理、旧版 JVM 缓存及 RFC 8767 Serve-Stale 影响，有效刷新周期达 $`1{,}800\text{ s}`$ [[8]](https://datatracker.ietf.org/doc/html/rfc1035) [[9]](https://datatracker.ietf.org/doc/html/rfc8767)。
- **演练失灵现象**：值班员于 $`t = 0`$ 将 Region-EU 权重置 0，预期 60 秒归零；实测 $`t = 60\text{ s}`$ 仍留 73.69% 流量，$`t = 300\text{ s}`$（5 分钟 RTO 到点）仍留 46.21%（超 4.6 万 RPS），$`t = 900\text{ s}`$ 依然滞留近 18%。

![仅调低 DNS TTL 在 5 分钟后仍留存 46.21% 滞留流量](assets/01-multi-region-cell-failover/fig-04.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「演练已过 2 分钟，60 秒 TTL 过期两轮，Region-EU 仍留着近六成流量。网络组说权威 DNS 早已全球生效，业务组问能不能直接关停旧集群逼客户端重查 DNS。前 5 分钟怎么定界主因，能不能直接停服？」
- **常见卡点**：两个典型误区——一是把权威 TTL 继续压到 5 秒（管不住已钳制 TTL 的 ISP，反把权威查询 QPS 放大 12 倍）；二是粗暴停服或掐端口，导致存量长连接和 1,800 秒缓存期的客户端瞬间大面积 502 与重试风暴。
- **观测信号与第一动作**：
  1. 锁定三组信号：对比 Region-EU 边缘网关的新建 TCP/TLS 连接速率与存量复用连接 RPS（若新建连接已降而总 RPS 粘滞，即长连接主因）；分析权威 DNS 命中日志的客户端 ASN 分布；核查边缘网关 `max_connection_age` 与 HTTP/2 `GOAWAY` 发送计数。
  2. 第一刀执行优雅连接排空：严禁暴力关停后端，在确认 Region-US 容量就绪后，于 Region-EU 边缘网关分批发送带 5–15 秒随机抖动的 HTTP/2 `GOAWAY` 帧，对 HTTP/1.1 注入 `Connection: close`，在 30 秒内平滑驱离 70% 长连接流量而不引发 TLS 握手惊群 [[11]](https://sre.google/sre-book/load-balancing-frontend/)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「`GOAWAY` 切断了长连接，但到了 5 分钟死线，监控上仍有 12.50%（12,500 RPS）顽固流量不断新建 TCP 连接打进 Region-EU，因为背后解析器强行钳制了 1,800 秒 TTL。后端数据库马上要维护，按每响应 8 KiB 计，这 12,500 RPS 怎么无损排走，要多少专线带宽？」
- **方案对照**：
  - Anycast VIP 架构：先做 L7 `GOAWAY` 软排空，再由边界路由器撤回 Region-EU 的 BGP 路由通告（RFC 4786）[[10]](https://datatracker.ietf.org/doc/html/rfc4786)。全球骨干路由器在 30–90 秒内自动收敛，将所有仍解析到该 IP 的顽固客户端流量牵引至 Region-US，彻底绕过 DNS TTL 违约。
  - Unicast VIP 架构：将 Region-EU 极简边缘代理与后端数据库故障域解耦，由边缘层把这 12,500 RPS 经跨洋专线透明反向代理至 Region-US。每响应 8 KiB 仅耗 0.8192 Gbps 专线带宽，代价是这 12.5% 用户临时增加一次跨洋 RTT，却换来业务面 90 秒内 100% 零错误排空。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「如何重构全球流量调度，既把常规排空压进 90 秒，又杜绝 BGP 撤回像 Meta 2021 年那样把运维通道和权威 DNS 一并锁死？」
- **根治架构**：
  - 三层协同排空：网关常态化配置带抖动的 `max_connection_age`（180–300 秒）与可编程 `GOAWAY` 开关；切流控制采用独立于日常部署控制面的数据面静态路由开关（如 AWS Route 53 ARC 路由控制理念）[[12]](https://docs.aws.amazon.com/r53recovery/latest/dg/what-is-route53-recovery.html)；维护走「DNS 置零 + GOAWAY + 边缘专线透传」，整区硬断网由 BGP 健康探针自动撤回。
  - BGP 防自锁红线：2021 年 10 月 Meta 全球断联近 6 小时的关键机理是骨干变更撤回 BGP 后连带使权威 DNS 不可达并锁死内部修复通道 [[20]](https://engineering.fb.com/2021/10/05/networking-traffic/outage-details/)（见 [PM-01](https://zyaochen.github.io/outage-anatomy/01-meta-2021-bgp-lockout/)）。架构上必须把权威 DNS 与业务 BGP 故障域完全隔离，并给自动 BGP 撤回加上全局最低存活区域数护栏（Fail-Closed Floor）。

### 信封背面算术

以下公式与 `spec/calc/01.py` 中 `drill_3_dns_drain_stickiness()` 实跑结果逐位一致。

1. **三档 DNS 解析器残余比例**（缓存剩余寿命在 $`[0, \text{TTL}_i]`$ 均匀分布）：

$$R_{\text{dns}}(t) = \sum_{i=1}^{3} w_i \cdot \max\left(0, 1 - \frac{t}{\text{TTL}_i}\right)$$

- $`t = 60\text{ s}`$：$`R_{\text{dns}}(60) = 0 + 0.25 \times \frac{240}{300} + 0.15 \times \frac{1740}{1800} = 34.50\%`$；
- $`t = 300\text{ s}`$：$`R_{\text{dns}}(300) = 0.15 \times \frac{1500}{1800} = 12.50\%`$；
- $`t = 900\text{ s}`$：$`R_{\text{dns}}(900) = 0.15 \times \frac{900}{1800} = 7.50\%`$。

2. **叠加长连接粘滞后的总残余流量**（$`\beta = 0.70, \tau_{\text{conn}} = 600\text{ s}`$）：

$$R_{\text{total}}(t) = \beta \cdot e^{-t/\tau_{\text{conn}}} + (1 - \beta) \cdot R_{\text{dns}}(t)$$

- $`t = 60\text{ s}`$：$`0.70 \times 90.48\% + 0.30 \times 34.50\% = 73.69\%`$（73,688.6 RPS）；
- $`t = 300\text{ s}`$：$`0.70 \times 60.65\% + 0.30 \times 12.50\% = 46.21\%`$（46,207.1 RPS，距 5% 目标差 9 倍）；
- $`t = 900\text{ s}`$：$`0.70 \times 22.31\% + 0.30 \times 7.50\% = 17.87\%`$（17,869.1 RPS）。

3. **`GOAWAY` 排空长连接后的边缘专线兜底带宽**（$`t = 300\text{ s}`$ 残余 $`12{,}500\text{ RPS}`$，单响应 $`8\text{ KiB} = 8{,}192\text{ B}`$）：

$$B_{\text{proxy}} = \frac{12{,}500 \times 8{,}192 \times 8}{10^9} = 0.8192\text{ Gbps}$$

```text
# spec/calc/01.py --json -> drill_3 复算输出
t=60s:  DNS=34.50%, Conn=90.48% -> Total=73.69% (73,688.6 RPS) | post-GOAWAY: 34,500.0 RPS
t=300s: DNS=12.50%, Conn=60.65% -> Total=46.21% (46,207.1 RPS) | post-GOAWAY: 12,500.0 RPS
t=900s: DNS=7.50%,  Conn=22.31% -> Total=17.87% (17,869.1 RPS) | post-GOAWAY:  7,500.0 RPS
Proxy bandwidth at t=300s (8 KiB/req): 0.8192 Gbps
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 根因拆解 | 知道公网存在忽略低 TTL 的解析器，且长连接不会主动重查 DNS。 | 通过对比新建连接率与总 RPS 秒级定界长连接粘滞，拆出两层残余。 | 结合 RFC 1035 与 RFC 8767 解释 5 秒超低 TTL 的反噬效应，现场算出 5 分钟 46.21% 滞留构成。 |
| 排空执行 | 提出优雅断开旧连接而非暴力关停后端。 | 给出带抖动的 HTTP/2 `GOAWAY` 与 `Connection: close` 分批驱离，避免重连惊群。 | 串联「先 L7 `GOAWAY` 软排空、再 L3 Anycast BGP 撤回或 0.82 Gbps 边缘透传」的两段式收敛。 |
| 防自锁设计 | 指出切流工具不能部署在待排空的故障区。 | 提出采用独立数据面路由控制（Route 53 ARC 模式）保障切流链路存活。 | 援引 Meta 2021 复盘，隔离权威 DNS 与业务 BGP 故障域，并设置自动撤回的最低存活区域护栏。 |

### 致命反模式

- **反模式 1：把权威 DNS TTL 盲目压低到 5 秒**。既管不住强制钳制 300s/1800s 的递归解析器，又把权威查询量放大 12 倍；一旦权威 DNS 过载超时，RFC 8767 Serve-Stale 反而会延长过期记录留存，令排空更慢 [[9]](https://datatracker.ietf.org/doc/html/rfc8767)。
- **反模式 2：未发 `GOAWAY` 直接撤回 BGP 或暴力停服**。数百万活跃 HTTP/2 与 gRPC 连接瞬间被硬重置，不仅在途交易报错，还会引发全网客户端同步冷启动 TLS 握手与重试风暴，打垮接管区域 [[11]](https://sre.google/sre-book/load-balancing-frontend/)。
- **反模式 3：只在企业办公网用短连接脚本验收排空 RTO**。办公网解析器规整且无长连接复用，测出「60 秒归零」的虚假绿灯，真实公网灾难来临时才暴露 46% 流量排不走的绝境。

### 回归 SRE 正传

- [SRE-13｜流量调度与故障切换：DNS、Anycast、全局负载均衡与切流](https://zyaochen.github.io/sre-runbook/13-traffic-failover/)：系统梳理多区域流量切换协同边界。
- [NET-04｜UDP、QUIC 与应用层握手：DNS 全链路、TLS 1.3 与 HTTP/3](https://zyaochen.github.io/sre-network/04-udp-quic-dns-tls/) 与 [NET-11｜互联网边界与全局调度：自治系统、Peering、BGP 劫持泄露、Anycast 与 GSLB](https://zyaochen.github.io/sre-network/11-internet-bgp-anycast/)：深入 DNS 递归缓存与 BGP 收敛动力学。
- [PM-01｜Meta 2021 全球断联：骨干命令、BGP 撤回与物理自锁](https://zyaochen.github.io/outage-anatomy/01-meta-2021-bgp-lockout/)：完整复盘 BGP 撤回诱发 DNS 失联与运维自锁。

---

## 演练 4 · 跨区域多活双写脑裂收敛：实体分级定界、冲突泊松算术与 CDC 追赶

### 场景与约束简报

以下为本次跨洋双活数据面评审的推演场景与示意参数（所有数值均可由 `spec/calc/01.py` 复算）：

- **双活数据面基线**：全球电商平台在 US-East 与 EU-Central 部署双活数据面（跨洋 RTT $`90\text{ ms}`$），异步双向 CDC 正常延迟 $`250\text{ ms}`$。全站总写入 $`W = 40{,}000\text{ writes/s}`$（每区 $`W_{\text{side}} = 20{,}000\text{ writes/s}`$），两区节点 NTP 最大时钟漂移 $`\Delta_{\text{clk}} = 40\text{ ms}`$。
- **实体三类混合构成**：A 类（账户余额与限量库存，占 10%，$`4{,}000\text{ writes/s}`$，须守非负不变量，单笔均价 50 美元）；B 类（购物车与收藏夹，占 30%，$`12{,}000\text{ writes/s}`$，可合集收敛）；C 类（用户资料与偏好，占 60%，$`24{,}000\text{ writes/s}`$，可覆盖）。
- **热点模型与分区事件**：$`K_{\text{hot}} = 500{,}000`$ 个活跃热 Key 吸收了 20% 写入（每区热 Key 写入 $`4{,}000\text{ writes/s}`$），三类实体在热 Key 中占比相同。跨洋海缆中断导致双向 CDC 彻底分区 $`T_{\text{part}} = 120\text{ s}`$，而现有系统采用无保护 AP 双写加全表 LWW（按本地物理时间戳覆盖）。评审需量化 2 分钟分区的冲突敞口与愈合后的追赶窗口，并给出分层根治方案。

![跨洋双写按数据不变量分级才能守住零超卖与可追平窗口](assets/01-multi-region-cell-failover/fig-05.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「跨洋 CDC 延迟刚飙升 45 秒，确认是海缆中断。当前仍是全表双写，每秒有 4,000 笔余额与库存写入在两边各自落盘扣减。前 5 分钟你是放任两边继续写，还是立刻切断一侧？如果切，怎么防止全站陪葬？」
- **常见卡点**：一种误区是盲目保界面绿灯、等海缆恢复自动同步，完全低估 120 秒热 Key 碰撞规模；另一种误区是一刀切冻结全站写入，把占 90% 且本可容忍分区的 B/C 类流量一并拖死。
- **观测信号与第一动作**：
  1. 锁定三组信号：双向 CDC 消费位点延迟与 TCP 心跳状态（区分单向阻塞与双向分区）；A/B/C 三类实体在两区的实时写入速率与热 Key 冲突估算；是否已开启租户/用户级区域写亲和路由。
  2. 第一刀执行分层降级与 A 类围栏（Fencing）：立即通过静态分区策略把非主区（如 EU-Central）的 A 类余额与库存写接口降级为只读，将 A 类写权限收归单仲裁区并启用单调递增 Fencing Token；同时保持 B 类购物车与 C 类资料双区本地可写，留住 90% 正常用户体验。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「假设海缆真断了 120 秒后愈合。请现场算两笔数：第一，这 120 秒热 Key 一共撞出多少双写冲突 Key，全表 LWW 下 A 类财务敞口多大？第二，海缆一通每侧堆积 240 万笔日志，DBA 怕压垮在线库，要求把 CDC 回放限速到 18,000 writes/s，你签字同意吗？要多久追平？」
- **方案对照**：
  - 量化冲突与 LWW 灾难：2 分钟内单区热 Key 命中率达 61.71%，双区同时写入冲突率高达 38.08%，共撞出 190,411 个冲突 Key。其中 A 类冲突 19,041 个 Key，按 50 美元/单计，静默覆盖直接制造 95.2 万美元财务敞口。即便在允许 LWW 的 C 类数据上，40 ms 时钟漂移也会每分钟制造约 92 次因果倒置误判 [[14]](https://www.allthingsdistributed.com/files/amazon-dynamo-sosp2007.pdf)。
  - 否决 18,000 writes/s 限速：每侧持续新写入为 20,000 writes/s，限速 18,000 意味着净追赶速率为负 2,000 writes/s，积压永远追不平并锁死永久裂脑。必须为在线库预留 35,000 writes/s 的 CDC 写余量（净追赶 15,000 writes/s），在 160 秒内排空 240 万积压；若写余量不足，则必须同步限流非核心新写入，硬保 $`R_{\text{cdc}} > W_{\text{side}}`$。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「业务方拒绝全站走跨洋同步共识把 P99 从 12 ms 拖到 102 ms。长期如何既守住 A 类零超卖、又保 B/C 类本地 12 ms 延迟，还杜绝 GitHub 2018 年 43 秒闪断修 24 小时的惨剧？」
- **根治架构**：
  - 实体三分类定界：A 类（10%）按属性拆分——全局唯一账务走单主或跨洋多数派共识（承担 102 ms P99 换严格线性一致）[[15]](https://static.googleusercontent.com/media/research.google.com/en//archive/spanner-osdi2012.pdf)，可拆分限量库存采用 Escrow 预分配配额桶（每区各持一半本地配额，日常本地 12 ms 扣减，低水位异步跨洋借调，分区时用完本地额度即止损，财务敞口归零）；B 类（30%）改用 OR-Set / PN-Counter CRDT 实现数学可证明的无损合集收敛 [[13]](https://inria.hal.science/inria-00555588)；C 类（60%）保留异步双写，用 HLC（混合逻辑时钟）替代裸 NTP 时间戳并推行用户级区域写亲和。
  - 防自动脑裂与分钟级对账：借鉴 2018 年 10 月 GitHub 43 秒跨区域（美东枢纽至美东主数据中心）闪断触发 MySQL 切换美西分叉并耗时 24 小时 11 分钟恢复对账的教训 [[16]](https://github.blog/news-insights/company-news/oct21-post-incident-analysis/)（见 [PM-11](https://zyaochen.github.io/outage-anatomy/11-github-2018-split-brain/)），严禁未经 Fencing 隔离与分叉点核验就自动提升对端主库，并配套冲突隔离队列与流式不变量对账。

### 信封背面算术

以下公式与 `spec/calc/01.py` 中 `drill_4_split_brain_reconcile()` 实跑结果逐位一致。

1. **分区写入堆积与最坏单边回滚 RPO**：

$$B_{\text{side}} = 20{,}000 \times 120 = 2{,}400{,}000\text{ 笔}, \qquad B_{\text{both}} = 4{,}800{,}000\text{ 笔}$$

2. **热 Key 双写冲突泊松算术**（$`K_{\text{hot}} = 500{,}000`$，每侧 120 秒热 Key 写 $`480{,}000`$ 次，$`\lambda = 0.96`$）：

$$p = 1 - e^{-0.96} \approx 61.71\%, \qquad p^2 \approx 38.08\%, \qquad N_{\text{conflict}} = 500{,}000 \times p^2 \approx 190{,}410.6\text{ 个 Key}$$

- A 类（10%）冲突 $`19{,}041.1`$ 个 Key，按 50 美元/单计财务敞口 $`952{,}053.0`$ 美元；
- B 类（30%）冲突 $`57{,}123.2`$ 个 Key（OR-Set CRDT 零丢单收敛）；
- C 类（60%）冲突 $`114{,}246.4`$ 个 Key。

3. **40 ms 时钟漂移窗内的 C 类因果倒置频次**（$`W_{C,\text{hot}} = 2{,}400\text{ /s}`$，$`K_{C,\text{hot}} = 300{,}000`$，误差窗宽 $`80\text{ ms}`$）：

$$p_{\text{skew}} = 1 - \exp\left(-\frac{2{,}400 \times 0.08}{300{,}000}\right) \approx 6.398 \times 10^{-4}, \qquad 2{,}400 \times 60 \times p_{\text{skew}} \approx 92.13\text{ 次/分钟}$$

4. **CDC 追赶时间与跨洋强一致延迟**：

$$T_{\text{catchup}} = \frac{2{,}400{,}000}{35{,}000 - 20{,}000} = 160.0\text{ s}, \qquad R_{\text{net}}(18\text{k}) = 18{,}000 - 20{,}000 = -2{,}000\text{ writes/s}\;(\text{永不收敛})$$

A 类走跨洋同步共识时写入 P99 为 $`12 + 90 = 102\text{ ms}`$，其余 90% 流量维持本地 12 ms。

```text
# spec/calc/01.py --json -> drill_4 复算输出
120s partition: 2,400,000 writes/side (4,800,000 total); lambda=0.96 -> p=61.71%, p^2=38.08%
Conflicts: total=190,410.6 | A=19,041.1 (USD 952,053.0) | B=57,123.2 | C=114,246.4
LWW 40ms skew collisions (Class C): 92.13 / min
CDC catch-up: 35k/s (net +15k/s) -> 160.0s; 18k/s (net -2k/s) -> diverges; Class A sync P99=102 ms
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 一致性定界 | 知道余额/库存不能 LWW 双写，提出单主限制或分区降级只读。 | 划清强一致、CRDT、LWW 三类边界，指出 NTP 漂移破坏 LWW 因果序。 | 引入 Escrow 配额桶，在 102 ms 跨洋强一致与 AP 超卖间走出 12 ms 零超卖第三条路。 |
| 冲突与追赶算术 | 算出单边堆积 240 万，并指出限速 18k 小于 20k 追不平。 | 用泊松模型算出 38.08% 双边碰撞（19 万 Key / 95 万美元敞口）与 35k/s 下 160 秒追平。 | 进一步算出 40 ms 漂移每分钟 92 次误判，把 CDC 额外 75% 写缓冲写入容量基线红线。 |
| 恢复与对账 | 提到分区愈合后需执行数据对账校验。 | 设计冲突隔离队列与幂等回放，杜绝静默覆盖。 | 结合 GitHub 2018 复盘，把 Fencing Token、区域写亲和与分钟级流式对账做成全自动护栏。 |

### 致命反模式

- **反模式 1：假定「各区用户只改各区数据」所以 LWW 安全**。全局库存、共享工作区与边缘路由漂移都会让双区高频撞击同一批热 Key，只要 20% 写入落在 50 万热 Key 上，2 分钟断缆即触发 38.08% 双边碰撞。
- **反模式 2：追赶期为保在线库把 CDC 限速压到低于新写入速率**。净追赶速率为负会让积压无限发散、冲突窗永久拉长，最终撑爆消息队列磁盘被迫全库停写。
- **反模式 3：把跨洲双活的 RPO 笼统报成单一数字**。未按实体不变量拆解的「RPO < 1 秒」掩盖了 A 类账务在分区双写下不可逆的财务错乱风险。

### 回归 SRE 正传

- [DATA-13｜异地多活数据面：单元化分片路由、CRDT/LWW 双向同步冲突、CDC 延迟护栏与跨地域对账](https://zyaochen.github.io/sre-data/13-multi-region-data-reconcile/)：系统讲解双活冲突、CRDT 选型与 CDC 延迟护栏。
- [DATA-07｜物理时钟、租约与脑裂防护](https://zyaochen.github.io/sre-data/07-clock-lease-fencing/) 与 [DATA-23｜无主复制、仲裁幻觉与一致性谱系](https://zyaochen.github.io/sre-data/23-leaderless-quorum-consistency/)：深挖时钟漂移、HLC 与 Fencing Token。
- [PM-11｜GitHub 2018 43 秒闪断：跨洋光缆抖动如何演变为 24 小时 MySQL 脑裂](https://zyaochen.github.io/outage-anatomy/11-github-2018-split-brain/)：逐分钟复盘短时分区放大为 24 小时脑裂的完整路径。

---

## 演练 5 · 单可用区灰故障黑洞：200 OK 慢 8 倍、健康检查全绿与被动摘除护栏

### 场景与约束简报

以下为本次单可用区灰故障推演的场景与示意参数（所有数值均可由 `spec/calc/01.py` 复算）：

- **三区集群与探针基线**：核心 API 网关后接 3 个可用区（AZ-1、AZ-2、AZ-3）的无状态服务集群，每 AZ 部署 $`M = 40`$ 台实例（共 120 台，单台上限 $`600\text{ RPS}`$）。晚高峰均衡流量 $`Q = 36{,}000\text{ RPS}`$（每 AZ $`12{,}000\text{ RPS}`$，每台 $`300\text{ RPS}`$）。正常均值 $`L_0 = 25\text{ ms}`$，P99 $`60\text{ ms}`$，调用超时 $`500\text{ ms}`$，SLO 要求端到端 P99 $`\le 150\text{ ms}`$、错误率 $`< 0.1\%`$。上游网关面向该集群的共享连接与工作池上限为 $`P_{\text{limit}} = 2{,}500`$。负载均衡器每 5 秒探测浅 `/healthz`（内存直返 `200 OK`）；Envoy Outlier Detection 为默认配置：仅按连续 5 次 5xx 摘除，`max_ejection_percent = 10%` [[19]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/outlier)。
- **灰故障黑洞情景**：AZ-3 Spine 交换机光模块劣化造成 2.5% 静默随机丢包与部分 ECMP 哈希黑洞，AZ-3 访问数据库 TCP 重传频发。浅 `/healthz` 100% 全绿，业务接口仍返回 `200 OK`（5xx 仅 0.4%），但均值暴涨 8 倍至 $`L_{\text{gray}} = 200\text{ ms}`$，AZ-3 自身 P99 升至 $`480\text{ ms}`$。全站大盘均值仅温和涨至 83.33 ms，却在 90 秒内引发连健康区 AZ-1/AZ-2 也大面积返回网关 503 的全站雪崩。

![单区灰故障靠跨区延迟差分与 35% 摘除上限打破黑洞](assets/01-multi-region-cell-failover/fig-06.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「健康检查 120/120 全绿、5xx 仅 0.4%、大盘均值延迟才 83 ms，为什么上游网关开始给健康的 AZ-1 和 AZ-2 狂吐 503？前 5 分钟怎么证明锅在 AZ-3 并立刻止血？」
- **常见卡点**：灰故障的本质正是 Peng Huang 等人在 HotOS 2017 定义的「观测者与业务体验分歧」[[17]](https://web.eecs.umich.edu/~ryanph/paper/grayfailure-hotos17.pdf)。工程师容易被全绿大盘误导，转向排查网关自身 GC 或全局主库，漏掉了按 AZ 分桶延迟和在途并发占比。
- **观测信号与第一动作**：
  1. 锁定三组信号：按 AZ 维度拆解 P50/P99 延迟（一眼坐实 AZ-3 200 ms vs AZ-1/2 25 ms 的 8 倍差分）；查看网关活跃在途并发数与各 AZ 占比（总数冲到 3,000 击穿 2,500 池，AZ-3 独占 2,400 个槽位即 80%）；检查 AZ-3 实例网卡丢包与 TCP 重传率。
  2. 第一刀摘除灰黑洞：在入口负载均衡层将 AZ-3 权重直接归零，80 台健康实例每台承接 450 RPS（利用率 75% 稳态安全），网关在途并发在数百毫秒内从 3,000 跌回 900，全站 503 立即清零。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「人工切换耗了 12 分钟烧光错误预算。研发提出方案 A（把真实数据库查询塞进 `/healthz` 深探针）和方案 B（开 Envoy 延迟被动摘除并将 `max_ejection_percent` 拉到 80%）。拆解两者的致命地雷，并算出正确的摘除上限边界。」
- **方案对照**：
  - 否决方案 A（深探针全灭陷阱）：将共享数据库写入 `/healthz` 后，只要共享库出现 3 秒短抖动，三区 120 台实例同时报 Unhealthy，负载均衡器瞬间清空后端池，把 3 秒抖动放大成全站宕机 [[18]](https://aws.amazon.com/builders-library/implementing-health-checks/)。
  - 算清 `max_ejection_percent` 的上下死线：默认 10% 上限只能摘除 12 台，AZ-3 仍留 28 台慢节点死吸流量；盲目拉到 80% 时，若遇共享数据库全局变慢会误摘 96 台健康实例，仅剩 24 台承受每台 1,500 RPS（物理极限的 2.50 倍）直接共振崩盘 [[19]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/outlier)。单 AZ 占集群 33.33%，因此上限必须精准设为 35%（覆盖完整单区且硬保 65% 存活下限）。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「单区灰故障和全站共享数据库慢在客户端看来都是延迟涨 8 倍，自动化控制器怎么不靠人工 100% 区分？如何彻底消除单区慢连累健康区连接池？」
- **根治架构**：
  - 跨区延迟差分判定（Cross-AZ Differential Health）：控制器每 10 秒横向比对三区真实业务 P50/P99，仅当单区持续高于另两区中位数 3 倍以上才触发整区摘除；若三区同步变慢则判定为公共依赖故障，严禁摘除任何 AZ，转而触发入口分级弃载 [[17]](https://web.eecs.umich.edu/~ryanph/paper/grayfailure-hotos17.pdf) [[18]](https://aws.amazon.com/builders-library/implementing-health-checks/)。
  - Per-AZ 舱壁连接池：上游网关按 AZ 切分独立连接与并发配额（每区独立上限），哪怕 AZ-3 在摘除前突发慢 8 倍，最多占满自有配额局部快败，绝不饿死 AZ-1 与 AZ-2。
  - Slow Start 回切与端到端语义拨测：节点恢复时经 120 秒线性权重斜坡防闪断振荡，并叠加绕过 5xx 盲区的业务语义金丝雀拨测（2025 年 Anthropic 静默退化复盘 [PM-22](https://zyaochen.github.io/outage-anatomy/22-anthropic-2025-silent-degrade/) 同样印证只盯 5xx 的脆弱性）。

### 信封背面算术

以下公式与 `spec/calc/01.py` 中 `drill_5_gray_failure_blackhole()` 实跑结果逐位一致。

1. **分母稀释与双峰混合 P99 击穿**：

$$L_{\text{global,mean}} = \frac{2}{3} \times 25 + \frac{1}{3} \times 200 = 83.33\text{ ms}$$

虽然均值看似温和，但 AZ-3 占据全部流量的 33.33%，导致全站 P67 以上全落入 AZ-3 慢区间，全局 P99 等价于 AZ-3 自身的 P97（约 440–480 ms），击穿 150 ms SLO 超 3 倍。

2. **Little 定律算连接池饥饿**（$`N = Q \cdot L`$）：

$$N_{\text{normal}} = 36{,}000 \times 0.025 = 900.0\text{ 并发}$$

$$N_{\text{total,gray}} = 24{,}000 \times 0.025 + 12{,}000 \times 0.200 = 600.0 + 2{,}400.0 = 3{,}000.0\text{ 并发}\;(3.33\times)$$

AZ-3 单独吃掉全局 80.00% 的在途并发槽位，总并发达到 2,500 池上限的 120.00%，连坐饿死 AZ-1/AZ-2。

3. **异常摘除上限三档边界**：
- 默认 10% 上限：仅摘 12 台，留 28 台（70%）灰节点；
- 安全 35% 上限整区摘除 AZ-3：剩余 80 台健康节点每台 $`36{,}000 / 80 = 450.0\text{ RPS}`$（利用率 $`75.00\%`$），在途并发回落至 $`900.0`$；
- 危险 80% 上限遇全站共因变慢：仅存 24 台，每台 $`36{,}000 / 24 = 1{,}500.0\text{ RPS}`$（物理极限的 2.50 倍），瞬间全站崩盘。

```text
# spec/calc/01.py --json -> drill_5 复算输出
Global mean=83.33 ms (masked); AZ-3 owns P67..P100 (~480 ms)
Little's Law: normal=900.0 -> gray=600.0+2400.0=3000.0 (3.33x, AZ-3=80.0%, pool=120.0%)
Ejection cap: 10% leaves 28/40; 35% -> 80 nodes @ 450 RPS (75.0%, 900 in-flight); 80% -> 24 @ 1500 RPS (2.50x)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 灰故障洞察 | 按 AZ 分桶定位 AZ-3 延迟异常，不被全绿 `/healthz` 和 0.4% 5xx 迷惑。 | 用 Little 定律解释 8 倍慢请求如何撑爆 2,500 共享池并连坐健康区。 | 量化 AZ-3 独占 80% 槽位与均值 83 ms 稀释假象，提出 Per-AZ 连接池舱壁隔离。 |
| 探针与摘除 | 知道浅探针盲区，提出借助 Envoy 被动异常摘除。 | 否决共享 DB 深探针陷阱，发现默认 10% 摘除上限盖不住单区 33.3%。 | 给出 `max_ejection_percent = 35%` 的上下界数学证明，杜绝 80% 误摘引发 2.5 倍全灭。 |
| 共因防共振 | 提出节点恢复时灰度放量。 | 提出横向比较三区延迟区分单区灰故障与公共依赖变慢。 | 落地「跨区延迟差分 + Per-AZ 舱壁 + Slow Start 斜坡 + 语义拨测」免疫闭环。 |

### 致命反模式

- **反模式 1：把共享数据库查询塞进 `/healthz` 深探针**。数据面公共依赖的一次短暂锁等待会被控制面直接放大为全集群 120 台实例同时 Unhealthy 的空池死锁 [[18]](https://aws.amazon.com/builders-library/implementing-health-checks/)。
- **反模式 2：只盯全站平均延迟和 5xx，不按故障域分桶告警**。3 AZ 分母稀释让 8 倍灰故障在均值曲线上只表现为 83 ms，等连接池耗尽拉响 503 时故障已成全站雪崩。
- **反模式 3：无脑拉高 `max_ejection_percent` 却不做跨区差分**。80% 摘除上限在单区演练中光鲜亮丽，遇上公共下游抖动则会把幸存节点推至 2.5 倍过载，正反馈打穿全站 [[19]](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/outlier)。

### 回归 SRE 正传

- [CTL-08｜熔断与异常摘除的动态行为：半开探测、恢复振荡、摘除上限与负载均衡联动](https://zyaochen.github.io/sre-control/08-circuit-breaker-outlier/)：推导被动摘除、Slow Start 与摘除上限稳定边界。
- [CTL-02｜排队论给控制器的约束：利特尔定律、利用率拐点、尾延迟放大与滞后信号](https://zyaochen.github.io/sre-control/02-queueing-for-controllers/) 与 [NET-16｜南北网关与东西网格：Gateway API、Envoy、Sidecar 与 Ambient Mesh](https://zyaochen.github.io/sre-network/16-gateway-service-mesh/)：深入 Little 定律并发饥饿与 Envoy Outlier Detection。
- [SRE-15｜依赖治理：超时、重试预算、熔断、降级与亚稳态故障](https://zyaochen.github.io/sre-runbook/15-dependency-governance/) 与 [PM-22｜Anthropic 2025 静默劣化：上下文误路由、硬件异常与编译错误绕过 5xx 告警](https://zyaochen.github.io/outage-anatomy/22-anthropic-2025-silent-degrade/)：对照真实案例剖析绕过 5xx 的静默退化。

---

## 参考文献

[1] AWS Builders' Library, *Static stability using Availability Zones*, [链接](https://aws.amazon.com/builders-library/static-stability-using-availability-zones/)
[2] AWS Builders' Library, *Using load shedding to avoid overload*, [链接](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)
[3] AWS Builders' Library, *Timeouts, retries, and backoff with jitter*, [链接](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
[4] Google SRE Book, *Chapter 21: Handling Overload*, [链接](https://sre.google/sre-book/handling-overload/)
[5] Google SRE Book, *Chapter 22: Addressing Cascading Failures*, [链接](https://sre.google/sre-book/addressing-cascading-failures/)
[6] AWS Builders' Library, *Workload isolation using shuffle-sharding*, [链接](https://aws.amazon.com/builders-library/workload-isolation-using-shuffle-sharding/)
[7] AWS Well-Architected, *Reducing the Scope of Impact with Cell-Based Architecture*, [链接](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/reducing-scope-of-impact-with-cell-based-architecture.html)
[8] IETF RFC 1035, *Domain Names - Implementation and Specification*, [链接](https://datatracker.ietf.org/doc/html/rfc1035)
[9] IETF RFC 8767, *Serving Stale Data to Improve DNS Resiliency*, [链接](https://datatracker.ietf.org/doc/html/rfc8767)
[10] IETF RFC 4786, *Operation of Anycast Services*, [链接](https://datatracker.ietf.org/doc/html/rfc4786)
[11] Google SRE Book, *Chapter 19: Load Balancing at the Frontend*, [链接](https://sre.google/sre-book/load-balancing-frontend/)
[12] AWS Documentation, *Route 53 Application Recovery Controller*, [链接](https://docs.aws.amazon.com/r53recovery/latest/dg/what-is-route53-recovery.html)
[13] Marc Shapiro et al., *A comprehensive study of Convergent and Commutative Replicated Data Types* (INRIA RR-7506, 2011), [链接](https://inria.hal.science/inria-00555588)
[14] Giuseppe DeCandia et al., *Dynamo: Amazon's Highly Available Key-value Store* (SOSP 2007), [链接](https://www.allthingsdistributed.com/files/amazon-dynamo-sosp2007.pdf)
[15] James C. Corbett et al., *Spanner: Google's Globally-Distributed Database* (OSDI 2012), [链接](https://static.googleusercontent.com/media/research.google.com/en//archive/spanner-osdi2012.pdf)
[16] GitHub Engineering, *October 21 post-incident analysis* (2018), [链接](https://github.blog/news-insights/company-news/oct21-post-incident-analysis/)
[17] Peng Huang et al., *Gray Failure: The Achilles' Heel of Cloud-Scale Systems* (HotOS 2017), [链接](https://web.eecs.umich.edu/~ryanph/paper/grayfailure-hotos17.pdf)
[18] AWS Builders' Library, *Implementing health checks*, [链接](https://aws.amazon.com/builders-library/implementing-health-checks/)
[19] Envoy Proxy Documentation, *Outlier Detection*, [链接](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/outlier)
[20] Meta Engineering, *More details about the October 4 outage* (2021), [链接](https://engineering.fb.com/2021/10/05/networking-traffic/outage-details/)

---

下一篇：[DRILL-02](./02-global-edge-cdn-mobile.md) · [目录](./README.md)
