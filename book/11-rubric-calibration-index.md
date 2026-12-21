# DRILL-11｜索引｜50 题 12 书能力矩阵、60 分钟推演主持手册与评分校准表

> 本篇是《SRE 架构评审与故障推演》的全景总索引与考官校准手册。它将前十篇共 50 道生产级开放推演、60 张手绘矢量图、150 条单题致命反模式与 195 条跨书回链收束为四套可立即落地的工程工具：50 题 × 12 本 SRE 正传全景能力矩阵、60 分钟架构评审与技术面试标准主持规程、Pass / Strong / Staff 四维度跨领域评分校准表，以及全书高频 10 类致命反模式总图谱。

## 核心结论

架构评审、高级别面试与故障桌面演练流于形式，根源在于各方都在复述空泛的架构名词，却未在受限时间与冲突约束下验证真实决策拐点。前十篇（[DRILL-01](./01-multi-region-cell-failover.md) 至 [DRILL-10](./10-ai-training-inference-agents.md)）按六段式框架累计完成 349,518 字、50 道独立推演题、60 张手绘 SVG、201 条权威引用与 150 条单题反模式；计入本索引卷与 6 张全景图后，全书共 11 篇正文、66 张手绘矢量图，总篇幅约 38.7 万字，覆盖全部 12 本 SRE 正传的 145 个唯一章节（题级回链累计 195 次），并与《世界级生产事故解剖录》18 起真实事故建立 33 处对照映照。

