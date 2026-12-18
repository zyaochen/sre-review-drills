# DRILL-09｜物理设施与AI｜供电倒计时、热失控降频与物理共因五题推演

> 软件容错抽象常掩盖物理底座的非线性悬崖：2N 配电失单路叠 PSU 效率跌落会在数分钟内热跳闸，老化铅酸电池服从 Peukert 非线性折损，80 kW 液冷 GPU 机柜失冷以秒级升温，共享变电站与过江管廊会把名义七个九打回 99.963%，单批次 SSD 同步撞上 32,768 小时计数器则会在 12 小时内击穿三副本重建墙。物理设施评审的分水岭，在于把口头冗余承诺还原为守恒方程、物理证物与自动化止损时序。

## 核心结论

本篇覆盖物理设施与高密 AI 底座的五道生产级推演，浓缩了设施评审中最易翻车的五条硬边界：

- **2N 静态稳定线是单路 40% 而非 80%**：20 kW 断路器按 NEC 80% 连续上限仅 16.0 kW。双路各 55%（11.0 kW）表面全绿，A 路失电叠 PSU 效率 94%→91%（1.0330x）会把 B 路推至 22.73 kW（113.63%），6.87 min 触发热脱扣。须 90 s 内下电 Tier-2 并对 Tier-1 做 20% RAPL 封顶，压回 14.56 kW（72.82%）。
- **UPS 续航服从 Peukert 折损与刚性不归点**：1.0 MW 铭牌 15 min 的 VRLA 在 1,150 kW（1.1622x）与 80% SOH 下，硬截止缩至 9.94 min、安全线 8.95 min；5.50 min 停机预算下 $`t=3\text{ min}`$ 仅余 27.0 s。$`t=2\text{ min}`$ 砍 45% 非核心负载至 632.5 kW，借 Peukert 2.14x 逆转延至 19.00 min，不归点后移至 11.37 min。
- **80 kW 液冷 GPU 热时间常数坍缩至几十秒**：25 m³ 蓄冷风冷区（1,200 kW）仅 0.668 °C/min、23.97 min 到急停；600 L 无蓄冷液冷 Pod（960 kW 液冷负荷）以 24.13 °C/min 飙温，32.3 s 降频、49.7 s 急停，停泵仅 3.7 s 断电。须 15 s 内停训留 12% 空载延至 5.07 min，长期增配 5.19 m³ 蓄冷罐。
- **物理共因用一阶线性项击碎独立平方律**：双 Tier-III 机房（99.982%）配双裸纤（99.900%）独立算年停 0.53 min；一旦共享 220 kV 变电站（$`\beta=0.12`$）与 1.8 km 过江暗管（$`\beta=0.35`$），年停飙至 195.55 min（99.9628%），超 99.995% SLO 7.44 倍。须凭 KMZ 与 OTDR 验真分离并落第三仲裁，压至 3.64 min/yr。
- **单批次 SSD 固件悬崖只能抢先按故障域滚刷**：1,440 块同批盘 72 h 齐撞 32,768 h 计数器，以 20.0 盘/h 碾压 8.01 盘/h 重建墙，12 h 积压 143.8 盘必丢 16.33 个 PG。须在 248 h 窗内走金丝雀浸泡加逐柜 `noout` 滚刷，56.0 h 脱险；无补丁则第 0 天启动 2.68 GB/s 净迁移。

| 题号 | 场景命题 | 核心物理与设施约束 | 区分 Staff 级的关键判据 | 对应 SRE 正传 |
|---|---|---|---|---|
| 演练 1 | 2N 配电单路失电与分级封顶 | NEC 80% 线 16 kW、PSU 1.033x、B 路 113.63% 时 6.87 min 跳闸 | 识破双路 55% 绿灯幻觉，90 s 内砍 Tier-2 叠 20% RAPL 压至 72.82% | FAC-01 / FAC-03 / CTL-17 / SRE-03 |
| 演练 2 | 市电断电叠柴发失败倒计时 | Peukert $`k=1.25`$、SOH 80% 安全窗 8.95 min、停机 5.50 min | 拒给设施组盲等 5 min，$`t=2\text{ m}`$ 砍 45% 借 2.14x 逆转延至 19.0 min | FAC-02 / FAC-12 / SRE-07 / PM-16 |
| 演练 3 | 制冷中断后的风冷与液冷热失控 | 600 L PG25 仅 2,386.8 kJ/K、24.13 °C/min、停泵 3.7 s 急停 | 破除风冷 24 min 经验迁移，15 s 停训延至 5.07 min 并算清 5.19 m³ 蓄冷罐 | FAC-05 / FAC-07 / FAC-08 / FAC-17 / CTL-18 |
| 演练 4 | 同城双活物理共因与多样性审计 | 变电站 $`\beta=0.12`$、过江管 $`\beta=0.35`$、年停 195.55 min | 用 Beta 模型驳倒七个九，凭 KMZ/OTDR 验真分离并落第三仲裁区 | FAC-04 / FAC-11 / SRE-12 / DATA-06 / PM-17 |
| 演练 5 | 单批次 SSD 32,768 h 固件悬崖 | 到达 20 盘/h > 8.01 盘/h 重建墙、12 h 丢 16.33 个 PG | 拒绝被动等三副本自愈，248 h 内 56 h 按柜 `noout` 滚刷，三厂商混排 | FAC-13 / FAC-16 / DATA-05 / DATA-18 / SYS-04 |

![物理设施五类评审失手点都源于低估非线性退化与隐藏共因](assets/09-facility-power-thermal-faults/fig-01.svg)

---

