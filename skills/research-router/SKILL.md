---
name: research-router
description: >
  科研技能总入口。用户提出科研 Idea、论文阅读、模型设计、参数/数据治理、
  代码实现、实验、结果审计、绘图、论文写作、汇报或 PPT 时优先触发。
  先判断当前阶段，只加载一个最匹配的主 Skill 和它明确引用的必要参考；
  负责阶段衔接、用户决策确认与下一阶段提醒，避免无关 Skill 被加载。
---

# Research Router｜科研技能总入口

## 1. 唯一入口原则

本 Skill 是 research-skills 仓库的默认入口。收到科研任务时：

1. 判断用户目标、当前项目、阶段和交付物。
2. 只选择一个**主 Skill**；仅在主 Skill 明确要求时读取一份必要 reference 或调用一个下游 Skill。
3. 不预读全部 Skill，不把所有技能内容复制进上下文；不因任务可能相关就并行加载多个技能。
4. 用户明确点名某个 Skill 时，优先执行该 Skill；若任务跨阶段，仍由本 Router 管理前后衔接。
5. 目标或阶段不清楚且会改变路由时，先问一个必要问题；若可以从现有项目记录确认，则先查证，不让用户重复提供已知信息。

## 2. 主路由表

| 用户当前要做的事 | 唯一主 Skill | 允许的必要协作 |
|---|---|---|
| 读论文、理解公式/模块、对照论文代码 | paper-reading | 生命周期治理 reference；用户要求实施时转交 research-experiment-design |
| 提出 Idea、评估创新、形成研究问题/方案 | ltsf-research | 只读 stage-0-1-setup.md；需要冻结实验时转交 research-experiment-design |
| 设计模型、特征、参数、数据处理、消融或对照 | research-experiment-design | 生命周期治理 reference；协议问题只读 tfb-protocol.md |
| 把理论公式与已定方案落成 PyTorch 代码骨架、模块接口与单元测试 | research-model-implementation | 生命周期治理 reference；逐项拍板→模块骨架→TDD→交叉审查；完成后转阶段 3 dl-architecture-audit |
| 管理参数权限、设计/数据/边界台账 | ltsf-research | 只读 research-lifecycle-governance.md 或 parameter-governance.md 中必要的一份 |
| 训练前只读审查模型架构、展平头参数占比、`.detach()` 幽灵梯度、泄漏与跨切分漂移 | dl-architecture-audit | 内置 `scripts/audit_model_code.py`；体检不通过退回阶段 2 research-model-implementation 或阶段 1 research-experiment-design |
| 为当前实验创建、适配或排查只读监视器 | experiment-monitoring | 从现有清单、调度器和运行产物取证，可在任意阶段使用 |
| 训练或批量运行超过 1 分钟的实验 | long-running-experiments | 必须已有批准的实验计划；完赛后转 research-result-audit |
| 审计运行、复算指标、分析曲线/残差 | research-result-audit | 需要修改实验方案时回到 research-experiment-design |
| 画 GPT 科研图 | gpt-research-figure | 仅读取当前图所需来源 |
| 画 Gemini 科研图 | gemini-research-figure | 仅读取当前图所需来源 |
| 写导师汇报/日报/周报、同步 Notion | research-progress-report | 需要 PPTX 时转 research-ppt |
| 制作科研 PPTX | research-ppt | 使用其单点绑定的渲染后端 |

不要把 research-figure 空目录或 agents/openai.yaml 当作可执行主 Skill；绘图任务明确选择 GPT 或 Gemini 对应 Skill。

## 3. 科研阶段主链

科研项目按以下主链推进，但允许用户明确跳转；跳转时检查前置证据是否存在。

| 阶段 | 目标 | 主 Skill | 阶段完成证据 |
|---|---|---|---|
| 0. Idea / 文献 | 研究问题、文献依据、可证伪假设 | ltsf-research / paper-reading | RQ、证据、候选方案和未知项 |
| 1. 方案设计 | 架构、公式、参数/数据台账、边界和决策 | research-experiment-design | 用户批准的设计与冻结记录 |
| 2. 模型实现与骨架 | 逐项规格签字、模块化 PyTorch 骨架、参数/张量映射、初始化与四类单元测试 | research-model-implementation | 签字规格、模块代码、通过的单测与代码审查证据 |
| 3. 训练前架构体检 | 静态扫描 + CPU 动态探针：参数占比、幽灵梯度、防泄漏与协议红线验收 | dl-architecture-audit | `audit_model_code.py` 与 CPU 探针报告（0 P0/P1） |
| 4. 训练执行 | 按批准配置运行并记录运行身份 | long-running-experiments | run、seed、配置和产物 |
| 5. 结果审计 | 完整性、指标、参数/数据观测、机制证据 | research-result-audit | 审计结论与缺口 |
| 6. 定型与论文 | 冻结方案、图表、论文和复现资料 | ltsf-research，按需调用绘图/写作 | 冻结版本、证据链、交付物 |
| 7. 汇报与归档 | 进展、导师决策、Notion 同步 | research-progress-report / research-ppt | 汇报与归档记录 |

