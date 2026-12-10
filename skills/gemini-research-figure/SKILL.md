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
- **Labels and Typography**: Check for typos, mismatched bilingual terms (e.g., `slope` vs. `shift`), missing symmetric edge labels, overlapping text, or viewport clipping.
- **SVG & Publication Clarity**: Confirm `.svg` opens cleanly with editable text, exact `viewBox` bounds (no clipped margins), high-contrast clean backgrounds, distinct colors plus line/marker styles on multi-curve data plots, and unobstructed legends.


## Gemini 专用边界

- 本技能独立维护，不依赖 GPT科研绘图 Skill，也不调用 GPT 专属图像生成工具。
- 需要精确公式、坐标、数字、图例或张量尺寸时，仍以程序化 SVG / Matplotlib 为准；Gemini 生成的栅格草稿不能替代数学和数据核验。
- 只有在用户明确要求概念插图、视觉草稿或 Gemini 栅格图时，才调用 Gemini 图像生成；不要把实验数据图交给图像生成模型绘制。
