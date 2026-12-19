# SRE 架构评审与故障推演

- 在线阅读：<https://zyaochen.github.io/sre-review-drills/>
- 目录入口：[`book/README.md`](./book/README.md)（`DRILL-00`）
- 交互游乐场：<https://zyaochen.github.io/sre-review-drills/playground/>，30 道精选推演题卡片（24 道章节精选 + 6 道跨域宽量），每题带场景简报、R2 快速量级估算（数字取自 calc/01–10）、三档 Pass/Strong/Staff 评分标尺可翻开、命中致命反模式；另有 10 类致命反模式卡池与 11 章全景剧场；零后端纯浏览器运行

一本面向架构评审、高级别技术面试与团队故障桌面演练的开放推演题库与考官标尺。全书收录覆盖 12 层基础设施的 **10 篇 50 道生产级推演题** 与 **1 篇全景能力矩阵与评分校准总索引**（`DRILL-01` 至 `DRILL-11`，另加总览 `DRILL-00`，合计约 **41.1 万字**），配套 **66 张** 零第三方依赖生成的 Excalidraw 手绘风矢量图、**10 份** 纯 Python 标准库定量复算脚本（`calc/01.py`–`calc/10.py`）、**219 条次** 权威技术文献引用、**150 条** 单题致命反模式，以及覆盖 12 本 SRE 正传 145 个唯一章节的 **195 条题级回链**。

## 这本书做什么、不做什么

- **做什么**：
  - 按「场景与约束简报 → 三轮递进追问 → 信封背面算术 → 三档评估标尺（Pass / Strong / Staff）→ 致命反模式 → 回归 SRE 正传」六段式结构，训练在残缺拓扑、相互冲突的 SLO 与有限预算下的 5 分钟止血定界、15 分钟定量算术与长期架构取舍能力。
  - 在索引卷 [DRILL-11](./book/11-rubric-calibration-index.md) 收束 50 题 × 12 书能力矩阵、60 分钟五段式主持剧本、四维度跨领域评分校准表，以及 10 类高频致命反模式与评审必杀追问卡。
