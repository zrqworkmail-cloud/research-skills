---
name: gemini-research-figure
description: Gemini 专用科研绘图工作流。使用 Gemini 的图像生成能力制作概念插图草稿，并结合可编辑 SVG、张量维度图、实验数据图和 3D 演示完成论文级科研图设计、重绘与审图。
---

# Gemini科研绘图

本技能是独立的 Gemini 科研绘图版本。默认以可编辑 SVG 作为静态科研图的交付格式；在确有概念插图或用户明确要求快速栅格草稿时，使用 Gemini 图像生成能力。所有数学、比例、张量维度和排版均须经过独立核验。

## 视觉参考图库

绘图前先检查仓库中的 [科研绘图参考图库](../../references/figure-gallery/README.md)，查看用户明确认可的参考图及其风格说明。优先沿用适合当前图形类型的布局、分区、配色、节点样式、箭头组织和字体层级，保持同一论文系列的视觉一致性。

参考图库只提供视觉启发，不提供当前任务的科学内容。不得复制参考图中的算法结构、公式、变量、连接关系或实验结果；当前图的技术内容仍必须以当前论文、Notion、源码和数据为准。若没有合适参考图，再使用本 Skill 的默认视觉规范。

## 参考图应用步骤（强制）

1. 从图库中选出 1–2 张与当前图形类型最接近的参考图；不要只因配色相似就选用不相关的构图。
2. 拆解可迁移的视觉规则：分区方式、阅读方向、模块密度、节点形状、连线方式、背景色、字体层级和图注位置。
3. 在绘图规格中说明采用和不采用哪些规则；若没有合适参考，明确说明并使用本 Skill 默认规范。
4. 先确认黑白布局和信息层级，再应用参考图风格；不得把参考图中的科学内容移植到当前任务。
5. 同一论文系列尽量固定字体、线宽、箭头、边框和功能色语义。

## 科研字体与数学公式排版（强制）

本节与 GPT科研绘图 Skill 共用同一套基础排版标准。Gemini 可以保留自身的视觉生成风格，但不得改变字体和数学排版规则。

### 字体指定

- 中文统一使用**思源黑体（Source Han Sans SC）**；英文统一使用 **Times New Roman**。
- 数学公式采用 Times New Roman 字体风格。若公式引擎缺少必要数学字形，只允许使用 TeX Gyre Termes Math、XITS Math 等 Times 风格兼容数学字体补足，整张图保持一致；不得无说明地混用 Cambria Math 或 Computer Modern。
- 中英文混排按字符类别分别指定字体。目标环境缺少字体时先配置字体，不得静默替换；PDF 尽可能嵌入字体，SVG 声明字体族并检查实际显示。
- 字号以论文最终排版尺寸为准：图标题建议 10–12 pt，模块标题 8.5–10 pt，公式 8–10 pt，常规标签与注释 7–9 pt，辅助说明原则上不低于 6.5 pt。按画布和期刊版式调整，但必须保持清晰层级；信息过多时拆分子图。

### 普通文字的粗体与斜体

- 粗体用于图标题、模块标题和关键分区标题；普通节点名称、变量解释、图例和辅助注释默认使用常规字重。
- 普通中文说明和英文注释默认正体，不得为了装饰而整行斜体。斜体主要用于数学变量，或来源明确要求斜体的专有术语。
- 不得随意叠加粗体、斜体、下划线和颜色；强调优先通过位置、留白、分组和克制的功能色完成。
- 文字粗体 / 斜体不能改变公式符号的数学含义；公式字形必须遵循下方规则。

### 数学符号的粗体、斜体与正体

