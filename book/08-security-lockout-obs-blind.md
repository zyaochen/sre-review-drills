# DRILL-08｜平台安全与观测｜证书轮换自锁、洁净室恢复与观测失明五题推演

> 安全护栏与可观测性平台本应保护业务、加速定界，却在生产事故中最容易演化成两类隐蔽灾难：一是安全控制面形成循环自依赖，把集群自愈与应急通道锁死在门外；二是监控告警与业务共享故障域或被高基数标签撑爆，让团队在全站停摆时彻底失明。平台安全与观测评审的分水岭，在于 5 分钟内识破自锁回路与盲区边界，并在 15 分钟内算清双根重叠窗、变更席位墙、洁净室吞吐瓶颈、TSDB 内存斜率与带外心跳成本。

## 核心结论

本篇聚焦平台安全与观测层的五道高频生产推演：短周期 mTLS 与内部根证书轮换自锁、Kubernetes 准入 Webhook 超时引发的集群自举死锁、勒索与凭据泄露后的不可变保险库洁净室恢复、高基数标签撑爆 TSDB 后的 WAL 回放崩溃循环，以及监控告警与主业务共享区域和认证故障域引发的观测失明。这五道题浓缩了安全与可观测评审中最易失手的五条硬边界：

- **双向信任切换服从最慢长尾与平方律约束**：双向 mTLS 要求主被调同时信任对方证书链，提前撤旧根会按平方律拉低调用链存活率。在 12 万负载、24 h 叶证书 TTL 与 6 h 长尾同步约束下，双根重叠窗下限为 36.33 h（工程目标 72 h），并需用抖动续期与分批重连守住 HSM 上限。
- **控制面门禁绝不能落在自身生命周期热路径上**：外部准入 Webhook 以 fail-closed 跑在同集群且未豁免系统命名空间，自身副本归零即锁死重建闭环。120 req/s 重试风暴叠 10 s 超时在 5.0 s 内打满 600 席位；无状态规则迁入进程内 CEL 可将席位占用压缩 20,000 倍。
- **勒索恢复的核心取舍在 RPO 与洁净度解耦**：72 h 潜伏期内原账号就地回滚近期快照只会让后门复活。WORM 保险库配合洁净室恢复须先重建 Tier-0 离线信任根与净源计算面，对 72 个小时快照做 7 轮二分定位 LKG，再以四集群并发扫描与 WAL 清洗将 RTO 从 14.64 h 压至 6.11 h。
- **高基数灾难的杀手在 OOM 后的 WAL 回放死循环**：无界字段进直方图按乘法爆炸，每分新增 30 万逻辑序列仅 32.99 min 即打穿 64 GiB 分片。即便回滚业务，671 万条活跃序列（含 371 万条毒丸）重启回放 WAL 仍冲至 89.60 GiB（1.4 倍）陷入永久崩溃；须用采集端 Relabel、租户硬配额与 0.43 GiB/片独立 Tier-0 隔离环兜底。
- **观测故障域解耦靠分层外送与死人开关，忌全量跨云搬运**：监控与企业 SSO 同处 Region-A 意味着主区中断即 100% 失明（年均 8.76 h）；而 12 Gbps 原始流跨云费达 349,920 美元/月。仅外送 5 Mbps Tier-0 摘要（145.80 美元/月，省 99.96%）配 3 周期（120 s）Watchdog，即可把同盲风险压低 1,000 倍并将 MTTD 压至 2 min。

| 题号 | 场景命题 | 核心物理与控制面约束 | 区分 Staff 级的关键判据 | 对应 SRE 正传 |
|---|---|---|---|---|
| 演练 1 | 短周期 mTLS 与内部根证书轮换自锁 | 双向验签平方律 $`p^2`$、双根重叠窗 $`\ge 36.33\text{ h}`$、HSM 上限 $`1{,}500\text{ CSR/s}`$ | 算清提前撤根令 4 跳存活跌至 0.24%，落地 72 h 三阶段状态机与抖动重连 | SEC-02 / SEC-03 / SEC-04 / SEC-07 |
| 演练 2 | K8s 准入 Webhook 超时阻断集群自愈 | Little 定律 $`120 \times 10 = 1{,}200 > 600`$、5.0 s 占满、340 s 节点驱逐 | 识别自举死锁与 APF 席位墙，以进程内 CEL 将并发占用降 20,000 倍至 0.06 席位 | SEC-14 / SEC-15 / CTL-11 / PLT-11 |
| 演练 3 | 勒索与凭据泄露后的不可变保险库洁净室恢复 | 30 Gbps 传输墙、48 TiB 扫描吞吐、72 h 潜伏期 7 轮二分探测 | 拒绝原账号就地回滚，拆分净源计算与清洗 PITR，流水线压 RTO 至 6.11 h | SEC-05 / SEC-13 / SEC-23 / PLT-20 / PM-15 |
| 演练 4 | 高基数标签发布撑爆 TSDB 导致监控失明 | 乘法放大 30 万序列/min、32.99 min OOM、WAL 回放 1.4x（89.60 GiB）死循环 | 识破回滚业务解不开 WAL 死锁，落地采集 Relabel 与 0.43 GiB Tier-0 隔离环 | OBS-03 / OBS-06 / OBS-07 / PM-21 |
| 演练 5 | 监控告警与业务共享区域及认证故障域 | 共因失明 vs 独立乘积 $`10^{-6}`$、3 周期心跳误报 1.05 次/年、5 Mbps 摘要出口 | 驳回 34.99 万美元/月全量搬迁，以 145.80 美元/月 Tier-0 + Watchdog + 离线登录破局 | OBS-05 / OBS-13 / SRE-06 / PLT-08 / PM-20 |

![平台安全与观测五类自锁失明都源于控制面与业务共因耦合](assets/08-security-lockout-obs-blind/fig-01.svg)

---