## 演练 1 · 2N 配电单路失电、超额订阅与分级功率封顶

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/09.py` 复算）：

- **机厅供电基线**：核心机厅部署 $`40`$ 个混部机柜，名义 2N 双路配电（A/B 路独立变压器、UPS 与列头柜）[[1]](https://research.google/pubs/power-provisioning-for-a-warehouse-sized-computer/) [[5]](https://uptimeinstitute.com/tiers)。每柜 A/B 智能 PDU 断路器额定 $`20.0\text{ kW}`$；按 NEC 80% 连续负载规约，单路安全上限 $`16.0\text{ kW}`$（全厅 $`640.0\text{ kW}`$），对应 2N 静态稳定单路红线仅 $`8.0\text{ kW}`$（40.0%）。
- **混部负载与绿灯盲区**：每柜 16 台 1+1 双电源服务器，稳态总交流功耗 $`22.00\text{ kW}`$（每路 $`11.00\text{ kW}`$、55.0%，全厅 $`880.0\text{ kW}`$），因告警设在 75% 日常全绿：Tier-0 有状态/网关 6 台 × 1.35 kW = $`8.10\text{ kW}`$；Tier-1 无状态计算 6 台 × 1.25 kW = $`7.50\text{ kW}`$；Tier-2 离线批处理 4 台 × 1.60 kW = $`6.40\text{ kW}`$。
- **效率跌落与热脱扣**：双 PSU 半载效率 $`94\%`$，单路满载接管跌至 $`91\%`$ [[7]](https://research.google/pubs/the-datacenter-as-a-computer-an-introduction-to-the-design-of-warehouse-scale-machines-second-edition/)。支路塑壳断路器反时限脱扣曲线 $`t_{\text{trip}} = 120.0 / \left((I/I_n)^2 - 1\right)`$。
- **故障冲突**：10:02 设施巡检误触 A 路联锁致 40 柜 A 路全失，复电需 15 min。容量侧认为单路平时仅 55% 足以硬扛；SRE 警告数分钟内全厅 B 路将级联跳闸。

![2N 单路失电后必须先砍批处理再做 RAPL 封顶才能守住 80% 连续线](assets/09-facility-power-thermal-faults/fig-02.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「10:02:10，40 柜 B 路功率同时冲至 22.73 kW（113.63%），A 路复电需 15 min。你手握 Kubernetes 排空、Linux RAPL 封顶与带外 Redfish 接口 [[3]](https://docs.kernel.org/power/powercap/powercap.html) [[4]](https://github.com/DMTF/Redfish-Publications)。前 5 分钟看哪三组信号，第一刀怎么切，严禁做什么？」
- **常见卡点**：跑 `kubectl drain` 逐台排空 160 台批处理耗时 5–10 min 且排空 IO 进一步抬高电流，未排完已跳闸；催促设施盲目强合中压开关诱发母线弧闪；或按 PDU 插口盲切误断 Tier-0 存储导致共识瓦解。
- **观测信号与第一动作**：
  1. 锁三组信号：带外 PDU/列头柜抓取 40 柜 B 路逐相电流与过载排序（盯紧逼近 1.35x 峰值或三相不平衡的高危柜）；核验带外管理网与 Redfish 鉴权通道；确认同城他厅流量承接余量与 Tier-0 副本健康度。
  2. 90 秒内两步自动降载：第一步经 Redfish/节点代理直接批量下电 160 台 Tier-2 批处理（每柜省 6.61 kW AC，B 路立降至 16.11 kW 解除 6.87 min 跳闸威胁）；第二步经 Intel RAPL 对 240 台 Tier-1 下发 20% 功率封顶并切流，压回 14.56 kW（72.82%）守住 80% 连续线。严禁干等复电或无分级盲切。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「复盘三问：第一，双路各 11 kW 相加才 22 kW，为何 B 路变成 22.73 kW？第二，仅砍 Tier-2 已降到 16.11 kW 只超 16 kW 线 0.11 kW，为何还要碰 Tier-1 封顶？第三，若单路期间叠风扇全速或业务毛刺冲到 1.35x 电流，还剩多少秒？」
- **方案对照**：
  - 仅下电 Tier-2（方案 A）：PSU 效率 94%→91% 引入 1.0330x 放大，余下 15.60 kW 基准折算单路交流 $`16.11\text{ kW}`$（80.57%），仍越过 NEC 连续线且零缓冲。任何风扇提速或 10% 波动都会再度过流；遇 1.35x 峰值仅 $`145.9\text{ s}`$（2.43 min）即脱扣。
  - 下电 Tier-2 + Tier-1 20% RAPL 封顶（方案 B）：Tier-1 压至 6.00 kW 基准，B 路降至 $`14.56\text{ kW}`$（72.82%），单柜留余 $`1.44\text{ kW}`$（全厅 582.6 kW < 640.0 kW）。因动态功耗近似与频率 2.4–3 次方正比，20% 封顶仅损约 8%–10% 峰值算力，却换来长周期单路维护确定性与 Tier-0 零损伤。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「若业务仍需借超额订阅节省机房 CapEx，不愿把每柜死卡在单路 40%，参考 Meta Dynamo 经验 [[2]](https://research.facebook.com/publications/dynamo-facebooks-data-center-wide-power-management-system/)，如何设计可签字的受控超额订阅架构？」
- **根治架构**：
  - 两层功率配额与配电域调度：硬规定每柜 Tier-0 加不可降级 Tier-1 满足双路各 $`\le 40\%`$ 的静态稳定底线 [[16]](https://aws.amazon.com/builders-library/static-stability-using-availability-zones/)；超卖额度仅配给带自动降载契约的 Tier-2 与可封顶 Tier-1，调度器将机柜配电域建模为一等反亲和维度。
  - 带外闭环分级封顶环（对标 Dynamo）：在列头柜、母线与 PDU 采集秒级电流直连本地带外控制器，单路超 80% 持续 5 s 启 RAPL 渐进封顶、超 90% 持续 10 s 经 Redfish 下电 Tier-2、超 100% 持续 30 s 强切非核心；大盘 2N 单路红线回调至 40%。
  - 季度单路实载演练与三相治理：实测断电至降载收敛时延 $`< 10\text{ s}`$，压控三相不平衡度不超过 10%。

### 信封背面算术

以下公式与 `spec/calc/09.py` 中 `drill_1_2n_rack_power_shed()` 实跑结果逐位一致。

1. **2N 红线与单路 PSU 效率放大**（$`P_{\text{breaker}} = 20.0\text{ kW}`$，NEC 0.80，$`\eta: 0.94 \to 0.91`$）：

$$P_{\text{cont}} = 16.0\text{ kW}, \qquad P_{\text{safe,2N/路}} = 8.0\text{ kW}\;(40.0\%), \qquad k_{\text{PSU}} = \frac{0.94}{0.91} = 1.0330$$

$$P_{B,\text{takeover}} = \frac{22.00 \times 0.94}{0.91} = 22.73\text{ kW}\;(113.63\%\text{ 铭牌},\; 142.03\%\text{ NEC},\; \text{超 } 6.73\text{ kW})$$

全厅 40 柜由 $`880.0\text{ kW}`$ 飙至 B 路 $`909.0\text{ kW}`$（超全厅 NEC 线 $`640.0\text{ kW}`$）。

2. **反时限热脱扣与分级降载两案**：

$$t_{\text{trip,steady}} = \frac{120.0}{(22.7253/20.0)^2 - 1} = 412.2\text{ s}\;(6.87\text{ min}), \qquad t_{\text{trip,spike}} = \frac{120.0}{1.35^2 - 1} = 145.9\text{ s}\;(2.43\text{ min})$$

$$P_{B,\text{OptA}} = 15.60 \times 1.0330 = 16.11\text{ kW}\;(80.57\%), \qquad P_{B,\text{OptB}} = 14.10 \times 1.0330 = 14.56\text{ kW}\;(72.82\%,\; \text{余 } 1.44\text{ kW})$$

```text
# spec/calc/09.py --json -> drill_1 复算输出
safe_2n_per_feed: 8.0 kW (40.0% of 20.0 kW breaker, NEC continuous=16.0 kW)
normal_rack: 22.0 kW (11.0 kW/feed, 55.0%) -> B_takeover: 22.73 kW (113.63%, psu_factor=1.033)
breaker_trip: steady(1.136x)=412.2s (6.87 min); spike(1.35x)=145.9s (2.43 min)
shed_options: Tier2_only=16.11 kW (80.57%, over NEC) vs Tier2+20%RAPL=14.56 kW (72.82%, +1.44 kW headroom)
hall_40_racks: normal=880.0 kW, takeover=909.0 kW vs NEC=640.0 kW -> opt_b=582.6 kW
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 2N 过载判据 | 识别双路各 55% 失单路会超 100% 跳闸，主张降载。 | 明确 NEC 80% 上限与 40% 静态红线，指出单路效率下滑。 | 算出 PSU 1.0330 系数、22.73 kW（113.63%）及 6.87 m / 2.43 m 脱扣线。 |
| 分级降载执行 | 先停离线批处理，保护核心有状态存储。 | 弃慢排空用 Redfish 秒级下电 Tier-2，但止步 16.11 kW。 | 识破仅砍 Tier-2 仍超 80%，叠 20% RAPL 压至 14.56 kW（72.82%）留 1.44 kW。 |
| 超卖长治架构 | 回调告警红线至 40%，停塞高载机柜。 | 把配电域纳入调度约束并落地季度单路断电演练。 | 对标 Dynamo 建静态保底 + 弹性超卖两层配额与带外闭环封顶环。 |

### 致命反模式

- **反模式 1：将 2N 支路告警设在 75%–80%，把 55% 当成绿灯**。忽视 40% 静态稳定线等价于静默把 2N 冗余降级为无保护单路串联。
- **反模式 2：在分钟级热脱扣窗口里跑 `kubectl drain` 或等人工审批**。排空期 IO 爆发只会加速推向 1.35x 跳闸线。
- **反模式 3：无分级盲切 PDU 插口，或仅砍批处理后把 B 路停在 80.57% 零余量态**。前者撕裂 Tier-0 多数派，后者一遇风扇提速或高峰波动即二次全黑。

### 回归 SRE 正传

