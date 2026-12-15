# Research Skills

面向 Antigravity 与 Codex 共用的跨平台科研实验、健康体检、汇报与演示技能库。每个技能独立存放在 `skills/<name>/`，工作流写在 `SKILL.md`，按需查阅的资料放在 `references/`，自带只读工具脚本放在 `scripts/`。

| 技能 | 适用场景 | 调用示例 |
| --- | --- | --- | 
| [research-router](skills/research-router/SKILL.md) | 科研技能总入口：按阶段只加载必要 Skill，管理 Plan Mode、阶段门禁和主动交接 | 用 `research-router` 判断当前科研任务应该进入哪个阶段和 Skill。 |
| [paper-reading](skills/paper-reading/SKILL.md) | 循序渐进、批判性论文精读：每轮一个知识点，核对原文/源码/测试，统一公式符号、参数台账与图示记号，支持设计审查和续读 | 用 `paper-reading` 陪我读这篇论文，每次只讲一个知识点，等我理解后再继续。 |
| [ltsf-research](skills/ltsf-research/SKILL.md) | 长时序科研总控、TFB 协议、参数治理与子技能路由 | 按 TFB 协议与五级参数治理设计一轮消融并汇报。 |
| [research-experiment-design](skills/research-experiment-design/SKILL.md) | 受控消融、基线复用、冻结协议 | 用 `research-experiment-design` 设计一组能单独检验几何步长的对照。 |
| [research-result-audit](skills/research-result-audit/SKILL.md) | 验收训练结果、loss 曲线与残差健康体检（内置 `scripts/diagnose_runs.py`）、配对复算与归档核验 | 用 `research-result-audit` 体检并核对这批三种子结果是否达到预定门槛。 |
| [research-progress-report](skills/research-progress-report/SKILL.md) | 导师汇报、组会口播、实验复盘 | 用 `research-progress-report` 接着上次组会整理本月进展。 |
| [research-ppt](skills/research-ppt/SKILL.md) | 科研幻灯片提纲、可编辑 PPTX、讲稿 | 用 `research-ppt` 把这份汇报稿做成 10 分钟组会 PPT，沿用我的模板。 |
| [astra-research-figure](skills/astra-research-figure/SKILL.md) | Astra 专用：按已核验的原图重建、程序化矢量编辑、同栏审阅与差异复核 | 用 `astra-research-figure` 复刻指定 Figure，输出带来源的对照、可编辑图和缩印检查。 |
| [gpt-research-figure](skills/gpt-research-figure/SKILL.md) | GPT / ChatGPT 专用科研绘图：精确 SVG、公式注释、张量维度图、实验图表与 GPT ImageGen 概念插图 | 用 `gpt-research-figure` 按学术配色重绘模型模块图，并逐项核对变量与张量维度。 |
| [gemini-research-figure](skills/gemini-research-figure/SKILL.md) | Gemini 专用科研绘图：可编辑 SVG、张量维度图、实验图表与 Gemini 概念插图草稿 | 用 `gemini-research-figure` 审核或按统一比例尺重绘模块张量维度演变图。 |
| [experiment-monitoring](skills/experiment-monitoring/SKILL.md) | 为本地、集群或远端实验创建只读监视器，展示实时进度、队列和实测耗时 | 用 `experiment-monitoring` 为当前队列生成并验证实时监视器。 |
| [long-running-experiments](skills/long-running-experiments/SKILL.md) | 长耗时训练/批量脚本打包、后台启动与完赛轻量验收体检 | 打包这 8 组网格后台跑，跑完后按轻量验收和健康体检回报摘要。 |

## 科研阶段流转

默认先由 `research-router` 判断当前阶段，只加载一个主 Skill。科研主链为：Idea/文献 → 方案设计 → 实现验收 → 训练执行 → 结果审计 → 定型/论文 → 汇报归档。阶段完成后必须报告证据、未决项和下一阶段，并询问是否进入；不会未经确认自动执行下一阶段。

## 科研全生命周期治理

科研项目的参数台账、数据/张量台账、数值与结构边界、参数—数据—代码—实验追溯，以及 Plan / Execute 用户决策门，统一定义在 [research-lifecycle-governance.md](skills/ltsf-research/references/research-lifecycle-governance.md)。由 `ltsf-research` 调度，实验设计、论文阅读和结果审计按阶段引用，避免各 Skill 重复堆叠规则。

## 科研绘图的三个独立入口

按用户明确指定的入口一次只选一路，不串读其他路线的提示词或工具。这里的“分支”指独立 Skill 目录，不是 Git 分支、模型切换或启动新会话。直接点名技能；运行环境、工具、额度与持续模式均由宿主决定。

- 指定 Astra 或“科研绘图师的复刻审查” → `astra-research-figure`。按证据决定是否可复用坐标；没有可用原图时明确降级。
- 指定 GPT / ChatGPT 通用绘图（未指定 Astra） → `gpt-research-figure`。支持从科学契约创作新图，也支持有来源的重绘。
- 指定 Gemini → `gemini-research-figure`。保留独立入口与既有工作流。
- 未指名且多路均可用，先确认本次走哪一路；要求多路对照时分任务、分产物。不要将仅有 UI 元数据的旧目录当第四个入口。

## 科研绘图参考图库

已确认的优秀科研图参考统一收录在 [`references/figure-gallery/`](references/figure-gallery/README.md)。后续使用 `gpt-research-figure` 或 `gemini-research-figure` 绘图前，应先浏览该图库，借鉴用户认可的视觉风格；参考图只提供视觉启发，不提供当前项目的科学内容。

## 任意电脑一键安装（Git）

### Linux / macOS / WSL / Windows（通用 Python 安装器，推荐）

```bash
git clone https://github.com/zrqworkmail-cloud/research-skills.git
cd research-skills
python3 scripts/install-research-skills.py
```

默认将技能软链到 `~/.agents/skills/`（Windows 无软链权限时自动回退为复制，也支持 `--target <目录>` 或 `--copy`）；Linux/WSL 仍保留兼容脚本 `bash scripts/link-research-skills.sh`。软链安装后，换机器或更新时只需 `git pull` 即可在所有项目即时生效。

### 任意项目运行实验健康体检

安装后，在任意包含 `runs/`（产出 `metrics.json` / `history.json`，可选 `test_pred.npy` / `test_true.npy`）的项目目录中运行：

```bash
python3 ~/.agents/skills/research-result-audit/scripts/diagnose_runs.py --latest 5
```

### 外部插件依赖说明

`research-ppt` 的底层 PPTX 渲染后端单点绑定在 [research-ppt/SKILL.md](skills/research-ppt/SKILL.md)（当前为 `slide-generator`）；其余 8 个论文调研/写作/绘图/审稿子技能单点绑定在 [ltsf-research/SKILL.md](skills/ltsf-research/SKILL.md) 主路由表（来自 `codex-research` 插件）。在新电脑若暂未安装上述可选插件，不影响核心实验设计与结果审计/体检；安装完插件后可运行 `python3 scripts/check-skill-refs.py` 检查断链与重复绑定。

## 维护

- 通用流程和可公开示例放本库。项目数据、结果、权重和私有模板放各项目自己的工作区或归档。
- 本机项目路径、报告入口与特定协议可写在 `~/.config/research-skills/projects.md`。汇报技能按任务查阅相关条目。
- 新增技能时同步更新索引及相对引用，并核对安装行为。