## 演练 1 · 短周期 mTLS 与内部根证书轮换防全网握手失败死锁

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/08.py` 复算）：

- **拓扑与身份基线**：全球微服务网格跨 3 个地域运行 $`N_{\text{wl}} = 120{,}000`$ 个工作负载 Pod（Envoy Sidecar 配合 SPIRE Agent / cert-manager 签发短周期 X.509-SVID），承载 $`400{,}000\text{ RPS}`$ 与 $`M_{\text{conn}} = 2{,}400{,}000`$ 条活跃 mTLS 长连接 [[1]](https://datatracker.ietf.org/doc/html/rfc8446) [[4]](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)。叶证书有效期 $`T_{\text{leaf}} = 24\text{ h}`$，续期水线为剩余 50% TTL（第 12 h 自动续签）[[5]](https://cert-manager.io/docs/concepts/certificate/)。
- **长尾同步与物理硬约束**：旧根证书 `Root-V1` 将在 14 天后过期，需切换至 `Root-V2`。Trust Bundle 下发中位耗时 3 min、P99 耗时 25 min，但 $`0.8\%`$（960 个）遗留工作负载仅靠重启或 6 h 定时任务重载配置，故全网最大同步长尾 $`T_{\text{sync,max}} = 6\text{ h}`$。最差节点 NTP 时钟偏置 $`\Delta_{\text{clk}} = 5\text{ min}`$（0.0833 h）[[2]](https://datatracker.ietf.org/doc/html/rfc5280)。3 节点中间 CA/HSM 集群物理签名上限 $`C_{\text{ca}} = 1{,}500\text{ CSR/s}`$（80% 安全线 $`C_{\text{safe}} = 1{,}200\text{ CSR/s}`$）。单次完整 ECDHE-P256 + ECDSA-P256 双向握手耗费双端合计 $`2.8\text{ ms}`$ CPU。
- **评审矛盾**：安全团队提交「一键切根」剧本，拟在 30 分钟窗口内同时把中间 CA 切到 `Root-V2`、下发 `V2-only` Trust Bundle 并全网重签叶证书。推进方认为 99% 节点 25 分钟即生效、CA 80 秒即可签完 12 万张证书，半小时绰绰有余。

![单步替换根证书破坏双根重叠窗导致全网双向握手雪崩](assets/08-security-lockout-obs-blind/fig-02.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「该脚本执行第 15 分钟，4 跳核心调用链成功率暴跌至不足 1%，中间 CA 集群 CPU 100%、HSM 队列超时，网格大量报 `x509: certificate signed by unknown authority`。安全侧主张立刻批量重启所有旧 Pod 强制换 V2 证书。前 5 分钟你看哪三组信号，第一道指令下给谁？」
- **常见卡点**：初级工程师顺着报错去「加速换新证」或提议临时关闭 mTLS 校验。前者把 12 万 Pod 压进 30 秒签发洪峰并触发 240 万连接同步重连，打爆 HSM 与业务 CPU；后者破坏零信任边界且在多团队网格中无法秒级生效，还会让依赖 SPIFFE 身份鉴权的接口大面积 403。
- **观测信号与第一动作**：
  1. 锁定三组信号：按签发者指纹统计全网叶证版本占比（`V1` vs `V2`）；按版本号统计 Trust Bundle 分布（`V1-only`/`V2-only`/`{V1,V2}`）；查中间 CA 的 CSR 速率、重试占比与 HSM 队列等待时延。
  2. 第一刀叫停批量重启，立即在控制面执行最高优先级「双根回补」——向全网广播 `{Root-V1, Root-V2}` Trust Bundle [[4]](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)，并在 Agent 侧限流退避（锁死 600 CSR/s 以下）。双根生效后 V1/V2 即可双向互通，比全网重签快一个数量级。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「回到评审会。若极端场景下 `Root-V1` 私钥疑似泄露，合规要求尽快清退旧根。请现场算清：第一，第 15 分钟 65% 节点收到 V2-only 信任包、40% 节点已换 V2 叶证书时，单跳与四跳为何跌穿 1%；第二，全网紧急重签 12 万张证书与重置 240 万长连接的物理下界与 CPU 消耗是多少；第三，能否开启在线 OCSP Hard-Fail 加速吊销？」
- **方案对照**：
  - 单步切根 / 无抖动强刷路线：信任包与叶证错位时，单向通过率跌至 $`47.0\%`$，双向 mTLS 跌至 $`22.09\%`$，4 跳存活仅 $`0.24\%`$。无抖动 30 s 重签叠 3 倍重试冲至 $`12{,}000\text{ CSR/s}`$（8.0 倍 HSM 上限）；10 s 重建 240 万长连接烧掉 $`672.0\text{ vCPU}`$。
  - 三阶段应急轮换契约路线：即便私钥疑似泄露也不跳过双根态——先广播 `{Root-V1, Root-V2}`（960 个遗留 Pod 定向滚动重启将长尾压至 30 min 内）；在 $`600\text{ CSR/s}`$ 安全预算内用 200 s 分批重签并配 180 s 抖动重连（算力降至 $`37.33\text{ vCPU}`$）；遥测确认 V1 流量归零后再撤 `Root-V1`。东西向高并发链路严禁开在线 OCSP Hard-Fail，应靠短 TTL（1–4 h）加 OCSP Stapling 或分片撤销清单收敛 [[3]](https://datatracker.ietf.org/doc/html/rfc6960) [[4]](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「如何根治『十年一轮换、一次换崩全网』的顽疾，把根与叶证书轮换改造成可自证安全的常规自动化流水线？」
- **根治架构**：
  - 强制三阶段门禁（Publish → Issue → Prune）：流水线硬校验两道指标红线——全网 100% 活跃节点加载 `{Root-V1, Root-V2}` 稳定超 $`2\times T_{\text{sync,max}}`$ 才切签发链；`mtls_handshake_issuer{root="V1"} == 0` 连续维持超 $`T_{\text{leaf}}`$ 才删 `Root-V1`。
  - 季度自动演练与抖动续期：将根/中间 CA 轮换压缩至季度级执行；在 cert-manager / SPIRE Agent 强制 4 h 均匀续期抖动（稳态仅 $`8.33\text{ CSR/s}`$，占 HSM 0.56%），`NotBefore` 回拨 5 min 吸收时钟偏置 [[2]](https://datatracker.ietf.org/doc/html/rfc5280) [[5]](https://cert-manager.io/docs/concepts/certificate/)。
  - 消灭 6 h 配置长尾：对无法在 5 min 内热重载 Trust Bundle 的遗留服务统一套壳 Envoy Sidecar。

### 信封背面算术

以下公式与 `spec/calc/08.py` 中 `drill_1_mtls_root_rotation()` 实跑结果逐位一致。

1. **双信任根重叠窗物理下限**（$`T_{\text{leaf}} = 24\text{ h}`$，$`T_{\text{sync,max}} = 6\text{ h}`$，$`\Delta_{\text{clk}} = 5\text{ min} = 0.0833\text{ h}`$）：

$$W_{\text{dist,min}} = 6 + 2 \times 0.0833 = 6.17\text{ h}, \qquad W_{\text{drain,min}} = 24 + 6 + 0.1667 = 30.17\text{ h}$$

$$W_{\text{dual,min}} = W_{\text{dist,min}} + W_{\text{drain,min}} \approx 36.33\text{ h}\;(\text{未舍入精算}) \implies \text{工程安全目标 } W_{\text{dual,safe}} = 72.0\text{ h}$$

2. **单步切根下的双向 mTLS 平方律崩塌**（$`p_{b2} = 0.65`$，$`p_{c2} = 0.40`$）：

$$P_{\text{one-way}} = 0.65 \times 0.40 + 0.35 \times 0.60 = 0.4700\;(47.0\%)$$

$$P_{\text{mTLS}} = 0.47^2 = 0.2209\;(22.09\%, \text{失败率 } 77.91\%), \qquad P_{\text{chain-4}} = 0.2209^4 = 0.00238\;(0.24\%)$$

3. **CA 签发风暴与抖动续期下界**（$`N_{\text{wl}} = 120{,}000`$，$`C_{\text{ca}} = 1{,}500\text{ CSR/s}`$，$`C_{\text{safe}} = 1{,}200\text{ CSR/s}`$）：

$$R_{\text{csr,raw}} = \frac{120{,}000}{30} = 4{,}000.0\text{ CSR/s}, \qquad R_{\text{csr,storm}} = 4{,}000.0 \times 3 = 12{,}000.0\text{ CSR/s}\;(8.0\times C_{\text{ca}})$$

$$T_{\text{min,renew}} = \frac{120{,}000}{1{,}200} = 100.0\text{ s}, \qquad T_{\text{safe,renew}} = \frac{120{,}000}{600} = 200.0\text{ s}, \qquad R_{\text{steady,4h}} = \frac{120{,}000}{14{,}400} = 8.33\text{ CSR/s}\;(0.56\%)$$

4. **全网连接同步重置 CPU 墙**（$`M_{\text{conn}} = 2{,}400{,}000`$，双端握手 $`2.8\text{ ms}`$）：

$$\text{vCPU}_{10\text{s}} = \frac{2{,}400{,}000}{10} \times 0.0028 = 672.0\text{ vCPU}, \qquad \text{vCPU}_{180\text{s}} = \frac{2{,}400{,}000}{180} \times 0.0028 = 37.33\text{ vCPU}$$

```text
# spec/calc/08.py --json -> drill_1 复算输出
dual_root_min=36.33h (dist=6.17h + drain=30.17h), safe_target=72.0h
premature_cutover: one_way=47.0%, mTLS_ok=22.09% (fail=77.91%), 4-hop_ok=0.24%
csr_storm: raw=4,000.0/s, 3x_retry=12,000.0/s (8.0x of 1,500 CSR/s HSM limit)
jitter_windows: min=100.0s (@1,200/s), safe=200.0s (@600/s), steady_4h=8.33/s (0.56%)
conn_reset_cpu: 10s_burst=672.0 vCPU (240,000 hs/s) vs 180s_stagger=37.33 vCPU (13,333.3 hs/s)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 根证书轮换时序 | 知道必须先下发新根再切签发，禁止单步覆盖旧根。 | 明确「加新根 → 签叶证 → 删旧根」三阶段，考虑 24 h 叶证 TTL 与 6 h 同步长尾。 | 导出 36.33 h 物理下限与 72 h 安全窗，用平方律量化 4 跳链跌至 0.24% 的雪崩机理。 |
| 签发与握手容量 | 意识到同时续签会打满 CA，主张错峰与限流。 | 算出无抖动 30 s 叠重试冲至 12,000 CSR/s（8 倍上限），给出 200 s 安全重签窗。 | 联动算清 240 万连接 10 s 重建烧 672 vCPU 的算力墙，设计 4 h 抖动续期与 180 s 分批重连。 |
| 吊销与长期治理 | 指出止血先回补双根，警惕盲目关 mTLS 的风险。 | 拒绝在东西向微服务链路开 OCSP Hard-Fail，以短 TTL + 遥测归零门禁控删根。 | 设计 `NotBefore` 时钟回拨、季度自动演练与 SDS 热加载清零，把轮换做成零人工常态流水线。 |

### 致命反模式