- **50 题使用方式**：切忌按顺序背答案。每次仅抽 1 道题作 60 分钟桌面推演——主持人只读简报，遮住算术与标尺，在 5 分钟止血、15 分钟算术与 12 分钟根治三轮加压中暴露隐含假设；会后实跑 `calc/01..10.py` 或 `tools/arith.py --all` 核对数量级，再按题尾回链直达 SRE 正传补齐 Runbook [[1]](https://sre.google/sre-book/table-of-contents/)。
- **跨领域评分校准**：第 3 章将 10 个技术域的 50 套标尺压缩为四条可观察硬维度（定界速度与信号、物理与排队算术、故障域与共因、保护机制代价与逃生门），消除招聘与 ARB 评审的刻度漂移 [[2]](https://sre.google/sre-book/evolving-sre-engagement-model/)。
- **反模式优先于最佳实践**：局部抖动演变为全站中断，根源集中在第 4 章归纳的 10 类高频致命反模式——把均值当健康、低峰演练替代峰值、亚稳态下限流过轻、恢复通道与故障域共域，以及仅靠提示词做安全限制 [[3]](https://sigops.org/s/conferences/hotos/2021/papers/hotos21-s11-bronson.pdf)。

![五阶段 10 篇 50 题全域能力地图：从全球流量边界一路深挖至机房供电与万卡 AI 设施](assets/11-rubric-calibration-index/fig-01.svg)

## 第 1 章 · 50 道推演题 × 12 本 SRE 正传全景能力矩阵

本章先汇总十篇正文体量与 12 本 SRE 正传精确回链分布，随后按五阶段完整列出 50 题的精确题名、算术拐点、正传链接与真实事故关联。全部统计扫描自正文文件，算术值与 `calc/01..10.py` 实跑输出逐位一致。

### 1.1 十篇正文体量与 12 本 SRE 正传回链分布

十篇正文篇幅稳定在 3.19 万至 3.63 万字之间，每篇严格包含 5 道演练题与 6 张手绘矢量图，保证任意一章抽取的推演深度与算术密度完全一致。

| 篇号 | 阶段 | 篇名 | 字数 | 图数 | 文献 | 主回链 SRE 正传 | 脚本 |
|---|---|---|---:|---:|---:|---|---|
| [DRILL-01](./01-multi-region-cell-failover.md) | 全局容灾与边界 | 多活切流、单元化路由与灰故障五题推演 | 34,305 | 6 | 20 | Control、RunBook、Data、Network | `calc/01.py` |
| [DRILL-02](./02-global-edge-cdn-mobile.md) | 全局容灾与边界 | 全球边缘、多 CDN 逃逸与弱网重试五题推演 | 34,578 | 6 | 20 | Edge、Control、Network、Obs、Platform、Security | `calc/02.py` |
| [DRILL-03](./03-database-ha-online-migration.md) | 数据面与有状态 | 数据库高可用、在线迁移与冷备 RTO 五题推演 | 36,072 | 6 | 20 | Data、RunBook、System、Platform | `calc/03.py` |
| [DRILL-04](./04-cache-mq-streaming-overload.md) | 数据面与有状态 | 缓存击穿、消息队列重平衡与流处理反压五题推演 | 35,383 | 6 | 20 | Data、Runtime、Control、Edge、Obs | `calc/04.py` |
| [DRILL-05](./05-metastable-control-loops.md) | 控制回路与运行时 | 重试亚稳态、HPA 振荡与熔断器五题推演 | 34,141 | 6 | 20 | Control、Runtime、Obs、RunBook | `calc/05.py` |
| [DRILL-06](./06-runtime-kernel-colocation.md) | 控制回路与运行时 | 语言运行时、内核混部与优雅下线五题推演 | 35,119 | 6 | 18 | Runtime、System、Network、Platform、Control | `calc/06.py` |
| [DRILL-07](./07-platform-iac-cold-start.md) | 平台安全与观测 | IaC 爆炸半径、多集群升级与零依赖冷启动五题推演 | 35,685 | 6 | 21 | Platform、RunBook、Control、Security | `calc/07.py` |
| [DRILL-08](./08-security-lockout-obs-blind.md) | 平台安全与观测 | 证书轮换自锁、洁净室恢复与观测失明五题推演 | 36,011 | 6 | 19 | Security、Obs、Platform、Control、RunBook | `calc/08.py` |
| [DRILL-09](./09-facility-power-thermal-faults.md) | 物理设施与AI | 供电倒计时、热失控降频与物理共因五题推演 | 31,904 | 6 | 20 | Facility、Data、RunBook、Control、System | `calc/09.py` |
| [DRILL-10](./10-ai-training-inference-agents.md) | 物理设施与AI | 万卡训练 ETTR、推理显存与 Ops Agent 熔断五题推演 | 36,320 | 6 | 23 | AI Infra、Network、Control、Facility、Data、Security | `calc/10.py` |
| 合计（01–10） | 五阶段全覆盖 | 50 道推演题 / 150 条单题致命反模式 | 349,518 | 60 | 201 | 全部 12 本 SRE 正传（145 唯一章 / 195 次回链） | 10 份 |

按 12 本 SRE 正传聚合 195 条题级回链后，控制论底座（`sre-control`，33 次）与有状态数据面（`sre-data`，28 次）合计占 31.3%，平台交付（`sre-platform`，20 次）与通用 SRE 底座（`sre-runbook`，20 次）合占 20.5%。一旦系统越过线性工作区，决定生死的总是最底层的反馈控制稳定性和有状态一致性约定 [[4]](https://sre.google/sre-book/handling-overload/) [[5]](https://sre.google/sre-book/addressing-cascading-failures/)。

| SRE 正传书卷 | 回链次 | 唯一章 | 占比 | 全书最高频命中的核心章节 |
|---|---:|---:|---:|---|
| [SRE-Control](https://zyaochen.github.io/sre-control/) | 33 | 17 | 16.9% | `CTL-03` 亚稳态（4）、`CTL-07` 重试预算（4）、`CTL-02/06/08`（各 3） |
| [SRE-Data](https://zyaochen.github.io/sre-data/) | 28 | 19 | 14.4% | `DATA-04` 连接池（3）、`DATA-13` 异地多活（3）、`DATA-05/06/07/11/14`（各 2） |
| [SRE-Platform](https://zyaochen.github.io/sre-platform/) | 20 | 15 | 10.3% | `PLT-08` 应急通道、`PLT-10` 舰队升级、`PLT-11` 多租户、`PLT-16/20`（各 2） |
| [SRE-RunBook](https://zyaochen.github.io/sre-runbook/) | 20 | 15 | 10.3% | `SRE-15` 依赖治理（3）、`SRE-03` 故障域、`SRE-09` 变更管理、`SRE-12` 单元化（各 2） |
| [SRE-Runtime](https://zyaochen.github.io/sre-runtime/) | 15 | 10 | 7.7% | `RT-05` 线程池舱壁（3）、`RT-08` 背压、`RT-13` 重平衡、`RT-17` 优雅下线（各 2） |
| [SRE-Edge](https://zyaochen.github.io/sre-edge/) | 14 | 13 | 7.2% | `EDGE-07` 请求合并惊群（2），其余 12 章全面覆盖多商切流、缓存键、弱网与 95 计费 |
| [SRE-Security](https://zyaochen.github.io/sre-security/) | 13 | 12 | 6.7% | `SEC-05` KMS/HSM 信封加密（2），其余 11 章涵盖 mTLS、Webhook、洁净室与 Agent 沙箱 |
| [SRE-Facility](https://zyaochen.github.io/sre-facility/) | 12 | 12 | 6.2% | `FAC-01/02/03/04/07/08/11/12/13/16/17/18` 一题不重，覆盖供配电、液冷与固件寿命 |
| [SRE-Network](https://zyaochen.github.io/sre-network/) | 12 | 9 | 6.2% | `NET-04` DNS/QUIC、`NET-11` Anycast、`NET-16` 网格（各 2）与 `NET-18/19/20` AI 织网 |
| [SRE-Observability](https://zyaochen.github.io/sre-observability/) | 10 | 8 | 5.1% | `OBS-03` 采集背压、`OBS-13` 黑盒拨测与 RUM（各 2）、`OBS-05/06/07/16/18` |
| [SRE-AI Infra](https://zyaochen.github.io/sre-ai-infra/) | 9 | 9 | 4.6% | `AI-05/06/07` 训练 ETTR、`AI-09/10/11/12/15` 推理显存与量化校验机制、`AI-18` Agent 保护机制 |
| [SRE-System](https://zyaochen.github.io/sre-system/) | 9 | 6 | 4.6% | `SYS-04` VFS 与 NVMe（3）、`SYS-11` cgroups v2 与 PSI（2）、`SYS-02/03/15/16` |
| 合计（12 书） | 195 | 145 | 100.0% | 同时映照《世界级生产事故解剖录》18 起真实事故（累计 33 处对照） |

![195 条跨书回链揭示能力重心：控制论与有状态数据面占去近三分之一考题](assets/11-rubric-calibration-index/fig-02.svg)

### 1.2 第一阶段：全局容灾与边界（DRILL-01 至 DRILL-02，10 题）

第一阶段聚焦多可用区容灾、单元化隔离、全球流量调度与移动端边缘韧性，集中破解「用稳态均值和全球大盘掩盖瞬态放大与局部黑洞」的盲区 [[6]](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/reducing-scope-of-impact-with-cell-based-architecture.html) [[7]](https://aws.amazon.com/builders-library/static-stability-using-availability-zones/)。下表每行给出直达主回链正传章节链接，并完整列出同题其余联查章号（全量链接均见对应正文题尾）。

| 题号 | 精确题名 | 核心算术拐点（实跑复算值） | 回归 SRE 正传（主链 + 联查） | 真实事故关联 |
|---|---|---|---|---|
| [01-D1](./01-multi-region-cell-failover.md) | 演练 1 · 同城三活切流余量评估：日常 60% 利用率为何切流即崩 | 三切二 90% 叠 $`1.3216\times`$ 达 $`118.94\%`$，30 s 积压 56.8 万；静态上限 $`40.36\%`$ | [CTL-20](https://zyaochen.github.io/sre-control/20-global-traffic-shift-control/)、CTL-06/07、SRE-10 | [PM-08](https://zyaochen.github.io/outage-anatomy/08-aws-useast1-2021-network-auto/) |
| [01-D2](./01-multi-region-cell-failover.md) | 演练 2 · 跨洲 Cell 路由倾斜与大租户热点拆分：洗牌分片与跨区读放大 | 单 Cell 过载 $`160\%`$ 连带受波及 624 户；16 选 2 全重叠降至 $`0.8333\%`$；4 扇出跨洲达 $`68.36\%`$ | [SRE-12](https://zyaochen.github.io/sre-runbook/12-multi-active-cells/)、SRE-03、DATA-11、NET-12 | 机理构造推演 |
| [01-D3](./01-multi-region-cell-failover.md) | 演练 3 · 全球 DNS 切流排空失效：低 TTL 幻觉、长连接粘滞与 Anycast 收敛 | 清零 60 s 滞留 $`75.99\%`$，300 s 仍留 $`49.65\%`$；`GOAWAY` + Anycast 90 s 排空 | [SRE-13](https://zyaochen.github.io/sre-runbook/13-traffic-failover/)、NET-04/11 | [PM-01](https://zyaochen.github.io/outage-anatomy/01-meta-2021-bgp-lockout/) |
| [01-D4](./01-multi-region-cell-failover.md) | 演练 4 · 跨区域多活双写脑裂收敛：实体分级定界、冲突泊松算术与 CDC 追赶 | 双边 480 万写生 19.04 万冲突键（$`38.08\%`$），A 类敞口 95.2 万美元；LWW 约 92 次/min 落入偏斜窗 | [DATA-13](https://zyaochen.github.io/sre-data/13-multi-region-data-reconcile/)、DATA-07/23 | [PM-11](https://zyaochen.github.io/outage-anatomy/11-github-2018-split-brain/) |
| [01-D5](./01-multi-region-cell-failover.md) | 演练 5 · 单可用区灰故障黑洞：200 OK 慢 8 倍、健康检查全绿与被动摘除保护 | 均延迟仅 83.3 ms 但在途涨 $`3.33\times`$ 至 3,000（池载 $`120\%`$），故障区独吞 $`80\%`$ 槽位 | [CTL-08](https://zyaochen.github.io/sre-control/08-circuit-breaker-outlier/)、CTL-02、NET-16、SRE-15 | [PM-22](https://zyaochen.github.io/outage-anatomy/22-anthropic-2025-silent-degrade/) |
| [02-D1](./02-global-edge-cdn-mobile.md) | 演练 1 · 主 CDN 故障切流压垮源站：命中率跌 24 个百分点如何制造 7 倍回源雪崩 | 命中率 96%→72% 回源放大 $`7.0\times`$ 达 11.2 万 RPS（源站 $`248.9\%`$）；跌至 84% 仍放大 $`4.0\times`$ | [EDGE-03](https://zyaochen.github.io/sre-edge/03-multi-cdn-orchestration/)、EDGE-05/07 | [PM-03](https://zyaochen.github.io/outage-anatomy/03-fastly-2021-edge-503/) |
| [02-D2](./02-global-edge-cdn-mobile.md) | 演练 2 · Edge 缓存键投毒与多租户串页止血：为何全站 Purge-All 与粗放 Vary 会制造二次雪崩 | 全站 Purge-All 回源暴涨 $`10.625\times`$ 达 10.2 万 RPS（源载 $`340\%`$）；粗放 Vary 键膨胀 $`10^5\times`$ | [EDGE-06](https://zyaochen.github.io/sre-edge/06-cache-key-vary-poisoning/)、EDGE-08、SEC-17 | [PM-02](https://zyaochen.github.io/outage-anatomy/02-cloudflare-2019-waf-regex/) |
| [02-D3](./02-global-edge-cdn-mobile.md) | 演练 3 · 单国运营商 BGP/DNS 断链但全球大盘全绿：拆穿分母稀释与幸存者偏差 | 单一运营商仅占 $`0.8\%`$，断链 95% 全球仅跌 $`0.76\%`$；群组燃烧率 $`950\times`$，45.5 min 烧干月预算 | [EDGE-17](https://zyaochen.github.io/sre-edge/17-global-rum-synthetic-observability/)、EDGE-01/02、NET-11、OBS-13 | 机理构造推演 |
| [02-D4](./02-global-edge-cdn-mobile.md) | 演练 4 · 移动端弱网无界重试引发网关雪崩：多跳乘积亚稳态与客户端自适应熔断 | 端侧+网关两层抖动放大 $`2.82\times`$（$`201.2\%`$）；锁死期机器叠乘 $`8.20\times`$ 达 82 万 RPS（$`585.9\%`$） | [EDGE-14](https://zyaochen.github.io/sre-edge/14-client-retry-backoff-degradation/)、EDGE-13、CTL-03/07、SRE-15 | 机理构造推演 |
| [02-D5](./02-global-edge-cdn-mobile.md) | 演练 5 · 95 计费峰值突发与分级限流取舍：36 小时悬崖、平滑削峰与隐性云出口税 | 30 天免峰 432 窗（36.0 h）；跨过第 433 窗账单从 36 万翻倍至 72 万美元；移峰 OTA 削 240 Gbps | [EDGE-19](https://zyaochen.github.io/sre-edge/19-cdn-95th-billing-egress-finops/)、EDGE-12/20、PLT-16 | 机理构造推演 |

### 1.3 第二阶段：数据面与有状态（DRILL-03 至 DRILL-04，10 题）

第二阶段深入关系型数据库、多数派共识、内存缓存、消息队列与有状态流计算，检验持久性、隔离级别、带宽墙与恢复窗口之间的刚性三角约束。

| 题号 | 精确题名 | 核心算术拐点（实跑复算值） | 回归 SRE 正传（主链 + 联查） | 真实事故关联 |
|---|---|---|---|---|
| [03-D1](./03-database-ha-online-migration.md) | 演练 1 · 高复制延迟下强制切主的 RPO vs RTO 抉择：半同步退化与游离事务防线 | 96 s 延迟中 78 s 已落中继（1,950 MiB），等追平仅损 11.52 万事务；强切直丢 61.44 万事务 | [DATA-10](https://zyaochen.github.io/sre-data/10-mysql-pg-replication-ha/)、DATA-01、SRE-11 | [PM-11](https://zyaochen.github.io/outage-anatomy/11-github-2018-split-brain/) |
| [03-D2](./03-database-ha-online-migration.md) | 演练 2 · 十亿行核心表在线 DDL 触发元数据锁队列雪崩：MDL 阻塞链与从库限速墙 | 9,600 QPS 下排他 MDL 仅 125 ms 耗尽 1,200 连接池；超从库 35 MiB/s 余量延迟按 0.52 s/s 暴涨 | [DATA-11](https://zyaochen.github.io/sre-data/11-sharding-online-ddl/)、DATA-02/04、SRE-09 | 机理构造推演 |
| [03-D3](./03-database-ha-online-migration.md) | 演练 3 · 双写分片迁移中的静默数据漂移：幂等围栏、快照对账与反向 CDC 回切 | 8,000 TPS 万分之 0.5 误差 14 天漂移 48.38 万行；无快照扫描 2.91 h 分块误报 $`99.97\%`$ | [PLT-23](https://zyaochen.github.io/sre-platform/23-large-scale-migration-decommissioning/)、DATA-07/09/13 | 机理构造推演 |
| [03-D4](./03-database-ha-online-migration.md) | 演练 4 · Raft/Paxos 多数派遭遇单节点慢盘引发选主抖动：Pre-Vote 与磁盘隔离 | 单盘 fsync 1,400 ms 撞 1,000 ms 选主窗致可用性跌至 $`64\%`$，12 min 烧干月预算；Pre-Vote 压至 $`0.0075\%`$ | [DATA-06](https://zyaochen.github.io/sre-data/06-raft-paxos-quorum/)、DATA-08、SYS-04/11 | [PM-14](https://zyaochen.github.io/outage-anatomy/14-roblox-2021-consul-73h/) |
| [03-D5](./03-database-ha-online-migration.md) | 演练 5 · 误删生产主库后冷备 + WAL 回放 RTO 压缩：带宽墙、单线程回放与分层回溯 | 6 TiB 库 + 14 h 共 2.95 TiB WAL 单流恢复 22.15 h（超 30 min 达 $`44.3\times`$），并行仍需 4.91 h | [DATA-05](https://zyaochen.github.io/sre-data/05-corruption-backup-pitr/)、SRE-14/16 | [PM-12](https://zyaochen.github.io/outage-anatomy/12-gitlab-2017-db-backup-fail/) |
| [04-D1](./04-cache-mq-streaming-overload.md) | 演练 1 · 大促热 Key 失效击穿与分布式合并锁反噬 | 15 万 QPS 单分片 CPU $`125\%`$、网卡 $`98.3\%`$；击穿冲垮 DB 池 $`11.25\times`$；200 热键合并请求仍放行 2.4 万并发 | [DATA-14](https://zyaochen.github.io/sre-data/14-redis-cache-anomalies/)、DATA-15、CTL-03、EDGE-07 | 机理构造推演 |
| [04-D2](./04-cache-mq-streaming-overload.md) | 演练 2 · Redis 集群扩缩容槽位迁移导致 P99 尾延迟毛刺 | 5,461 槽 64 GiB 迁移中单大键致 2,574.85 ms 主线程卡顿，堆积 15.4 万命令打爆 5,120 连接池 | [DATA-04](https://zyaochen.github.io/sre-data/04-pool-slowquery-overload/)、DATA-14、CTL-02、RT-05 | 机理构造推演 |
| [04-D3](./04-cache-mq-streaming-overload.md) | 演练 3 · Kafka 消费组反复 Rebalance 导致全链路消费停摆 | 75 s 慢批致占空比跌至 $`28\%`$，吞吐掉到 9,600 msg/s，10 min 积压 864 万条，恢复需 14 min 追平 | [DATA-16](https://zyaochen.github.io/sre-data/16-kafka-pulsar-log-stream/)、RT-13、CTL-03 | [PM-07](https://zyaochen.github.io/outage-anatomy/07-aws-kinesis-2020-threads/) |
| [04-D4](./04-cache-mq-streaming-overload.md) | 演练 4 · 死信队列集中回放二次打垮下游核心库 | 270 万死信叠 6,000 实时峰达 14,640 TPS（池载 $`146.4\%`$），队头阻塞 270 s（破 SLO $`54\times`$）；安全回放上限 2,000 | [RT-13](https://zyaochen.github.io/sre-runtime/13-message-consumer-rebalance/)、RT-14、CTL-05/06、DATA-04 | 机理构造推演 |
| [04-D5](./04-cache-mq-streaming-overload.md) | 演练 5 · 有状态流计算 Checkpoint 反压超时与状态膨胀 | 14 天状态 534 GiB，倾斜下对齐快照拖至 327.7 s 超时，3 h 失败重放 34.56 亿条；Unaligned 靠 6 GiB 应急 | [DATA-24](https://zyaochen.github.io/sre-data/24-derived-data-stream-consistency/)、DATA-03、OBS-03、RT-08 | [PM-14](https://zyaochen.github.io/outage-anatomy/14-roblox-2021-consul-73h/) |

### 1.4 第三阶段：控制回路与运行时（DRILL-05 至 DRILL-06，10 题）

第三阶段直指分布式反馈控制理论与单机进程运行时，揭示为何参数盲调会因相位滞后、重试乘积与内核配额制造持续振荡 [[8]](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) [[9]](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/) [[10]](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)。

| 题号 | 精确题名 | 核心算术拐点（实跑复算值） | 回归 SRE 正传（主链 + 联查） | 真实事故关联 |
|---|---|---|---|---|
| [05-D1](./05-metastable-control-loops.md) | 演练 1 · 多跳重试放大与亚稳态锁死：20 秒抖动为何拖垮整条链路两小时 | 3 跳各 2 次理论上限 $`27\times`$；触发期放大 $`4.51\times`$ 达 $`300.8\%`$，20 s 积压 120.5 万锁死亚稳态 | [CTL-03](https://zyaochen.github.io/sre-control/03-metastable-failures/)、CTL-06/07、SRE-15 | [PM-13](https://zyaochen.github.io/outage-anatomy/13-slack-2021-tgw-metastable/) |
| [05-D2](./05-metastable-control-loops.md) | 演练 2 · 指标滞后、冷启动与 HPA 锯齿振荡：自动扩容为何越扩越抖 | 总死区 210 s（3.5 min）构成 7–14 min 锯齿周期；阶跃期丢 84 万请求，突发超调多扩 100 Pod（$`+50\%`$） | [CTL-09](https://zyaochen.github.io/sre-control/09-autoscaling-loops/)、CTL-04/10、RT-17 | [PM-08](https://zyaochen.github.io/outage-anatomy/08-aws-useast1-2021-network-auto/)、[PM-13](https://zyaochen.github.io/outage-anatomy/13-slack-2021-tgw-metastable/) |
| [05-D3](./05-metastable-control-loops.md) | 演练 3 · 分布式熔断器集体误跳与半开惊群：为何下游修好了却每 30 秒再死一次 | 200 上游 10 样本误跳概率 $`99.97\%`$（100 样本压至 $`1.32\times 10^{-10}`$）；无抖动半开 1 万 RPS 压垮冷启 $`125\%`$ | [CTL-05](https://zyaochen.github.io/sre-control/05-adaptive-concurrency/)、CTL-08、RT-05 | [PM-14](https://zyaochen.github.io/outage-anatomy/14-roblox-2021-consul-73h/) |
| [05-D4](./05-metastable-control-loops.md) | 演练 4 · 多层超时未传播与无用功活锁：上游早已 504，下游还在拼命空烧 CPU | 200 ms 截止期未透传致 8,612.5 RPS 僵尸占满 480 线程，有效 Goodput 跌至 0；透传后即刻释放算力 | [CTL-07](https://zyaochen.github.io/sre-control/07-retry-budget-deadline/)、CTL-02、OBS-02、RT-08 | 机理构造推演 |
| [05-D5](./05-metastable-control-loops.md) | 演练 5 · 金丝雀低流量漏放高并发异常配置：为何灰度全绿一全量就崩盘 | 1% 灰度 5 min 仅 3 万样本，功效仅 $`41.03\%`$（漏检 $`58.97\%`$），双侧 80% 需 78,390；10 次偷看误报 $`40.13\%`$ | [CTL-15](https://zyaochen.github.io/sre-control/15-canary-sequential-testing/)、CTL-14、OBS-16、SRE-09 | [PM-22](https://zyaochen.github.io/outage-anatomy/22-anthropic-2025-silent-degrade/) |
| [06-D1](./06-runtime-kernel-colocation.md) | 演练 1 · JVM/Go GC 停顿与 L7 健康检查连环摘除雪崩：探针越快为何死得越快 | 3.2 s STW 超出 2.5 s 探针窗，首批摘 4/20 Pod 引爆多米诺；放宽至 12 s 并设最低存活底线止血 | [RT-01](https://zyaochen.github.io/sre-runtime/01-jvm-memory-gc-sre/)、RT-02/20、CTL-08 | 机理构造推演 |
| [06-D2](./06-runtime-kernel-colocation.md) | 演练 2 · HTTP/2 单连接多路复用队头阻塞与连接池耗尽：70 路并发为何在千分之一丢包下锁死 | $`0.1\%`$ 丢包下单连周期停顿概率 $`80.03\%`$、延迟涨至 65.41 ms；$`0.5\%`$ 丢包 Mathis 跌至 10.08 Mbps 锁死 | [RT-09](https://zyaochen.github.io/sre-runtime/09-http-grpc-client-pooling/)、NET-03/04/16 | 机理构造推演 |
| [06-D3](./06-runtime-kernel-colocation.md) | 演练 3 · cgroups v2 CPU 节流与 PSI 飙升：平均利用率 30% 为何频繁冻结 87.5 毫秒 | 16 线程 12.5 ms 烧光 200 ms 配额冻结 87.5 ms；300 ms CPU 任务真实墙钟从 18.75 ms 放大 $`5.67\times`$ 至 106.25 ms | [SYS-11](https://zyaochen.github.io/sre-system/11-cgroups-v2-psi/)、SYS-02、PLT-11、RT-05 | 机理构造推演 |
| [06-D4](./06-runtime-kernel-colocation.md) | 演练 4 · 在离线混部脏页墙与直接内存回收：Guaranteed 在线容器为何惨遭 OOM 驱逐 | 离线 3,200 MiB/s 超 NVMe 1,200 MiB/s，21.3 s 超出 51.2 GiB 脏页墙，读延迟恶化 $`300\times`$ 至 45 ms 诱发驱逐 | [SYS-16](https://zyaochen.github.io/sre-system/16-colocation-isolation/)、SYS-03/04/15、RT-04 | 机理构造推演 |
| [06-D5](./06-runtime-kernel-colocation.md) | 演练 5 · K8s 滚动发布优雅下线 502 毛刺：EndpointSlice 异步竞态与排空时间预算 | 60 Pod 10 波发布 P99 传播 4.5 s、有效黑洞 2.05 s，共造 61,500 次 502 与 1,200 条断连；`preStop` 须覆传播 P99 | [RT-17](https://zyaochen.github.io/sre-runtime/17-graceful-shutdown-startup-probes/)、NET-15、PLT-10 | [PM-21](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/) |

### 1.5 第四阶段：平台、安全与观测（DRILL-07 至 DRILL-08，10 题）

第四阶段直面交付链、身份加密面与观测系统的「自依赖死锁」，检验把常规自动化与监控抽掉后能否凭静态旁路与异域信任根破局 [[11]](https://sre.google/sre-book/testing-reliability/) [[12]](https://sre.google/sre-book/managing-incidents/)。

| 题号 | 精确题名 | 核心算术拐点（实跑复算值） | 回归 SRE 正传（主链 + 联查） | 真实事故关联 |
|---|---|---|---|---|
| [07-D1](./07-platform-iac-cold-start.md) | 演练 1 · Terraform State 漂移与批量重建误删核心资源的防线设计 | 4,200 资源单体刷新 17.5 min 锁队列载 $`131.25\%`$；拆 21 状态降至 45–54 s，核心数据半径缩 $`95.71\%`$ | [PLT-01](https://zyaochen.github.io/sre-platform/01-iac-state-blast-radius/)、PLT-02、SRE-20、SEC-08 | [PM-15](https://zyaochen.github.io/outage-anatomy/15-gcp-unisuper-2024-deletion/) |
| [07-D2](./07-platform-iac-cold-start.md) | 演练 2 · 事故回滚卡死在已宕机的 CI/GitOps 控制平面 | 800 倍消耗速率 54 min 烧干月预算；退化 CI 可用仅 $`26.21\%`$ 耗 45 min（吞 $`83.3\%`$）；Break-Glass 仅 1.5 min | [PLT-08](https://zyaochen.github.io/sre-platform/08-break-glass-emergency-delivery/)、PLT-05/06/07 | [PM-01](https://zyaochen.github.io/outage-anatomy/01-meta-2021-bgp-lockout/)、[PM-19](https://zyaochen.github.io/outage-anatomy/19-knight-capital-2012-deploy/) |
| [07-D3](./07-platform-iac-cold-start.md) | 演练 3 · 数百 K8s 集群舰队批量升级控制面踩雷止血 | 240 集群裸批 40 台任意失败率 $`91.58\%`$，系统缺陷波及 1,500 节点；原地排空 4.7 h，蓝绿节点 40 min | [PLT-10](https://zyaochen.github.io/sre-platform/10-k8s-fleet-upgrades-lifecycle/)、PLT-09、CTL-12、SRE-18 | [PM-21](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/) |
| [07-D4](./07-platform-iac-cold-start.md) | 演练 4 · 大促期间云厂商 Spot 集体回收与区域配额枯竭 | 单族 Spot 虽省 $`55.88\%`$ 但回收 1,040 台（$`52\%`$）致 628.6 台缺口、弃载 $`31.43\%`$；余量 6,000 vCPU 限波 187 台 | [PLT-15](https://zyaochen.github.io/sre-platform/15-cloud-quotas-capacity-exhaustion/)、PLT-13/16、SRE-22 | [PM-13](https://zyaochen.github.io/outage-anatomy/13-slack-2021-tgw-metastable/) |
| [07-D5](./07-platform-iac-cold-start.md) | 演练 5 · 区域全灭后的零依赖冷启动编排 | 90 min RTO 下单流恢复需 354.5 min 违约，16 分片并行压至 26.85 min；无节制全量 List 放大 $`90\times`$ 达 3.6 万 | [PLT-20](https://zyaochen.github.io/sre-platform/20-regional-cold-start-bootstrap/)、PLT-18、CTL-11、SEC-05 | [PM-06](https://zyaochen.github.io/outage-anatomy/06-aws-s3-2017-typo-restart/)、[PM-09](https://zyaochen.github.io/outage-anatomy/09-aws-useast1-2025-dynamodb-dns/) |
| [08-D1](./08-security-lockout-obs-blind.md) | 演练 1 · 短周期 mTLS 与内部根证书轮换防全网握手失败死锁 | 双根下限 36.33 h（安全 72 h）；单边 47% 时双向存活 $`22.09\%`$、4 跳仅 $`0.24\%`$；零抖动续期冲出 1.2 万 CSR/s（$`8\times`$） | [SEC-04](https://zyaochen.github.io/sre-security/04-cert-rotation-outages/)、SEC-02/03/07 | 机理构造推演 |
| [08-D2](./08-security-lockout-obs-blind.md) | 演练 2 · K8s 准入 Webhook 超时阻断集群自愈与扩缩容 | 600 席位在 10 s 黑洞下 5 s 占满，风暴需 1,200 席（$`200\%`$）拒半数变更；原生 CEL 仅占 0.06 席 | [SEC-15](https://zyaochen.github.io/sre-security/15-admission-webhook-resilience/)、SEC-14、CTL-11、PLT-11 | 机理构造推演 |
| [08-D3](./08-security-lockout-obs-blind.md) | 演练 3 · 遭遇勒索或凭证泄露后的不可变保险库洁净室恢复 | 24 TiB 压缩备份 30 Gbps 传 1.95 h，串行扫 9.10 h 令 RTO 达 14.64 h 破 12 h SLA；流水线并行压至 6.11 h | [SEC-23](https://zyaochen.github.io/sre-security/23-cyber-resilience-clean-room-compliance/)、SEC-05/13、PLT-20 | [PM-15](https://zyaochen.github.io/outage-anatomy/15-gcp-unisuper-2024-deletion/) |
| [08-D4](./08-security-lockout-obs-blind.md) | 演练 4 · 高基数标签发布撑爆 TSDB 导致全站监控失明 | 基准 800 万序列每分片 28.61 GiB；新增 30 万/min 内存涨 1.073 GiB/min，21.1 min 触红、33.0 min 全线 OOM | [OBS-07](https://zyaochen.github.io/sre-observability/07-cardinality-explosion/)、OBS-03/06 | [PM-21](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/) |
| [08-D5](./08-security-lockout-obs-blind.md) | 演练 5 · 监控告警系统与业务共享同一区域/认证故障域 | 同域年失明 8.76 h，异云计共因压至 26.78 min（降险 $`19.63\times`$）；3/4 多数派误报压到 1.05 次/年；省 20 min 抵 4.63 月预算 | [OBS-05](https://zyaochen.github.io/sre-observability/05-meta-monitoring-plane/)、OBS-13、PLT-08、SRE-06 | [PM-01](https://zyaochen.github.io/outage-anatomy/01-meta-2021-bgp-lockout/)、[PM-06](https://zyaochen.github.io/outage-anatomy/06-aws-s3-2017-typo-restart/)、[PM-20](https://zyaochen.github.io/outage-anatomy/20-datadog-2023-systemd-blind/) |

### 1.6 第五阶段：物理设施与 AI 基础设施（DRILL-09 至 DRILL-10，10 题）

第五阶段触达软件工程的物理边界与大模型时代的新型运维拐点：2N 热脱扣、UPS Peukert 放电、80 kW 液冷秒级热失控、同批 SSD 固件悬崖、万卡训练 ETTR、RoCEv2 微秒 PFC 死锁与 Ops Agent 自动化共振 [[13]](https://www.usenix.org/conference/fast18/presentation/gunawi)。

| 题号 | 精确题名 | 核心算术拐点（实跑复算值） | 回归 SRE 正传（主链 + 联查） | 真实事故关联 |
|---|---|---|---|---|
| [09-D1](./09-facility-power-thermal-faults.md) | 演练 1 · 2N 配电单路失电、超额订阅与分级功率封顶 | 20 kW 断路器 2N 单路硬红线 8 kW（$`40\%`$）；日常 55% 失 A 路后 B 路 22.73 kW（超连续上限 $`142.03\%`$）412 s 跳闸 | [FAC-03](https://zyaochen.github.io/sre-facility/03-rack-power-budget/)、FAC-01、CTL-17、SRE-03 | 机理构造推演 |
| [09-D2](./09-facility-power-thermal-faults.md) | 演练 2 · 市电断电叠加柴发并机失败的 UPS 倒计时与有序关机 | 1,150 kW 实载经 Peukert 与老化硬关断仅剩 9.94 min（安全 8.95 min），有序关机 5.5 min，折返点仅 3.45 min | [FAC-02](https://zyaochen.github.io/sre-facility/02-ups-generator/)、FAC-12、SRE-07 | [PM-16](https://zyaochen.github.io/outage-anatomy/16-cloudflare-2023-pdx04-power/) |
| [09-D3](./09-facility-power-thermal-faults.md) | 演练 3 · 制冷中断后的风冷与液冷 GPU 热失控、降频与蓄冷规划 | 风冷有泵 0.668 ℃/min（24 min），停泵飙至 20.24 ℃/min（47.4 s）；960 kW 液冷断流 24.13 ℃/min 秒级降频 | [FAC-07](https://zyaochen.github.io/sre-facility/07-liquid-cooling/)、FAC-08/17、CTL-18 | [PM-17](https://zyaochen.github.io/outage-anatomy/17-gcp-paris-2023-water-fire/) |
| [09-D4](./09-facility-power-thermal-faults.md) | 演练 4 · 同城双活物理共因失守与物理多样性审计 | 独立假设双区年断 1.02 s；计物理共因双区放大 $`667.4\times`$ 至 11.37 min/年，链路放大 $`350.4\times`$ 至 184.2 min/年 | [FAC-11](https://zyaochen.github.io/sre-facility/11-physical-fault-domains/)、FAC-04、DATA-06/13、SRE-12 | 机理构造推演 |
| [09-D5](./09-facility-power-thermal-faults.md) | 演练 5 · 单批次 SSD 32,768 小时固件悬崖与三副本重建饱和 | 1,440 盘预警仅 10.33 天；悬崖报废 20 盘/h 超重建 8.01 盘/h，净欠 11.99 盘/h，4 h 积 47.9 故障盘破三副本 | [FAC-16](https://zyaochen.github.io/sre-facility/16-firmware-bmc-fleet/)、FAC-13、DATA-05/18、SYS-04 | 机理构造推演 |
| [10-D1](./10-ai-training-inference-agents.md) | 演练 1 · 万卡分布式训练慢卡与 Checkpoint 频率 ETTR 权衡：为何调优同步周期仍救不了算力浪费 | 16,384 卡 MTBF 180 min，同步快照 Young-Daly 最优（30 min）ETTR 天花板仅 $`76.22\%`$；异步+温备破 92% | [AI-07](https://zyaochen.github.io/sre-ai-infra/07-checkpoint-orchestration-ettr/)、AI-05/06、CTL-19、FAC-18 | 机理构造推演 |
| [10-D2](./10-ai-training-inference-agents.md) | 演练 2 · 无损以太网 RoCEv2 PFC 死锁与单链路劣化拖垮全通信组：微秒反压与重传陷阱 | 400G 16 发 1 Incast 750 GB/s 仅 2.1 μs 超出 XOFF（快于 12 μs RTT）；错配 ECN 致 94.37 μs 三跳死锁 | [NET-19](https://zyaochen.github.io/sre-network/19-rdma-rocev2-pfc/)、NET-18/20、OBS-18 | 机理构造推演 |
| [10-D3](./10-ai-training-inference-agents.md) | 演练 3 · 大模型推理 KV Cache 显存碎片、长短上下文混布与 PD 分离过载：计算与访存的双墙博弈 | 160 GiB 连续分配仅 16 并发浪费 $`84.38\%`$，PagedAttention 提至 102（$`6.38\times`$）；32k Prefill 拖长 TPOT $`45.88\times`$ | [AI-09](https://zyaochen.github.io/sre-ai-infra/09-inference-queueing-kv-memory/)、AI-10/11、DATA-20 | 机理构造推演 |
| [10-D4](./10-ai-training-inference-agents.md) | 演练 4 · 百 GB 权重冷启动扩容与量化/路由变更静默精度退化校验：速度墙与统计盲区 | 40 节点拉 140 GiB 权重集中需 20.79 min，P2P 压至 32.5 s（$`38.39\times`$）；测 2pp 退化双臂需 7,678 样本 | [AI-15](https://zyaochen.github.io/sre-ai-infra/15-quantization-drift-eval-gates/)、AI-12、CTL-15 | [PM-22](https://zyaochen.github.io/outage-anatomy/22-anthropic-2025-silent-degrade/) |
| [10-D5](./10-ai-training-inference-agents.md) | 演练 5 · 生产 Ops Agent 自动修复与业务控制器共振的权限熔断：多环失稳与爆炸半径封顶 | 无全局上限时共振令 90/200 Pod 不可用（余载 $`118.18\%`$）；单次 $`5\%`$ 误判日 20 次每日出事率 $`64.15\%`$ | [SRE-29](https://zyaochen.github.io/sre-runbook/29-agent-closed-loop-ops/)、AI-18、CTL-12、SEC-20 | [PM-21](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/) |

## 第 2 章 · 60 分钟架构评审、技术面试与团队桌面推演主持手册

好题目若缺乏严密的时间盒与信息披露纪律，同样会被聊成漫无边际的闲谈。借鉴 Google SRE 的 Wheel of Misfortune 模拟值班训练 [[14]](https://sre.google/sre-book/accelerating-sre-on-call/) 与生产就绪评审（PRR）流程 [[2]](https://sre.google/sre-book/evolving-sre-engagement-model/)，本章给出适用于架构评审委员会（ARB）、高级别技术面试与季度团队桌面演练的标准化 60 分钟主持脚本。核心原则只有一条：一场 60 分钟把 1 道题的三轮加压与算术拐点打透，远胜于走马观花聊完 3 道题却从不落笔核算容量与排队论。

![60 分钟架构评审与桌面推演标准节奏：三轮递进加压把口头背书剥离到算术与反模式](assets/11-rubric-calibration-index/fig-03.svg)

### 2.1 标准 60 分钟五段式时间切片

开场前主持人选定 1 道主考题，仅在白板画出简化拓扑并隐去算术公式、三档标尺与反模式，严格按五段推进：

| 时间切片 | 阶段目标 | 主持人动作与披露规则 | 推演方核心产出 | 跑偏纠偏话术 |
|---|---|---|---|---|
| 0–5 min | 简报与约束对齐 | 只念简报里的硬数字（流量、SLO、拓扑、延迟、预算），不剧透隐藏共因 | 复述目标，追问 3 个关键缺失条件（读写比、重试层数、控制面是否同域） | 跳过约束直接重做系统时打断：「先别重构，假设周五晚八点线上正在抖动。」 |
| 5–20 min | R1 止血与定界 | 抛出首波异常信号，观察指标选取顺序与止血动作 | 校验监控可信度、按故障域/租户切桶定界、明确禁做高危动作 | 陷入命令细节超 3 分钟时拉回：「先谈决策顺序与爆炸半径变化。」 |
| 20–40 min | R2 加压定量取舍 | 叠加共因或流量翻倍，要求白板估算决策拐点 | 写出 Little 定律、M/M/1、重试乘积、带宽墙或样本量公式（允许 $`\pm 20\%`$ 近似） | 拒绝算术时提示一次：「请用白板数字算切流后每 AZ 负载是否破 100%。」 |
| 40–52 min | R3 根治与逃生门 | 追问 3–6 个月改造方案、成本增幅、逃生门与演练口径 | 拆除循环依赖、设定速率熔断、定义 Break-Glass 与新保护机制二阶风险 | 堆砌理想组件时反问：「冗余预算砍半，你保留哪两条底线、放弃哪两条？」 |
| 52–60 min | 反模式复盘定级 | 对照反模式与 `calc/NN.py` 复算结果落档；团队演练认领整改项 | 面试官逐维记录原话与算式；团队输出带负责人与验收标准的整改清单 | 忌考官背答案秀肌肉，只点透 1–2 个改写决策的拐点即可。 |

### 2.2 主持人防偏见与加压纪律

- **允许不同路径，不放过物理违约**：本书落点代表验证过的稳健路径，不构成唯一解；替代方案只要满足 SLO、无隐藏共因且算术自洽即可高分，反之即便套用流行架构只要违背带宽墙、热容或概率下限也必须追问到底。
- **区分信息缺失与能力短板**：候选人记不清专有配置项名（如 `max_ejection_percent` 或 `vm.dirty_ratio`）时直接口头补全，只测系统控制机理，不测手册记忆。
- **最多两次定向脚手架提示**：按「轻提示（指出异常信号）→ 中提示（给出输入量）」分级引导并记录；独立识破对应 Staff/Strong，一次提示修正对应 Strong/Pass，两次提示后仍坚持致命反模式触发降档。
- **第 45 分钟必问二阶失效**：真正拉开 Strong 与 Staff 差距的追问是「你刚加的请求合并锁、熔断器、Webhook 或自愈 Agent 自己慢 10 倍或误判时会把系统拖向哪里」 [[15]](https://docs.aws.amazon.com/wellarchitected/latest/framework/reliability.html)。
- **桌面演练坚持无责与校验机制落地**：开场声明只找系统脆弱点不追责个人；会后 24 小时把命中反模式落成机器可验收校验机制（如 2N 告警下调至 40% 或季度冷恢复实测），不写「加强监控培训」式空话 [[16]](https://principlesofchaos.org/)。

### 2.3 不同岗位、职级与评审场景的组合抽题方案

不要让所有读者都从 `01-D1` 刷起。不同岗位与评审目标应按 1 主 1 辅的题包组合出题：60 分钟单场深挖 1 道主考题，若主考题进展极快或做 90 分钟专场，再切入同题包里的辅助题验证跨层迁移能力。

![按角色与职级组合抽题决策树：60 分钟单题深挖与双题联考的四条实战题包](assets/11-rubric-calibration-index/fig-04.svg)

| 应用场景 / 目标角色 | 推荐主考题（60 分钟深挖 1 题） | 推荐联考/加试辅题（90 分钟或二面） | 核心考察重点 |
|---|---|---|---|
| Senior SRE / 后端主力招聘面试 | `05-D1` 多跳重试亚稳态、`06-D5` K8s 优雅下线 502、`04-D1` 热 Key 击穿与请求合并锁 | `06-D1` GC 探针摘除雪崩、`04-D3` Kafka 反复 Rebalance、`05-D4` 超时未传播活锁 | 能否在 5 分钟定界止血、用 Little 定律算清队列与连接池上限、并避开常见调参反噬 |
| Staff / Principal 架构师招聘面试 | `01-D1` 同城三活余量评估、`03-D1` 高延迟强切 RPO、`07-D5` 区域零依赖冷启动、`08-D5` 观测故障域解耦 | `01-D4` 多活双写冲突收敛、`07-D2` CI 宕机回滚自锁、`09-D4` 同城物理共因审计、`10-D5` Ops Agent 共振熔断 | 能否主动质疑前提、推导亚稳态退出深度与物理共因放大倍数、并在成本与风险间划清硬边界 |
| 大促 / 核心变更前 ARB 架构预审 | `02-D1` 主 CDN 切流穿源、`03-D2` 十亿行在线 DDL、`05-D5` 金丝雀低流量功效 | `02-D5` 95 计费突发削峰、`04-D4` 死信回放限速、`07-D4` Spot 回收与配额枯竭 | 把架构评审从「看 PPT 画框图」升级为「当场跑通峰值切流、限速墙与统计样本量验收」 |
| 数据库与有状态基础设施团队演练 | `03-D1` 半同步退化强切、`03-D3` 双写静默漂移、`03-D5` 误删主库冷备 RTO | `03-D4` Raft 慢盘选主抖动、`04-D2` Redis 槽迁移毛刺、`04-D5` 流计算反压超时 | 击碎「热备即备份」「Inplace DDL 零阻塞」「配置推送零双写」三大数据面执念 |
| 平台工程、安全与可观测性团队演练 | `07-D1` Terraform State 防删、`08-D1` mTLS 根轮换死锁、`08-D4` 高基数撑爆 TSDB | `07-D3` 百集群舰队升级、`08-D2` Webhook 超时自锁、`08-D3` 勒索洁净室恢复 | 核查所有自动化控制面、安全校验与监控栈是否与业务同生共死，建立气隙与静态逃生门 |
| 机房设施与 AI Infra 专项评审 | `09-D1` 2N 失电功率封顶、`09-D3` 液冷热失控、`10-D1` 万卡训练 ETTR、`10-D3` 推理 KV 显存与 PD 分离 | `09-D2` UPS Peukert 倒计时、`09-D5` 同批 SSD 固件悬崖、`10-D2` RoCEv2 PFC 死锁、`10-D4` 权重冷启与量化校验机制 | 把软件容灾假设拉回物理电热、微秒级无损网络、显存碎片与语义质量退化的硬现实 |

## 第 3 章 · Pass / Strong / Staff 三档评分跨领域校准表

前十篇的 50 道题各有一套贴合本场景的三档评估标尺，但如果把 10 个技术域的面试官或架构评审员放在同一间校准室里，仍需要一把跨领域的统一度量衡。横向对比全书全部 50 套标尺后，Pass（及格）、Strong（优秀）与 Staff（架构师）三个档位的分水岭高度收敛在四条可观察、可复核的硬维度上。

![Pass / Strong / Staff 三档评分跨领域校准表：四个可观察维度拉齐 10 个技术域](assets/11-rubric-calibration-index/fig-05.svg)

### 3.1 四条跨领域校准维度的行为锚点

每场 60 分钟推演结束后，考官逐维填写可观察原话或白板算式，杜绝模糊评语：

- **维度一 · 定界速度与信号选取（前 20 分钟）**：Pass 能凭 5xx、OOM、高 CPU 缩小范围并给常规止血，但易被全局均值误导；Strong 在前 5 分钟即按故障域、租户、运营商或模型批次切桶，用分位数与语义信号拆穿 200 OK 灰故障与分母稀释 [[13]](https://www.usenix.org/conference/fast18/presentation/gunawi)；Staff 会先核验监控与回滚通道自身是否共因失明，切换异域合成拨测或静态带外通道重建信任基线 [[17]](https://sre.google/sre-book/service-level-objectives/)。
- **维度二 · 物理与排队边界算术（第 20–40 分钟）**：Pass 只有定性直觉，常估错 1 个数量级以上；Strong 能现场用 Little 定律（$`L = \lambda W`$）、M/M/1（$`W = S/(1-\rho)`$）、回源放大（$`(1-h')/(1-h)`$）、重试乘积、带宽墙、Peukert 折损、Young-Daly 或统计功效算出拐点 [[4]](https://sre.google/sre-book/handling-overload/) [[18]](https://sre.google/workbook/canarying-releases/)；Staff 进一步反推物理天花板与迟滞深度（如证明同步 ETTR 锁死在 $`76.22\%`$ 必须改异步，或退出亚稳态必须深砍入口流量至积压归零） [[10]](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)。
- **维度三 · 故障域与共因识别（贯穿 R2–R3）**：Pass 熟悉单机与多可用区冗余，却默认「两份即独立」；Strong 能揪出同路由光缆、同变电站、同批 32,768 小时 SSD 固件、共享 TSDB、fail-closed Webhook 自依赖与双区共控对象；Staff 把故障域治理前移为平台与采购约定，画出 Tier-0 破环图、用洗牌分片把连带受波及率从 $`25\%`$ 压至 $`0.83\%`$ [[6]](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/reducing-scope-of-impact-with-cell-based-architecture.html)。
- **维度四 · 保护机制代价与逃生门设计（第 40–52 分钟）**：Pass 罗列主流组件名却不交代成本、阈值与回滚路径；Strong 给出重试预算、双信任根重叠窗、离线 Break-Glass 静态通道与分级下电顺序，并明确演练验收口径；Staff 展现二阶思维，主动点出新保护机制自身的失效边界（请求合并锁（Singleflight）反噬、Unaligned 掩盖反压、Agent 与 HPA 共振过载 $`118\%`$）并定量权衡 FinOps 预算 [[15]](https://docs.aws.amazon.com/wellarchitected/latest/framework/reliability.html) [[7]](https://aws.amazon.com/builders-library/static-stability-using-availability-zones/)。

### 3.2 五大代表领域的横向定级锚点对照

| 锚点题 | Pass（合格执行者） | Strong（独立负责人） | Staff（边界定义者） |
|---|---|---|---|
| 多活切流 `01-D1` | 知道三切二负载升高，但误信日常 60% 可直接接管 | 算出三切二 90% 叠放大达 118.94% 必崩，要求先降级并硬弃载 | 反推静态日利用率上限 40.36%，对照 N+1 与分级弃载 FinOps，废除低峰假演练 |
| 数据库切主 `03-D1` | 盲目强切追 RTO，或空等零丢失却说不清耗时 | 区分未送达 18 s 与已落中继 78 s，先封旧主并量化等待仅损 28.8 万美元 | 按交易等级定义读降级 + 补偿对账，将半同步退化约定与游离事务回补写成事前决策表 |
| 控制回路 `05-D1` | 提议把重试从 2 次改成 1 次并给下游扩容 | 算出三跳上限 27 倍与 4.51 倍锁死拐点，用重试预算 + 入口弃载 + 禁重试 429/503 破环 | 画出迟滞环证明须深砍流量至积压归零，将重试预算与 Deadline 透传写进全站 SDK 基线 |
| 观测失明 `08-D5` | 建议双活监控 + 多通道短信，默认零告警即健康 | 揪出业务与监控同区同认证共因，提异云元监控 + 缺失心跳告警（Dead Man's Switch） + 3/4 拨测压误报至 1 次/年 | 拒绝全量跨云搬迁，设计「明细留主区、黄金指标与带外迁异云」分层成本并算 20 min MTTD 收益 |
| 物理与 AI `10-D1`/`09-D1` | 调同步快照间隔或把 2N 告警调低后等人工处理 | 证同步 ETTR 顶死 76.22% 须改异步+温备；算 2N 412 s 跳闸须自动分级封顶 | 打通硬件失效率、液冷秒级热容、请求合并锁与自动降功，严禁人工工单守分钟级物理红线 |

### 3.3 一票降档规则与校准委员会核查清单

1. **致命反模式一票降档**：命中第 4 章任意反模式且经一次提示仍坚持者，无论其余维度多流畅，不得评为 Strong 或 Staff。
2. **算术失真封顶**：第二轮拒绝估算或估算偏差超过 1 个数量级（10 倍）且提示后仍无法修正者，最高给 Pass（Staff 岗直接不通过）。
3. **跨层联动门槛**：主动穿透至少两层基础设施揪出隐性耦合（如 502 追到 EndpointSlice 与 `preStop` 并行计时、TPOT 抖动追到 32k Prefill 抢占 KV 碎片），才满足 Staff 必要条件。
4. **15 分钟原话留痕**：会后 15 分钟内须记录首条止血动作、白板算式误差、二阶风险与命中反模式编号；无行为证据的评分在校准会上无效。

## 第 4 章 · 全书高频 10 类致命反模式总图谱

前十篇 50 题共拆解 150 条单题致命反模式，横向聚类后收敛为 10 类跨层反复现身的认知与工程通病。真实生产事故（[PM-01](https://zyaochen.github.io/outage-anatomy/01-meta-2021-bgp-lockout/)、[PM-08](https://zyaochen.github.io/outage-anatomy/08-aws-useast1-2021-network-auto/)、[PM-12](https://zyaochen.github.io/outage-anatomy/12-gitlab-2017-db-backup-fail/)、[PM-15](https://zyaochen.github.io/outage-anatomy/15-gcp-unisuper-2024-deletion/)、[PM-21](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/)、[PM-22](https://zyaochen.github.io/outage-anatomy/22-anthropic-2025-silent-degrade/)）几乎无一例外同时命中两到四类。

![全书 50 题 10 类高频致命反模式共振图：局部“正确操作”如何连环锁死全站](assets/11-rubric-calibration-index/fig-06.svg)

### 4.1 十大高频反模式总表与全书题号反查

| 编号 | 高频反模式类别 | 跨层共性失效机理 | 精确命中题号（DRILL-NN-Dk） | 架构评审必杀追问 |
|---|---|---|---|---|
| A1 | 均值与绿灯幻觉 | 用全球聚合指标、分钟均值、5xx 绿灯或低峰演练遮蔽区域黑洞、200 OK 灰故障、短周期节流与静默退化 | `01-D1/D3/D5`、`02-D3`、`05-D5`、`06-D3`、`08-D5`、`10-D2/D4` | 「如果 1% 核心租户或单运营商全挂、或模型返回 200 OK 乱码，你哪条告警会在 5 分钟内响？」 |
| A2 | 名义冗余与假备份 | 拿总容量大于峰值替代静态稳定余量，把热复制当防误删备份，把计费折扣（RI/SP）当物理库存预留，把 Guaranteed QoS 当全维隔离 | `01-D1`、`02-D1`、`03-D5`、`06-D4`、`07-D4`、`08-D3`、`09-D1` | 「如果现在立刻少掉一个可用区或误删主库，不靠云上现买机器，靠现有冷备多久能把最后一条业务写完？」 |
| A3 | 忽略状态粘滞的一键切流 | 迷信低 DNS TTL、瞬时删路由或粗暴 `SIGTERM` 关停，无视递归缓存钳制、长连接复用、在途事务与异步端点传播窗口 | `01-D3`、`02-D2/D5`、`03-D3`、`06-D2/D5` | 「权重调零 5 分钟后还有一半老连接咬死旧机房怎么办？`preStop` 和 `terminationGracePeriodSeconds` 是并行还是串行？」 |
| A4 | 多层无预算重试与同步惊群 | 每一跳各自开看似保守的 2–4 次重试、采用零抖动固定退避、对 429/503 继续重试、在亚稳态期仅温柔限流 10% | `02-D4`、`04-D1/D4`、`05-D1/D3`、`08-D1` | 「请把端侧、网关、RPC、定时任务的重试次数相乘；如果全网整点同步续期或半开探针，下游能扛住几倍峰值？」 |
| A5 | 逆向调参制造振荡与活锁 | 越慢越把探针/超时调短或反过来无限放宽，越抖越缩 HPA 采样期，积压时盲扩 Pod 或加大批大小，反压下死调同步参数 | `03-D4`、`04-D2/D3/D5`、`05-D2/D4`、`06-D1/D3`、`10-D1/D4` | 「你的控制周期比观测滞后 + 冷启动总死区短了多少？探针比 GC 停顿短时会不会把活节点轮流摘死？」 |
| A6 | 物理与批次共因击穿逻辑多活 | 用单区不可用度平方签 SLA，忽略同变电站、同沟光缆、同批固件寿命悬崖、大池合并连带受波及与无第三仲裁对称双活 | `01-D2/D4`、`03-D2/D4`、`07-D3`、`09-D2/D3/D4/D5` | 「请出示两座机房物理光缆路由图与 SSD 采购批次表；如果同批固件同时到达 32,768 小时，集群重建速率追得上报废速率吗？」 |
| A7 | 救火通道与受灾业务同域自锁 | 把 CI/GitOps、路由数据库、监控 TSDB、告警出口、身份认证或 fail-closed Webhook 托管在被管业务同一故障域 | `01-D2`、`02-D3`、`07-D2/D5`、`08-D2/D4/D5`、`09-D2` | 「当主集群 API 挂死、SSO 不可用、主区监控全盲时，你在笔记本上敲哪条静态命令能在 2 分钟内把旧版本推上去？」 |
| A8 | 无保护机制全量破坏与二次冲垮 | 事故恐慌期执行全站 Purge-All、`RESET REPLICA` 强切、无人值守自动 Apply、死信直灌主队列或无隔离回放异常配置 | `02-D2`、`03-D1`、`04-D4`、`07-D1/D5`、`08-D1/D3` | 「这条紧急命令在最坏情况下会删掉多少状态、放大多少倍回源或回放流量？有没有不可绕过的速率上限和请求合并锁？」 |
| A9 | 拿慢速编排或人工守物理红线 | 在 412 秒跳闸、3.45 分钟 UPS 折返点、47 秒失冷升温或 94 微秒 PFC 死锁面前依赖人工工单、慢速排空或软性 Prompt | `09-D1/D2/D3`、`10-D2/D5` | 「物理热脱扣或微秒级反压留给你的反应窗只有几秒到几分钟，为什么执行器还要等人类点审批按钮？」 |
| A10 | 无互斥多环自动化与语义盲放 | 在已有 HPA/Rollout 之上无互斥叠套自愈 Agent、不控全局在途不可用上限、凭低 5xx 加百条烟测放行量化与编译变更 | `05-D5`、`06-D1`、`07-D2`、`10-D3/D4/D5` | 「如果新上的自愈 Agent、HPA 和发布控制器同时改同一批节点，谁拿分布式租约互斥锁？全局最大并发不可用红线锁在引擎层了吗？」 |

### 4.2 十类反模式的深层机理与工程破解

- **A1（均值幻觉）与 A2（名义冗余与假备份）**：聚合误差、分钟均值与热备绿灯掩盖了三类非线性悬崖——分母稀释把单运营商 95% 断流藏在 $`0.76\%`$ 全球跌落里（`02-D3`）；100 ms CFS 周期让 30% 均值容器冻结 87.5 ms（`06-D3`）；未实测 6 TiB 冷备暴露 22.15 h 单流恢复墙（`03-D5`）。唯一破解是按故障域分桶、峰值真实压测与端到端冷恢复实演 [[11]](https://sre.google/sre-book/testing-reliability/)。
- **A3（忽略状态粘滞）与 A4（多层无预算重试）**：低 DNS TTL 管不住递归钳制和 HTTP/2 长连（`01-D3`），叠加各跳「保守」2–4 次重试把短抖动乘积放大 $`4.5\times`$ 至 $`8.2\times`$（`02-D4`、`05-D1`），锁死亚稳态数小时 [[8]](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) [[3]](https://sigops.org/s/conferences/hotos/2021/papers/hotos21-s11-bronson.pdf)。破解四件套：切流先发 `GOAWAY` 与 `MAX_CONNECTION_AGE`、全链路 10% 重试预算、429/503 禁重试、进亚稳态后大幅硬弃载至积压归零 [[9]](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)。
- **A5（逆向调参）与 A8（无保护机制全量动作）**：3.2 s GC 配 2.5 s 探针（`06-D1`）、HPA 振荡缩周期（`05-D2`）、串页按 Purge-All（`02-D2`）、延迟强切丢 1,950 MiB 中继日志（`03-D1`），都是在反馈回路里加了反号或过强增益。破解须把危险动作做成带硬上限的状态机：探针留足 STW 余量并锁死最大摘除比，冷却窗覆盖总死区，清理、回放与销毁强制走分片速率桶与双人审批 [[5]](https://sre.google/sre-book/addressing-cascading-failures/)。
- **A6（物理与批次共因）与 A7（救火通道同域自锁）**：同变电站、同沟光缆、单楼水冷或同批 32,768 小时 SSD 固件可一次击穿逻辑多活（`09-D3/D4/D5`）；CI、SSO、TSDB 或 fail-closed Webhook 与业务同域则直接锁死止血路径（`07-D2`、`08-D2/D4/D5`）。破解无捷径：核对物理路由与电力馈线、多批次混排硬件、季度演练 Tier-0 断网自举，并将 Break-Glass 静态通道与异云元监控彻底剥离生产域 [[12]](https://sre.google/sre-book/managing-incidents/)。
- **A9（慢速编排守物理红线）与 A10（多环自动化共振与语义盲放）**：80 kW 液冷断流秒级降频（`09-D3`）、400G RoCEv2 在 2.1 μs 超出 XOFF 并 94 μs 三跳死锁（`10-D2`），远快于人工审批；Ops Agent 无分布式互斥锁与全局不可用封顶时与 HPA 共振（`10-D5`），量化缺陷裹着 200 OK 静默潜伏（`10-D4`）。破解须将分钟级与微秒级保护下沉硬件/本机确定性策略，把 Agent 权限与速率上限硬编码进引擎层，并将统计功效达标的在线质量评测升格为与 5xx 同级的阻断校验机制 [[18]](https://sre.google/workbook/canarying-releases/) [[16]](https://principlesofchaos.org/)。

## 参考文献

[1] Betsy Beyer, Chris Jones, Jennifer Petoff, Niall Richard Murphy. Site Reliability Engineering: How Google Runs Production Systems (Table of Contents) [https://sre.google/sre-book/table-of-contents/](https://sre.google/sre-book/table-of-contents/)

[2] Acacio Cruz, Vivek Rau. The Evolving SRE Engagement Model (PRR) — Site Reliability Engineering [https://sre.google/sre-book/evolving-sre-engagement-model/](https://sre.google/sre-book/evolving-sre-engagement-model/)

[3] Nathan Bronson, Abutalib Aghayev, Aleksey Charapko, Timothy Zhu. Metastable Failures in Distributed Systems — HotOS 2021 [https://sigops.org/s/conferences/hotos/2021/papers/hotos21-s11-bronson.pdf](https://sigops.org/s/conferences/hotos/2021/papers/hotos21-s11-bronson.pdf)

[4] Alejandro Forero Cuervo, Sarah Chavis. Handling Overload — Site Reliability Engineering [https://sre.google/sre-book/handling-overload/](https://sre.google/sre-book/handling-overload/)

[5] Mike Ulrich. Addressing Cascading Failures — Site Reliability Engineering [https://sre.google/sre-book/addressing-cascading-failures/](https://sre.google/sre-book/addressing-cascading-failures/)

[6] AWS Well-Architected Whitepaper: Reducing the Scope of Impact with Cell-Based Architecture [https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/reducing-scope-of-impact-with-cell-based-architecture.html](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/reducing-scope-of-impact-with-cell-based-architecture.html)

[7] Becky Weiss, Mike Furr. Static Stability Using Availability Zones — Amazon Builders' Library [https://aws.amazon.com/builders-library/static-stability-using-availability-zones/](https://aws.amazon.com/builders-library/static-stability-using-availability-zones/)

[8] Marc Brooker. Timeouts, Retries, and Backoff with Jitter — Amazon Builders' Library [https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

[9] David Yanacek. Using Load Shedding to Avoid Overload — Amazon Builders' Library [https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)

[10] Lexiang Huang et al. Metastable Failures in the Wild — USENIX OSDI 2022 [https://www.usenix.org/conference/osdi22/presentation/huang-lexiang](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)

[11] Alex Perry, Max Luebbe. Testing for Reliability — Site Reliability Engineering [https://sre.google/sre-book/testing-reliability/](https://sre.google/sre-book/testing-reliability/)

[12] Andrew Stribblehill. Managing Incidents — Site Reliability Engineering [https://sre.google/sre-book/managing-incidents/](https://sre.google/sre-book/managing-incidents/)

[13] Haryadi S. Gunawi et al. Fail-Slow at Scale: Evidence of Hardware Performance Faults in Large Production Systems — USENIX FAST 2018 [https://www.usenix.org/conference/fast18/presentation/gunawi](https://www.usenix.org/conference/fast18/presentation/gunawi)

[14] Andrew Widdowson. Accelerating SREs to On-Call and Beyond (Wheel of Misfortune) — Site Reliability Engineering [https://sre.google/sre-book/accelerating-sre-on-call/](https://sre.google/sre-book/accelerating-sre-on-call/)

[15] AWS Well-Architected Framework: Reliability Pillar [https://docs.aws.amazon.com/wellarchitected/latest/framework/reliability.html](https://docs.aws.amazon.com/wellarchitected/latest/framework/reliability.html)

[16] Principles of Chaos Engineering [https://principlesofchaos.org/](https://principlesofchaos.org/)

[17] Chris Jones, John Wilkes, Niall Murphy. Service Level Objectives — Site Reliability Engineering [https://sre.google/sre-book/service-level-objectives/](https://sre.google/sre-book/service-level-objectives/)

[18] David Ferguson, Betsy Beyer et al. Canarying Releases — The Site Reliability Workbook [https://sre.google/workbook/canarying-releases/](https://sre.google/workbook/canarying-releases/)

上一篇：[DRILL-10](./10-ai-training-inference-agents.md) · [目录](./README.md)