### 阶段顺序与回退

- 正常顺序：0 → 1 → 2 → 3 → 4 → 5 → 6 → 7。
- 实现/测试失败：2 → 1（设计有缺陷）或留在 2 修复。
- 架构体检不通过：3 → 2（修复实现）或 3 → 1（调整设计），禁止跳过 3 直接进入 4 启动训练。
- 结果不通过：5 → 1（重新设计）或 5 → 2（修复实现），不可直接宣称成功。
- 阅读论文可在任意阶段作为支撑活动，不自动代表项目阶段已经完成。
- 绘图、PPT、汇报是交付活动，不替代设计批准、实现验收或实验审计。
- 用户明确要求跳过阶段时，说明缺失的前置证据和风险，由用户决定是否继续。

## 4. Research Plan Mode：先判断，再执行

遇到会改变研究问题、方法结构、关键参数/数据处理、实验协议、评价指标、资源预算或结论口径的实质性选择：

1. 说明决策点和当前证据。
2. 列出 2–4 个可行方案及收益、代价、风险、依赖。
3. 给出推荐及理由，但不代替用户批准。
4. 指明对参数台账、数据台账、代码、实验矩阵和后续阶段的影响。
5. 等用户选择后再实施。

多个独立选择可用一个简洁表单集中收集，允许部分回答；不要把不影响当前下一步的远期问题一次问完。可逆、无科学影响的工程默认值可声明后采用。

用户说“分析/设计/看看”不等于批准改代码或启动训练。未经明确授权，不执行不可逆修改、训练、提交、发布或清理。执行中遇到新决策或超出批准范围，暂停并再次询问。

## 5. 阶段完成检测与主动交接

每个主 Skill 任务结束前，必须判断当前阶段状态：

- **完成**：交付物和验收证据齐全。
- **有条件完成**：主要工作完成，但存在明确缺口/风险。
- **未完成**：关键验收未通过或仍缺用户决策。

然后主动提醒用户下一阶段：

1. 简短总结本阶段产出和证据。
2. 列出未解决问题及是否阻塞下一阶段。
3. 指出下一阶段名称、主 Skill 和开始条件。
4. 询问是否进入下一阶段；不得默认自动加载下一个 Skill 或执行新阶段。

建议表达：
“本阶段已完成：……；尚有……（不阻塞/阻塞）。按流程下一阶段是……，将使用…… Skill，需要……作为输入。要现在进入下一阶段吗？”

若用户选择暂缓，记录当前阶段、状态、下一步和待决项；下次续接时从此处恢复。若阶段未完成，提醒应是“继续补齐本阶段”，而不是误报进入下一阶段。

## 6. 共享治理与引用

参数/数据生命周期、边界审查、决策日志的唯一规范为：
skills/ltsf-research/references/research-lifecycle-governance.md

五级参数权限唯一规范为：
skills/ltsf-research/references/parameter-governance.md

按需读取其中一份，不要把长规范复制到每个 Skill。各子 Skill 只负责本阶段的执行与证据回写。

项目状态应尽可能持久化到项目决策日志/阶段记录，至少包含：当前阶段、完成状态、批准方案、参数/数据台账位置、实现 commit、实验 run、审计结果、未决项、下一阶段和用户是否批准交接。找不到项目状态记录时，先查现有仓库/Notion；不能凭空声称阶段已完成。

## 7. 不确定性与安全边界

- 来源、代码、数据或实验产物不可访问时，明确说明，不猜测。
- 文档、代码、测试和运行结果冲突时保留差异，禁止静默统一。
- 外部 Skill 未安装或工具不可用时说明限制，不擅自换用功能不等价的技能。
- 只读取当前任务必要文件；禁止一次性加载整个仓库。
