---
name: portable-figure
description: 按用户指定的论文、模型架构图与时序展开、主实验和消融、定量图表、原理图或教学场景，生成有来源、可编辑、按实际栏宽检验的科研 SVG 与配套 CSV 或 LaTeX 表格；适用于复刻、并排审查、模型无关图规格和跨工具重绘。通用入口只处理绘图，不能替用户选模型或替代论文事实校验。
---

# Portable Figure 1.5 · 科研图从证据到校样

用同一份规格生成同一幅图。不要把编译器结果相同说成不同模型判断力相同。默认 generic；用户明确指定接口才读取本目录 entrypoints/ 对应的一个入口。任何入口都执行同一 policy.json 和下列四步，不加载别家提示词、不需要会话状态、密钥、训练或联网服务。

**架构图或局部算子**：按 [端口、时间和作用域](references/9-architecture.md) 先交一份可核的语义图，再换 85/160/178 mm 布局。输入与输出端口、状态复制、训练专用、反馈延迟和共享策略必须单列。可用 scripts/architecture.py，先做可审查的正交草图再验收两引擎，不从图面猜实现。图中涉及更新时刻、轨迹、分量汇总或图表矛盾时读 [轨迹与加法核对](references/10-traces.md)。

**序列变换与指标计数**：切块、遮蔽、时滞、相位重排、重合点及多指标表先读 [索引、图层和计票规则](references/11-indexing.md)，核对显示位置、尾部复制、填充、计票分母；不要把共享权重画成通道交换。

**实验或表格**：先读 [比较与输入契约](references/6-experiments.md)，再读 [组件、尺寸和配色](references/7-experiment-layout.md)、[表格](references/8-tables.md)。保留实际缺失、重复层级、划分与出处；不凭图片造运行记录。使用 scripts/experiments.py，表格保留可编辑源。主实验与诊断示例都是自造数据。任何角色都不能绕开同一协议。有关成对差值、硬件、灰度、重复统计与不适用范围，以这一入口的文档为准。

**实验表、主文与补件对照**：按 [同源排版](references/12-publication.md) 从已核台账做主表、配对差、删除项和资源；只有印刷值时用 [同键与舍入核查](references/13-print-checks.md)，不编造重复运行。多面板、放大图、分层网络、统计色条和文字疑碰，按 [图形组件与字形核验](references/14-visual-parts.md) 逐项执行。

## 0　先确认任务和使用权

- **需要复刻**：核实正式题名、版本、图号、页码、方法段、图注及图件例外。许可允许才取原始坐标或量取可见锚点近似重绘，分别标 measured-redraw 或 visual-redraw。写明来源、链接、许可、改编、字体替代；不要把公开网页等同于授权。无许可时给正式页链接，只借用表达方法，改用自有内容和独立版式。
- **需要原创**：original 自有构图、合成或可溯源证据。没有真实数组不制造实验曲线、分数和最优结论。先核实形状、轴、邻接和不确定性。原文疑点忠实保留，另列说明；任何改机制、改含义都先询问。可读重排另存 readable-reflow，不改原件。
- **需要盲测**：记录哪些目标已见过。先冻结规则、规格版本、测度、阈值和样本角色，再打开留出图做“规则迁移测验”；只有先按方法独立成图再开原图，才可称“未看原图绘制”。一旦用留出图调规则，下一轮另找未参与样本。

## 1　画之前冻结科学表和视觉表

用 [双表模板](assets/ledger.md) 独立写出知识和图形证据，先冻结预期结点、角色/起点/终点及重数、每个重要标签。逐条检查入口、出口、旁路和汇合方向；重复行的实例身份不可交换。图例、误差条、时间界、轴、引线不当成依赖。再按 [几何规则](references/1-geometry.md) 固定画布比例和锚点，先画大块和留白，后画端口，再画最密的公式与拐角。

## 2　产生可编辑的原生 SVG

