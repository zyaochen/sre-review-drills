# DRILL-04｜数据面与有状态｜缓存击穿、消息队列重平衡与流处理反压五题推演

> 缓存、消息队列与流计算常被当作保护核心数据库的「三道减震器」，但在有状态数据面的架构评审中，最危险的盲区恰恰在于把减震器本身当成无界且无阻塞的黑盒。一次热 Key 过期、一个 128 MiB 大键搬迁、一段被拉长的消费批次，或者一条忘记配置 TTL 的状态流，都会在几十秒内把原本隔离故障的异步缓冲反向改造成流量放大器与全局队头阻塞源。

## 核心结论

本篇聚焦数据面与有状态中间件层最易失手的五道开放推演：大促热 Key 失效击穿与合并锁反噬、Redis 集群扩缩容槽位迁移毛刺、Kafka 消费组反复重平衡停摆、死信队列集中回放二次打垮下游核心库，以及有状态流计算 Checkpoint 反压超时与 RocksDB 写放大。这五道题反复检验同一组物理红线：

- **热 Key 治理先卸入口流量，再谈回源合并**：单热键 150,000 QPS 叠加 8 KiB 载荷在缓存未失效前已撞穿单分片 120,000 QPS 上限与 10 Gbps 网卡（9.83 Gbps）。靠分布式锁自旋或裸 Singleflight 兜底只会制造 135 万 QPS 轮询风暴或拖死 30 万协程；治本是 3 秒 L1 本地缓存降流 3,750 倍，配合逻辑过期与概率提前刷新把 DB 负载压至 0.04%。
- **单线程内存引擎扩容看最大单键停顿**：Redis Cluster 扩容搬迁 5,461 槽时，128 MiB 大键同步 `MIGRATE` 冻结源端主线程 2.57 秒、堆积 15.4 万条命令，让 50 ms 超时叠 1 次重试打爆 117.2% 连接池；须先拆至 128 KiB（停顿压至 2.37 ms）再按 20 MiB/s 限速单槽迁移。
- **消费组吞吐崩塌常始于盲目收紧超时**：把 `max.poll.interval.ms` 压至 60 秒却留 1,000 条大批次，75 ms 慢下游即连环触发 Eager 全局 STW，将 48 Pod 占空比砸至 28%、10 分钟积压 864 万条；须以静态成员（KIP-345）+ 协作重平衡（KIP-429 / KIP-848）+ 50 条小批破环。
- **死信回放严禁混回主 Topic**：全速重放 270 万死信将总写入推至 14,640 TPS（146.4% 写墙），混入主队列更以 FIFO 队头阻塞把实时订单拖至 270 秒；即使限速 2,000 TPS，2% 的 500 ms 慢锁毒丸经 5 次重试也占满 91.07% 线程池。标准防线是独立低优通道、零重试毒丸隔离与动态速率桶。
- **流计算非对齐检查点只是止血绷带**：反压下热分区 600 events/s 让对齐屏障排队 327.68 秒超时，开启 Unaligned 虽可 1 秒内保住位点，但快照膨胀 2.31 倍至 10.58 GiB；长期须补 7 天 State TTL 将 RocksDB 写放大从 16 压至 7 守住 500 MiB/s NVMe，并打散热键。

| 题号 | 场景命题 | 核心物理与排队约束 | 区分 Staff 级的关键判据 | 对应 SRE 正传 |
|---|---|---|---|---|
| 演练 1 | 大促热 Key 失效击穿与合并锁反噬 | 10 Gbps 单分片网卡墙（9.83 Gbps）、9 轮自旋 135 万 QPS、L1 3,750x 卸流 | 识破分布式锁自旋反噬与裸 Singleflight 慢查传染，用 L1 + 逻辑过期 + XFetch 化解 | DATA-14 / DATA-15 / EDGE-07 / CTL-03 |
| 演练 2 | Redis 集群扩容槽位迁移尾延迟毛刺 | 128 MiB 大键主线程冻结 2,574.85 ms、50 ms 超时重试占满 117.2% 连接池 | 拆出 DUMP+传输+RESTORE+DEL 四段阻塞，先拆 128 KiB 子键并设 20 MiB/s 限速 | DATA-14 / DATA-04 / RT-05 / CTL-02 |
| 演练 3 | Kafka 消费组反复 Rebalance 停摆 | 占空比跌至 28%（9.6k < 24k）、滚动发版 48 次 STW 积压 2,073.6 万条 | 拒绝缩紧 poll 超时，组合静态成员 + 协作重平衡 + 50 条小批次留出 80 倍余量 | DATA-16 / RT-13 / CTL-03 / PM-07 |
| 演练 4 | 死信队列集中回放二次打垮核心库 | 14,640 TPS 撞穿 10k 写墙、FIFO 队头阻塞 270 s、2% 毒丸吞噬 91.07% 线程池 | 严禁回灌主 Topic，拆出毒丸零重试隔离与峰 1.5k / 谷 5.5k 自适应速率桶 | DATA-04 / RT-13 / RT-14 / CTL-06 |
| 演练 5 | 有状态流计算 Checkpoint 反压与状态膨胀 | 热分区屏障对齐 327.68 s 超时、Unaligned 膨胀 2.31x、WA=16 写 937.5 MiB/s 撞盘 | 明确 Unaligned 仅作止血与恢复代价，补 State TTL 压 WA 至 7 并根治热键与 Sink 瓶颈 | DATA-24 / DATA-03 / RT-08 / OBS-03 |

![数据面缓存与流系统五类雪崩都源于吞吐错配与隐性阻塞](assets/04-cache-mq-streaming-overload/fig-01.svg)

---