- 标量变量、参数和变量索引使用斜体，例如 \(x,t,\alpha,\lambda\)。
- 向量使用粗斜体，例如 \(\boldsymbol{x},\boldsymbol{h}\)；矩阵使用粗斜体大写字母，例如 \(\boldsymbol{W},\boldsymbol{A}\)。
- 高阶张量使用粗无衬线体，例如 \(\mathsf{\mathbf{X}}\)；若原论文已有明确约定则沿用原约定。整篇论文必须一致。
- 集合可使用花体，例如 \(\mathcal{X}\)；实数域等数域使用黑板粗体，例如 \(\mathbb{R}\)。
- 函数名和标准运算符使用正体，例如 \(\sin\)、\(\log\)、\(\operatorname{softmax}\)、\(\operatorname{ReLU}\)、\(\max\)、\(\min\)、\(\arg\max\)、\(\operatorname{diag}\)、\(\operatorname{tr}\)。
- 说明性下标 / 上标使用正体，例如 \(x_{\mathrm{in}}\)、\(x_{\mathrm{out}}\)、\(r_{\mathrm{ref}}\)；索引型下标使用斜体，例如 \(x_i\)、\(h_t\)、\(W_{ij}\)。
- 单位、文字缩写和说明性文字使用正体，例如 \(\mathrm{ms}\)、\(\mathrm{Hz}\)。微分符号、虚数单位和自然常数使用正体，例如 \(\mathrm{d}t\)、\(\mathrm{i}\)、\(\mathrm{e}^{x}\)。
- 公式中的粗体表示向量、矩阵或张量等对象类型，不得仅为强调而将标量变量加粗。需要强调公式项时使用颜色标记、框选或旁注。
- 若论文或源码已有明确数学字形约定，优先保留原约定，不得为了统一外观改变数学含义。

### 专业公式排版

- 所有公式必须使用 LaTeX 或等价的专业数学排版引擎；禁止把公式作为普通字符串拼接，也禁止用 Unicode 上下标、空格或手动缩进模拟数学结构。
- 分数使用上下堆叠的分数线；根式、求和、积分、极限、矩阵、范数和分段函数使用规范结构。
- 多行公式使用 aligned / split 等规范对齐方式；括号随内容高度伸缩，等号、上下限、分数线、根号和矩阵括号正确对齐。
- 公式与中文解释保持适当留白；注释引线准确指向符号，不得穿过公式或遮挡上下标。
- 渲染后逐项检查希腊字母、正斜体、粗细、上下标、分数、根式、矩阵括号、函数名和运算符。

## When to Use

- Drawing or redesigning model architecture diagrams and tensor dimension evolution flowcharts (e.g., Fig.2 method overview) as editable SVG vector graphics
- Illustrating abstract tensor operations with concrete micro-level numerical slice examples or interactive 3D Three.js continuous morphing animations
- Auditing an existing scientific figure or diagram for dimension math, visual scale, notation, or terminology errors
- Plotting experimental motivation charts, ablation curves, or sensitivity analyses backed by verified metrics (e.g., Fig.1 / Fig.3) as SVG

## Steps

### 1. Select the Drawing Backend by Figure Type

Default to **SVG vector output** for all static figures so every line, shape, and label stays lossless and editable:

- **Static Architecture or Tensor Flow Diagram (Default: SVG)**: Generate clean, self-contained `.svg` vector graphics (via Python `matplotlib` / `svgwrite` or direct structured SVG code) using clean academic styling (off-white `#F8F9FA` or white canvas, translucent 2.5D isometric or flat color-coded slabs, pill stage badges, crisp dark-slate arrows). Keep text as editable SVG `<text>` elements (`plt.rcParams['svg.fonttype'] = 'none'`) so labels remain editable in Figma, Illustrator, or Inkscape. Use AI raster image generation (applying `@isometric_tensor_diagram` in Gemini) only when the user explicitly requests a quick raster draft.
- **Experimental Data Plot (Default: SVG)**: Always use Python (`matplotlib` / `seaborn`) from verified local metrics (e.g., `metrics.json`) or user-provided tables, and export to `.svg` with editable text (`svg.fonttype = 'none'`). Never generate data charts with image generation models.
- **Interactive 3D Tensor Morphing Animation (Three.js)**: When explaining dynamic tensor shape transformations (reduction, slicing, splitting, broadcasting), build a self-contained single-file HTML + Three.js 3D demo where a **single centered 3D tensor continuously morphs in place** (e.g., squashing along the reduced axis and splitting into output slabs) rather than placing disconnected static stages side by side.

