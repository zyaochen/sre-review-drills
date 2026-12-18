# DRILL-02｜全局容灾与边界｜全球边缘、多 CDN 逃逸与弱网重试五题推演

> 边缘层与移动端评审中最隐蔽的盲区，在于把边缘缓存命中率当成静止常量、把全球聚合大盘当成局部用户体验，以及把客户端重试当成提升成功率的免费午餐。一旦流量跨出数据中心进入全球运营商网络与千万台终端，草率的多 CDN 全量切流、全站 Purge-All、粗放 Vary、多跳无界重试或跨过 36 小时悬崖的 95 计费突发，都足以在数十秒内将局部抖动放大为源站熔断与数十万美元级的成本事故。

## 核心结论

本篇聚焦全球边缘接入、多 CDN 逃逸、边缘缓存安全、端侧观测与移动弱网韧性五道开放推演：主 CDN 切流打穿源站、Edge 缓存键投毒与串页止血、单国运营商断链下的全球假绿、移动端弱网无界重试亚稳态，以及 95 计费突发与平滑削峰取舍。五道题浓缩了公网与端侧评审中最常失手的五条硬约束：

- **边缘切换先算未命中放大系数，再谈备商带宽**：热缓存命中率 96% 时源站只承接 4% 流量，冷备接管后命中率跌到 72% 会令回源暴涨 7 倍并瞬间打穿源站。多 CDN 逃逸必须配合 4 区 Origin Shield、请求合并与 25% 常驻温备，把回源压在 80% 安全水位内。
- **投毒与串页止血严禁全站 Purge-All 或粗放 Vary**：涉用户 PII 或恶意脚本污染必须先堵口再按 `Surrogate-Key` 执行硬清，禁止 Soft Purge 留毒，更禁止全站清除或追加 `Vary: User-Agent, Cookie` 把键空间撕裂十万倍压垮源站。
- **全球全绿大盘掩盖单国断链，观测必须带外切片与多探针仲裁**：包在运营商骨干黑洞丢弃时边缘 5xx 增量恒为零，占全球 0.80% 的单国 ISP 即使 95% 断链也仅令全球混合错误率升至 0.9088%。须靠独立故障域的带外 RUM（$`n\ge 200`$）叠加 3/5 拨测多数派触发单 ASN 局部逃逸，严禁恐慌全球切商。
- **多跳重试按乘积放大，端侧必须锁死单层预算与自适应拒载**：客户端 4 次叠加网关 2 次重试，在 35% 抖动期制造 2.82 倍过载，击穿后端后锁死在 8.20 倍亚稳态。唯一稳态解是取消网关内层重试、锁定 10% 客户端重试预算、强制 Full Jitter 退避，并在端侧落实 `K=2` 自适应拒载与 QUIC 连接迁移。
- **95 计费的杀手是第 433 个 5 分钟窗与隐性云出口税**：30 天 8,640 窗的前 5%（36.0 小时）免窗一旦多跨 1 小时，全月带宽账单立即翻倍；而裸切冷备 CDN 躲峰又会在 35 小时交出 20.16 万美元云源站出口税。最优解是在 34 小时预警水线执行「OTA 错峰 + 预加载减深 + ABR 降 720p」三层平滑削峰。

| 题号 | 场景命题 | 核心物理与排队约束 | 区分 Staff 级的关键判据 | 对应 SRE 正传 |
|---|---|---|---|---|
| 演练 1 | 主 CDN 故障切流打穿源站 | 未命中放大 $`(1-h_c)/(1-h_w)=7\times`$、180 POP 扇出惊群、Zipf 头部集中度 | 算清 112k 击穿 45k 源站墙，以 4 区 Shield + 请求合并压至 28k（62.2%）并用 25% 温备锁热键 | EDGE-03 / EDGE-05 / EDGE-07 / PM-03 |
| 演练 2 | Edge 缓存键投毒与串页 | 键基数爆炸 $`10^5\times`$、全清 340% 源站过载、200 POP 传播尾延迟 | 严分 PII 硬清与非敏感软清，先剥离未入键头再按 3% Tag 硬清并加 Epoch 盐封慢 POP | EDGE-06 / EDGE-08 / SEC-17 / PM-02 |
| 演练 3 | 单国运营商断链假绿 | 幸存者偏差（5xx 增量 0%）、分母稀释 0.9088%、950x 燃烧率、二项检出功效 | 建带外 RUM（$`n\ge 200`$）与 3/5 拨测多数派（降噪 1,238 倍），仅切单 ASN（源站仅占 2.49%） | EDGE-01 / EDGE-02 / EDGE-17 / OBS-13 |
| 演练 4 | 移动端弱网无界重试雪崩 | 乘积重试 $`8.20\times`$、同步重传 400 万 RPS、亚稳态退坑深度 86.35% | 禁多层叠加重试，落地单层 10% 预算 + Full Jitter（降峰 40 倍）+ 端侧 `K=2` 自适应拒载 | EDGE-13 / EDGE-14 / CTL-03 / CTL-07 |
| 演练 5 | 95 计费峰值突发与削峰 | 8,640 窗中 432 免窗 = 36.0h 悬崖、冷备 20% 未命中 72 TB/h 云出口税 | 34h 触发三层无断流削峰精准消去 800 Gbps 省 36 万美元，联算 CDN 95 与云出口税联合成本 | EDGE-12 / EDGE-19 / EDGE-20 / PLT-16 |

![全球边缘与端侧五类失手都源于忽视缓存放大与视角盲区](assets/02-global-edge-cdn-mobile/fig-01.svg)

---