- **不做什么**：
  - 不重复堆砌冗长的值班排障命令、监控规则模板或内核参数清单；落地细节通过 195 条题级回链直达十二卷 SRE 正传对应章节。
  - 不逐分钟复原真实公开事故时间线，也不展开分布式协议的形式化证明；这两类主题分别归在编外姊妹卷 [世界级生产事故解剖录](https://zyaochen.github.io/outage-anatomy/) 与 [分布式算法演进录](https://zyaochen.github.io/distributed-algorithms/)。

## 全书 11 篇 50 题目录总表

| 阶段 | 篇号 | 标题 | 题数 | 复算脚本 |
|---|---|---|---:|---|
| 总览 | DRILL-00 | [SRE 架构评审与故障推演：地图、篇目与阅读路径](./book/README.md) | — | — |
| 全局容灾与边界 | DRILL-01 | [多活切流、单元化路由与灰故障五题推演](./book/01-multi-region-cell-failover.md) | 5 | `calc/01.py` |
| 全局容灾与边界 | DRILL-02 | [全球边缘、多 CDN 逃逸与弱网重试五题推演](./book/02-global-edge-cdn-mobile.md) | 5 | `calc/02.py` |
| 数据面与有状态 | DRILL-03 | [数据库高可用、在线迁移与冷备 RTO 五题推演](./book/03-database-ha-online-migration.md) | 5 | `calc/03.py` |
| 数据面与有状态 | DRILL-04 | [缓存击穿、消息队列重平衡与流处理反压五题推演](./book/04-cache-mq-streaming-overload.md) | 5 | `calc/04.py` |
| 控制回路与运行时 | DRILL-05 | [重试亚稳态、HPA 振荡与熔断器五题推演](./book/05-metastable-control-loops.md) | 5 | `calc/05.py` |
| 控制回路与运行时 | DRILL-06 | [语言运行时、内核混部与优雅下线五题推演](./book/06-runtime-kernel-colocation.md) | 5 | `calc/06.py` |
| 平台安全与观测 | DRILL-07 | [IaC 爆炸半径、多集群升级与零依赖冷启动五题推演](./book/07-platform-iac-cold-start.md) | 5 | `calc/07.py` |
| 平台安全与观测 | DRILL-08 | [证书轮换自锁、洁净室恢复与观测失明五题推演](./book/08-security-lockout-obs-blind.md) | 5 | `calc/08.py` |
| 物理设施与 AI | DRILL-09 | [供电倒计时、热失控降频与物理共因五题推演](./book/09-facility-power-thermal-faults.md) | 5 | `calc/09.py` |
| 物理设施与 AI | DRILL-10 | [万卡训练 ETTR、推理显存与 Ops Agent 熔断五题推演](./book/10-ai-training-inference-agents.md) | 5 | `calc/10.py` |
| 索引与评分标尺 | DRILL-11 | [50 题 12 书能力矩阵、60 分钟推演主持手册与评分校准表](./book/11-rubric-calibration-index.md) | 50 汇总 | — |

## 复算与本地校验

仓库内所有校验脚本、手绘引擎与定量算术脚本均只依赖 Python 3 标准库，无需安装第三方包即可运行。

```bash
# 1. 运行跨题通用算术汇总 CLI（支持 --json）
python3 tools/arith.py --all

# 2. 运行任意一篇的 5 题独立定量复算脚本（支持 --json 输出）
python3 calc/01.py
python3 calc/05.py
python3 calc/10.py

# 3. 批量自检全部 10 份复算脚本
for f in calc/[0-9][0-9].py; do python3 "$f" >/dev/null || exit 1; done

# 4. 校验全部 66 张手绘 SVG 与 figures/*.json 字节一致且无几何碰撞
python3 tools/sketch_svg.py --check

# 5. 运行全书结构、引用 1:1 对账、图题与文风门禁
python3 tools/check_book.py --all

# 6. 运行工具与站点钩子单元测试
python3 -m unittest discover -s tools
python3 -m unittest discover -s docs-site

# 7. 本地预览在线阅读版
pip install -r docs-site/requirements.txt
mkdocs serve
```

## SRE 正传十二书与编外体系

本仓与《世界级生产事故解剖录》《分布式算法演进录》共同构成十二卷 SRE 正传之外的编外深度阅读体系：

- **SRE 正传十二书**：
  [SRE-RunBook](https://zyaochen.github.io/sre-runbook/) ·
  [SRE-Network](https://zyaochen.github.io/sre-network/) ·
  [SRE-System](https://zyaochen.github.io/sre-system/) ·
  [SRE-Data](https://zyaochen.github.io/sre-data/) ·
  [SRE-Security](https://zyaochen.github.io/sre-security/) ·
  [SRE-Observability](https://zyaochen.github.io/sre-observability/) ·
  [SRE-Control](https://zyaochen.github.io/sre-control/) ·
  [SRE-Facility](https://zyaochen.github.io/sre-facility/) ·
  [SRE-AI Infra](https://zyaochen.github.io/sre-ai-infra/) ·
  [SRE-Runtime](https://zyaochen.github.io/sre-runtime/) ·
  [SRE-Platform](https://zyaochen.github.io/sre-platform/) ·
  [SRE-Edge](https://zyaochen.github.io/sre-edge/)
- **编外体系**：
  [分布式算法演进录](https://zyaochen.github.io/distributed-algorithms/)（算法演进与源码分叉） ·
  [世界级生产事故解剖录](https://zyaochen.github.io/outage-anatomy/)（22 起公开事故跨层解剖） ·
  **SRE 架构评审与故障推演**（本仓：50 题开放推演、算术复算与评审标尺） ·
  [可靠性形式化验证与故障仿真](https://zyaochen.github.io/reliability-verification/)（9 套 TLA+ × 10 个 DES 仿真） ·
  [生产故障现场取证与排障实录](https://zyaochen.github.io/sre-debugging-labs/)（18 案现场取证与 `tools/forensics.py`）

## 限制

- **推演场景与示意参数**：50 道推演题均按真实生产失效机理构造，不虚构任何不存在的公开事故；所有负载、延迟、带宽、功率与硬件失效率均为示意参数，用于演示决策拐点与数量级差异，不替代目标生产集群的真实压测与混沌演练。
- **标尺而非唯一答案**：三档评估标尺与反模式用于拉齐考官与架构评审委员会的判断刻度；实际评审中只要替代方案满足 SLO、无隐性共因且算术自洽，均应给予认可。
- **版本与环境演进**：云平台配额机制、开源调度器与推理引擎默认参数持续演进，引用文献与机制分析以正文注明版本为准，落地生产前需对照当前组件文档复核。
- **本地预览依赖**：`tools/sketch_svg.py --preview` 导出本地 PNG 依赖本机 Chrome/Chromium；日常生成 SVG、执行 `--check` 与运行 CI 门禁均零外部依赖。

## 许可

[MIT](./LICENSE)。正文引用的公开技术文档、学术论文与标准规范版权归原作者所有。
