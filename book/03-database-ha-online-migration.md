# DRILL-03｜数据面与有状态｜数据库高可用、在线迁移与冷备 RTO 五题推演

> 有状态数据面评审中最昂贵的幻觉，是把「开了半同步、用了在线 DDL、配了每日全备、搭了五节点多数派」当成可靠性已交付的证明。决定一次数据库故障是 45 秒止血还是 22 小时停服的关键，在于能否算清未传日志与本地中继日志的边界、元数据锁队列的毫秒级雪崩斜率、双写长尾的必然漂移量、单节点慢盘对多数派的任期劫持，以及冷备拷贝与单线程回放的物理墙。

## 核心结论

本篇聚焦数据面与有状态层的五道高频生产推演：高复制延迟下强制切主的 RPO/RTO 抉择、十亿行核心表在线 DDL 触发元数据锁队列雪崩、双写分片迁移中的静默数据漂移、五节点 Raft 多数派遭遇单节点慢盘引发选主抖动，以及误删生产主库后的冷备与 WAL 回放 RTO 压缩。这五道题浓缩了数据库与共识系统评审中最常踩空的五条红线：

- **高延迟切主先拆接收边界与回放边界**：未发送日志（I/O 线程缺口）才是不可逆 RPO 上限，已落盘到本地的未回放中继日志（SQL 线程积压）用并行复制追平即可零增量丢失。切主时盲目 `RESET REPLICA` 会让损失放大数倍，而把旧主游离事务直接并回集群则会演变为长期脑裂。
- **在线 DDL 的真风险在排他 MDL 队列与从库回放余量**：即使指定 `ALGORITHM=INPLACE`，准备与提交阶段仍须获取瞬时排他元数据锁（MDL）；若主库潜伏未提交长事务持有共享 MDL，排他请求入队后会按优先级拦断所有新查询，在数百毫秒内打满连接池。影子表限速锚点必须锁在从库回放余量上。
- **应用双写必然在长尾故障中静默漂移**：即便双写成功率达 99.995%，高吞吐核心表每天仍累积数万条漂移记录；无快照位点的凌晨扫表会被并发写淹没成 99% 以上误报。工程正解是单一写入源 + 日志流 CDC 回填、快照流式对账、DB 侧只读与 Epoch 围栏以及 72 小时反向 CDC 回切。
- **未开 Pre-Vote 的多数派并不免疫单节点慢盘**：五节点 Raft 集群关闭预投票时，单个从节点出现超过选主超时的 `fsync` 尾延迟即可反复递增 Term 逼退健康 Leader，把单盘劣化放大成全集群三成以上不可用。必须同时落地 Pre-Vote、专用 NVMe 隔离与 Leader 慢盘主动让位。
- **冷备加连续 WAL 挡不住拷贝与单线程回放双墙**：对数 TiB 核心库，对象存储拉取叠加单线程 WAL 回放轻易耗时数小时至一整天，16 并发下载也绕不开单线程应用上限。要守住 30 分钟 RTO，须按 WAL 回放加速比算清延迟从库上限，并与小时级存储块 CoW 快照组成分层防线。

| 题号 | 场景命题 | 核心物理与排队约束 | 区分 Staff 级的关键判据 | 对应 SRE 正传 |
|---|---|---|---|---|
| 演练 1 | 高复制延迟下强制切主的 RPO vs RTO 抉择 | 半同步 1 s 超时退化、接收缺口 18 s（RPO）vs 回放积压 78 s（RTO）、并行 65 MiB/s | 拒用 `RESET REPLICA` 防 5.33 倍损失；算清 45 s 切主 vs 30 min 捞盘堵单 2,880 万美元；旧主围栏离线抽差 | DATA-10 / DATA-01 / SRE-11 / PM-11 |
| 演练 2 | 十亿行核心表在线 DDL 元数据锁队列雪崩 | MDL 排他队列阻塞、125 ms 耗尽 1,200 池、从库 35 MiB/s 余量、0.25 s 切表积压 | 强制 `lock_wait_timeout=3 s`；限速锁在从库 28 MiB/s（9.75 h）；低峰 2,000 QPS 切表保 41.67% 池水位 | DATA-11 / DATA-02 / DATA-04 / SRE-09 |
| 演练 3 | 双写分片迁移中的静默数据漂移 | 99.995% 双写日漂 34,560 行、2.91 h 扫表撞 99.97% 误报、僵尸 Pod 漏写 2,400 条 | 废应用双写改单主 CDC + 快照流式 VDiff；DB 侧 Epoch/只读围栏；15.625 MiB/s 反向 CDC 保 72 h 零损回切 | DATA-09 / DATA-07 / DATA-13 / PLT-23 |
| 演练 4 | Raft/Paxos 多数派单节点慢盘选主抖动 | 1,400 ms 慢盘 > 1,000 ms 超时、每分失稳 21.6 s（36% 不可用）、顺序统计 0.0075% | 区分 Leader 串行慢盘（P99 恶化 50 倍）与 Follower 干扰选主；拒调 10 s 超时，用 Pre-Vote + 独立盘根治 | DATA-06 / DATA-08 / SYS-04 / SYS-11 / PM-14 |
| 演练 5 | 误删生产主库后冷备 + WAL 回放 RTO 压缩 | 6 TiB 冷备单流 22.15 h / 16 并发 4.91 h、单线程 WAL 220 MiB/s、$`D_{\max}=91.67\text{ min}`$ | 证明并行下载绕不开 229 min 单线程 WAL 墙；组合 90 min 延迟从库（29.55 min）与小时块快照（23.36 min） | DATA-05 / SRE-14 / SRE-16 / PM-12 |

![数据库评审五道生死线都卡在日志、锁队列与物理带宽边界](assets/03-database-ha-online-migration/fig-01.svg)

---

## 演练 1 · 高复制延迟下强制切主的 RPO vs RTO 抉择：半同步退化与游离事务防线

### 场景与约束简报

以下为本次数据库高可用评审的推演场景与示意参数（所有数值均可由 `spec/calc/03.py` 复算）：