## 演练 1 · 主 CDN 故障切流打穿源站：命中率跌 24 个百分点如何制造 7 倍回源雪崩

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/02.py` 复算）：

- **拓扑与容量基线**：全球电商与资讯平台采用双 CDN 接入。晚高峰总边缘流量 $`Q_{\text{total}} = 400{,}000\text{ RPS}`$，常态主 CDN-A 承接 75%（$`300{,}000\text{ RPS}`$），备 CDN-B 承接 25%（$`100{,}000\text{ RPS}`$，覆盖 180 个边缘 POP）。热缓存稳态下两商边缘命中率（CHR）均为 $`h_{\text{warm}} = 96\%`$（未命中率 4%），日常进入源站的回源负载为 $`Q_{\text{origin,norm}} = 16{,}000\text{ RPS}`$。源站物理饱和上限 $`C_{\text{origin}} = 45{,}000\text{ RPS}`$，80% 安全水位 $`36{,}000\text{ RPS}`$，日常利用率仅 $`35.56\%`$。
- **SLO 与故障触发**：平台可用性 SLO 为 99.95%（30 天错误预算 21.6 分钟），容灾目标为单 CDN 全球中断时 5 分钟内无损逃逸。晚高峰 20:10，主 CDN-A 因控制面缺陷大面积返回 503（形态类似 2021 年 6 月 Fastly 单客户配置触发全球 85% POP 中断 [[1]](https://www.fastly.com/blog/summary-of-june-8-outage)）。备 CDN-B 承诺带宽充足可立即 100% 接管，值班团队准备将 GeoDNS 权重由 75:25 一步切至 0:100。

![主 CDN 故障一步切冷备会把源站瞬间放大 7 倍打穿](assets/02-global-edge-cdn-mobile/fig-02.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「权重切到 0:100 后不到 90 秒，CDN-B 边缘带宽稳稳接住 40 万 RPS，但源站 CPU 瞬间打满 100%、502/504 飙至 70%。备商宣称边缘一切正常、是你源站太弱。前 5 分钟你先查哪三个指标，在没有 Origin Shield 的现场怎么把源站拉回来？」
- **常见卡点**：初级工程师常被日常 35.56% 的源站空闲率麻痹，误以为「能扛 4.5 万、平时才 1.6 万」足以兜底；或慌乱中触发 10 分钟才能就绪的源站扩容，甚至在双商间来回切权重制造二次冷启。
- **观测信号与第一动作**：
  1. 锁定三组信号：CDN-B 实时命中率曲线（确认冷启后从 96% 跌至 72%，把回源推至 112,000 RPS）；源站入口按 URL 聚合的并发重复回源度（确认 180 个 POP 对 Top 200 热键发起同步惊群）；源站排队延迟与连接池占比。
  2. 第一刀直落边缘回源闸口：立刻在 CDN-B 边缘对回源总速率设置硬令牌桶上限 $`32{,}000\text{ RPS}`$（71.11% 利用率，稳低于 80% 红线），优先放行 Tier-0 结算与核心商品详情；对 Tier-1/2 溢出未命中请求强制启用 RFC 5861 `stale-if-error` 与 `stale-while-revalidate` 返回旧快照 [[5]](https://datatracker.ietf.org/doc/html/rfc5861)；若尚未全量切完，立即将切流暂停在第一波（60% 流量 = 240,000 RPS），待 3 分钟热键填充后再推满。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「备商平时已有 25% 活流量，为何切过去命中率还暴跌到 72%？评审桌上有三个方案：A 扩源站至 14 万 RPS 硬扛；B 上 4 区 Origin Shield 加 Request Collapsing；C 砍掉平时 25% 流量改成 0% 冷备加脚本预热。用数字裁决三者。」
- **方案对照**：
  - 揭示高命中率杠杆效应：CDN-B 原有 25% 流量分散在 180 个 POP 且地域、商品分布与 CDN-A 不重叠，骤然涌入 30 万新流量必然触发边缘缓存冷启动。哪怕 CHR 仅跌 12 个百分点（96%→84%），未命中率就已翻 4 倍（4%→16%，回源 64,000 RPS = 142.22% 源站上限），直接击穿源站。
  - 否决方案 A（纯堆源站）：为一年偶发数分钟的冷启把源站常备扩到 140,000 RPS，需额外多购超 211% 的常备算力，日常利用率暴跌至 11.4%，近 88.6% 算力与读库副本常年闲置。
  - 采纳方案 B（4 区 Origin Shield + Request Collapsing）：在 180 个 POP 与源站间部署 4 个区域中心化二级缓存护盾 [[3]](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html) 并开启请求合并（Collapsed Forwarding）[[4]](https://docs.fastly.com/en/guides/request-collapsing)。Top 200 热键同时过期时，180 POP 并发产生的 36,000 路惊群经 POP 内合并与 Shield 二次汇聚锐减至 800 路（扇出降 45 倍，减少 97.78%）；4 区 Shield 同时拦截 75% 边缘冷未命中，将有效未命中率压到 7%，全量 400k 一步切入时源站仅承压 28,000 RPS（62.22% < 80% 安全线）。
  - 否决方案 C（0% 冷备加预热脚本）：Zipf 分布（$`s=1.0`$，$`N=100{,}000`$）下前 1% 对象吸收 61.91% 流量、前 5% 吸收 75.22%。定时脚本永远追不上高峰热点漂移，且 0% 流量会让备商 TLS 证书、WAF 规则与回源白名单暗中漂移失效；保留 25% 常驻真实活流量既低成本锁定头部热键，又持续验活配置。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「如何将单 CDN 全球逃逸升级为 3 分钟无人值守闭环，同时避免备商短抖动引发双商乒乓振荡与请求合并的动态接口踩雷？」
- **根治架构**：
  - 源站负反馈分波切流器：将切流改为 30 秒步进斜坡（75:25 → 45:55 → 15:85 → 0:100），以源站真实利用率 $`<75\%`$ 作为放行门禁，并设切回迟滞（主商持续健康满 15 分钟后每分钟回切 5%）。
  - Collapsed Forwarding 动静隔离护栏：对带 `Cache-Control: private` / `no-store` 或 `Set-Cookie` 的动态接口显式开启 Hit-for-Pass 旁路，严防不可缓存请求在边缘被迫串行排队造成尾延迟雪崩 [[4]](https://docs.fastly.com/en/guides/request-collapsing)。
  - 季度晚高峰实流逃逸 Game Day：在真实晚高峰执行单洲及全量多 CDN 逃逸演练，实测 Shield 命中率与源站峰值曲线，绝不以凌晨低峰报告替代验收。

### 信封背面算术

以下公式与 `spec/calc/02.py` 中 `drill_1_cdn_failover_origin()` 实跑结果逐位一致。

1. **基线回源与 12 个百分点命中率跌落的 4 倍放大**（$`Q_{\text{total}} = 400{,}000\text{ RPS}`$，$`h_{\text{warm}} = 0.96`$，$`C_{\text{origin}} = 45{,}000\text{ RPS}`$）：

$$Q_{\text{origin,norm}} = 400{,}000 \times 0.04 = 16{,}000.0\text{ RPS}\;(\rho = 35.56\%)$$

$$A_{96\to 84} = \frac{1 - 0.84}{1 - 0.96} = 4.00\times \;\Longrightarrow\; Q_{\text{origin,mild}} = 64{,}000.0\text{ RPS}\;(\rho = 142.22\%)$$

2. **一步全切冷备的 7 倍击穿与 10 秒积压**（$`h_{\text{cold}} = 0.72`$）：

$$A_{96\to 72} = \frac{0.28}{0.04} = 7.00\times, \qquad Q_{\text{origin,cold}} = 112{,}000.0\text{ RPS}\;(\rho = 248.89\%)$$

每秒净增队列 $`112{,}000 - 45{,}000 = 67{,}000.0\text{ RPS}`$，仅 10 秒就堆积 $`670{,}000.0`$ 个超时请求。

3. **4 区 Origin Shield + 请求合并护源与无 Shield 应急波次**（180 POP、200 热键、4 Shield 吸收 75% 冷未命中）：

$$F_{\text{raw}} = 200 \times 180 = 36{,}000 \;\longrightarrow\; F_{\text{shield}} = 200 \times 4 = 800\quad(45.0\times\text{ 降幅，}-97.78\%)$$

$$m_{\text{eff}} = 0.28 \times (1 - 0.75) = 0.0700 \;\Longrightarrow\; Q_{\text{origin,shield}} = 28{,}000.0\text{ RPS}\;(\rho = 62.22\% < 80\%)$$

应急无 Shield 时，第一波切 60%（原始回源 $`67{,}200.0\text{ RPS}`$），回源限流至 $`32{,}000\text{ RPS}`$（71.11%），其余 $`35{,}200.0\text{ RPS}`$ 由 `stale-if-error` 承接。

4. **Zipf 头部热键集中度**（$`N = 100{,}000`$，$`s = 1.0`$）：

$$\text{Top }1\% = \frac{H(1{,}000)}{H(100{,}000)} = 61.91\%, \qquad \text{Top }5\% = \frac{H(5{,}000)}{H(100{,}000)} = 75.22\%$$

```text
# spec/calc/02.py --json -> drill_1 复算输出
norm: 400k * 4% = 16,000.0 RPS (35.56% of 45k)
mild drop (96%->84%): 4.00x -> 64,000.0 RPS (142.22%, already saturated)
cold cutover (96%->72%): 7.00x -> 112,000.0 RPS (248.89%, +67,000/s -> 670,000 backlog in 10s)
hot-key fanout: 200 * 180 = 36,000 -> 200 * 4 = 800 (45.0x reduction, -97.78%)
4-region Origin Shield (75% hit): eff_miss=7.00% -> 28,000.0 RPS (62.22% < 80% safe)
no-shield Wave-1 (60%): raw 67,200 -> cap 32,000 (71.11%) + 35,200 stale-if-error
Zipf(s=1.0, N=100k): Top 1% = 61.91%, Top 5% = 75.22%
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 放大定界直觉 | 指出冷备缓存命中率下降会打爆源站，不盲信日常 35.56% 利用率。 | 推导未命中放大公式，算出 7 倍（112k RPS）击穿与 10 秒 67 万积压。 | 点破 96%→84% 仅跌 12 个百分点即 4 倍打穿源站，并拆出 180 POP 36,000 路惊群扇出。 |
| 现场止血动作 | 提议分批切流与回源限流，避免指望故障时拉新机。 | 给出无 Shield 现场的 32k 限流（71.11%）加 RFC 5861 `stale-if-error` 承接 35.2k 组合动作。 | 明确 Collapsed Forwarding 需用 Hit-for-Pass 豁免不可缓存动态路径，防止串行阻塞尾延迟。 |
| 长期多商架构 | 知道部署 Origin Shield 并保留常驻备商流量。 | 证明 4 区 Shield 将峰值回源压至 28k（62.22%）并降 45 倍热键扇出，否定 140k 堆硬件。 | 用 Zipf 调和级数定量论证 25% 温备锁住 61.91%–75.22% 热键，设计带水位负反馈与回切迟滞的控制器。 |

### 致命反模式

