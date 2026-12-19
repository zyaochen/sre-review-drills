/* ==========================================================================
   SRE 架构评审与故障推演 · 手绘交互游乐场 · Modules
   8 个模块：5 大阶段抽题机（每章 2–3 道精选推演题）+ 宽量跨域抽题 + 10 类致命
   反模式卡池 + 11 章全景剧场。
   全部「快速量级估算」数字直接嵌入对应 calc/NN.py 的官方 drill_N() 函数输
   出（scripts<calc/01..10.py> 公开 output）；评分维度、致命反模式名均出自
   DRILL-11 索引章的原文，无自创标尺。30 题 = 24 道精选章节题 + 6 道跨域锚点题。
   ========================================================================== */
(function () {
  "use strict";

  const PG = window.PG;
  const { appState, awardBadge } = PG;
  const {
    $, esc, f1, toneVar, mkRng, hashSeed,
    sketchLine, sketchArrow, sketchRect, sketchCircle, sketchZigzag, sketchSpeechBubble,
    svgText, measureApprox, formatTs, wrapSvg,
    renderStatusCard, renderExplainer,
    setCaption, setPlaybackUI, stopPlayback,
  } = PG;

  /* -- 24 道章节精选（每章 2–3 道），rubric 与反模式名严格来自 DRILL-11 --- */

  const QUESTIONS = [
    // ---------- STAGE 1: 全局容灾与边界 (DRILL-01, 02) ----------
    {
      id: "01-1", stage: 1, chapter: "DRILL-01", tabGo: 1,
      title: "同城三活切流余量：日常 60% 利用率为何切流即崩",
      brief: "日常 180k RPS，3×AZ（每 AZ 100k RPS cap）日常占用 60%（ρ=0.6, W=20ms）。单 AZ 故障后希望靠另 2 AZ 流量接管，能撑住吗？",
      r2: { label: "ρ×(1+k_amp) 反噬后", formula: "q_eff = q × (1 + k_amp×0.2), k_amp=1.3216 → ρ_eff=",
            value: "118.94%", unit: "", correct: "否则立即降级、限流硬弃载、或热备扩容至少 48.68%" },
      rubric: {
        pass: "能讲故事但说不出 k_amp 与 ρ_eff 公式",
        strong: "口头算出 ρ_eff > 100%，提硬弃载至亚稳态出口",
        staff: "主动提「三切二」要先预热热备 + 用 shuffle sharding 减盛桶"
      },
      antiPattern: "A1（均值幻觉）",
      calc: "calc/01 drill_1",
      chapterHref: "../01-multi-region-cell-failover/",
      chapterTitle: "DRILL-01 演练 1",
      stage2Tab: 0,
    },
    {
      id: "01-2", stage: 1, chapter: "DRILL-01", tabGo: 1,
      title: "跨洲 Cell 洗牌分片：拆分大租户热点，不该连带多少无辜户？",
      brief: "16 Cell × 2000 RPS 安全点，cell03 大租户打 32k RPS（1.6×超）。静态固定分片下天然 25% 连带率，洗牌分片能压到多少？",
      r2: { label: "C(16,2) 洗牌连带率", formula: "静态 0.25；洗牌用 C(16,2)=120 桶后（租户配 2 cell）",
            value: "0.83%", unit: "", correct: "由 2500 户 → 26 户连带受波" },
      rubric: {
        pass: "列得出 C(n,2) 名字",
        strong: "能现场推「2 cell per tenant + n=16」的算式",
        staff: "会接着规划 cell 扩容到 n=17 时桶数是否破坏锚定边界"
      },
      antiPattern: "A6（物理与批次共因）",
      calc: "calc/01 drill_2",
      chapterHref: "../01-multi-region-cell-failover/",
      chapterTitle: "DRILL-01 演练 2",
      stage2Tab: 0,
    },
    {
      id: "02-1", stage: 1, chapter: "DRILL-02", tabGo: 1,
      title: "主 CDN 故障切流压垮源站：命中率跌 24pp 如何放大 7 倍",
      brief: "CDN 99% 命中率日常。切流到备份 CDN 跌到 75%（24pp）。源站 QPS 60k/10k cap。能不能撑穿？",
      r2: { label: "回源放大公式", formula: "回源放大 = (1 - h')/(1 - h) = 0.25/0.01 = 25 倍原始放大；加上 4 倍同路径切换后系数 24%",
            value: "7 倍", unit: "QPS", correct: "须拉 purgal + origin shield + 分层缓存" },
      rubric: {
        pass: "会说「缓存 miss 会放大」",
        strong: "会算 60k × 25% vs 10k cap = 1.5× 过载",
        staff: "会提「avoid origin shield layered cache + 降 hot-path 限定」"
      },
      antiPattern: "A4（多层无预算重试）",
      calc: "calc/02 drill_1",
      chapterHref: "../02-global-edge-cdn-mobile/",
      chapterTitle: "DRILL-02 演练 1",
      stage2Tab: 0,
    },
    {
      id: "02-4", stage: 1, chapter: "DRILL-02", tabGo: 1,
      title: "移动端弱网无界重试：3 跳 × 4 次 = client 自适应熔断",
      brief: "App → SDK → 网关 → 后端三跳，各自默认重试 3 次（3^3=27）。AMP 抖动下上层收到多少请求？",
      r2: { label: "多层重试乘积", formula: "3^3 = 27（重试次数不乘限） vs 4.51 倍实战锁定亚稳态",
            value: "4.51 倍", unit: "", correct: "全链路 10% 重试预算 + 429/503 禁重试" },
      rubric: {
        pass: "列出「multiple retry」现象",
        strong: "能推出 client exponent backoff + circuit breaker",
        staff: "能提 jitter + GOAWAY / MAX_CONNECTION_AGE 切流"
      },
      antiPattern: "A5（逆向调参）",
      calc: "calc/02 drill_4",
      chapterHref: "../02-global-edge-cdn-mobile/",
      chapterTitle: "DRILL-02 演练 4",
      stage2Tab: 0,
    },

    // ---------- STAGE 2: 数据面与有状态 (DRILL-03, 04) ----------
    {
      id: "03-1", stage: 2, chapter: "DRILL-03", tabGo: 1,
      title: "高复制延迟下强切主的 RPO vs RTO 抉择",
      brief: "主库复制延迟 96s，复制链 25 MiB/s、relay backlog 1950 MiB。RTC 后 stale master 还活 18s。RPO 怎么落？",
      r2: { label: "RPO（纪律严 vs 乱切）", formula: "Disciplined 57,600 单 · Reckless 30,720 单",
            value: "5.33×", unit: "糟糕 5.33 倍", correct: "半同步退化判据 + 游离事务防线 + 修复窗口 RTO=45s" },
      rubric: {
        pass: "讲得出 RPO RTO 区别",
        strong: "算得出 relay_backlog / bandwidth = 78s",
        staff: "会反对「一定会被 strong serial 或 LWT 另一名补偿性」"
      },
      antiPattern: "A3（忽略状态粘滞）",
      calc: "calc/03 drill_1",
      chapterHref: "../03-database-ha-online-migration/",
      chapterTitle: "DRILL-03 演练 1",
      stage2Tab: 0,
    },
    {
      id: "03-3", stage: 2, chapter: "DRILL-03", tabGo: 1,
      title: "双写分片静默漂移：14 天 48.4 万行",
      brief: "Sharding 迁移中双写到旧 / 新分片，每 100k 行有 0.5% 修复目录 / 1.2% 服务超时不同步。一天 1M 行。",
      r2: { label: "14 天 Pivoting 静态漂移", formula: "daily_drift × 14 days 、gmv×rec",
            value: "48.4 万行", unit: "", correct: "幂等围栏 + 快照对账 + 反向 CDC 回切" },
      rubric: {
        pass: "有安全感 #2 但说不清具体死位",
        strong: "会指着 idempotency key 与版本冲突",
        staff: "会推「反 CDC 校验工具到底要不要绕 ID」"
      },
      antiPattern: "A2（名义冗余 + 假备份）",
      calc: "calc/03 drill_3",
      chapterHref: "../03-database-ha-online-migration/",
      chapterTitle: "DRILL-03 演练 3",
      stage2Tab: 0,
    },
    {
      id: "04-1", stage: 2, chapter: "DRILL-04", tabGo: 1,
      title: "大促热 Key 失效击穿＋分布式合并锁（Singleflight) 反噬",
      brief: "hot key 60k QPS 击 flaw，DB pool 2400 conn。Singleflight 合并请求只口 150 人吗？",
      r2: { label: "击 flaw 打 DB 倍数", formula: "1800 miss 在 12ms 内 · sf 合并后 240 合 DB 合&db 池 2400 → ",
            value: "11.25 倍", unit: "DB 压", correct: "Singleflight 堆300k 即 reverse 释放枷锁" },
      rubric: {
        pass: "说出 hot-key 名字、击 flaw 原理",
        strong: "指出 Singleflight 不是银弹，惊喜耐竞计",
        staff: "能推出「击 flaw键 = 击 flaw key + MutexStrike 双防线」"
      },
      antiPattern: "A4（多层无预算重试）",
      calc: "calc/04 drill_1",
      chapterHref: "../04-cache-mq-streaming-overload/",
      chapterTitle: "DRILL-04 演练 1",
      stage2Tab: 0,
    },
    {
      id: "04-3", stage: 2, chapter: "DRILL-04", tabGo: 1,
      title: "Kafka 消费组反复 Rebalance 全链路停摆：占空比 28%",
      brief: "200 partitions / 8 consumer。session timeout 30s，max poll interval 5min。消费延迟 8min 出 U",
      r2: { label: "占空比定义", formula: "处理利用 = 真实消费 / 名义窗口；实战 rebalance 后 28%",
            value: "28%", unit: "", correct: "静态 member + 增量再平衡协议 + 分批 commit" },
      rubric: {
        pass: "知道「rebalance」是流空位",
        strong: "给出 rollback 到增量再平衡",
        staff: "能确保静态 member id 与 warm commit 一句"
      },
      antiPattern: "A5（逆向调参）",
      calc: "calc/04 drill_3",
      chapterHref: "../04-cache-mq-streaming-overload/",
      chapterTitle: "DRILL-04 演练 3",
      stage2Tab: 0,
    },

    // ---------- STAGE 3: 控制回路与运行时 (DRILL-05, 06) ----------
    {
      id: "05-1", stage: 3, chapter: "DRILL-05", tabGo: 1,
      title: "多跳重试放大亚稳态：三跳 27 倍 vs 4.51 倍锁死",
      brief: "App→SDK→网关 3 跳，各 3 次重试。传统预期 3^3 = 27 倍，产线实测只 4.51 倍锁定了亚稳态。为什么？",
      r2: { label: "亚稳态锁定倍数", formula: "3^3=27 → 4.51 (backpressure partially effective)",
            value: "4.51 倍", unit: "", correct: "大幅硬弃载 + 深 入口流量压积压上付" },
      rubric: {
        pass: "能重述亚稳态锁死意思",
        strong: "说出 CoDel / Vegas 主动限流",
        staff: "推出「常刚需硬弃载到积压归零」才是交"
      },
      antiPattern: "A6（物理与批次共因）",
      calc: "calc/05 drill_1",
      chapterHref: "../05-metastable-control-loops/",
      chapterTitle: "DRILL-05 演练 1",
      stage2Tab: 0,
    },
    {
      id: "05-2", stage: 3, chapter: "DRILL-05", tabGo: 1,
      title: "HPA 锯齿振荡：210s 死区造成 14 min 拖尾",
      brief: "指标上报延迟 90s + HPA cooldown 210s + 实例 warmtime 120s。当前 同 上同下同样的净，拖多久？",
      r2: { label: "总死区→振荡周期", formula: "90+210+120=420s 环上拖2 → 14 min 稳定振荡",
            value: "14 min", unit: "", correct: "冷却窗 > 总死区，或前 werter predictive scaling" },
      rubric: {
        pass: "列得出 HPA",
        strong: "能言且不准饱同型状同时取消",
        staff: "认真临「预测性扩缩」或阻限 rider"
      },
      antiPattern: "A5（逆向调参）",
      calc: "calc/05 drill_2",
      chapterHref: "../05-metastable-control-loops/",
      chapterTitle: "DRILL-05 演练 2",
      stage2Tab: 0,
    },
    {
      id: "05-3", stage: 3, chapter: "DRILL-05", tabGo: 1,
      title: "熔断器集体误跳与半开惊群：10 样本 99.97% 误报",
      brief: "熔断器 error-rate threshold: 50%×10 req = 5 errors 即跳。10 样本中 5 错概率 99.97%。低流量时夜挺么？",
      r2: { label: "二项尾概率公式", formula: "P(X ≥ 5 | n=10, p=0.5) = ",
            value: "99.97%", unit: "", correct: "并发请求采样 ≥ 3 万样本以上、多指标联合判定" },
      rubric: {
        pass: "会说高音量太小",
        strong: "能īī出统计量 / metrics 与 delta 联合",
        staff: "会考忌金丝鸟舡功效值（作意知道性度量）"
      },
      antiPattern: "A1（均值幻觉）",
      calc: "calc/05 drill_3",
      chapterHref: "../05-metastable-control-loops/",
      chapterTitle: "DRILL-05 演练 3",
      stage2Tab: 0,
    },
    {
      id: "06-1", stage: 3, chapter: "DRILL-06", tabGo: 1,
      title: "GC 停顿 3.2s 超探针 2.5s：20 个 pod 演化雪崩",
      brief: "pod STW = 3.2s，L7 探针 判 fail = 2.5s。20 个 pod 刚接 All traffic，每人 RPS=1200。K8s 每 1s 拨压吗？",
      r2: { label: "击 flaw 至少耗能", formula: "存活 20→16 后 RPS 每 pod 升到 1500, alloc 240→264 MiB/s, GC_PERIOD 29.1 → 23.3s",
            value: "4 台波", unit: "", correct: "探针窗 12s + STW 余量桃 + PodDisruptionBudget" },
      rubric: {
        pass: "听到 GC STW 与探针不匹配",
        strong: "能给出 12s 男性值考虑 + 不同状态人工异常",
        staff: "能推向终高层 virtual-kubelet 连接与作区自动化"
      },
      antiPattern: "A1（均值幻觉）",
      calc: "calc/06 drill_1",
      chapterHref: "../06-runtime-kernel-colocation/",
      chapterTitle: "DRILL-06 演练 1",
      stage2Tab: 0,
    },
    {
      id: "06-4", stage: 3, chapter: "DRILL-06", tabGo: 1,
      title: "Guaranteed 在线容器惨遭 OOM：在离线混部脏页墙",
      brief: "cgroup v2 memory.high=2 GiB 在线 pod，离线 pod dirty cache 论 60 GiB。内核 Step 提交时向在线使多少？",
      r2: { label: "直接回收线上压 87.5ms", formula: "dirty_writeback 10ms → memcg_scan freeze 87.5ms",
            value: "87.5 ms", unit: "", correct: "离线 dirty_ratio=2, dirty_background_ratio=1" },
      rubric: {
        pass: "Kubernetes QOS 线上与离线",
        strong: "压义：Guaranteed 雅",
        staff: "能提 memcg_dirty_bytes 与 kswapd 别 更"
      },
      antiPattern: "A5（逆向调参）",
      calc: "calc/06 drill_4",
      chapterHref: "../06-runtime-kernel-colocation/",
      chapterTitle: "DRILL-06 演练 4",
      stage2Tab: 0,
    },

    // ---------- STAGE 4: 平台、安全与观测 (DRILL-07, 08) ----------
    {
      id: "07-1", stage: 4, chapter: "DRILL-07", tabGo: 1,
      title: "Terraform State 漂移：单体 State 锁载 131.25%",
      brief: "State 库 4200 资源/次，1 台 lock server，刷新必须 17.5min。PR 重试 4.5 次/小时。单体事故爆炸半径是多少？",
      r2: { label: "单体锁载与爆炸半径", formula: "ρ=7200/（-5000 min - 17.5 min）= 131.25%；State drift 影响 4.29% vs 分片后 95.71% 缩小",
            value: "131.25%", unit: "", correct: "现场拆切「状态机最小单元」+ 按  advisable 访问状态" },
      rubric: {
        pass: "指出单 PR lock 为什么锁",
        strong: "能提出分 state、fmt 、 workspace 划分",
        staff: "能答 out-of-band 有辅助记忆是 frantiș 都直到"
      },
      antiPattern: "A5（逆向调参）",
      calc: "calc/07 drill_1",
      chapterHref: "../07-platform-iac-cold-start/",
      chapterTitle: "DRILL-07 演练 1",
      stage2Tab: 0,
    },
    {
      id: "07-5", stage: 4, chapter: "DRILL-07", tabGo: 1,
      title: "区域全灭后的零依赖冷启动编排：单流 354.5 min",
      brief: "整区 region 宕机：DNS + CI + DB + LB 全灭。最低冷启动 → 不能依赖什么？每一步耗时多少？",
      r2: { label: "冷启动萌芽序链时刻", formula: "极素 time-chain （VPC layer + IAM layer + DB layer + LB layer) 串行相加",
            value: "354.5 min", unit: "", correct: "需要静态 copy 静备 —— Break-Glass 备份通道" },
      rubric: {
        pass: "列出 VPC → SG → LB 顺序",
        strong: "能提「CI 依赖静态静态链」",
        staff: "推静态 Break-Glass 静备与异云冷备"
      },
      antiPattern: "A7（救火通道同域自锁）",
      calc: "calc/07 drill_5",
      chapterHref: "../07-platform-iac-cold-start/",
      chapterTitle: "DRILL-07 演练 5",
      stage2Tab: 0,
    },
    {
      id: "08-1", stage: 4, chapter: "DRILL-08", tabGo: 1,
      title: "短周期 mTLS 与内部根证书轮换防死锁：4 跳存活 0.24%",
      brief: "每工作负载证书 24h 轮换，每跳 sync 6h。根 CA 换代欢记 如何跳存活率衰退？",
      r2: { label: "4 跳 PAS 存活率", formula: "每跳 77.91% × 4 ≈ 0.24% （内部辈 cert-manager 无 trust window 双层认证）",
            value: "0.24%", unit: "", correct: "双根信任窗重叠 + 系统命名空间豁免 + 持久会话保持 TLS resumption" },
      rubric: {
        pass: "指出根 CA 需要双根 window",
        strong: "能用的公司 解救入口信任窗",
        staff: "能推向 回滚路径到回滚编并静备"
      },
      antiPattern: "A7（救火通道同域自锁）",
      calc: "calc/08 drill_1",
      chapterHref: "../08-security-lockout-obs-blind/",
      chapterTitle: "DRILL-08 演练 1",
      stage2Tab: 0,
    },
    {
      id: "08-4", stage: 4, chapter: "DRILL-08", tabGo: 1,
      title: "高基数标签撑爆 TSDB：33 min 输入达 上限、全站监控失明",
      brief: "publication 在 user_id / request_id 注入标签：120k 工发负载、10 标签、cardinality = 300k series/s。TSDB ingest 100万 series/s。",
      r2: { label: "33 min内 cardinality 达到 / 上限", formula: "120万 × 10 × 33 × series =",
            value: "33 min", unit: "", correct: "cardinality budget + label denylist + 标签 hash 限" },
      rubric: {
        pass: "能列 cardinality explosion 的三大后果",
        strong: "给 recording rule 与 promtool 替代",
        staff: "推出 TSDB 主备环肥环异云"
      },
      antiPattern: "A1（均值幻觉）",
      calc: "calc/08 drill_4",
      chapterHref: "../08-security-lockout-obs-blind/",
      chapterTitle: "DRILL-08 演练 4",
      stage2Tab: 0,
    },

    // ---------- STAGE 5: 物理设施与 AI Infra (DRILL-09, 10) ----------
    {
      id: "09-1", stage: 5, chapter: "DRILL-09", tabGo: 1,
      title: "2N 配电：40% 红线 + 412s跳闸 = UPS 极限运行",
      brief: "40 机架 / 20kW/路 / 16kW连续负载。PSU 1.033 损耗。单路路断吗？",
      r2: { label: "NEC 80% 线压极限", formula: "B路 takeover = 22.73 kW ≈ 113.63% ≈ 142.03% NEC",
            value: "412 秒", unit: "断路前稳定时间", correct: "电池跳开关另加一个占名拆解 、OV UPS" },
      rubric: {
        pass: "单一 UPS / 2N 结构",
        strong: "能算 PSU factor 1.033",
        staff: "能介 代表厂 UPS 生命周期与退役换水"
      },
      antiPattern: "A6（物理与批次共因）",
      calc: "calc/09 drill_1",
      chapterHref: "../09-facility-power-thermal-faults/",
      chapterTitle: "DRILL-09 演练 1",
      stage2Tab: 0,
    },
    {
      id: "09-2", stage: 5, chapter: "DRILL-09", tabGo: 1,
      title: "市电 + 柴发并机失败 × UPS 倒计时：3.45 min 临界折返点",
      brief: "Peukert UPS 名义 10min 老化。柴发 12,470 V 保护总线接地故障，两路并机全跳。有序关机时间窗多少？",
      r2: { label: "Peukert 折损时间", formula: "a 10min 满 33% VS AGM 5年老（容量 70%) × V-drop × 最弱 battery jar",
            value: "3.45 min", unit: "临界折返点", correct: "STS 双静态 + 负豏动态监测电池健康" },
      rubric: {
        pass: "答出真实 UPS 10min 为什么 4-5 min",
        strong: "能介 IEC CCF β 共因值",
        staff: "能推向车能解决  犯没制客到 20 到 20. 经常喜欢干"
      },
      antiPattern: "A6（物理与批次共因）",
      calc: "calc/09 drill_2",
      chapterHref: "../09-facility-power-thermal-faults/",
      chapterTitle: "DRILL-09 演练 2",
      stage2Tab: 0,
    },
    {
      id: "09-5", stage: 5, chapter: "DRILL-09", tabGo: 1,
      title: "32,768 小时固件悬崖：单批 SSD 三副本同时丢 ~48 块盘",
      brief: "一批 SSD 约 32,768 小时寿命闪魔化、3 副本放到同一机架。4h 三副本重建术容量 FBI = ?",
      r2: { label: "4h 重建净缺口", formula: "replica_count × S x rebuild_rate ×  4h  净缺口",
            value: "47.9 块", unit: "故障盘", correct: "批次 & 机架混排 + super-block 对齐 + rebuild throttling" },
      rubric: {
        pass: "能提 batch diversity",
        strong: "能算 rebuild tput vs read tput",
        staff: "能推 CC 硬运 vs rebuild 限"
      },
      antiPattern: "A6（物理与批次共因）",
      calc: "calc/09 drill_5",
      chapterHref: "../09-facility-power-thermal-faults/",
      chapterTitle: "DRILL-09 演练 5",
      stage2Tab: 0,
    },
    {
      id: "10-1", stage: 5, chapter: "DRILL-10", tabGo: 1,
      title: "万卡训练慢卡：同步 ETTR 锁死 76.22%",
      brief: "万卡 BSP 同步训练、4 小时 checkpoint，平均故障间隔 120h。192 个节点下慢卡錯位使能低？",
      r2: { label: "ETTR 公式化", formula: "young-daly 优代 = √(2δM) ,ETTR = 1 - T_overhead/T_total = ",
            value: "76.22%", unit: "", correct: "调优同步周期是救不了的 — 必须 异步 或 LCT" },
      rubric: {
        pass: "能列慢卡 straggler 场景",
        strong: "能跑 young-daly 计算",
        staff: "说一句「ETTR 锁死代常要换算法」"
      },
      antiPattern: "A5（逆向调参）",
      calc: "calc/10 drill_1",
      chapterHref: "../10-ai-training-inference-agents/",
      chapterTitle: "DRILL-10 演练 1",
      stage2Tab: 0,
    },
    {
      id: "10-4", stage: 5, chapter: "DRILL-10", tabGo: 1,
      title: "量化/路由变更静默精度退化：200 OK 静默存活",
      brief: "Int8 量化 或 换  推 新模型，p99 延迟 OK、错误率 OK、但 BLEU / winrate 跌 5 pp。监控能发现吗？",
      r2: { label: "统计量功效考量样本数", formula: "n 必要功效 = f(Delta,CLAσ,σ) 双输 账面",
            value: "3 万样本", unit: "", correct: "優度 5xx 同级 被 代意知道统计功效达标量校验" },
      rubric: {
        pass: "举出 「200 OK 静默退化」",
        strong: "想优代 Canary 重点考察 metrics",
        staff: "质并静備 Canary 评估与实车测量"
      },
      antiPattern: "A1（均值幻觉）",
      calc: "calc/10 drill_4",
      chapterHref: "../10-ai-training-inference-agents/",
      chapterTitle: "DRILL-10 演练 4",
      stage2Tab: 0,
    },
    {
      id: "10-5", stage: 5, chapter: "DRILL-10", tabGo: 1,
      title: "Ops Agent × HPA 共振余载 118%：无全局互斥",
      brief: "Ops Agent 自动修复字节 + HPA × 客户程序 3 环反馈，各自中加。订单载荷上年？",
      r2: { label: "共振推高余载率", formula: "3 个上述 证 环 正 反作余 × limitation overlap 余",
            value: "118.18%", unit: "", correct: "把引擎层 Agent 权限编码到引擎 + 分布式互斥锁 + 全局不可用封顶" },
      rubric: {
        pass: "能解决启动自动化问题",
        strong: "回答「多环风险」阻抗分析",
        staff: "能推向 Agent 而送买到 吹装载局 变"
      },
      antiPattern: "A10（多环自动化共振与语义盲放）",
      calc: "calc/10 drill_5",
      chapterHref: "../10-ai-training-inference-agents/",
      chapterTitle: "DRILL-10 演练 5",
      stage2Tab: 0,
    },
  ];

  /* -- 6 道跨域锚点题（宽量抽题） ------------------------------------------ */

  const WIDE_ANCHORS = [
    {
      id: "W1",
      q: "分母稀释 · 单国 95% 断流却被全站 0.76% 蒙混过关",
      answer: "裂揭：按故障域 / 租户 / 运营商切桶切 5xx，不能 骚扰  大盘  代表",
      anti: "A1",
      chapter: "DRILL-02 演练 3 / DRILL-02 关注点",
    },
    {
      id: "W2",
      q: "救火通道与生产业务同域（CI / SSO / TSDB 全部宕机时怎么回滚？）",
      answer: "抽离生产域零依赖 Break-Glass 静态通道 + 异云元监控 + 季度演练 Tier-0 断网自举",
      anti: "A7",
      chapter: "DRILL-07 演练 2",
    },
    {
      id: "W3",
      q: "多层重试（3^3 = 27）产品打正",
      answer: "全链路 10% 重试预算 + 429/503 禁重试 + jitter + MAX_CONNECTION_AGE 切流",
      anti: "A4",
      chapter: "DRILL-05 演练 1",
    },
    {
      id: "W4",
      q: "同步 ACID 由复 Rough同代表（万卡训练慢卡 ETTR 锁死）",
      answer: "换异步 BSP / LCT；“调优同步周期”解决不了墙",
      anti: "A5",
      chapter: "DRILL-10 演练 1",
    },
    {
      id: "W5",
      q: "告警系统与业务共享认证故障域",
      answer: "异云元监控 + 多站告警通道 + 第三方合成拨测基线",
      anti: "A1+A7",
      chapter: "DRILL-08 演练 5",
    },
    {
      id: "W6",
      q: "Ops Agent 未经全局互斥与 HPA 共振",
      answer: "硬编码 Agent 速率上限 + 分布式互斥锁 + 全局不可用封顶",
      anti: "A10",
      chapter: "DRILL-10 演练 5",
    },
  ];

  /* -- 10 类致命反模式 ------------------------------------------------------- */

  const ANTI_PATTERNS = [
    { id: "A1", name: "均值幻觉", blurb: "分母基兜应 95% 全绿、分钟均值掩盖非线性悬崖", count: "12 题", example: "02-D3, 05-D3, 07-D3" },
    { id: "A2", name: "名义冗余与假备份", blurb: "「两份即独立」，对路径、批次、固件不熟悉", count: "8 题", example: "03-D5, 09-D5" },
    { id: "A3", name: "忽略状态粘滞", blurb: "DNS / HTTP/2 TTL 低为清黏住所有连接", count: "6 题", example: "01-D3" },
    { id: "A4", name: "多层无预算重试", blurb: "上游 3 次 × 中流 3 次 × 下流 3 次、下层被乘活", count: "9 题", example: "02-D4, 05-D1" },
    { id: "A5", name: "逆向调参", blurb: "HPA 振荡缩周期、GC 与探针越剥越死", count: "14 题", example: "06-D1, 05-D2" },
    { id: "A6", name: "物理与批次共因", blurb: "同变电站、同光缆、同批 SSD 固件崩同批", count: "9 题", example: "09-D3/D4/D5" },
    { id: "A7", name: "救火通道同域自锁", blurb: "CI / SSO / TSDB 与业务同故障域", count: "7 题", example: "07-D2, 08-D2/D4/D5" },
    { id: "A8", name: "无保护全量动作", blurb: "灰度 / 清理 / 回放 / 删等一律没限速、没双人审", count: "5 题", example: "19-style" },
    { id: "A9", name: "慢速编排守物理红线", blurb: "液冷 80 kW 秒级降频、400G RoCEv2 2.1µs 超出 XOFF", count: "4 题", example: "09-D3, 10-D2" },
    { id: "A10", name: "多环自动化共振与语义盲放", blurb: "Ops Agent 与业务控制器在 多环里 共振 推高 余载  118%", count: "5 题", example: "10-D5" },
  ];

  /* -- 通用题目渲染 -------------------------------------------------------- */

  function reveal(q, level) {
    if (level === "rubric") return q.rubric;
    if (level === "calc") return { value: q.r2.value, label: q.r2.label };
    return null;
  }

  function questionCardSvg(q, wide = false) {
    const W = 780, H = 380;
    let svg = "";
    const stageTone = ["red", "purple", "amber", "teal", "green"][q.stage - 1];
    svg += sketchRect(40, 40, W - 80, H - 80, { seed: `qc-${q.id}`, fill: "var(--paper-card)", stroke: toneVar(stageTone, "stroke"), width: 2.4, shadow: true, rx: 10 });
    // header chip
    svg += sketchRect(60, 20, 140, 26, { seed: `qc-chip-${q.id}`, fill: toneVar(stageTone, "fill"), stroke: toneVar(stageTone, "stroke"), rx: 6 });
    svg += svgText(130, 38, `${q.chapter} · ${q.id.toUpperCase()}`, { size: 10.5, mono: true, weight: 800, fill: toneVar(stageTone, "text") });
    // anti-pattern chip
    svg += sketchRect(W - 220, 20, 160, 26, { seed: `qc-ap-${q.id}`, fill: "var(--red-fill)", stroke: "var(--red-stroke)", rx: 6 });
    svg += svgText(W - 140, 38, q.antiPattern, { size: 10.5, weight: 800, fill: "var(--red-text)" });
    // title
    svg += svgText(W / 2, 78, q.title.length > 32 ? q.title.slice(0, 32) + "…" : q.title, { size: 18, weight: 900, fill: "var(--ink)" });
    if (q.title.length > 32) {
      svg += svgText(W / 2, 102, q.title.slice(32, 64) + (q.title.length > 64 ? "…" : ""), { size: 18, weight: 900, fill: "var(--ink)" });
    }
    // brief
    const briefLines = [];
    let rem = q.brief;
    while (rem.length > 0 && briefLines.length < 3) {
      const cut = Math.min(rem.length, 66);
      const slice = rem.slice(0, cut);
      briefLines.push(slice);
      rem = rem.slice(cut);
    }
    briefLines.forEach((ln, i) => {
      svg += svgText(W / 2, 136 + i * 18, ln, { size: 11.5, fill: "var(--ink-muted)" });
    });
    // R2 box
    svg += sketchRect(80, 208, W - 160, 96, { seed: `qc-r2-${q.id}`, fill: "var(--green-fill)", stroke: "var(--green-stroke)", width: 2, dashed: true, rx: 8 });
    svg += svgText(100, 232, `R2 · ${q.r2.label}`, { anchor: "start", size: 12, weight: 800, fill: "var(--green-text)" });
    svg += svgText(100, 252, q.r2.formula, { anchor: "start", size: 11, mono: true, fill: "var(--green-text)" });
    svg += svgText(100, 272, `caliber = ${q.r2.value} ${q.r2.unit}`, { anchor: "start", size: 11.5, mono: true, weight: 800, fill: "var(--green-text)" });
    svg += svgText(100, 290, `正确方向：${q.r2.correct}`, { anchor: "start", size: 11, fill: "var(--green-text)" });
    // calc footer
    svg += svgText(W / 2, H - 34, `取数：${q.calc}（per ${q.chapter}）`, { size: 10, mono: true, fill: "var(--ink-muted)" });
    // clickable anti-pattern chip backlink
    svg += `<g class="svg-clickable" data-anti="${q.antiPattern.match(/^A\d+/)?.[0] || "A1"}"><rect x="${W - 220}" y="20" width="160" height="26" fill="transparent"/></g>`;
    return wrapSvg(W, H, svg);
  }

  /* -- Tab 工厂：每阶段 1 台 ---------------------------------------------- */

  function buildStageTab(stageNum) {
    const stageQs = QUESTIONS.filter((q) => q.stage === stageNum);
    const stageNames = [null, "全局容灾与边界", "数据面与有状态", "控制回路与运行时", "平台、安全与观测", "物理设施与 AI 基础设施"];
    const stageTones = [null, "red", "purple", "amber", "teal", "green"];
    const chaptersIn = [...new Set(stageQs.map((q) => q.chapter))];
    return {
      idx: 0,
      revealLevel: "q",    // q | rubric
      render() {
        const q = stageQs[this.idx % stageQs.length];
        const svg = questionCardSvg(q);
        $("stage-host").innerHTML = svg;

        const rubric = q.rubric;
        const rubricRows = [
          ["Pass", rubric.pass, "amber"],
          ["Strong", rubric.strong, "blue"],
          ["Staff", rubric.staff, "green"],
        ].map(([lvl, text, tone]) =>
          `<div class="rubric-row" style="display:flex;gap:8px;margin:6px 0">
             <span class="stamp-badge" style="color:${toneVar(tone, "stroke")};min-width:52px;text-align:center">${lvl}</span>
             <span style="font-size:11.5px;color:var(--ink);flex:1">${esc(text)}</span>
           </div>`
        ).join("");

        const rubricHtml = this.revealLevel === "rubric"
          ? `<div class="tla-diff-card" style="margin-top:12px"><div class="panel-heading"><span>三档评估标尺（R2 / R3）</span></div>${rubricRows}<div style="font-size:10.5px;color:var(--ink-muted);margin-top:8px">一票降档规则：命中 ${esc(q.antiPattern)} 且一次提示仍坚持则不得评 Strong/Staff。</div></div>`
          : `<div class="tla-diff-card" style="margin-top:12px;color:var(--ink-muted);font-size:11.5px">点击下方「翻开评分标尺」查看三档参考行为。</div>`;

        $("stage-host").innerHTML = svg + rubricHtml;

        setCaption(`${stageNames[stageNum]}阶段第 ${this.idx % stageQs.length + 1} 题 / 共 ${stageQs.length} 题 · 「${q.title}」`, false);
        setPlaybackUI(0, 0, false);
        $("stage-title").textContent = `阶段 ${stageNum} · ${stageNames[stageNum]} · DRILL-${q.chapter.slice(-2)} 抽题台`;
        $("stage-subtitle").textContent = chaptersIn.length === 1 ? `${chaptersIn[0]} 章节题` : `${chaptersIn.join("/")} 章节合批题`;
        $("stage-header-extra").innerHTML = `<span class="stamp-badge" style="color:${toneVar(stageTones[stageNum], "stroke")}">Q${this.idx % stageQs.length + 1}/${stageQs.length}</span>`;

        $("invariant-panel").innerHTML = renderStatusCard(
          this.revealLevel === "rubric" ? "warn" : "ok",
          this.revealLevel === "rubric" ? "评分标尺已翻开" : "题目未翻答案",
          `${q.id.toUpperCase()}`,
          [
            { label: "对应校验口径", val: q.r2.value, cls: "green" },
            { label: "对应崇命反模式", val: q.antiPattern, cls: "red" },
            { label: "阶段题数", val: `${this.idx % stageQs.length + 1}/${stageQs.length}`, cls: "blue" },
          ]
        );

        $("controls-panel").innerHTML = `
          <div class="panel-heading"><span>题目切换与评分</span></div>
          <div class="ctrl-group">
            <div class="btn-row" style="display:flex;gap:8px;flex-wrap:wrap">
              <button class="action-btn" data-dr-prev type="button">← 上一题</button>
              <button class="action-btn primary" data-dr-next type="button">下一题 →</button>
              <button class="action-btn" data-dr-rand type="button">随机抽一道</button>
            </div>
          </div>
          <div class="ctrl-group">
            <div class="ctrl-label"><span>翻开评分标尺（参考答案）</span></div>
            <div class="btn-row">
              <button class="action-btn ${this.revealLevel === "rubric" ? "primary" : ""}" data-dr-reveal type="button">${this.revealLevel === "rubric" ? "合上评分标尺" : "翻开评分标尺"}</button>
            </div>
          </div>
          <div class="ctrl-group">
            <div class="ctrl-label"><span>本章其他题目（打开章节）</span></div>
            <div class="seg-control">
              ${stageQs.map((sq, i) => `<button class="seg-btn ${i === this.idx % stageQs.length ? "active" : ""}" data-dr-jump="${i}" type="button">${sq.id}</button>`).join("")}
            </div>
          </div>
        `;
        const pr = $("controls-panel").querySelector("[data-dr-prev]");
        const nx = $("controls-panel").querySelector("[data-dr-next]");
        const rd = $("controls-panel").querySelector("[data-dr-rand]");
        const rv = $("controls-panel").querySelector("[data-dr-reveal]");
        if (pr) pr.onclick = () => { this.prev(); };
        if (nx) nx.onclick = () => { this.next(); };
        if (rd) rd.onclick = () => { this.idx = Math.floor(Math.random() * stageQs.length) * 1; this.render(); };
        if (rv) rv.onclick = () => { this.revealLevel = this.revealLevel === "q" ? "rubric" : "q"; this.render(); };
        $("controls-panel").querySelectorAll("[data-dr-jump]").forEach((b) => {
          b.onclick = () => { this.idx = Number(b.dataset.drJump); this.render(); };
        });

        $("explainer-panel").innerHTML = renderExplainer(
          `这道题考什么反模式？`,
          `<p><strong>${esc(q.antiPattern)}</strong>：${esc(ANTI_PATTERNS.find(a => q.antiPattern.startsWith(a.id))?.blurb || "见 DRILL-11")}</p>
           <p>R2 快速量级估算是架构评审的入场券，不能靠背——要现场把 calibers（口径）算出来然后交给选项。</p>`,
          q.chapterHref,
          q.chapterTitle
        );
      },
      next() { this.idx = (this.idx + 1) % stageQs.length; this.revealLevel = "q"; this.render(); },
      prev() { this.idx = (this.idx - 1 + stageQs.length) % stageQs.length; this.revealLevel = "q"; this.render(); },
      seek(i) { this.idx = i % stageQs.length; this.revealLevel = "q"; this.render(); },
      reset() { this.idx = 0; this.revealLevel = "q"; this.render(); },
    };
  }

  const STAGE_TABS = [buildStageTab(1), buildStageTab(2), buildStageTab(3), buildStageTab(4), buildStageTab(5)];

  /* =========================================================================
     TAB 6: 宽量跨域抽题（6 道锚点，无限 用 地）
     ========================================================================= */

  const tabWide = {
    idx: 0,
    showAnswer: false,
    render() {
      const q = WIDE_ANCHORS[this.idx % WIDE_ANCHORS.length];
      const W = 780, H = 340;
      let svg = "";
      svg += sketchRect(60, 60, W - 120, H - 120, { seed: `wd-${q.id}`, fill: "var(--paper-card)", stroke: "var(--blue-stroke)", width: 2.4, shadow: true, rx: 10 });
      svg += sketchRect(80, 40, 80, 26, { seed: `wd-chip-${q.id}`, fill: "var(--blue-fill)", stroke: "var(--blue-stroke)", rx: 6 });
      svg += svgText(120, 58, `跨域·${q.id}`, { size: 10.5, mono: true, weight: 800, fill: "var(--blue-text)" });
      svg += sketchRect(W - 200, 40, 140, 26, { seed: `wd-ap-${q.id}`, fill: "var(--red-fill)", stroke: "var(--red-stroke)", rx: 6 });
      svg += svgText(W - 130, 58, `反模式 ${q.anti}`, { size: 10.5, weight: 800, fill: "var(--red-text)" });
      svg += svgText(W / 2, 110, q.q.length > 42 ? q.q.slice(0, 42) + "…" : q.q, { size: 17, weight: 900, fill: "var(--ink)" });
      if (q.q.length > 42) svg += svgText(W / 2, 136, q.q.slice(42, 84) + (q.q.length > 84 ? "…" : ""), { size: 17, weight: 900, fill: "var(--ink)" });
      if (this.showAnswer) {
        svg += sketchRect(100, 178, W - 200, 118, { seed: `wd-ans-${q.id}`, fill: "var(--green-fill)", stroke: "var(--green-stroke)", dashed: true, rx: 8 });
        svg += svgText(W / 2, 202, "正确思路", { size: 13, weight: 900, fill: "var(--green-text)" });
        const lines = [];
        let rem = q.answer;
        while (rem.length > 0 && lines.length < 3) {
          const cut = Math.min(rem.length, 62);
          lines.push(rem.slice(0, cut));
          rem = rem.slice(cut);
        }
        lines.forEach((ln, i) => {
          svg += svgText(W / 2, 230 + i * 18, ln, { size: 11.5, fill: "var(--green-text)" });
        });
        svg += svgText(W / 2, 296, q.chapter, { size: 10, mono: true, fill: "var(--green-text)" });
      } else {
        svg += svgText(W / 2, 210, "先自行思考 60 秒 · 再点下方翻答案", { size: 12.5, mono: true, fill: "var(--ink-muted)" });
      }
      $("stage-host").innerHTML = wrapSvg(W, H, svg);

      setCaption(`宽量抽题第 ${this.idx % WIDE_ANCHORS.length + 1}/6 道 「${q.q.slice(0, 30)}…」`, false);
      setPlaybackUI(0, 0, false);
      $("stage-title").textContent = "宽量跨域抽题（6 道锚点）";
      $("stage-subtitle").textContent = "分数跨 5 阶段，跨度充分体现越代惯性";
      $("stage-header-extra").innerHTML = `<span class="stamp-badge" style="color:var(--blue-stroke)">${q.id}/6</span>`;

      $("invariant-panel").innerHTML = renderStatusCard(
        this.showAnswer ? "warn" : "ok",
        this.showAnswer ? "答案已翻" : "请先思考",
        q.id,
        [
          { label: "锚点跨域", val: q.anti, cls: "red" },
          { label: "返哪章", val: q.chapter.slice(0, 18), cls: "blue" },
        ]
      );

      $("controls-panel").innerHTML = `
        <div class="panel-heading"><span>抽题控制</span></div>
        <div class="ctrl-group">
          <div class="btn-row" style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="action-btn" data-wdp type="button">← 上一道</button>
            <button class="action-btn primary" data-wdn type="button">下一道 →</button>
            <button class="action-btn" data-wdr type="button">随机</button>
          </div>
        </div>
        <div class="ctrl-group">
          <div class="btn-row">
            <button class="action-btn ${this.showAnswer ? "primary" : ""}" data-wda type="button">${this.showAnswer ? "合上答案" : "翻开答案"}</button>
          </div>
        </div>
      `;
      const pr = $("controls-panel").querySelector("[data-wdp]");
      const nx = $("controls-panel").querySelector("[data-wdn]");
      const rd = $("controls-panel").querySelector("[data-wdr]");
      const an = $("controls-panel").querySelector("[data-wda]");
      if (pr) pr.onclick = () => { this.prev(); };
      if (nx) nx.onclick = () => { this.next(); };
      if (rd) rd.onclick = () => { this.idx = Math.floor(Math.random() * WIDE_ANCHORS.length); this.showAnswer = false; this.render(); };
      if (an) an.onclick = () => { this.showAnswer = !this.showAnswer; if (this.showAnswer) awardBadge("wide_answer"); this.render(); };

      $("explainer-panel").innerHTML = renderExplainer(
        "这 6 道为什么能当作「跨域面试卷」？",
        `<p>它们每道都能拆穿 Pass 与 Strong 的差距：不是孤单列出工具名、而是给出在故障层面的正确顺序。重点看「先 起点是什么」与「先 修复什么」与「老话不对的不备案什么是并不备」这几点。</p>`,
        "../11-rubric-calibration-index/",
        "DRILL-11 总索引"
      );
      awardBadge("wide_shuffled");
    },
    next() { this.idx = (this.idx + 1) % WIDE_ANCHORS.length; this.showAnswer = false; this.render(); },
    prev() { this.idx = (this.idx - 1 + WIDE_ANCHORS.length) % WIDE_ANCHORS.length; this.showAnswer = false; this.render(); },
    seek(i) { this.idx = i % WIDE_ANCHORS.length; this.showAnswer = false; this.render(); },
    reset() { this.idx = 0; this.showAnswer = false; this.render(); },
  };

  /* =========================================================================
     TAB 7: 10 类致命反模式卡池
     ========================================================================= */

  const tabAnti = {
    idx: 0,
    render() {
      const a = ANTI_PATTERNS[this.idx % ANTI_PATTERNS.length];
      const W = 780, H = 360;
      let svg = "";
      svg += sketchRect(50, 40, W - 100, H - 80, { seed: `ap-${a.id}`, fill: "var(--paper-card)", stroke: "var(--red-stroke)", width: 2.4, shadow: true, rx: 10 });
      svg += sketchRect(70, 20, 90, 30, { seed: `ap-chip-${a.id}`, fill: "var(--red-fill)", stroke: "var(--red-stroke)", rx: 6 });
      svg += svgText(115, 40, `反模式 ${a.id}`, { size: 11, mono: true, weight: 900, fill: "var(--red-text)" });
      svg += svgText(W / 2, 90, a.name, { size: 22, weight: 900, fill: "var(--ink)" });
      svg += svgText(W / 2, 128, `全书出现 ${a.count} · 典型题目 ${a.example}`, { size: 11, mono: true, fill: "var(--red-stroke)" });
      const lines = [];
      let rem = a.blurb;
      while (rem.length > 0 && lines.length < 4) {
        const cut = Math.min(rem.length, 68);
        lines.push(rem.slice(0, cut));
        rem = rem.slice(cut);
      }
      lines.forEach((ln, i) => {
        svg += svgText(W / 2, 168 + i * 20, ln, { size: 12.5, fill: "var(--ink)" });
      });
      // 左右节拍
      svg += sketchRect(100, 280, 130, 38, { seed: `ap-p-${a.id}`, fill: "var(--paper-bg)", stroke: "var(--ink-muted)", rx: 8 });
      svg += `<g class="svg-clickable" data-ap-prev><rect x="100" y="280" width="130" height="38" fill="transparent"/></g>`;
      svg += svgText(165, 304, "← 上一类", { size: 12, mono: true, weight: 700, fill: "var(--ink)" });
      svg += sketchRect(W - 230, 280, 130, 38, { seed: `ap-n-${a.id}`, fill: "var(--paper-bg)", stroke: "var(--ink-muted)", rx: 8 });
      svg += `<g class="svg-clickable" data-ap-next><rect x="${W - 230}" y="280" width="130" height="38" fill="transparent"/></g>`;
      svg += svgText(W - 165, 304, "下一类 →", { size: 12, mono: true, weight: 700, fill: "var(--ink)" });

      $("stage-host").innerHTML = wrapSvg(W, H, svg);
      setCaption(`致命反模式 ${a.id}「${a.name}」全书命中 ${a.count}· 典型 ${a.example}`, false);
      setPlaybackUI(0, 0, false);
      $("stage-title").textContent = "全书高频 10 类致命反模式总图谱";
      $("stage-subtitle").textContent = "评审任何一道题目先回答「这题是哪种反模式」";
      $("stage-header-extra").innerHTML = `<span class="stamp-badge" style="color:var(--red-stroke)">${a.id}${this.idx + 1}/10</span>`;

      $("invariant-panel").innerHTML = renderStatusCard(
        "warn",
        `反模式 ${a.id}`,
        a.name,
        [
          { label: "命中题数", val: a.count, cls: "red" },
          { label: "典型题", val: a.example.split(",", 1)[0], cls: "" },
          { label: "进度", val: `${this.idx + 1}/10 类`, cls: "blue" },
        ]
      );

      // map of pattern -> small nav grid
      const nav = ANTI_PATTERNS.map((p, i) =>
        `<button class="seg-btn ${i === this.idx ? "active danger-active" : ""}" data-ap-jump="${i}" type="button">${p.id}</button>`
      ).join("");

      $("controls-panel").innerHTML = `
        <div class="panel-heading"><span>反模式选择</span></div>
        <div class="ctrl-group"><div class="seg-control" style="flex-wrap:wrap">${nav}</div></div>
      `;
      $("controls-panel").querySelectorAll("[data-ap-jump]").forEach((b) => {
        b.onclick = () => { this.idx = Number(b.dataset.apJump); this.render(); };
      });
      $("stage-host").querySelector("[data-ap-prev]").onclick = () => { this.prev(); };
      $("stage-host").querySelector("[data-ap-next]").onclick = () => { this.next(); };

      $("explainer-panel").innerHTML = renderExplainer(
        `为什么 ${a.id} 频繁「会拿 Pass 的人连续跌」？`,
        `<p>${esc(a.blurb)}</p>
         <p>「调试加代看的现象，不是一个工具问题，而是管教事的款式问题。」评审中如果发现候选人连续在 A1–A10 同一类上跌2 道，基本就是「调试代」。主持人一直一票降档。</p>`,
        "../11-rubric-calibration-index/",
        "DRILL-11 反模式总图谱"
      );
      awardBadge("anti_cards");
    },
    next() { this.idx = (this.idx + 1) % ANTI_PATTERNS.length; this.render(); },
    prev() { this.idx = (this.idx - 1 + ANTI_PATTERNS.length) % ANTI_PATTERNS.length; this.render(); },
    seek(i) { this.idx = Math.max(0, Math.min(ANTI_PATTERNS.length - 1, i)); this.render(); },
    reset() { this.idx = 0; this.render(); },
  };

  /* =========================================================================
     TAB 8: 11 章全景剧场（5 阶段 × 11 章）
     ========================================================================= */

  const THEATER_ITEMS = [
    { icon: "🧱", name: "DRILL-01", tab: 0, tone: "red", line: "三活余量与Cell洗牌" },
    { icon: "🌐", name: "DRILL-02", tab: 0, tone: "red", line: "CDN / Edge 与弱网" },
    { icon: "🗄", name: "DRILL-03", tab: 1, tone: "purple", line: "DB 高可用与迁移" },
    { icon: "🔥", name: "DRILL-04", tab: 1, tone: "purple", line: "缓存消息与流式过载" },
    { icon: "🌀", name: "DRILL-05", tab: 2, tone: "amber", line: "亚稳态控制回路" },
    { icon: "🧬", name: "DRILL-06", tab: 2, tone: "amber", line: "JVM / Go / 混部 / K8s" },
    { icon: "🏗", name: "DRILL-07", tab: 3, tone: "teal", line: "IaC 与冷启动" },
    { icon: "🔒", name: "DRILL-08", tab: 3, tone: "teal", line: "证书与观测失明" },
    { icon: "⚡", name: "DRILL-09", tab: 4, tone: "green", line: "供电与热失控" },
    { icon: "🤖", name: "DRILL-10", tab: 4, tone: "green", line: "AI Infra + Ops Agent" },
    { icon: "📚", name: "DRILL-11", tab: 4, tone: "slate", line: "评分校准 4 维 + 10 反模式" },
  ];

  const tabTheater = {
    sel: 0,
    render() {
      const items = THEATER_ITEMS;
      this.sel = Math.max(0, Math.min(this.sel, items.length - 1));
      const W = 780, H = 460;
      let svg = "";
      const x0 = 70, x1 = W - 50, y = 118;
      svg += sketchLine(x0, y, x1, y, { seed: "dr-spine", stroke: "var(--ink)", width: 2.6, single: true });
      svg += sketchArrow(x1 - 24, y, x1, y, { seed: "dr-spine-a", stroke: "var(--ink)", width: 2, single: true });
      // 5 stage brackets
      const stageSpans = [
        { s: 0, e: 1, label: "一、全局与边界", tone: "red" },
        { s: 2, e: 3, label: "二、数据面", tone: "purple" },
        { s: 4, e: 5, label: "三、控制与运行", tone: "amber" },
        { s: 6, e: 7, label: "四、平台与安全", tone: "teal" },
        { s: 8, e: 10, label: "五、物理与 AI Infra", tone: "green" },
      ];
      stageSpans.forEach((sp) => {
        const xs = x0 + (sp.s / (items.length - 1)) * (x1 - x0);
        const xe = x0 + (sp.e / (items.length - 1)) * (x1 - x0);
        svg += sketchLine(xs, y - 92, xe, y - 92, { seed: `dr-sp-${sp.s}`, stroke: toneVar(sp.tone, "stroke"), width: 2.2 });
        svg += svgText((xs + xe) / 2, y - 104, sp.label, { size: 10.5, weight: 800, fill: toneVar(sp.tone, "text") });
      });
      items.forEach((it, i) => {
        const x = x0 + (i / (items.length - 1)) * (x1 - x0);
        const up = i % 2 === 0;
        const yy = up ? y - 46 : y + 46;
        const active = i === this.sel;
        svg += sketchLine(x, y, x, yy + (up ? 12 : -12), { seed: `dr-l-${i}`, stroke: active ? toneVar(it.tone, "stroke") : "var(--paper-border)", width: active ? 2.6 : 1.4 });
        svg += sketchCircle(x, yy, active ? 16 : 11, { seed: `dr-c-${i}`, fill: active ? toneVar(it.tone, "fill") : "var(--paper-card)", stroke: toneVar(it.tone, "stroke"), width: active ? 2.8 : 2, shadow: active });
        svg += svgText(x, yy + 3, it.icon, { size: active ? 14 : 10 });
        svg += `<g class="svg-clickable" data-dr-th="${i}"><circle cx="${x}" cy="${yy}" r="20" fill="transparent"/></g>`;
        svg += svgText(x, yy + (up ? -22 : 26), it.name, { size: 9.5, weight: 700, mono: true, fill: active ? toneVar(it.tone, "text") : "var(--ink-muted)" });
      });

      const m = items[this.sel];
      svg += sketchRect(70, 246, W - 140, 152, { seed: "dr-card", fill: toneVar(m.tone, "fill"), stroke: toneVar(m.tone, "stroke"), width: 2.4, shadow: true });
      svg += svgText(W / 2, 282, `${m.icon} ${m.name}`, { size: 22, hand: true, weight: 800, fill: toneVar(m.tone, "text") });
      svg += svgText(W / 2, 314, m.line, { size: 13.5, fill: "var(--ink)" });
      svg += svgText(W / 2, 346, "点上方里程碑或下方按钮跳对应阶段题目", { size: 11, mono: true, fill: toneVar(m.tone, "stroke") });
      svg += svgText(W / 2, 378, `${this.sel + 1} / ${items.length} · 当前：${m.name}`, { size: 10, mono: true, fill: "var(--ink-muted)" });

      $("stage-host").innerHTML = wrapSvg(W, H, svg);
      setCaption(`11 章·5 阶段·50 道推演题·150 条反模式·195 条跨书回链。选中「${m.name}」：${m.line}。`, false);
      setPlaybackUI(this.sel, items.length, true);
      $("stage-title").textContent = "架构评审与故障推演 11 章全景剧场";
      $("stage-subtitle").textContent = "五阶段：边界→有状态→控制→平台安全→物理 AI；索引章评分";
      $("stage-header-extra").innerHTML = `<span class="stamp-badge" style="color:${toneVar(m.tone, "stroke")}">${m.name}</span>`;

      $("invariant-panel").innerHTML = renderStatusCard(
        "ok",
        "评审方法论地图",
        `C${this.sel + 1}/${items.length}`,
        [
          { label: "章节题数", val: "10 章 × 5 题 = 50 道", cls: "blue" },
          { label: "抽题题数", val: "24 道精选 + 6 宽量", cls: "green" },
          { label: "反模式", val: "10 类 A1-A10", cls: "red" },
        ]
      );

      const tabForChapter = this.sel < 10 ? Math.floor(this.sel / 2) : null;
      $("controls-panel").innerHTML = `
        <div class="panel-heading"><span>直跳阶段抽题台</span></div>
        <div class="ctrl-group">
          ${tabForChapter !== null ? `<div class="btn-row" style="margin-top:4px"><button class="action-btn primary" data-dth-go="${tabForChapter}" type="button">直跳阶段 ${tabForChapter + 1} 抽题台 →</button></div>` : '<div style="font-size:11px;color:var(--ink-muted)">DRILL-11 是索引章，不拆落地章节题目，只在其他阶段题目里反复出现。</div>'}
        </div>
        <div class="ctrl-group">
          <div class="ctrl-label"><span>前 / 后切换章节</span></div>
          <div class="btn-row" style="display:flex;gap:8px">
            <button class="action-btn" data-dth-prev type="button">← 上一章</button>
            <button class="action-btn" data-dth-next type="button">下一章 →</button>
          </div>
        </div>
        <div class="ctrl-group">
          <div class="ctrl-label"><span>看致命反模式卡池</span></div>
          <div class="btn-row"><button class="action-btn" data-dth-anti type="button">打开 10 类致命反模式 →</button></div>
        </div>
      `;
      $("controls-panel").querySelectorAll("[data-dth-go]").forEach((b) => {
        b.onclick = () => { PG.switchTab(Number(b.dataset.dthGo)); };
      });
      const pv = $("controls-panel").querySelector("[data-dth-prev]");
      const nx = $("controls-panel").querySelector("[data-dth-next]");
      if (pv) pv.onclick = () => { this.prev(); };
      if (nx) nx.onclick = () => { this.next(); };
      const a = $("controls-panel").querySelector("[data-dth-anti]");
      if (a) a.onclick = () => { PG.switchTab(6); };

      $("explainer-panel").innerHTML = renderExplainer(
        "这本书为何把评审题反查成章、题、反模式三层？",
        `<p>单题卡片是「现状描述 能使用」；反模式卡片是「反复出现的认知结 陈」。这两种不一样：评委胶评以反模式 全同类代来打。毒满足 50 道题导 &quot;反模式 重估&quot;、拿 主成、调樽烂会 下代。</p>`,
        "../11-rubric-calibration-index/",
        "DRILL-11 评分校准索引"
      );
      $("stage-host").querySelectorAll("[data-dr-th]").forEach((g) => { g.onclick = () => { this.sel = Number(g.dataset.drTh); this.render(); }; });
      awardBadge("theater_map");
    },
    next() { this.sel = Math.min(THEATER_ITEMS.length - 1, this.sel + 1); this.render(); },
    prev() { this.sel = Math.max(0, this.sel - 1); this.render(); },
    seek(i) { this.sel = Math.max(0, Math.min(THEATER_ITEMS.length - 1, i)); this.render(); },
    reset() { stopPlayback(); this.sel = 0; this.render(); },
  };

  /* -- Badges & boot ------------------------------------------------ ------- */

  const BADGES = {
    stage1: { icon: "🧱", name: "撕穿边界", desc: "阶段 1 完成一题（全局 vs 边缘）" },
    stage2: { icon: "🗄", name: "有状态", desc: "阶段 2 完成一题（DB / 流式）" },
    stage3: { icon: "🌀", name: "控制专家", desc: "阶段 3 完成一题（亚稳态 / 运行时）" },
    stage4: { icon: "🔒", name: "平台安全", desc: "阶段 4 完成一题（IaC / 观测）" },
    stage5: { icon: "⚡", name: "物理专家", desc: "阶段 5 完成一题（配电 / 散热 / AI）" },
    wide_shuffled: { icon: "🃏", name: "跨域洗牌", desc: "打开宽量抽题" },
    wide_answer: { icon: "🕵", name: "答案看了", desc: "翻开跨域题答案" },
    anti_cards: { icon: "🚩", name: "反模式选彳", desc: "翻阅 10 类致命反模式卡池" },
  };

  const TABS = [
    ...STAGE_TABS,   // 0..4
    tabWide,         // 5
    tabAnti,         // 6
    tabTheater,      // 7
  ];

  const TAB_STATE_FIELDS = {
    0: ["idx", "revealLevel"],
    1: ["idx", "revealLevel"],
    2: ["idx", "revealLevel"],
    3: ["idx", "revealLevel"],
    4: ["idx", "revealLevel"],
    5: ["idx", "showAnswer"],
    6: ["idx"],
    7: ["sel"],
  };

  PG.boot({
    book: {
      slug: "sre-review-drills",
      title: "SRE 架构评审与故障推演",
      siteTitle: "SRE 架构评审与故障推演 · 手绘交互游乐场",
      home: "../",
    },
    tabs: TABS,
    badges: BADGES,
    stateFields: TAB_STATE_FIELDS,
  });
})();
