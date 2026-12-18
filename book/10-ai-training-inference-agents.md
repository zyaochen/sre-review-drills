# DRILL-10｜物理设施与AI｜万卡训练 ETTR、推理显存与 Ops Agent 熔断五题推演

> AI 基础设施评审中最昂贵的失误，是沿用无状态微服务的均值直觉去审视强同步集合通信、百 GB 显存状态与带写权限的概率型控制环。决定万卡训练、在线推理与自主运维 Agent 是平稳运行还是数秒雪崩的，往往在于能否在 15 分钟内算清木桶同步、微秒反压、显存与带宽双墙、统计功效以及多控制器共振这五条物理红线。

## 核心结论

本篇聚焦物理设施与 AI 层的五道高频开放推演：

- **万卡同步训练的 ETTR 上限由停顿、重启与最慢卡共同锁死**：16,384 卡跑在 3 小时级 MTBF 下，同步 Checkpoint 调至 Young-Daly 最优点（29.86 分钟）ETTR 仍仅 76.22%。破 92% 靠 6 秒异步快照与 2% 热备池（ETTR 94.08%，备卡 ROI 10.77 倍），并对持续超 28.0 分钟的慢卡自动热换。
- **无损以太网稳定性取决于 ECN 严格先于 PFC 触发**：400G RoCEv2 下 16:1 Incast 仅 2.10 μs 灌满 1.5 MiB（远快于 12 μs DCQCN RTT）。若 XOFF < K_min，交换机跳过降速直发 PAUSE 帧，94.37 μs 内沿三跳冻死邻轨训练组；单链 $`10^{-4}`$ 丢包在 4 ms Go-Back-N 下拖慢分块 5.88 倍。
- **推理高并发须同时守住显存分页、长短抢占与 KV 网络墙**：32K 连续预留浪费 84.38% 显存，PagedAttention 将并发拉升 6.38 倍至 102 路；但未切分 32K Prefill 单次阻塞 Decode 2,293.8 ms（45.88x TPOT）。PD 分离跨池 KV 达 429.50 Gbps，无 400G RDMA 时 25G 网卡传 10 GiB 耗时 3.44 s 击穿 TTFT，静态配比在输入翻倍时令 P 池 191.1% 过载。
- **百 GB 权重扩容与静默退化门禁受制于带宽守恒与统计功效**：40 台回源 40 Gbps 拉 140 GiB 耗时 20.79 分钟并诱发 HPA 惊群，切 P2P 加流水线直载压至 32.5 秒（38.39x）。量化/编译缺陷绕过 5xx，百条烟测检出 -2.0 pp 退化功效仅 6.58%（漏报 93.42%），须组合 50 题 Logprob KL 探针与每组 3,839 样本的 mSPRT 门禁。
- **生产 Ops Agent 防线须固化在控制面硬状态机与全局配额上**：30 秒轮询重启 30 Pod 撞上 90 秒恢复窗，同时打掉 90/200 Pod（45.0%），幸存负载 118.18% 并与 HPA 共振。即便 99.5% 准确率，月 600 次写操作仍有 95.06% 误伤概率；须靠 IAM/Admission 锁死 5% 在途硬顶（10 Pod、5/min）、多控制器互斥租约与人工闸门。

| 题号 | 场景命题 | 核心物理与控制约束 | 区分 Staff 级的关键判据 | 对应 SRE 正传 |
|---|---|---|---|---|
| 演练 1 | 万卡训练慢卡与 Checkpoint ETTR 权衡 | Young-Daly 周期、阻塞 $`\delta`$、重启 $`R`$、1 慢卡浪费 4,681.1 卡 | 算清同步最优仅 76.22%，用 6 s 异步快照 + 2% 热备（10.77x ROI）与 28 min 踢卡线破局 | AI-05 / AI-06 / AI-07 / CTL-19 / FAC-18 |
| 演练 2 | RoCEv2 PFC 死锁与单链路劣化 | 16:1 Incast 2.10 μs 触 XOFF、3 跳 94.37 μs 扩散、Go-Back-N 慢 5.88x | 识破 XOFF < K_min 架空 DCQCN，定出 640 KiB Headroom、Watchdog 与 Pre-FEC BER 预摘除 | NET-18 / NET-19 / NET-20 / OBS-18 |
| 演练 3 | 推理 KV 显存碎片、混布与 PD 分离 | 320 KiB/tok、84.38% 碎片、32K Prefill 2,293.8 ms、429.5 Gbps KV 网 | 否决 25G 网卡硬上 PD（3.44 s 破 TTFT），落地 Chunked Prefill 与 400G RDMA 动态弹性 PD 池 | AI-09 / AI-10 / AI-11 / DATA-20 |
| 演练 4 | 百 GB 权重冷启动与静默精度门禁 | 5,600 GiB 回源 20.79 min vs P2P 32.5 s、-2pp 需 3,839/组、百条漏报 93.42% | 拆穿 5xx 假绿与百条烟测幻觉，组合 P2P 直载、50 题 Logprob KL 探针与 mSPRT 门禁 | AI-12 / AI-15 / CTL-15 / PM-22 |
| 演练 5 | Ops Agent 自动修复与控制器共振熔断 | 在途 90/200 下线（118.18% 负载）、600 次 0.5% 误判中招 95.06% | 否定 Prompt 软约束，推导出 18.75% 全局上限与 5% Agent 硬顶、共享互斥租约与人工闸门 | SRE-29 / AI-18 / CTL-12 / SEC-20 / PM-21 |

![AI 基础设施与 Ops Agent 五类评审盲区皆源于忽略同步瓶颈与反馈放大](assets/10-ai-training-inference-agents/fig-01.svg)

---

## 演练 1 · 万卡分布式训练慢卡与 Checkpoint 频率 ETTR 权衡：为何调优同步周期仍救不了算力浪费

### 场景与约束简报

以下为本次超大规模训练集群评审的推演场景与示意参数（所有数值均可由 `spec/calc/10.py` 复算）：

