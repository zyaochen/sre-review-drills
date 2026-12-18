# DRILL-07｜平台安全与观测｜IaC 爆炸半径、多集群升级与零依赖冷启动五题推演

> 平台工程评审中最隐蔽的脆性，藏在热态运转顺滑的控制面依赖环与声明式状态锁里。日常发布越自动、成本压榨越极致，事故爆发时的爆炸半径、回滚自锁、舰队级联升级雷与区域冷启动死锁就越致命；架构评审的分水岭，在于 15 分钟内能否算清锁队列饱和度、预算燃烧率、波次捕获概率、多池配额裕度与零依赖关键路径。

## 核心结论

本篇聚焦平台底座、声明式交付与冷启动自举层的五道高频开放推演：Terraform State 漂移与误删防线、回滚卡死在宕机 CI/GitOps 控制面、240 个 Kubernetes 集群舰队升级踩雷止血、大促期云 Spot 集体回收与配额枯竭，以及区域全灭后的零依赖冷启动编排。这五道题浓缩了平台评审中最常失手的五条硬边界：

- **声明式单锁过载会倒逼手工漂移，防误删须靠分层切分与机器门禁**：4,200 资源单 State 刷新占锁 17.5 分钟，高峰锁利用率 1.3125 迫使值班人员走控制台热修；18 处销毁混入 95.26% 噪声后人工全拦率仅 5.36%。应按「区域 × 层级 × 单元」拆为 21 State（核心半径降 95.71%），叠加 `prevent_destroy`、OPA 与 IAM/SCP Deny。
- **应急回滚必须脱离常规 CI/GitOps 故障域，并将 LKG 镜像钉在节点本地**：40% 5xx（800x 燃烧率）下 99.95% 月度预算仅撑 54.0 分钟。6 跳常规链路健康态也需 26.0 分钟（烧 48.15%），劣化时串行可用性跌至 26.21%。须建带外 Break-Glass，用占盘 3.6%（3.6 GiB）的 LKG 钉留 90 秒止血（耗 2.78%），并以暂停同步加 TTL 回填防覆写。
- **百级 K8s 舰队升级是「捕获概率 × 爆炸半径 × 截止期」的三元规划**：240 集群（30,000 节点）面临 40 工作日 EOL，粗放 40 并发出错率 91.58%、踩雷即挂 12 集群（1,500 节点）。需提前 14 天预扫弃用 API 与死锁 PDB，5 环波次加自动熔断将半径压至 1.67%（降 90%），25% 激增蓝绿节点池把节点替换从 252 分钟压至 40 分钟（省 84.13%），23 工作日完工并留 42.5% 缓冲。
- **FinOps 降本忌押注单一 Spot 实例族，区域配额须计入 2 分钟排空重叠**：80% 单族 Spot 省 55.88%，但 65% 回收瞬丢 1,040 台（52.0%）留 31.43% 硬缺口，旧机占配额使 6,000 vCPU 余量每波仅补 187 台、耗 24 分钟。应以 50% ODCR/SP 保底 P0、50% 拆至 6 个跨族跨代 Spot 池——损失压至 9.6%（利用率 77.43%），仅比脆弱版贵 14.17%，配额按 1.35x 拉至 86,400 vCPU。
- **区域冷启动必须将隐蔽循环依赖斩成 DAG，正面破解带宽墙与 LIST 风暴**：热态正常的 `K8s ↔ DNS ↔ PKI/IAM ↔ Registry` 四角环冷启即死锁。须建物理级 Tier 0 自举底座（17.0 分钟），把 8 TiB 库从 354.53 分钟单流改为 16 分片并行（26.85 分钟），以 6 波次入群加 APF 与 P2P 化解 36,000 并发 LIST（90x 过载），全区关键路径 79.14 分钟守住 90 分钟 RTO。

| 题号 | 场景命题 | 核心物理与排队约束 | 区分 Staff 级的关键判据 | 对应 SRE 正传 |
|---|---|---|---|---|
| 演练 1 | Terraform State 漂移与批量重建防线 | 17.5 min 刷新锁饱和 $`\rho=1.3125`$、人工漏网率 94.64%、12 TiB 恢复 13.98 h | 拆出锁争用诱发漂移正反馈，用 21 State + `moved`/`import` + OPA + IAM Deny 三层封死 | PLT-01 / PLT-02 / SRE-20 / PM-15 |
| 演练 2 | 事故回滚卡死在宕机 CI/GitOps 控制面 | 800x 燃烧率 54 min 耗尽预算、6 跳可用性 26.21%、600 节点冷拉 3,020 Gbit | 证明健康 CI 仍烧 48.15% 预算，建独立身份 Break-Glass + 3.6 GiB 本地钉留 90 s 止血 | PLT-05 / PLT-06 / PLT-08 / PM-01 |
| 演练 3 | 240 个 K8s 集群舰队升级踩雷止血 | 40 并发出错率 91.58%、原地 252 min vs 蓝绿 40 min、Ring 0–2 捕获率 99.45% | 算出 5 环 23 工作日排期留 17 天缓冲、跨 AZ/Cell 互斥波次、96 节点单区激增配额与 API 预扫 | PLT-09 / PLT-10 / CTL-12 / SRE-18 |
| 演练 4 | 大促期云 Spot 集体回收与配额枯竭 | 65% 单族回收丢 1,040 台（52%）、缺口 31.43%、配额重叠 24 min 补机 | 算清 50% SP/ODCR + 6 池 Spot 损失压至 9.6%（仅贵 14.17%），锁定 86,400 vCPU 激增配额 | PLT-13 / PLT-15 / PLT-16 / SRE-22 |
| 演练 5 | 区域全灭后的零依赖冷启动编排 | 四角环路 RTO = $`\infty`$、8 TiB 单流 354.5 min、36,000 LIST 过载 90x | 构造 Tier 0 物理破环底座，以 16 分片并行 + 6 波 P2P 将 DAG 关键路径钉死在 79.14 min | PLT-18 / PLT-20 / CTL-11 / PM-06 |

![平台治理五类失手点都源于控制面耦合与爆炸半径失控](assets/07-platform-iac-cold-start/fig-01.svg)

---

## 演练 1 · Terraform State 漂移与批量重建误删核心资源的防线设计

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（全部数值可由 `spec/calc/07.py` 精确复算）：