## 演练 1 · 大促热 Key 失效击穿与分布式合并锁反噬

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/04.py` 复算）：

- **拓扑与容量基线**：大促详情服务部署在 $`M = 120`$ 个无状态 Pod，访问 16 分片 Redis Cluster，底层为一主两从 MySQL。单 Redis 分片（8 KiB 载荷）极限 $`C_{\text{redis}} = 120{,}000\text{ QPS}`$（安全线 $`90{,}000\text{ QPS}`$）、出口网卡 $`10\text{ Gbps}`$；MySQL 只读上限 $`C_{\text{db}} = 8{,}000\text{ QPS}`$（70% 安全线 $`5{,}600\text{ QPS}`$），每 Pod 20 条 DB 连接（总池 $`2{,}400`$），工作线程池 200。
- **热点与延迟特征**：爆款 `sku:top1`（$`V = 8\text{ KiB}`$）峰值 $`Q_{\text{hot}} = 150{,}000\text{ QPS}`$（$`1{,}250\text{ QPS/Pod}`$），Cache-Aside 固定 TTL 60 秒；整点同步上架 $`K = 200`$ 个爆款对齐 60 秒 TTL。MySQL 正常查耗时 $`12\text{ ms}`$，过载飙升至 $`180\text{ ms}`$。
- **SLO 与评审矛盾**：SLO 99.99%、P99 $`\le 30\text{ ms}`$。研发提出方案 A（进程内 `singleflight`）与方案 B（Redis `SET NX PX 500` 互斥锁 + 20 ms 轮询）。推演聚焦 `00:01:00` 整点失效瞬间。

![热 Key 击穿靠本地二级缓存与逻辑过期化解而非盲目加分布式锁](assets/04-cache-mq-streaming-overload/fig-02.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「零点刚过 10 秒，`sku:top1` 还没过期，Shard-07 P99 已跳到 45 ms；到 `00:01:00` 失效瞬间，方案 B（分布式锁 + 20 ms 自旋）全站 502 且连坐普通商品，MySQL 却未打满。为何加锁死得更快？前 5 分钟看哪三组信号，第一刀砍向哪里？」
- **常见卡点**：把击穿等同于 DB 打死，忽略了两道并行天花板：失效前 15 万 QPS 乘 8 KiB 已打穿单分片 CPU（125%）与 10 Gbps 网卡（98.3%）；失效后自旋把 15 万请求锁死在应用线程池与单分片 Redis 轮询回路中。
- **观测信号与第一动作**：
  1. 锁定三组信号：分片级 CPU、出口带宽与热点采样；应用线程池活跃数与 `lock:*` 命令占比；MySQL 活跃连接与慢查耗时。
  2. 第一刀直切热键：立即开应急 L1 本地内存兜底（TTL 3–5 秒加抖动），关停 `sleep(20ms)` 同步自旋——未抢锁直接返回旧值或静态降级壳 [[1]](https://www.usenix.org/system/files/conference/nsdi13/nsdi13-final170_update.pdf) [[15]](https://sre.google/sre-book/handling-overload/)，3 秒内将 Shard-07 流量压缩 3,750 倍。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「研发负责人提议放弃分布式锁，改回方案 A（进程内 `singleflight`）且不加本地缓存，因为运营担心 3 秒内看到旧价。请现场算出两个最易漏算的极限风险：200 个整点上架的热 Key 同步过期会向 MySQL 砸入多少并发？若 `sku:top1` 领跑查询卡死 2 秒会怎样？兼顾改价时效的折中契约怎么定？」
- **方案对照**：
  - 裸 `singleflight` 路线：单机合并拦不住跨 120 Pod 的 200 键对齐过期，瞬时涌入 MySQL 达 24,000 并发（容量 3.0 倍、连接池 10.0 倍）。更致命的是队头传染：裸调阻塞的 `singleflight.Do()` 而无 `DoChan + Context 超时 + Forget` 护栏 [[3]](https://pkg.go.dev/golang.org/x/sync/singleflight)，领跑协程卡死 2 秒将锁死全集群 300,000 个协程并集体超时。
  - L1 本地缓存 + 逻辑过期 + XFetch 路线：详情与展示价容忍 1–3 秒弱一致（扣库存走强一致路径），每 Pod 启用 Top 5,000 热键 TinyLFU 本地缓存（仅占 39.06 MiB，TTL 3 秒 ±20% 抖动）叠加 Pub/Sub 改价主动失效（改价可见延迟压至 200 ms 内）；Redis 层改用逻辑过期配 XFetch 概率提前刷新 [[2]](https://www.vldb.org/pvldb/vol8/p886-vattani.pdf)，后台异步续期彻底解耦读延迟与回源。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「日常直播带货常突发未申报热 Key，且实时配额等强一致读不能用 3 秒本地缓存。平台层如何消除人工申报并根治单分片网卡墙？」
- **根治架构**：
  - 流式热点自动探测：用 Count-Min Sketch 或 HeavyKeeper 秒级识别超阈值热键并动态推送 SDK——弱一致类自动升入 L1，强一致读类自动复制为 `sku:top1#0` .. `sku:top1#7` 散列至 8 分片，单分片出口从 9.83 Gbps 均摊至 1.23 Gbps。
  - 统一 SDK 契约：强制所有写入加 ±15% 随机 TTL 抖动；回源层内置 Facebook Memcache Leases 语义 [[1]](https://www.usenix.org/system/files/conference/nsdi13/nsdi13-final170_update.pdf) 防惊群与旧写覆盖；禁止裸调 `singleflight.Do()`，统一封装带独立超时与 50 ms `Forget()` 的安全合并原语 [[16]](https://sre.google/sre-book/addressing-cascading-failures/)。

### 信封背面算术

以下公式与 `spec/calc/04.py` 中 `drill_1_hotkey_stampede_singleflight()` 实跑结果逐位一致。

1. **缓存未过期前的单分片 CPU 与 10 Gbps 网卡天花板**：

$$\rho_{\text{cpu}} = \frac{150{,}000}{120{,}000} = 125.00\%, \qquad B_{\text{egress}} = \frac{150{,}000 \times 8{,}192 \times 8}{10^9} = 9.8304\text{ Gbps}\;(98.30\%)$$

2. **裸 Cache-Aside 击穿与连接池崩塌**：

正常 12 ms 窗口内有 $`150{,}000 \times 0.012 = 1{,}800`$ 个并发穿透，瞬时到达率达 MySQL 上限的 $`150{,}000 / 8{,}000 = 18.75`$ 倍；慢查 180 ms 时在途并发为：

$$N_{\text{inflight}} = 150{,}000 \times 0.180 = 27{,}000\;(225.0/\text{Pod}), \qquad \frac{27{,}000}{2{,}400} = 11.25\times$$

3. **裸 Singleflight 对齐过期浪涌与 2 秒领跑卡死传染**：

$$Q_{\text{sf,wave}} = 120 \times 200 = 24{,}000\;(3.0\times C_{\text{db}},\;10.0\times\text{DB 池}), \qquad N_{\text{hang,fleet}} = 150{,}000 \times 2.0 = 300{,}000$$

4. **分布式互斥锁自旋放大与线程池耗尽**（180 ms 慢查 / 20 ms 轮询 = 9 轮）：

$$Q_{\text{redis,mutex}} = 150{,}000 \times 9 = 1{,}350{,}000\text{ QPS}\;(11.25\times C_{\text{redis}}), \qquad \rho_{\text{worker}} = \frac{1{,}250 \times 0.180}{200} = 112.50\%$$

5. **L1 本地缓存（3 秒 TTL）+ 逻辑过期与 XFetch 收益**：

$$Q_{\text{redis,L1}} = \frac{120}{3.0} = 40.0\text{ QPS}\;(\text{压缩 } 3{,}750\times,\;2.621\text{ Mbps}), \qquad M_{\text{L1}} = \frac{5{,}000 \times 8\text{ KiB}}{1{,}024} = 39.06\text{ MiB}$$

逻辑过期配合 XFetch（$`t - \delta \beta \ln(U) \ge \text{expiry}`$）异步续期后，200 个热键对 MySQL 的稳态回源总计仅 $`200 / 60 = 3.33\text{ QPS}`$（占数据库上限 $`0.0417\%`$）。

```text
# spec/calc/04.py --json -> drill_1 复算输出
pre-expiry: shard_cpu=125.0%, egress=9.8304 Gbps (98.3% of 10G NIC)
naive stampede: 18.75x DB cap, 12ms misses=1,800, slow inflight=27,000 (11.25x pool 2,400)
singleflight: 200 aligned keys=24,000 DB queries (3.0x DB / 10.0x pool); 2s hang blocks 2,500/pod (300,000 fleet)
mutex spin (20ms/180ms=9 rounds): Redis=1,350,000 QPS (11.25x shard), pod workers=225/200 (112.5%)
L1 (3s) + logical expiry: Redis=40.0 QPS (-3,750x, 2.621 Mbps), L1 RAM=39.06 MiB, 200 keys DB=3.33 QPS (0.0417%)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 物理瓶颈定界 | 指出失效会打穿数据库，知道分布式锁自旋会加重 Redis 负担。 | 算出缓存未过期前 15 万 QPS 与 8 KiB 已逼近 10 Gbps 网卡上限，定位单分片先崩。 | 5 分钟内同时量化网卡 9.83 Gbps、9 轮自旋 135 万 QPS 与线程池 112.5% 耗尽三条放大链。 |
| 合并原语盲区 | 提出用 `singleflight` 合并回源并给 TTL 加随机抖动。 | 识破 200 键对齐过期跨百 Pod 仍砸出 24,000 并发，并预警领跑协程慢查传染。 | 给出 `DoChan + Context 超时 + Forget` 安全写法，区分弱一致 L1 与强一致多副本键 + Lease 路线。 |
| 长期平台防线 | 建议大促前人工梳理热键清单并预热到本地内存。 | 算出 L1 3 秒降流 3,750 倍与 39.06 MiB 内存代价，结合逻辑过期加 XFetch 异步刷新。 | 设计流式热点自动探测（HeavyKeeper/CMS）+ 动态 L1/多副本路由 + Pub/Sub 主动失效闭环。 |

### 致命反模式

- **反模式 1：用 Redis `SET NX` 分布式锁配应用层 `sleep` 自旋防击穿**。慢查 180 ms 触发 9 轮轮询，瞬间把单分片打至 11.25 倍过载并抽干业务线程池，连坐同分片非热点业务；若锁持有人 GC 停顿超过 500 ms 锁提前过期，还会引发第二波并发重建。
- **反模式 2：直接调用无超时的 `singleflight.Do()` 且不设 L1 本地缓存**。单次领跑慢查卡住 2 秒会连坐拖死全集群 30 万协程；且面对整点对齐过期的 200 个热键，跨 120 Pod 的「每机 1 次」汇总仍会 10 倍打爆数据库连接池 [[3]](https://pkg.go.dev/golang.org/x/sync/singleflight)。
- **反模式 3：所有缓存统一设整数 TTL 且无异步续期**。统一 60 秒 TTL 在大促整点预热下等于人为制造定时共振雪崩；必须叠加随机 TTL 抖动并对核心爆款实施逻辑过期与 XFetch 提前刷新 [[2]](https://www.vldb.org/pvldb/vol8/p886-vattani.pdf)。

### 回归 SRE 正传

- [DATA-14｜内存缓存高可用：Redis 单线程阻塞、大 Key/热 Key、穿透击穿雪崩、fork 写时拷贝与槽迁移](https://zyaochen.github.io/sre-data/14-redis-cache-anomalies/)：系统梳理热键识别、多级缓存分级与穿透击穿雪崩防御体系。
- [DATA-15｜缓存与数据库一致性：Cache-Aside 并发脏写、延迟双删盲区、CDC 异步失效与 Lease 租约护栏](https://zyaochen.github.io/sre-data/15-cache-db-consistency/)：详解 Memcache Leases 语义、CDC 主动失效与强弱一致边界切分。
- [EDGE-07｜请求合并与回源惊群治理：Collapsed Forwarding、stale-while-revalidate 与热点失效防雪崩](https://zyaochen.github.io/sre-edge/07-request-coalescing-thundering-herd/) 与 [CTL-03｜亚稳态故障：触发与维持效应、迟滞环、重试放大与恢复所需的降载深度](https://zyaochen.github.io/sre-control/03-metastable-failures/)：剖析请求合并的超时护栏与重试维持效应。

---

## 演练 2 · Redis 集群扩缩容槽位迁移导致 P99 尾延迟毛刺

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/04.py` 复算）：

- **拓扑与扩容规模**：信息流 Redis Cluster 从 $`N_1 = 8`$ 主分片（2,048 槽/分片、$`24\text{ GiB}`$/分片，总 $`192\text{ GiB}`$）在线扩容至 $`N_2 = 12`$ 主分片（1,365 槽、$`16\text{ GiB}`$），共迁出 $`5{,}461`$ 槽（683 槽、$`8\text{ GiB}`$/旧分片，总 $`64\text{ GiB}`$）。
- **流量与客户端契约**：单分片稳态 $`Q_{\text{shard}} = 60{,}000\text{ QPS}`$，常规耗时 $`0.08\text{ ms}`$、机房 RTT $`0.4\text{ ms}`$。80 个 Pod 每台共享连接池 $`P = 64`$（总池 $`5{,}120`$），超时 $`50\text{ ms}`$ 且默认重试 1 次，P99 SLO $`\le 5\text{ ms}`$。
- **隐患与触发**：21:00 直接执行并发 `reshard` 且关闭 `lazyfree-lazy-server-del`；Shard-03 潜伏 $`128\text{ MiB}`$（40 万字段）大键 `feed:timeline:vip`。迁移带宽 $`1\text{ Gbps}`$（$`119.21\text{ MiB/s}`$），DUMP $`200\text{ MiB/s}`$、RESTORE $`180\text{ MiB/s}`$、同步 DEL $`150\text{ ms}`$。

![单个 128 MiB 大 Key 同步 MIGRATE 会冻结主线程 2.57 秒并打爆连接池](assets/04-cache-mq-streaming-overload/fig-03.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「`reshard` 启动 2 分钟，Shard-03 无响应 2.6 秒，80 个 Pod 瞬间报 `PoolExhaustedException` 并连坐健康分片。为何在线扩容打挂全集群？前 5 分钟怎么定界，第一动作是什么？」
- **常见卡点**：误以为槽迁移异步执行；实则 Redis `MIGRATE` 在源端主线程严格同步阻塞 [[4]](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) [[5]](https://redis.io/docs/latest/commands/migrate/)，单键冻结超 2.5 秒叠 50 ms 超时重试瞬间抽干上游共享连接池。
- **观测信号与第一动作**：
  1. 锁定三组证据：`LATENCY LATEST` / `SLOWLOG GET` 查超 2,500 ms 的 `MIGRATE` [[6]](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)；`CLUSTER SLOTS` 与 `-ASK` 计数；业务连接池活跃数与分片超时分布。
  2. 第一动作止血：中止 `reshard` 并以 `CLUSTER SETSLOT <slot> STABLE` 清理悬空槽位；客户端重试归零切断 2 倍池抽干，跳过大键槽位。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「业务拒绝停服且本周须完成 8 扩 12，大键仍在写入。若运维提议『改凌晨 03:00 跑并把超时调大到 5 秒扛过去』，你同意吗？请算出 128 MiB 大键冻结多久、积压多少命令；改安全路线须拆到多大、限速多少、总耗时多久？」
- **方案对照**：
  - 凌晨硬扛 + 调大超时（否决）：即便低峰流量跌至 20%（12,000 QPS），128 MiB 大键同步 `MIGRATE` 仍冻结主线程 2,574.85 ms（DUMP 640 + 传输 1,073.74 + 目标 RESTORE 711.11 + 同步 DEL 150 ms）[[5]](https://redis.io/docs/latest/commands/migrate/)；拉大超时至 5 秒后 2.57 秒冻结仍锁死约 30,900 条请求，照样击穿 5,120 连接池，甚至触发 `cluster-node-timeout` 误切主。
  - 拆键 + 异步释放 + 限速搬迁（通过）：从节点拉取离线 RDB 定位所有超 512 KiB 或 5,000 元素的大键 [[7]](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/)；将 `feed:timeline:vip` 拆为 1,024 个 128 KiB 子键并用 `UNLINK` 清理旧键，开启 `lazyfree-lazy-server-del yes`。单子键停顿骤降 1,087.3 倍至 2.37 ms（稳守 5 ms SLO）。单源限速 20 MiB/s（单源并发 1 槽、`--cluster-pipeline 10`），8 旧分片并行迁出 8 GiB 仅需 6.83 分钟（两波串行 13.65 分钟）。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「Redis Cluster 的 `MIGRATE` 天然怕大键与跨槽操作，平台层如何保证百个集群扩缩容再不踩毛刺雷？」
- **根治架构**：
  - 事前大键硬门禁：每日离线分析从节点 RDB 画像，扩容编排器在发现未拆大键或关闭 `lazyfree` 时直接拦截任务。
  - 客户端舱壁与主从分裂扩容：连接池按分片独立隔离防单点抽干全池；百 GiB 级扩容优先采用「倍增分片（8→16）+ 挂全量从库同步后截断槽位、异步 `UNLINK` 裁剪多余数据」替代逐键 `MIGRATE`，彻底绕开 `-ASK` 重定向升至 3 倍延迟（0.4→1.2 ms，未管道化时额外 2 次 RTT）与主线程序列化毛刺 [[4]](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)。

### 信封背面算术

以下公式与 `spec/calc/04.py` 中 `drill_2_redis_slot_migration_bigkey()` 实跑结果逐位一致。

1. **8 扩 12 分片的槽位与数据迁移总量**：

$$\Delta\text{Slots}_{\text{total}} = 16{,}384 - 8 \times \frac{16{,}384}{12} \approx 5{,}461\text{ 槽}\;(\text{683 槽/旧分片}), \qquad \Delta D_{\text{total}} = 8 \times (24 - 16) = 64.0\text{ GiB}$$

2. **128 MiB 大键同步 `MIGRATE` 四段冻结分解**（1 Gbps = $`119.21\text{ MiB/s}`$）：

$$T_{\text{stall}} = \frac{128}{200} + \frac{128}{119.21} + \frac{128}{180} + 0.150 = 640.00 + 1{,}073.74 + 711.11 + 150.00 = 2{,}574.85\text{ ms}$$

3. **2.575 秒冻结下的队列堆积与连接池击穿**：

$$N_{\text{queued}} = 60{,}000 \times 2.57485 = 154{,}491\text{ 条}, \qquad N_{\text{pool,retry}} = (60{,}000 \times 2) \times 0.050 = 6{,}000 > 5{,}120\;(117.19\%)$$

无重试在途并发为 $`60{,}000 \times 0.050 = 3{,}000`$ 条，叠加 1 次重试即彻底耗尽全局 5,120 连接池。

4. **拆分 1,024 个 128 KiB 子键 + `lazyfree` 与 20 MiB/s 限速迁移窗口**：

$$T_{\text{sub}} = \left(\frac{0.125}{200} + \frac{0.125}{119.21} + \frac{0.125}{180}\right) \times 1{,}000 = 2.37\text{ ms}\;(\text{压降 } 1{,}087.3\times)$$

$$T_{\text{parallel}} = \frac{8{,}192\text{ MiB}}{20\text{ MiB/s}} = 409.6\text{ s} = 6.83\text{ min}, \qquad T_{\text{serial,2waves}} = 13.65\text{ min}$$

```text
# spec/calc/04.py --json -> drill_2 复算输出
scale 8->12: migrate 5,461 slots (683/old), 64.0 GiB total (8.0 GiB/old)
128 MiB MIGRATE stall: DUMP 640.0 + wire 1,073.74 + RESTORE 711.11 + DEL 150.0 = 2,574.85 ms
impact: 154,491 queued cmds; 50ms timeout inflight=3,000, +1 retry=6,000 > pool 5,120 (117.19%)
split 1,024x128 KiB + lazyfree: stall=2.37 ms (-1,087.3x); at 20 MiB/s -> 6.83 min parallel / 13.65 min 2-wave
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 阻塞机理诊断 | 知道单线程会被大键阻塞，提出先停迁移并排查慢日志。 | 拆出 `MIGRATE` 在源端同步 DUMP 并阻塞等目标 RESTORE 的链路，定位共享连接池连坐。 | 精确算清四段冻结（2,574.85 ms）与 50 ms 超时重试 6,000/5,120（117.19%）全局池击穿算术。 |
| 迁移护栏设计 | 建议改至凌晨低峰迁移并事前拆分大键。 | 否决「调大超时硬扛」，定量给出 128 KiB 拆键（停顿 2.37 ms）、开 `lazyfree` 与 20 MiB/s 限速窗口。 | 兼顾 `-ASK` 重定向 3 倍延迟（0.4→1.2 ms）与跨键 `-TRYAGAIN` 风险，限定单分片并发迁移槽数为 1。 |
| 长期架构根治 | 提出定期扫描大键并规范单键大小上限。 | 强调从节点离线 RDB 扫描防线上干扰，以及客户端按分片舱壁隔离连接池防连坐。 | 建设自动化大键准入门禁，超大规模扩容采用倍增分片 + 主从分裂截断替代逐键 `MIGRATE`。 |

### 致命反模式

- **反模式 1：将客户端超时调大至 3–5 秒试图扛过槽迁移毛刺**。面对主线程硬冻结，拉大超时不能加速 `MIGRATE`，反会按利特尔定律成倍拉长连接持有时间，在几百毫秒内锁死全集群共享连接池，把局部毛刺放大成全局 502。
- **反模式 2：扩容期间单源并发迁移多槽并开无节制管道批量**。既挤爆源端网卡与主线程，又让海量请求反复遭遇 `-ASK` 重定向（增 1 RTT 与 `ASKING` 指令）或因多键跨槽触发 `-TRYAGAIN` 重试风暴 [[4]](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)。
- **反模式 3：在线主节点直接执行 `--bigkeys` 或同步 `DEL` 删百兆大键**。高频全库扫描挤占主线程 CPU，同步 `DEL` 40 万字段会原地制造百毫秒级冻结；清理大键必须走 `UNLINK` 并开启 `lazyfree` 异步回收 [[7]](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/)。

### 回归 SRE 正传

- [DATA-14｜内存缓存高可用：Redis 单线程阻塞、大 Key/热 Key、穿透击穿雪崩、fork 写时拷贝与槽迁移](https://zyaochen.github.io/sre-data/14-redis-cache-anomalies/)：完整解剖 Redis 事件循环、大键拆解与槽位平滑迁移。
- [DATA-04｜连接池、执行计划与雪崩保护：Little 定律算池容量、统计失真、计划跳变与 SQL 熔断](https://zyaochen.github.io/sre-data/04-pool-slowquery-overload/) 与 [RT-05｜线程池、工作窃取与进程内舱壁：队列无界、父子任务死锁与上下文切换崩塌](https://zyaochen.github.io/sre-runtime/05-thread-pools-bulkheads/)：阐述按分片舱壁隔离连接池防连坐。
- [CTL-02｜排队论给控制器的约束：利特尔定律、利用率拐点、尾延迟放大与滞后信号](https://zyaochen.github.io/sre-control/02-queueing-for-controllers/)：复盘单线程停顿与重试队列的耦合发散。

---

## 演练 3 · Kafka 消费组反复 Rebalance 导致全链路消费停摆

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/04.py` 复算）：

- **拓扑与吞吐基线**：`fulfillment-cg` 消费 `order.events`（$`P = 96`$ 分区，写入 $`24{,}000\text{ msg/s}`$，$`250\text{ msg/s}`$/分区），部署 $`N = 48`$ Pod（2 分区/Pod）。单条正常耗时 $`1.4\text{ ms}`$，单 Pod 上限 $`714.29\text{ msg/s}`$、全组 $`34{,}285.71\text{ msg/s}`$（水位 $`70.00\%`$）。
- **配置与触发**：研发设 `max.poll.interval.ms = 60 s`、`max.poll.records = 1,000`，沿用 Eager `RangeAssignor` 且无 `group.instance.id`（`session.timeout.ms = 10 s`）。14:10 下游锁争用将单条拉慢至 $`75\text{ ms}`$，14:15 又启动 48 Pod 滚发（单 Pod 重启 20 秒）。
- **SLO 与现象**：异步消费 SLO P99 $`\le 30\text{ s}`$。消费组陷入每 25 秒一轮、冻结 18 秒的 Eager STW 死循环，刷屏 `CommitFailedException` 并产生大量重复写。

![消费超时叠加 Eager 重平衡会把全组有效占空比压跌至 28%](assets/04-cache-mq-streaming-overload/fig-04.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「14:18 数据库已恢复 1.4 ms，但积压反以每秒 1.4 万条飙升，满屏 `CommitFailedException`。值班同学要紧急扩到 96 Pod 追积压，你拦不拦？前 5 分钟看哪三组信号，第一刀怎么切？」
- **常见卡点**：见积压暴涨就扩容或调大 `max.poll.records`，在 Eager 重平衡风暴里纯属火上浇油——增减副本追加全局 STW，拉大批次则让满包更易撞穿 `max.poll.interval.ms`，锁死在亚稳态循环中 [[8]](https://kafka.apache.org/documentation/)。
- **观测信号与第一动作**：
  1. 锁定三组信号：GroupCoordinator 重平衡频率与踢出原因（心跳 vs poll 超时）；单次 `poll()` 实际条数与批耗时；`CommitFailedException` 与下游重复写告警。
  2. 第一刀破环：立即叫停滚发并严禁风暴期扩容；下调 `max.poll.records` 至 50、恢复 `max.poll.interval.ms` 至 300 秒切断超时闭环；核验下游写接口幂等键已开启。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「请定量算清两组最关键的数字：10 分钟重平衡风暴里有效吞吐跌到了多少、累积了多少积压、恢复后需几分钟追平？每周三次 48 Pod 滚动发版，只升 `CooperativeStickyAssignor`（KIP-429）而不开静态成员（KIP-345），滚发还会抖吗？」
- **方案对照**：
  - 占空比崩塌测算：1,000 条批次撞 75 ms 慢下游需 75.0 秒超 60 秒上限。每 25 秒一轮 18 秒全局 STW 把占空比压至 28.0%，有效吞吐跌成 9,600 msg/s，净积压 +14,400 msg/s，10 分钟囤积 864 万条；恢复稳态（净追赶 10,285.71 msg/s）需 14.0 分钟追平。
  - 静态成员（KIP-345）与协作重平衡（KIP-429 / KIP-848）正交分工：传统 Eager 动态成员滚发 48 Pod 累计停摆 14.4 分钟（864 秒），堆出 2,073.6 万条积压。开静态成员（固定 `group.instance.id` 且 `session.timeout.ms = 45 s > 20 s` 重启耗时）[[9]](https://cwiki.apache.org/confluence/display/KAFKA/KIP-345%3A+Introduce+static+membership+protocol+to+reduce+consumer+rebalances) 使滚发重平衡归零，单次仅重启 Pod 的 2 分区停 20 秒（单轮峰值积压 10,000 条，较 Eager 滚发累计降 2,073.6 倍；48 轮累计暂停量也仅 48 万条，降 43.2 倍）。真宕机或扩缩容仍须靠 `CooperativeStickyAssignor`（KIP-429）[[10]](https://cwiki.apache.org/confluence/display/KAFKA/KIP-429%3A+Kafka+Consumer+Incremental+Rebalance+Protocol) 或 KIP-848 [[11]](https://cwiki.apache.org/confluence/display/KAFKA/KIP-848%3A+The+Next+Generation+of+the+Consumer+Rebalance+Protocol) 增量迁移 2 分区，护住其余 94 分区（97.92%）零中断。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「若下游再次慢查 10 分钟，消费端如何避免反压失控并彻底防住重复消费？」
- **根治架构**：
  - 解耦心跳与慢处理：`max.poll.records = 50` 配 300 秒间隔，即便 75 ms 慢查单批也仅 3.75 秒（80 倍余量，单条容忍上限 6,000 ms）；若配异步工作池，池满须调 `consumer.pause()` 暂停拉取并保持空 `poll()` 维系心跳，按分区内连续已完成最大位移手动提交。
  - 至少一次加幂等红线：消息携带唯一业务幂等键由库表唯一索引去重；静态成员用 StatefulSet 稳定映射 Pod 名与 `group.instance.id`，配 PodDisruptionBudget 限制并发重启步长。

### 信封背面算术

以下公式与 `spec/calc/04.py` 中 `drill_3_kafka_rebalance_storm()` 实跑结果逐位一致。

1. **稳态能力与错误配置批次超时**：

$$C_{\text{fleet}} = 48 \times \frac{1{,}000}{1.4} = 34{,}285.71\text{ msg/s}\;(\rho_0 = 70.00\%), \qquad T_{\text{batch,slow}} = 1{,}000 \times 0.075 = 75.0\text{ s} > 60.0\text{ s}$$

2. **Eager 重平衡风暴占空比崩塌、10 分钟积压与追平窗口**：

$$\eta = \frac{25.0 - 18.0}{25.0} = 28.00\%, \qquad R_{\text{eff}} = 34{,}285.71 \times 0.28 = 9{,}600.0\text{ msg/s}$$

$$\text{Lag}_{10\text{m}} = (24{,}000 - 9{,}600) \times 600 = 8{,}640{,}000\text{ 条}, \qquad T_{\text{catchup}} = \frac{8{,}640{,}000}{10{,}285.71} = 840.0\text{ s} = 14.00\text{ min}$$

3. **滚动发布积压对比（Eager 动态 vs 静态成员 KIP-345 + 协作 KIP-429）**：

$$\text{Lag}_{\text{eager}} = 24{,}000 \times (48 \times 18) = 20{,}736{,}000\text{ 条}, \qquad \text{Lag}_{\text{static}} = 2 \times 250 \times 20 = 10{,}000\text{ 条}\;(-2{,}073.6\times)$$

真宕机时协作重平衡保证 $`(96 - 2)/96 = 97.92\%`$ 分区零中断。

4. **批次参数校准余量**：

$$T_{\text{batch,good}} = 50 \times 0.075 = 3.75\text{ s}, \qquad \text{Margin} = \frac{300.0}{3.75} = 80.0\times, \qquad t_{\text{msg,max}} = \frac{300{,}000}{50} = 6{,}000\text{ ms}$$

```text
# spec/calc/04.py --json -> drill_3 复算输出
steady: fleet=34,285.71 msg/s (70.0% util); slow batch=1,000*75ms=75.0s > 60.0s limit
Eager storm (18s STW / 25s cycle): duty=28.0%, R_eff=9,600 msg/s, +14,400/s -> 10m lag=8,640,000
catch-up: net=10,285.71 msg/s -> 840.0s (14.0 min)
rolling deploy (48 pods): Eager STW=864s (14.4m, lag=20,736,000) vs Static=0 reb (lag=10,000, -2,073.6x)
tuned (records=50, interval=300s): slow batch=3.75s (80.0x safety margin, max 6,000 ms/msg); Coop unaffected=97.92%
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 风暴止血直觉 | 识别 `max.poll.interval.ms` 超时诱发重平衡，提出缩批并停发版。 | 拦住风暴期扩容，阐明「满包超时 → 踢出 → 全局 STW → 重复消费」自持闭环。 | 量化占空比跌至 28%（9,600 < 24,000）、10 分钟 864 万积压及 14 分钟追平窗口。 |
| 协议选型辨析 | 知道把 `RangeAssignor` 切到 `CooperativeStickyAssignor`。 | 准确区分 KIP-345 静态成员（消滚发重平衡）与 KIP-429/KIP-848（消宕机 STW）的边界。 | 算出静态成员把 48 Pod 滚发积压压低 2,073.6 倍至 1 万条，协作协议保住 97.92% 分区。 |
| 消费端背压工程 | 强调业务侧做消费幂等防 `CommitFailedException` 写重。 | 给出 `max.poll.records = 50` 加 300 秒间隔（80 倍余量）及 StatefulSet 稳定 ID 绑定。 | 设计 `pause()/resume()` 进程内背压护栏与连续位移提交状态机，慢下游不断链不丢位点。 |

### 致命反模式

- **反模式 1：积压告警一响就盲目扩容 Pod 或调大 `max.poll.records`**。Eager 风暴中每次增减副本都追加一轮 18 秒全局停顿；调大单批拉取量只会让积压满包更容易撞穿 `max.poll.interval.ms` [[8]](https://kafka.apache.org/documentation/)；且消费者数超过分区数（$`N > P`$）后新增副本完全闲置。
- **反模式 2：在无状态 Deployment 上配静态 `group.instance.id` 或把 `session.timeout.ms` 设得短于重启耗时**。滚动升级新旧 Pod 重叠启动会触发同 ID 互踢；会话超时短于 20 秒重启时间则静态成员形同虚设 [[9]](https://cwiki.apache.org/confluence/display/KAFKA/KIP-345%3A+Introduce+static+membership+protocol+to+reduce+consumer+rebalances)。
- **反模式 3：把消息丢进无界异步线程池后立即自动提交位移**。Pod 一旦 OOM 崩溃，已提前提交但尚未落库的数万条订单将永久丢失；参考 [PM-07](https://zyaochen.github.io/outage-anatomy/07-aws-kinesis-2020-threads/) 的教训，无界线程与连接膨胀本身也会反噬协调面。

### 回归 SRE 正传

- [DATA-16｜分布式消息与流存储：Kafka ISR 水位与 Unclean 选主、页缓存污染、Rebalance 风暴与积压追赶](https://zyaochen.github.io/sre-data/16-kafka-pulsar-log-stream/)：深度拆解 Kafka 协调器状态机、重平衡协议演进与积压恢复算术。
- [RT-13｜消息消费端可靠性与反压：Rebalance 风暴、提交偏移量陷阱与毒丸消息隔离](https://zyaochen.github.io/sre-runtime/13-message-consumer-rebalance/)：给出 `pause()/resume()` 进程内反压循环与顺序位移提交标准模板。
- [CTL-03｜亚稳态故障：触发与维持效应、迟滞环、重试放大与恢复所需的降载深度](https://zyaochen.github.io/sre-control/03-metastable-failures/) 与 [PM-07｜AWS Kinesis 2020 扩容崩塌：全连接线程撞墙与跨服务连坐](https://zyaochen.github.io/outage-anatomy/07-aws-kinesis-2020-threads/)：理解成员变更风暴如何演变为自持故障。

---

## 演练 4 · 死信队列集中回放二次打垮下游核心库

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/04.py` 复算）：

- **拓扑与容量红线**：支付回调经主队列 `pay.callbacks` 写核心 MySQL，白天峰值 $`6{,}000\text{ TPS}`$（夜间 $`2{,}000\text{ TPS}`$）。主库物理上限 $`10{,}000\text{ TPS}`$、80% 安全线 $`8{,}000\text{ TPS}`$（白天安全余量 $`2{,}000\text{ TPS}`$）。正常单写 $`5\text{ ms}`$，实时回调 SLO P99 $`\le 5\text{ s}`$。
- **积压与毒丸**：此前 30 分钟（1,800 秒）抖动致 25% 回调转入 `pay.callbacks.dlq`，积压 $`2{,}700{,}000`$ 条，含 $`2\%`$（$`54{,}000`$ 条）毒丸消息——每次均触发 $`500\text{ ms}`$ 行锁超时并重试 5 次。
- **二次事故导火索**：主库恢复后，值班直接将 270 万死信回灌主队列并启动 20 个回放进程（原始速率 $`8{,}000\text{ TPS}`$）。

![死信回放必须用独立通道、毒丸隔离与自适应速率桶护住核心库](assets/04-cache-mq-streaming-overload/fig-05.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「回灌启动 20 秒核心库再次飙红、主从延迟破 60 秒，实时支付回调延迟冲破 1 分钟。为何主库修好后回放反而酿成更严重的二次雪崩？前 5 分钟哪两个错误必须同步叫停？」
- **常见卡点**：只见回放压垮主库而忽略混回主 Topic 制造的 FIFO 队头阻塞——270 万旧消息横亘队首，即便主库满载 10,000 TPS，实时新支付也被迫苦等 270 秒 [[12]](https://aws.amazon.com/builders-library/avoiding-insurmountable-queue-backlogs/)。
- **观测信号与第一动作**：
  1. 锁定三组信号：MySQL 总写 TPS 与行锁等待队列；主队列 `pay.callbacks` 消息生产年龄分布；死信消费错误码与单条耗时直方图（揪出 500 ms 毒丸）。
  2. 第一动作双轨急停：立停回灌脚本与 20 个回放进程；在实时消费端打开旁路开关，将已混入主队列带 `replayed=true` 标记的消息零写库转发至独立主题 `pay.callbacks.replay`，10 秒内恢复实时支付 SLO [[13]](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「把 270 万死信挪到独立低优 Topic 并限速 2,000 TPS 后，110 个回放线程刚跑 1 分钟吞吐就跌破 200 TPS。请算出 2% 毒丸如何吃干线程池？剥离毒丸后，峰谷期各配多大速率桶、多久排空？」
- **方案对照**：
  - 忽略毒丸的静态限速（失效）：2,000 TPS 下 2% 毒丸重试 5 次即每秒 200 次 500 ms 慢锁，按利特尔定律独自占掉 100.0 个线程，而 98% 健康消息仅需 9.8 线程——2% 毒丸霸占 91.07% 线程池并持续制造行锁冲突。
  - 零重试隔离 + 独立速率桶（通过）：Schema 错、外键缺失等确定性错 0 重试直进 `pay.callbacks.quarantine` [[14]](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)；按 $`R_{\text{bucket}} \le C_{\text{db,safe}} - R_{\text{live}} - 500`$ 锁死主库水位 75%，高峰限 1,500 TPS（30.0 分钟平稳排空），低谷上浮至 5,500 TPS（8.18 分钟清空）。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「如何把死信回放做成免人工调速、永不拖垮主库且严格防重的平台能力？」
- **根治架构**：
  - 闭环 AIMD 回放控制器：每 5 秒订阅主库 CPU、写 P99 与主从延迟 [[15]](https://sre.google/sre-book/handling-overload/)，越线即令牌桶减半、空闲则加性递增；数据库侧为回放配独立低优连接池舱壁（占比 ≤15%）物理隔离实时交易。
  - 按天分区幂等表与四级队列：面向 7 天 18.14 亿回调键（约 54.07 GiB）建时间分区幂等表，结合业务单号唯一索引原子防重、过期 `DROP PARTITION`；固化「主队列 → 指数退避重试 → 独立限速 Redrive → 毒丸检疫库」四级拓扑，禁止向主队列逆向回灌 [[14]](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)。

### 信封背面算术

以下公式与 `spec/calc/04.py` 中 `drill_4_dlq_replay_secondary_outage()` 实跑结果逐位一致。

1. **积压规模、毒丸重试放大与二次击穿**：

$$B_{\text{dlq}} = 6{,}000 \times 0.25 \times 1{,}800 = 2{,}700{,}000\text{ 条}\;(\text{毒丸 } 54{,}000\text{ 条}), \qquad K_{\text{amp}} = 1 + 0.02 \times (5 - 1) = 1.08$$

$$R_{\text{total}} = 6{,}000 + 8{,}000 \times 1.08 = 14{,}640\text{ TPS}\;\left(146.40\%\text{ 物理上限},\;\text{积压斜率 } +4{,}640\text{ TPS}\right)$$

2. **回灌主 Topic 制造的 FIFO 队头阻塞**：

$$T_{\text{hol}} = \frac{2{,}700{,}000}{10{,}000} = 270.0\text{ s}\;\left(\text{击穿 } 5\text{ s SLO 达 } 54.0\times\right)$$

3. **2% 毒丸按利特尔定律吞噬 91.07% 线程池**（2,000 TPS 下）：

$$N_{\text{poison}} = (2{,}000 \times 0.02 \times 5) \times 0.500 = 100.0, \qquad N_{\text{norm}} = 1{,}960 \times 0.005 = 9.8, \qquad \text{Share} = \frac{100.0}{109.8} = 91.07\%$$

4. **独立令牌桶排空时长与 7 天幂等键存储估算**：

$$T_{\text{drain,peak}} = \frac{2{,}700{,}000}{1{,}500} = 30.00\text{ min}, \qquad T_{\text{drain,off}} = \frac{2{,}700{,}000}{5{,}500} = 490.9\text{ s} = 8.18\text{ min}$$

$$N_{\text{keys,7d}} = 3{,}000 \times 86{,}400 \times 7 = 1.814 \times 10^9, \qquad S_{\text{idemp}} = \frac{1.814 \times 10^9 \times 32}{2^{30}} = 54.07\text{ GiB}$$

```text
# spec/calc/04.py --json -> drill_4 复算输出
backlog (30m @25%): 2,700,000 msgs (54,000 poison @2%, retry_amp=1.08)
unthrottled replay: 8,000*1.08=8,640 + 6,000 live = 14,640 TPS (146.4% DB cap, +4,640/s backlog)
main-topic FIFO HOL: 270.0s (54.0x over 5s SLO)
poison pool capture (@2k TPS): 100.0 vs 9.8 threads -> 2% poison holds 91.07% of worker pool
safe isolated bucket: peak 1,500 TPS -> 30.0 min; off-peak 5,500 TPS -> 490.9s (8.18 min)
7d idempotency table: 1.814B keys -> 54.07 GiB (partition by day)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 二次雪崩归因 | 指出回放叠加实时打穿数据库上限，要求先停回放并限速。 | 识别回灌主 Topic 引发 FIFO 队头阻塞（270 秒击穿 5 秒 SLO），坚持独立通道。 | 同步算清 14,640 TPS（146.4%）写墙与 2% 毒丸 5 次慢锁霸占 91.07% 线程池两笔硬算术。 |
| 隔离与排空策略 | 建议低峰期回放并把坏消息记日志跳过。 | 按 80% 安全线减实时加缓冲定出峰 1,500 / 谷 5,500 TPS，算出 30 分钟与 8.18 分钟排空。 | 设计四级队列拓扑（主/退避重试/独立 Redrive/毒丸检疫库），确定性错误严格 0 重试隔离。 |
| 自动化与幂等防线 | 提到下游须校验订单防重复发放权益。 | 用主从延迟与写 P99 驱动 AIMD 动态调速，隔离低优数据库连接池舱壁。 | 量化 7 天 18.14 亿幂等键（54.07 GiB），以按天分区表 + 自然业务键唯一索引闭环。 |

### 致命反模式

- **反模式 1：将死信直接回灌到实时主 Topic 复用消费者**。FIFO 分区不区分优先级，数百万历史积压直接堵死新支付订单，把 5 秒 SLO 拖成 270 秒全局超时，毒丸更会让主业务线程原地空转 [[12]](https://aws.amazon.com/builders-library/avoiding-insurmountable-queue-backlogs/)。
- **反模式 2：拿数据库 100% 物理上限减当前实时 TPS 设定回放速度**。利用率越过 80% 尾延迟即非线性发散，10% 的实时流量波峰即可把核心库推过 100% 崩溃壁垒并诱发重试雪崩 [[16]](https://sre.google/sre-book/addressing-cascading-failures/)。
- **反模式 3：不区分瞬态与确定性错误，放任毒丸无限重试循环**。缺少最大投递次数封顶与零重试分流，2% 毒丸足以吞掉 91% 并发并持续制造数据库锁冲突与日志风暴 [[14]](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)。

### 回归 SRE 正传

- [RT-13｜消息消费端可靠性与反压：Rebalance 风暴、提交偏移量陷阱与毒丸消息隔离](https://zyaochen.github.io/sre-runtime/13-message-consumer-rebalance/) 与 [RT-14｜异步任务队列、分布式定时与幂等工程：租约续期、重入防抖与惊群定时风暴](https://zyaochen.github.io/sre-runtime/14-job-queues-cron-idempotency/)：落地毒丸分流、独立 Redrive 速率桶与防重幂等设计。
- [DATA-04｜连接池、执行计划与雪崩保护：Little 定律算池容量、统计失真、计划跳变与 SQL 熔断](https://zyaochen.github.io/sre-data/04-pool-slowquery-overload/)：结合主库写水位与独立低优连接池保护核心库。
- [CTL-06｜弃载：自适应 LIFO 与 CoDel、优先级与按成本弃载、弃载点选在哪一层](https://zyaochen.github.io/sre-control/06-load-shedding/) 与 [CTL-05｜自适应并发限制：AIMD、Vegas、Gradient 算法、最小 RTT 估计与并发上限漂移](https://zyaochen.github.io/sre-control/05-adaptive-concurrency/)：将回放限速升级为反馈闭环控制器。

---

## 演练 5 · 有状态流计算 Checkpoint 反压超时与状态膨胀

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/04.py` 复算）：

- **拓扑与硬件基线**：风控 Flink 作业并行度 $`P = 64`$（16 台 TM，每台 4 Slot、16 GiB RAM、本地 NVMe 写上限 $`500\text{ MiB/s}`$、70% 安全线 $`350\text{ MiB/s}`$）。稳态输入 $`320{,}000\text{ events/s}`$（$`5{,}000\text{ events/s}`$/子任务，单条 $`512\text{ B}`$）。EmbeddedRocksDB 增量 Checkpoint 周期 60 s、超时 120 s、单 TM 对象存储上传 $`120\text{ MiB/s}`$，默认 Aligned 模式 [[19]](https://arxiv.org/abs/1506.08603)。
- **状态膨胀**：`(device_id, ip)` 算子漏配 `StateTtlConfig`，日增 4,000 万键（$`1\text{ KiB}`$/键）即 $`38.15\text{ GiB/天}`$，14 天达 $`534.06\text{ GiB}`$（$`33.38\text{ GiB/TM}`$），RocksDB 深至 4 层、$`WA = 16`$。
- **反压触发**：下游 Sink 跌至 $`200{,}000\text{ events/s}`$（均摊 $`3{,}125\text{ events/s}`$），单个黑产热键子任务跌至 $`600\text{ events/s}`$，3 级 Shuffle 积压 $`96\text{ MiB}`$/子任务（$`196{,}608`$ 条）。连续 3 小时 Checkpoint 失败，重启将重放 $`34.56\text{ 亿}`$ 条。

![反压下对齐检查点因屏障排队超 327 秒失败，非对齐仅作止血而非根治](assets/04-cache-mq-streaming-overload/fig-06.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「Flink UI 全红反压、Checkpoint 连败 180 次，TM CPU 却仅 45%。值班同学要将 `checkpoint.timeout` 拉到 600 秒并翻倍 RocksDB 线程。为何必须立刻拦住？前 5 分钟怎么定界并保住 3 小时位点？」
- **常见卡点**：误以为超时因上传慢或阈值紧，忽略了反压下 Chandy-Lamport 对齐屏障必须排在 19.6 万缓冲数据后寸步难行，CPU 空闲正是在等下游网络 Credit 或磁盘写停顿 [[17]](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/checkpointing_under_backpressure/)。
- **观测信号与第一动作**：
  1. 锁定三组信号：Checkpoint `Alignment Duration` vs `Async Duration`；子任务 `inPoolUsage` 与 `numRecordsInPerSecond`（揪出 600 events/s 热键）；RocksDB `actual-delayed-write-rate`、`num-files-at-level0` 与 NVMe `await` [[20]](https://github.com/facebook/rocksdb/wiki/Write-Stalls)。
  2. 第一动作保位点：启用 Unaligned Checkpoint（配 `aligned-checkpoint-timeout = 30s`）[[17]](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/checkpointing_under_backpressure/)，让屏障越队在 5.64 秒上传内先落盘位点消除 34.56 亿条重放风险；同步为 Sink 开异步批量或降级非核心特征疏通反压。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「开启 Unaligned 后检查点立刻绿了，研发提议永久默认开 Unaligned。请用硬数字反驳：对齐失败卡点多久？Unaligned 付出了多大快照代价？为什么修好 Sink 进入 3 倍追赶后仍会被 RocksDB 写放大瞬间卡死？」
- **方案对照**：
  - 永久依赖 Unaligned（否决）：普通子任务对齐耗时 62.91 秒尚在 120 秒内，致命堵点是热键子任务（327.68 秒 > 120 秒）。Unaligned 虽将对齐压至 1 秒内，但被迫把 6.00 GiB 在途缓冲塞进快照，叠 4.58 GiB SST 后膨胀 2.31 倍至 10.58 GiB（677.0 MiB/TM），推高恢复重放延迟并制约扩缩容，仅作应急止痛药 [[17]](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/checkpointing_under_backpressure/)。
  - 治本：State TTL + 压降 RocksDB 写放大（必选）：缺 TTL 致 14 天膨胀 534.06 GiB、WA=16。3 倍追赶时单 TM 逻辑写 58.59 MiB/s 经放大达 937.50 MiB/s（500 MiB/s NVMe 的 187.50%），瞬间触发 `L0_SLOWDOWN_WRITES`/`STOP_WRITES` 写停顿 [[20]](https://github.com/facebook/rocksdb/wiki/Write-Stalls)。补齐 7 天 `StateTtlConfig` 加 `cleanupInRocksdbCompactFilter` [[18]](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/state_backends/) 缩至 3 层（WA=7），稳态物理写降至 136.72 MiB/s、2 倍追赶仅 273.44 MiB/s（54.69% NVMe），反压消退后切回 Aligned。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「平台如何提前拦截漏配 TTL、黑产打热单键与追赶触发磁盘写停顿三类高发故障？」
- **根治架构**：
  - 状态预算与 TTL 门禁：提交平台静态拦截未配 `StateTtlConfig` 及 Compaction Filter 的非有限 `KeyedState` 算子，上线前强制核算「日增 Key × 字节 × 天数 × WA」低于本地 NVMe 70% 红线 [[18]](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/state_backends/)。
  - 两阶段打散热键与追赶限速：对 `(device_id, ip)` 算子强制「加盐局部预聚合 → 去盐全局汇总」拆散单子任务 600 events/s 堵点；Source 端加追赶限速器，约束单 TM 逻辑写不超过 $`B_{\text{nvme,safe}} / WA`$ 杜绝磁盘写停顿循环。

### 信封背面算术

以下公式与 `spec/calc/04.py` 中 `drill_5_stream_checkpoint_backpressure_rocksdb()` 实跑结果逐位一致。

1. **缺失 TTL 的 14 天状态膨胀**：

$$\Delta S_{\text{day}} = \frac{40{,}000{,}000 \times 1{,}024}{2^{30}} = 38.15\text{ GiB/天}, \qquad S_{14\text{d}} = 534.06\text{ GiB}\;(33.38\text{ GiB/TM})$$

2. **Aligned 屏障排队超时与 3 小时重放悬崖**（单子任务 96 MiB = $`196{,}608`$ 条）：

$$T_{\text{align,uniform}} = \frac{196{,}608}{3{,}125} = 62.91\text{ s}, \qquad T_{\text{align,skew}} = \frac{196{,}608}{600} = 327.68\text{ s} > 120.0\text{ s}$$

$$N_{\text{replay,3h}} = 320{,}000 \times 3 \times 3{,}600 = 3.456 \times 10^9\text{ 条}$$

3. **Unaligned 应急快照膨胀与上传时长**：

$$S_{\text{unaligned}} = 6.00 + 4.58 = 10.58\text{ GiB}\;(\text{膨胀 } 2.31\times), \qquad T_{\text{upload}} = \frac{10.58 \times 1{,}024 / 16}{120} = 5.64\text{ s}$$

4. **RocksDB 写放大撞盘对比**（单 TM 稳态逻辑写 $`19.53\text{ MiB/s}`$）：

$$W_{\text{phys,bloated,3x}} = (19.53 \times 3) \times 16 = 937.50\text{ MiB/s}\;(187.50\%\text{ 撞穿 500 MiB/s NVMe})$$

$$W_{\text{phys,tuned,steady}} = 19.53 \times 7 = 136.72\text{ MiB/s}, \qquad W_{\text{phys,tuned,2x}} = 39.06 \times 7 = 273.44\text{ MiB/s}\;(54.69\%)$$

```text
# spec/calc/04.py --json -> drill_5 复算输出
no-TTL bloat: 38.15 GiB/day -> 14d = 534.06 GiB (33.38 GiB/TM)
Aligned barrier (196,608 recs/sub): uniform=62.91s, hot-skew(600/s)=327.68s > 120s timeout; 3h replay=3.456B events
Unaligned: 6.0 GiB inflight + 4.58 GiB SST = 10.58 GiB (2.31x), 677.0 MiB/TM -> 5.64s S3 upload
RocksDB WA=16: steady=312.5 MiB/s, 3x catchup=937.5 MiB/s > 500 MiB/s NVMe (187.5% write stall)
Tuned TTL WA=7: steady=136.72 MiB/s, 2x catchup=273.44 MiB/s (54.69% NVMe, zero stall)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 反压与超时诊断 | 知道超时源自反压，反对盲目拉大 `checkpoint.timeout`。 | 拆解 `Alignment Duration` 与热键子任务指标，阐明屏障在 19.6 万缓冲后排队机理。 | 算清热分区 327.68 秒超时与 3 小时 34.56 亿条重放敞口，联动诊断 RocksDB L0 写停顿。 |
| Unaligned 权衡 | 提出启用 Unaligned Checkpoint 绕过反压先保位点。 | 量化 6.0 GiB 在途快照开销（膨胀 2.31 倍至 10.58 GiB），明确仅作应急止血。 | 配合 `aligned-checkpoint-timeout` 渐进切换，权衡恢复重放延迟、存储 I/O 与扩缩容受限代价。 |
| 状态与磁盘根治 | 要求补齐 7 天 State TTL 并扩充 Sink 吞吐。 | 算出 14 天 534 GiB 膨胀与 WA=16 追赶写 937.5 MiB/s 撞穿 500 MiB/s NVMe 的边界。 | 组合 Compaction Filter TTL（压 WA 至 7、2x 追赶 273.4 MiB/s）+ 两阶段打散热键 + Source 追赶限速。 |

### 致命反模式

- **反模式 1：反压下盲目拉大 `checkpoint.timeout` 并增加并发检查点数**。面对 327 秒级屏障堵塞，放宽超时并允许并发检查点会让多轮屏障滞留缓冲与状态后端，加剧内存与存储写放大并拉长恢复时间。
- **反模式 2：把 Unaligned Checkpoint 当成永久默认开关而放弃治理反压**。Unaligned 仅把在途数据压力转嫁给对象存储与重启恢复 [[17]](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/checkpointing_under_backpressure/)；不消除 Sink 瓶颈、热键倾斜与状态膨胀，最终仍会演变为数小时延迟或磁盘耗尽崩溃（类似 [PM-14](https://zyaochen.github.io/outage-anatomy/14-roblox-2021-consul-73h/) 中底层存储文件持续膨胀拖垮集群的教训）。
- **反模式 3：配置 State TTL 却未开启 RocksDB Compaction Filter 后台清理**。默认读时过期对只写不读的僵尸黑产键毫无清理作用，过期数据永久滞留底层 SST，继续维持 16 倍写放大直到把本地 NVMe 写停顿 [[18]](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/state_backends/) [[20]](https://github.com/facebook/rocksdb/wiki/Write-Stalls)。

### 回归 SRE 正传

- [DATA-24｜派生数据与有状态流处理：CDC 物化视图、Chandy-Lamport 检查点、Watermark 迟到数据与端到端精确一次](https://zyaochen.github.io/sre-data/24-derived-data-stream-consistency/)：深入 Chandy-Lamport 异步屏障快照与对齐/非对齐检查点机制。
- [DATA-03｜后台回收与尾延迟雪崩：RocksDB Compaction 写停顿、PostgreSQL XID 回卷与 InnoDB Purge](https://zyaochen.github.io/sre-data/03-compaction-gc-stall/)：推导 LSM-Tree 写放大公式、L0 停顿阈值与 NVMe 带宽预算。
- [RT-08｜进程内队列、缓冲与背压：Bounded Queue、对象池副作用与慢消费者内存拖垮](https://zyaochen.github.io/sre-runtime/08-inprocess-backpressure-memory-queues/)、[OBS-03｜采集网关流水线与背压控制：OTel Collector 批处理、memory_limiter 防 OOM、本地磁盘队列与一致性路由](https://zyaochen.github.io/sre-observability/03-collector-pipeline-backpressure/) 与 [PM-14｜Roblox 2021 73 小时大停机：Consul 流式竞争、BoltDB 膨胀与遥测死锁](https://zyaochen.github.io/outage-anatomy/14-roblox-2021-consul-73h/)：从跨层流水线背压审视状态膨胀风险。

---

## 参考文献

[1] Rajesh Nishtala et al. *Scaling Memcache at Facebook* (USENIX NSDI 2013). (https://www.usenix.org/system/files/conference/nsdi13/nsdi13-final170_update.pdf)
[2] Andrea Vattani, Flavio Chierichetti, Keegan Lowenstein. *Optimal Probabilistic Cache Stampede Prevention* (PVLDB 2015, Vol. 8, No. 8). (https://www.vldb.org/pvldb/vol8/p886-vattani.pdf)
[3] Go Standard Extended Library. *Package singleflight Documentation*. (https://pkg.go.dev/golang.org/x/sync/singleflight)
[4] Redis Official Documentation. *Redis Cluster Specification*. (https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
[5] Redis Official Documentation. *MIGRATE Command Reference*. (https://redis.io/docs/latest/commands/migrate/)
[6] Redis Official Documentation. *Latency Diagnostics and Troubleshooting*. (https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
[7] Redis Official Documentation. *Memory Optimization*. (https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/)
[8] Apache Kafka Official Documentation. *Consumer Configuration and Group Management*. (https://kafka.apache.org/documentation/)
[9] Apache Kafka Improvement Proposals. *KIP-345: Introduce static membership protocol to reduce consumer rebalances*. (https://cwiki.apache.org/confluence/display/KAFKA/KIP-345%3A+Introduce+static+membership+protocol+to+reduce+consumer+rebalances)
[10] Apache Kafka Improvement Proposals. *KIP-429: Kafka Consumer Incremental Rebalance Protocol*. (https://cwiki.apache.org/confluence/display/KAFKA/KIP-429%3A+Kafka+Consumer+Incremental+Rebalance+Protocol)
[11] Apache Kafka Improvement Proposals. *KIP-848: The Next Generation of the Consumer Rebalance Protocol*. (https://cwiki.apache.org/confluence/display/KAFKA/KIP-848%3A+The+Next+Generation+of+the+Consumer+Rebalance+Protocol)
[12] David Yanacek, Amazon Builders' Library. *Avoiding insurmountable queue backlogs*. (https://aws.amazon.com/builders-library/avoiding-insurmountable-queue-backlogs/)
[13] David Yanacek, Amazon Builders' Library. *Using load shedding to avoid overload*. (https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)
[14] AWS Documentation. *Using Amazon SQS dead-letter queues*. (https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)
[15] Alejandro Forero Cuervo, Google SRE Book. *Chapter 21: Handling Overload*. (https://sre.google/sre-book/handling-overload/)
[16] Mike Ulrich, Google SRE Book. *Chapter 22: Addressing Cascading Failures*. (https://sre.google/sre-book/addressing-cascading-failures/)
[17] Apache Flink Official Documentation. *Checkpointing under backpressure (Aligned vs Unaligned Checkpoints)*. (https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/checkpointing_under_backpressure/)
[18] Apache Flink Official Documentation. *State Backends and EmbeddedRocksDB Configuration*. (https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/state_backends/)
[19] Paris Carbone et al. *Lightweight Asynchronous Snapshots for Distributed Dataflows* (arXiv:1506.08603, 2015). (https://arxiv.org/abs/1506.08603)
[20] Facebook RocksDB Wiki. *Write Stalls*. (https://github.com/facebook/rocksdb/wiki/Write-Stalls)

---

上一篇：[DRILL-03](./03-database-ha-online-migration.md) · [目录](./README.md) · 下一篇：[DRILL-05](./05-metastable-control-loops.md)