- **训练拓扑与故障基线**：平台在 16,384 张 80 GiB H100（2,048 台 8 卡机，机内 NVLink、机间 8×400 Gbps RDMA）上预训练 405B 稠密 LLM，采用强同步 3D 并行（TP=8、PP=16、DP=128），单步基线 $`t_{\text{step}} = 4.0\text{ s}`$。参照公开万卡中断密度（Meta Llama 3 在 16,384 卡上 54 天 419 次非预期中断，均值 3.09 h [[1]](https://arxiv.org/abs/2407.21783)），设定作业级 MTBF $`M = 3.0\text{ h} = 180.0\text{ min}`$ [[4]](https://arxiv.org/abs/2410.21680)。
- **Checkpoint 与重启约束**：完整训练状态（权重、梯度与 AdamW FP32 优化器状态）合计 $`S_{\text{ckpt}} = 6{,}480\text{ GiB}`$。当前同步写共享 PFS，在 2,048 节点并发下有效带宽 $`B_{\text{pfs}} = 36\text{ GiB/s}`$，单次同步阻塞 $`\delta_{\text{sync}} = 180\text{ s} = 3.0\text{ min}`$。因无热备池，每次故障定界、补位、重建 NCCL 并重载快照耗时 $`R_{\text{cold}} = 15.0\text{ min}`$。
- **SLO 与冲突**：运营要求 ETTR $`\ge 92.0\%`$，但当前 60 分钟同步快照实测仅 72.53%。算法建议缩到 5 分钟减少回滚，存储主张拉长到 90 分钟；同时反复出现单卡降频令单步从 4.0 s 拖慢 40% 至 5.6 s，值班因作业未退出常忍到次日处理。

![万卡训练突破 92% ETTR 靠异步快照加 2% 热备机而非死调同步周期](assets/10-ai-training-inference-agents/fig-02.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「凌晨 02:10，405B 作业单步从 4.0 s 涨至 5.6 s，吞吐跌到 71.4%，但节点全 Ready、无 Xid 报错、NCCL 未超时。同时白天评审会上算法催着把同步 Checkpoint 间隔从 60 分钟改成 5 分钟。你前 5 分钟先看哪三组信号定界慢步？对 5 分钟同步落盘当场给什么裁决？」
- **常见卡点**：初级工程师常把无报错慢步误判为全局交换机拥塞或 DataLoader 带宽不足，陷入盲目抓包；对 5 分钟同步落盘则凭「存得勤丢得少」直觉放行，忽视 3 分钟写停顿配 5 分钟计算会把 37.5% 健康时间烧在阻塞上，反将 ETTR 砸至 56.41%。
- **观测信号与第一动作**：
  1. 锁定三组信号：按 Rank 分桶的 NCCL `AllReduce`/PP 屏障等待直方图（16,383 个 Rank 齐等 1 个 Rank 即秒级坐实单卡慢节点 [[3]](https://arxiv.org/abs/2402.15627)）；目标节点的 DCGM 遥测（SM 时钟、`CLOCK_THROTTLE_REASONS`、PCIe 实际协商代际与进出水温差）；PFS 元数据延迟与快照写带宽曲线。
  2. 第一动作两手并行：当场否决 5 分钟同步落盘，心算 Young 公式 $`\sqrt{2 \times 3 \times 180} \approx 32.9\text{ min}`$，先将同步间隔调至 30 分钟止血（ETTR 升至 76.22%）；对确认非瞬态降频的慢卡节点立刻隔离并替换，不再任由单卡空烧全集群 4,681 张正常 H100。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「调到数学最优点 29.86 分钟后 ETTR 也才 76.22%，距 92% 差近 16 个百分点。现在预算封顶不能十倍扩 PFS，算法又禁止动态缩减 DP 并行度（防破坏收敛与拓扑对齐），CFO 还质疑保留 2% 热备机（41 台、328 卡）是闲置浪费。现场算清：只做软件异步 Checkpoint 不买热备能不能过 92%？如果买热备，怎么用算力产出说服 CFO？」
- **方案对照**：
  - 单腿异步（无热备）：用 CheckFreq / PyTorch DCP 两阶段异步快照 [[5]](https://www.usenix.org/conference/fast21/presentation/mohan) [[6]](https://docs.pytorch.org/docs/stable/distributed.checkpoint.html) 将阻塞压至 $`\delta_{\text{async}} = 0.10\text{ min}`$（最优周期 5.90 min，取 6.0 min 防 3 min 后台刷盘重叠）。但 $`R_{\text{cold}} = 15.0\text{ min}`$ 令 ETTR 仅达 89.26%，仍不达标。
  - 异步 + 2% 热备池：常备 41 台预检热备机（328 卡）把重启压至 $`R_{\text{warm}} = 5.0\text{ min}`$ [[4]](https://arxiv.org/abs/2410.21680)，ETTR 跃至 94.08%（等效 15,414.2 卡，较 72.53% 基线净增 3,531.3 有效卡），328 备卡 ROI 高达 10.77 倍。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「明年集群扩到 65,536 卡后作业 MTBF 会线性跌至 45 分钟，且会出现不报 Xid、不降频但静默翻转浮点位导致 Loss 尖峰的 SDC 坏卡。这套容错体系会撞上哪三堵新墙，怎么提前重构？」
- **根治架构**：
  - 三级快照与对等内存恢复：65K 卡每 45 分钟中断一次，8,192 台齐读中心 PFS 会打穿存储。长期落地 L1 相邻节点主机内存对等镜像（仅 RDMA 单播缺失分片）、L2 本地 NVMe RAID0、L3 异步归档中心 PFS [[3]](https://arxiv.org/abs/2402.15627) [[6]](https://docs.pytorch.org/docs/stable/distributed.checkpoint.html)。
  - 自动踢卡与离线隔离池：把 28.0 分钟盈亏线固化为自动策略；被踢节点强制进 Quarantine 跑黄金张量 SDC 校验、HBM 与 NCCL 压测后方可回流 [[1]](https://arxiv.org/abs/2407.21783)。
  - 异步写单飞锁：为 `async_save` 加互斥锁与 DRAM 水位检查，杜绝重叠入队引发 OOM 或通信组死锁 [[6]](https://docs.pytorch.org/docs/stable/distributed.checkpoint.html)。

### 信封背面算术

以下公式与 `spec/calc/10.py` 中 `drill_1_training_ettr_straggler()` 实跑结果逐位一致。

1. **ETTR 续期模型与 Young-Daly 最优周期**（$`M = 180.0\text{ min}`$，$`\delta_{\text{sync}} = 6{,}480 / 36 / 60 = 3.0\text{ min}`$，$`R_{\text{cold}} = 15.0\text{ min}`$）：

$$\text{ETTR}(\tau, \delta, R, M) = \frac{\frac{\tau}{\tau + \delta}\cdot M - \frac{\tau}{2}}{M + R}$$

令分子对 $`\tau`$ 导数为零得精确最优点，并对照 Young（1974）与 Daly（2006）高阶公式 [[2]](https://doi.org/10.1016/j.future.2004.11.016)：

$$\tau_{\text{Young}} = \sqrt{2\delta M} = 32.86\text{ min}, \qquad \tau^* = \sqrt{2\delta M} - \delta = 29.86\text{ min}$$

$$\tau_{\text{Daly}} = \sqrt{2\delta M}\left[1 + \frac{1}{3}\left(\frac{\delta}{2M}\right)^{1/2} + \frac{1}{9}\left(\frac{\delta}{2M}\right)\right] - \delta = 30.89\text{ min}$$

代入得：60 分钟同步 $`\text{ETTR} = 72.53\%`$（11,882.9 有效卡）；5 分钟同步跌至 $`56.41\%`$；同步最优 29.86 分钟（与 Daly 30.89 分钟同精度）仍仅 $`76.22\%`$。

2. **异步快照 + 2% 热备机池 ETTR 与 ROI**：

主机内存异步快照 $`\delta_{\text{async}} = 0.10\text{ min}`$，理论最优 $`\tau^*_{\text{async}} = 5.90\text{ min}`$，取 $`\tau = 6.0\text{ min}`$：

$$\text{ETTR}_{\text{async+cold}} = \frac{\frac{6.0}{6.1}\times 180.0 - 3.0}{180.0 + 15.0} = 89.26\%, \qquad \text{ETTR}_{\text{async+warm}} = \frac{\frac{6.0}{6.1}\times 180.0 - 3.0}{180.0 + 5.0} = 94.08\%$$

2% 热备池需 $`\lceil 2{,}048 \times 0.02 \rceil = 41`$ 节点（328 卡），有效算力净增与 ROI：

$$\Delta N_{\text{eff}} = 16{,}384 \times (0.9408 - 0.7253) = 3{,}531.3\text{ 张 GPU}, \qquad \text{ROI} = \frac{3{,}531.3}{328} = 10.77\times$$

3. **单卡慢节点木桶税与弹性踢卡盈亏线**：

单步 $`4.0\text{ s} \to 5.6\text{ s}`$ 使吞吐跌至 $`71.43\%`$，浪费 $`w = 28.57\%`$，折合 $`4{,}681.1`$ 张 GPU 空转。热换总代价 $`C_{\text{swap}} = R_{\text{warm}} + \tau/2 = 5.0 + 3.0 = 8.0\text{ min}`$：

$$T_{\text{be}} = \frac{C_{\text{swap}}}{w} = \frac{8.0}{0.2857} = 28.0\text{ min}$$

```text
# spec/calc/10.py --json -> drill_1 复算输出
Sync: 60m -> 72.53% (11,882.9 eff GPUs), 5m -> 56.41%, opt 29.86m (Daly 30.89m) -> 76.22%
Async (delta=0.10m, tau=6.0m): R=15m -> 89.26%; R=5m (warm spare) -> 94.08% (15,414.2 eff GPUs)
Spares: 41 nodes (328 GPUs) -> +3,531.3 eff GPUs (ROI = 10.77x)
Straggler (+40% step): throughput=71.43%, wasted=4,681.1 GPUs, kick-out break-even=28.0 min
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| ETTR 瓶颈建模 | 否决 5 分钟同步写，用 Young 公式估算约 30 分钟同步周期。 | 算出同步最优仅 76.22% 无法达标，提出主机内存异步快照方案。 | 拆清停顿与重启双约束，证明无热备仅 89.26%，给出异步加 2% 热备的 94.08% 闭环解。 |
| 备机经济学与扩展 | 定性说明预留备机可缩短等待调度时间、加快故障恢复。 | 对比 41 台备机 2% 占比与训练提速收益，支持热备池立项。 | 量化 328 备卡换回 3,531.3 有效卡（10.77x ROI），预判 65K 卡 PFS 读风暴并设计对等内存恢复。 |
| 慢卡木桶与 SDC | 通过 NCCL 屏障等待与 DCGM 频率定位慢卡并手工摘除。 | 算出 1 张慢 40% 的卡浪费 28.57%（4,681.1 卡空转），反对等到次日维护窗。 | 推导 28.0 分钟自动踢卡盈亏线，强制坏卡进 Quarantine 跑黄金张量 SDC 复测后再回流。 |

### 致命反模式

- **反模式 1：把精力耗在死调同步 Checkpoint 周期以期跨过 92% 红线**。在 3 分钟写停顿与 15 分钟冷重启下，同步路线的数学极限锁死在 76.22%，脱离异步落盘与热备机池的任何参数微调均无济于事 [[2]](https://doi.org/10.1016/j.future.2004.11.016)。
- **反模式 2：启用异步快照却不加单飞互斥锁与主机内存门禁**。一旦 PFS 短暂抖动令后台刷盘超 6 分钟，重叠触发的 `async_save` 会瞬间耗尽宿主机锁页 DRAM 触发 OOM，或导致多线程通信原语交错死锁 [[6]](https://docs.pytorch.org/docs/stable/distributed.checkpoint.html)。
- **反模式 3：按微服务直觉容忍轻微降频慢卡「等白天窗口再换」**。强同步训练里 1 张慢卡等效关停 4,681 张正常 H100，容忍 8 小时白烧 37,449 卡时，远超 8 分钟热换成本 [[1]](https://arxiv.org/abs/2407.21783) [[3]](https://arxiv.org/abs/2402.15627)。

### 回归 SRE 正传

- [AI-07｜检查点编排与有效训练时间算术：最优周期、异步持久化、恢复风暴与 ETTR 优化](https://zyaochen.github.io/sre-ai-infra/07-checkpoint-orchestration-ettr/)：深入推导 Young/Daly 模型、两阶段异步持久化与恢复风暴治理。
- [AI-05｜大规模分布式训练容错：NCCL 挂起、弹性重配置、健康预检与坏卡自动隔离](https://zyaochen.github.io/sre-ai-infra/05-distributed-training-fault-tolerance/) 与 [AI-06｜掉队节点、降频与静默数据损坏：木桶效应放大、SDC 检出与在线巡检](https://zyaochen.github.io/sre-ai-infra/06-stragglers-silent-corruption/)：落地慢节点定界、自动踢卡与 SDC 巡检。
- [CTL-19｜训练作业控制：慢节点检测、Checkpoint 间隔的 Young/Daly 公式与自动重启预算](https://zyaochen.github.io/sre-control/19-training-job-control/) 与 [FAC-18｜GPU 机群硬件故障统计：公开训练报告中的中断来源、故障率与备机比例](https://zyaochen.github.io/sre-facility/18-gpu-fleet-hardware-failures/)：对照硬件故障统计与备机比例建模。

---

## 演练 2 · 无损以太网 RoCEv2 PFC 死锁与单链路劣化拖垮全通信组：微秒反压与重传陷阱

### 场景与约束简报

以下为本次 AI 算力网络评审的推演场景与示意参数（所有数值均可由 `spec/calc/10.py` 复算）：

- **无损以太网拓扑**：4,096 卡集群（512 台 8 卡机，每台 8×400 Gbps RoCEv2）采用轨道优化 Clos [[8]](https://engineering.fb.com/2024/08/05/data-center-engineering/roce-network-distributed-ai-training-at-scale/)，64 台 128 口 Leaf（64 下行 + 64 上行）与 64 台 64 口 Spine 1:1 全互联。单口 $`C = 400\text{ Gbps} = 50\text{ GB/s}`$，载荷 4 KiB，最大帧 $`\text{MTU} = 4{,}200\text{ B}`$。AllReduce 与 MoE All-to-All [[10]](https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/index.html) 共用 Queue 3。
- **变更与异常**：网络侧为追求「零丢包」将 PFC XOFF 压低至 $`T_{\text{xoff}} = 1.5\text{ MiB}`$，却保留 ECN [[9]](https://datatracker.ietf.org/doc/html/rfc3168) $`K_{\min} = 2.0\text{ MiB}`$、$`K_{\max} = 6.0\text{ MiB}`$ [[7]](https://conferences.sigcomm.org/sigcomm/2015/pdf/papers/p523.pdf)，并关闭 PFC Watchdog。此后每逢 MoE 16:1 Incast，邻轨无关千卡作业瞬间卡死而大盘丢包为 0；另一次单条 Spine-Leaf 链路出现 $`10^{-4}`$ 丢包（BGP 全绿），令 4,096 卡通信步时暴涨数倍。
- **时延参数**：300 m 光纤加 FEC 与流水线反应 $`t_{\text{react}} = 6.0\ \mu\text{s}`$；DCQCN 闭环 RTT $`12.0\ \mu\text{s}`$；RoCEv2 Go-Back-N RTO $`t_{\text{rto}} = 4.0\text{ ms}`$。

![XOFF 低于 ECN 起点会让 PFC 在 2.1 微秒内越过 DCQCN 并沿三跳锁死无关通信组](assets/10-ai-training-inference-agents/fig-03.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「MoE 一跑 All-to-All，隔壁完全不共享 GPU 与 Leaf 口的千卡作业就 NCCL 超时卡死。交换机大盘丢包率为 0，全网带宽利用率跌到 8%。你前 5 分钟先查哪三组硬件计数器，当场下哪两条止血指令？」
- **常见卡点**：熟悉 TCP 排障的工程师见到「零丢包 + 吞吐归零」容易误判为应用死锁或驱动异常，忽视无损以太网里零丢包叠加静默恰恰是 PFC PAUSE 风暴与受害流阻塞（Victim Flow）的典型指纹 [[7]](https://conferences.sigcomm.org/sigcomm/2015/pdf/papers/p523.pdf)。
- **观测信号与第一动作**：
  1. 锁定三组计数器：交换机与 NIC 的 `rx_prio3_pause`/`tx_prio3_pause` 及占空比（回溯反压根端口）；交换机 `ecn_marked_packets` 与网卡 CNP 计数（坐实 ECN=0、PFC 暴增）；光模块 DOM 光功率、Pre-FEC BER 与 CRC 错包。
  2. 第一动作双轨止血：立刻重开 PFC Watchdog（`detection_time = 200 ms`，`restoration_time = 400 ms`，动作 `drop`）打破死锁；同步下调 ECN 区间（$`K_{\min} = 256\text{ KiB}`$、$`K_{\max} = 1{,}024\text{ KiB}`$、$`T_{\text{xon}} = 1{,}024\text{ KiB}`$、$`T_{\text{xoff}} = 2{,}048\text{ KiB}`$），把控速权交还 DCQCN。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「网络架构师追问三个数字：第一，XOFF 只比 K_min 低 0.5 MiB，为何能让 DCQCN 彻底失效并在不到 0.1 ms 内波及邻轨？第二，把 XOFF 调到 2.0 MiB 时每端口至少要留多少无损 Headroom？第三，单条链路万分之一（$`10^{-4}`$）丢包在 Web 集群里毫无感知，为何在 RoCEv2 上必须秒级摘链？」
- **方案对照**：
  - 微秒尺度失配与三跳扩散：16:1 Incast 净入队 $`750\text{ GB/s}`$，2.10 μs 即填满 1.5 MiB（远快于 12.0 μs DCQCN RTT）。$`T_{\text{xoff}} < K_{\min}`$ 令交换机未打 ECN 标即发最长 83.88 μs PAUSE 帧，发送端无 CNP 降速，解停复炸；上游 31.46 μs/跳，三跳 94.37 μs 冻死邻轨。调正 $`K_{\min} = 256\text{ KiB}`$ 后 0.35 μs 标 ECN，按 6.0 μs 反应时间（最小在途 304.2 KB）取 2 倍余量定 640.0 KiB Headroom。
  - Go-Back-N 5.88 倍劣化：16 MiB 分块（4,096 包，健康 0.336 ms）在 $`10^{-4}`$ 丢包下损块率 33.61%，期望 0.4096 次 4.0 ms RTO 把耗时拖至 1.974 ms（慢 5.88 倍）。同步通信等待最慢 ECMP 路径，一根脏光纤拖垮 4,096 卡 [[8]](https://engineering.fb.com/2024/08/05/data-center-engineering/roce-network-distributed-ai-training-at-scale/)，须按 Pre-FEC BER > $`10^{-6}`$ 自动摘链。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「即便参数全调准，5 元组 ECMP 静态哈希加全局 PFC 在万卡 MoE 场景下仍会遇到大象流极化与跨轨反压隐患。未来两年网络架构该怎么演进？」
- **根治架构**：
  - 逐包喷洒（Packet Spraying）与乱序容忍（Selective Repeat / UEC）：用交换机自适应路由 / 逐包喷洒把少量 400G 大象流摊平到 64 条 Spine 上行，并在网卡侧启用乱序接收与选择性重传，从传输层根治 Go-Back-N 劣化并削弱对全局 PFC 的强依赖 [[8]](https://engineering.fb.com/2024/08/05/data-center-engineering/roce-network-distributed-ai-training-at-scale/)。
  - 轨道亲和与多业务队列物理分池：确保 DP AllReduce 尽量在同 Rail 单跳 Leaf 内闭环，并将集合通信、Checkpoint 存储写入与推理 KV 传输拆进不同 DSCP/TC 队列，禁止存储突发倒灌计算网。
  - 光层预测性自动引流：建立秒级 OSFP DOM 与 Pre-FEC/Post-FEC BER 遥测，劣化初期即由控制面自动下发 BGP Graceful Shutdown 移出 ECMP 转发组并派单清洁更换。

### 信封背面算术

以下公式与 `spec/calc/10.py` 中 `drill_2_rocev2_pfc_deadlock()` 实跑结果逐位一致。

1. **400G 端口最小无损 Headroom**（$`C = 50\text{ GB/s}`$，$`t_{\text{react}} = 6.0\ \mu\text{s}`$，$`\text{MTU} = 4{,}200\text{ B}`$）：

$$H_{\min} = C \cdot t_{\text{react}} + \text{MTU} = 50\text{ GB/s} \times 6.0\ \mu\text{s} + 4.2\text{ KB} = 304.2\text{ KB}$$

计入芯片缓冲粒度与微突发 2 倍安全余量，工程下限锁定为 $`640.0\text{ KiB}`$。

2. **16:1 Incast 填满时长、PAUSE 时间片与三跳传播**：

净入队速率 $`R_{\text{fill}} = 15 \times 50 = 750\text{ GB/s}`$，填满 $`T_{\text{xoff}} = 1.5\text{ MiB} = 1{,}572{,}864\text{ B}`$ 仅需：

$$t_{\text{fill,xoff}} = \frac{1{,}572{,}864}{750 \times 10^9} = 2.10\ \mu\text{s} \ll 12.0\ \mu\text{s}\;(\text{DCQCN RTT})$$

400 Gbps 下 1 PAUSE quantum（512 bit）为 $`1.28\text{ ns}`$，满额 65,535 quanta 停顿 $`t_{\text{pause,max}} = 83.88\ \mu\text{s}`$；上游单跳以 50 GB/s 灌满 1.5 MiB 耗时 $`31.46\ \mu\text{s}`$，三跳传播：

$$t_{\text{3-hop}} = 3 \times 31.46 = 94.37\ \mu\text{s}$$

正确阶梯 $`K_{\min} = 256\text{ KiB} < K_{\max} = 1{,}024\text{ KiB} < T_{\text{xoff}} = 2{,}048\text{ KiB}`$ 下，突发在 $`0.35\ \mu\text{s}`$ 即打上首批 ECN 标。

3. **单链路 $`10^{-4}`$ 丢包的 Go-Back-N 劣化**：

16 MiB 分块含 $`N_{\text{pkt}} = 4{,}096`$ 个 4 KiB 报文，健康耗时 $`t_{\text{healthy}} = 0.336\text{ ms}`$，RTO $`4.0\text{ ms}`$：

$$P_{\text{loss}} = 1 - (1 - 10^{-4})^{4096} = 33.61\%, \qquad \mathbb{E}[N_{\text{rto}}] = 0.4096$$

$$t_{\text{degraded}} = 0.336 + 0.4096 \times 4.0 = 1.974\text{ ms}\;(5.88\times\text{ 降速})$$

```text
# spec/calc/10.py --json -> drill_2 复算输出
Headroom min=304.2 KB (safe >= 640.0 KiB) @ 400G, t_react=6.0 us
16:1 Incast (750 GB/s): hits 1.5 MiB XOFF in 2.10 us (< 12.0 us DCQCN RTT); K_min=256 KiB marks in 0.35 us
PFC max PAUSE=83.88 us (1.28 ns/quantum); 3-hop backpressure=94.37 us (31.46 us/hop)
Single 1e-4 loss link on 16 MiB (4,096 pkts): P_loss=33.61%, E[RTO]=0.4096 -> 0.336 ms to 1.974 ms (5.88x slower)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 无损反压定界 | 识别零丢包卡死源于 PFC 反压，查 PAUSE 计数并重开 Watchdog。 | 定位 XOFF < K_min 导致 ECN/CNP 为零、架空 DCQCN，重建正确阈值阶梯。 | 手算 2.10 μs 击穿 XOFF（远快于 12 μs RTT）、94.37 μs 三跳传播与 640 KiB Headroom 下限。 |
| 灰链路重传算术 | 知道 RoCEv2 畏惧丢包，排查光功率与 CRC 错包定位脏光纤。 | 解释 Go-Back-N 重传对微小丢包的高敏性，主张立即摘除万分之一丢包链路。 | 推导 4,096 包块 33.61% 损块率与 5.88 倍降速，设计基于 Pre-FEC BER 的自动 BGP 引流闭环。 |
| 队列隔离与演进 | 提出把不同训练或存储业务拆入独立 QoS 队列避免互扰。 | 用轨道优化隔离跨 Spine 流量，分离集合通信与 Checkpoint 存储无损队列。 | 规划 Packet Spraying + 网卡乱序接收/选择性重传（UEC 方向），摆脱 ECMP 极化与全局 PFC 脆性。 |

### 致命反模式

- **反模式 1：以「零丢包」为单一目标关闭 PFC Watchdog 并压低 XOFF**。永不丢包意味着允许一个异常网卡用 PAUSE 帧把全网无限期冻死；Watchdog 是把全网死锁降级为单流重传的保险丝，生产禁止关闭 [[7]](https://conferences.sigcomm.org/sigcomm/2015/pdf/papers/p523.pdf)。
- **反模式 2：将集合通信与 Checkpoint 存储写入放进同一 PFC 队列**。数千节点快照突发在存储侧引发的背压会沿无损队列倒灌计算交换机，制造难以归因的周期性训练毛刺。
- **反模式 3：只按 Link Up/Down 与分钟级均值丢包监控 400G 光链路**。$`10^{-4}`$ 丢包在常规均值图上几乎为零，却在 Go-Back-N 下将分块拖慢 5.88 倍 [[8]](https://engineering.fb.com/2024/08/05/data-center-engineering/roce-network-distributed-ai-training-at-scale/)，必须把 Pre-FEC BER 抬升直接接入自动摘链。

### 回归 SRE 正传

- [NET-19｜RDMA 与无损以太网：InfiniBand、RoCEv2、PFC 死锁、DCQCN 与轨道优化拓扑](https://zyaochen.github.io/sre-network/19-rdma-rocev2-pfc/)：系统拆解 DCQCN 状态机、Headroom 算术、PFC 死锁与 Watchdog 调优。
- [NET-18｜AI 负载改写网络：集合通信原语、同步屏障与 Scale-Up/Scale-Out 双平面](https://zyaochen.github.io/sre-network/18-ai-collective-traffic/) 与 [NET-20｜万卡集群网络演进与运维：包喷洒、UEC、PD 分离 KV 网络、光模块闪断与慢节点定位](https://zyaochen.github.io/sre-network/20-gpu-fabric-sre/)：深入包喷洒、乱序接收与灰链路隔离。
- [OBS-18｜万卡硬件与通信遥测：DCGM SM 有效利用率、毫秒级功率/PFC 微突发高频采样与训练慢节点（Straggler）定位](https://zyaochen.github.io/sre-observability/18-gpu-rdma-hardware-telemetry/)：建立微秒突发与光层误码高频遥测基线。

---

## 演练 3 · 大模型推理 KV Cache 显存碎片、长短上下文混布与 PD 分离过载：计算与访存的双墙博弈

### 场景与约束简报

以下为本次在线大模型推理评审的推演场景与示意参数（所有数值均可由 `spec/calc/10.py` 复算）：

- **模型与规格**：70B 稠密模型（$`L = 80`$、GQA $`n_{\text{kv}} = 8`$、$`d_{\text{head}} = 128`$、BF16 $`b = 2\text{ B}`$），单实例 4×80 GiB H100（TP=4，320 GiB HBM），权重与运行时占 160 GiB，净 KV 池 $`M_{\text{kv}} = 160.0\text{ GiB}`$。有效算力 $`2{,}000\text{ TFLOPS}`$，Decode（Batch=64）单步 30 ms。
- **流量与 SLO**：32 实例（128 卡），TTFT P99 $`\le 1{,}500\text{ ms}`$、TPOT P99 $`\le 50\text{ ms}`$。日常 90% 2K 短对话 + 10% 32K 长文；高峰 $`\lambda = 40\text{ req/s}`$，均值 $`L_{\text{in}} = 4{,}096`$、$`L_{\text{out}} = 512`$。
- **冲突**：旧引擎按 32K 连续预留仅 16 并发；换 PagedAttention 后长文进入阻塞短对话超 2 秒，长请求涨至 25% 更引发 KV 抢占抖动；团队欲静态拆成 16P:16D，但跨机仅有 25 Gbps VPC 网卡。

![大模型推理高并发演化是从消除 KV 碎片到解耦计算访存的逐级破壁](assets/10-ai-training-inference-agents/fig-04.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「长文档占比刚涨到 25%，集群零 OOM、GPU 利用率 98%，但流式打字频繁卡住 2–3 秒，TPOT P99 飙到 2,300 ms，有效生成吞吐腰斩。你前 5 分钟看引擎哪三个指标定界，立刻下什么止血配置？」
- **常见卡点**：初级工程师见 GPU 98% 利用率便喊扩容，或误判为网关流式缓冲卡顿，未区分「算力密集型长 Prefill 阻塞访存密集型 Decode」与「KV 显存溢出后不断踢出活跃序列再重算 Prefill 的空转」 [[11]](https://arxiv.org/abs/2309.06180) [[13]](https://arxiv.org/abs/2403.02310)。
- **观测信号与第一动作**：
  1. 锁定三组指标：`kv_cache_usage_perc` 与每秒抢占次数 `num_preemptions_total`（区分 Recompute 与 Swap，10 GiB 单条序列经 PCIe 换出同样阻塞数百毫秒）；按是否含长 Prefill 拆分的单步迭代延迟（确认 2,293.8 ms 毛刺来源）；排队长度与输入长度分桶。
  2. 第一动作三管齐下：立即在引擎启用 Chunked Prefill（如 `max_num_batched_tokens = 1,024`–`2,048` [[13]](https://arxiv.org/abs/2403.02310)），把 32K Prompt 切块穿插在 Decode 之间，立刻消除 2 秒卡顿；开启 85% KV 水位准入保护切断抢占重算循环；并将 32K 长文路由隔离到独立实例子池保住 90% 短对话体验。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「现场用硬数字回答三个评审问题：第一，PagedAttention 相比连续预留省出几倍并发？第二，现有 25 Gbps 网卡能否撑住 32 实例做 PD 分离，传一条 32K KV 要多久？第三，即便将来上了 400G RDMA，若平均输入翻倍至 8K、输出减半至 256，静态 16P:16D 会怎样？」
- **方案对照**：
  - PagedAttention 收益：320.0 KiB/tok、160 GiB 池容 524,288 Token。连续预留每槽 10.0 GiB 仅 16 并发（84.38% 碎片）；16-Token 页块碎片 0.16%，有效并发升 6.38x 至 102 路 [[11]](https://arxiv.org/abs/2309.06180)。
  - 否决 25G 网卡 PD 分离：40 RPS × 4,096 tok/s 需 50.0 GiB/s（429.50 Gbps）跨池 KV 带宽，16 台 P 节点均摊 26.84 Gbps 直接击穿 25G 网卡；单条 32K KV（10 GiB）走 25G 需 3,436.0 ms（2.3x 击穿 TTFT），400G RDMA 仅 214.7 ms [[12]](https://arxiv.org/abs/2401.09670)。
  - 静态配比漂移：输入翻倍至 8K、输出减半至 256 时需求偏移至 31P : 7D，静态 16P 负载 191.1% 雪崩。短期无 RDMA 走 Chunked Prefill + 长短隔离；上 400G RDMA 后改动态角色弹性 PD 池 [[14]](https://arxiv.org/abs/2407.00079)。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「多轮 Agent 与代码仓 RAG 里 80% 前缀重复，如何把 KV Cache 升级为跨机复用池，并防止 Prefix-Aware 路由把热点前缀对应的单台实例打爆？」
- **根治架构**：
  - HBM → Host DRAM → RDMA 分级 KV 池：参照 Mooncake 架构 [[14]](https://arxiv.org/abs/2407.00079)，冷前缀异步卸载至主机内存与分布式 RDMA 池，新请求直接复用前缀块仅算增量后缀。
  - 水位熔断 Prefix-Aware 路由：前缀匹配叠加 80% KV 水位与队列熔断，主副本过热时自动溢出到次优空闲机并经 RDMA 拉取共享块或就地重算，避免超级热点打穿单机。
  - 输入 Token 与 KV 块双桶限流：淘汰纯 QPS 限流，按真实算力与显存消耗实施租户级成本加权准入。

### 信封背面算术

以下公式与 `spec/calc/10.py` 中 `drill_3_inference_kv_pd()` 实跑结果逐位一致。

1. **单 Token KV、池容量与并发对比**：

$$s_{\text{kv}} = 2 \times 80 \times 8 \times 128 \times 2\text{ B} = 327{,}680\text{ B} = 320.0\text{ KiB/tok}$$

$$N_{\text{tok,max}} = \frac{160 \times 1{,}024 \times 1{,}024}{320.0} = 524{,}288\text{ tokens}$$

日常混合均值 $`5{,}120`$ Token（$`1.5625\text{ GiB}`$），32K 预留单槽 $`10.0\text{ GiB}`$：
- 连续预留：16 并发，有效利用率 $`15.62\%`$（碎片浪费 $`84.38\%`$）[[11]](https://arxiv.org/abs/2309.06180)；
- PagedAttention（块 16 Token，尾块均损 8 Token，碎片 $`0.16\%`$）：$`\lfloor 524{,}288 / 5{,}128 \rfloor = 102`$ 并发（$`6.38\times`$）。

2. **长 Prefill 阻塞与长文浪涌 KV 溢出**：

$$t_{\text{prefill,32K}} = \frac{2 \times 70\text{B} \times 32{,}768}{2{,}000\text{ TFLOPS}} = 2{,}293.8\text{ ms}\;(45.88\times\text{ 于 }50\text{ ms TPOT SLO})$$

25% 长请求浪涌在 Batch=64 下平均长度升至 $`9{,}728`$ Token，需 $`622{,}592`$ Token（占池 $`118.75\%`$），诱发抢占重算。

3. **PD 分离配比、KV 网络墙与负载漂移**（$`\lambda = 40\text{ req/s}`$，$`L_{\text{in}} = 4{,}096`$，$`L_{\text{out}} = 512`$，75% 安全线）：
- Prefill：需求 $`163{,}840\text{ tok/s}`$，单机安全吞吐 $`10{,}714.3\text{ tok/s}`$ → 需 16 台；
- Decode：需求 $`20{,}480\text{ tok/s}`$，单机安全吞吐 $`1{,}600.0\text{ tok/s}`$ → 需 13 台（共 29 $`\le 32`$）；
- 跨池 KV 带宽与单条 32K（85.90 Gb）传输：

$$B_{\text{kv}} = 163{,}840 \times 320\text{ KiB/s} = 50.0\text{ GiB/s} = 429.50\text{ Gbps}\;(\text{每 P 节点 }26.84\text{ Gbps})$$

$$t_{\text{xfer,25G}} = 3{,}436.0\text{ ms}, \qquad t_{\text{xfer,400G}} = 214.7\text{ ms}$$

输入翻倍至 8K、输出减半至 256 时，需求漂移至 31P : 7D，静态 16P 负载达 $`191.1\%`$。

```text
# spec/calc/10.py --json -> drill_3 复算输出
KV=320.0 KiB/tok, 160 GiB pool=524,288 tok
Contig (32K)=16 req (15.62% util, 84.38% waste) vs Paged (blk=16)=102 req (6.38x, 0.16% waste)
32K Prefill=2,293.8 ms (45.88x TPOT SLO); 25% long burst @batch64=622,592 tok (118.75% pool -> thrash)
PD (40 RPS, 4K/512): 16P:13D, KV net=50.0 GiB/s (429.50 Gbps, 26.84 Gbps/P); 32K xfer=3,436.0 ms @25G vs 214.7 ms @400G
Workload shift (8K/256): needs 31P:7D (static 16P hits 191.1% safe load)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| KV 显存碎片算术 | 提出用 PagedAttention 替代连续预留，定性解释碎片浪费。 | 算出 320 KiB/tok、52.4 万 Token 池与 16 vs 102（6.38x）并发差。 | 推导 25% 长请求浪涌引发 118.75% 溢出与抢占重算亚稳态，落地 85% 水位准入与 Token/KV 双桶限流。 |
| 混布阻塞治理 | 识别 2 秒停顿源于长 Prompt 占满算力，主张分池或限流。 | 开启 Chunked Prefill 切分 32K Prompt 并隔离超长文实例子池。 | 量化 32K Prefill 2,293.8 ms（45.88x TPOT），权衡 Chunk 粒度在 MFU 与尾延迟间的拐点。 |
| PD 分离与演进 | 知道 PD 分离解耦算力与访存，对跨机网络带宽有要求。 | 算出 16P:13D 配比与 429.5 Gbps 流量，否决 25G 网卡硬上 PD。 | 算出 25G 传 10 GiB 需 3,436 ms 破 TTFT（对比 400G 214.7 ms），设计防 31P:7D 漂移的动态角色池与分级 KV 复用。 |

### 致命反模式

- **反模式 1：无视网卡速率盲目跟风落地 PD 分离**。25 Gbps 网卡传输 10 GiB KV 耗时 3.44 秒，直接击穿 TTFT SLO [[12]](https://arxiv.org/abs/2401.09670)。
- **反模式 2：混布池只按 QPS 限流且忽视 KV 抢占计数**。显存过载后引擎把 98% 算力耗在反复 Recompute 抢占，GPU 利用率假绿而有效生成率归零。
- **反模式 3：静态写死 P:D 配比且无混合溢出池**。业务输入输出比翻倍即把 P 池逼至 191.1% 排队，同时半数 D 池闲置 [[14]](https://arxiv.org/abs/2407.00079)。

### 回归 SRE 正传

- [AI-09｜推理服务的排队论与显存动力学：Continuous Batching、抢占抖动与重尾输出尾延迟](https://zyaochen.github.io/sre-ai-infra/09-inference-queueing-kv-memory/)：详解 PagedAttention、抢占重算亚稳态与 Chunked Prefill。
- [AI-10｜Prefill 与 Decode 分离部署：PD 池配比算术、KV 传输拥塞与异构卡型分工](https://zyaochen.github.io/sre-ai-infra/10-prefill-decode-disaggregation/) 与 [AI-11｜KV Cache 分级复用与 Prefix-Aware 路由：RadixAttention、多级卸载与热键倾斜](https://zyaochen.github.io/sre-ai-infra/11-kv-cache-prefix-routing/)：落地动态 PD 配比与防倾斜前缀路由。
- [DATA-20｜向量检索索引与推理 KV 存储池：HNSW/DiskANN 内存算术、过滤召回退化与跨机分布式 KV 缓存池](https://zyaochen.github.io/sre-data/20-vector-db-kv-store/)：深入跨机分布式 KV 池规划。

---

## 演练 4 · 百 GB 权重冷启动扩容与量化/路由变更静默精度退化门禁：速度墙与统计盲区

### 场景与约束简报

以下为本次大模型弹性扩容与发布质量门禁评审的推演场景与示意参数（所有数值均可由 `spec/calc/10.py` 复算）：

- **冷启动瓶颈**：70B BF16 权重加镜像 $`W = 140.0\text{ GiB}`$（存量 20 台），突发需扩 $`M = 40`$ 台（共 $`5{,}600\text{ GiB}`$）。当前直连中心对象存储拉取，共享出口 $`B_{\text{reg}} = 40\text{ Gbps}`$，落盘后初始化 $`t_{\text{init}} = 45.0\text{ s}`$。
- **量化与静默退化**：拟切 FP8（70 GiB）并升内核，TTFT 降至 520 ms、5xx 仅 0.02%，跑 100 条烟测即申全量。对照 2025 年 Anthropic 三起绕过 5xx 的静默事故 [[17]](https://www.anthropic.com/engineering/a-postmortem-of-three-recent-issues)，本场景 FP8 截断令代码/JSON 通过率从 $`p_0 = 90.0\%`$ 暗跌至 $`p_1 = 88.0\%`$（-2.0 pp）。
- **约束**：高峰 80 RPS，金丝雀 5%（4 RPS）× 25% 自动单测 = 1.0 eval/s。要求 40 机冷启动 < 60 s，并以 $`\alpha = 0.05`$、80% 功效拦截 $`\ge 2.0`$ pp 退化。

![百 GB 权重扩容靠 P2P 破 20 分钟墙，静默退化门禁靠大样本序贯检验与 KL 探针](assets/10-ai-training-inference-agents/fig-05.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「流量涌入 3 分钟后 40 个新 Pod 全卡在 `Init:PullingModel`，40 Gbps 出口打满，HPA 又弹了第二波 40 个 Pod 抢带宽；同时大客户报 FP8 灰度偶发畸形 JSON 但监控全绿。前 5 分钟怎么止住惊群并快速验证 FP8 是否数值漂移？」
- **常见卡点**：传统运维容易调大拉取重试雪上加霜；面对 5xx 仅 0.02% 的质量投诉则陷入等客户复现或手试几条提示词的低效拉扯。
- **观测信号与第一动作**：
  1. 锁定信号：对象存储出口带宽/503、Init 下载速率与 HPA 扩容波次；按模型版本、内核哈希与节点分桶的 JSON 解析失败率、提前 EOS 比例与黄金题偏移。
  2. 第一动作：冻结 HPA 并撤销第二波 40 个 Pending Pod，集中 40 Gbps 喂给首批节点；对 FP8 与 BF16 并行跑 50 道确定性黄金探针比对 Top-K Logprob KL 散度，秒级坐实漂移并切回 0% [[17]](https://www.anthropic.com/engineering/a-postmortem-of-three-recent-issues)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「团队反驳三点：第一，直接把对象存储出口买到 400 Gbps 不就解决冷启动了吗？第二，100 条冒烟测试半年没报错，凭什么要跑 64 分钟、7,678 条样本？第三，每 10 分钟偷看一次固定 p 值提前放行行不行？」
- **方案对照**：
  - 中心扩带宽 vs P2P 直载：5,600 GiB 走 40 Gbps 需 1,202.6 s 拉取 + 45 s 初始化 = 20.79 分钟；十倍扩至 400 Gbps 仍需 165.3 s 且日常闲置。改用 CNCF Dragonfly 类 P2P [[16]](https://d7y.io/)（20 热节点经 100G 东西向网卡做种，单端 8.0 GiB/s，17.5 s 拉齐）叠加 ServerlessLLM 内存直载（15.0 s [[15]](https://arxiv.org/abs/2401.14351)），冷启动压至 32.5 s（38.39x；FP8 70 GiB 仅 23.75 s）。
  - 统计功效与偷看陷阱：检出 90%→88%（-2.0 pp，$`\alpha=0.05`$，80% 功效）需 3,839 样本/组（共 7,678 条，63.98 min）。百条烟测标准误 0.0442，功效仅 6.58%（漏报 93.42%）。12 次朴素偷看将 Sidak 假阳性上界推至 45.96%，必须改用随时有效序贯检验 mSPRT [[18]](https://arxiv.org/abs/1512.04922)。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「除了量化，线上还存在单卡静默硬件错、上下文误路由与编译器缺陷。长期如何搭建绕不过去的发布与运行态质量免疫体系？」
- **根治架构**：
  - 本地 NVMe 权重热缓存 + 缓存感知调度 + SHA-256 不可变校验：优先把扩容 Pod 落到已缓存权重的宿主机 [[15]](https://arxiv.org/abs/2401.14351)，加载前强制校验分片哈希防半截权重上线。
  - 双层正交门禁（50 题快探针 + 小时级 mSPRT）：分钟级确定性 Logprob KL 探针纳入 CI 准入并每 5 分钟逐卡逐路由巡检；小时级影子流量用 mSPRT 盯紧单测通过率、JSON 合法率与工具调用合规率 [[18]](https://arxiv.org/abs/1512.04922)。
  - 四维正交变更隔离：禁止将「权重量化」「推理引擎」「CUDA/编译器」「网关路由」打包同发，每条 Trace 透传四元组版本指纹以支持 2 分钟归因与一键回退 [[17]](https://www.anthropic.com/engineering/a-postmortem-of-three-recent-issues)。

### 信封背面算术

以下公式与 `spec/calc/10.py` 中 `drill_4_coldstart_silent_eval()` 实跑结果逐位一致。

1. **40 × 140 GiB（5,600 GiB）冷启动耗时**（$`1\text{ GiB} = 8.5899\text{ Gb}`$）：

$$t_{\text{cold,central}} = \frac{5{,}600 \times 8.5899}{40} + 45.0 = 1{,}202.6 + 45.0 = 1{,}247.6\text{ s}\;(20.79\text{ min})$$

$$t_{\text{cold,p2p}} = \frac{140.0}{8.0} + 15.0 = 17.5 + 15.0 = 32.5\text{ s}\;(38.39\times\text{ 提速；FP8 70 GiB 仅 }23.75\text{ s})$$

2. **-2.0 pp 退化的样本量、百条功效与偷看膨胀**（$`z_{0.975} = 1.9600`$，$`z_{0.80} = 0.8416`$，$`V = 0.09 + 0.1056 = 0.1956`$）：

$$n = \left\lceil \frac{(1.9600 + 0.8416)^2 \times 0.1956}{0.02^2} \right\rceil = 3{,}839\text{ /组}\;(\text{共 }7{,}678\text{ 条，1 eval/s 需 }63.98\text{ min})$$

$$n = 100 \implies \text{SE} = \sqrt{\frac{0.1956}{100}} = 0.0442, \qquad \text{Power}_{100} = \Phi\!\left(\frac{0.02}{0.0442} - 1.9600\right) = 6.58\%\;(\text{漏报 }93.42\%)$$

12 次朴素偷看独立 Sidak 假阳性上界为 $`1 - 0.95^{12} = 45.96\%`$，必须以 mSPRT 替代 [[18]](https://arxiv.org/abs/1512.04922)。

```text
# spec/calc/10.py --json -> drill_4 复算输出
Cold-start (40 x 140 GiB = 5,600 GiB): Central 40G=1,247.6 s (20.79 min) vs P2P=32.5 s (38.39x); FP8 P2P=23.75 s
Eval gate (0.90 -> 0.88, -2.0 pp): n=3,839/arm (7,678 total), 63.98 min @ 1.0 eval/s
Smoke test (n=100): SE=0.0442, Power=6.58%, Miss=93.42%; 12 naive peeks Sidak FPR ceiling=45.96%
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 冷启动权重扩容 | 识别 40 台回源撑爆 40G 出口，提出缓存或 P2P。 | 算出 20.79 分钟拉取墙与 HPA 惊群，切 P2P 并锁单波扩容步长。 | 组合 P2P 做种（17.5 s）+ 内存直载（32.5 s，38.39x）+ 缓存感知调度与 SHA-256 校验。 |
| 静默退化门禁 | 明白量化可绕过 5xx，反对仅靠 100 条烟测放量。 | 指出百条样本噪音大，拉长灰度并接入自动化代码/JSON 在线评测。 | 手算 3,839/组门槛（63.98 min）与 93.42% 漏报率，用 50 题 Logprob KL 探针 + mSPRT 根治偷看（45.96% 上界）。 |
| 全栈质量免疫 | 建议量化与引擎升级拆开发布便于回滚。 | 要求链路追踪打全模型、内核与节点版本标签辅助归因。 | 制定四维正交变更纪律加每 5 分钟逐卡黄金探针巡检，拦截坏卡、编译错与误路由。 |

### 致命反模式

- **反模式 1：拿微服务 15 秒 HPA 周期驱动百 GB 模型冷启动**。20.79 分钟回源窗口内 HPA 持续追加新波次，用几十倍并发彻底打死对象存储与集群带宽 [[15]](https://arxiv.org/abs/2401.14351)。
- **反模式 2：以 5xx 极低加「百条烟测」放行量化与内核升级**。5xx 对数值截断与路由失真全盲，百条烟测 93.42% 漏报率制造虚假绿灯 [[17]](https://www.anthropic.com/engineering/a-postmortem-of-three-recent-issues)。
- **反模式 3：高频偷看固定样本 p 值且无序贯校正**。多重检验推高假阳性引发狼来了，最终迫使团队绕过门禁 [[18]](https://arxiv.org/abs/1512.04922)。

### 回归 SRE 正传

- [AI-12｜大模型冷启动、权重分发与推理自动伸缩：数十 GB 镜像拉取、P2P/RDMA 加载与队列信号扩缩](https://zyaochen.github.io/sre-ai-infra/12-model-weight-distribution-scaling/)：拆解 P2P 分发、流水线直载与队列扩缩。
- [AI-15｜量化、推理引擎升级与线上质量漂移：FP8/INT4 数值退化、非确定性复现与发布评测门禁](https://zyaochen.github.io/sre-ai-infra/15-quantization-drift-eval-gates/) 与 [CTL-15｜金丝雀的统计判定：样本量与功效、SPRT 与 mSPRT 序贯检验、多重比较与偷看问题](https://zyaochen.github.io/sre-control/15-canary-sequential-testing/)：推导统计功效与 mSPRT 工程实现。
- [PM-22｜Anthropic 2025 静默劣化：上下文误路由、硬件异常与编译错误绕过 5xx 告警](https://zyaochen.github.io/outage-anatomy/22-anthropic-2025-silent-degrade/)：复盘三起绕过 5xx 的真实静默退化。

---

## 演练 5 · 生产 Ops Agent 自动修复与业务控制器共振的权限熔断：多环失稳与爆炸半径封顶

### 场景与约束简报

以下为本次生产 Ops Agent 准入评审的推演场景与示意参数（所有数值均可由 `spec/calc/10.py` 复算）：

- **集群与既有控制环**：核心服务 $`N = 200`$ Pod（20 节点），高峰基线利用率 $`\rho_0 = 65.0\%`$，安全线 $`\rho_{\text{safe}} = 80.0\%`$，单 Pod 重启恢复窗 $`T_{\text{rec}} = 90\text{ s}`$；集群已跑 HPA（15 s 采样）、Cluster Autoscaler 与 Rollout 控制器 [[23]](https://kubernetes.io/docs/concepts/architecture/controller/)。
- **Ops Agent 方案与故障**：新 Agent 获授命名空间 `kubectl` 写/删权限，仅靠 Prompt 约束「谨慎操作」，每 $`T_{\text{poll}} = 30\text{ s}`$ 见延迟 > 300 ms 即重启 15%（30 个）Pod。上游 DB 发生 45 s 锁毛刺（P99 50 → 450 ms）时，Agent 与 HPA 共振并冲击 API Server（与 2024 年 12 月 OpenAI K8s 控制面自锁同源 [[19]](https://status.openai.com/incidents/ctrsv3lwd797)）；未脱敏日志还引入间接提示词注入风险 [[21]](https://owasp.org/www-project-top-10-for-large-language-model-applications/)。

![生产 Ops Agent 必须靠控制面硬状态机与全局配额锁死爆炸半径](assets/10-ai-training-inference-agents/fig-06.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「上游数据库 45 秒毛刺在 14:01 就恢复了，业务却在 14:02 全站 503 且 `kubectl` 开始 429 超时。前 5 分钟靠哪三组信号抓出是自愈 Agent 打死了生产，第一刀怎么切？」
- **常见卡点**：值班人员习惯先查代码发布或再查数据库，忽略 K8s 审计日志里的自动化删除流；发现 Agent 失控后又试图发消息或改 Prompt 劝停，未从凭证层物理断电。
- **观测信号与第一动作**：
  1. 锁定信号：K8s Audit Log 按 ServiceAccount 聚合的 `delete pod`/`evict` 速率（立刻抓出 Agent 写风暴）；同时 `Terminating`/`ContainerCreating` 的不可用 Pod 总数叠加 HPA 扩容事件；API Server APF 队列与 etcd 写入延迟 [[19]](https://status.openai.com/incidents/ctrsv3lwd797)。
  2. 第一动作硬断电：直接触发带外 Break-Glass Kill Switch 吊销 Agent 写 Token（锁入 L0 只读态），同步暂停自动发布与限速 HPA，等在途 90 个 Pod 走完 90 秒恢复窗回归 200 Pod 安全水位 [[22]](https://sre.google/sre-book/automation-at-google/)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「团队申诉两点：第一，每次只重启 15%（30 Pod），剩 85% 够扛 65% 流量，怎么会崩？第二，换旗舰模型把单步准确率提到 99.5%（只错 0.5%），每天放开 20 次全自动写操作行不行？用硬数字击穿并给出精确配额。」
- **方案对照**：
  - Little 定律击穿 15% 幻觉：每 30 s 重启 30 Pod 撞上 90 s 恢复窗，3 批同时在途致 90/200 Pod（45.0%）下线，幸存 110 Pod 承接 1.82x 流量，利用率冲至 118.18% 崩盘。
  - 二项分布击穿 99.5% 幻想：日 20 次（月 600 次）写操作下，5% 误判令单日中招 64.15%、单月 100.00%（30 起）；即便 99.5% 准确率（0.5% 误判），月度误伤概率仍达 95.06%（3 起/月）[[20]](https://www.nist.gov/itl/ai-risk-management-framework)。
  - 精确硬配额：65% 守 80% 线允许总不可用上限 $`18.75\%`$（37 Pod）；扣留 10%（20 Pod）给自然故障/发布及缓冲后，Agent 硬顶为 5.0%（10 Pod 在途，速率数学上限 6.67/min，令牌桶锁 5 Pod/min + 180 s 冷却），最坏叠加（30 Pod 下线）幸存负载 76.47% $`\le 80\%`$。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「如何既保留 AI 提效，又杜绝多控制器共振并拦截日志/工单中的间接提示词注入？」
- **根治架构**：
  - L0–L3 权限下沉 IAM/RBAC 与 Admission 层：对齐 NIST AI RMF 与 OWASP Excessive Agency [[20]](https://www.nist.gov/itl/ai-risk-management-framework) [[21]](https://owasp.org/www-project-top-10-for-large-language-model-applications/)——L0 只读走独立低优 APF [[19]](https://status.openai.com/incidents/ctrsv3lwd797)；L1 单体可逆动作过全局令牌桶、PDB 与 120 s 自动回滚；L2 配置变更仅出 Dry-Run Diff 须人工签字；L3 破坏性、鉴权与控制面操作永久 Deny。
  - 共享互斥租约（Controller Lease）：Agent 与 HPA、Cluster Autoscaler、Rollout 接入同一互斥锁与统一不可用预算池，业务控制器活跃期 Agent 自动退回 L0 [[23]](https://kubernetes.io/docs/concepts/architecture/controller/)。
  - 强类型执行器与自动开路熔断：禁用 Shell 拼接防注入，出现 SLI 恶化、连续 2 次无效、触碰 PDB 或越权即撤销写 Token 开路，仅人类复核可复位 [[22]](https://sre.google/sre-book/automation-at-google/)。

### 信封背面算术

以下公式与 `spec/calc/10.py` 中 `drill_5_ops_agent_breaker()` 实跑结果逐位一致。

1. **无界 Agent 在途失能堆积（Little 定律）**：

$$N_{\text{down,inflight}} = 30 \times \frac{90}{30} = 90\text{ Pods}\;(45.0\%), \qquad \rho_{\text{surv}} = 65.0\% \times \frac{200}{110} = 118.18\% > 100\%$$

2. **高频自主写操作累积误伤概率**（日 20 次，月 600 次）：

$$P_{\text{day}}(5\%) = 1 - 0.95^{20} = 64.15\%, \qquad P_{\text{month}}(5\%) = 1 - 0.95^{600} = 100.00\%\;(\mathbb{E} = 30.0)$$

$$P_{\text{month}}(0.5\%) = 1 - 0.995^{600} = 95.06\%\;(\mathbb{E} = 3.0\text{ 起/月})$$

3. **安全利用率反推硬熔断配额**：

$$f_{\max} = 1 - \frac{0.65}{0.80} = 18.75\%\;(37\text{ Pods}), \qquad N_{\text{agent,max}} = 10\text{ Pods}\;(5.0\%)$$

$$R_{\text{agent,max}} = \frac{10}{90} \times 60 = 6.67\text{ Pods/min}\;\rightarrow\;\text{令牌桶强制 }5\text{ Pods/min}$$

最坏叠加（20 自然/发布 + 10 Agent = 30 Pod 下线）：$`\rho_{\text{guarded}} = 65.0\% \times 200 / 170 = 76.47\% \le 80.0\%`$。

```text
# spec/calc/10.py --json -> drill_5 复算输出
Unchecked Agent (30/30s, 90s rec): 90/200 down (45.0%), surviving=110 -> load=1.82x, util=118.18% (outage)
Error compounding (20/day, 600/mo): 5% err -> 64.15%/day, 100.0%/mo (30 bad); 0.5% err -> 95.06%/mo (3 bad)
Safe ceiling (65% -> 80%): max_disrupt=18.75% (37 pods); Agent cap=10 in-flight (5.0%), rate<=6.67/min (set 5/min)
Worst-case guarded (20 organic + 10 Agent = 30 down): surviving util=76.47% <= 80.0%
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 共振机理定位 | 查审计日志抓出 Agent 删 Pod 与 HPA 冲突，立即吊销凭证接管。 | 指出 30 s 轮询撞 90 s 恢复造成波次叠加，且上游慢不能重启解决。 | 用 Little 定律算出 90/200（45%）下线与 118.18% 过载，并预警控制面 API Server 自锁风险。 |
| 概率风险直觉 | 警惕模型幻觉，反对无审批直接开放生产写权限。 | 用二项分布反驳 95% 准确率够用，要求分级审批与冷却验效。 | 量化 99.5% 准确率在月 600 次操作下仍 95.06% 月度出事，证明安全须建在硬配额而非 Prompt。 |
| 护栏与安全落地 | 提出分级限流与禁用高危删库指令。 | 推导出 18.75% 总上限与 5%（10 Pod、5/min）Agent 硬顶及 180 s 冷却。 | 下沉 L0–L3 至 IAM/Admission、多控制器互斥租约与强类型防注入执行器，配带外静态断电开关。 |

### 致命反模式

- **反模式 1：靠 LLM System Prompt 充当生产安全围栏**。提示词易受注意力衰减与间接提示词注入绕过；未落在 IAM/RBAC/Admission 与令牌桶上的限制一律等同零防护 [[21]](https://owasp.org/www-project-top-10-for-large-language-model-applications/)。
- **反模式 2：无互斥协议直接向已有 HPA/Rollout 集群叠套自愈 Agent**。探测周期短于恢复时延（30 s < 90 s）必然引发多环相位滞后共振 [[22]](https://sre.google/sre-book/automation-at-google/) [[23]](https://kubernetes.io/docs/concepts/architecture/controller/)。
- **反模式 3：按单次批比例限流而不控全局在途不可用数**。单次 15% 看似保守，三波叠加即打掉 45% 集群，必须绑定全局在途状态锁、PDB 与 SLI 恶化自动开路熔断。

### 回归 SRE 正传

- [SRE-29｜Agent 运维闭环工程：分级权限护栏、可逆回滚、离线评测与防共振熔断](https://zyaochen.github.io/sre-runbook/29-agent-closed-loop-ops/)：给出 L0–L3 权限契约、可逆执行与防共振状态机。
- [AI-18｜Agent 运行时可靠性与防失控：工具调用循环、步数/成本熔断、状态持久化与沙箱池化](https://zyaochen.github.io/sre-ai-infra/18-agent-runtime-reliability/) 与 [SEC-20｜AI 推理网关与 Agent 执行护栏：间接提示词注入、工具最小权限、微虚机出口白名单与多租户防刷爆](https://zyaochen.github.io/sre-security/20-agent-sandbox-llm-guardrails/)：落地强类型执行沙箱、最小权限与注入防线。
- [CTL-12｜协调循环与自动化爆炸半径：选主、reconcile 风暴、级联驱逐与速率护栏](https://zyaochen.github.io/sre-control/12-reconcile-automation-blast-radius/) 与 [PM-21｜OpenAI 2024 集群瘫痪：遥测配置压垮 K8s 控制面与集群 DNS 失联](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/)：剖析多控制器风暴与控制面自锁。

---

## 参考文献

[1] Meta Llama Team, *The Llama 3 Herd of Models* (arXiv:2407.21783, 2024), [链接](https://arxiv.org/abs/2407.21783)
[2] J. T. Daly, *A higher order estimate of the optimum checkpoint interval for restart dumps* (Future Generation Computer Systems, 22(3):303–312, 2006), [链接](https://doi.org/10.1016/j.future.2004.11.016)
[3] Ziheng Jiang et al., *MegaScale: Scaling Large Language Model Training to More Than 10,000 GPUs* (USENIX NSDI 2024, arXiv:2402.15627), [链接](https://arxiv.org/abs/2402.15627)
[4] Apostolos Kokolis et al., *Revisiting Reliability in Large-Scale Machine Learning Research Clusters* (arXiv:2410.21680, 2025), [链接](https://arxiv.org/abs/2410.21680)
[5] Jayashree Mohan et al., *CheckFreq: Frequent, Fine-Grained DNN Checkpointing* (USENIX FAST 2021), [链接](https://www.usenix.org/conference/fast21/presentation/mohan)
[6] PyTorch Documentation, *Distributed Checkpoint (`torch.distributed.checkpoint`)*, [链接](https://docs.pytorch.org/docs/stable/distributed.checkpoint.html)
[7] Yibo Zhu et al., *Congestion Control for Large-Scale RDMA Deployments (DCQCN)* (ACM SIGCOMM 2015), [链接](https://conferences.sigcomm.org/sigcomm/2015/pdf/papers/p523.pdf)
[8] Adithya Gangidi et al. (Meta), *RDMA over Ethernet for Distributed AI Training at Meta Scale* (ACM SIGCOMM 2024, DOI: 10.1145/3651890.3672233; Meta Engineering companion post), [链接](https://engineering.fb.com/2024/08/05/data-center-engineering/roce-network-distributed-ai-training-at-scale/)
[9] IETF RFC 3168, *The Addition of Explicit Congestion Notification (ECN) to IP*, [链接](https://datatracker.ietf.org/doc/html/rfc3168)
[10] NVIDIA Documentation, *NCCL User Guide*, [链接](https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/index.html)
[11] Woosuk Kwon et al., *Efficient Memory Management for Large Language Model Serving with PagedAttention (vLLM)* (ACM SOSP 2023, arXiv:2309.06180), [链接](https://arxiv.org/abs/2309.06180)
[12] Yinmin Zhong et al., *DistServe: Disaggregating Prefill and Decoding for Goodput-optimized Large Language Model Serving* (USENIX OSDI 2024, arXiv:2401.09670), [链接](https://arxiv.org/abs/2401.09670)
[13] Amey Agrawal et al., *Taming Throughput-Latency Tradeoff in LLM Inference with Sarathi-Serve* (USENIX OSDI 2024, arXiv:2403.02310), [链接](https://arxiv.org/abs/2403.02310)
[14] Ruoyu Qin et al., *Mooncake: A KVCache-centric Disaggregated Architecture for LLM Serving* (USENIX FAST 2025, arXiv:2407.00079), [链接](https://arxiv.org/abs/2407.00079)
[15] Yao Fu et al., *ServerlessLLM: Low-Latency Serverless Inference for Large Language Models* (USENIX OSDI 2024, arXiv:2401.14351), [链接](https://arxiv.org/abs/2401.14351)
[16] CNCF Dragonfly, *P2P-based Image and File Distribution System*, [链接](https://d7y.io/)
[17] Anthropic Engineering, *A postmortem of three recent issues* (2025), [链接](https://www.anthropic.com/engineering/a-postmortem-of-three-recent-issues)
[18] Ramesh Johari et al., *Always Valid Inference: Bringing Sequential Analysis to A/B Testing (mSPRT)* (arXiv:1512.04922), [链接](https://arxiv.org/abs/1512.04922)
[19] OpenAI Status, *Postmortem of December 11, 2024 Outage*, [链接](https://status.openai.com/incidents/ctrsv3lwd797)
[20] NIST, *Artificial Intelligence Risk Management Framework (AI RMF 1.0)* (2023), [链接](https://www.nist.gov/itl/ai-risk-management-framework)
[21] OWASP, *Top 10 for Large Language Model Applications*, [链接](https://owasp.org/www-project-top-10-for-large-language-model-applications/)
[22] Google SRE Book, *Chapter 7: The Evolution of Automation at Google*, [链接](https://sre.google/sre-book/automation-at-google/)
[23] Kubernetes Documentation, *Controllers*, [链接](https://kubernetes.io/docs/concepts/architecture/controller/)

---

上一篇：[DRILL-09](./09-facility-power-thermal-faults.md) · [目录](./README.md) · 下一篇：[DRILL-11](./11-rubric-calibration-index.md)