- **反模式 1：以「99% 节点已同步」作为撤除旧根的判据**。哪怕仅 0.8%（960 个）遗留节点仍只认 `Root-V1`，只要它们落在支付或鉴权必经路径，全站 4 跳链就会雪崩；提前撤根叠加叶证异步滚动，更会触发双向验签平方律团灭。
- **反模式 2：对齐整点续期（Zero-Jitter）叠加无上限重试**。所有工作负载对齐同一时刻触发续签会把 HSM 打至 8 倍过载，无退避重试随后把 CA 压垮成自发 DDoS。
- **反模式 3：在东西向高并发微服务 mTLS 链路启用在线 OCSP Hard-Fail**。实时 OCSP 强校验把去中心化的双向握手强绑到单点 Responder 上，Responder 稍有抖动即引发全网新建连接自锁 [[3]](https://datatracker.ietf.org/doc/html/rfc6960)。

### 回归 SRE 正传

- [SEC-04｜全自动证书生命周期：ACME/cert-manager 续期水线、双证书平滑轮换、时钟偏置与过期事故复盘](https://zyaochen.github.io/sre-security/04-cert-rotation-outages/)：详解双根三阶段状态机、时钟补偿与过期自锁复盘。
- [SEC-03｜内部 PKI 与吊销雪崩：根与中间 CA 离线分层、CRL 膨胀与 OCSP 软硬失败风暴](https://zyaochen.github.io/sre-security/03-pki-ca-revocation/)：剖析 HSM 签发边界与 OCSP 软硬失败取舍。
- [SEC-07｜零信任网络与工作负载身份](https://zyaochen.github.io/sre-security/07-spiffe-zero-trust/) 与 [SEC-02｜TLS 1.3 与双向 mTLS 工程](https://zyaochen.github.io/sre-security/02-tls-mtls-handshake/)：落地 SDS 热重载、短周期 SVID 与握手 CPU 基线。

---

## 演练 2 · K8s 准入 Webhook 超时阻断集群自愈与扩缩容

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/08.py` 复算）：

- **集群与控制面基线**：核心生产 Kubernetes 集群托管 $`350`$ 节点、$`14{,}000`$ 业务 Pod（每节点 40 Pod），控制面为 3 副本 `kube-apiserver`。单副本 `--max-mutating-requests-inflight=200`，全集群变更类请求并发上限 $`C_{\text{mut}} = 600`$ 席位（APF 常规业务与控制器优先级占 75%，即 $`C_{\text{apf}} = 450`$ 席位）[[8]](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)。稳态变更速率 $`\lambda_{\text{norm}} = 45\text{ req/s}`$、处理耗时 $`15\text{ ms}`$，在途并发仅 $`0.675`$ 席位。
- **准入控制器配置**：安全团队在同业务集群的 `policy-system` 命名空间部署了 3 副本外部 `ValidatingWebhookConfiguration`（校验镜像签名与特权配置），设 `failurePolicy: Fail`、`timeoutSeconds: 10`，拦截 `pods`、`deployments`、`replicasets`、`endpointslices`，且 `namespaceSelector: {}` 未豁免 `kube-system` 与 `policy-system` [[6]](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)。
- **故障触发与矛盾**：节点排空叠加验签缓存膨胀致 3 个 Webhook Pod 20 秒内全部 OOM。ReplicaSet 发起 `CREATE Pod` 重建 Webhook 时被该 fail-closed 规则自己拦截；同时业务高峰 HPA 与控制器重试把变更到达率推至 $`\lambda_{\text{storm}} = 120\text{ req/s}`$。安全方坚持不可改 `failurePolicy: Ignore`，担心攻击者打挂 Webhook 绕过验签。

![准入控制面自依赖在超时与重试下锁死集群自愈闭环](assets/08-security-lockout-obs-blind/fig-03.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「09:14，Webhook 副本归零。10 秒内 HPA 扩容失败、故障 Pod 无法重建，控制器狂报 `429` 与 `context deadline exceeded`，节点心跳告警闪烁。值班工程师执行 `kubectl rollout restart` 与扩容 Webhook，均报错 `failed calling webhook`。前 5 分钟你如何定界，第一刀怎么破局？」
- **常见卡点**：值班人员反复 `delete pod`、`scale` 或重启 `kube-controller-manager` 试图拉起 Webhook。这些写操作全要经过同一条变更请求准入链，每次执行都在撞墙并加速消耗 600 个变更席位。
- **观测信号与第一动作**：
  1. 锁定三组信号：查 `apiserver_admission_webhook_admission_duration_seconds` 与拒绝计数（核验是否卡满 10 s）；查 `apiserver_current_inflight_requests{request_kind="mutating"}` 与 APF 拒绝率；查 `policy-system` 就绪数 `0/3` 且 ReplicaSet Event 报自身 Webhook 超时。
  2. 第一刀使用 APF `exempt` 优先级上的 Break-Glass 凭据，备份后执行 `kubectl delete validatingwebhookconfiguration <name>`（或 patch 临时切 `Ignore` 并排除系统命名空间）。修改准入配置本身不命中 `pods` 拦截规则，是打破自举死锁的唯一物理逃生门 [[6]](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「安全团队仍坚持业务镜像验签必须 fail-closed，且需查远端透明日志担心缩短超时误杀发布。请算清：`timeoutSeconds: 10` 为何必然在 5 秒内拖死全集群？就算压到 2 秒仍有何隐患？如何用定量对比推动架构迁移？」
- **方案对照**：
  - 仅压短外部超时路线：120 req/s 风暴下，10 s 超时需 $`1{,}200`$ 席位，5.0 s 占满全集群并将吞吐压塌至 $`60\text{ req/s}`$（拒 50%）。按 50% 安全线（300 席位）反推，上限为 $`2.50\text{ s}`$，外部超时至多 `timeoutSeconds: 2`（$`300\text{ req/s}`$）。但热路径若仍调外网透明日志，网络抖动仍会引发误杀。
  - 进程内 CEL + 离线公钥缓存路线：原生 `ValidatingAdmissionPolicy`（CEL）在 `kube-apiserver` 进程内以 $`0.5\text{ ms}`$ 求值 [[7]](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/)，120 req/s 风暴仅占 $`0.060`$ 席位（降 $`20{,}000\text{ 倍}`$）。90% 静态规则迁入 CEL；仅新镜像验签保留集群外部署、本地公钥缓存、零外网查询的精简 Webhook，只拦业务命名空间 `CREATE`，放行状态 `UPDATE` 与驱逐重建。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「当集群扩至 1,000 节点、6 个安全合规团队各自要接 Webhook 时，平台层如何建立永不自锁的制度护栏？」
- **根治架构**：
  - 准入四条硬门禁（GitOps CI 拦截）：可用原生 CEL 表达的策略禁注外部 Webhook [[7]](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/)；外部 Webhook 强制 `namespaceSelector` 排除 `kube-system`、`kube-node-lease` 及自身命名空间且禁拦 `leases`/`nodes`；单 Webhook `timeoutSeconds <= 2`、单资源串行上限 2 个且禁调外网；APF 将 `system`/`node-high`/`exempt` 与业务物理隔离，杜绝 340 s 节点级联驱逐 [[8]](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)。
  - 黑洞混沌演练：季度将外部 Webhook 切至 TCP 黑洞（模拟满超时挂起而非快断连），验证系统自愈、心跳与 Break-Glass 摘除 60 s 内全通。

### 信封背面算术

以下公式与 `spec/calc/08.py` 中 `drill_2_admission_webhook_deadlock()` 实跑结果逐位一致。

1. **Little 定律变更席位饱和与 5 秒击穿**（$`C_{\text{mut}} = 600`$，$`C_{\text{apf}} = 450`$）：

$$L_{\text{norm}} = 45 \times 0.015 = 0.675\text{ 席位}, \qquad L_{\text{norm,hang}} = 45 \times 10 = 450.0\text{ 席位}\;(100\%\text{ APF 业务份额})$$

$$L_{\text{storm,hang}} = 120 \times 10 = 1{,}200.0\text{ 席位}\;(200.0\%\text{ 全集群上限}), \qquad t_{\text{sat}} = \frac{600}{120} = 5.0\text{ s}$$

挂死期有效吞吐上限跌至 $`600 / 10 = 60.0\text{ req/s}`$，直接拒绝 $`50.0\%`$ 控制面变更请求。

2. **安全超时反推与原生 CEL 数量级压降**：

$$T_{\text{safe,max}} = \frac{300}{120} = 2.50\text{ s} \implies \texttt{timeoutSeconds} \le 2\text{ s}\;(300.0\text{ req/s})$$

$$L_{\text{cel,storm}} = 120 \times 0.0005 = 0.060\text{ 席位}, \qquad \frac{L_{\text{storm,hang}}}{L_{\text{cel,storm}}} = 20{,}000\times$$

3. **节点 Lease 驱逐倒计时与全集群重建窗口**：

- APF 未隔离导致 Lease 阻塞时：$`40\text{ s}`$（`node-monitor-grace-period`）+ $`300\text{ s}`$（`not-ready` 容忍度）= $`340\text{ s}`$ 触发驱逐；默认 `--node-eviction-rate=0.1\text{ nodes/s}`$ × 40 Pod/节点叠加 $`4.0\text{ pods/s}`$ 额外变更负载。
- 若酿成 14,000 Pod 全量重建，按受控速率 $`20\text{ pods/s}`$ 需 $`14{,}000 / 20 = 700\text{ s} = 11.67\text{ min}`$。

```text
# spec/calc/08.py --json -> drill_2 复算输出
mutating_seats: total=600 (3x200), apf_workload=450
steady: L=0.675 -> hang_norm: L=450.0 -> hang_storm(120/s): L=1,200.0 (200.0%, sat in 5.0s)
throughput_collapse: 60.0 req/s at 10s timeout (50.0% rejected) vs 300.0 req/s at 2s timeout
safe_timeout_ceiling: 2.50s (<=50% seats); CEL(0.5ms): L=0.060 seats (20,000x reduction)
eviction_countdown: 340s (40s+300s), extra_pod_mut=4.0/s, 14k_pods_recovery=11.67 min
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 自锁定界与止血 | 识别 Webhook 拦住自身重建，提出删除或切 `Ignore` 破局。 | 区分快速报错与 10 s 挂起耗尽并发池，用高优管理凭据摘除配置。 | 用 Little 定律算出 1,200 席位、5.0 s 饱和与 340 s 节点驱逐红线，优先保护 Lease 心跳。 |
| 安全与可用权衡 | 反对全量改 `Ignore`，也反对继续用 10 s 超时。 | 算出 2.50 s 超时上限，豁免系统命名空间并区分 `CREATE` 与 `UPDATE`。 | 将 90% 规则迁入原生 CEL（降 20,000 倍席位），验签改为本地公钥缓存零外网依赖。 |
| 控制面长治设计 | 提出 Webhook 多副本反亲和部署与独立监控。 | 引入 APF 隔离系统与业务优先级，限制外部 Webhook 串联深度。 | 建立 GitOps 准入静态门禁与 TCP 黑洞挂起演练，彻底根治控制面自依赖。 |

### 致命反模式

- **反模式 1：将 fail-closed 外部 Webhook 部署在被它管控的同一集群且无命名空间豁免**。副本一旦因维护或 OOM 归零，集群立即丧失自愈能力，把钥匙彻底锁死在保险箱里 [[6]](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)。
- **反模式 2：在准入热路径同步调外部互联网服务且沿用默认 `timeoutSeconds: 10`**。外部网络一次 10 秒抖动即可通过 Little 定律 5 秒打穿全集群变更席位，连坐扩缩容与故障自愈。
- **反模式 3：混沌演练只测快速返回 500 或 Connection Refused，不测 TCP 黑洞挂起**。快速失败在 2 ms 内释放席位，掩盖了满超时挂起引发的 600 席位雪崩，给评审制造虚假安全感。

### 回归 SRE 正传

- [SEC-15｜准入控制护栏与防死锁设计：CEL 原生准入、failurePolicy 抉择与集群自锁复盘](https://zyaochen.github.io/sre-security/15-admission-webhook-resilience/)：系统拆解准入自举死锁、CEL 迁移与黑洞超时压测。
- [SEC-14｜Kubernetes 控制面安全加固](https://zyaochen.github.io/sre-security/14-k8s-controlplane-security/) 与 [CTL-11｜Kubernetes 控制面过载：APF 优先级与公平性](https://zyaochen.github.io/sre-control/11-k8s-control-plane-overload/)：剖析认证鉴权链、APF 席位隔离与过载防护。
- [PLT-11｜多租户平台隔离与噪声邻居治理](https://zyaochen.github.io/sre-platform/11-multi-tenancy-noisy-neighbors/)：落地多租户控制面配额边界。

---

## 演练 3 · 遭遇勒索或凭证泄露后的不可变保险库洁净室恢复

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/08.py` 复算）：

- **事故态势与保险库基线**：核心金融 SaaS 因 CI/CD 供应链泄露，攻击者窃得主云组织 `OrganizationAdmin` 与 `KMS Admin` 权限。监控在 $`T_0`$ 拦截批量加密删除指令，溯源首批异常 API 在 $`T_0 - 6\text{ h}`$，潜伏期上限评估达 $`T_0 - 72\text{ h}`$ [[10]](https://csrc.nist.gov/pubs/sp/800/61/r3/final)。主账号内在线快照与跨区复制已被毁，但建在独立云账号、逻辑气隙单向拉取、开启 S3 Object Lock Compliance 模式（WORM）且托管独立离线根密钥的不可变保险库完整存活 [[9]](https://csrc.nist.gov/pubs/sp/800/209/final) [[11]](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)。
- **数据规模与物理吞吐墙**：
  - Tier-0 信任底座（新根账号、独立 KMS/HSM、新 IdP/SSH CA、干净 Git 构建的 Golden Image 与 VPC）：数据量 $`50\text{ GiB}`$，冷启自举固定耗时 $`T_{\text{t0}} = 1.50\text{ h}`$。
  - Tier-1 核心交易库（4 套集群）：压缩备份 $`24\text{ TiB}`$（$`24{,}576\text{ GiB}`$）、解压后 $`48\text{ TiB}`$（$`49{,}152\text{ GiB}`$），加最近 6 h 加密 WAL $`1.2\text{ TiB}`$（$`1{,}228.8\text{ GiB}`$）；Tier-2 历史对象 $`120\text{ TiB}`$ 允许后台异步回迁。
  - 链路与扫描墙：保险库至洁净室专链 $`40\text{ Gbps}`$（TLS/跨账号效率 75% → 有效 $`30\text{ Gbps} \approx 3.4925\text{ GiB/s}`$）；单套恶意代码与二进制完整性扫描集群吞吐 $`1.5\text{ GiB/s}`$（4 套并行达 $`6.0\text{ GiB/s}`$）；单库 WAL 回放上限 $`150\text{ MiB/s}`$（4 库并行 $`600\text{ MiB/s} = 0.5859\text{ GiB/s}`$）；对账与切流固定耗时 $`1.50\text{ h}`$。
- **评审矛盾**：监管与合同要求 Tier-1 $`\text{RTO} \le 12\text{ h}`$、$`\text{RPO} \le 1\text{ h}`$。业务 VP 要求在原云账号直接恢复 $`T_0 - 1\text{ h}`$ 快照保 1 h RPO；安全官警告原账号已沦陷、近期快照含后门，要求整机与数据库一起回退 72 h。

![洁净室恢复必须先重建信任根再并行扫描与回放数据](assets/08-security-lockout-obs-blind/fig-04.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「发现勒索指令 5 分钟，面对三个选项：（A）立刻销毁原账号全部主机与 VPC；（B）在原账号直接把保险库最新备份回写拉起；（C）切断原账号外网与所有 IAM 联合会话、冻结只读取证现场，同时在独立洁净账号启动 Tier-0 自举。你选哪条，为何否决另外两条？」
- **常见卡点**：惊慌之下直接销毁原环境会抹除内存进程与本地证据，导致无法精确判断攻击者潜伏起点；而图快在原账号就地恢复，会被攻击者提前埋下的隐蔽 IAM 角色、KMS 密钥策略或自动化函数在数分钟内二次加密。
- **观测信号与第一动作**：
  1. 锁定三组信号：从独立归档审计日志定位最早异常 `AssumeRole` 与 KMS 调用；核验 WORM 保险库快照哈希与 Compliance 保留锁；确认洁净室离线 Break-Glass 硬件令牌就绪。
  2. 执行选项 C：对原账号断网、吊销临时令牌并保留受感染磁盘/内存快照取证 [[10]](https://csrc.nist.gov/pubs/sp/800/61/r3/final)；绝不向原账号回写数据，立即在洁净账号按 Tier-0 次序重建根身份、KMS 与网络边界 [[12]](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/welcome.html)。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「安全官要退 72 h 防复毒，业务 VP 要 1 h RPO；若用单套扫描集群串行扫完 48 TiB 解压镜像再恢复，能否守住 12 h RTO？如何在 72 h 潜伏期内兼顾零复毒与逼近 1 h RPO？」
- **方案对照**：
  - 串行扫描 + 整机回退路线：单套扫描（$`1.5\text{ GiB/s}`$）扫 48 TiB 即耗 $`9.10\text{ h}`$，叠 Tier-0（$`1.50\text{ h}`$）、传输（$`1.95\text{ h}`$）、WAL（$`0.58\text{ h}`$）与验收（$`1.50\text{ h}`$），总 RTO 达 $`14.64\text{ h}`$ 违约；整机同退 72 h 丢失三天交易。
  - 解耦 + 二分 + 四集群流水线路线：计算与控制面（OS、容器、IAM、CI）零快照恢复，全从签名 Git 与 Golden Image 重建根除后门；对 72 个小时快照做 IoC 二分探查，至多 $`\lceil \log_2(72) \rceil = 7`$ 轮锁死 LKG；传输与 4 套并行扫描（$`6.0\text{ GiB/s}`$）拼流水线压缩至 $`2.53\text{ h}`$，总 RTO 降至 $`6.11\text{ h}`$（留余 $`5.89\text{ h}`$）；数据面剔除审计日志标出的恶意 DDL 后回放合法 WAL，把 RPO 拉回 15 min–1 h。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「2024 年 Google Cloud 与 UniSuper 发生隐式参数误删整云连带双区共毁事故（见 [PM-15](https://zyaochen.github.io/outage-anatomy/15-gcp-unisuper-2024-deletion/)），最终靠异云独立备份绝处逢生。如何定量说服财务批复 WORM 保险库预算，并避免洁净室真用那天冷启失败？」
- **根治架构**：
  - 三重隔离保险库：设于独立计费、异云账号与独立身份体系（禁接企业主 SSO），采用单向拉取（Pull）叠加 S3 Object Lock Compliance 模式，即便根账号沦陷也无法在 30 天保留期内删改 [[11]](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)。24 TiB 基线加每日 5% 增量 30 天总占 $`60.0\text{ TiB}`$，月费约 $`1{,}517.33\text{ 美元}`$，远低于百万美元级停机损失。
  - 季度断网洁净室盲测：每季度在断连主 IdP 与主云账号的沙箱实跑 Tier-0 自举、并行扫描与 WAL 回放，提前清零隐蔽的 Terraform 锁、镜像登录与 KMS 角色依赖。

### 信封背面算术

以下公式与 `spec/calc/08.py` 中 `drill_3_clean_room_recovery()` 实跑结果逐位一致。

1. **不可变保险库传输耗时**（$`24\text{ TiB} = 24{,}576\text{ GiB}`$，有效吞吐 $`30\text{ Gbps}`$）：

$$B_{\text{eff}} = \frac{30 \times 10^9 / 8}{1024^3} = 3.4925\text{ GiB/s}, \qquad T_{\text{xfer}} = \frac{24{,}576}{3.4925 \times 3600} = 1.95\text{ h}$$

2. **串行单扫描 vs 四集群流水线 RTO 对比**（解压 $`48\text{ TiB} = 49{,}152\text{ GiB}`$，WAL $`1{,}228.8\text{ GiB}`$，并行回放 $`600\text{ MiB/s} = 0.5859\text{ GiB/s}`$）：

$$T_{\text{scan,1}} = \frac{49{,}152}{1.5 \times 3600} = 9.10\text{ h}, \qquad T_{\text{scan,4}} = \frac{49{,}152}{6.0 \times 3600} = 2.28\text{ h}, \qquad T_{\text{wal}} = \frac{1{,}228.8}{0.5859375 \times 3600} = 0.58\text{ h}$$

$$\text{RTO}_{\text{serial}} = 1.50 + 1.95 + 9.10 + 0.58 + 1.50 \approx 14.64\text{ h} > 12.0\text{ h}\;(\text{未舍入精算})$$

计入 $`0.25\text{ h}`$ 流水线填满开销（$`T_{\text{pipe}} = \max(1.95, 2.28) + 0.25 = 2.53\text{ h}`$）：

$$\text{RTO}_{\text{pipe}} = 1.50 + 2.53 + 0.58 + 1.50 = 6.11\text{ h}\;(\text{留余 } 5.89\text{ h})$$

3. **二分探测轮次与 30 天 WORM 成本**：

$$K_{\text{probe}} = \lceil \log_2(72) \rceil = 7\text{ 轮}, \qquad V_{\text{vault}} = 24 + 30 \times 1.2 = 60.0\text{ TiB} \implies 1{,}517.33\text{ 美元/月}$$

```text
# spec/calc/08.py --json -> drill_3 复算输出
vault_xfer: 24,576 GiB @ 30.0 Gbps (3.4925 GiB/s) = 1.95h
scan_48TiB: 1_cluster(1.5 GiB/s)=9.10h vs 4_clusters(6.0 GiB/s)=2.28h (pipelined=2.53h)
wal_replay: 1,228.8 GiB @ 600 MiB/s (0.5859 GiB/s) = 0.58h
RTO_total: serial=14.64h (BREACH >12h) vs pipelined=6.11h (margin=5.89h)
lkg_binary_search: 72 snaps -> 7 probes; 30d WORM vault=60.0 TiB (~1,517.33 USD/mo)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 遏制与恢复次序 | 拒绝原账号就地恢复，先断网隔离取证并在新环境重建。 | 明确先建 Tier-0 独立身份/KMS 再拉数据，警惕恢复近期快照复毒。 | 彻底解耦计算与数据面：净源重编译计算/IAM，审计清洗 WAL 挽救交易 RPO，兼得洁净度与低丢失。 |
| 物理 RTO 算术 | 意识到数十 TiB 传输与扫描是主要恢复瓶颈。 | 算出单扫描 9.10 h 致总 RTO 14.64 h 违约，提出四集群并行流水线。 | 精确算清 3.4925 GiB/s 传输、2.53 h 流水线、0.58 h WAL 回放与 6.11 h RTO，并用二分将 72 h 压至 7 轮。 |
| 保险库架构防线 | 知道备份需 WORM 与独立账号隔离。 | 明确 S3 Object Lock 必选 Compliance Mode、单向拉取且断连主 IdP。 | 以 1,517.33 美元/月成本说服财务，落地季度全断网洁净室冷启动盲测。 |

### 致命反模式

- **反模式 1：把保险库权限交由主云账号管理或开启可被超管覆盖的 Governance Mode**。主组织超管沦陷后，攻击者先清空备份再加密生产库，WORM 防线瞬间形同虚设 [[11]](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)。
- **反模式 2：为追最短 RPO 将受感染操作系统与数据库整机快照一并恢复**。潜伏期内的 VM 与 IAM 策略被搬进洁净室，等于亲手复活持久化后门，切流后数小时即遭二次勒索 [[10]](https://csrc.nist.gov/pubs/sp/800/61/r3/final)。
- **反模式 3：只采购 WORM 存储却从未实测断网洁净室冷启**。真事故当天才发现 Terraform 锁、镜像拉取或 KMS 角色 ARN 全绑死在旧账号，纸面 6 h RTO 沦为 3 天瘫痪。

### 回归 SRE 正传

- [SEC-23｜破坏性攻击与合规韧性：勒索不可变保险库、洁净室恢复与数据主权治理](https://zyaochen.github.io/sre-security/23-cyber-resilience-clean-room-compliance/)：详解逻辑气隙保险库、Compliance WORM 与洁净室编排。
- [SEC-05｜硬件安全模块与信封加密](https://zyaochen.github.io/sre-security/05-kms-hsm-envelope/) 与 [SEC-13｜生产运维访问与不可篡改审计](https://zyaochen.github.io/sre-security/13-bastion-ssh-audit/)：夯实离线密钥分层与防擦除取证审计。
- [PLT-20｜区域级冷启动与零依赖 Bootstrap](https://zyaochen.github.io/sre-platform/20-regional-cold-start-bootstrap/) 与 [PM-15｜Google Cloud 与 UniSuper 2024 删云复盘](https://zyaochen.github.io/outage-anatomy/15-gcp-unisuper-2024-deletion/)：剖析 Tier-0 自举顺序与异云保险库实战价值。

---

## 演练 4 · 高基数标签发布撑爆 TSDB 导致全站监控失明

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/08.py` 复算）：

- **观测底座与内存基线**：多租户 Prometheus / Mimir 监控集群稳态承接 $`S_0 = 8{,}000{,}000`$ 条活跃逻辑时序，副本因子 $`RF = 3`$（共 2,400 万副本序列），分散在 $`8`$ 个 Ingester 分片上（单片 300 万条）。每片内存 $`64\text{ GiB}`$，安全红线 80%（$`51.20\text{ GiB}`$）。计入 Head 块、倒排索引（Postings）、符号表与 Go GC 余量，单条活跃序列耗内存 $`m_s = 10\text{ KiB}`$ [[13]](https://prometheus.io/docs/prometheus/latest/storage/)。稳态单片仅占 $`28.61\text{ GiB}`$（44.70%），全站 P0 SLO 告警均跑在这套共享 TSDB 上。
- **高基数爆炸触发**：支付团队上线直方图指标 `payment_http_duration_seconds_bucket`（13 桶 + `_sum` + `_count` = 15 条序列），误将无界动态字段 `order_id` 写入标签 [[14]](https://prometheus.io/docs/practices/naming/)。每分钟 $`10{,}000`$ 个唯一 `order_id` × 15 序列 × 2 种 HTTP 方法，以 $`300{,}000\text{ 条逻辑序列/min}`$（$`5{,}000\text{ 条/s}`$）冲进共享 TSDB。
- **二次重启死循环陷阱**：TSDB 在 Head 块落盘前把所有活跃序列持续写入本地 2 小时窗口 WAL；分片 OOM 被杀重启时必须全量重放磁盘 WAL 重建倒排索引，重启瞬时内存峰值达稳态的 $`1.4\text{ 倍}`$ [[13]](https://prometheus.io/docs/prometheus/latest/storage/)。2024 年 12 月 OpenAI 的集群瘫痪复盘也印证了失控遥测如何反噬核心控制面（见 [PM-21](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/)）。

![高基数动态标签撑爆分片内存并把重启拖入回放死循环](assets/08-security-lockout-obs-blind/fig-05.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「支付新版本上线 21 分钟触发 80% 内存告警，33 分钟时 8 个分片接连 OOM，看板全白、告警 503。支付团队第 35 分钟回滚代码，但 10 分钟后 8 个分片仍在 `CrashLoopBackOff`。前 5 分钟你如何定界，为何回滚救不了 TSDB，第一刀砍向哪里？」
- **常见卡点**：工程师以为回滚肇事业务、重启几次 Ingester 就能恢复，却忽略已落盘的 671 万条活跃序列（含 371 万条毒丸）WAL 在每次重启重放时都会冲到 $`89.60\text{ GiB}`$，在 64 GiB 容器内 100% 再次 OOM。
- **观测信号与第一动作**：
  1. 锁定三组信号：从采集器或 `/api/v1/status/tsdb` 提取 Top-10 基数暴涨指标与标签（锁定 `order_id`）；确认 Ingester 退出码 `137` 且日志卡在 `replaying WAL`；核查采集队列是否仍在重传积压毒丸。
  2. 第一刀双管齐下：在采集网关下发 `metric_relabel` 丢弃含 `order_id` 的积压流量 [[15]](https://opentelemetry.io/docs/collector/resiliency/)；对死循环分片二选一——临时扩容至 128 GiB 熬过 WAL 回放并切块，或隔离清空损坏的 2 h 热 WAL 分段，3 分钟内恢复全站 P0 告警。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「监控团队要求全线内存翻倍至 128 GiB 防复发；业务研发坚称去掉 `order_id` 没法排查单笔慢支付。请现场算清翻倍内存能多扛多久，并给出不牺牲单笔排障能力的信号分工方案。」
- **方案对照**：
  - 堆内存硬扛路线：单片增速达 $`1.0729\text{ GiB/min}`$，把 8 分片全翻倍至 128 GiB（硬件预算翻倍）也只把 OOM 从 32.99 min 推迟到 92.64 min（约 93 min）；2 小时即造出 $`3{,}600\text{ 万}`$ 条垃圾序列（基线 4.5 倍），无界乘法绝不能靠有界内存兜底。
  - Exemplar 联查 + Tier-0 隔离路线：TSDB 标签严守低基数（`service`、`method`、`status_class`），把 `order_id` 与 `trace_id` 通过 OpenTelemetry Exemplar 挂载在直方图采样点上，一跳钻入列式日志或尾部采样 Trace 引擎查单笔慢支付。同时把仅占基线 $`1.5\%`$（$`120{,}000`$ 逻辑序列、单片仅 $`0.43\text{ GiB}`$）的 Tier-0 黄金信号物理隔离至独立告警环，确保业务高基数炸弹永不拖瞎全站 P0 视野。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「大促每天数百次发版，单靠人工 Code Review 拦不住动态标签进指标。如何搭出覆盖研发、采集与存储的三道硬护栏？」
- **根治架构**：
  - 研发与 CI 门禁：SDK 对单标签设基数上限（超 100 折叠为 `__overflow__`）；CI 抓 `/metrics`，命中 UUID/长数字正则或序列数环比增超 20% 拦截发布。
  - 采集边缘背压：OTel Collector 配 `memory_limiter` [[15]](https://opentelemetry.io/docs/collector/resiliency/) 与动态基数熔断器，异常激增的非核心指标就地丢弃并告警属主团队。
  - 存储硬配额与 Native Histogram：Mimir/Thanos 强制单租户 `max_global_series_per_user`（50 万）超额 429 拒写；多桶直方图升级为单序列 Native Histogram 削去 15 倍桶乘法因子。

### 信封背面算术

以下公式与 `spec/calc/08.py` 中 `drill_4_tsdb_cardinality_oom()` 实跑结果逐位一致。

1. **稳态分片内存**（$`S_0 = 8{,}000{,}000`$，$`RF = 3`$，$`8`$ 分片，$`10\text{ KiB/条}`$）：

$$S_{\text{shard},0} = \frac{8{,}000{,}000 \times 3}{8} = 3{,}000{,}000\text{ 条/片}, \qquad M_{\text{shard},0} = \frac{3{,}000{,}000 \times 10}{1024^2} = 28.61\text{ GiB}\;(44.70\%)$$

2. **基数爆炸斜率与 OOM 倒计时**：

$$\Delta S_{\text{logical}} = 10{,}000 \times 15 \times 2 = 300{,}000\text{ 条/min}\;(5{,}000\text{ 条/s})$$

$$\Delta S_{\text{shard}} = 112{,}500\text{ 条/(片·min)}, \qquad \Delta M_{\text{shard}} = \frac{112{,}500 \times 10}{1024^2} = 1.0729\text{ GiB/min}$$

$$t_{\text{warn}} = \frac{51.20 - 28.61}{1.0729} = 21.06\text{ min}, \qquad t_{\text{oom}} = \frac{64.00 - 28.61}{1.0729} = 32.99\text{ min}$$

3. **WAL 1.4 倍峰值死循环、2 小时规模与 Tier-0 成本**：

$$S_{\text{oom}} = 3{,}000{,}000 + 112{,}500 \times 32.99 = 6{,}710{,}886\text{ 条/片}$$

$$M_{\text{wal,peak}} = \frac{6{,}710{,}886 \times 10 \times 1.4}{1024^2} = 89.60\text{ GiB} > 64.00\text{ GiB}\implies \text{CrashLoopBackOff}$$

2 小时失控制造 $`36{,}000{,}000`$ 条垃圾逻辑序列（基线 $`4.50\text{ 倍}`$）；独立 Tier-0 黄金信号环（$`120{,}000`$ 条，占 $`1.50\%`$）仅耗 $`0.43\text{ GiB/片}`$。

```text
# spec/calc/08.py --json -> drill_4 复算输出
baseline: 3,000,000 series/shard = 28.61 GiB (44.70% of 64 GiB)
bomb_rate: +300,000 logical/min (+112,500/shard/min = +1.0729 GiB/min)
countdown: warn(51.20 GiB)=21.06 min, OOM(64 GiB)=32.99 min (6,710,886 series/shard)
wal_replay_trap: 1.4x peak = 89.60 GiB > 64 GiB -> CrashLoopBackOff even after rollback
unchecked_2h: 36,000,000 junk series (4.5x base); Tier-0 ring(1.5%)=0.43 GiB/shard
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 故障机理与止血 | 识别 `order_id` 乘直方图桶撑爆内存，提议回滚并加内存。 | 指出需在采集端 Relabel 清积压，理解重启卡死与 WAL 有关。 | 算出 1.0729 GiB/min、32.99 min OOM 与 89.60 GiB WAL 峰值，给出「采集剥离 + 临扩/截断热 WAL」解套。 |
| 信号分工与取舍 | 禁止把 `order_id` 放进指标标签，建议查日志。 | 驳回翻倍内存方案，指出 2 h 3,600 万序列会击穿任何扩容。 | 给出低基数直方图 + Exemplar 一跳联查 Trace/Log + Native Histogram，兼顾排障与稳态。 |
| 隔离与长期护栏 | 提出租户配额与代码评审标签规范检查。 | 落地 SDK 折叠 + OTel Collector 背压弃载 + 租户 429 三层拦截。 | 算清 Tier-0 仅占 1.5%（0.43 GiB/片），落地独立黄金信号告警环彻底阻断业务连坐。 |

### 致命反模式

- **反模式 1：将业务明细排障指标与全站 P0 告警混跑在同一无配额共享 TSDB 上**。单个边缘业务放进一个动态 ID 标签，半小时内就能拉着全站核心告警集体失明 [[14]](https://prometheus.io/docs/practices/naming/)。
- **反模式 2：试图靠「回滚发布 + 原地反复重启」解救已 OOM 的 TSDB**。忽视 WAL 重放 1.4 倍峰值只会在 `CrashLoopBackOff` 中浪费数小时黄金恢复窗 [[13]](https://prometheus.io/docs/prometheus/latest/storage/)。
- **反模式 3：只在存储端事后加内存，不在采集边缘与 SDK 设硬上限**。数据一旦写进 WAL 就已引爆倒排索引，必须在 OTel Collector 与 SDK 最外层就地拦截毒丸 [[15]](https://opentelemetry.io/docs/collector/resiliency/)。

### 回归 SRE 正传

- [OBS-06｜时序引擎内部解剖：Gorilla 压缩、倒排索引与 WAL 回放内存峰值](https://zyaochen.github.io/sre-observability/06-tsdb-gorilla-internals/)：深挖单序列内存构成与 WAL 重启峰值机理。
- [OBS-07｜高基数内存爆炸与限流护栏：乘法放大、Series Churn 与 Relabel 拦截](https://zyaochen.github.io/sre-observability/07-cardinality-explosion/)：落地多租户配额、基数门禁与 Native Histogram。
- [OBS-03｜采集网关流水线与背压控制](https://zyaochen.github.io/sre-observability/03-collector-pipeline-backpressure/) 与 [PM-21｜OpenAI 2024 集群瘫痪：遥测配置压垮控制面](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/)：筑牢 Collector 背压防线并吸取遥测反噬教训。

---

## 演练 5 · 监控告警系统与业务共享同一区域/认证故障域

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（所有数值均可由 `spec/calc/08.py` 复算）：

- **共因耦合现状**：企业将统一监控平台（TSDB + Alertmanager + Grafana + 自建值班网关）全量部署在主业务所在 Region-A，工程师登录统一依赖同区的企业 SSO/OIDC IdP，告警经同区出口 NAT 发往内部聊天软件。单区域年均不可用概率按 99.9% 折算为 $`p_A = p_B = 10^{-3}`$（年均 8.76 h）；即便跨云部署，若共享同一全球配置流水线仍存在约 $`\beta = 5\%`$ 的共因失效因子。
- **沉默的 22 分钟**：某工作日下午 Region-A 发生底层网络与认证中断（呼应 AWS S3 状态页自依赖 [PM-06](https://zyaochen.github.io/outage-anatomy/06-aws-s3-2017-typo-restart/)、Meta 骨干撤回连带内部认证锁死 [PM-01](https://zyaochen.github.io/outage-anatomy/01-meta-2021-bgp-lockout/) 与 Datadog 底层升级致多区失明 [PM-20](https://zyaochen.github.io/outage-anatomy/20-datadog-2023-systemd-blind/) [[19]](https://www.datadoghq.com/blog/2023-03-08-multiregion-infrastructure-connectivity-issue/)）。故障前 22 分钟零 P0 告警，直到大客户致电客服才人工升级；工程师登录监控与切流台时又因主 SSO 挂死被锁在门外。
- **预算与带宽约束**：业务 SLO 99.99%（30 天错误预算 $`4.32\text{ min}`$）。Region-A 原始全量遥测流（日志 + 全链路 + 明细指标）带宽 $`12\text{ Gbps}`$；剥离出的 Tier-0 核心黄金信号摘要仅需 $`5\text{ Mbps}`$。跨云出口流量单价按 $`0.09\text{ 美元/GB}`$ 估算。

![观测故障域解耦用万分之四带宽成本换取两分钟盲区止损](assets/08-security-lockout-obs-blind/fig-06.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「客服惊醒团队时已失明 22 分钟。App 白屏、Pager 寂静、Grafana 报 SSO 502、内部工单与跳板机全登不上。前 5 分钟你靠哪三组不依赖 Region-A 的外部证据完成定界并敢于拍板切流？」
- **常见卡点**：过度依赖内部看板的工程师会反复刷新内部状态页、重连 VPN 并催促修 SSO，白白错失摘离故障区的窗口。
- **观测信号与第一动作**：
  1. 切三组独立外部视角：第三方多运营商合成拨测与 CDN 边缘回源 5xx 报表；硬件 MFA（FIDO2）与独立账号静态凭据带外 Break-Glass 通道直连 GSLB；公网蜂窝语音/SMS 与外部协作通道沟通 [[17]](https://sre.google/sre-book/practical-alerting/)。
  2. 第一动作果断摘流：一旦外部多数派拨测与 CDN 边缘确认 Region-A 持续 5xx/黑洞，不等内部监控与 SSO 恢复，直接用带外 GSLB 静态开关将流量切往健康区。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「CTO 要求监控迁出 Region-A，但全量跨云双活被 CFO 因近 35 万美元/月的出口费直接否决；运维团队也反对加心跳，因为之前 30 s 丢一次心跳就响铃每天误报近 30 次。请用算术给出既过 CFO 又能管住误报的解耦方案。」
- **方案对照**：
  - 全量跨云 + 单跳心跳路线：$`12\text{ Gbps}`$ 原始流月出口 $`3{,}888{,}000\text{ GB}`$（$`349{,}920\text{ 美元/月}`$）；30 s 单次丢包（1% 抖动）即响铃每天误报 $`28.80\text{ 次}`$，两天内必被值班关闭。
  - 分层外送（Tier-0）+ 3 周期 Watchdog 路线：99.96% 明细留在 Region-A 本地排障，仅边缘预聚合 $`5\text{ Mbps}`$ 四黄金信号送异云元监控 [[18]](https://aws.amazon.com/builders-library/instrumenting-distributed-systems-for-operational-visibility/)，月流 $`1{,}620\text{ GB}`$ 仅 145.80 美元/月（省 99.96%，带宽压低 2,400 倍）；Alertmanager 每 30 s 向独立第三方接收器发常驻 `Watchdog` [[16]](https://prometheus.io/docs/alerting/latest/alertmanager/)，连续丢 3 周期加抖动 120 s（2.0 min）告警，单次省下 20 min（4.63 倍整月 99.99% 错误预算），年误报压至 1.05 次/年（$`k=4`$ 更低至 0.0105 次/年）。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「搬到异云后，为什么仍可能『主区和异云监控一起挂』？如何收口隐藏共因，把解耦做成长期制度？」
- **根治架构**：
  - 斩断四条隐藏共因链（把共因因子 $`\beta`$ 从 5% 压向零）：元监控、告警与 GSLB 必须具备绕开企业主 SSO 的本地硬件 MFA Break-Glass 登录并每季度盲测；严禁用同一条全局 CI/CD 或运维批处理通道同时向主区与异云元监控推配置和系统更新 [[19]](https://www.datadoghq.com/blog/2023-03-08-multiregion-infrastructure-connectivity-issue/)（5% 共因就会把风险降幅从 1,000 倍腰斩至 19.63 倍）；P0 与 Watchdog 直连公网蜂窝语音/SMS 第三方呼叫平台；将多点外部合成拨测与独立域名 RUM 升格为 P0 一等告警源，内部指标沉默且外部全红直接定性为「观测失明 + 区域黑洞」[[17]](https://sre.google/sre-book/practical-alerting/)。

### 信封背面算术

以下公式与 `spec/calc/08.py` 中 `drill_5_obs_fault_domain_decoupling()` 实跑结果逐位一致。

1. **共因耦合 vs 独立故障域同盲风险**（$`p_A = p_B = 10^{-3}`$，全年 $`8{,}760\text{ h}`$）：

$$P_{\text{blind,coupled}} = 10^{-3}\;(8.76\text{ h/年}), \qquad P_{\text{blind,indep}} = p_A p_B = 10^{-6}\;(31.54\text{ s/年}, \text{直降 } 1{,}000\times)$$

含 $`\beta = 5\%`$ 共享配置/发布共因时：

$$P_{\text{blind,cmf}} = 0.05 \times 10^{-3} + 0.95 \times 10^{-6} = 5.095 \times 10^{-5}\;(26.78\text{ min/年}, \text{降幅骤缩至 } 19.63\times)$$

2. **Watchdog 检测延迟与误报权衡**（$`T_{\text{hb}} = 30\text{ s}`$，$`q = 1\%`$，每天 2,880 周期、全年 1,051,200 周期）：

- $`k=1`$（30 s）：$`\text{FP}_{k=1} = 0.01 \times 2{,}880 = 28.80\text{ 次/天}`$。
- $`k=3`$（120 s = 2.0 min）：$`\text{FP}_{k=3} = 0.01^3 \times 1{,}051{,}200 = 1.05\text{ 次/年}`$。
- $`k=4`$（150 s = 2.5 min）：$`\text{FP}_{k=4} = 0.01^4 \times 1{,}051{,}200 = 0.0105\text{ 次/年}`$。
- MTTD 从 22 min 压至 2 min 省下 $`20.0\text{ min}`$，相当于 99.99% SLO 整月错误预算（$`4.32\text{ min}`$）的 $`4.63\text{ 倍}`$。

3. **跨云出口 FinOps 对比**（月按 $`2{,}592{,}000\text{ s}`$，$`0.09\text{ 美元/GB}`$）：

$$V_{\text{full}} = 3{,}888{,}000\text{ GB/月} \implies 349{,}920.00\text{ 美元/月}$$

$$V_{\text{tier0}} = 1{,}620\text{ GB/月} \implies 145.80\text{ 美元/月}\;(\text{带宽 } 1/2{,}400, \text{省 } 99.96\%)$$

```text
# spec/calc/08.py --json -> drill_5 复算输出
blind_risk: coupled=8.76 h/yr vs indep=31.54 s/yr (1,000x) vs 5%_cmf=26.78 min/yr (19.63x)
watchdog_fp: k=1 -> 28.80/day; k=3 (120s) -> 1.05/yr; k=4 (150s) -> 0.0105/yr
mttd_gain: 22m -> 2m saves 20.0 min = 4.63x of 99.99% 30d error budget (4.32 min)
egress_finops: full(12 Gbps)=3,888,000 GB ($349,920/mo) vs Tier-0(5 Mbps)=1,620 GB ($145.80/mo, -99.96%)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 失明现场定界 | 借助外部拨测与 CDN 日志定界，先切流止损再查根因。 | 识别主 SSO 在 Region-A 是第二道锁门，提出独立应急登录通道。 | 组合外部多数派拨测、硬件 MFA Break-Glass 与独立蜂窝通信，5 分钟内安全拍板切流。 |
| 成本与误报算术 | 理解全量跨云太贵应只送核心告警，心跳阈值不可过短。 | 量化 34.99 万 vs 145.80 美元/月（省 99.96%）鸿沟，落地 120 s Watchdog。 | 算清 $`k=1`$（28.8 次/天）至 $`k=3`$（1.05 次/年）压降及 20 min = 4.63 倍月错误预算 ROI。 |
| 隐藏共因治理 | 建议监控与业务跨区域或跨云物理部署。 | 识破异云后仍共享配置流水线与主 SSO 的隐蔽共因。 | 用 5% 共因把降幅从 1,000 倍腰斩至 19.63 倍的硬算术，推动认证、发布、通知与黑盒四重解耦。 |

### 致命反模式

- **反模式 1：把「零告警响起」当成「系统健康」**。共因故障域下的全区中断恰好表现为彻底寂静，缺少外部 Dead Man's Switch 反查的监控体系总在最关键的 20 分钟缺席 [[16]](https://prometheus.io/docs/alerting/latest/alertmanager/) [[17]](https://sre.google/sre-book/practical-alerting/)。
- **反模式 2：异云部署了元监控，却让鉴权、告警出口或配置下发绕回主区**。2021 年 Meta 故障中认证与运维工具连带自锁正是此类共因写照（见 [PM-01](https://zyaochen.github.io/outage-anatomy/01-meta-2021-bgp-lockout/)）；只要留一条回环依赖，异云监控实战即失效。
- **反模式 3：不分层直接提报 12 Gbps 全量跨云搬迁，被成本否决后原地裸奔**。剥离万分之四带宽（5 Mbps）的 Tier-0 生命体征逃生，即可花 145.80 美元/月拿到 99.9% 的保命价值 [[18]](https://aws.amazon.com/builders-library/instrumenting-distributed-systems-for-operational-visibility/)。

### 回归 SRE 正传

- [OBS-05｜观测系统自身的独立故障域：Dead Man's Switch 心跳、带外控制面解耦与公开监控失明复盘](https://zyaochen.github.io/sre-observability/05-meta-monitoring-plane/)：完整展开元监控独立拓扑与 Watchdog 工程实践。
- [OBS-13｜黑盒拨测与真实用户体验（RUM）](https://zyaochen.github.io/sre-observability/13-synthetic-rum-blackbox/) 与 [SRE-06｜告警与值班：燃烧率告警、降噪与可持续 on-call](https://zyaochen.github.io/sre-runbook/06-alerting-oncall/)：夯实全球多数派黑盒判据与告警降噪。
- [PLT-08｜应急变更通道与 Break-Glass 工程](https://zyaochen.github.io/sre-platform/08-break-glass-emergency-delivery/)、[PM-20｜Datadog 2023 监控失明复盘](https://zyaochen.github.io/outage-anatomy/20-datadog-2023-systemd-blind/) 与 [PM-06｜AWS S3 2017 状态页自依赖](https://zyaochen.github.io/outage-anatomy/06-aws-s3-2017-typo-restart/)：复盘离线 Break-Glass 与状态页自依赖历史教训。

---

## 参考文献

[1] IETF. RFC 8446: The Transport Layer Security (TLS) Protocol Version 1.3 (https://datatracker.ietf.org/doc/html/rfc8446)
[2] IETF. RFC 5280: Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile (https://datatracker.ietf.org/doc/html/rfc5280)
[3] IETF. RFC 6960: X.509 Internet Public Key Infrastructure Online Certificate Status Protocol (OCSP) (https://datatracker.ietf.org/doc/html/rfc6960)
[4] SPIFFE Project. SPIFFE Concepts: Workload Identity, X.509-SVID, and Trust Bundles (https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)
[5] CNCF cert-manager. Certificate Lifecycle and Automated Rotation Documentation (https://cert-manager.io/docs/concepts/certificate/)
[6] Kubernetes Documentation. Dynamic Admission Control: Mutating and Validating Webhooks (https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)
[7] Kubernetes Documentation. Validating Admission Policy (CEL) Reference (https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/)
[8] Kubernetes Documentation. API Priority and Fairness (APF) Flow Control (https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)
[9] NIST. Special Publication 800-209: Security Guidelines for Storage Infrastructure (https://csrc.nist.gov/pubs/sp/800/209/final)
[10] NIST. Special Publication 800-61 Revision 3: Incident Response Recommendations and Considerations for Cybersecurity Risk Management (https://csrc.nist.gov/pubs/sp/800/61/r3/final)
[11] AWS Documentation. Locking Objects with Amazon S3 Object Lock (Compliance Mode) (https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)
[12] AWS Well-Architected Framework. Security Pillar: Identity, Isolation, and Incident Response (https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/welcome.html)
[13] Prometheus Documentation. TSDB Storage Internals, Head Block, and Write-Ahead Log (WAL) (https://prometheus.io/docs/prometheus/latest/storage/)
[14] Prometheus Documentation. Metric and Label Naming Best Practices (https://prometheus.io/docs/practices/naming/)
[15] OpenTelemetry Documentation. Collector Resiliency, Memory Limiter, and Backpressure (https://opentelemetry.io/docs/collector/resiliency/)
[16] Prometheus Documentation. Alertmanager Architecture and Watchdog Heartbeat Alerting (https://prometheus.io/docs/alerting/latest/alertmanager/)
[17] Google SRE Book. Chapter 10: Practical Alerting from Time-Series Data (https://sre.google/sre-book/practical-alerting/)
[18] AWS Builders' Library. Instrumenting Distributed Systems for Operational Visibility (https://aws.amazon.com/builders-library/instrumenting-distributed-systems-for-operational-visibility/)
[19] Datadog Blog. 2023-03-08 Incident: Infrastructure Connectivity Issue Affecting Multiple Regions (https://www.datadoghq.com/blog/2023-03-08-multiregion-infrastructure-connectivity-issue/)

---

上一篇：[DRILL-07](./07-platform-iac-cold-start.md) · [目录](./README.md) · 下一篇：[DRILL-09](./09-facility-power-thermal-faults.md)