- **拓扑与 State 现状**：支付与账务平台跨 3 个云区域（US-East、EU-Central、AP-South）用单一巨石 Terraform State（对象存储 + DynamoDB 锁）管理 $`R_{\text{mono}} = 4{,}200`$ 个云资源，包括 VPC、子网、NAT 网关、KMS 密钥、IAM、EKS 集群、12 TiB 核心 RDS 主从库与 2,580 个业务侧资源 [[1]](https://developer.hashicorp.com/terraform/language/state)。云端有效读刷新速率 $`r_{\text{api}} = 12\text{ req/s}`$，平均每资源在 Plan 阶段触发 3 次 Read API。每日 4 小时变更高峰涌入 18 个 PR（$`\lambda = 4.5\text{ 次/小时}`$）。
- **漂移与误删导火索**：凌晨 03:15 值班工程师为急救 AP-South 路由抖动，在控制台手工新增了静态路由并放通核心 RDS 安全组（Console Drift）。次日 10:00 例行升级 `vpc-base` 模块 v4 至 v5，子网与参数组 `for_each` 键名改版，CI 输出 1,180 行 Plan、含 380 处 diff——362 处为无害标签微调，深埋其中的 18 处破坏性操作包含核心 12 TiB RDS 的 `-/+` 重建、3 个生产 NAT 网关销毁与 12 个子网替换。核心库 RTO 红线为 30 分钟，对象存储快照全量恢复持续吞吐为 $`250\text{ MiB/s}`$。

![拆小 State 并用机器策略拦截重建才能锁住 IaC 爆炸半径](assets/07-platform-iac-cold-start/fig-02.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「10:12 该 PR 已获忙碌同事 Approve，CI 将在 3 分钟后自动 Apply。你在群里瞄到 1,180 行 Plan 中混有核心库 `-/+` 和凌晨热修回滚。前 5 分钟如何按序止血，怎么把 18 处破坏性操作从噪声里剥出来？」
- **常见卡点**：初级工程师常在控制台把凌晨手工路由删掉去「迁就代码」，瞬间复现凌晨断网；另一类误区是用 `terraform apply -target=...` 绕过有状态资源，却留下畸形依赖图，下一次全量 Apply 仍会引爆重建。
- **观测信号与第一动作**：
  1. 立刻取消排队中的 Apply 作业并冻结主干自动 Apply，防止并行 PR 抢锁推进半成品。
  2. 机器解析替代肉眼扫屏：对二进制 plan 执行 `terraform show -json tfplan`，筛选 `.resource_changes[]` 中动作含 `delete` 的条目，5 秒抽出全部 18 个高危资源及 `replace_paths`（定位究竟是键名变更还是不可变属性变动）。
  3. 分类无损对账：先跑只读 `terraform plan -refresh-only` 确认线上真态，对凌晨控制台热修用 `import {}` 块吸收进代码（零闪断）；对模块键名改版用 `moved {}` 块声明新旧地址映射 [[3]](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring)，只改 State 索引不碰底层资源。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「研发负责人问：给核心资源加上 `lifecycle { prevent_destroy = true }` 再加双人审超长 Plan，不就能省掉拆 State 吗？请用算术证伪『单大 State + 人工审 + `prevent_destroy`』的组合。」
- **方案对照**：
  - 路线 A（4,200 资源单 State + 人审 + `prevent_destroy`）：刷新发 12,600 次 API，占锁 17.5 分钟；高峰 4.5 次/小时下锁利用率 $`\rho = 1.3125 > 1`$，队伍发散迫使工程师绕道控制台。380 处 diff 中噪声占 95.26%，单处 85% 检出率下 18 处全拦仅 $`0.85^{18} = 5.36\%`$（漏放 94.64%）。且重构删块或 `count = 0` 会让 `prevent_destroy` 直接失效 [[2]](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle)。误删 12 TiB 库按 250 MiB/s 恢复需 13.98 小时，超 30 分钟 RTO 达 27.96 倍。
  - 路线 B（21 State 拆分 + 三层机器防线）：拆为 3 区域 × 3 基础层（Foundation/Data/Cluster，9 State 各 180 资源）与 3 区域 × 4 业务 Cell（12 State 各 215 资源）。核心数据层爆炸半径降至 180（-95.71%），刷新缩至 45.0 秒（App 53.75 秒），业务锁利用率跌至 0.0042；CI 强接 OPA 审 `tfplan.json` [[4]](https://www.openpolicyagent.org/docs/latest/terraform/)，常规 CI 角色的 IAM 与 SCP 显式 Deny `rds:DeleteDBInstance`、`ec2:DeleteVpc` 与 `kms:ScheduleKeyDeletion`。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「拆成 21 个 State 后跨层引用怎么不引入新耦合？若底层编排工具自身出现空白参数默认值 bug（如 2024 年 Google Cloud 误删 UniSuper 私有云 [[5]](https://cloud.google.com/blog/products/infrastructure/details-of-google-cloud-gcve-incident)），靠 Terraform 门禁拦得住吗？」
- **根治架构**：
  - 只读契约解耦跨 State 引用：禁止业务层直接 `terraform_remote_state` 读底座全量状态文件，改由 Foundation/Data 层把 VPC ID、子网标签、库端点写入区域参数存储（SSM/Consul），业务层仅做只读查询。
  - 四层纵深防线抵御工具级失控：代码层对变量强制 `validation {}` 拒绝空串与隐式 TTL；CI 策略层由 OPA 锁死 Data/Foundation 层 `destroy_count == 0`、App 层替换比例 $`\le 5\%`$ 及 `plan_age <= 30 min`，破例须双人审批切换独立高权角色；云账号层开启原生删除保护与 SCP 显式拒绝；备份层将加密密钥与 WORM（Object Lock）快照隔离至独立云账号，主账号失控全灭仍可完整还原。
  - 只读漂移日巡：每日低峰以只读凭证执行 `-refresh-only -detailed-exitcode`（严禁自动 Apply 回写），24 小时内派单将控制台急救改动吸收回代码。

### 信封背面算术

以下公式与 `spec/calc/07.py` 中 `drill_1_iac_state_blast_radius()` 实跑输出逐位一致。

1. **巨石 State 刷新耗时与锁饱和度**（$`R_{\text{mono}} = 4{,}200`$，3 API/资源，$`r_{\text{api}} = 12\text{ req/s}`$，$`\lambda = 4.5\text{ 次/h}`$）：

$$T_{\text{refresh,mono}} = \frac{4{,}200 \times 3}{12} = 1{,}050.0\text{ s} = 17.50\text{ min}, \qquad \rho_{\text{lock,mono}} = 4.5 \times \frac{17.50}{60} = 1.3125 > 1$$

2. **21 State 拆分后的刷新耗时、爆炸半径与锁利用率**（9 底座 State × 180 + 12 业务 State × 215 = 4,200；75% PR 落业务层）：

$$T_{\text{refresh,infra}} = \frac{180 \times 3}{12} = 45.0\text{ s}, \qquad T_{\text{refresh,app}} = \frac{215 \times 3}{12} = 53.75\text{ s}$$

$$\text{BlastRadius}_{\text{data}} = \frac{180}{4{,}200} = 4.29\%\;(-95.71\%), \qquad \rho_{\text{lock,app}} = \frac{4.5 \times 0.75}{12} \times \frac{53.75}{3{,}600} = 0.0042$$

3. **噪声 Plan 人工漏放概率**（380 diff 中 18 处销毁，噪声比 95.26%，单处检出率 $`p_h = 0.85`$）：

$$P_{\text{all\_caught}} = 0.85^{18} = 5.36\%, \qquad P_{\text{slip}} = 1 - 0.85^{18} = 94.64\%$$

4. **误删 12 TiB 核心库快照恢复 RTO**（$`250\text{ MiB/s}`$，目标 RTO 30 min）：

$$\text{RTO}_{\text{restore}} = \frac{12 \times 1{,}024 \times 1{,}024}{250} = 50{,}331.6\text{ s} = 13.98\text{ h}\;(27.96\times\text{ 超标})$$

```text
# spec/calc/07.py --json -> drill_1 复算输出
mono: 4,200 res -> 12,600 API calls -> 1,050.0s (17.50 min), rho_lock=1.3125 (saturated)
split(21 states): infra=180 res (45.0s, radius=4.29%, -95.71%), app=215 res (53.75s, rho=0.00420)
human review: noise=95.26%, P(all 18 caught)=5.36%, P(>=1 slip)=94.64%
accidental 12 TiB RDS restore @ 250 MiB/s: 50,331.6s = 13.98h (27.96x over 30-min RTO)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 止血与对账 | 喊停 Apply，不贸然覆盖控制台热修，知道用 `state mv` 避开重建。 | 5 分钟内用 `show -json` 抽出 18 处 delete，区分 `import {}` 吸收热修与 `moved {}` 承接改名。 | 禁用 `-target` 防畸形图，联动核查 `replace_paths` 阻断隐性参数组重启。 |
| 定量洞察 | 定性指出大 State 慢、千行 Plan 容易看漏。 | 算出 17.5 分钟刷新、95.71% 半径降幅及 12 TiB 13.98 小时恢复墙。 | 算出锁利用率 $`\rho=1.3125`$ 揭示「锁慢→手改→漂移」因果环，用 94.64% 漏网率证伪人审。 |
| 长期防线 | 加 `prevent_destroy` 与 PR 双审。 | 识破删块绕过 `prevent_destroy` 盲区，引入 OPA 策略门禁扫描 `plan.json`。 | 落地「变量校验 + OPA + IAM/SCP Deny + 跨账号 WORM 备份」四层纵深，以参数存储解耦跨 State。 |

### 致命反模式

- **反模式 1：把 `prevent_destroy = true` 当成万能防删锁**。当整个 `resource` 或 `module` 块被重构删掉或 `count = 0` 时，配置树内已无该声明，销毁请求仍会下发 [[2]](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle)。必须由 OPA 审查 `plan.json` 并叠加云端 IAM/SCP 显式拒绝兜底。
- **反模式 2：启用无人值守的夜间自动 Apply 纠正漂移**。自动回写会在值班人员毫无察觉时把凌晨手工路由或安全组急救补丁抹平，二次触发故障。漂移巡检必须默认只读，回写方向必须由人裁决。
- **反模式 3：常规自动化角色持有核心库与加密密钥删除权**。2024 年 Google Cloud 与 UniSuper 双区域私有云误删事件表明，自动化编排缺少空白参数校验与批量删除硬拦截时足以穿透多区冗余（见 [PM-15](https://zyaochen.github.io/outage-anatomy/15-gcp-unisuper-2024-deletion/)）[[5]](https://cloud.google.com/blog/products/infrastructure/details-of-google-cloud-gcve-incident)。

### 回归 SRE 正传

- [PLT-01｜IaC 状态管理、锁与爆炸半径：Terraform/OpenTofu State 切分与误删防线](https://zyaochen.github.io/sre-platform/01-iac-state-blast-radius/) 与 [PLT-02｜基础设施漂移、手动急救与状态对账：Drift 检测、盲目回写灾难与导入治理](https://zyaochen.github.io/sre-platform/02-config-drift-reconciliation/)：系统展开分层 State 与无损对账剧本。
- [SRE-20｜一切即代码：IaC、GitOps、策略即代码与平台工程](https://zyaochen.github.io/sre-runbook/20-everything-as-code/) 与 [SEC-08｜细粒度授权与策略引擎：RBAC/ABAC/Zanzibar 关系模型、云 IAM 提权路径收敛与 OPA 评估延迟治理](https://zyaochen.github.io/sre-security/08-iam-rbac-policy/)：落地 OPA 策略即代码与 IAM/SCP 权限边界。
- [PM-15｜Google Cloud 与 UniSuper 2024 删云：空白参数隐式 TTL 与双区共毁](https://zyaochen.github.io/outage-anatomy/15-gcp-unisuper-2024-deletion/)：复盘自动化隐式默认值与异账号不可变备份教训。

---

## 演练 2 · 事故回滚卡死在已宕机的 CI/GitOps 控制平面

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（全部数值由 `spec/calc/07.py` 实跑复算）：

- **SLO 与交付链基线**：核心电商结算服务 `checkout-api` 部署在单区 600 台 K8s 节点，30 天可用性 SLO 为 99.95%（全月错误预算 $`21.6\text{ min}`$），单次发布事故红线不超过月度预算 20%。所有发布与回滚均强制走 6 跳串行链路：`企业 SSO（OIDC）→ 内部 Git → CI Runner（重编与扫描）→ 中心 OCI 制品库 → ArgoCD（开启 Auto-Sync 与 Self-Heal）→ 生产 K8s API` [[6]](https://sre.google/sre-book/release-engineering/) [[8]](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)。健康态下完整 Git Revert 耗时：PR 3 min + CI 编译 12 min + 推镜像 2 min + Argo 同步 3 min + 滚动 6 min = $`26.0\text{ min}`$。
- **事故与物理墙**：14:00 发布 `v4.12.0` 后 3 分钟内触发 40% 5xx（错误预算燃烧率 $`800\times`$），并拖垮同区域共享的入口代理与 SSO。受共享故障域劣化影响，6 跳交付链每跳可用性跌至 $`A_{\text{hop}} = 0.80`$，回滚卡死 45.0 分钟。单镜像解压占 1.8 GiB、压缩传输 $`600\text{ MiB}`$（$`5.0332\text{ Gbit}`$），中心制品库出口带宽 $`10\text{ Gbps}`$；因未设旧镜像钉留，旧版 `v4.11.9` 已被节点 kubelet GC 清理 [[9]](https://kubernetes.io/docs/concepts/architecture/garbage-collection/)。

![回滚通道绑死常规 CI 会在 54 分钟内烧干月度错误预算](assets/07-platform-iac-cold-start/fig-03.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「14:05，40% 结算请求报 5xx，Git Revert 卡在 SSO 与 CI 504。群里有人提议先修 CI 再回滚，有人要直接 `kubectl set image` 强改线上。前 5 分钟你怎么决策，直接改 K8s 会踩什么暗坑？」
- **常见卡点**：把黄金 10 分钟耗在修 CI 上违背先保数据面的第一原则 [[7]](https://sre.google/sre-book/emergency-response/)；直接 `kubectl set image` 却忘了 ArgoCD 正开着 `selfHeal: true` [[8]](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)，不到 15 秒控制器就会把线上的 `v4.11.9` 无情覆写回坏版本 `v4.12.0`，引发 Pod 震荡。
- **观测信号与第一动作**：
  1. 立刻算清倒计时：40% 5xx 下 800 倍燃烧率，10.8 分钟击穿单次 20% 红线，54.0 分钟烧干全月预算。立即弃用常规 CI，切入带外 Break-Glass。
  2. 先锁协调器再切数据面：用独立管理域堡垒机加硬件密钥（YubiKey）离线 Kubeconfig 绕开受损 SSO，先暂停目标 ArgoCD App 的自动同步切断 `selfHeal` 回写，再直接应用本地验签的 `v4.11.9` 静态清单（或 `kubectl rollout undo`），零编译、零 PR 排队。
  3. 控住滚动并发防拉取风暴：若节点已清旧镜像，调小 `maxSurge` 分批滚动（或先将入口流量切往仍留缓存的 AZ），避免 600 节点瞬间齐拉 3,019.90 Gbit 打爆 10 Gbps 中心制品库。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「安全审计反对绕过 Git，提出『把 CI 做双活永不宕机』来替代 Break-Glass。请用算术证明即使 CI 100% 健康，重编译回滚依然不合格，并量化节点钉留旧镜像与 P2P 的代价收益。」
- **方案对照**：
  - 路线 A（CI 双活 + 重编译回滚）：即便 6 跳永不宕机，26.0 分钟仍吞掉 $`48.15\%`$ 月度预算（单次红线的 2.4 倍）；共享故障域退化至 0.80/跳时，串行可用性仅 $`0.80^6 = 26.21\%`$（73.79% 卡死），45.0 分钟直接烧掉 $`83.33\%`$ 预算。
  - 路线 B（不可变 Digest 回退 + 本地钉留 LKG + P2P）：回滚绝不重编译，只切换 `sha256` 镜像指针 [[6]](https://sre.google/sre-book/release-engineering/)。600 节点冷拉 600 MiB 合计 3,019.90 Gbit，10 Gbps 中心库纯传输需 302.0 秒（5.03 分钟），CNCF Dragonfly P2P（80 Gbps）压至 37.75 秒 [[10]](https://d7y.io/docs/)。在 100 GiB 系统盘上保持 `imageGCHighThresholdPercent=85` 并经由 containerd 固定标签（`io.cri-containerd.pinned=pinned`）或轻量驻留 DaemonSet 钉留 2 版 LKG，仅占 $`3.6\text{ GiB}`$（3.6%），拉取耗时归零，90 秒（1.5 分钟）止血仅耗 $`2.78\%`$ 预算。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「如何设计让安全审计认可、极端断网也能 100% 拉响的 Break-Glass？事后怎样杜绝『忘了恢复 ArgoCD 自动同步』导致的长期暗漂移？」
- **根治架构**：
  - 物理与身份双解耦：Break-Glass 控制台与签名后的 LKG 静态清单（锁定 Digest）托管在独立管理账号与带外网络，身份鉴权用 FIDO2 硬件密钥离线应急证书或独立云 IAM 角色，绝不复用生产主 SSO。
  - 事后审计与 TTL 自动回填闭环：激活 Break-Glass 免事前卡审批，但实时推送不可篡改 WORM 审计流与安全群告警、全程录屏；暂停 ArgoCD Auto-Sync 绑定 4 小时 TTL 租约，超时未合入回填 PR 则升级告警，CI 恢复后由机器人自动生成对齐 PR 并在合入后恢复自动同步。
  - 月度断网真机演练：每月在非核心集群主动切断 Git 与 SSO 链路，验收值班 SRE 3 分钟内通过 Break-Glass 完成回滚与状态回填，防止逃生证书过期 [[7]](https://sre.google/sre-book/emergency-response/)。

### 信封背面算术

以下公式与 `spec/calc/07.py` 中 `drill_2_break_glass_rollback()` 实跑输出逐位一致。

1. **错误预算燃烧率与倒计时**（30 天 SLO 99.95%，$`B_{\text{month}} = 21.6\text{ min}`$，$`e = 40\%`$）：

$$\text{BurnRate} = \frac{0.40}{0.0005} = 800\times, \qquad T_{\text{exhaust}} = \frac{21.6}{0.40} = 54.0\text{ min}, \qquad T_{20\%} = 10.8\text{ min}$$

2. **6 跳串行交付链退化可用性**（$`A_{\text{hop}} = 0.80`$）：

$$A_{\text{serial}} = 0.80^6 = 26.21\%, \qquad P_{\text{fail}} = 73.79\%$$

3. **三条回滚路线的月度预算消耗**：

$$\text{Budget}_{\text{CI,healthy}} = \frac{26.0 \times 0.40}{21.6} = 48.15\%, \qquad \text{Budget}_{\text{CI,stuck}} = 83.33\%, \qquad \text{Budget}_{\text{BG}} = 2.78\%$$

4. **600 节点冷拉风暴与本地钉留成本**（600 MiB/节点 = 5.0332 Gbit，中心库 10 Gbps vs P2P 80 Gbps）：

$$V_{\text{total}} = 600 \times 5.0332 = 3{,}019.90\text{ Gbit}, \qquad T_{\text{central}} = 302.0\text{ s}\;(5.03\text{ min}), \qquad T_{\text{P2P}} = 37.75\text{ s}$$

钉留 2 版 LKG（$`2 \times 1.8 = 3.6\text{ GiB}`$）仅占 100 GiB 节点盘的 $`3.60\%`$。

```text
# spec/calc/07.py --json -> drill_2 复算输出
SLO 99.95%: budget=21.6 min, @40% err burn=800x -> exhaust=54.0 min, 20% guardrail=10.8 min
6-hop serial @0.80/hop: A=26.21% (fail=73.79%)
budget consumed: CI healthy(26m)=48.15%, CI degraded(45m)=83.33%, Break-Glass cached(1.5m)=2.78%
600-node pull (600 MiB/node = 3,019.90 Gbit): central 10Gbps=302.0s (5.03m), P2P 80Gbps=37.75s
local LKG pin (2 x 1.8 GiB): 3.6 GiB = 3.6% of 100 GiB disk
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 止血顺序 | 放弃修 CI，直接操作 K8s 回退旧版。 | 识破 ArgoCD `selfHeal` 反覆写，明确先关自动同步再按 Digest 回退。 | 立刻算出 800 倍燃烧率与 10.8 分钟红线，走独立身份 Break-Glass 并限速滚动防拉取风暴。 |
| 带宽与预算算术 | 指出重编译太慢，主张复用旧镜像。 | 算出健康 CI 26 分钟耗 48.15% 预算，指出 600 节点冷拉会压垮 10 Gbps 制品库。 | 推导出 6 跳 26.21% 可用性与 3,019.90 Gbit（5.03 min vs P2P 37.75 s），用 3.6% 盘钉留 90 秒止血（2.78% 预算）。 |
| 审计与闭环 | 提出记日志、事后补 PR。 | 给出带外独立身份 + WORM 审计方案化解安全阻力。 | 落地「4h TTL 租约 + 自动回填 PR + 月度断网真机演练」完整闭环。 |

### 致命反模式

- **反模式 1：回滚流程强绑重新编译与全量 CI**。健康态即吞掉近半个月度预算，依赖源或 CI 波动时更直接瘫痪 [[6]](https://sre.google/sre-book/release-engineering/)。2012 年 Knight Capital 升级漏发后缺乏确定性不可变切换，回滚反放大故障并在 45 分钟内损失 4.4 亿美元（见 [PM-19](https://zyaochen.github.io/outage-anatomy/19-knight-capital-2012-deploy/)）。
- **反模式 2：应急通道与业务共享同一套 SSO、DNS 或骨干网**。2021 年 Meta 全球断联中，内部鉴权与运维工具依赖已撤回 BGP 的同一套骨干网，抢救通道自身被物理自锁（见 [PM-01](https://zyaochen.github.io/outage-anatomy/01-meta-2021-bgp-lockout/)）[[21]](https://engineering.fb.com/2021/10/05/networking-traffic/outage-details/)。
- **反模式 3：不暂停协调器手改集群，或暂停后无限期忘开**。前者触发人机拉锯覆写，后者累积数月暗漂移并在下次发布集中引爆。

### 回归 SRE 正传

- [PLT-05｜CI/CD 流水线可用性与自依赖破局：当发布系统挂在事故同一条船上](https://zyaochen.github.io/sre-platform/05-cicd-pipeline-resilience/) 与 [PLT-08｜应急变更通道与 Break-Glass 工程：离线回滚、静态配置逃生与事后状态回填](https://zyaochen.github.io/sre-platform/08-break-glass-emergency-delivery/)：详述独立故障域逃生通道与回填闭环。
- [PLT-06｜制品库、镜像分发与大规模拉取风暴：OCI Registry 高可用、限流熔断与 P2P 加速](https://zyaochen.github.io/sre-platform/06-artifact-registry-image-distribution/) 与 [PLT-07｜大规模 GitOps 协调运维：ArgoCD/Flux 同步瓶颈、仓库结构与防全局错配](https://zyaochen.github.io/sre-platform/07-gitops-at-scale/)：剖析 LKG 本地钉留、P2P 与 ArgoCD 安全暂停。
- [PM-01｜Meta 2021 全球断联：骨干命令、BGP 撤回与物理自锁](https://zyaochen.github.io/outage-anatomy/01-meta-2021-bgp-lockout/) 与 [PM-19｜Knight Capital 2012 45 分钟崩盘：单机漏发、休眠标志复活与回滚放大](https://zyaochen.github.io/outage-anatomy/19-knight-capital-2012-deploy/)：对照真实案例剖析自依赖锁死与回滚放大。

---

## 演练 3 · 数百 K8s 集群舰队批量升级控制面踩雷止血

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（全部数值由 `spec/calc/07.py` 实跑复算）：

- **舰队规模与截止期**：平台跨 3 个区域运维 $`N = 240`$ 个 K8s 集群（每集群均值 125 节点，全舰队 30,000 节点），需在 60 自然日（$`40`$ 个工作日）安全支持 EOL 前将全舰队从 1.28 升至 1.29（遵循版本偏差策略，禁跨次版本直跳 1.30 [[12]](https://kubernetes.io/releases/version-skew-policy/)）。
- **单集群耗时与事故触发**：控制面升级需 30 min；工作节点原地 5% 排空（并发 6 台、12 min/批）需 21 批共 252.0 min（整集群 4.70 h）。为赶进度，项目组首批同时升级 40 个集群。45 分钟后双雷齐爆：18 个集群因业务配置了 `PodDisruptionBudget` 的 `minAvailable: 100%` 或单副本配 `minAvailable: 1` [[13]](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) 而排空死锁；新版本移除历史 Beta API [[14]](https://kubernetes.io/docs/reference/using-api/deprecation-policy/) 叠加某代 CNI（占舰队 30%）兼容缺陷，导致 40 集群中的 12 个生产集群（1,500 节点，占全站算力 5.0%）CoreDNS 与 Ingress 失联，而无熔断的编排器仍在继续推下一批。

![K8s 舰队升级靠分环波次与蓝绿节点池才能同时守住安全与截止期](assets/07-platform-iac-cold-start/fig-04.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「10:45，12 个生产集群服务发现异常、18 个集群卡死排空，业务方要求立刻把 12 个集群的 API Server 原地降级回 1.28。前 5 分钟怎么止血，能不能降级？」
- **常见卡点**：答应业务方原地降级控制面是头号致命错——跨次版本升级后 etcd 已写入新版 Schema，官方不支持原地降级，硬降极易损毁控制面数据；另一误区是用 `--force --disable-eviction` 全局强驱逐所有 PDB 阻塞节点，直接打停单副本有状态服务。
- **观测信号与第一动作**：
  1. 立刻触发舰队全局冻结（Global Freeze），停掉所有待启动集群与节点波次，把半径钉死在当前 12 个受损集群。
  2. 坚决否决控制面原地降级，走「插件前向热修 + 流量逃逸」：核对 `kube-apiserver` 与 CNI/Ingress CrashLoop 日志，立即原地前向升级不兼容的 CNI/Ingress 到 1.29 兼容补丁（2–3 分钟恢复协调），同时用多集群网关把受影响在线流量切往同区健康 Cell 集群。
  3. 对 18 个 PDB 死锁集群先 Uncordon 恢复调度保容量，再导出全部 `disruptionsAllowed == 0` 的 PDB，区分多副本误配与真实单副本分别整改。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「合规要求 40 个工作日 EOL 一天不能拖。首批压到个位数并加 24–48 小时浸泡窗，单集群原地排空又要 4.7 小时，40 天怎么升完 240 个集群？请给出精确波次排期、加速方案与配额核算。」
- **方案对照**：
  - 路线 A（小步慢跑 + 原地 5% 排空）：单集群节点替换 252.0 分钟（总计 4.70 小时），任一节点卡 PDB 就拖垮整波窗口，40 天内毫无排障缓冲。
  - 路线 B（静态预扫 + 5 环指数波次 + 25% 激增蓝绿节点池）：
    1. 升级前 14 天全舰队扫描 `apiserver_requested_deprecated_apis` 指标与清零死锁 PDB，在 Ring 0 前消灭全部确定性兼容雷。
    2. 节点层改用 **25% 激增蓝绿节点池**：新建 1.29 节点池，每波拉起 32 台新节点分 4 波完成 125 台替换，Pod 先就绪再排空旧机，10 分钟/波共 40.0 分钟（省时 84.13%，单集群缩至 1.17 小时）；单区高峰 3 集群并发仅需 $`3 \times 32 = 96`$ 台瞬态激增配额。
    3. 按 AWS 分环波次原则排期 [[11]](https://aws.amazon.com/builders-library/automating-safe-hands-off-deployments/)：`Ring 0（2 集群，2 天）→ Ring 1（6 集群，3 天）→ Ring 2（24 集群，4 天）→ Ring 3（64 集群，5 天）→ Ring 4（144 集群，8 个执行日 + 1 天尾波浸泡共 9 天）` = 240 集群，合计仅需 $`23`$ 个工作日，比 40 天 EOL 硬红线留足 $`17`$ 个工作日（42.5% 缓冲期）。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「Ring 4 执行日每天升 18 个核心集群（单区 6 集群/天），如何避免把同业务双活集群放进同一波？怎样把年度升级战役变成常态后台流水线？」
- **根治架构**：
  - 拓扑互斥与画像抽样编排：编排器读取服务拓扑元数据，硬约束同一核心业务的多活集群/AZ 绝不同波升级；Ring 0 + Ring 1 按 CNI/内核/插件画像分层抽样，8 个集群即可对 15% 流行度缺陷取得 72.75% 捕获率，至 Ring 2（32 集群）达 99.45%。
  - 四维自动健康熔断器：实时校验 API 5xx、CoreDNS 延迟、Pending 率与 PDB 超时（>15 min），Ring 1 坏 >1 集群或 Ring 2 坏 >5% 即自动熔断全舰队，最坏影响钉死在 $`\le 4`$ 集群（1.67%，较 40 并发降 90%）。
  - 准入源头治理与集群级蓝绿轮转：上线 ValidatingAdmissionPolicy 禁止多副本提交 `minAvailable: 100%`；最核心 Tier-0 业务逐步演进为网关切流 + 新建目标版本集群替换旧集群，彻底绕开 etcd 原地升级风险。

### 信封背面算术

以下公式与 `spec/calc/07.py` 中 `drill_3_k8s_fleet_upgrade()` 实跑输出逐位一致。

1. **40 集群粗放并发踩雷概率与系统性爆炸半径**（$`p = 0.06`$，30% 配置画像）：

$$E[\text{broken}] = 40 \times 0.06 = 2.40, \qquad P(\ge 1\text{ fail}) = 1 - 0.94^{40} = 91.58\%$$

$$N_{\text{sys}} = 40 \times 0.30 = 12\text{ 集群}\;(1{,}500\text{ 节点，占舰队 }5.00\%)$$

2. **单集群原地排空 vs 25% 激增蓝绿节点池**（125 节点，控制面 30 min）：

$$T_{\text{inplace,nodes}} = \lceil 125 / 6 \rceil \times 12 = 21 \times 12 = 252.0\text{ min}\;(4.70\text{ h})$$

$$T_{\text{bg,nodes}} = \lceil 125 / 32 \rceil \times 10 = 4 \times 10 = 40.0\text{ min}\;(1.17\text{ h},\;-84.13\%)$$

3. **5 环波次排期、捕获概率与配额**（240 集群，EOL 40 工作日，缺陷画像占比 $`q = 0.15`$）：

$$D_{\text{total}} = 2 + 3 + 4 + 5 + 9 = 23\text{ 工作日}, \qquad D_{\text{buffer}} = 40 - 23 = 17\text{ 工作日}\;(42.50\%)$$

$$P_{\text{detect}}(R_{0..1}) = 1 - 0.85^8 = 72.75\%, \qquad P_{\text{detect}}(R_{0..2}) = 1 - 0.85^{32} = 99.45\%$$

$$\text{MaxBlast}_{\text{R1}} = \frac{4}{240} = 1.67\%\;(-90.00\%), \qquad Q_{\text{surge,region}} = 3 \times 32 = 96\text{ 节点}$$

```text
# spec/calc/07.py --json -> drill_3 复算输出
naive(40 parallel): E[broken]=2.4, P(>=1)=91.58%, systemic(30%)=12 clusters (1,500 nodes, 5.0%)
per-cluster nodes: in-place=21 batches (252.0m, 4.70h) vs blue-green 25% surge=4 waves (40.0m, 1.17h, -84.13%)
5-ring schedule(2+6+24+64+144=240): 23 workdays, 17 workdays buffer (42.5% of 40-day EOL)
bug(q=15%) detection: R0+R1(8)=72.75%, R0..R2(32)=99.45%; R1 halt <=4 clusters (1.67%, -90.0%)
regional peak surge quota (3 concurrent clusters): 96 nodes
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 止血决策 | 立即停掉后续批次，不全局强删 PDB 阻塞节点。 | 拒绝原地降级防损坏 etcd，前向热修 CNI/Ingress 并多集群切流隔离。 | 分流处置误配 PDB 与真实单副本，零数据损毁止血。 |
| 排期与算术 | 主张先升测试再分批升生产。 | 算出 40 并发 91.58% 出错率，用蓝绿节点池把节点耗时从 252 分钟压至 40 分钟。 | 推导出 5 环 23 天排期（留 17 天缓冲）、Ring 0–2 99.45% 捕获率与单区 96 节点配额。 |
| 舰队护栏 | 升级前人工通知查 API 与 PDB。 | 接入 `deprecated_apis` 自动扫描与波次自动熔断。 | 落地「同业务跨波互斥 + 画像抽样 + 准入禁死锁 PDB + Tier-0 蓝绿集群轮转」。 |

### 致命反模式

- **反模式 1：强行对已升级控制面执行跨次版本原地降级**。etcd 写入新版 Schema 后原地降级极易引发控制面崩溃 [[12]](https://kubernetes.io/releases/version-skew-policy/)，必须靠前置扫描与 Ring 0/1 浸泡拦雷。
- **反模式 2：按字母序切波次把同业务多活集群放进同一批**。一旦踩中插件兼容性缺陷，互为冗余的多个 Cell 同时丧失协调能力。
- **反模式 3：拖到 EOL 临期突击大并发升级且不设自动熔断**。OpenAI 2024 集群瘫痪同样警示了控制面批量变更缺少灰度熔断时，CoreDNS 与控制面会在数分钟内连环失联（见 [PM-21](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/)）。

### 回归 SRE 正传

- [PLT-09｜多集群舰队架构与规模拐点：单大集群上限、Cell 化拆分与跨集群流量治理](https://zyaochen.github.io/sre-platform/09-multi-cluster-fleet-architecture/) 与 [PLT-10｜Kubernetes 舰队升级与 API 弃用治理：原地升级 vs 蓝绿重建、节点滚动排空与 PDB 死锁](https://zyaochen.github.io/sre-platform/10-k8s-fleet-upgrades-lifecycle/)：全面展开舰队波次、蓝绿节点池与 API 弃用治理。
- [SRE-18｜Kubernetes 时代的 SRE：控制循环、声明式与工作负载生命周期](https://zyaochen.github.io/sre-runbook/18-kubernetes-sre/) 与 [CTL-12｜协调循环与自动化爆炸半径：选主、reconcile 风暴、级联驱逐与速率护栏](https://zyaochen.github.io/sre-control/12-reconcile-automation-blast-radius/)：深入舰队编排速率护栏与自动熔断。
- [PM-21｜OpenAI 2024 集群瘫痪：遥测配置压垮 K8s 控制面与集群 DNS 失联](https://zyaochen.github.io/outage-anatomy/21-openai-2024-k8s-telemetry/)：复盘大规模集群控制面与 DNS 失联的放大链。

---

## 演练 4 · 大促期间云厂商 Spot 集体回收与区域配额枯竭

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（全部数值由 `spec/calc/07.py` 实跑复算）：

- **算力与成本基线**：主力云区域运行 $`N_{\text{total}} = 2{,}000`$ 台 32 vCPU 节点（在用 $`64{,}000\text{ vCPU}`$），大促晚高峰目标利用率 $`u_0 = 70\%`$（安全线 80%）。流量中 50% 为零容错 P0 核心交易，50% 为可降级 P1/P2 推荐重排。团队为追求 55% 降本 KPI，将 80% 算力（1,600 台）集中押注单一低价 Spot 族 `c7.8xlarge`（0.41 美元/h，按需 1.36 美元/h，1 年期 Savings Plan 0.92 美元/h），仅留 20%（400 台）按需，使小时名义成本从 2,720 美元/h 压至 1,200 美元/h（降 55.88%）。账号在该区域 vCPU 配额上限仅 $`70{,}000\text{ vCPU}`$（余量 6,000 vCPU） [[17]](https://docs.aws.amazon.com/servicequotas/latest/userguide/intro.html)。
- **突发回收与配额锁死**：20:00 开闸后多租户并发扩容，云商 `c7` 物理池见底，6 分钟内对 65% 的 `c7.8xlarge` Spot 节点发出 2 分钟回收通知（瞬丢 1,040 台）。Autoscaler 试图回落开按需 `c7.8xlarge`，同时撞上 `InsufficientInstanceCapacity`（库存枯竭）与旧 Spot 排空未销毁占着配额触发的 `VcpuLimitExceeded`。

![五成预留保底叠六池分散把 Spot 回收损失从 52% 压到 9.6%](assets/07-platform-iac-cold-start/fig-05.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「20:02，1,040 台 `c7.8xlarge` 即将在 6 分钟内被收回，仅剩 960 台，日志刷屏 ICE 和 `VcpuLimitExceeded`。业务方催着全切按需 `c7.8xlarge`。前 5 分钟先砍哪一刀，为什么死磕同族按需会锁死局面？」
- **常见卡点**：把 Spot 集体回收误当成单纯涨价、盲目重试同族按需（物理机架已空，同样报 ICE [[15]](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-best-practices.html)）；忽视旧 Spot 在 2 分钟排空期继续占着 64,000 vCPU 配额，狂调扩容 API 只会耗尽云端限流配额并阻塞其他有库存机型的拉起。
- **观测信号与第一动作**：
  1. 先做硬缺口算术并立刻降级 P2：幸存 960 台即使压到 100% 也只等效 1,371.43 台基线节点，存在 628.57 台（31.43% 峰值）刚性缺口。不等补机，立即在网关与推荐层降级 35% P2 重排与异步特征，先把 P0 结算主链路死保在 400 台按需与幸存节点上。
  2. 立即切多族替代矩阵：在 Karpenter / ASG 放开 `c6i`、`m7i`、`m6i`、`r7i`、`c7a` 跨代跨族池并启用 `price-capacity-optimized` [[15]](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-best-practices.html)，停掉对 `c7.8xlarge` 的无效死循环重试。
  3. 疏通配额卡点：对已摘流且确认被杀的无状态 Spot 节点缩短终止等待加速释放 vCPU 配额，并行提交紧急提额或溢流无状态层至热备邻区。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「CFO 要求继续保持 45%–50% 云折扣，绝不退回全按需（2,720 美元/h）；CTO 要求再遇单族 65% 回收时峰值零 503 且利用率不超 80%。请给出满足双签的算力分层配比与成本核算。」
- **方案对照**：
  - 路线 A（20% 按需 + 80% 单族 Spot）：1,200 美元/h（省 55.88%），单族 65% 回收丢 52.0% 算力与 31.43% 峰值，70,000 配额下每波补 187 台需 24.0 分钟。
  - 路线 B（50% ODCR/SP 保底 + 50% 六池 Spot）：P0 核心层 1,000 台用跨 3 AZ ODCR 锁物理库存 [[16]](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-capacity-reservations.html) 并叠 1 年 SP（0.92 美元/h）；P1/P2 弹性层 1,000 台拆至 6 个跨族跨代 Spot 池（~167 台/池，0.45 美元/h，`price-capacity-optimized`）。1 个热池遭 65% 回收（丢 109 台）叠加 5 池 10% 流失（丢 83 台）仅丢 $`192`$ 台（9.60%），幸存 1,808 台利用率 $`77.43\% < 80\%`$ 零 503。SP 方案仅 1,370 美元/h（较全按需省 49.63%，仅贵脆弱版 14.17%）；4h 峰值纯按需 ODCR（1,810 美元/h，省 33.46%）差额仅 2,440 美元。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「大促前 14–30 天的容量评审里，怎样靠自动化确保配额、物理库存、调度隔离与 2 分钟中断排空不会临阵失灵？」
- **根治架构**：
  - 激增配额红线自动巡检：把 Service Quotas 水位接入监控 [[17]](https://docs.aws.amazon.com/servicequotas/latest/userguide/intro.html)，强制 $`Q_{\text{vcpu}} \ge 1.35 \cdot N_{\text{peak}} \cdot v`$，本场景提前 14 天拉至 $`86{,}400\text{ vCPU}`$（预留 22,400 vCPU = 700 台瞬态补机空间），并分族校验 6 个替代池配额。
  - 中断预警提前编排：全节点部署 Node Termination Handler 监听 Rebalance Recommendation 与 2 分钟中断事件，提前异步预拉替代机与平稳排空。
  - 分级硬隔离与混沌演练：用 `PriorityClass` + `Taint/Toleration` 禁止 P0 调度进 Spot；每季度在压测环境注入「单族 65% 回收 + ICE」验证溢出速率与网关降级闭环。

### 信封背面算术

以下公式与 `spec/calc/07.py` 中 `drill_4_spot_reclamation_quota()` 实跑输出逐位一致。

1. **脆弱单族 80% Spot 成本与 65% 回收硬缺口**（2,000 台 32 核 = 64,000 vCPU，$`u_0 = 0.70`$）：

$$C_{100\%\text{OD}} = 2{,}720.0\text{ 美元/h}, \qquad C_{\text{fragile}} = 400 \times 1.36 + 1{,}600 \times 0.41 = 1{,}200.0\text{ 美元/h}\;(-55.88\%)$$

$$N_{\text{lost,fragile}} = 1{,}600 \times 0.65 = 1{,}040\text{ 台}\;(52.00\%), \qquad N_{\text{equiv,max}} = \frac{960}{0.70} = 1{,}371.43\text{ 台}$$

$$\text{Deficit} = \frac{2{,}000 - 1{,}371.43}{2{,}000} = 31.43\%\;(628.57\text{ 台})$$

2. **区域 vCPU 配额排空重叠瓶颈**（配额 70,000 vCPU，单波 4 min）：

$$N_{\text{wave}} = \left\lfloor \frac{70{,}000 - 64{,}000}{32} \right\rfloor = 187\text{ 台/波}, \qquad T_{\text{replace}} = \left\lceil \frac{1{,}040}{187} \right\rceil \times 4 = 24.0\text{ min}$$

3. **50% 保底 + 6 池分散抗毁与双路线成本**（1 热池 167 台丢 65%，5 池 833 台丢 10%）：

$$N_{\text{lost,res}} = \text{round}(167 \times 0.65 + 833 \times 0.10) = 192\text{ 台}\;(9.60\%), \qquad u_{\text{surv,res}} = 0.70 \times \frac{2{,}000}{1{,}808} = 77.43\%$$

$$C_{\text{res,SP}} = 1{,}000 \times 0.92 + 1{,}000 \times 0.45 = 1{,}370.0\text{ 美元/h}\;(-49.63\%\text{ vs 全按需，}+14.17\%\text{ vs 脆弱版})$$

$$C_{\text{res,ODCR}} = 1{,}810.0\text{ 美元/h}\;(\text{4h 差额 }2{,}440\text{ 美元}), \qquad Q_{\text{vcpu,req}} = 64{,}000 \times 1.35 = 86{,}400\text{ vCPU}$$

```text
# spec/calc/07.py --json -> drill_4 复算输出
100% OD: $2,720/h | fragile(20%OD+80%Spot): $1,200/h (-55.88%)
65% single-family shock: lost=1,040 (52.0%), surv=960 -> equiv_max=1,371.43, hard drop=31.43% (628.57 nodes)
quota trap(70k vCPU): free=6,000 vCPU (187 nodes/wave) -> 6 waves = 24.0 min
resilient(50% base + 6-pool Spot): lost=192 (9.6%), surv=1,808, util=77.43% (<80% safe)
cost: SP+6pool=$1,370/h (-49.63% vs OD, +14.17% vs fragile); ODCR+6pool=$1,810/h (4h delta=$2,440)
quota target(1.35x surge): 86,400 vCPU (+22,400 headroom)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 瞬态止血 | 立刻降级非核心，换其他机型补算力。 | 识破同族 ICE 与排空占配额死锁，切多族矩阵并加速释放旧机配额。 | 现场算出 31.43% 硬缺口与 24 分钟补机墙，精准砍 35% P2 锁死 P0 不崩。 |
| 经济与抗毁权衡 | 提高按需比例、分散多个 Spot 机型。 | 算出 50% 保底 + 6 池 Spot 把损失压至 9.6%、利用率 77.43% 安全过关。 | 用 SP -49.63%（仅贵 14.17%）与 4h ODCR 2,440 美元保险费打通财务与技术双签。 |
| 长效治理 | 大促前提前申请扩配额。 | 给出 1.35x 配额公式（86,400 vCPU）与中断预排空编排。 | 建立「配额持续告警 + P0/P2 调度硬隔离 + 季度 Spot/ICE 混沌演练」体系。 |

### 致命反模式

- **反模式 1：全量 Spot 押注当前最便宜的单一实例族**。高竞争热门池在促销期强相关回收，55.88% 折扣会在 6 分钟内化作 52% 算力蒸发 [[15]](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-best-practices.html)。
- **反模式 2：区域 vCPU 配额紧贴峰值在用算力**。旧机排空未销毁前的重叠期直接触发 `VcpuLimitExceeded` 把补机拖成 24 分钟串行队列 [[17]](https://docs.aws.amazon.com/servicequotas/latest/userguide/intro.html)。2021 年 Slack 复工瘫痪即呈现了节点替换供给滞后引发的亚稳态过载（见 [PM-13](https://zyaochen.github.io/outage-anatomy/13-slack-2021-tgw-metastable/)）。
- **反模式 3：混淆 Savings Plan/RI 与物理容量预留（ODCR）**。前者只是计费折扣，不锁物理机架；大促期要防 ICE 必须配合 ODCR [[16]](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-capacity-reservations.html)。

### 回归 SRE 正传

- [PLT-15｜云厂商配额、API 限流与弹性枯竭：库存不足、实例族替代矩阵与预留容量策略](https://zyaochen.github.io/sre-platform/15-cloud-quotas-capacity-exhaustion/) 与 [PLT-16｜云平台 FinOps 与可靠性成本权衡：跨 AZ 流量费、预留承诺优化与单位业务成本](https://zyaochen.github.io/sre-platform/16-cloud-finops-unit-economics/)：拆解 ODCR 与 SP 边界及多池抗毁定价。
- [PLT-13｜容量建模与需求预测：业务指标映射、季节性高峰、提前期安全库存与瓶颈木桶](https://zyaochen.github.io/sre-platform/13-capacity-modeling-demand-forecast/) 与 [SRE-22｜云也会坏：公有云事故、多区域与多云的取舍、FinOps](https://zyaochen.github.io/sre-runbook/22-cloud-also-fails/)：落地大促前 30 天配额与库存核验清单。
- [PM-13｜Slack 2021 复工瘫痪：TGW 丢包、反向缩容与资源供给亚稳态](https://zyaochen.github.io/outage-anatomy/13-slack-2021-tgw-metastable/)：对照真实案例剖析供给滞后与弹性失灵。

---

## 演练 5 · 区域全灭后的零依赖冷启动编排

### 场景与约束简报

以下为本次桌面推演的场景与示意参数（全部数值由 `spec/calc/07.py` 实跑复算）：

- **灾难与 RTO 契约**：Region-A（3 AZ，2,400 台计算节点、8 TiB 核心交易库及完整平台控制面）因区域电网与环网双重中断彻底归零。电力恢复后必须在 **90 分钟 RTO** 内从冷金属完成核心链路自举恢复服务。
- **隐蔽四角循环死锁**：系统热态运行 3 年正常，断电冷启时暴露出四个入度全大于零的死环：`K8s 控制面` 依赖 `内部 DNS` 解析 etcd/KMS；`内部 DNS` 跑在 `K8s` 上并读 `配置中心`；`配置中心` 与 `中心制品库` 强校验 `Vault/PKI` 证书与 `IAM/OIDC` 令牌；`Vault / IAM` 又跑在 `K8s` 上，启动需从 `中心制品库` 拉镜像（反向依赖 IAM）并用 `KMS` 解封主密钥。
- **冷启物理瓶颈**：核心库 8 TiB，对象存储单流拉取落盘速率 $`400\text{ MiB/s}`$，另需 5.0 min WAL 回放；MQ 与缓存冷启并行耗时 12.0 min。计算侧 2,400 台节点若齐启，每台 15 个 Informer 瞬间轰出 36,000 次并发 LIST（远超 API Server `max-requests-inflight = 400` [[19]](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)），并同时向 20 Gbps 制品库拉取 500 MiB/节点（4.1943 Gbit）压缩包。

![区域冷启动靠 Tier 0 破环与十六分片并行恢复守住 90 分钟 RTO](assets/07-platform-iac-cold-start/fig-06.svg)

### 三轮递进追问

#### 第一轮（0–5 min · 止血与定界）

- **主持人追问**：「来电 5 分钟，K8s/DNS/Vault/Registry 四组互相卡死，2,400 台通电宿主机疯狂重试连 API 和制品库。前 5 分钟先砍哪条环，如何拉起入度为零的自举起点？」
- **常见卡点**：试图在死锁组件间临时关 TLS 或手工拷证书混拉，既毁安全基线又被 2,400 节点惊群打死；迷信热态好用的系统冷启能「最终收敛」，忽略热态只是靠内存缓存着旧 DNS、证书与镜像掩盖了环路 [[18]](https://aws.amazon.com/builders-library/avoiding-fallback-in-distributed-systems/)。
- **观测信号与第一动作**：
  1. 先锁死非种子节点入群通道（网络/准入层只放行 5% 种子节点 120 台与 Tier 0 主机），拦住 36,000 次 LIST 与 10,066.33 Gbit 拉取风暴。
  2. 启动入度为零的 **Tier 0 物理自举底座**（不依赖任何 K8s/外部 DNS/OIDC/中心制品库，核心镜像全部预先烘焙在宿主机 Golden Image，0 秒网络拉取）：静态 IP + `/etc/hosts` 与本地静态种子 CoreDNS（3.0 min）→ 硬件 HSM / Shamir 分片离线解封与静态根 CA / 种子 Vault（6.0 min）→ 裸金属 3 节点 etcd 多数派从不可变快照恢复（8.0 min）。Tier 0 合计 17.0 分钟破环。

#### 第二轮（5–20 min · 定量取舍）

- **主持人加压**：「Tier 0（17.0 min）加 Tier 1 控制面（K8s CP 6 min + 种子 CNI/DNS 5 min + 生产 Vault HA/IAM 只读缓存 7 min = 18.0 min）已耗 35.0 分钟，距 90 分钟只剩 55 分钟。8 TiB 库单流 400 MiB/s 光拷贝就要 349.53 分钟（加 WAL 近 6 小时），你怎么把整区冷启硬压进 90 分钟并挡住 2,400 节点惊群？」
- **方案对照**：
  - 路线 A（单库单流 + 2,400 节点齐启）：8 TiB 串行 354.53 分钟，整区关键路径 406.82 分钟（超标 4.52x）；36,000 并发 LIST 超 API 限额 90 倍引发 429 活锁。
  - 路线 B（Tier 2 十六分片并行 + Tier 3 六波 P2P）：8 TiB 拆 16 个独立物理分片（512.0 GiB/片），16 路并行 400 MiB/s（聚合 6,400 MiB/s = 6.25 GiB/s）拷贝 21.85 分钟加 5.0 分钟 WAL 共 $`26.85\text{ min}`$（MQ/缓存 12.0 分钟并行 off-path）。Tier 3 开启 APF 保护控制面 [[19]](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)，2,400 节点分 6 波（400 台/波）入群：第 1 波经 20 Gbps 拉 1,677.72 Gbit 用 83.89 秒，第 2–6 波经 100 Gbps P2P 合计 83.89 秒，叠 270 秒就绪缓冲共 $`7.30\text{ min}`$，再经 10.0 分钟渐进放量预热缓存（Tier 3 共 17.30 min）。端到端 $`17.0 + 18.0 + 26.85 + 17.30 \approx 79.14\text{ min}`$（未舍入精算），留 10.86 分钟（12.06%）裕度。

#### 第三轮（长期 · 架构根治）

- **主持人追问**：「架构图里的 DAG 往往半年就因业务顺手加一行 OIDC 认证而重新成环。怎样靠物理护栏让 Tier 0 永远零依赖，且 79.14 分钟不是纸上谈兵？」
- **根治架构**：
  - 防火墙级单向依赖锁死：给全平台服务标注 `tier: 0..3`，在安全组与 NetworkPolicy 物理封死 Tier 0 主机访问 Tier 1/2/3 的出向端口，谁偷偷加了反向依赖在测试环境第一秒即报错阻断。
  - Golden Image 月度预烘焙：Tier 0/1 全部静态 Pod 清单、二进制与镜像随月度 OS 镜像离线烘焙，并同步至区域内无鉴权只读引导机。
  - 季度空白隔离区真机冷启动演练：每季度在空白隔离 VPC 从裸金属与快照实跑 `Tier 0 → Tier 3` 编排脚本，实测各段耗时与关键路径裕度，超时退化作为 P1 阻塞发布 [[20]](https://aws.amazon.com/message/41926/)。

### 信封背面算术

以下公式与 `spec/calc/07.py` 中 `drill_5_zero_dep_cold_start()` 实跑输出逐位一致。

1. **Tier 0 与 Tier 1 关键路径**：

$$T_0 = 3.0 + 6.0 + 8.0 = 17.0\text{ min}, \qquad T_1 = 6.0 + 5.0 + 7.0 = 18.0\text{ min}$$

2. **Tier 2 串行墙 vs 16 分片并行恢复**（8 TiB，400 MiB/s，5.0 min WAL；MQ/缓存 12.0 min 并行）：

$$T_{2,\text{serial}} = \frac{8 \times 1{,}024^2}{400 \times 60} + 5.0 = 354.53\text{ min}, \qquad T_{2,\text{parallel}} = \frac{512 \times 1{,}024}{400 \times 60} + 5.0 = 26.85\text{ min}$$

3. **Tier 3 惊群量化与 6 波次 P2P 放量**（2,400 节点，15 Informer/台，限额 400；500 MiB = 4.1943 Gbit）：

$$R_{\text{LIST}} = 36{,}000\;(\text{过载 }90.0\times), \qquad V_{\text{all}} = 10{,}066.33\text{ Gbit}\;(\text{20 Gbps 理想下界 }8.39\text{ min})$$

$$T_{3,\text{join}} = \frac{83.89 + 83.89 + 270.0}{60} = 7.30\text{ min}, \qquad T_3 = 7.30 + 10.0 = 17.30\text{ min}$$

4. **全区冷启动关键路径对比（目标 RTO = 90.0 min）**：

$$\text{RTO}_{\text{parallel}} = 17.0 + 18.0 + 26.85 + 17.30 \approx 79.14\text{ min}\;(\text{未舍入精算，裕度 }10.86\text{ min} = 12.06\%)$$

$$\text{RTO}_{\text{serial}} = 17.0 + 18.0 + 354.53 + 17.30 \approx 406.82\text{ min}\;(4.52\times\text{ 超标})$$

```text
# spec/calc/07.py --json -> drill_5 复算输出
Tier 0=17.0m, Tier 1=18.0m
Tier 2 DB(8 TiB @400 MiB/s + 5m WAL): serial=354.53m vs 16-shard parallel(512 GiB/shard)=26.85m (MQ/Cache 12.0m parallel)
Tier 3 unpaced: 36,000 LIST (90.0x over 400 limit), 10,066.33 Gbit pull (8.39m ideal)
Tier 3 paced(6 waves x 400 + 100Gbps P2P): join=7.30m + ramp=10.0m = 17.30m
DAG total: parallel=79.14m (slack 10.86m = 12.06% under 90m RTO) vs serial=406.82m (4.52x overrun)
```

### 三档评估标尺

| 评估维度 | 及格（Pass） | 优秀（Strong） | 架构师（Staff） |
|---|---|---|---|
| 循环破环 | 识出四角死锁，提出把核心基础设施搬出 K8s 独立启动。 | 给出静态 IP + 离线 HSM/根 CA + 预烘焙镜像的 Tier 0 底座，先锁节点再逐层起。 | 画出严格四层 DAG 并以安全组/网络策略在运行期物理封死 Tier 0 访问高层的反向端口。 |
| 关键路径算术 | 指出 8 TiB 恢复太慢且 2,400 节点齐启压垮 API。 | 算出单流 354.53 分钟击穿 RTO，用 16 分片并行压至 26.85 分钟并识别并行非关键路径。 | 算清 36,000 LIST 90 倍过载与 6 波 P2P 7.30 分钟入群，收口 79.14 分钟关键路径（12.06% 裕度）。 |
| 常态验证 | 建议定期评审冷启动 SOP 文档。 | 每月离线烘焙镜像并配 APF 防护控制面冷启。 | 落地季度空白隔离 VPC 真机冷启演练，将实测关键路径耗时接入平台发布门禁。 |

### 致命反模式

- **反模式 1：以热态正常推定冷启动也能自然拉起**。热态缓存掩盖了底层依赖环；2017 年 AWS S3 大中断中，大规模索引子系统冷重启耗时远超热态乐观预期，且状态页自身依赖受损区域一并失灵（见 [PM-06](https://zyaochen.github.io/outage-anatomy/06-aws-s3-2017-typo-restart/)）[[20]](https://aws.amazon.com/message/41926/)。
- **反模式 2：来电后一次性放开全量计算节点注册与外部流量**。36,000 并发 LIST 与 10 Tbit 拉取风暴会二次击穿控制面，全冷缓存接 100% 流量立刻引发数据库雪崩。
- **反模式 3：把单库恢复带宽墙留到灾难现场临时解决**。8 TiB 单流 354.53 分钟受限于物理吞吐，必须在架构设计期即锁死 16 分片并行恢复能力。

### 回归 SRE 正传

- [PLT-20｜区域级冷启动与零依赖 Bootstrap：Tier-0 依赖破环、启动顺序编排与从零恢复演练](https://zyaochen.github.io/sre-platform/20-regional-cold-start-bootstrap/) 与 [PLT-18｜隐蔽依赖发现与控制面隔离：静态稳定性、强弱依赖降级与隐性单点审计](https://zyaochen.github.io/sre-platform/18-dependency-mapping-hidden-couplings/)：深入 Tier 0 零依赖底座与空白区冷启演练。
- [CTL-11｜Kubernetes 控制面过载：Informer 重新 List 风暴、API 优先级与公平性、工作队列限速](https://zyaochen.github.io/sre-control/11-k8s-control-plane-overload/) 与 [SEC-05｜硬件安全模块与信封加密：HSM/KMS 密钥分层、DEK/KEK 轮换算术、解密限流与冷启动自锁防护](https://zyaochen.github.io/sre-security/05-kms-hsm-envelope/)：掌握 APF 防 List 风暴与 KMS/HSM 冷启解封防自锁。
- [PM-06｜AWS S3 2017 区域中断：运维笔误、超长冷重启与状态页自依赖](https://zyaochen.github.io/outage-anatomy/06-aws-s3-2017-typo-restart/) 与 [PM-09｜AWS us-east-1 2025 DNS 竞态：DynamoDB 空解析与 EC2 控制面雪崩](https://zyaochen.github.io/outage-anatomy/09-aws-useast1-2025-dynamodb-dns/)：复盘冷重启时间墙与底层 DNS/控制面循环依赖。

---

## 参考文献

[1] HashiCorp Documentation, *Terraform State*, [链接](https://developer.hashicorp.com/terraform/language/state)
[2] HashiCorp Documentation, *The lifecycle Meta-Argument*, [链接](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle)
[3] HashiCorp Documentation, *Terraform Module Refactoring (`moved` and `import`)*, [链接](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring)
[4] Open Policy Agent (OPA), *Using OPA with Terraform*, [链接](https://www.openpolicyagent.org/docs/latest/terraform/)
[5] Google Cloud Blog, *Details of Google Cloud VMware Engine (GCVE) Incident* (2024), [链接](https://cloud.google.com/blog/products/infrastructure/details-of-google-cloud-gcve-incident)
[6] Google SRE Book, *Chapter 8: Release Engineering*, [链接](https://sre.google/sre-book/release-engineering/)
[7] Google SRE Book, *Chapter 15: Emergency Response*, [链接](https://sre.google/sre-book/emergency-response/)
[8] Argo CD Documentation, *Automated Sync Policy and Self-Heal*, [链接](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
[9] Kubernetes Documentation, *Garbage Collection (kubelet Image GC)*, [链接](https://kubernetes.io/docs/concepts/architecture/garbage-collection/)
[10] CNCF Dragonfly Documentation, *P2P-based Image and File Distribution System*, [链接](https://d7y.io/docs/)
[11] AWS Builders' Library, *Automating safe, hands-off deployments*, [链接](https://aws.amazon.com/builders-library/automating-safe-hands-off-deployments/)
[12] Kubernetes Documentation, *Version Skew Policy*, [链接](https://kubernetes.io/releases/version-skew-policy/)
[13] Kubernetes Documentation, *Pod Disruptions and PodDisruptionBudget*, [链接](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
[14] Kubernetes Documentation, *Kubernetes Deprecation Policy*, [链接](https://kubernetes.io/docs/reference/using-api/deprecation-policy/)
[15] AWS EC2 Documentation, *Best practices for EC2 Spot Instances*, [链接](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-best-practices.html)
[16] AWS EC2 Documentation, *On-Demand Capacity Reservations*, [链接](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-capacity-reservations.html)
[17] AWS Documentation, *What is Service Quotas?*, [链接](https://docs.aws.amazon.com/servicequotas/latest/userguide/intro.html)
[18] AWS Builders' Library, *Avoiding fallback in distributed systems*, [链接](https://aws.amazon.com/builders-library/avoiding-fallback-in-distributed-systems/)
[19] Kubernetes Documentation, *API Priority and Fairness*, [链接](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)
[20] Amazon Web Services, *Summary of the Amazon S3 Service Disruption in the Northern Virginia (US-EAST-1) Region* (2017), [链接](https://aws.amazon.com/message/41926/)
[21] Meta Engineering, *More details about the October 4 outage* (2021), [链接](https://engineering.fb.com/2021/10/05/networking-traffic/outage-details/)

---

上一篇：[DRILL-06](./06-runtime-kernel-colocation.md) · [目录](./README.md) · 下一篇：[DRILL-08](./08-security-lockout-obs-blind.md)