### 2. Lock Specifications Before Drawing

Before drawing, inspect `references/figure-gallery/README.md` and the selected reference images. Record the visual rules to reuse and keep scientific content strictly grounded in the current source.

Verify these rules before generating or coding:

1. **Unified Dimension-to-Length Scale**: Use one global unit-to-length scale across the entire figure and across all figures in the same paper series. Every tensor block (including auxiliary matrices like Query, Key, Value, concatenated slabs, and paired output slabs) must strictly match its labeled numerical dimensions.
2. **Consistent Batch Dimension Convention**: Either omit Batch dimension `B` everywhere when the title declares a single-sample view, or retain `B` consistently across titles, stage shapes, and broadcast annotations.
3. **Accurate Code and Operator Notation**: Use valid integer axis indices (e.g., `mean(dim=1)` or `dim=2` matching displayed tensor rank) instead of dimension size symbols like `dim=C`. Describe reductions accurately (e.g., "reduced via aggregation" rather than "merged/flattened").
4. **Explicit Multi-Input Roles and Axis Semantics**: Label `Q` and `K, V` arrows explicitly on Cross-Attention. Whenever two edges share the same numeric size, label each axis with its semantic meaning (e.g., window dimension vs. feature dimension).
5. **In-Space 3D Annotations (for Three.js Demos)**: Place double-headed 3D dimension brackets and semantic labels (`高 / 长 / 宽(深)`) directly along the edges of each matrix inside the 3D modeling space (not only in a side panel), dynamically shrinking or updating them during morphing. Include a continuous progress scrubber (`0% -> 100%`), play/pause, interactive dimension/element sliders with a live in-scene math readout, PNG snapshot / WebM video recording, and responsive `100dvh` auto-fit camera framing.
6. **Concrete Numerical Slices and Verified Data**: For explanatory tensor diagrams, show a small concrete slice (e.g., `t=0`, `C=3`) with highlighted output rows and callout boxes. For data plots, trace 100% of numbers to verified metrics and state dataset, horizon, and single-seed vs. multi-seed (mean and std) scope.

### 3. Self-Audit Before Delivery

Also verify that the chosen visual reference fits the figure type, that only visual grammar was reused, and that the figure remains stylistically consistent with the paper series.

Inspect every rendered SVG, 3D scene, or chart against this checklist:

- **Math and Scale**: Verify end-to-end shape math and check for silent scale drift (especially undersized Query matrices, oversized narrow output heads, or mismatched paired slabs).
- **Labels and Typography**: Check for typos, mismatched bilingual terms (e.g., `slope` vs. `shift`), missing symmetric edge labels, overlapping text, or viewport clipping. Chinese must use Source Han Sans SC; English must use Times New Roman.
- **Mathematical Typography**: Check bold / italic / upright semantics for scalars, vectors, matrices, tensors, operators, indices, and text labels; verify professional LaTeX-style fractions, roots, scalable brackets, aligned equations, and subscripts / superscripts.
- **SVG & Publication Clarity**: Confirm `.svg` opens cleanly with editable text, exact `viewBox` bounds (no clipped margins), high-contrast clean backgrounds, distinct colors plus line/marker styles on multi-curve data plots, and unobstructed legends.


## Gemini 专用边界

- 本技能独立维护，不依赖 GPT科研绘图 Skill，也不调用 GPT 专属图像生成工具。
- 需要精确公式、坐标、数字、图例或张量尺寸时，仍以程序化 SVG / Matplotlib 为准；Gemini 生成的栅格草稿不能替代数学和数据核验。
- 只有在用户明确要求概念插图、视觉草稿或 Gemini 栅格图时，才调用 Gemini 图像生成；不要把实验数据图交给图像生成模型绘制。