- [FAC-01｜数据中心供电链解剖](https://zyaochen.github.io/sre-facility/01-power-chain/) 与 [FAC-03｜机柜配电与功率预算](https://zyaochen.github.io/sre-facility/03-rack-power-budget/)：拆解 2N 全链拓扑、NEC 80% 规约与反时限脱扣曲线。
- [CTL-17｜功率封顶控制环](https://zyaochen.github.io/sre-control/17-power-capping-control/) 与 [SRE-03｜可用性的乘法、冗余的加法](https://zyaochen.github.io/sre-runbook/03-failure-domains/)：建立闭环封顶控制与静态稳定故障域模型。

---

## 演练 2 · 市电断电叠加柴发并机失败的 UPS 倒计时与有序关机

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/09.py` 复算）：

- **站点备电基线**：区域核心机房配双路市电、铭牌 $`1{,}000\text{ kW}`$ 在线双变换 UPS 及 3 台 N+1 柴发（单台 700 kW，满载需 2 台并机）。VRLA 铅酸蓄电池额定满载续航 $`15.0\text{ min}`$。
- **三项隐蔽物理折损**：扩容致实载爬升至 $`1{,}150\text{ kW}`$（115%），逆变器效率 $`95\% \to 94\%`$，直流放电倍率 $`r_I = 1.1622`$；VRLA 遵循 Peukert 定律 $`t \propto (1/r_I)^k`$（$`k = 1.25`$）；3.5 年电池健康度 $`\text{SOH} = 80\%`$，末端 LVD 硬断开前须留 10% 余量（安全系数 0.90）。
- **刚性停机预算**：串行四段——切流排空 $`60\text{ s}`$、刷写 $`48\text{ GiB}`$ 脏页（$`0.80\text{ GiB/s}`$ 耗时 60 s）加仲裁冻结 30 s 共 $`90\text{ s}`$、计算下线 $`90\text{ s}`$、存储控制器落盘停转 $`90\text{ s}`$，总计 $`330\text{ s}`$（$`5.50\text{ min}`$）。
- **事故抉择**：$`t = 0`$ 市电双失；$`t = 1.1\text{ min}`$ 2 号柴发启动电瓶亏电起动失败，1 号机空载就绪；$`t = 3.0\text{ min}`$ 3 号机自动并机二次失败。设施经理凭「铭牌 15 min 才过 3 min」请求再等 5 min 手动拉同期，要求暂缓关库。

![柴发并机失败时提前 2 分钟砍载 45% 可借 Peukert 效应把续航翻倍至 19 分钟](assets/09-facility-power-thermal-faults/fig-03.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「当前 $`t = 3.0\text{ min}`$，设施组申请再等 5 min 到 $`t = 8.0\text{ min}`$ 手动并机，业务担心切流造成 20 min 中断。满载空等 5 min 会发生什么？你的第一道指令是什么？」
- **常见卡点**：轻信铭牌 15 min 或面板 SOC 百分比盲目放行 5 min。2023 年 Cloudflare PDX-04 断电事故中，柴发与倒换连环失手耗尽 UPS 引发控制面硬掉电正是前车之鉴 [[6]](https://blog.cloudflare.com/post-mortem-on-cloudflare-control-plane-and-analytics-outage/)（见 [PM-16](https://zyaochen.github.io/outage-anatomy/16-cloudflare-2023-pdx04-power/)）。拖到 $`t = 8.0\text{ min}`$ 仅余 1.94 min 硬截止，48 GiB 脏页刷盘中途断电将酿成长周期数据修复与级联雪崩 [[8]](https://sre.google/sre-book/addressing-cascading-failures/)。
- **观测信号与第一动作**：
  1. 核三组硬读数：UPS 直流母线实时电压、电流与最新核容 SOH（不信虚高 SOC）；1 号柴发（700 kW）能否独立合闸带载；全厅非核心负载占比与带外 Redfish 下电通道就绪度。
  2. 立刻否决满载空等 5 min——满载安全线仅 8.95 min，减 5.50 min 停机预算，不归点（PONR）在 $`t = 3.45\text{ min}`$，此刻只剩 $`27.0\text{ s}`$。若无自动减载预案，27 s 内直接启切流与有序停机；若有秒级带外减载，15 s 内强砍 45% 非核心负荷至 632.5 kW 重置倒计时并归零本区流量权重兜底。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「若预置了自动减载剧本，在 $`t = 2.0\text{ min}`$ 柴发首报异常即砍掉 45% 非核心负载（余 632.5 kW）。线性直觉认为剩余续航放大 $`1/0.55 = 1.82`$ 倍，请复算真实续航为何更高、新不归点在哪，以及 1 号柴发能否单机兜底？」
- **方案对照**：
  - 满载苦等路线：1,150 kW 以 1.1622x 抽干电池，硬截止 9.94 min、安全线 8.95 min；$`t = 3.0\text{ min}`$ 仅余 27.0 s，等 5 min 仅余 1.94 min 硬时间（0.95 min 安全时间），必酿硬断电事故。
  - $`t = 2.0\text{ min}`$ 砍载 45% 路线：前 2 min 消耗 $`20.11\%`$ 有效容量，余 $`79.89\%`$。降至 632.5 kW 后逆变器效率回 95%，放电倍率骤降至 $`0.6325\times`$，借 Peukert 逆转把耗散放慢 $`2.14\times`$（优于线性 1.82x）。满电续航 21.27 min 乘以剩余比例再撑 17.00 min，总硬截止跃升至 $`19.00\text{ min}`$（净增 9.05 min）、按总容量留 10% LVD 余量的安全线达 $`16.87\text{ min}`$，新不归点后移至 $`11.37\text{ min}`$；且 632.5 kW 低于单台 1 号柴发的 700 kW 出力，可直接单机合闸兜住全部核心交易与存储。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「为何 UPS 会静默超载至 115%、3 台柴发齐失两台且不归点靠人脑临算？如何从供电红线、演练与停机编排三层根治？」
- **根治架构**：
  - 严控 UPS 水位与电池换代：UPS 审批红线锁死 80%（N+1 70%）；每半年真假负载核容测真实 SOH，逐步用 Peukert 约 1.05 的 LFP 磷酸铁锂替换老化 VRLA。
  - 废除空载柴发测试与建硬联动：月度空载改季度带载并机黑启动，隔离各柴发启动电瓶充电回路与维保批次；把「断电 120 s 未合闸自动砍 45% 非核心」固化为 BMS 干接点直连带外控制器的硬闭环。
  - 动态 PONR 广播与带外停机状态机：监控实时结合电压、电流、SOH 与刷盘速率播报动态 PONR；停机序固化「切流 → 刷盘冻结仲裁 → 停计算 → 停存储」，全走独立带外管理网与双路供电。

### 信封背面算术

以下公式与 `spec/calc/09.py` 中 `drill_2_ups_peukert_countdown()` 实跑结果逐位一致。

1. **满载 Peukert + SOH 续航与不归点**（$`k = 1.25`$，$`\text{SOH} = 0.80`$）：

$$r_I = \frac{1{,}150 / 0.94}{1{,}000 / 0.95} = 1.1622, \qquad T_{\text{linear,new}} = 12.91\text{ min}, \qquad T_{\text{peukert,new}} = 15.0 \times \left(\frac{1}{1.1622}\right)^{1.25} = 12.43\text{ min}$$

$$T_{\text{hard,LVD}} = 12.43 \times 0.80 = 9.94\text{ min}\;(596.6\text{ s}), \qquad T_{\text{safe,LVD}} = 9.94 \times 0.90 = 8.95\text{ min}\;(537.0\text{ s})$$

$$T_{\text{shutdown}} = 60 + \left(\frac{48}{0.80}+30\right) + 90 + 90 = 330\text{ s}\;(5.50\text{ min}), \qquad \text{PONR}_{\text{no-shed}} = 3.45\text{ min}\;(\text{余 } 27.0\text{ s})$$

2. **$`t = 2.0\text{ min}`$ 砍载 45% 的 Peukert 逆转延寿**（$`632.5\text{ kW}`$，$`r_{I,\text{shed}} = 0.6325`$）：

$$\text{Boost}_{\text{Peukert}} = \left(\frac{1.1622}{0.6325}\right)^{1.25} = 2.14\times, \qquad f_{\text{used}} = \frac{2.0}{9.94} = 20.11\%, \qquad T_{\text{full,shed}} = 21.27\text{ min}$$

$$T_{\text{total,hard}} = 2.0 + 0.7989 \times 21.27 = 19.00\text{ min}\;(+\,9.05\text{ min}), \qquad T_{\text{total,safe}} = 2.0 + (0.90 - 0.2011) \times 21.27 = 16.87\text{ min}, \qquad \text{PONR}_{\text{shed}} = 11.37\text{ min}$$

```text
# spec/calc/09.py --json -> drill_2 复算输出
no_shed(1150kW, r=1.1622): linear_new=12.91m, peukert_new=12.43m, hard_LVD=9.94m (596.6s), safe_LVD=8.95m (537.0s)
shutdown_budget: 330s (5.50m) -> PONR_no_shed=3.45m, slack_at_3min=27.0s; wait_5m_rem=1.94m hard / 0.95m safe
shed_45pct_at_2m(632.5kW, r=0.6325): used=20.11%, peukert_boost=2.14x, full_shed=21.27m
shed_outcome: total_hard=19.00m (+9.05m), total_safe=16.87m, new_PONR=11.37m (fits single 700kW Gen-1)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 电池倒计时算术 | 知道超载和老化会缩减 15 min 铭牌，反对空等 5 min。 | 扣 80% SOH 与 115% 超载，确认安全窗不足 10 min。 | 叠 Peukert $`k=1.25`$ 与逆变效率，算清 9.94 m / 8.95 m 及 $`t=3\text{ m}`$ 余 27.0 s。 |
| 减载与停机决策 | 先切非核心负荷并按序执行优雅关机。 | 固化切流→刷盘→停计算→停存储四段序防倒挂。 | 量化 $`t=2\text{ m}`$ 砍 45% 借 2.14x 逆转延至 19.0 m、PONR 11.37 m 且适配单台 700 kW 柴发。 |
| 长期设施协同 | 要求修柴发、扩 UPS 并定期核容。 | 废除空载演练，推带载并机测试与 BMS 联动。 | 落地带外干接点自动减载闭环、动态 PONR 广播与 LFP 换代路线。 |

### 致命反模式

- **反模式 1：照搬 UPS 铭牌 15 min 或面板 SOC 百分比做线性倒计时**。老化 VRLA 末段电压断崖会让显示 20% 余电的电池瞬间触发 LVD 硬切。
- **反模式 2：满载未减载时同意设施组「再给 5 分钟手动拉并机」**。跨过不归点会造成既无柴发又来不及刷完 48 GiB 脏页的全站损毁。
- **反模式 3：停机顺序倒挂或将关机编排托管在主业务网**。先停存储后停数据库必毁元数据，主交换机断电则令业务网脚本集体失联。

### 回归 SRE 正传

- [FAC-02｜UPS 与柴油发电机](https://zyaochen.github.io/sre-facility/02-ups-generator/) 与 [FAC-12｜设施运维与人为失误](https://zyaochen.github.io/sre-facility/12-facility-ops-human-error/)：掌握 Peukert 折损、并机失灵与维护期风险暴露。
- [SRE-07｜事故管理：指挥体系与先止损](https://zyaochen.github.io/sre-runbook/07-incident-management/) 与 [PM-16｜Cloudflare 2023 PDX-04 断电](https://zyaochen.github.io/outage-anatomy/16-cloudflare-2023-pdx04-power/)：复盘不归点指挥与控制面解耦。

---

## 演练 3 · 制冷中断后的风冷与液冷 GPU 热失控、降频与蓄冷规划

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/09.py` 复算）：

- **双区混合热力学基线** [[12]](https://engineering.fb.com/2024/03/12/data-center-engineering/building-metas-genai-infrastructure/)：
  - **Zone A（传统风冷区）**：100 柜 × 12 kW = $`1{,}200\text{ kW}`$。空气 $`3{,}000\text{ m}^3`$（$`\rho=1.18`$、$`c_p=1.005`$），冷冻水加蓄冷 $`25.0\text{ m}^3`$（$`\rho=997`$、$`c_p=4.184`$）。稳态进风 $`22.0\text{ }^\circ\text{C}`$，ASHRAE A1/A2 线 $`27 / 32\text{ }^\circ\text{C}`$，急停线 $`38.0\text{ }^\circ\text{C}`$，水泵与 CRAH 已接 UPS。
  - **Zone B（冷板液冷 AI Pod）**：16 柜 × 80 kW = $`1{,}280\text{ kW}`$（每卡 700 W TDP 跑同步训练），液冷带走 75% 即 $`960.0\text{ kW}`$ [[9]](https://www.opencompute.org/projects/cooling-environments)。执行 OCP W32 标准：稳态供液 $`32.0\text{ }^\circ\text{C}`$，$`45.0\text{ }^\circ\text{C}`$ 降频，$`52.0\text{ }^\circ\text{C}`$ 硬件急停 [[10]](https://docs.nvidia.com/datacenter/dcgm/latest/user-guide/index.html) [[11]](https://www.kernel.org/doc/html/latest/driver-api/thermal/sysfs-api.html)。因未配蓄冷罐，CDU 二次侧总存液仅 $`0.60\text{ m}^3`$（600 L PG25，$`\rho=1{,}020`$、$`c_p=3.90`$）；若 CDU 泵停转，热量困于 32 L 停滞液与 128 kg 紫铜冷板（$`c_p=0.385`$）。
- **故障冲突**：电压骤降致主冷机群跳闸，重启恢复冷量需 $`4.0\text{ min}`$（240 s）。园区架构师套用风冷经验要求保持训练满载别打断步速。

![80 kW 液冷机柜热逃逸以秒计数，必须分级功率封顶与暂停训练兜底](assets/09-facility-power-thermal-faults/fig-04.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「跳闸第 10 s，Zone A 稳在 22.1 °C，Zone B 供液已冲到 36.0 °C（斜率超 0.4 °C/s），距复冷还有 230 s。若训练满载续跑，第几秒降频、第几秒急停？为何人工响应必败？」
- **常见卡点**：把「水比热容大」误解为「液冷比风冷更抗断冷」。风冷区靠 25 m³ 蓄冷拥有 107,843.9 kJ/K 总热容，而无蓄冷罐的液冷二次侧仅 600 L（2,386.8 kJ/K，低 45 倍）却吞下 960 kW 密度。Zone B 以 $`24.13\text{ }^\circ\text{C/min}`$ 飙升，$`32.3\text{ s}`$ 撞降频（同步 AllReduce 拖慢全集群，见 Meta Llama 3 统计 [[13]](https://arxiv.org/abs/2407.21783)），$`49.7\text{ s}`$ 硬件急停，远快于分钟级人工进场。
- **观测信号与第一动作**：
  1. 锁三组秒级信号：冷机跳闸干接点与一次侧供温；CDU 供液温度、$`dT/dt`$ 及二次侧循环泵流量压差（防 3.7 s 停泵悬崖）；DCGM 上报的 GPU 功耗、结温与节流原因。
  2. BMS/CDU 经硬件干接点直连本地带外控制器自动两级降功：温升超 0.2 °C/s 或供液越 36 °C，5 s 内经 DCGM/Redfish 下发 50% 封顶（350 W/卡）；15 s 内冷源未复立即暂停训练切 12% 空载（115.2 kW），把续航延至 5.07 min 稳过 4.0 min 冷机重启，待供液回 34 °C 以下自动无损续训。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「复盘三问：第一，仅做 50% 功率封顶不停训保留多少算力、能否熬过 4 min？第二，若 Zone A 冷冻水泵或 Zone B CDU 泵掉出 UPS 停转，各剩几秒？第三，要给 Zone B 配足 6 min 满载蓄冷（$`\Delta T=15\text{ }^\circ\text{C}`$），需加多大蓄冷罐？」
- **方案对照**：
  - 仅 50% 封顶不停训路线：依 $`P \propto f^{2.4}`$ 保留 $`74.92\%`$ 吞吐，适合部分冷机降容；但完全失冷 240 s 下，降频仅延至 $`64.6\text{ s}`$、急停仅延至 $`99.4\text{ s}`$，无法过关。
  - 15 s 停训留 12% 空载 + 蓄冷罐改造路线：第 15 s（供液 $`38.03\text{ }^\circ\text{C}`$）切 115.2 kW 空载，余量再撑 $`289.4\text{ s}`$，总计 $`5.07\text{ min}`$ 稳跨 4 min 且保住显存态。反观水泵掉出 UPS：Zone A 仅靠空气吸热（3,557.7 kJ/K）升温暴涨 30 倍至 $`20.24\text{ }^\circ\text{C/min}`$，$`47.4\text{ s}`$ 撞 38 °C；Zone B 停泵热量困在冷板（176.6 kJ/K），以 $`5.44\text{ }^\circ\text{C/s}`$ 在 $`3.7\text{ s}`$ 内硬断电并有局部沸腾风险。6 min 满载蓄冷总需 $`5.79\text{ m}^3`$，扣现有 0.60 m³ 净增 $`5.19\text{ m}^3`$（约 5,192 L 保温蓄冷罐）。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「2023 年巴黎机房火灾源于水冷漏水波及电池室短路起火 [[14]](https://status.cloud.google.com/incidents/dS9ps52MUnxQfyDGPfkY)（见 [PM-17](https://zyaochen.github.io/outage-anatomy/17-gcp-paris-2023-water-fire/)）。迈向 80–120 kW 全液冷集群，如何构建设施与训练协同防线？」
- **根治架构**：
  - 动力全 UPS 化与蓄冷前置审批：CRAH、冷冻水泵、CDU 泵与电动阀全入 2N UPS；50 kW 以上液冷 Pod 强配 1.5 倍冷机重启时长的蓄冷罐并审楼板承重。
  - 硬件级毫秒热闭环与慢节点摘除：CDU 三模温压传感器经带外链路直连 DCGM/PowerCap 实现「5 s 封顶 → 15 s 异步内存 Checkpoint 暂停计算 → 复冷续跑」；训练框架自动热摘除局部过温降频的 Straggler。
  - 水电隔离与负压防漏：冷液主管禁穿电池室与高压配电间上方；冷板负压循环配双漏液绳，检漏 2 s 内关电动阀并带外下电单柜。

### 信封背面算术

以下公式与 `spec/calc/09.py` 中 `drill_3_thermal_ride_through()` 实跑结果逐位一致。

1. **Zone A 风冷区**（$`1{,}200\text{ kW}`$）：

$$C_{\text{air}} = 3{,}557.7\text{ kJ/K}, \qquad C_{\text{water},A} = 104{,}286.2\text{ kJ/K}, \qquad C_{\text{total},A} = 107{,}843.9\text{ kJ/K}$$

$$\left(\frac{dT}{dt}\right)_{A,\text{pump}} = 0.668\text{ }^\circ\text{C/min}\;(27/32/38^\circ\text{C} \to 7.49/14.98/23.97\text{ min}), \qquad t_{A,\text{nopump}\to 38} = 47.4\text{ s}$$

2. **Zone B 液冷 Pod 与停泵悬崖**（$`960.0\text{ kW}`$，$`0.60\text{ m}^3`$）：

$$C_{\text{CDU}} = 2{,}386.8\text{ kJ/K}, \qquad \left(\frac{dT}{dt}\right)_B = 0.4022\text{ K/s}\;(24.13\text{ }^\circ\text{C/min}) \implies t_{\text{throttle}} = 32.3\text{ s},\; t_{\text{trip}} = 49.7\text{ s}$$

$$C_{\text{stag}} = 176.6\text{ kJ/K}, \qquad \left(\frac{dT}{dt}\right)_{\text{stag}} = 5.44\text{ K/s} \implies t_{\text{stag}\to 52} = 3.7\text{ s}$$

3. **降功与 6 min 蓄冷罐**：50% 封顶保留 $`74.92\%`$ 算力、急停延至 $`99.4\text{ s}`$；15 s 停训切 $`115.2\text{ kW}`$（$`T_{15\text{s}}=38.03\text{ }^\circ\text{C}`$）再撑 $`289.4\text{ s}`$，合计 $`5.07\text{ min}`$；蓄冷罐：

$$V_{\text{buf,total}} = \frac{960.0 \times 360}{1{,}020 \times 3.90 \times 15} = 5.79\text{ m}^3 \implies V_{\text{buf,add}} = 5.19\text{ m}^3\;(5{,}192\text{ L})$$

```text
# spec/calc/09.py --json -> drill_3 复算输出
zone_a_air: C_total=107,843.9 kJ/K -> 0.668 C/min -> 27C=7.49m, 32C=14.98m, 38C=23.97m; no_pump=20.24 C/min (47.4s)
zone_b_liq: C_cdu=2,386.8 kJ/K -> 0.4022 K/s (24.13 C/min) -> throttle(45C)=32.3s, trip(52C)=49.7s
stagnant_pump_stop: C_stag=176.6 kJ/K -> 5.44 K/s -> trip=3.7s
mitigation: cap50%(74.92% perf)->trip=99.4s; pause@15s(T=38.03C, 115.2kW)->rem=289.4s, total=5.07m (>4m)
buffer_tank(6m, dT=15C): total=5.79 m^3, add=5.19 m^3 (5,192 L)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 热时间常数 | 指出液冷高密机柜升温远快于风冷，禁靠人工。 | 点明 25 m³ 蓄冷与 600 L 二次侧的悬殊热容差。 | 算清 Zone A（0.668 °C/m，23.97 m）、Zone B（24.13 °C/m，32.3 s/49.7 s）及停泵 3.7 s。 |
| 降功应急闭环 | 失冷后立刻暂停训练或对 GPU 降频降温。 | 区分 50% 封顶（99.4 s 不够 4 m）与 15 s 停训（5.07 m）。 | 设计 BMS 干接点直连 DCGM 两级闭环并量化 $`P\propto f^{2.4}`$ 下 74.92% 算力拐点。 |
| 土建与防灾 | 要求水泵进 UPS 并给液冷区配蓄冷罐。 | 给出 5.19 m³ 蓄冷罐规格与漏液自动关阀方案。 | 结合巴黎火灾落地水电隔离、负压冷板与热降频慢节点自动摘除。 |

### 致命反模式

- **反模式 1：以「水比热容大」为由把传统风冷 20 min 蓄冷经验套用到 80 kW 液冷机柜**。600 L 存液配 960 kW 会在 49.7 s 内把整片 GPU 烤至硬件急停。
- **反模式 2：将冷冻水泵、CRAH 或 CDU 循环泵接在市电而非 UPS**。柴发合闸前，3.7 s（液冷）与 47.4 s（风冷）早已触发温控急停。
- **反模式 3：完全失冷时依赖人工审批停训，或仅做 50% 封顶企图硬撑 4 min**。人工以分钟计、液冷热逃逸以秒计，50% 封顶仅适合制冷降容。

### 回归 SRE 正传

- [FAC-07｜液冷：冷板与浸没、CDU 与漏液保护](https://zyaochen.github.io/sre-facility/07-liquid-cooling/) 与 [FAC-08｜制冷中断后的热时间常数](https://zyaochen.github.io/sre-facility/08-thermal-ride-through/)：掌握液冷热容与蓄冷核算。
- [FAC-17｜GPU 机柜功率密度](https://zyaochen.github.io/sre-facility/17-gpu-rack-power-density/)、[CTL-18｜GPU 功耗墙与热降频](https://zyaochen.github.io/sre-control/18-gpu-power-thermal-throttling/) 与 [PM-17｜Google Cloud 2023 巴黎机房火灾](https://zyaochen.github.io/outage-anatomy/17-gcp-paris-2023-water-fire/)：贯通慢节点放大与水电共因防灾。

---

## 演练 4 · 同城双活物理共因失守与物理多样性审计

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/09.py` 复算）：

- **申报的「七个九」蓝图**：支付平台全年 SLO $`99.995\%`$（预算 $`26.28\text{ min/yr}`$）。核心库双活部署在两家托管商的 Tier-III 机房 `DC-East` / `DC-West`（单区 99.982%，$`q_{\text{dc}}=1.8\times 10^{-4}`$，年停 $`94.61\text{ min}`$），间连运营商 A（19 km）与 B（26 km）两条裸纤（单路 99.900%，$`q_{\text{link}}=1.0\times 10^{-3}`$，年停 $`525.60\text{ min}`$），无第三仲裁区。提案按独立平方律宣称双毁仅 $`1.02\text{ s/yr}`$、双纤全断 $`0.526\text{ min/yr}`$。
- **尽调挖出的两处隐藏共因**：两机房 110 kV 馈线在城北汇于同一座 `S-North 220 kV` 上级变电站，引入供电共因 $`\beta_{\text{pwr}} = 0.12`$ [[15]](https://aws.amazon.com/about-aws/global-infrastructure/regions_az/) [[17]](https://www.usenix.org/conference/osdi10/availability-globally-distributed-storage-systems)；运营商 B 虽标称 26 km（光传播 RTT $`0.255\text{ ms}`$ 异于 A 的 $`0.186\text{ ms}`$，折射率 $`1.468`$、光速 $`204{,}218.3\text{ km/s}`$），但跨江中段经二次转租与 A 共享同一座大桥的 1.8 km 过江暗管，引入光缆共因 $`\beta_{\text{fiber}} = 0.35`$。

![同城双机房共享变电站与过江管廊会让名义七个九坍缩为 99.963%](assets/09-facility-power-thermal-faults/fig-05.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「业务与采购反驳：『两家托管商白纸黑字 Tier-III、两家运营商独立签合同，且两条光纤 RTT 一个 0.186 ms、一个 0.255 ms，明显路径不同，凭什么拦上线？』3 分钟白板评审里你亮哪两项硬证据和一句否决判词？」
- **常见卡点**：只凭经验质疑「市政易挖断光缆」，驳不倒 RTT 差异表象也算不出坍缩幅，最终被迫签字放行。RTT 不同仅反映 B 城区接入段多绕 7 km，无法排除中段过桥暗管汇合。
- **观测信号与第一动作**：
  1. 亮两项物理取证门槛：索取两家运营商精确到人井经纬度的 KMZ 路由图层、过桥管孔号及双向 OTDR 反射曲线核验接续指纹；索取托管商 220 kV/110 kV 上级变电站一次供电图与洪泛区图。
  2. 亮 Beta 共因公式 $`U_{\text{CCF}} = \beta q + \left((1-\beta)q\right)^2`$ 并一票否决：共享单点把不可用度从 $`q^2`$ 坍缩为一阶线性项 $`\beta q`$。计入 $`\beta_{\text{pwr}}=0.12`$ 与 $`\beta_{\text{fiber}}=0.35`$，真实可用性仅 $`99.9628\%`$（年停 195.55 min），击穿 99.995% SLO 达 7.44 倍，补齐真物理分离与第三仲裁前不予准入。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「两套整改包请你裁决：（方案 1）不动变电站、不加仲裁，仅拉一条走南线隧道的真分离裸纤（$`\beta_{\text{fiber}}\to 0.005`$）；（方案 2）拉通南线真隔离光缆，在独立电网区增设轻量第三仲裁区 `AZ-S`（仅放 Witness 与控制面），再将一座机房迁出共享 220 kV 变电站（$`\beta_{\text{pwr}}\to 0.005`$）。请量化差距并说明无第三仲裁的死穴。」
- **方案对照**：
  - 方案 1（只修光缆、留共享变电站与对称双节点）：光缆双断降至 $`3.15\text{ min/yr}`$，叠加共享变电站 $`11.37\text{ min/yr}`$ 共 $`14.52\text{ min/yr}`$。表面压进 26.28 min 预算，但 220 kV 变电站单次事故动辄数小时一次吃穿全年；且无第三仲裁时一旦双纤齐断，东西双方无法分辨对端宕机或断纤，只能在全站停写与双写账务撕裂间二选一。
  - 方案 2（真隔离光缆 + 第三仲裁 + 独立变电站）：轻量 `AZ-S` 经南线独立连接东西机房，任意单区或东西直连全断皆秒级 2/3 多数派无脑裂切主；叠独立变电站（$`0.49\text{ min/yr}`$），总停机压至 $`3.64\text{ min/yr}`$（$`99.99931\%`$），相对 SLO 留出 $`7.22\text{ 倍}`$ 安全余量。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「即便验收当天彻底分离，如何防止运营商半年后市政割接悄悄把 B 线切回共享大桥暗管，造成物理多样性隐性退化？」
- **根治架构**：
  - 合同罚则与四件套年审：MSA 写入路由变更提前 30 天披露与禁同管同井同桥条款；每年复审 KMZ 人井坐标、跨河点、双侧独立引入室（MMR）照片与上级变电站单线图。
  - 光学指纹持续巡检：实时监测双向 RTT、OSNR 衰耗并每半年重拍双向 OTDR，光程跳变超 0.02 ms（约 2 km）或双路出现相关振动毛刺即报共因漂移。
  - 静态稳定与半年期真断纤演练：按 AWS 可用区静态稳定准则预留单区扛全量余量，半年期实测断开东西直连验证 `AZ-S` 10 s 内无人工自动收敛。

### 信封背面算术

以下公式与 `spec/calc/09.py` 中 `drill_4_physical_common_cause()` 实跑结果逐位一致。

1. **SLO 预算与独立假设 vs Beta 共因坍缩**（$`B_{\text{SLO}} = 26.28\text{ min/yr}`$）：

$$U_{\text{dc,indep}} = q_{\text{dc}}^2 = 3.24\times 10^{-8}\;(1.02\text{ s/yr}), \qquad U_{\text{link,indep}} = q_{\text{link}}^2 = 1.0\times 10^{-6}\;(0.526\text{ min/yr})$$

$$U_{\text{dc,CCF}} = 0.12 q_{\text{dc}} + (0.88 q_{\text{dc}})^2 = 2.1625\times 10^{-5}\;(11.37\text{ min/yr},\; 667.4\times)$$

$$U_{\text{link,CCF}} = 0.35 q_{\text{link}} + (0.65 q_{\text{link}})^2 = 3.5042\times 10^{-4}\;(184.18\text{ min/yr},\; 350.4\times)$$

$$U_{\text{total,CCF}} = 3.7205\times 10^{-4} \implies 195.55\text{ min/yr}\;(99.9628\%,\; \text{超 SLO } 7.44\times)$$

2. **整改收益与光传播 RTT 反证**（$`\beta_{\text{fix}}=0.005`$，$`v_{\text{fiber}}=204{,}218.3\text{ km/s}`$）：

$$U_{\text{total,fix}} = 9.32\times 10^{-7} + 5.99\times 10^{-6} = 6.92\times 10^{-6} \implies 3.64\text{ min/yr}\;(99.99931\%,\; 7.22\times\text{ 余量})$$

$$\text{RTT}_A(19\text{ km}) = 0.186\text{ ms}, \qquad \text{RTT}_B(26\text{ km}) = 0.255\text{ ms}$$

```text
# spec/calc/09.py --json -> drill_4 复算输出
slo_99.995%: budget=26.28 min/yr; single_dc=94.61 m/yr, single_link=525.60 m/yr
naive_indep: dc_both=1.02s/yr, link_both=0.526 m/yr (illusory seven-nines)
beta_ccf(pwr=0.12, fiber=0.35): dc=11.37 m/yr (667.4x), link=184.18 m/yr (350.4x) -> total=195.55 m/yr (99.9628%, 7.44x SLO)
remediated(beta=0.005 + 3rd witness): dc=0.49 m/yr, link=3.15 m/yr -> total=3.64 m/yr (99.99931%, 7.22x margin)
fiber_rtt(n=1.468, v=204,218.3 km/s): A(19km)=0.186 ms vs B(26km)=0.255 ms (different RTT != physically diverse)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 共因建模算术 | 反对用独立平方律宣称七个九。 | 纳入变电站和过江暗管共因证明击穿 SLO。 | 用 Beta 公式算出双毁 667.4x、双纤 350.4x、总停 195.55 m/yr（超 7.44x）与整改后 3.64 m/yr。 |
| 物理取证手段 | 要求运营商和托管商书面承诺隔离。 | 拆穿「RTT 不同即独立」，要求查路由与电网图。 | 建立 KMZ 坐标、双 MMR、双向 OTDR 曲线与电网一次图四件套验收及漂移监测。 |
| 多活仲裁拓扑 | 建议增设第三地点仲裁防脑裂。 | 指出无仲裁在断纤时必在可用与一致间失守。 | 贯通三区物理分离、静态稳定余量与 MSA 路由变更罚则防长期退化。 |

### 致命反模式

- **反模式 1：把单区不可用度平方（$`q^2`$）直接写进对外 SLA**。物理世界的一阶共因项 $`\beta q`$ 永远主导上限，盲目平方会把 99.963% 包装成虚假的七个九。
- **反模式 2：将「不同运营商合同」或「实测 RTT 不同」当成物理路径隔离证据**。城域裸纤转租套壳极常见，中段 1.8 km 过桥暗管重叠即可让双路归零。
- **反模式 3：部署无独立第三仲裁区的对称双机房强一致双活**。直连全断瞬间，两座健康机房将在停写不可用与双写脑裂间进退两难。

### 回归 SRE 正传

- [FAC-04｜设施等级与可用性算术](https://zyaochen.github.io/sre-facility/04-tier-availability-math/) 与 [FAC-11｜物理故障域](https://zyaochen.github.io/sre-facility/11-physical-fault-domains/)：完整推导组合可用性共因修正与物理边界审计。
- [SRE-12｜多活与单元化](https://zyaochen.github.io/sre-runbook/12-multi-active-cells/)、[DATA-06｜多数派共识算术](https://zyaochen.github.io/sre-data/06-raft-paxos-quorum/) 与 [DATA-13｜异地多活数据面](https://zyaochen.github.io/sre-data/13-multi-region-data-reconcile/)：打通第三仲裁多数派原理与跨机房一致性取舍。

---

## 演练 5 · 单批次 SSD 32,768 小时固件悬崖与三副本重建饱和

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/09.py` 复算）：

- **存储集群基线**：三副本块/对象集群（类 Ceph）含 120 节点、跨 10 个机柜（每柜 12 节点），共 $`16{,}384`$ 个 PG，机柜级三副本隔离。每节点 12 块 7.68 TB 企业级 SSD，全群 $`1{,}440`$ 盘、65% 满载（单盘 $`4.992\text{ TB}`$，三副本原始 $`7{,}188.48\text{ TB}`$、唯一数据 $`2{,}396.16\text{ TB}`$）。
- **同步固件悬崖与重建墙**：三年前为压单价同批单一厂商采购并在 72 h 内集中上架。厂商今晨发紧急通告（类比 HPE SAS SSD 32,768 h 缺陷通告 [[18]](https://support.hpe.com/hpesc/public/docDisplay?docId=emr_na-a00092491en_us)）：固件 16 位有符号通电小时计数器满 $`32{,}768\text{ h}`$ 即永久变砖不可读。SMART 盘点最老盘已达 $`32{,}520\text{ h}`$，距首个变砖仅余 $`248\text{ h}`$（10.33 天），全群在随后 72 h 内集中过线。为护业务尾延迟，单盘安全重建上限 $`250\text{ MB/s}`$（$`0.90\text{ TB/h}`$，单盘 $`5.55\text{ h}`$），全群安全重建上限 $`40.0\text{ TB/h}`$（$`8.01\text{ 盘/h}`$）[[20]](https://docs.ceph.com/en/latest/rados/configuration/osd-config-ref/)。
- **评审分歧**：补丁固件已出但刷写需复位盘控且有 0.5% 变砖风险；10 天内最多调货 80 块备件盘。研发主张「信跨机柜三副本边坏边重建」或只刷一半观望。

![单批次 SSD 逼近 32,768 小时悬崖必须抢先按故障域滚动刷固件而非等自愈](assets/09-facility-power-thermal-faults/fig-06.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「距首批变砖仅 248 h，研发主张相信三副本自动重建免背刷固件风险。请当场算清：进入 72 h 变砖潮后每小时净积压多少盘？4 h、12 h 与 24 h 分别丢多少个 PG？」
- **常见卡点**：把随机独立 AFR（1%–2%）下的三副本持久性直觉错套到同步批次悬崖。随机坏盘每两周仅一两块，但同步悬崖到达率达 $`20.0\text{ 盘/h}`$（$`99.84\text{ TB/h}`$），直接碾压 $`8.01\text{ 盘/h}`$ 重建上限。
- **观测信号与第一动作**：
  1. 锁三组事实：拉全量 SMART `power_on_hours`、固件版本与机柜映射，绘 10 机柜过线倒计时直方图；核实补丁是否在线无损与复位耗时；核对 80 块备件盘与 35% 剩余容量池。
  2. 当场否决被动等待与半刷——悬崖期净积压 $`11.99\text{ 盘/h}`$，4 h 积压 47.9 盘即有 $`45.39\%`$ 丢数概率，12 h 积压 143.8 盘必丢 $`16.33\text{ 个 PG}`$（100%），24 h 毁掉 $`130.65\text{ 个 PG}`$。立刻立项 248 h 抢修，当日选 1 台最老节点启动金丝雀刷写与 24 h 浸泡。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「你拍板抢刷。三问：第一，1 节点 24 h 金丝雀 + 10 机柜按紧迫度逐柜滚刷（每柜 6 批 × 同柜 2 节点 × 20 min）+ 12 h 校验缓冲，总耗时多久、剩多少余量？第二，为何必设 `noout` 且禁跨机柜并发？第三，若次日补丁撤回属无解硬件悬崖，248 h 内能否把 2,396.16 TB 唯一数据安全迁空？」
- **方案对照**：
  - 跨机柜并发或不设 `noout`：不设 `noout` 会在重启超时后掀起数十 TB 无效回填压垮业务；跨机柜并发则让 0.5% 变砖与重启窗叠加直接打穿同一 PG 三副本。
  - 逐机柜 `noout` 滚刷 + 迁移兜底：同一时刻仅动单机柜内 2 节点（任意 PG 至多离线 1 副本，余 2 副本全程可读写），打 `noout` 冻结迁移，待回群追平、全 PG 归 `active+clean` 再进下批。每柜 $`2.0\text{ h}`$、全群仅 $`56.0\text{ h}`$（2.33 天），留出 $`192.0\text{ h}`$（8.0 天）余量；0.5% 变砖约 7 盘远低于 80 块备件。若遇无补丁硬件磨损悬崖，须第 0 天起接入新池以 $`9.66\text{ TB/h}`$（$`2.68\text{ GB/s}`$ 唯一净带宽、新池三副本写 $`8.05\text{ GB/s}`$）连续迁空，百节点 100 Gbps 网下完全可达。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「Google FAST 2016 已实证 SSD 批次与老化相关性 [[19]](https://www.usenix.org/conference/fast16/technical-sessions/presentation/schroeder)，HPE 32,768 h 悬崖亦反复重演。如何顶住采购『单批便宜 5%』压力长期根治？」
- **根治架构**：
  - 三厂商分域混排与 CRUSH 硬绑定：三个故障域分别采购不同主控与 NAND 厂商（或跨季度批次与上架年），CRUSH 强绑同一 PG 三副本落至三异构域，用 3%–5% 价差永久消除同步时钟炸弹。
  - 固件 N/N-1 错峰与通电边界预警：禁全群一次拉齐最新固件；每日 SMART 巡检订阅厂商公告，对逼近 $`2^{15}=32{,}768`$、$`40{,}000`$ 小时整型边界批次提前 60 天预警。
  - 重建限流固化与季度滚刷演练：生产固化 `osd_max_backfills` 与 `osd_recovery_max_active` 护栏，每季演练单机柜 `noout` 滚刷保证脚本与带外复位随时可用。

### 信封背面算术

以下公式与 `spec/calc/09.py` 中 `drill_5_ssd_batch_cliff()` 实跑结果逐位一致。

1. **悬崖到达率 vs 安全重建墙**（1,440 盘 × 4.992 TB = 7,188.48 TB 原始 / 2,396.16 TB 唯一）：

$$T_{\text{lead}} = 248\text{ h}\;(10.33\text{ d}), \qquad \lambda_{\text{fail}} = 20.0\text{ 盘/h}\;(99.84\text{ TB/h}), \qquad \mu_{\text{rebuild}} = 8.01\text{ 盘/h}\;(40.0\text{ TB/h})$$

$$\lambda_{\text{net}} = 20.0 - 8.01 = 11.99\text{ 盘/h}, \qquad t_{\text{rebuild,1盘}} = 5.55\text{ h}$$

2. **被动等待 PG 失守曲线**（$`N_{\text{PG}} = 16{,}384`$）：$`4\text{ h}`$ 积压 47.9 盘（3.33%）丢 $`0.60\text{ PG}`$（风险 $`45.39\%`$）；$`12\text{ h}`$ 积压 143.8 盘（9.99%）必丢 $`16.33\text{ PG}`$；$`24\text{ h}`$ 积压 287.7 盘（19.98%）毁 $`130.65\text{ PG}`$。

3. **滚刷工期 vs 无补丁迁出带宽**：

$$T_{\text{upgrade}} = 24.0 + 10 \times 2.0 + 12.0 = 56.0\text{ h}\;(\text{余 } 192.0\text{ h} = 8.0\text{ d}), \qquad R_{\text{evac,unique}} = \frac{2{,}396.16}{248} = 9.66\text{ TB/h}\;(2.68\text{ GB/s})$$

```text
# spec/calc/09.py --json -> drill_5 复算输出
cluster: 120 nodes x 12 drives = 1,440 SSDs, 4.992 TB/drive, raw=7,188.48 TB, unique=2,396.16 TB
cliff_rate: lead=248h (10.33d), arrival=20.0 drives/h (99.84 TB/h) vs safe_rebuild=8.01 drives/h (40.0 TB/h) -> net=+11.99 drives/h
passive_loss(16384 PGs): 4h->47.9 down (0.60 PG, 45.39% any-loss); 12h->143.8 down (16.33 PGs, 100%); 24h->287.7 down (130.65 PGs)
rolling_fw: 24h canary + 10 racks x 2.0h + 12h buffer = 56.0h (2.33d), margin=192.0h (8.0d)
no_patch_evac: 9.66 TB/h = 2.68 GB/s unique (8.05 GB/s 3x raw write) over 248h
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 重建饱和算术 | 指出 72 h 齐坏压垮重建，反对等自愈。 | 算出 20 盘/h 远超 8.01 盘/h，12 h 积压百余盘。 | 完整推导 4 h（45.39%）、12 h（16.33 PG）与 24 h（130.65 PG）毁灭曲线。 |
| 滚动抢修编排 | 提出 248 h 内灰度浸泡后分批刷固件。 | 强调按机柜串行推进并打 `noout` 抑迁移风暴。 | 编排 56.0 h（余 192.0 h）滚刷方案并备好 2.68 GB/s（9.66 TB/h）迁出兜底。 |
| 供应链治理 | 反对后续全群买同一批次单一厂商盘。 | 提出异构厂商/批次按机柜隔离绑定三副本。 | 落地三厂商混排、固件 N/N-1 错峰、SMART 边界预警与季度滚刷演练闭环。 |

### 致命反模式

- **反模式 1：将随机独立故障下的三副本持久性直觉套用于单批次固件悬崖**。20 盘/h 同步掉盘遇 8.01 盘/h 重建墙，12 h 即永久撕毁 16 个 PG。
- **反模式 2：为 3%–5% 采购折扣一次买齐同型号、同批次、同日上架、同固件硬盘**。等价于亲手给数据底座埋下同步倒计时炸弹。
- **反模式 3：滚动刷固件不设 `noout` 或跨机柜并发重启**。前者引爆无效回填拖垮业务，后者让 0.5% 变砖与重启窗叠加直接击穿同 PG 三副本。

### 回归 SRE 正传

- [FAC-13｜硬件故障率](https://zyaochen.github.io/sre-facility/13-hardware-failure-rates/) 与 [FAC-16｜固件与 BMC 机群管理](https://zyaochen.github.io/sre-facility/16-firmware-bmc-fleet/)：夯实批次相关性建模与大规模固件安全滚刷。
- [DATA-05｜静默损坏与 PITR 恢复](https://zyaochen.github.io/sre-data/05-corruption-backup-pitr/)、[DATA-18｜对象存储与纠删码重建带宽](https://zyaochen.github.io/sre-data/18-object-storage-ec-cache/) 与 [SYS-04｜文件系统与 NVMe 尾延迟](https://zyaochen.github.io/sre-system/04-vfs-block-nvme/)：理清重建带宽墙与线上尾延迟约束。

---

## 参考文献

[1] Fan, Weber, and Barroso. Power Provisioning for a Warehouse-Sized Computer, ISCA 2007 (https://research.google/pubs/power-provisioning-for-a-warehouse-sized-computer/)
[2] Wu et al. Dynamo: Facebook's Data Center-Wide Power Management System, ISCA 2016 (https://research.facebook.com/publications/dynamo-facebooks-data-center-wide-power-management-system/)
[3] Linux Kernel Documentation. Power Capping Framework (https://docs.kernel.org/power/powercap/powercap.html)
[4] DMTF. Redfish Open Standard Publications (https://github.com/DMTF/Redfish-Publications)
[5] Uptime Institute. Tier Classification System (https://uptimeinstitute.com/tiers)
[6] Cloudflare Blog. Post-mortem on Cloudflare Control Plane and Analytics Outage (https://blog.cloudflare.com/post-mortem-on-cloudflare-control-plane-and-analytics-outage/)
[7] Barroso, Clidaras, and Hölzle. The Datacenter as a Computer (2nd Edition) (https://research.google/pubs/the-datacenter-as-a-computer-an-introduction-to-the-design-of-warehouse-scale-machines-second-edition/)
[8] Google SRE Book. Chapter 22: Addressing Cascading Failures (https://sre.google/sre-book/addressing-cascading-failures/)
[9] Open Compute Project (OCP). Cooling Environments Project (https://www.opencompute.org/projects/cooling-environments)
[10] NVIDIA Documentation. Data Center GPU Manager (DCGM) User Guide (https://docs.nvidia.com/datacenter/dcgm/latest/user-guide/index.html)
[11] Linux Kernel Documentation. Generic Thermal Sysfs Driver Interface (https://www.kernel.org/doc/html/latest/driver-api/thermal/sysfs-api.html)
[12] Meta Engineering. Building Meta's GenAI Infrastructure (https://engineering.fb.com/2024/03/12/data-center-engineering/building-metas-genai-infrastructure/)
[13] Meta AI. The Llama 3 Herd of Models, arXiv:2407.21783 (https://arxiv.org/abs/2407.21783)
[14] Google Cloud Service Health. Incident Report: europe-west9 (Paris) Water Leak and Fire (2023) (https://status.cloud.google.com/incidents/dS9ps52MUnxQfyDGPfkY)
[15] AWS Global Infrastructure. Regions and Availability Zones (https://aws.amazon.com/about-aws/global-infrastructure/regions_az/)
[16] AWS Builders' Library. Static Stability Using Availability Zones (https://aws.amazon.com/builders-library/static-stability-using-availability-zones/)
[17] Ford et al. Availability in Globally Distributed Storage Systems, OSDI 2010 (https://www.usenix.org/conference/osdi10/availability-globally-distributed-storage-systems)
[18] HPE Support. Customer Bulletin a00092491en_us: SAS SSD 32,768-Hour Firmware Failure (https://support.hpe.com/hpesc/public/docDisplay?docId=emr_na-a00092491en_us)
[19] Schroeder, Lagisetty, and Merchant. Flash Reliability in Production, USENIX FAST 2016 (https://www.usenix.org/conference/fast16/technical-sessions/presentation/schroeder)
[20] Ceph Documentation. OSD Configuration Reference (https://docs.ceph.com/en/latest/rados/configuration/osd-config-ref/)

---

上一篇：[DRILL-08](./08-security-lockout-obs-blind.md) · [目录](./README.md) · 下一篇：[DRILL-10](./10-ai-training-inference-agents.md)