- **反模式 1：以备商边缘带宽冗余替代源站回源容量评审**。2021 年 Fastly 全球 503 中断期间 [[1]](https://www.fastly.com/blog/summary-of-june-8-outage)，多个多 CDN 站点因一步裸切冷备触发回源放大直接击穿源站，将单 CDN 故障升级为全站双灭。
- **反模式 2：备 CDN 平时设为 0% 冷备省维护费**。0% 流量既让缓存彻底冰冷，又让证书、WAF 与回源白名单暗中失配，真切流时先撞 403/525 错失止血窗。
- **反模式 3：无视不可缓存响应开启全局请求合并**。将带用户私密状态的 URL 纳入 Collapsed Forwarding 会把并发请求强行串行化，瞬间拖垮 P99 延迟 [[4]](https://docs.fastly.com/en/guides/request-collapsing)。

### 回归 SRE 正传

- [EDGE-03｜多 CDN 融合与实时切换：健康探测防震荡、权重收敛闭环与单商退化逃逸](https://zyaochen.github.io/sre-edge/03-multi-cdn-orchestration/)：详解多 CDN 权重闭环、温备比例与切回迟滞。
- [EDGE-05｜多层 CDN 缓存与 Origin Shield](https://zyaochen.github.io/sre-edge/05-multi-tier-cache-origin-shield/) 与 [EDGE-07｜请求合并与回源惊群治理](https://zyaochen.github.io/sre-edge/07-request-coalescing-thundering-herd/)：深入二级护盾与 Hit-for-Pass 避坑。
- [PM-03｜Fastly 2021 全球 503：单客户有效配置如何引爆潜伏缺陷](https://zyaochen.github.io/outage-anatomy/03-fastly-2021-edge-503/)：复盘单家全球 CDN 瞬间 503 的跨层冲击。

---

## 演练 2 · Edge 缓存键投毒与多租户串页止血：为何全站 Purge-All 与粗放 Vary 会制造二次雪崩

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/02.py` 复算）：

- **拓扑与基线规模**：多租户 SaaS 与门户平台前置 200 个边缘 CDN POP，全站峰值 $`Q_{\text{total}} = 120{,}000\text{ RPS}`$，常态命中率 $`h_{\text{warm}} = 92\%`$（回源 $`9{,}600\text{ RPS}`$）。源站物理上限 $`C_{\text{origin}} = 30{,}000\text{ RPS}`$（80% 安全水位 $`24{,}000\text{ RPS}`$），日常利用率 $`32.00\%`$。
- **双线安全事故突发**：SOC 与客服同时报出两起边缘缓存灾难：
  1. **未入键头缓存投毒**：公共落地页（$`500\text{ RPS}`$，`s-maxage=3600` 秒）的缓存键仅含 `(scheme, host, path)`，却透传客户端可控的 `X-Forwarded-Host` 给源站拼装 `<script src>` [[7]](https://portswigger.net/web-security/web-cache-poisoning)，攻击者已将恶意脚本页面投毒写入 200 个 POP。
  2. **Web Cache Deception 串页**：边缘存在一条遗留规则，凡 `.css/.js` 结尾路径强制忽略源站缓存头缓存 1 小时；但后端路由对 `/account/profile/x.css` 宽松截断后缀，直接返回已登录用户的个人资料 HTML（含邮箱与账单摘要，200 OK）[[8]](https://portswigger.net/web-security/web-cache-deception)，导致多租户账户资料被边缘公开串页。
- **现场争议**：安全负责人要求 1 分钟内全站执行 Purge-All（`/*`）清空所有缓存；前端提议立刻对全站追加 `Vary: User-Agent, Cookie, X-Tenant-Id` 以彻底防串页。

![边缘缓存投毒止血必须区分 PII 硬清与非敏感软清](assets/02-global-edge-cdn-mobile/fig-03.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「落地页每拖 12 分钟就暴露 36 万次，且 PII 正在串页外泄。安全官催你点下全站 Purge-All，你点不点？前 5 分钟的操作次序错一步会造成什么灾难？」
- **常见卡点**：最危险的错序是「先 Purge 后改规则」——漏洞未堵时清空缓存，攻击者与正常登录用户在 1 秒内就会把 200 个 POP 重新投毒填满。第二大错是顺从情绪执行全站 Purge-All，把源站瞬间推到 340% 彻底熔断；第三大错是对 PII 污染误用 CDN 的 Soft Purge（刷新前继续对外吐旧毒响应）。
- **观测信号与第一动作**：
  1. 锁定三组信号：提取污染响应的 `Age`、`X-Cache` 与 `Surrogate-Key` 锁定波及切片（确认仅占全站 3% 即 3,600 RPS）；定位边缘生效的 Cache Key 规则与 `.css/.js` 强制缓存 Override 规则；确认源站可用安全余量（14,400 RPS）。
  2. 严格执行「先堵口 → 再精准硬清 → Epoch 盐兜底慢 POP」三步曲：
     - 0–90 秒堵口：在边缘立即剥离不可信 `X-Forwarded-Host` / `X-Original-URL` 头，下线按后缀覆写 `Cache-Control` 的规则，强制尊重源站 `private, no-store` 且校验响应 MIME 类型 [[6]](https://datatracker.ietf.org/doc/html/rfc9111)。
     - 90–150 秒精准硬清：否决全站 Purge-All（会打爆源站至 102,000 RPS），改为按 `Surrogate-Key` 对受波及的 3% 切片执行 Hard Purge（物理删除、禁 `stale-while-revalidate`）[[10]](https://docs.fastly.com/en/guides/working-with-surrogate-keys) [[11]](https://developers.cloudflare.com/cache/how-to/purge-cache/)，净增回源仅 3,312 RPS，源站总负载仅升至 12,912 RPS（43.04%）。
     - 兜底滞后 POP：对污染落地页同步递增边缘内部 Cache-Key Epoch 版本盐（`v1 -> v2`），瞬间逻辑绕过 2 个因断连滞后 180 秒的掉队 POP，将原本会继续外泄的 900 次毒响应直接归零。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「前端坚持上线 `Vary: User-Agent, Cookie, X-Tenant-Id`，运营推广链接还带 25 种 `utm_*` 参数。算出这个方案的源站代价，并给出不降命中率的缓存键归一化契约。」
- **方案对照**：
  - 拆穿 `Vary` 键爆炸：依据 RFC 9111，共享缓存会把 `Vary` 指定的每个请求头原始值并入二次查找键 [[6]](https://datatracker.ietf.org/doc/html/rfc9111)。仅公网 4,000 种原始 `User-Agent` 叠加 25 种 `utm_*` 参数就让键空间膨胀 100,000 倍；再加每人唯一的 `Cookie`，命中率立刻从 92% 跌破 12%，持续回源飙至 105,600 RPS（源站极限的 352.00%），等同拆掉全站 CDN。
  - 最小白名单归一化契约 [[9]](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/controlling-the-cache-key.html)：
    1. 鉴权强隔离：含 `Cookie` 或 `Authorization` 的账户页强制返回 `Cache-Control: private, no-store`，严禁试图靠 `Vary: Cookie` 进共享缓存。
    2. 低基数折叠：边缘计算缓存键前把 4,000 种 UA 折叠为 3 档设备桶（`desktop / mobile / tablet`），合法租户身份经白名单校验后入键，仅保留 2–3 个必需查询参数并按字典序排序，剔除全部 `utm_*` 追踪参数。
    3. 未入键头零信任：凡未显式进入 Cache Key 的请求头，边缘回源前一律剥离或禁止源站用于拼装响应与跳转链接 [[7]](https://portswigger.net/web-security/web-cache-poisoning)。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「如何用平台工程护栏确保未来数百名研发变更路由或 CDN 规则时，既不再引入串页漏洞，也不会有人半夜误触全站 Purge-All？」
- **根治架构**：
  - 无 Cookie 静态域分离与严格路由匹配：公开静态资产迁至独立无 Cookie 域名，主业务域彻底禁用后缀强制缓存规则；后端关闭宽松路径截断，对 `/account/profile/x.css` 返回标准 404 [[8]](https://portswigger.net/web-security/web-cache-deception)。
  - 边缘写入前不变量钩子：写入共享缓存前自动校验两项红线——响应带 `Set-Cookie` 或请求带会话 Cookie 且无显式 `Surrogate-Control: public` 时拒绝入库；静态后缀 URL 返回 `text/html` 时拒绝入库并触发安全告警。
  - 分级 Purge 控制面与规则灰度门禁：禁用单人全站 Purge-All 按钮（设双人审批与源站余量熔断），强制全站打标 `tenant/route/asset` 三层 `Surrogate-Key`；CI 集成未入键头与后缀欺骗自动化探测，且借鉴 Cloudflare 2019 WAF 正则事故教训 [[2]](https://blog.cloudflare.com/details-of-the-cloudflare-outage-on-july-2-2019/)，边缘规则变更必须经灰度 POP 与 CPU 耗时门禁。

### 信封背面算术

以下公式与 `spec/calc/02.py` 中 `drill_2_cache_poison_purge()` 实跑结果逐位一致。

1. **基线负载与污染页面暴露面**（$`Q_{\text{total}} = 120{,}000\text{ RPS}`$，$`h_{\text{warm}} = 0.92`$，$`C_{\text{origin}} = 30{,}000\text{ RPS}`$）：

$$Q_{\text{origin,norm}} = 120{,}000 \times 0.08 = 9{,}600.0\text{ RPS}\;(\rho = 32.00\%)$$

$$E_{\text{1h}} = 500 \times 3{,}600 = 1{,}800{,}000\text{ 次}, \qquad E_{\text{12m}} = 500 \times 720 = 360{,}000\text{ 次}$$

2. **反模式击穿倍率（全站 Purge-All 与粗放 `Vary: User-Agent`）**：

$$Q_{\text{purge,all}} = 120{,}000 \times (1 - 0.15) = 102{,}000.0\text{ RPS}\;\left(\rho = 340.00\%,\;10.625\times\right)$$

$$K_{\text{card}} = 4{,}000 \times 25 = 100{,}000\times, \qquad Q_{\text{vary,ua}} = 120{,}000 \times (1 - 0.12) = 105{,}600.0\text{ RPS}\;(\rho = 352.00\%)$$

3. **3% 切片 Surrogate-Key 硬清与掉队 POP 残余泄露**：

$$\Delta Q_{\text{surgical}} = 3{,}600 \times 0.92 = 3{,}312.0\text{ RPS} \;\Longrightarrow\; Q_{\text{origin,surgical}} = 12{,}912.0\text{ RPS}\;(\rho = 43.04\% < 80\%)$$

$$E_{\text{straggler}} = 500 \times \frac{2}{200} \times 180 = 900\text{ 次残余泄露（递增 Epoch 盐即刻归零）}$$

```text
# spec/calc/02.py --json -> drill_2 复算输出
baseline: 120k * 8% = 9,600.0 RPS (32.00% of 30k safe 24k)
poison exposure: 500 RPS * 3600s = 1,800,000 (12m delay = 360,000)
Purge-All (CHR->15%): 102,000.0 RPS (340.00%, 10.625x surge)
Vary UA+UTM (4000*25=100,000x, CHR->12%): 105,600.0 RPS (352.00%)
Surrogate-Key 3% slice hard purge: +3,312.0 -> 12,912.0 RPS (43.04% < 80%)
straggler tail (2/200 POPs lag 180s): 900 residual poisoned responses (zeroed by Epoch salt)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 应急止血顺序 | 反对全站 Purge-All，知道先改规则再清缓存。 | 严分 PII 必须 Hard Purge（禁 Soft Purge），算出 3% 切片硬清源站仅 43.04% 而全清达 340%。 | 识别 2/200 掉队 POP 滞后 180 秒泄出 900 次毒响应的风险，叠加 Cache-Key Epoch 盐瞬间逻辑隔离。 |
| 缓存键与 Vary 治理 | 指出 `Vary: Cookie/UA` 会毁掉命中率。 | 算出 10 万倍基数爆炸与 352% 源站击穿，提出 3 档设备桶与白名单查询参数归一化。 | 确立「未入键头剥离」「鉴权页强制 `private, no-store`」「静态规则必校 MIME」三条边缘不变量。 |
| 平台防复发设计 | 建议清理遗留后缀规则并加强评审。 | 提出无 Cookie 静态域分离、关闭后端路径截断与三层 `Surrogate-Key` 体系。 | 设计写入前自动安全钩子、Purge-All 双人审批熔断及 CI 自动化投毒回归门禁。 |

### 致命反模式

- **反模式 1：先 Purge 后堵漏洞，或对 PII 泄露使用 Soft Purge**。漏洞未封清缓存只会 1 秒重毒；Soft Purge 在异步回源期间继续对外派发他人隐私页面，扩大合规事故 [[10]](https://docs.fastly.com/en/guides/working-with-surrogate-keys)。
- **反模式 2：恐慌按下全站 Purge-All 或追加 `Vary: User-Agent, Cookie`**。两者都会瞬间掀翻 92% 边缘护盾，把 10 万+ RPS 砸垮 3 万上限源站，将 3% 切片故障升级为全站宕机。
- **反模式 3：仅凭 URL 文件后缀在边缘强行覆写源站缓存头**。后端路由宽容解析与边缘后缀正则的语义错位，是 Web Cache Deception 串页的经典根因 [[8]](https://portswigger.net/web-security/web-cache-deception)。

### 回归 SRE 正传

- [EDGE-06｜缓存键设计与缓存投毒防线：查询参数爆炸、Vary 碎片化与 Web Cache Deception](https://zyaochen.github.io/sre-edge/06-cache-key-vary-poisoning/)：剖析 Unkeyed Header 投毒与 Vary 爆炸边界。
- [EDGE-08｜全局瞬时失效与版本化缓存](https://zyaochen.github.io/sre-edge/08-global-purge-cache-invalidation/)：详解 Hard/Soft Purge、掉队 POP 尾延迟与 Epoch 盐兜底。
- [SEC-17｜应用边界防护与规则安全变更](https://zyaochen.github.io/sre-security/17-waf-bot-edge-guardrails/) 与 [PM-02｜Cloudflare 2019 WAF 事故](https://zyaochen.github.io/outage-anatomy/02-cloudflare-2019-waf-regex/)：强调应急边缘规则同样须过灰度与 CPU 耗时门禁。

---

## 演练 3 · 单国运营商 BGP/DNS 断链但全球大盘全绿：拆穿分母稀释与幸存者偏差

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/02.py` 复算）：

- **全球与局部占比**：全球短视频与社交应用覆盖 40 个国家，峰值总流量 $`Q_{\text{global}} = 500{,}000\text{ RPS}`$，基线端到端失败率 $`e_{\text{base}} = 0.15\%`$，分钟级自然流量波动 $`\pm 2.50\%`$（$`\pm 12{,}500\text{ RPS}`$）。Country-X 占全球 2.0%（$`10{,}000\text{ RPS}`$），其最大移动运营商 ISP-M 占该国 40%，即 $`Q_{\text{isp}} = 4{,}000\text{ RPS}`$（仅占全球 $`0.80\%`$，对应约 80 万日活用户）。平台全局告警红线为「全站错误率连续 3 分钟超过 1.0%」，人群 SLO 为 99.9%。
- **全绿大盘下的黑洞**：下午客服与社媒涌入大量 Country-X 用户白屏投诉，但战情大盘上主 CDN-A 5xx 曲线稳在 0.08%、全球 QPS 曲线无异常，连全站混合错误率也仅 0.91%，零 P1 告警。真相是 ISP-M 国际出口发生 BGP 路由泄露与黑洞（符合 RFC 7908 分类 [[12]](https://datatracker.ietf.org/doc/html/rfc7908)），95% 数据包未抵达 CDN-A 即在骨干网丢弃；而端侧原有 RUM 上报域名也挂在 CDN-A 下，一并失明。业务方施压要求「立即全球切走 CDN-A」。

![单国黑洞靠带外 RUM 切片与 3/5 拨测多数派破除全绿假象](assets/02-global-edge-cdn-mobile/fig-04.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「服务端 5xx、全球流量甚至原有 RUM 面板全绿，你前 5 分钟怎么坐实是 ISP-M 到 CDN-A 的公网断链而非 App 崩溃？面对业务方要求全球切备 CDN-B，为什么必须顶住压力？」
- **常见卡点**：被「服务端 5xx 恒为 0」的幸存者偏差困在微服务日志里空转；或顺从恐慌把全球 50 万 RPS 切往 CDN-B，以 28% 冷未命中向 45k 上限源站砸出 140,000 RPS（311.11%），亲手把 0.80% 用户的局部黑洞变成 100% 全球雪崩。
- **观测信号与第一动作**：
  1. 锁定三组跨视角信号：查带外第三方 BGP Looking Glass 与运营商合成拨测（坐实 ISP-M → CDN-A 95% 超时而 ISP-M → CDN-B 100% 正常）；下钻 `(Country, ASN)` 维度边缘接入 QPS 环比（ISP-M 切片瞬间跌去 95%）；读带外回传的 W3C Navigation Timing 分段计时 [[14]](https://www.w3.org/TR/navigation-timing-2/)（锁定阻塞在 `domainLookup` / `connect`，排除应用层闪退）。
  2. 执行手术刀级局部逃逸：坚决否决全球切商，依托支持 EDNS0 Client Subnet（RFC 7871 [[13]](https://datatracker.ietf.org/doc/html/rfc7871)）的 GSLB 与移动端 HTTP-DNS 策略，仅把 ISP-M 的 ASN 前缀（或最宽放至 Country-X 整国）切向 CDN-B。单 ISP 局部切流仅增 1,120 RPS 源站冷未命中（占源站上限 2.49%），切整国也仅增 2,800 RPS（6.22%），2 分钟救活 80 万受灾用户且全球零扰动。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「观测团队提出两案：A 对 40 国 × 500 个 ASN 切片全部配置『1 分钟错率超 5% 就响 P1』；B 每运营商放 1 台合成拨测探针，单探针失败即自动切商。从数理统计算出两案为何灾难，并定出正确门限。」
- **方案对照**：
  - 拆解方案 A（小样本误报风暴）：大量长尾 ASN 夜间每分钟仅 5–20 个请求，偶然超时 1 次即破 5% 狂响电话。经二项分布精确核算，设为「每分钟样本 $`n\ge 200`$ 且失败 $`k\ge 10`$（5%）」时，健康基线 $`p_0=0.5\%`$ 下单切片误报率低至 $`9.256 \times 10^{-8}`$，而在真实退化 $`p_1=10\%`$ 下检出功效高达 99.65%，兼顾近零误报与高灵敏度。
  - 拆解方案 B（单探针误切振荡）：单台公网末梢探针天然有约 2% 抖动误报，5 探针若按「1-of-5 即报警」组合误报率高达 9.61%；改为「3-of-5 多数派仲裁」后误报率骤降至 0.00776%（噪点直降 1,237.8 倍）。
  - 人群 SLO 燃烧率视角：按 ISP-M 人群自身 99.9% SLO（30 天预算 43.2 分钟）算，95% 断链燃烧率高达 950 倍——54.6 秒烧光 2% 快速告警预算，45.47 分钟烧光整月预算。告警必须下沉至重点国家与头部 ASN 切片的局部燃烧率。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「若运营商黑洞发生在移动端冷启动阶段，App 还没拿到下发配置且主域失联，端侧与带外观测怎么建最后一道自愈防线？」
- **根治架构**：
  - 故障域解耦的带外 RUM 通道：RUM 采集域名独立托管于与主业务不同的云商、独立 CDN 与直连 IP 池，Web 端采用 `Navigator.sendBeacon()` [[15]](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon)、移动端采用本地环形队列「断网暂存 + 换网补报」，彻底打破观测自依赖。
  - 端侧静态兜底与多线路竞速逃逸：App 内置签名版多 CDN/直连 IP 兜底表，结合 HTTP-DNS 绕过劫持递归解析；主通道 1.5 秒连续两次建连超时后，端侧自动小比例探活并本地切换至 CDN-B，同时经带外信标上报局部自愈事件供控制面收敛。
  - 可控 BGP Community 与常态黑洞演练：在核心市场预置按 IXP/ASN 局部调整的 BGP 逃逸策略，每半年注入一次单国单 ASN 黑洞演练，确保从发现到局部切流全链路在 3 分钟内收口。

### 信封背面算术

以下公式与 `spec/calc/02.py` 中 `drill_3_isp_blackhole_rum()` 实跑结果逐位一致。

1. **幸存者偏差与分母稀释**（$`Q_{\text{global}} = 500{,}000\text{ RPS}`$，ISP-M = $`4{,}000\text{ RPS}`$ 即 $`0.80\%`$，黑洞丢包 95%）：

- 边缘 5xx 增量 = $`0.00\%`$；全球流量跌幅 $`3{,}800 / 500{,}000 = 0.76\% \ll \pm 2.50\%`$ 自然抖动；
- 全球聚合混合错误率：

$$e_{\text{global,mixed}} = 0.15\% \times 0.9920 + 95\% \times 0.0080 = 0.9088\% < 1.00\%\text{（未触告警）}$$

2. **局部人群 99.9% SLO 燃烧率**（30 天预算 $`43.20\text{ min}`$）：

$$\text{Burn Rate} = \frac{0.95}{0.001} = 950.0\times, \qquad T_{\text{exhaust}} = \frac{43.20}{0.95} = 45.47\text{ min}, \qquad T_{2\%} = 54.6\text{ s}$$

3. **切片 RUM 统计功效与 3/5 拨测多数派降噪**（精确二项上尾）：

- RUM（$`n = 200\text{ /min},\; k \ge 10`$）：健康期 $`p_0 = 0.5\%`$ 时 $`\text{FPR} = 9.256 \times 10^{-8}`$；退化期 $`p_1 = 10\%`$ 时 $`\text{Power} = 99.65\%`$。
- 5 探针合成拨测（单探针误报 $`q = 2\%`$）：1-of-5 误报 $`9.61\%`$ vs 3-of-5 误报 $`0.00776\%`$（降噪 $`1{,}237.8\times`$）。

4. **局部逃逸 vs 全球恐慌切流的源站冲击**（45k 源站，28% 冷未命中）：

$$Q_{\text{ISP}} = 1{,}120.0\text{ RPS}\;(\text{占源站上限 }2.49\%), \quad Q_{\text{Country}} = 2{,}800.0\text{ RPS}\;(\text{占 }6.22\%), \quad Q_{\text{Global}} = 140{,}000.0\text{ RPS}\;(\text{达 }311.11\%)$$

```text
# spec/calc/02.py --json -> drill_3 复算输出
ISP-M slice: 4,000 RPS (0.80% global), 95% drop -> 3,800 RPS (-0.76% vs +-2.5% jitter)
global mixed error: 0.15%*0.992 + 95%*0.008 = 0.9088% (< 1.0% threshold)
cohort 99.9% SLO (43.2 min/30d): burn=950.0x, 2% page in 54.6s, 100% gone in 45.47 min
RUM (n=200, k>=10): FPR=9.256e-08 (p0=0.5%), Power=99.65% (p1=10%)
Synthetic quorum (5 probes, q=2%): 1-of-5 FP=9.61% vs 3-of-5 FP=0.00776% (1,237.8x quieter)
Origin cold-miss impact: ISP=1,120 (+2.49%), Country=2,800 (+6.22%), Global panic=140,000 (+311.11%)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 盲区洞察定界 | 识别 5xx 捕获不到公网黑洞，提出查地区拨测与分国流量。 | 量化 0.80% 分母稀释（0.9088% < 1%）与 0.76% 流量跌幅被抖动淹没，并点出 RUM 同域自依赖。 | 算出人群 950x 燃烧率与 45.47 分钟耗尽预算，结合 Navigation Timing 与 Looking Glass 速定网络断链。 |
| 逃逸爆炸半径 | 反对全球切商，主张只切受影响国家或运营商。 | 精确对比单 ISP（+2.49%）、单国（+6.22%）与全球恐慌切流（+311.11% 打穿源站）的源站代价。 | 联动 EDNS0 ECS、HTTP-DNS 与端侧静态竞速兜底，实现秒级局部逃逸且杜绝端侧无序乱切。 |
| 统计告警设计 | 知道小样本会误报，提议加样本量门槛或多探针。 | 用二项分布证明 `n≥200, k≥10` 达 `9.256e-8` 误报 / 99.65% 功效，3/5 拨测降噪 1,238 倍。 | 设计独立故障域带外 RUM（含断网本地缓冲补报）与分层人群切片 SLO 治理体系。 |

### 致命反模式

- **反模式 1：将端侧 RUM 上报域托管在与主业务相同的 CDN 前缀下**。黑洞同时吞噬业务包与错误信标，令监控面板呈现零报错完美假绿。
- **反模式 2：只盯全球聚合错误率，或因单国舆情恐慌触发全球切商**。全球分母抹平 1% 以下区域灾难，而全球盲切则直接把 0.80% 局部故障放大成 100% 全球源站雪崩。
- **反模式 3：不设最小样本量或凭单台探针自动切 CDN**。单探针 2% 抖动会让 1-of-5 策略误报率冲到 9.61%，引发高频缓存清空与路由抖动。

### 回归 SRE 正传

- [EDGE-17｜全球 RUM 与合成拨测体系](https://zyaochen.github.io/sre-edge/17-global-rum-synthetic-observability/) 与 [OBS-13｜黑盒拨测与真实用户体验（RUM）](https://zyaochen.github.io/sre-observability/13-synthetic-rum-blackbox/)：深入带外信标、切片告警与多数派拨测。
- [EDGE-01｜Anycast 与边缘接入](https://zyaochen.github.io/sre-edge/01-anycast-bgp-edge-ingress/) 与 [EDGE-02｜DNS 全球流量调度](https://zyaochen.github.io/sre-edge/02-dns-global-traffic-routing/)：落地 EDNS0 ECS 与 BGP 局部逃逸。
- [NET-11｜互联网边界与全局调度](https://zyaochen.github.io/sre-network/11-internet-bgp-anycast/)：剖析 BGP 路由泄露机理与跨国互联路径诊断。

---

## 演练 4 · 移动端弱网无界重试引发网关雪崩：多跳乘积亚稳态与客户端自适应熔断

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/02.py` 复算）：

- **拓扑与基线规模**：移动 App 晚高峰 200 万活跃终端产生动态 API 常态流量 $`Q_0 = 100{,}000\text{ RPS}`$。边缘 API 网关上限 $`C_{\text{gw}} = 160{,}000\text{ RPS}`$（安全 80% = $`128{,}000\text{ RPS}`$），下游业务集群上限 $`C_{\text{be}} = 140{,}000\text{ RPS}`$（安全 80% = $`112{,}000\text{ RPS}`$），常态单次失败率 0.1%。
- **潜伏的多跳重试配置**：移动端 SDK 设 `max_retries = 4`（共 5 次尝试）且固定 500 ms 无抖动重传；API 网关内部又配 `max_retries = 2`（共 3 次尝试）；外加用户转圈时下拉刷新带来 $`1.25\times`$ 人工重发。
- **15 秒毛刺引发永久死锁**：21:00 下游发生仅持续 15 秒的短暂抖动，由于端侧超时短于网关内层重试拉伸后的总耗时且叠加弱网丢包，客户端与网关两层各自观测到的单次超时/失败率同步升至 $`p_{\text{blip}} = 35\%`$。15 秒后原始根因彻底消失，但全站却陷入永久瘫痪——后端到达率飙至 8.2 倍常态、两层观测失败率锁死 80%，重启节点立刻被秒杀。

![多跳弱网重试会锁入 8.20 倍亚稳态，靠客户端自适应限流破环](assets/02-global-edge-cdn-mobile/fig-05.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「原始抖动在 21:00:15 已恢复，8 分钟后后端依然 80% 报错死锁、重启无果。前 5 分钟怎么定性『亚稳态』，在老版本 App 来不及发版的前提下怎么一刀把系统拽出泥潭？」
- **常见卡点**：死盯已消失的原始根因或反复滚动重启后端 Pod，忽视了 OSDI 2022 论文揭示的亚稳态维持机理——触发因素移除后，重试与队列积压正反馈仍会无限期锁死系统 [[18]](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)；或只敢小幅限流 20%，根本压不穿 820k 到 112k 的退坑深渊。
- **观测信号与第一动作**：
  1. 锁定三组证据：入口新建用户会话稳定但后端 QPS 飙至 820,230 RPS（坐实 8.20 倍纯重试放大）；按 `X-Retry-Attempt` 拆解确认 87% 以上为重试包，且网关每 500 ms 出现剧烈脉冲锯齿；核实原始下游依赖已全绿。
  2. 第一刀「双层斩重试 + 边缘深度 429 除颤」：立刻在 API 网关层动态关闭内部重试（$`r_{\text{gw}} = 0`$），瞬间砍去 2.44 倍乘法因子；同步在最外层边缘对非核心读接口与重试流量直接返回静态 `HTTP 429` 附 `Retry-After: 10`，将透传后端的流量一次性深度弃载至少 86.35%（压回 112,000 RPS 安全线以下）。待队列清空 30 秒、失败率回落至 1% 以下后，再分波放开闸门 [[18]](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「移动端坚称弱网不能取消重试。请定量算清：（1）两层叠加在 35% 与 80% 失败率下的精确倍率；（2）20 万端固定 500 ms 重传为什么会把网关打穿 25 倍；（3）如何既保弱网体验又把最坏放大锁死在 1.10 倍以内？」
- **方案对照**：
  - 多跳乘积算术：单层 $`r`$ 次重试的期望尝试倍数为 $`(1-p^{r+1})/(1-p)`$。$`p=35\%`$ 时，端 1.5304x × 网关 1.4725x × 手刷 1.25x = 2.8169x，瞬间将 281,685.8 RPS 砸穿 140k 后端（201.20%）；饱和后 $`p`$ 攀至 80%，仅机器两层就达 $`3.3616 \times 2.4400 = 8.2023\times`$（820,230.4 RPS = 585.88%），永久锁死。
  - 同步惊群 vs Full Jitter：200,000 台终端同时超时后固定 500 ms 重传，落在 50 ms 时钟脉冲窗内瞬峰高达 4,000,000 RPS（网关上限 25.0 倍）；改用指数退避加 Full Jitter（如 $`\text{Uniform}(0, 2.0\text{ s})`$）[[16]](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)，重传被摊平至 100,000 RPS，瞬峰直降 40 倍。
  - 兼顾体验与安全的黄金契约：取消网关内层重试（全链路仅单层重试），客户端启用 10% 重试令牌桶预算（单机地铁偶发丢包照常成功，全站共因故障时最坏总负载锁死 110,000 RPS = 78.57% < 80% 安全线），并叠加 Google SRE `K=2` 端侧自适应拒载 [[17]](https://sre.google/sre-book/handling-overload/)——通过率 50% 以上零误伤（0%），跌至 30% 时本地拒载 39.96%，跌至 15% 时本地拒载 69.93%。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「大量移动端重试源于 Wi-Fi 切 5G 引发的 TCP 连接黑洞，且老版本 App 在网停留长达 18 个月。怎么从协议层与端边控制面根治？」
- **根治架构**：
  - 边缘与端侧全面升级 QUIC / HTTP/3（RFC 9000 [[19]](https://datatracker.ietf.org/doc/html/rfc9000)）：以可变长 Connection ID（0–20 字节）替代 TCP 四元组绑定，Wi-Fi 切 5G 时实现零握手连接迁移，从源头消灭弱网伪超时风暴；配合 Happy Eyeballs 绕开劣质 IPv6 路径。
  - 端侧远程熔断开关与缓存兜底：SDK 强制遵守标准 `Retry-After` 与服务端下发降速头（如 `X-Client-Throttle`），无须发版即可在 10 秒内压低百万老端重试率；被本地拒载的请求展示磁盘旧首屏缓存与柔和提示，抑制用户焦虑连点刷新。
  - CI 跨层重试策略门禁：通过策略即代码静态扫描所有网关与 RPC 配置，拦截任何未绑定全局重试预算的叠加重试配置。

### 信封背面算术

以下公式与 `spec/calc/02.py` 中 `drill_4_mobile_retry_storm()` 实跑结果逐位一致。

1. **多跳重试乘积放大**（$`E[A(p, r)] = (1 - p^{r+1}) / (1 - p)`$，$`Q_0 = 100{,}000\text{ RPS}`$，$`C_{\text{be}} = 140{,}000\text{ RPS}`$）：

- 毛刺期（$`p = 0.35`$，$`r_{\text{cli}}=4,\; r_{\text{gw}}=2`$，手刷 $`1.25\times`$）：

$$E_{\text{cli}} = 1.5304, \quad E_{\text{gw}} = 1.4725, \quad M_{\text{blip}} = 2.8169\times \;\Longrightarrow\; Q_{\text{be,blip}} = 281{,}685.8\text{ RPS}\;(201.20\%)$$

- 亚稳态锁死期（$`p = 0.80`$，仅计机器两层）：

$$E_{\text{cli}} = 3.3616, \quad E_{\text{gw}} = 2.4400, \quad M_{\text{lock}} = 8.2023\times \;\Longrightarrow\; Q_{\text{be,lock}} = 820{,}230.4\text{ RPS}\;(585.88\%)$$

2. **固定重传惊群 vs Full Jitter**（200,000 台同步超时）：

$$Q_{\text{sync}} = \frac{200{,}000}{0.05} = 4{,}000{,}000\text{ RPS}\;(25.0\times\text{ 网关}), \qquad Q_{\text{jitter}} = \frac{200{,}000}{2.0} = 100{,}000\text{ RPS}\;(40.0\times\text{ 降峰})$$

3. **端侧 `K=2` 自适应拒载、10% 预算与亚稳态退坑深度**（$`N=1{,}000`$）：

$$P_{\text{reject}} = \max\!\left(0,\;\frac{\text{requests} - 2 \cdot \text{accepts}}{\text{requests} + 1}\right) \;\Longrightarrow\; 50\%\to 0.00\%,\; 30\%\to 39.96\%,\; 15\%\to 69.93\%$$

$$Q_{\text{be,budget}} = 100{,}000 \times 1.10 = 110{,}000.0\text{ RPS}\;(78.57\% < 80\%)$$

$$D_{\text{exit}} = 1 - \frac{112{,}000}{820{,}230.4} = 86.35\%, \qquad \text{彻底斩断重试直降 } 87.81\%$$

```text
# spec/calc/02.py --json -> drill_4 复算输出
blip (p=0.35): cli=1.5304x * gw=1.4725x * refresh=1.25x = 2.8169x -> 281,685.8 RPS (201.20%)
lock-in (p=0.80): cli=3.3616x * gw=2.4400x = 8.2023x -> 820,230.4 RPS (585.88%)
herd (200k devs): sync 50ms = 4,000,000 RPS (25.0x gw) vs Full Jitter 2s = 100,000 RPS (40.0x lower)
SRE throttle (K=2, N=1000): acc=50% -> 0.00%, acc=30% -> 39.96%, acc=15% -> 69.93%
single-layer 10% budget: 110,000.0 RPS (78.57% < 80% safe)
metastable exit depth: >=86.35% shed (killing retries drops load by 87.81%)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 亚稳态与放大定界 | 识破根因已修但被重试锁死，反对盲目重启后端。 | 推出几何级数倍率（35% 放大 2.82x、80% 锁死 8.20x）与 86.35% 退坑降载深度。 | 同步量化 20 万端同步脉冲 400 万 RPS（25x 网关）及 Full Jitter 40 倍削峰。 |
| 止血与协议取舍 | 提出关网关重试并在边缘快返 429 压低流量。 | 应用 `K=2` 端侧自适应限流三档值与单层 10% 重试预算守住 78.57% 水位。 | 用令牌桶保弱网单次体验、用 `Retry-After`/远控治理老端，并引入 QUIC 连接迁移消解切换黑洞。 |
| 体系化防复发 | 要求客户端加指数退避与随机抖动。 | 把「单层重试 + 预算绑定」固化为 CI 配置静态门禁。 | 构筑「本地静态兜底 + 响应头动态降速 + 预算闭环 + 亚稳态混沌演练」全栈防线。 |

### 致命反模式

- **反模式 1：客户端、网关、RPC 各自开启看似克制的 2–4 次重试**。跨层串联按乘法而非加法放大，15 秒毛刺即可引爆 8.20 倍永久亚稳态 [[18]](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)。
- **反模式 2：采用固定延迟或无抖动退避**。同步超时终端会在同一毫秒集体拍打网关制造 25 倍脉冲波，必须强制叠加 Full Jitter 打散相位 [[16]](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)。
- **反模式 3：亚稳态锁死时只小幅限流 10%–20% 或滚动重启后端**。重启只会进一步削减在线算力，小幅限流跨不过 86.35% 退坑门槛，必须边缘深度快败一次性清空队列。

### 回归 SRE 正传

- [EDGE-13｜移动端弱网与网络切换韧性](https://zyaochen.github.io/sre-edge/13-mobile-weak-network-resilience/) 与 [EDGE-14｜端侧重试、熔断与优雅降级](https://zyaochen.github.io/sre-edge/14-client-retry-backoff-degradation/)：落地端侧令牌桶、首屏兜底与 QUIC 迁移。
- [CTL-03｜亚稳态故障](https://zyaochen.github.io/sre-control/03-metastable-failures/) 与 [CTL-07｜重试预算与截止时间传播](https://zyaochen.github.io/sre-control/07-retry-budget-deadline/)：推导亚稳态相变条件与全链路重试预算。
- [SRE-15｜依赖治理：超时、重试预算、熔断、降级与亚稳态故障](https://zyaochen.github.io/sre-runbook/15-dependency-governance/)：查阅值班脱离重试亚稳态的标准动作。

---

## 演练 5 · 95 计费峰值突发与分级限流取舍：36 小时悬崖、平滑削峰与隐性云出口税

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/02.py` 复算）：

- **95 计费契约与基线**：全球直播与短视频平台在主 CDN-A 按行业通行 95 计费（95th-Percentile Burstable Billing）结算：30 天内每 5 分钟采样 1 次，共 $`8{,}640`$ 窗，剔除最高 5%（432 窗 = 36.0 小时免窗），按第 433 高窗结算全月带宽。日常晚高峰 $`B_{\text{base}} = 800.0\text{ Gbps}`$（02:00–06:00 低谷 $`250.0\text{ Gbps}`$），单价 `USD 0.45 / Mbps / 月`（`USD 450 / Gbps / 月`），常态月账单 $`360{,}000\text{ 美元}`$。
- **突发构成与悬崖倒计时**：热门赛事直播叠加未排期的 App 资源包 OTA 静默推送，将晚高峰拉升至 $`B_{\text{spike}} = 1{,}600.0\text{ Gbps}`$（2.0 倍常态），构成如下：直播 1080p60/4K（$`4.5\text{ Mbps}`$）占 $`960.0\text{ Gbps}`$（60%）；短视频 VOD 预加载（默认预载 3 条，$`2.5\text{ Mbps}`$）占 $`400.0\text{ Gbps}`$（25%）；后台 OTA 更新占 $`240.0\text{ Gbps}`$（15%）。截至第 22 天，突发已耗 33.5 小时（402/432 窗），距 36.0 小时悬崖仅剩 2.5 小时，而决赛尚有 4 小时高峰。
- **争议方案**：运维方案 A 拟在满 36 小时后对超出 800 Gbps 流量边缘返回 HTTP 429 硬限流；商业方案 B 拟把溢出 800 Gbps 切到冷备 CDN-B 跑 35 小时（卡在冷备自身 36 小时免窗内）实现双商都不超 95 线。

![95 计费削峰靠 34 小时水线与三层平滑降级，而非硬 429 或裸切冷备](assets/02-global-edge-cdn-mobile/fig-06.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「距 36 小时悬崖只剩 2.5 小时，多跨 1 小时至 37 小时要多付多少钱？为什么必须同时叫停方案 A 硬 429 和方案 B 裸切冷备，今晚决赛前先落哪两刀？」
- **常见卡点**：把 95 计费当成均值计费，低估第 433 窗跃迁引发的 360,000 美元单小时边际悬崖；或急于压带宽直接对视频分片吐 429 造成卡顿重试，或只盯 CDN 账单却忘了冷备高回源带来的巨额云源站出口税。
- **观测信号与第一动作**：
  1. 锁定三组信号：本月超 800 Gbps 窗计数（402/432，余量 2.5 小时）；按业务拆解 1,600 Gbps 流量构成（立刻揪出抢峰的 240G 后台 OTA 与 400G 过度预加载）；核对冷备 CDN-B 命中率与云源站出口单价（`USD 0.08 / GB`）。
  2. 在 34 小时水线前无损砍掉前 400 Gbps：立即暂停后台 OTA 推送（立省 240 Gbps）并挪至凌晨 02:00–06:00 谷期释放（250 + 240 = 490 Gbps < 800 Gbps 保底，增量费用严格为 0 美元）；同步经端侧配置将 VOD 预加载深度从 3 条压至 1 条（-40% 预载浪费 = 立省 160 Gbps），零卡顿、零画质损失。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「决赛高峰还剩 1,200 Gbps，仍超保底线 400 Gbps。定量拆穿方案 A 与方案 B 的真实代价，并算出零观众断流削平最后 400 Gbps 的精确策略。」
- **方案对照**：
  - 否决方案 A（硬 429 限流）：对 HLS/DASH 视频分片吐 429 会令播放器缓冲见底、卡顿率冲破 15% [[20]](https://datatracker.ietf.org/doc/html/rfc8216)，并激发播放器高频重拉分片与 M3U8 列表，反手制造端侧重试风暴。
  - 拆穿方案 B（裸切冷备 CDN-B 暗坑）：冷备无热缓存且无 Origin Shield，未命中率高达 20%，溢出 800 Gbps 会穿透 160.0 Gbps 回云源站（按十进制 SI 换算 $`1\text{ Gbps} = 450\text{ GB/h}`$，即 72,000 GB/h = 72 TB/h）。按 `USD 0.08 / GB` 计，每小时隐性云出口税 5,760 美元，35 小时悄无声息交出 201,600 美元，省了 CDN 账单却把大半利润送给云商。
  - 第三层平滑削峰（ABR 清晰度封顶）：借 HLS/DASH 变体播放列表机制 [[20]](https://datatracker.ietf.org/doc/html/rfc8216)，在越过 34 小时水线的 3 小时内动态将直播最高档从 1080p60（4.5 Mbps）平滑下调至 720p30（2.625 Mbps，降幅 41.67%），播放器在分片边界无感切档、0% 掉线，精准削去直播带宽 400.0 Gbps。三层合计消去 800.0 Gbps，将总带宽钉死在 800.0 Gbps，实现 0 美元额外 95 费与 0 美元额外云出口税，净省 360,000 美元/月。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「若明年超级赛事突发长达 50 小时，单靠 ABR 削峰已覆盖不了，架构调度与多商采购合同该怎么联合升级？」
- **根治架构**：
  - 「CDN 95 + 云出口税 + QoE」联合调度器：实时追踪各 CDN 已用免窗计数、命中率与回源单价。若确需在合规合同内启用多商轮转躲峰，必须先经温备与 Origin Shield（或免出口费的 PNI 私有互联）把回源率从 20% 压回 4%，35 小时云出口税可从 201,600 美元骤降至 40,320 美元（净省 161,280 美元）。
  - 后台大流量错峰门禁：将 OTA 与资源预下载隔离至独立队列并绑定出口带宽水位——全站超保底 70%（560 Gbps）即自动暂停，强制在凌晨低谷免费填谷。
  - 阶梯水线自动化与混合采购：建立 30h 预警、34h 自动停 OTA + 减预载、35h 分级 ABR 封顶（VIP 会员保 1080p、免费流降 720p）三级护栏；合同层采用「主商 95 保底 + 溢出商按 GB 弹性计费」组合，超 36 小时尖峰导流至按 GB 结算商，绝不为 2 小时突发买单整月翻倍。

### 信封背面算术

以下公式与 `spec/calc/02.py` 中 `drill_5_95th_billing_shaving()` 实跑结果逐位一致。

1. **95 计费 36 小时悬崖**（30 天 × 24h × 12 窗/h）：

$$W_{\text{total}} = 8{,}640\text{ 窗}, \qquad W_{\text{free}} = 8{,}640 \times 0.05 = 432\text{ 窗} = 36.0\text{ h}\quad(\text{第 }433\text{ 高窗结算})$$

- 突发 30h（360 ≤ 432 窗）：计费 $`800.0\text{ Gbps}`$，月费 $`360{,}000\text{ 美元}`$（增量 0 美元）；
- 突发 37h（444 > 432 窗，仅多 1h）：计费跃升至 $`1{,}600.0\text{ Gbps}`$，月费 $`720{,}000\text{ 美元}`$（单小时边际罚金 360,000 美元）。

2. **三层 QoE 感知平滑削峰**（精准消去 $`800.0\text{ Gbps}`$）：

- Tier-1 后台 OTA 错峰凌晨：$`-240.0\text{ Gbps}`$（低谷 $`250 + 240 = 490.0\text{ Gbps} < 800\text{ Gbps}`$，零增量费）；
- Tier-2 VOD 预加载减深（-40%）：$`-160.0\text{ Gbps}`$；
- Tier-3 直播 ABR 1080p60 → 720p30（$`4.5 \to 2.625\text{ Mbps}`$，降幅 $`41.67\%`$）：$`-400.0\text{ Gbps}`$；

$$B_{\text{after}} = 1{,}600 - (240 + 160 + 400) = 800.0\text{ Gbps}\quad\text{（零断流，净省 360,000 美元/月）}$$

3. **裸切冷备 CDN 躲峰的隐性云出口税**（溢出 $`800\text{ Gbps}`$ 持续 35h，十进制 SI：$`1\text{ Gbps} = 450\text{ GB/h}`$，单价 `USD 0.08 / GB`）：

- 冷备 CDN-B（20% 未命中 → $`160.0\text{ Gbps}`$ = $`72{,}000\text{ GB/h}`$）：

$$\text{Cost}_{\text{cold}} = 72{,}000 \times 0.08 \times 35 = 5{,}760.0 \times 35 = 201{,}600.0\text{ 美元}$$

- 温备加 Origin Shield（4% 未命中 → $`32.0\text{ Gbps}`$ = $`14{,}400\text{ GB/h}`$）：

$$\text{Cost}_{\text{warm}} = 14{,}400 \times 0.08 \times 35 = 1{,}152.0 \times 35 = 40{,}320.0\text{ 美元}\quad(\text{省 }161{,}280.0\text{ 美元})$$

```text
# spec/calc/02.py --json -> drill_5 复算输出
95th billing: 8,640 windows/30d, top 5% = 432 windows (36.0h), rank #433 bills
cliff: 30h -> 800 Gbps ($360,000 USD) vs 37h -> 1,600 Gbps ($720,000 USD, +$360,000 USD for +1h)
3-tier shave: OTA 240G (offpeak 490G<800G) + prefetch 160G + ABR 41.67% 400G = 800G shaved -> 800G
cold CDN-B spill (20% miss, 35h): 160 Gbps = 72,000 GB/h -> 5,760 USD/h -> 201,600.0 USD egress tax
warm shielded spill (4% miss, 35h): 32 Gbps = 14,400 GB/h -> 1,152 USD/h -> 40,320.0 USD (saves 161,280 USD)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 95 计费悬崖敏感度 | 算出 30 天 5% 免窗 = 36.0h（432 窗），理解跨 1 小时即全月翻倍。 | 量化第 37 小时 36 万美元边际惩罚，指出 OTA 错峰凌晨 490 Gbps 属零成本填谷。 | 在 34 小时水线提前设防（留 2h 容错），防止采样时钟对齐误差意外踏入第 433 窗。 |
| 限流与 QoE 取舍 | 反对对视频分片吐硬 429，主张停后台任务与降清晰度。 | 精准拆解 OTA 240G + 预加载 160G + ABR 720p 400G = 800G，实现 0% 断流。 | 结合 HLS/DASH 清单改写与分等级用户保护（VIP 保 1080p），杜绝卡顿重试放大。 |
| 全局 FinOps 联算 | 提醒切冷备存在额外回源成本，不能只看单张 CDN 账单。 | 算出冷备 20% 未命中 35h 交 20.16 万云出口税，对比 4% 护盾省 16.13 万美元。 | 构建「CDN 95 + 云出口税 + PNI + 按 GB 弹性商」联合目标函数与自动化水线护栏。 |

### 致命反模式

- **反模式 1：对音视频分片实施边缘 HTTP 429 硬拒载**。硬限流只会引发播放器缓冲枯竭、高卡顿率与高密重试，同时输掉体验与带宽曲线。
- **反模式 2：只看 CDN 账单把大流量裸切去冷备 CDN 躲 95 峰**。公有云公网出口单价远高于 CDN 分发单价，冷备 20% 未命中会在 35 小时内把 20.16 万美元直接拱手送给云厂商。
- **反模式 3：放任 OTA 与资源预下载在晚高峰无门禁抢带宽**。可延迟后台大包与直播高峰叠加最容易顶破 36 小时悬崖，造成全月带宽成本翻倍。

### 回归 SRE 正传

- [EDGE-19｜CDN 95 计费与出口税 FinOps](https://zyaochen.github.io/sre-edge/19-cdn-95th-billing-egress-finops/)：系统推导 CDN 95 计费与云源站出口税联合优化公式。
- [EDGE-12｜流媒体与大文件边缘分发](https://zyaochen.github.io/sre-edge/12-streaming-media-edge-delivery/) 与 [EDGE-20｜全球边缘混沌演练与整网逃逸](https://zyaochen.github.io/sre-edge/20-edge-chaos-pop-evacuation-drill/)：落地 ABR 平滑削峰与冷热逃逸演练。
- [PLT-16｜云平台 FinOps 与可靠性成本权衡](https://zyaochen.github.io/sre-platform/16-cloud-finops-unit-economics/)：把带宽、出口税与容灾冗余纳入统一单位成本治理。

---

## 参考文献

[1] Fastly Blog, *Summary of June 8 outage* (2021), [链接](https://www.fastly.com/blog/summary-of-june-8-outage)
[2] Cloudflare Blog, *Details of the Cloudflare outage on July 2, 2019* (2019), [链接](https://blog.cloudflare.com/details-of-the-cloudflare-outage-on-july-2-2019/)
[3] AWS CloudFront Documentation, *Use Amazon CloudFront Origin Shield*, [链接](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html)
[4] Fastly Documentation, *Request collapsing*, [链接](https://docs.fastly.com/en/guides/request-collapsing)
[5] IETF RFC 5861, *HTTP Cache-Control Extensions for Stale Content*, [链接](https://datatracker.ietf.org/doc/html/rfc5861)
[6] IETF RFC 9111, *HTTP Caching*, [链接](https://datatracker.ietf.org/doc/html/rfc9111)
[7] PortSwigger Web Security Academy, *Web cache poisoning*, [链接](https://portswigger.net/web-security/web-cache-poisoning)
[8] PortSwigger Web Security Academy, *Web cache deception*, [链接](https://portswigger.net/web-security/web-cache-deception)
[9] AWS CloudFront Documentation, *Controlling the cache key*, [链接](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/controlling-the-cache-key.html)
[10] Fastly Documentation, *Working with surrogate keys*, [链接](https://docs.fastly.com/en/guides/working-with-surrogate-keys)
[11] Cloudflare Documentation, *Purge cache*, [链接](https://developers.cloudflare.com/cache/how-to/purge-cache/)
[12] IETF RFC 7908, *Problem Definition and Classification of BGP Route Leaks*, [链接](https://datatracker.ietf.org/doc/html/rfc7908)
[13] IETF RFC 7871, *Client Subnet in DNS Queries*, [链接](https://datatracker.ietf.org/doc/html/rfc7871)
[14] W3C Recommendation, *Navigation Timing Level 2*, [链接](https://www.w3.org/TR/navigation-timing-2/)
[15] MDN Web Docs, *Navigator: sendBeacon() method*, [链接](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon)
[16] AWS Builders' Library, *Timeouts, retries, and backoff with jitter*, [链接](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
[17] Google SRE Book, *Chapter 21: Handling Overload*, [链接](https://sre.google/sre-book/handling-overload/)
[18] Lexiang Huang et al., *Metastable Failures in the Wild* (OSDI 2022), [链接](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)
[19] IETF RFC 9000, *QUIC: A UDP-Based Multiplexed and Secure Transport*, [链接](https://datatracker.ietf.org/doc/html/rfc9000)
[20] IETF RFC 8216, *HTTP Live Streaming*, [链接](https://datatracker.ietf.org/doc/html/rfc8216)

---

上一篇：[DRILL-01](./01-multi-region-cell-failover.md) · [目录](./README.md) · 下一篇：[DRILL-03](./03-database-ha-online-migration.md)