- **拓扑与复制基线**：核心交易库采用 MySQL 8.4 一主两从架构，跨同城三可用区部署：主库 `DB-P`（AZ-A），高配从库 `DB-S1`（AZ-B）与 `DB-S2`（AZ-C），全集群开启 GTID [[2]](https://dev.mysql.com/doc/refman/8.4/en/replication-gtids.html) 与增强半同步复制（`rpl_semi_sync_source_wait_point = AFTER_SYNC`，等待至少 1 个从库落盘中继日志后提交）。但运维为防跨区抖动阻塞主库提交，将默认的 10,000 ms 超时人为压低至 `rpl_semi_sync_source_timeout = 1000 ms` [[1]](https://dev.mysql.com/doc/refman/8.4/en/replication-semisync.html)。
- **写入负载与 SLO 契约**：晚高峰总写入 $`W = 6{,}400\text{ TPS}`$，平均单事务 Binlog 载荷 $`4\text{ KiB}`$，生成速率 $`R_{\text{gen}} = 25.0\text{ MiB/s}`$。其中 5%（$`320\text{ TPS}`$）为交易下单事务，客单价均值 $`\$50`$，等效交易额流速 $`\$16{,}000/\text{s}`$（$`\$960{,}000/\text{min}`$），其余 95% 为库存预扣、状态流转与审计写入。写可用性 SLO 为 99.95%（30 天月度错误预算 $`21.6\text{ min}`$），容灾目标 $`\text{RTO} \le 60\text{ s}`$ 且 $`\text{RPO} = 0`$。
- **故障现场**：20:10:00 跨区微突发叠加结算批任务导致 `DB-S1` 应答超 1,000 ms，`DB-P` 静默退化为异步复制，跨区有效传输跌至 $`21.25\text{ MiB/s}`$。持续 120 s 后，20:12:00 AZ-A 配电中断，`DB-P` 硬断电失联。日志最新的 `DB-S1` 显示 `Seconds_Behind_Source = 96 s`：其中 I/O 线程距断电时刻有 $`18.0\text{ s}`$（$`450.0\text{ MiB}`$）未送达，其余 $`78.0\text{ s}`$（$`1{,}950.0\text{ MiB}`$）已落盘在本地 NVMe 中继日志待 SQL 线程回放。单线程回放速率 $`15.0\text{ MiB/s}`$，开启 `WRITESET` 16 并发可达 $`65.0\text{ MiB/s}`$。

![半同步退化后必须拆分接收延迟与回放延迟两条边界](assets/03-database-ha-online-migration/fig-02.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「20:12:05，`DB-P` 失联，`DB-S1` 延迟 96 秒。值班 DBA 准备在 `DB-S1` 上执行 `STOP REPLICA; RESET REPLICA ALL; SET GLOBAL read_only = OFF;` 抢 15 秒切主；研发总监要求零丢失，死等机房 30 分钟抢修 AZ-A 电源把旧主硬盘捞出来。你前 5 分钟先核对哪三个状态，第一道命令怎么下？」
- **常见卡点**：初级工程师常把 `Seconds_Behind_Source = 96 s` 整体当成「将丢失 96 秒数据」，从而陷入两个极端——要么死等捞盘拖垮全站，要么为赶 60 秒 RTO 执行 `RESET REPLICA` 清空本地未回放中继日志，人为销毁本可零损失追平的数据。
- **观测信号与第一动作**：
  1. 锁定三组定界信号：比对 `DB-S1` 与 `DB-S2` 的 `Retrieved_Gtid_Set`（已落盘本地中继日志上界）和 `Executed_Gtid_Set`（已回放进度），拆分 18 秒未传缺口与 78 秒本地待回放积压；确认 `DB-S1` 并行复制参数与剩余中继日志字节数；核实 AZ-A 抢修 ETA 与代理路由。
  2. 第一道命令三条线并行：严禁 `RESET REPLICA`；网关立即读写降级，读保留走缓存与 `DB-S2`，核心写返回显式可重试过载码；在 `DB-S1` 拉满 `WRITESET` 16 并发全速回放 $`1{,}950.0\text{ MiB}`$ 本地日志（开写前恢复双一刷盘）；代理与 VIP 层立即围栏 AZ-A 旧主 `DB-P` 并撤销写凭据 [[2]](https://dev.mysql.com/doc/refman/8.4/en/replication-gtids.html)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「研发总监问 18 秒也是 11 万多条事务为何不等 30 分钟捞盘；CFO 问强切与停服 30 分钟如何取舍；若 4 分钟后 AZ-A 来电旧主自行拉起怎么处置？请当场算清并裁决。」
- **方案对照**：
  - 方案 A（盲目 `RESET REPLICA` 追 15 s RTO）：抹除本地 78 秒中继日志，丢失量飙至 96 秒（$`614{,}400`$ 条事务、$`30{,}720`$ 笔订单、$`\$1{,}536{,}000`$ 交易额），比规范追平放大 5.33 倍且破坏 GTID 连续性，彻底否决。
  - 方案 B（死等 30 min 捞盘追 RPO=0）：写中断 30 分钟消耗 99.95% 月度预算（21.6 min）的 138.89%，阻断 $`\$28{,}800{,}000`$ 正常交易额——机会成本是 18 秒下单敞口（$`\$288{,}000`$）的 100 倍，且能否完好捞盘高度不确定。
  - 方案 C（并行追平切主 + 离线对账）：`DB-S1` 用 `WRITESET` 65 MiB/s 追平本地 1,950 MiB 中继日志仅需 30.0 s，叠加 15 s 代理切流，总 RTO 为 45.0 s（守住 60 s 契约；单线程 15 MiB/s 则需 145.0 s 超标）。业务对 18 秒内的 $`5{,}760`$ 笔下单敞口（$`\$288{,}000`$）凭支付回调日志与 Outbox 幂等核销。
  - 旧主复活防脑裂：4 分钟后 `DB-P` 上电必须默认带 `super_read_only = ON` 并保持隔离，绝不直接重挂为从库（其 115,200 条游离事务会引发 GTID 分叉，正如 2018 年 GitHub 43 秒闪断致 MySQL 分叉并耗时 24 小时对账 [[3]](https://github.blog/news-insights/company-news/oct21-post-incident-analysis/)）。应隔离用 `mysqlbinlog` 提取 18 秒差集交业务对账，再用物理快照从 `DB-S1` 全量重建 `DB-P`。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「本次根因是半同步遇 1 秒抖动静默退化异步。若业务真要求单 AZ 故障下严格 RPO=0 且 RTO ≤ 60 秒，如何在架构、参数与演练层彻底封死静默退化？」
- **根治架构**：
  - 消除半同步退化：将 `rpl_semi_sync_source_timeout` 调至极大值 [[1]](https://dev.mysql.com/doc/refman/8.4/en/replication-semisync.html)，同时升级为三可用区多数派同步提交（Group Replication / Raft 共识，或配双同步候选备库确保单 AZ 失联仍可 ACK [[4]](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.html)）。
  - 固化并行回放与围栏：强制开启 `WRITESET` 并行复制、`replica_preserve_commit_order = ON` 与启动默认 `super_read_only = ON`；对半同步退化及 I/O 延迟 > 1 s 配 P0 告警并联动入口写限流，每季度高峰期实测模拟 AZ 断电切主。

### 信封背面算术

以下公式与 `spec/calc/03.py` 中 `drill_1_replication_lag_failover()` 实跑结果逐位一致。

1. **Binlog 生成速率与未发送缺口（硬 RPO 边界）**：

$$R_{\text{gen}} = \frac{6{,}400 \times 4\text{ KiB}}{1024} = 25.0\text{ MiB/s}$$

退化 120 s 期间跨区有效带宽仅 $`21.25\text{ MiB/s}`$，未送达日志量与本地待回放中继日志为：

$$V_{\text{unship}} = (25.0 - 21.25) \times 120 = 450.0\text{ MiB}\;(t_{\text{io}} = 18.0\text{ s}), \qquad V_{\text{relay}} = (96.0 - 18.0) \times 25.0 = 1{,}950.0\text{ MiB}$$

2. **规范追平与盲目 `RESET REPLICA` 数据敞口对比**：

$$\text{Tx}_{\text{disc}} = 6{,}400 \times 18.0 = 115{,}200, \qquad \text{GMV}_{\text{disc}} = 320 \times 18.0 \times \$50 = \$288{,}000$$

$$\text{Tx}_{\text{reckless}} = 6{,}400 \times 96.0 = 614{,}400, \qquad \text{GMV}_{\text{reckless}} = 320 \times 96.0 \times \$50 = \$1{,}536{,}000\;(5.33\times)$$

3. **中继追平 RTO（含 15 s 切流）与死等 30 min 捞盘代价**：

$$\text{RTO}_{\text{single}} = \frac{1{,}950.0}{15.0} + 15.0 = 145.0\text{ s}, \qquad \text{RTO}_{\text{writeset}} = \frac{1{,}950.0}{65.0} + 15.0 = 45.0\text{ s} \le 60\text{ s}$$

99.95% 月预算 $`21.6\text{ min}`$；死等 30 min 消耗 $`30.0 / 21.6 = 138.89\%`$ 预算，阻断交易额 $`30.0 \times \$960{,}000 = \$28{,}800{,}000`$（为 18 s 敞口的 $`100.0\times`$）。

```text
# spec/calc/03.py --json -> drill_1 复算输出
R_gen=25.0 MiB/s; unshipped=450.0 MiB (18.0s hard RPO); local_relay=1,950.0 MiB (78.0s)
Disciplined RPO: 115,200 tx / 5,760 orders / $288,000
Reckless RESET : 614,400 tx / 30,720 orders / $1,536,000 (5.33x worse)
RTO: single-thread=145.0s vs WRITESET=45.0s (<=60s target)
30m disk salvage: 138.89% monthly error budget (21.6m), $28,800,000 blocked (100.0x RPO)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 延迟拆分定界 | 识别半同步已退化为异步，明确切主与等待之间的 RPO/RTO 冲突并交业务拍板。 | 精准区分 I/O 线程接收缺口（18 s）与 SQL 线程本地积压（78 s），拦住 `RESET REPLICA` 误操作。 | 5 分钟算出 5.33 倍误删放大、WRITESET 45 s RTO 与 30 min 捞盘 2,880 万美元（100 倍敞口）机会成本，给出量化裁决。 |
| 脑裂与旧主处置 | 知道旧主复活会造成双写，要求先隔离旧主。 | 指出游离事务破坏 GTID 集合，提出离线 `mysqlbinlog` 抽差对账后全量重建旧主。 | 在模板层固化默认 `super_read_only=ON`、代理撤销旧凭据与支付回调幂等补单闭环。 |
| 长期 RPO=0 根治 | 提出调大半同步超时并监控退化告警。 | 指出单备库高超时会卡死主库，提出跨三 AZ 双同步候选或多数派共识破解两难。 | 组合 `WRITESET` 并行复制、退化联动入口限流与高峰断电切主演练，把 RPO=0 落成硬不变量。 |

### 致命反模式

- **反模式 1：为追表面 RTO 执行 `RESET REPLICA` 强切**。该操作把已落盘在本地 NVMe 的 78 秒中继日志一并销毁，令丢失事务从 11.5 万笔暴增至 61.4 万笔（5.33 倍放大），把 30 秒即可无损追平的数据永久抹去。
- **反模式 2：把人为压低至 1 秒超时的半同步当成严格 RPO=0 保障**。单次 1 秒抖动即触发静默异步降级 [[1]](https://dev.mysql.com/doc/refman/8.4/en/replication-semisync.html)，只在风平浪静时满足承诺，却在故障前夕悄然失效。
- **反模式 3：旧主复活后直接重挂进集群或盲目跳过 GTID**。未送达的 18 秒游离事务已形成独立分叉历史，直接并网会污染复制拓扑并在后续反切时反向覆盖新订单 [[2]](https://dev.mysql.com/doc/refman/8.4/en/replication-gtids.html) [[3]](https://github.blog/news-insights/company-news/oct21-post-incident-analysis/)。

### 回归 SRE 正传

- [DATA-10｜主从复制与高可用切换：半同步退化、复制延迟雪崩、GTID 无损选主与代理层防脑裂](https://zyaochen.github.io/sre-data/10-mysql-pg-replication-ha/)：系统拆解 `AFTER_SYNC` 状态机、GTID 游离事务与代理围栏。
- [DATA-01｜B+Tree 与 LSM-Tree 物理解剖：页分裂、WAL/fsync 持久性契约与写放大](https://zyaochen.github.io/sre-data/01-btree-lsm-wal/) 与 [SRE-11｜容灾的目标：RTO/RPO、容灾等级与成本](https://zyaochen.github.io/sre-runbook/11-dr-objectives/)：建立刷盘持久性契约与 RPO/RTO 成本模型。
- [PM-11｜GitHub 2018 43 秒闪断：跨洋光缆抖动如何演变为 24 小时 MySQL 脑裂](https://zyaochen.github.io/outage-anatomy/11-github-2018-split-brain/)：对照真实生产切主游离事务分叉与离线对账全过程。

---

## 演练 2 · 十亿行核心表在线 DDL 触发元数据锁队列雪崩：MDL 阻塞链与从库限速墙

### 场景与约束简报

以下为本次变更评审的推演场景与示意参数（所有数值均可由 `spec/calc/03.py` 复算）：

- **表规模与并发基线**：MySQL 8.4 InnoDB 核心订单表 `orders` 存量 12 亿行，物理容量 $`960\text{ GiB}`$（$`983{,}040\text{ MiB}`$）。主库总流量 $`12{,}000\text{ QPS}`$，其中 80%（$`9{,}600\text{ QPS}`$）直接读写 `orders` 表，凌晨低峰 `orders` 流量为 $`2{,}000\text{ QPS}`$。稳态单查询平均耗时 $`4\text{ ms}`$；上游 40 个应用实例各配 30 连接，总连接池上限 $`P_{\max} = 1{,}200`$。
- **变更内容与锁机制**：需为 `orders` 改写字段宽度并新增复合索引（无法走 `ALGORITHM=INSTANT`；即便指定 `ALGORITHM=INPLACE, LOCK=NONE`，准备与提交阶段仍须获取瞬时排他元数据锁 Exclusive MDL [[5]](https://dev.mysql.com/doc/refman/8.4/en/metadata-locking.html) [[6]](https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl.html)）。数据库会话沿用了默认 `lock_wait_timeout = 31536000 s`（1 年）。
- **物理磁盘与从库余量**：主库 NVMe 持续写上限 $`600\text{ MiB/s}`$，日常生产写入占 $`120\text{ MiB/s}`$，剩余 $`480\text{ MiB/s}`$ 物理带宽，影子表拷贝写放大系数 $`\text{WA} = 3.0`$。下游只读从库 SQL 回放上限折合逻辑写入 $`60.0\text{ MiB/s}`$，日常业务写入占 $`25.0\text{ MiB/s}`$，从库仅剩 $`35.0\text{ MiB/s}`$ 逻辑回放余量。
- **潜伏引信**：13:20 一条 BI 分析查询误连主库，在 `REPEATABLE READ` 级别下滞留 40 分钟未提交，持续持有 `orders` 表的共享读 MDL（`SHARED_READ`）。14:00:00，变更工具下发 `ALTER TABLE orders ...`（或影子表原子 `RENAME TABLE`）。

![长事务持共享 MDL 会让后续 DDL 与业务查询在 125 ms 内全线死锁](assets/03-database-ha-online-migration/fig-03.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「14:00:00 刚执行 `ALTER TABLE`，不到 1 秒应用 1,200 条连接全数打满超时，但主库 CPU 跌到 12%、磁盘 IOPS 几乎归零。研发质问：明明写了 `ALGORITHM=INPLACE, LOCK=NONE`，为何全库锁死？前 5 分钟先查哪两张视图，第一刀砍谁？」
- **常见卡点**：工程师见到「连接打满、CPU 跌零」常误查 `SHOW ENGINE INNODB STATUS` 寻找行锁死锁（元数据锁根本不在 InnoDB 引擎层显示），或盲目重启应用 Pod——新 Pod 启动 125 毫秒后依然会在 MDL 队列上瞬间挂死。
- **观测信号与第一动作**：
  1. 锁定两组视图：查 `SHOW PROCESSLIST` 确认业务查询停在 `Waiting for table metadata lock`；再联合 `performance_schema.metadata_locks` 与 `information_schema.innodb_trx`，10 秒锁定队首 40 分钟 BI 长事务（`SHARED_READ`）、队中 DDL 排他等待（`EXCLUSIVE`）与队尾全线连坐的业务 SQL [[5]](https://dev.mysql.com/doc/refman/8.4/en/metadata-locking.html)。
  2. 第一刀立刻止血：优先 `KILL` 排队中的 DDL 会话（毫秒级解除队列屏障，放行 1,200 条阻塞连接），随后终止违规直连主库的 BI 长事务，将活跃连接压回 48 条稳态水位。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「DBA 提议用无触发器 `gh-ost` 影子表 [[7]](https://github.com/github/gh-ost)，按主库 NVMe 剩余 480 MiB/s 除以 3 倍写放大可跑 160 MiB/s，打算开 100 MiB/s 逻辑速率 3 小时拷贝完并在 17:00 高峰切表。请拆穿三个硬伤并重算安全速率、工期与切表窗口。」
- **方案对照**：
  - 硬伤一（忽略从库回放瓶颈）：影子表写入全部进 Binlog；从库上限 60.0 MiB/s 扣 25.0 MiB/s 生产写仅剩 35.0 MiB/s。按 100.0 MiB/s 盲跑，主库总日志速率冲至 125.0 MiB/s，每秒净积压 65.0 MiB/s：从库 `Seconds_Behind_Source` 墙钟延迟以 0.52 s/s 爬升（每 10 分钟增 5.20 min），且每跑 10 分钟攒下 38.09 GiB 未回放积压——即便立刻停迁，凭 35.0 MiB/s 净余量也需 18.57 min 才能追平，半小时内读新鲜度与容灾 RTO 双报废。
  - 硬伤二（重算安全限速与工期）：限速须锁在从库余量 80% 即 $`28.0\text{ MiB/s}`$ 逻辑速率（主库物理写 $`84.0\text{ MiB/s}`$，总 I/O 34.0%，配 `--max-lag-millis=500`）。拷贝 $`983{,}040\text{ MiB}`$ 实际需 $`35{,}108.6\text{ s}`$（$`9.75\text{ h}`$）。
  - 硬伤三（高峰切表爆池）：`gh-ost` 原子 `RENAME TABLE` 切表停顿约 $`0.25\text{ s}`$ [[7]](https://github.com/github/gh-ost)。9,600 QPS 高峰积压 $`2{,}400`$ 请求（200.0% 爆池）；用 `--postpone-cut-over-flag-file` 延至凌晨 2,000 QPS 低峰仅积压 $`500`$ 请求（41.67% 池水位），平滑完成。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「如何保证以后团队在百张大表跑 DDL 时，彻底杜绝长事务锁表与拍脑袋限速？」
- **根治架构**：
  - 锁超时与隔离门禁：DDL 平台强制注入 `SET SESSION lock_wait_timeout = 3;` 并在切表前拦截超 30 s 活跃 `innodb_trx`；BI 报表账号在代理层物理隔离至专用离线分析库，严禁直连主库。
  - 动态闭环背压：将从库延迟心跳表、`Threads_running` 与脏页比例接入 `gh-ost` 节流接口（`--throttle-control-replicas`），业务突发时影子表自动降速让路。

### 信封背面算术

以下公式与 `spec/calc/03.py` 中 `drill_2_online_ddl_mdl_avalanche()` 实跑结果逐位一致。

1. **稳态并发与排他 MDL 队列的 125 ms 爆池斜率**（Little 定律）：

$$N_{\text{norm}} = 12{,}000 \times 0.004 = 48.0\text{ 连接}\;(4.00\%), \qquad t_{\text{exhaust}} = \frac{1{,}200}{9{,}600} = 0.125\text{ s} = 125.0\text{ ms}$$

2. **主库盘上限 vs 从库回放余量与失控延迟增速**：

$$R_{\text{primary,max}} = \frac{600 - 120}{3.0} = 160.0\text{ MiB/s}, \qquad R_{\text{replica,spare}} = 60.0 - 25.0 = 35.0\text{ MiB/s}$$

$$\frac{\mathrm{d}\text{Lag}}{\mathrm{d}t} = \frac{125.0 - 60.0}{125.0} = 0.52\text{ s/s}\;(\text{每 }10\text{ min 增 }5.20\text{ min 墙钟延迟，攒 }38.09\text{ GiB 积压，停迁后需 }18.57\text{ min 追平})$$

3. **安全限速工期与高峰/低峰 0.25 s 切表积压对比**：

$$R_{\text{safe}} = 35.0 \times 0.80 = 28.0\text{ MiB/s}\;(84.0\text{ MiB/s 物理写，总 I/O }34.00\%), \qquad T_{\text{copy}} = \frac{983{,}040}{28.0} = 35{,}108.6\text{ s} = 9.75\text{ h}$$

$$Q_{\text{cut,peak}} = 9{,}600 \times 0.25 = 2{,}400\;(200.0\%\text{ 池}), \qquad Q_{\text{cut,offpeak}} = 2{,}000 \times 0.25 = 500\;(41.67\%\text{ 池})$$

```text
# spec/calc/03.py --json -> drill_2 复算输出
Normal in-flight=48.0 (4.0% pool); MDL cliff exhausts 1,200 conns in 125.0 ms
Primary spare=160.0 MiB/s logical vs Replica spare=35.0 MiB/s (true bottleneck)
Unthrottled 100 MiB/s -> +65.0 MiB/s backlog, lag grows +0.52 s/s (+5.20 min / 38.09 GiB per 10 min, 18.57 min drain)
Safe throttle=28.0 MiB/s (84.0 MiB/s phys, 34.0% I/O) -> 35,108.6s (9.75 h)
Cut-over 0.25s pause: peak queues 2,400 (200.0% pool) vs off-peak 500 (41.67% pool)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 锁队列排障定界 | 识破 `INPLACE` 非全程无锁，凭 `SHOW PROCESSLIST` 定位 MDL 等待并优先杀 DDL 止血。 | 联合 `metadata_locks` 与 `innodb_trx` 揪出队首 BI 长事务，讲清排他 MDL 优先级连坐机理。 | 用 Little 定律对比 48 并发与 125 ms 爆池斜率，指出默认 1 年 `lock_wait_timeout` 是放大器。 |
| 影子表限速建模 | 提议用 `gh-ost` 影子表迁移并做限速保护。 | 识别真瓶颈在从库 35 MiB/s 回放余量而非主库 160 MiB/s，驳回 100 MiB/s 方案。 | 算出 0.52 s/s 墙钟延迟增速（每 10 分钟增 5.20 min 延迟、停迁后需 18.57 min 追平），定速 28 MiB/s（9.75 h）并量化高峰 200% 爆池 vs 低峰 41.67% 切表差异。 |
| 平台化变更防线 | 要求 DDL 前人工巡检长事务并避开高峰。 | 固化 `lock_wait_timeout=3 s`、隔离 BI 账号与 `gh-ost` 从库延迟节流。 | 把长事务预检、延迟切表旗标、动态背压与只读物理隔离封装为平台强制门禁。 |

### 致命反模式

- **反模式 1：把 `ALGORITHM=INPLACE, LOCK=NONE` 误当成生产零阻塞**。准备校验与提交切换元数据阶段仍须获取排他 MDL [[6]](https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl.html)，表上只要存在一条滞留长事务，毫秒级切换就会变成全库级联瘫痪。
- **反模式 2：沿用默认 1 年 `lock_wait_timeout` 裸跑主库 DDL**。无短超时退让机制的排他锁等待会死守队头，125 ms 内吃干全站连接池并将 1 秒变更放大成数十分钟停服 [[5]](https://dev.mysql.com/doc/refman/8.4/en/metadata-locking.html)。
- **反模式 3：按主库 NVMe 余量给影子表迁移放开限速**。主库多核写入远快于从库回放，盲目拉高拷贝速率会让从库每 10 分钟就攒下 38.09 GiB 积压（停迁后仍需 18.57 分钟追平），直接击穿读库新鲜度与容灾切主窗口。

### 回归 SRE 正传

- [DATA-11｜水平分片与无锁变更：一致性哈希与双写迁移、gh-ost 在线 DDL 与元数据锁（MDL）阻塞链](https://zyaochen.github.io/sre-data/11-sharding-online-ddl/)：详述 MDL 兼容矩阵、`gh-ost` 架构与两步原子切表。
- [DATA-02｜事务隔离与并发控制：MVCC 快照、间隙锁死锁、写偏序与长事务膨胀](https://zyaochen.github.io/sre-data/02-mvcc-locks-isolation/) 与 [DATA-04｜连接池、执行计划与雪崩保护：Little 定律算池容量](https://zyaochen.github.io/sre-data/04-pool-slowquery-overload/)：剖析长事务危害与连接池容量公式。
- [SRE-09｜变更是头号故障源：发布、灰度、回滚与冻结](https://zyaochen.github.io/sre-runbook/09-change-management/)：建立数据库变更自动门禁与窗口治理。

---

## 演练 3 · 双写分片迁移中的静默数据漂移：幂等围栏、快照对账与反向 CDC 回切

### 场景与约束简报

以下为本次存储水平拆分迁移评审的推演场景与示意参数（所有数值均可由 `spec/calc/03.py` 复算）：

- **迁移规模与契约**：核心资金结算库 `payment_ledger` 物理容量 $`4.0\text{ TiB}`$（$`4{,}194{,}304\text{ MiB}`$，20 亿行），写速率 $`W = 8{,}000\text{ TPS}`$（日写 $`6.912 \times 10^8`$ 次），读流量 $`32{,}000\text{ QPS}`$，由 200 台应用 Pod 访问（每 Pod $`40\text{ TPS}`$）。现拆分为 8 个物理分片（`Shard 0..7`），要求可用性 SLO 99.99%、最终切写停写 $`\le 5\text{ s}`$、资金零丢失且任意阶段可秒级无损回切。
- **初版方案与试跑异常**：项目组提交「应用层双写 + 每日 03:00 离线全表对账」方案并计划双写 14 天后切主。灰度 72 小时后，5% 影子读比对暴露出 $`0.04\%`$（400 ppm）记录不一致，包含漏行、已删残影与旧值覆写新值。
- **漂移与扫描参数**：即便把应用双写单侧失败、超时重试乱序或进程崩溃截断的综合差错率压到 $`p_{\text{err}} = 5 \times 10^{-5}`$（99.995%），系统仍承受海量日写；压测还模拟 `Shard-3`（$`1{,}000\text{ TPS}`$）出现 90 s 局部抖动。离线扫描 4 TiB 的聚合带宽为 $`400\text{ MiB/s}`$（每分片 $`50\text{ MiB/s}`$），活跃热区集中在 2,000 个分块（每块 4 写/s，单块比对窗 2 s）。反向同步单条变更 Binlog 载荷 $`2\text{ KiB}`$。

![无停机分片迁移应以单主 CDC 与反向同步取代应用双写](assets/03-database-ha-online-migration/fig-04.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「应用双写灰度三天已出现 400 ppm 漂移，研发准备在应用里补写本地重试队列并加大凌晨修复并发，继续按计划 14 天后切库。评审会能否放行？前 5 分钟先定性哪三类漂移根源，立刻叫停哪一步？」
- **常见卡点**：初级工程师把双写漂移归咎于「少写了几行重试逻辑」。在无跨库 2PC 的前提下，两个独立数据库事务之间的网络超时不确定性、进程骤死与并发乱序到达（线程 A 先写慢到覆盖线程 B 后写先到）是无法靠内存重试队列消灭的结构性缺陷 [[8]](https://stripe.com/blog/online-migrations)。
- **观测信号与第一动作**：
  1. 按类型拆解影子读差异证据：旧有新无（新分片超时或进程崩溃丢写）、新有旧无 / 幽灵行（旧库 `DELETE` 或事务回滚而新分片已提交）、值错位 / ABA 覆盖（并发更新以相反次序落盘）；同时排查非幂等相对增量 SQL（如 `balance = balance + 10` 重试双加）与自增主键碰撞。
  2. 第一道评审红牌：立即叫停应用双写倒计时与不带快照位点的离线自动覆写修复（盲目覆写会把最新在线状态盖成旧值），改走「单一写入信源 + 日志流 CDC」迁移架构 [[9]](https://vitess.io/docs/reference/vreplication/vreplication/)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「项目经理连抛四问：把双写成功率提到 99.995%（四个九半）还不够吗？凌晨 3 小时扫表修复为何行不通？改走单主 CDC 切写那 5 秒，若有 2 台僵尸 Pod 延迟 30 秒没收到配置变更仍写旧库怎么防？切完 6 小时新分片出 Bug 回退怎么保不丢数据？请逐条算死。」
- **方案对照**：
  - 证伪 99.995%（四个九半）双写：8,000 TPS 日写 6.912 亿次，$`p_{\text{err}} = 5 \times 10^{-5}`$ 每天必然漂移 $`34{,}560`$ 行、14 天累计 $`483{,}840`$ 行；90 s 单分片抖动再撕开 $`90{,}000`$ 行缺口。
  - 证伪无快照凌晨盲扫：4 TiB 按 400 MiB/s 扫完需 2.91 h（$`10{,}485.76\text{ s}`$），期间活水变更 $`83{,}886{,}080`$ 次；无快照对齐时热块（4 写/s、窗 2 s）假阳性率达 $`1 - e^{-8} = 99.97\%`$，真实漂移被噪声淹没。
  - 单主 CDC 四阶段正解：
    1. 单主直写 + CDC：应用只写旧库（双写漂移归零），由 Vitess VReplication 等日志流按有序 Binlog 回填并追平 8 分片 [[9]](https://vitess.io/docs/reference/vreplication/vreplication/)。
    2. 快照 VDiff + 流式对账：对齐精确 GTID 快照位点做分块校验，辅以 5 s 滞后增量复核，连续 48 h 零差异后灰度切读（1%→10%→100%）。
    3. DB 侧围栏防僵尸写：2 台滞后 30 s 的僵尸 Pod 会往旧库漏写 $`2{,}400`$ 条孤儿事务。须在 2–5 s 短停写窗内先将旧库置 `super_read_only = ON` 并递增存储侧 Epoch Fencing Token [[10]](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)，硬拒绝迟到旧连接再放开新分片。
    4. 反向 CDC 保 72 h 回切：切写后立即拉起新 8 分片回灌旧库的反向 CDC（合计 $`15.625\text{ MiB/s}`$ / $`131.07\text{ Mbps}`$）；若 6 h 后暴露缺陷，锁新分片反切旧库即可 RPO=0 回滚 [[8]](https://stripe.com/blog/online-migrations) [[9]](https://vitess.io/docs/reference/vreplication/vreplication/)。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「未来从 8 分片再扩 32 分片时，如何把迁移沉淀为可重复、低风险的标准平台能力？」
- **根治架构**：
  - 幂等与平台化状态机：强制写接口携带不可变幂等键、禁用单机自增 ID，并将「单主 CDC 回填 → 快照 VDiff → DB 侧 Epoch 围栏切写 → 反向 CDC 72 h 保底」封装进迁移平台，实现应用零双写侵入 [[8]](https://stripe.com/blog/online-migrations)。
  - 切前红蓝预演：切写前两周用只读镜像沙箱实测僵尸 Pod 被 `super_read_only` 拦截与反向 CDC 零损回切，核验 Server-ID/GTID 防复制环路。

### 信封背面算术

以下公式与 `spec/calc/03.py` 中 `drill_3_dual_write_silent_drift()` 实跑结果逐位一致。

1. **99.995% 双写必然漂移量与 90 s 单分片抖动敞口**：

$$D_{\text{day}} = 8{,}000 \times 86{,}400 \times 5 \times 10^{-5} = 34{,}560\text{ 行/天}, \qquad D_{14\text{d}} = 483{,}840\text{ 行}, \qquad D_{\text{blip}} = 1{,}000 \times 90 = 90{,}000\text{ 行}$$

2. **4 TiB 扫描时长、活水变更与热块假阳性率**：

$$T_{\text{scan}} = \frac{4{,}194{,}304}{400} = 10{,}485.76\text{ s} = 2.91\text{ h}, \qquad M_{\text{scan}} = 8{,}000 \times 10{,}485.76 = 83{,}886{,}080\text{ 次}$$

$$P_{\text{false}} = 1 - e^{-4 \times 2} = 1 - e^{-8} = 99.97\%$$

3. **无围栏僵尸 Pod 脏写与反向 CDC 回切带宽**：

$$N_{\text{zombie}} = 2 \times \frac{8{,}000}{200} \times 30 = 2{,}400\text{ 条}, \qquad B_{\text{rev}} = \frac{8{,}000 \times 2\text{ KiB}}{1024} = 15.625\text{ MiB/s}\;(131.07\text{ Mbps})$$

```text
# spec/calc/03.py --json -> drill_3 复算输出
Daily writes=691,200,000; 99.995% dual-write drifts 34,560 rows/day (483,840 in 14d)
Single-shard 90s blip adds 90,000 drifted rows
4 TiB scan @ 400 MiB/s = 10,485.76s (2.91h) with 83,886,080 live mutations -> 99.97% hot-chunk false positives
2 zombie pods (30s lag) without DB fencing = 2,400 lost writes
Reverse CDC (8 shards -> old DB) = 15.625 MiB/s (131.07 Mbps) for RPO=0 rollback
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 双写漂移洞察 | 指出应用双写无事务原子性，网络超时或进程崩溃必然制造不一致。 | 拆出漏写、幽灵行与 ABA 乱序覆盖三类根因，明确建议废弃应用双写改走单主 CDC。 | 算出 99.995% 双写日漂 34,560 行（14 天 48.38 万行）与 90 s 单分片抖动 9 万行敞口，从数量级终结双写方案。 |
| 对账与校验设计 | 知道全表扫描易受并发写入干扰，提出二次复核过滤假阳性。 | 提出 GTID/LSN 一致快照位点（VDiff）加流式增量复核，48 h 零差后灰度切读。 | 量化 2.91 h 扫描窗内 8,389 万活水变更与 99.97% 热块误报率，证明无快照盲扫完全失效。 |
| 切写与可逆回切 | 提出切写短暂停写并保留旧库备查。 | 识别僵尸 Pod 配置延迟，要求旧库先置 `super_read_only` 并用反向同步支撑回退。 | 结合存储侧 Epoch Fencing Token 拦截 2,400 条僵尸写，并算清 15.625 MiB/s 反向 CDC 带宽与防环路机制实现 72 h 零损回切。 |

### 致命反模式

- **反模式 1：靠「应用双写 + 异步重试队列 + 离线修数」强行过关**。超时不确定性与并发乱序会在两周内积攒近 50 万条静默分叉记录，离线盲修极易把最新资金状态反盖成历史旧值。
- **反模式 2：把配置中心推送当成切写零双写的唯一锁**。未在旧数据库存储层施加 `super_read_only` 与单调递增 Fencing Token 的切换，必然被滞后僵尸 Pod 偷偷写入不可追踪的孤儿数据 [[10]](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)。
- **反模式 3：单向切写后立刻切断旧库同步通路**。大量分片路由与热点 Bug 只在全量切写数小时后暴露，没有反向 CDC 的单程票迁移会把团队锁进「不回退全站瘫痪、硬回退永久丢资金」的绝境 [[9]](https://vitess.io/docs/reference/vreplication/vreplication/)。

### 回归 SRE 正传

- [DATA-09｜跨服务数据一致性：2PC 阻塞窗口、Transactional Outbox、Saga 补偿、幂等键与实时对账](https://zyaochen.github.io/sre-data/09-2pc-saga-outbox/)：夯实单一信源、幂等键与增量对账底座。
- [DATA-07｜物理时钟、租约与脑裂防护：NTP/PTP 跃变、GC 停顿越界、Fencing Token 与 TrueTime 误差界](https://zyaochen.github.io/sre-data/07-clock-lease-fencing/) 与 [DATA-13｜异地多活数据面：CDC 延迟护栏与跨地域对账](https://zyaochen.github.io/sre-data/13-multi-region-data-reconcile/)：深化存储侧围栏与 CDC 对账协议。
- [PLT-23｜计划内大规模迁移与退服工程：整机房搬迁、双写对账、僵尸流量清理与下线验收](https://zyaochen.github.io/sre-platform/23-large-scale-migration-decommissioning/)：规范迁移门禁、僵尸流量清理与退服验收。

---

## 演练 4 · Raft/Paxos 多数派遭遇单节点慢盘引发选主抖动：Pre-Vote 与磁盘隔离

### 场景与约束简报

以下为本次共识元数据集群评审的推演场景与示意参数（所有数值均可由 `spec/calc/03.py` 复算）：

- **共识拓扑与契约**：5 节点 etcd / Raft 集群（`N1..N5`，法定多数派 $`Q = 3`$），跨同城三可用区部署（AZ-A `N1, N2`，AZ-B `N3, N4`，AZ-C `N5`），支撑 K8s 控制面与分布式锁服务（写请求 $`1{,}500\text{ RPS}`$），可用性 SLO 99.99%（30 天月度错误预算 $`4.32\text{ min}`$）。
- **协议与磁盘基线**：跨区 RTT $`2\text{ ms}`$，健康本地 NVMe 的 WAL `fsync` P99 为 $`8\text{ ms}`$（满足 etcd 官方 $`< 10\text{ ms}`$ 推荐 [[12]](https://etcd.io/docs/v3.5/op-guide/hardware/)）。心跳 `heartbeat-interval = 100 ms`，选主超时 `election-timeout = 1,000 ms`（随机区间 `[1000, 2000] ms` [[11]](https://raft.github.io/raft.pdf) [[13]](https://etcd.io/docs/v3.5/tuning/)），但因历史配置关闭了 `Pre-Vote` 与 `CheckQuorum`。
- **灰慢盘故障现场**：从节点 `N5` 位于混部宿主机，同机日志归档容器打满共享 NVMe 队列深度（或老化 SSD 触发 fail-slow 垃圾回收 [[14]](https://www.usenix.org/system/files/conference/fast18/fast18-gunawi.pdf)），令 `N5` 的 `wal_fsync_duration_seconds` P99 飙至 $`1{,}400\text{ ms}`$（击穿 1,000 ms 选主超时）。`N1..N4` 硬件全绿，但 `N5` 每分钟出现 12 次超 1,000 ms 刷盘停顿，每次引发的全集群切主与 Watch 重连导致 $`1.8\text{ s}`$ 写中断。

![未开 Pre-Vote 时单节点慢盘可用高任期投票打垮整个五节点多数派](assets/03-database-ha-online-migration/fig-05.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「集群每分钟切主十几次、K8s API 大量超时，但 4 台节点监控全绿、仅从节点 `N5` 磁盘延迟偏高。研发困惑：五节点多数派是 3，4 台健康为何会被 1 台慢盘从节点拖垮？前 5 分钟先查哪三个指标，最快怎么止血？」
- **常见卡点**：工程师常误把多数派等同于「单节点任意异常自动屏蔽」，或把精力浪费在排查跨区网络丢包。按原始 Raft 规范，任何节点收到更高 `Term` 的 `RequestVote` 时，即便当前 Leader 与其余 3 台节点通信完全正常，也必须立刻退位为 Follower [[11]](https://raft.github.io/raft.pdf)。`N5` 因 1,400 ms 刷盘停顿错过心跳，递增 `Term` 至 `T+1` 群发拉票，虽因日志落后赢不了选主，却足以反复把健康主节点 `N1` 逼下台。
- **观测信号与第一动作**：
  1. 锁定三组铁证：横向比对五节点 `etcd_disk_wal_fsync_duration_seconds` P99（`N1..N4` 均 3–8 ms，唯 `N5` 达 1,400 ms）；对照 `etcd_server_leader_changes_seen_total` 与日志中 `received RequestVote with higher term from N5` 的时间戳；查看宿主机 `iostat -x` 与 cgroups v2 `io.pressure`（PSI）坐实共享盘拥塞或 SSD 降速。
  2. 第一刀直切病灶：立刻隔离停服或摘除 `N5` 成员，让健康 4 节点在 3 秒内恢复稳态（4 节点多数派仍为 3，彻底切断高任期噪音广播），随后清理噪声容器并在独立 NVMe 宿主机以 Learner 方式补齐第 5 节点。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「运维提了两个方案——方案甲：将 `election-timeout` 从 1 s 调大到 10 s 容忍慢盘；方案乙：保持 1 s 超时但开启 `Pre-Vote` 与 `CheckQuorum`。请定量对比，并追问：若下次 2% 概率 400 ms 慢盘落在 Leader `N1` 自身，开了 `Pre-Vote` 还管用吗？」
- **方案对照**：
  - 否决方案甲（调大超时至 10 s）：掩盖慢盘却把真实 Leader 宕机 RTO 推高至最坏 $`20.0\text{ s}`$，击穿 K8s 控制面租约并诱发节点误驱逐。
  - 量化方案乙（`Pre-Vote` + 顺序统计）：开启 `Pre-Vote` 后，`N5` 超时先发不递增 `Term` 的预投票试探，健康节点凭近期心跳直接拒票，逼退次数从每分 12 次（36.0% 不可用、12.0 min 烧穿 99.99% 月预算）归零 [[13]](https://etcd.io/docs/v3.5/tuning/)。且五节点提交仅需 Leader + 最快 2 从，即便 `N5` 100% 慢盘、另 3 台常规慢尾 $`0.5\%`$，提交撞慢尾概率仅 $`0.007475\%`$，P99 几乎无感。
  - 戳破 Leader 慢盘不对称性：若 2% 概率 400 ms 慢盘落在 Leader `N1` 自身，因本地 WAL 刷盘位于每次提交串行路径，2% > 1% 使集群 P99 直接恶化 50 倍（类似 Roblox 2021 年持久化卡顿教训）。须补充「Leader 本地 `fsync` P99 连续 15 s 超 25 ms 自动 `MoveLeader` 让主」回路。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「如何从物理存储、内核调度、共识协议与自愈控制器四层根治 fail-slow 慢盘？」
- **根治架构**：
  - 专用物理盘与内核 I/O 隔离：WAL 目录独占带掉电保护的企业级 NVMe，严禁与业务日志、镜像层或 Compaction 混部 [[12]](https://etcd.io/docs/v3.5/op-guide/hardware/)；配合 cgroups v2 `io.weight` 与实时优先级 `ionice -c1 -n0` 兜底。
  - 协议配置基线固化：IaC 模板全量锁定 `--pre-vote=true`，按 $`T_{\text{election}} \ge 10 \times \text{RTT}`$、$`\ge 10 \times T_{\text{heartbeat}}`$ 且 $`\ge 5 \times \text{fsync}_{P99}`$ 校验（当前 8 ms 基线下 1,000 ms 已具备 125 倍裕度 [[13]](https://etcd.io/docs/v3.5/tuning/)）。
  - 慢盘自动感知与替换：对比五节点 `wal_fsync` 分位数差分，Leader 慢盘自动和平让位，Follower 持续慢盘超 5 分钟自动触发 Learner 替换摘除 [[14]](https://www.usenix.org/system/files/conference/fast18/fast18-gunawi.pdf)。

### 信封背面算术

以下公式与 `spec/calc/03.py` 中 `drill_4_raft_slow_disk_jitter()` 实跑结果逐位一致。

1. **未开 Pre-Vote 的写不可用比例与月预算烧穿时长**：

$$T_{\text{down/min}} = 12 \times 1.8 = 21.6\text{ s/min}, \qquad U = \frac{21.6}{60.0} = 36.00\%\;(A_{\text{write}} = 64.00\%), \qquad t_{\text{wipeout}} = \frac{4.32}{0.36} = 12.00\text{ min}$$

2. **开启 Pre-Vote 后单从节点 100% 慢盘的顺序统计慢尾概率**（其余 3 健康从节点各自 $`p = 0.005`$）：

$$P_{\text{quorum,slow}} = \binom{3}{2} p^2 (1-p) + \binom{3}{3} p^3 = 3 \times 0.005^2 \times 0.995 + 0.005^3 = 0.007475\%$$

而 Leader 自身 2.0% 概率慢至 400 ms 直接处于串行必经路径，导致 P99 从 8 ms 恶化 50 倍。

3. **健康裕度与盲调 10 s 超时的最坏 RTO**：

$$\text{Margin}_{\text{healthy}} = \frac{1{,}000}{8} = 125.0\times, \qquad \text{RTO}_{\text{naive,worst}} = 2 \times 10.0 = 20.0\text{ s}$$

```text
# spec/calc/03.py --json -> drill_4 复算输出
No Pre-Vote: 12 stalls/min * 1.8s = 21.6 s/min down (36.0% unavail, 64.0% avail)
99.99% budget (4.32m) wiped out in 12.0 min by 1 slow follower!
With Pre-Vote + order stats: N5 100% slow -> quorum tail only 0.007475%
Leader 2.0% slow (400ms) -> mandatory serial path -> P99 jumps 50x
Healthy margin=125.0x (1000ms/8ms); naive 10s timeout -> 20.0s worst-case failover RTO
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 慢盘抖动定界 | 凭 `wal_fsync` 定位 `N5` 慢盘，知道关闭 `Pre-Vote` 会触发频繁干扰选主。 | 讲清高任期 `RequestVote` 逼退健康 Leader 的协议机理，果断先隔离 `N5` 止血。 | 算出每分失稳 21.6 s（36% 不可用）与 12.0 min 烧穿 99.99% 月预算，量化少数派打垮多数派的杠杆效应。 |
| 协议与参数取舍 | 反对把选主超时拉到 10 s，主张开启 `Pre-Vote`。 | 用顺序统计解释 5 节点提交只需最快 2 从，单从慢盘对 P99 几乎无影响。 | 算出 0.007475% 慢尾概率与 20 s 切主代价，同时指出 Leader 自身 2% 慢盘恶化 P99 50 倍的不对称性。 |
| 硬件与自愈治理 | 要求为 etcd 配置独立 SSD 避免混部噪声。 | 落地独立 NVMe + `ionice`/cgroups v2 隔离 + `fsync` P99 > 25 ms 告警。 | 闭环设计「Leader 慢盘自动让位 + Follower 持续 fail-slow 自动 Learner 替换」控制器。 |

### 致命反模式

- **反模式 1：误以为多数派天然免疫单节点 Fail-Slow 灰故障**。共识容错模型针对宕机停止设计 [[11]](https://raft.github.io/raft.pdf)，生产中比直接死机更危险的是「慢到错过心跳却仍能发出高任期拉票」的慢盘节点 [[14]](https://www.usenix.org/system/files/conference/fast18/fast18-gunawi.pdf)。
- **反模式 2：暴力放大 `election-timeout` 掩盖存储尾延迟**。把超时拉到 10 秒虽压住抖动告警，却在真实主节点断电时制造长达 20 秒的控制面真空，诱发全局租约雪崩 [[13]](https://etcd.io/docs/v3.5/tuning/)。
- **反模式 3：把 Raft WAL 与容器日志、镜像或 Compaction 混部在同一块 SSD**。顺序大写入打满 NVMe 写缓冲会让小块 `fsync` 尾延迟放大百倍，直接击穿元数据控制面生命线 [[12]](https://etcd.io/docs/v3.5/op-guide/hardware/)。

### 回归 SRE 正传

- [DATA-06｜多数派共识算术：Raft 选主与日志提交、ReadIndex 线性一致读、Pre-Vote 与网络分区行为](https://zyaochen.github.io/sre-data/06-raft-paxos-quorum/)：深挖 Pre-Vote、CheckQuorum 与多数派顺序统计延迟。
- [DATA-08｜元数据控制面高可用：etcd BoltDB 配额锁死、碎片压缩、Watch 内存风暴与 ZooKeeper 会话闪断](https://zyaochen.github.io/sre-data/08-etcd-zk-controlplane/) 与 [PM-14｜Roblox 2021 73 小时大停机：Consul 流式竞争、BoltDB 膨胀与遥测死锁](https://zyaochen.github.io/outage-anatomy/14-roblox-2021-consul-73h/)：对照元数据持久化雪崩事故。
- [SYS-04｜文件系统与存储 I/O：VFS、脏页回写、io_uring、blk-mq 与 NVMe 尾延迟](https://zyaochen.github.io/sre-system/04-vfs-block-nvme/) 与 [SYS-11｜cgroups v2 与资源配额：I/O 权重与 PSI](https://zyaochen.github.io/sre-system/11-cgroups-v2-psi/)：落地内核级 I/O 队列与 PSI 观测隔离。

---

## 演练 5 · 误删生产主库后冷备 + WAL 回放 RTO 压缩：带宽墙、单线程回放与分层回溯

### 场景与约束简报

以下为本次灾难恢复演练评审的推演场景与示意参数（所有数值均可由 `spec/calc/03.py` 复算）：

- **数据库与备份现状**：核心资产 PostgreSQL 17 主库物理容量 $`6.0\text{ TiB}`$（$`6{,}144\text{ GiB}`$，即 $`6{,}291{,}456\text{ MiB}`$），采用一主两从流复制（AZ-B 同步备库、AZ-C 异步读库），尚未部署延迟从库或存储级块快照。冷备策略为每日 02:00 用 `pgBackRest` 做物理全备至对象存储（`zstd` 压缩比 2.5 倍，压缩后 $`2{,}457.6\text{ GiB}`$），并持续归档 16 MiB WAL 段 [[16]](https://www.postgresql.org/docs/current/continuous-archiving.html) [[19]](https://pgbackrest.org/user-guide.html)。
- **写入负载与硬契约**：日间平均 WAL 生成速率 $`R_{\text{gen}} = 60\text{ MiB/s}`$（$`210.94\text{ GiB/h}`$）。SLA 契约承诺：发生逻辑误删时须守住 $`\text{RTO} \le 30\text{ min}`$ 与 $`\text{RPO} \le 1\text{ min}`$。
- **灾难现场**：16:00:00（距 02:00 全备已过 14 小时，累积 $`2{,}953.125\text{ GiB}`$、共 $`189{,}000`$ 个 WAL 段），一条缺少环境校验的清理脚本在生产主库执行了 `DROP SCHEMA public CASCADE;`。物理流复制在 50 ms 内将误删同步至全部两台热备从库 [[17]](https://www.postgresql.org/docs/current/warm-standby.html)，三份在线副本瞬间全灭，必须精确回溯至 `15:59:55`。
- **物理恢复速率边界**：默认单流对象存储拉取解压全备速率 $`150\text{ MiB/s}`$（原始等效），同步拉取加单线程 `startup` 回放 WAL 速率 $`80\text{ MiB/s}`$；即便是 25 Gbps 网卡 + NVMe RAID 配合 `pgBackRest --process-max=16` 并行恢复，全备等效上限 $`1{,}600\text{ MiB/s}`$，而开启异步 WAL 预取后受限于 PostgreSQL 单线程 `startup` 页应用瓶颈，WAL 回放上限封顶在 $`R_{\text{wal,opt}} = 220\text{ MiB/s}`$。另计定界、校验与切流固定运维耗时 $`T_{\text{ops}} = 5.0\text{ min}`$。

![误删主库后压缩 RTO 靠延迟从库与块快照而非死磕冷备并行下载](assets/03-database-ha-online-migration/fig-06.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「16:00:10 三台在线库全空了。业务 VP 催问：合同写 30 分钟 RTO，你们有每日全备加连续 WAL，16:30 前能开服吧？前 5 分钟先冻结哪两件事防二次灾难，并如何用 30 秒心算向 VP 报出真实恢复耗时？」
- **常见卡点**：初级工程师顺口承诺「半小时恢复」，并在原主库原地覆盖拉备——忘了保护尚未归档进 S3 的最后 5 秒活跃本地 WAL，更低估了 6 TiB 拷贝与 14 小时单线程回放的物理耗时（2017 年 GitLab.com 误删生产 PostgreSQL 数据目录后，五道备份防线在高压下接连失效并停服约 18 小时，正是未经实测恢复速度的典型教训 [[15]](https://about.gitlab.com/blog/2017/02/10/postmortem-of-database-outage-of-january-31/)）。
- **观测信号与第一动作**：
  1. 冻结现场：网关停写并杀死清理脚本；严禁原地覆写原盘，在独立高速 NVMe 宿主机建恢复沙箱，抢先拷贝锁定原主库 `pg_wal` 最后一段未归档活跃 WAL，并用 `pg_waldump` 锁定 `DROP SCHEMA` 前的精确 `LSN` 与 `recovery_target_time = '15:59:55'` [[16]](https://www.postgresql.org/docs/current/continuous-archiving.html)。
  2. 30 秒心算上报：单流冷备 11.65 h + 14 h WAL 回放 10.50 h = 22.15 h（超标 44.3 倍）；即使拉满 `pgBackRest` 16 并发拷贝（65.54 min）+ 异步预取满速回放（229.09 min），总耗时仍达 4.91 h（294.63 min）。第一时间坦诚报出 5 小时真实预期，让业务即刻启静态兜底与外部止损。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「CTO 要求明年守死 30 分钟 RTO。基建组拟买 100 Gbps 网卡把全备压至 10 min；DBA 拟配 4 小时延迟从库（`recovery_min_apply_delay = 4h`） [[18]](https://www.postgresql.org/docs/current/runtime-config-replication.html)。请证明两方案为何均超标，并给出分层正解。」
- **方案对照**：
  - 证伪百 G 网卡：即便全备拷贝压成 0 分钟，14 h 的 2,953.125 GiB WAL 撞上 PostgreSQL 单线程 `startup` 220 MiB/s 墙，仅回放仍需 $`229.09\text{ min}`$（3.82 h），堆网络带宽无效。
  - 证伪 4 小时延迟从库：延迟从库零拷贝但受加速比 $`220 / 60 = 3.6667\times`$ 约束。扣 5 min 切流后回放预算 25.0 min（1,500 s），故最大允许延迟 $`D_{\max} = 1{,}500 \times (220 / 60) = 91.67\text{ min}`$；设 4 小时仅回放就需 65.45 min，依然击穿 30 min 红线。
  - 三层防线正解 [[20]](https://sre.google/sre-book/data-integrity/)：
    1. 0–90 min 即时发现：配 `90min` 延迟热备从库（本地 316.406 GiB WAL，零拷贝），24.55 min 回放 + 5 min 切换 = 29.55 min RTO。
    2. 90 min–24 h 滞后发现：专用备库每小时打块级 CoW 快照（ZFS/LVM/EBS），保留 24 份；最坏 2 min 挂载 + 1 h（210.938 GiB）WAL 回放（16.36 min）+ 5 min 切换 = 23.36 min RTO。
    3. 整区毁灭或勒索：保留每日 `pgBackRest` 16 并发全备 + 连续 WAL 归档至跨区不可变对象存储（WORM），兜底 4.91 h 极端灾备。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「GitLab 2017 年事故证明未经验证的备份等于没有备份 [[15]](https://about.gitlab.com/blog/2017/02/10/postmortem-of-database-outage-of-january-31/) [[20]](https://sre.google/sre-book/data-integrity/)。如何建立防误删前置拦截与自动化恢复演练闭环，确保 23 分钟的纸面数字在实战中真正兑现？」
- **根治架构**：
  - 权限收口与周级恢复演练：回收生产业务账号的 `DROP`/`TRUNCATE` 权限，迁移工具强校验实例指纹；每周在沙箱对小时级 CoW 快照与 S3 冷备各跑一次自动 PITR 并核验行数、校验和与实测 RTO，一旦实测 RTO 逼近 27 min（30 min 红线的 90%）即自动缩短快照间隔（如由 1 h 加密至 30 min）[[20]](https://sre.google/sre-book/data-integrity/)。
  - 延迟从库专项监控：紧盯延迟从库本地 `pg_wal` 磁盘余量（90 min 常规占 316.4 GiB，至少预留 1 TiB 以上防写满断链）与实时流复制健康度。

### 信封背面算术

以下公式与 `spec/calc/03.py` 中 `drill_5_cold_pitr_rto_compression()` 实跑结果逐位一致。

1. **14 小时累积 WAL 与单流冷备物理墙**：

$$V_{\text{wal,14h}} = \frac{14 \times 3{,}600 \times 60}{1024} = 2{,}953.125\text{ GiB}\;(189{,}000\text{ 段})$$

$$T_{\text{base,1}} = \frac{6{,}291{,}456}{150 \times 3{,}600} = 11.65\text{ h}, \qquad T_{\text{wal,1}} = \frac{3{,}024{,}000}{80 \times 3{,}600} = 10.50\text{ h}, \qquad \text{RTO}_{\text{naive}} = 22.15\text{ h}\;(44.30\times)$$

2. **16 并发全备 + 异步 WAL 预取单线程回放墙**：

$$T_{\text{base,16}} = \frac{6{,}291{,}456}{1{,}600 \times 60} = 65.54\text{ min}, \qquad T_{\text{wal,opt}} = \frac{3{,}024{,}000}{220 \times 60} = 229.09\text{ min}, \qquad \text{RTO}_{\text{par}} = 294.63\text{ min} = 4.91\text{ h}\;(9.82\times)$$

3. **延迟上限 $`D_{\max}`$ 与 90 min 延迟从库 / 小时块 CoW 快照 RTO**（加速比 $`\gamma = 220 / 60 = 3.6667\times`$，回放预算 $`1{,}500\text{ s}`$）：

$$D_{\max} = 1{,}500 \times \frac{220}{60} = 5{,}500\text{ s} = 91.67\text{ min}$$

$$\text{RTO}_{\text{delay,90m}} = \frac{90 \times 60 \times 60}{220 \times 60} + 5.0 = 24.55 + 5.0 = 29.55\text{ min} \le 30\text{ min}$$

$$\text{RTO}_{\text{cow,1h}} = 2.0 + \frac{3{,}600 \times 60}{220 \times 60} + 5.0 = 2.0 + 16.36 + 5.0 = 23.36\text{ min} \le 30\text{ min}$$

```text
# spec/calc/03.py --json -> drill_5 复算输出
DB=6,144 GiB (2,457.6 GiB zstd); 14h WAL=2,953.125 GiB (189,000 segments)
Naive cold PITR: 11.65h base + 10.50h WAL = 22.15h (44.30x over 30m target)
16-worker parallel + async WAL: 65.54m base + 229.09m WAL = 294.63m / 4.91h (9.82x over)
WAL replay speedup=3.6667x -> max delayed standby D_max=91.67 min
90m delayed standby (316.406 GiB WAL): 24.55m replay + 5.0m ops = 29.55 min RTO
Hourly CoW snapshot (210.938 GiB max WAL): 2.0m mount + 16.36m replay + 5.0m ops = 23.36 min RTO
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 物理墙与现场保护 | 知道流复制即时同步误删，先保住活跃本地 WAL 并在新机恢复，绝不原地覆写。 | 拆出全备下载与 WAL 回放两段耗时，识别单流冷备远超 30 分钟契约。 | 算出单流 22.15 h 与 16 并发仍达 4.91 h，点破单线程 `startup` 220 MiB/s 上限令堆百 G 网卡无效。 |
| 分层恢复架构设计 | 提出增配延迟从库抵御逻辑误删秒级传播。 | 发现 4 小时延迟从库同样回放超时，引入存储级小时快照缩短追赶窗。 | 推导 $`D_{\max} = 91.67\text{ min}`$，组合「90 min 延迟从库（29.55 min）+ 小时块快照（23.36 min）+ 不可变 S3（4.91 h）」三层防线。 |
| 演练与权限治理 | 建议回收生产 `DROP` 权限并定期手工测恢复。 | 搭建周级自动化沙箱恢复流水线，持续记录实测回放速率并监控延迟从库磁盘余量。 | 将实测 RTO 趋势与 WAL 增速绑定容量门禁，实测 RTO 逼近 27 min 时自动缩短快照周期。 |

### 致命反模式

- **反模式 1：把高可用流复制热备当成防误删备份**。流复制应对的是硬件与可用区故障，对逻辑误删则是毫秒级放大器 [[17]](https://www.postgresql.org/docs/current/warm-standby.html)，缺乏延迟隔离与只读时间点快照的高可用集群遇一次笔误即全军覆没。
- **反模式 2：只盯备份任务是否绿灯，从不实测全量恢复耗时**。全备写入成功不代表能在 30 分钟内拉起 6 TiB 数据加 14 小时 WAL [[15]](https://about.gitlab.com/blog/2017/02/10/postmortem-of-database-outage-of-january-31/) [[20]](https://sre.google/sre-book/data-integrity/)，未经恢复演练验证的 RTO 合同纯属纸面合规。
- **反模式 3：盲目拉长延迟从库窗口却不核算追平速率与本地 WAL 空间**。给写密集库配 6–12 小时延迟从库不仅会因单线程回放失守 RTO，还极易撑爆本地 `pg_wal` 分区导致复制静默中断。

### 回归 SRE 正传

- [DATA-05｜静默损坏、逻辑误删与 PITR 恢复：端到端校验和、物理快照、日志回放速度与恢复演练算术](https://zyaochen.github.io/sre-data/05-corruption-backup-pitr/)：系统推导物理快照、WAL 回放带宽墙与多层数据保护。
- [SRE-14｜数据面高可用：数据库、缓存、KV 的副本、一致性与故障域](https://zyaochen.github.io/sre-runbook/14-data-plane-ha/) 与 [SRE-16｜演练与混沌工程：从 game day 到持续验证](https://zyaochen.github.io/sre-runbook/16-chaos-drills/)：把数据面高可用边界与持续自动化恢复演练落到日常节奏。
- [PM-12｜GitLab.com 2017 误删主库：五道备份防线为何在关键时刻集体失灵](https://zyaochen.github.io/outage-anatomy/12-gitlab-2017-db-backup-fail/)：复盘误删主库后五道备份防线连环失灵的真实历史教训。

---

## 参考文献

[1] MySQL 8.4 Reference Manual, *Semisynchronous Replication*, [链接](https://dev.mysql.com/doc/refman/8.4/en/replication-semisync.html)
[2] MySQL 8.4 Reference Manual, *Replication with Global Transaction Identifiers (GTIDs)*, [链接](https://dev.mysql.com/doc/refman/8.4/en/replication-gtids.html)
[3] GitHub Engineering, *October 21 post-incident analysis* (2018), [链接](https://github.blog/news-insights/company-news/oct21-post-incident-analysis/)
[4] AWS Documentation, *Amazon RDS Multi-AZ Deployments*, [链接](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.html)
[5] MySQL 8.4 Reference Manual, *Metadata Locking*, [链接](https://dev.mysql.com/doc/refman/8.4/en/metadata-locking.html)
[6] MySQL 8.4 Reference Manual, *InnoDB and Online DDL*, [链接](https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl.html)
[7] GitHub Open Source, *gh-ost: GitHub's online schema migration for MySQL*, [链接](https://github.com/github/gh-ost)
[8] Stripe Engineering, *Online Migrations at Scale*, [链接](https://stripe.com/blog/online-migrations)
[9] Vitess Documentation, *VReplication*, [链接](https://vitess.io/docs/reference/vreplication/vreplication/)
[10] Martin Kleppmann, *How to do distributed locking* (2016), [链接](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)
[11] Diego Ongaro & John Ousterhout, *In Search of an Understandable Consensus Algorithm* (USENIX ATC 2014), [链接](https://raft.github.io/raft.pdf)
[12] etcd v3.5 Documentation, *Hardware recommendations*, [链接](https://etcd.io/docs/v3.5/op-guide/hardware/)
[13] etcd v3.5 Documentation, *Tuning*, [链接](https://etcd.io/docs/v3.5/tuning/)
[14] Haryadi S. Gunawi et al., *Fail-Slow at Scale: Evidence of Hardware Performance Faults in Large Production Systems* (USENIX FAST 2018), [链接](https://www.usenix.org/system/files/conference/fast18/fast18-gunawi.pdf)
[15] GitLab Engineering, *Postmortem of database outage of January 31* (2017), [链接](https://about.gitlab.com/blog/2017/02/10/postmortem-of-database-outage-of-january-31/)
[16] PostgreSQL Documentation, *Continuous Archiving and Point-in-Time Recovery (PITR)*, [链接](https://www.postgresql.org/docs/current/continuous-archiving.html)
[17] PostgreSQL Documentation, *High Availability, Load Balancing, and Replication*, [链接](https://www.postgresql.org/docs/current/warm-standby.html)
[18] PostgreSQL Documentation, *Replication Runtime Configuration*, [链接](https://www.postgresql.org/docs/current/runtime-config-replication.html)
[19] pgBackRest Documentation, *User Guide*, [链接](https://pgbackrest.org/user-guide.html)
[20] Google SRE Book, *Chapter 26: Data Integrity: What You Read Is What You Wrote*, [链接](https://sre.google/sre-book/data-integrity/)

---

上一篇：[DRILL-02](./02-global-edge-cdn-mobile.md) · [目录](./README.md) · 下一篇：[DRILL-04](./04-cache-mq-streaming-overload.md)