先看 [格式和无工具路径](references/spec.md) 与 [文字、颜色、箭头](references/2-ink.md)。输入是普通 JSON，输出只使用具名组、活字、矩形、圆、折线、闭合多边形和三次曲线。禁止把截图、图块阵列、整图轮廓、外部脚本、远程字体装进 SVG。路由和图元分离；同一语义边可由多段构成。用 [英文可替换样例](assets/template.svg) 起步。

- **R0**：保留初稿，不把粗网格和基本连线当交付。
- **R1**：按纸面几何校准锚点、线宽、箭尖和负空间。每个图元角色对应一个可核的形状/颜色。记录改前、改后和新增的问题。
- **R2**：对齐字体实测宽度、公式、图例和窗口内示意点。来源有误码时以清晰字形及方法双查。不要靠拉伸字形补差异。
- **R3**：把实渲发现的问题反馈到规格，独立修复局部越界、公式间距和过线。新建单栏/双栏排版，不在忠实件上直接覆写。使用 [缩印和验收](references/3-proof.md) 检验。仍有可修问题就新建下一稿，不能为了让报告变绿删掉反例或降低门槛。

交稿前统一回看 [迁移复盘与补充检查](references/5-transfer.md)。有曲线样本或稠密局部图时，按组独立冻结圆心和关系域，再用 scripts/transfer.py 补检；这些结果不能替代完整打样。教学图另外读取 [异步分段教学](references/4-teaching.md)。没有工具就按手工模板制作纯文本 SVG 和预期表，明确“未实渲”；不能伪造通过记录。只能交说明、不能交 SVG 时，直说缺口。

## 3　从本目录离线运行

Python 3.10+，生成器与基本检查仅用标准库。以下命令在工作副本的本目录执行；现有 SVG 如有手改请先另存。示例无需模型、云账户、网络或额外付费。

~~~sh
python scripts/draw.py assets/template.json --entry generic -o demo.svg
python scripts/audit.py assets/template.json --truth assets/template-truth.json --svg demo.svg --mm 85 178
python scripts/teaching.py assets/cuts.json --out my-cuts --trial 5
python scripts/architecture.py assets/network.json assets/network-85.json --out network-85
python scripts/event_paths.py assets/event-pair.json --mm 85 --out pair-85
python scripts/component_sums.py assets/component-sums.json
python scripts/index_study.py assets/index-example.json --mm 85 --out index-85
python scripts/scorecard.py assets/scorecard.json
python scripts/tablebook.py assets/run-example.json --switches assets/switch-example.json --out pages
python scripts/print_check.py assets/print-example.json
python -m unittest discover -s tests -v
~~~

仅静态检查时应得到 incomplete，原因是尚未提供实际墨迹框。可用 Inkscape 时继续：

~~~sh
inkscape demo.svg --query-all > demo.csv
python scripts/audit.py assets/template.json --truth assets/template-truth.json --svg demo.svg --ink demo.csv --mm 85 178 --strict
~~~

已有本地 Chromium、Playwright 和 Inkscape 时，可把下方路径改成实际可信可执行文件，输出到新的空目录名。**不需要安装到用户电脑**。仅渲染本生成器从自有规格生成的静态图，不执行网络来源代码或任意外部 SVG。

~~~sh
python scripts/dual_proof.py assets/template.json --truth assets/template-truth.json --chrome /path/to/chromium --out proof-new --other-mm 178
~~~

Pillow 另用于可选的隔离字形检查；NumPy、SciPy 只用于可选参考比较，jsonschema 只用于可选验证。不能运行就写清具体未覆盖项，不能假装有某模型或渲染器。

## 4　交付

给可编辑 SVG、源规格、独立预期表、同物理宽度对照或许可范围内的正式页链接、实测记录及许可说明。报告：保留了什么、修了什么、为何仍有差异、哪个栏宽/引擎未验、下一步。只说检查实际覆盖的内容。版本分开保留，未得到用户确认的图不是验收基准。
