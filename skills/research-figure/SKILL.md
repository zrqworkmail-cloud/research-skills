---
name: research-figure
description: Design, generate, animate, and audit publication-grade scientific figures, SVG vector architecture diagrams, tensor dimension flowcharts, interactive 3D Three.js tensor morphing demos, and experimental data plots. Use when the user asks to draw, redesign, export as SVG, animate in 3D, review, or audit a paper figure, model architecture diagram, tensor shape transformation, ablation curve, or motivation chart, or asks to record new scientific plotting standards into their figure workflow.
---

# research-figure

Design, generate, animate, and audit publication-grade scientific figures (defaulting to lossless, editable SVG vector graphics for static figures, plus interactive 3D Three.js tensor morphing demos) with strict mathematical, proportional, and typographic rigor.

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

Verify these rules before generating or coding:

1. **Unified Dimension-to-Length Scale**: Use one global unit-to-length scale across the entire figure and across all figures in the same paper series. Every tensor block (including auxiliary matrices like Query, Key, Value, concatenated slabs, and paired output slabs) must strictly match its labeled numerical dimensions.
2. **Consistent Batch Dimension Convention**: Either omit Batch dimension `B` everywhere when the title declares a single-sample view, or retain `B` consistently across titles, stage shapes, and broadcast annotations.
3. **Accurate Code and Operator Notation**: Use valid integer axis indices (e.g., `mean(dim=1)` or `dim=2` matching displayed tensor rank) instead of dimension size symbols like `dim=C`. Describe reductions accurately (e.g., "reduced via aggregation" rather than "merged/flattened").
4. **Explicit Multi-Input Roles and Axis Semantics**: Label `Q` and `K, V` arrows explicitly on Cross-Attention. Whenever two edges share the same numeric size, label each axis with its semantic meaning (e.g., window dimension vs. feature dimension).
5. **In-Space 3D Annotations (for Three.js Demos)**: Place double-headed 3D dimension brackets and semantic labels (`高 / 长 / 宽(深)`) directly along the edges of each matrix inside the 3D modeling space (not only in a side panel), dynamically shrinking or updating them during morphing. Include a continuous progress scrubber (`0% -> 100%`), play/pause, interactive dimension/element sliders with a live in-scene math readout, PNG snapshot / WebM video recording, and responsive `100dvh` auto-fit camera framing.
6. **Concrete Numerical Slices and Verified Data**: For explanatory tensor diagrams, show a small concrete slice (e.g., `t=0`, `C=3`) with highlighted output rows and callout boxes. For data plots, trace 100% of numbers to verified metrics and state dataset, horizon, and single-seed vs. multi-seed (mean and std) scope.

### 3. Self-Audit Before Delivery

Inspect every rendered SVG, 3D scene, or chart against this checklist:

- **Math and Scale**: Verify end-to-end shape math and check for silent scale drift (especially undersized Query matrices, oversized narrow output heads, or mismatched paired slabs).
- **Labels and Typography**: Check for typos, mismatched bilingual terms (e.g., `slope` vs. `shift`), missing symmetric edge labels, overlapping text, or viewport clipping.
- **SVG & Publication Clarity**: Confirm `.svg` opens cleanly with editable text, exact `viewBox` bounds (no clipped margins), high-contrast clean backgrounds, distinct colors plus line/marker styles on multi-curve data plots, and unobstructed legends.
