---
name: research-figure
description: Design, generate, and audit publication-grade scientific figures, neural network architecture diagrams, tensor dimension flowcharts, and experimental data plots. Use when the user asks to draw, redesign, review, or audit a paper figure, model architecture diagram, tensor shape flow, ablation curve, or motivation chart, or asks to record new scientific plotting standards into their figure workflow.
---

# research-figure

Design, generate, and audit publication-grade scientific figures (architecture diagrams, tensor dimension flows, and data plots) with strict mathematical, proportional, and typographic rigor.

## When to Use

- Drawing or redesigning model architecture diagrams and tensor dimension evolution flowcharts (e.g., Fig.2 method overview)
- Illustrating abstract tensor operations with concrete micro-level numerical slice examples (e.g., single-timestep channel aggregation with highlighted output rows)
- Auditing an existing scientific figure or AI-generated diagram for dimension math, visual scale, notation, or terminology errors
- Plotting experimental motivation charts, ablation curves, or sensitivity analyses backed by verified metrics (e.g., Fig.1 / Fig.3)
- Capturing newly discovered plotting rules, pitfalls, or layout preferences from daily research work into this skill

## Steps

### 1. Classify Figure Type and Select Drawing Backend

Determine whether the figure is a **structural/tensor diagram** or a **data-driven plot**:

- **2.5D Architecture or Tensor Flow Diagram**: Use image generation with the saved `@isometric_tensor_diagram` style for fast, clean 2.5D visual drafts. When pixel-exact geometric scaling or editable vector output (SVG/PDF) is required for a camera-ready paper, write a Python `matplotlib` script instead.
- **Data Plot (Curves, Bars, Heatmaps, Ablations)**: Always use Python (`matplotlib` / `seaborn`) from verified numeric data (such as local `metrics.json` or user-provided tables). Never generate data charts with image generation models.

### 2. Lock Mathematical and Proportional Specifications Before Drawing

Before generating or coding any diagram, write down and verify the exact spec:

1. **Unified Dimension-to-Length Scale**: Define one global unit-to-length scale across the entire figure and across all figures in the same paper series. Every tensor or matrix block (including auxiliary blocks like Query, Key, and Value) must follow the same visual scale so identical dimension values have identical lengths (e.g., two 32-unit edges match in length; a 64-unit concatenated slab is twice as wide as a 32-unit slab; paired output slabs like mean and std share identical visual height, width, and axis labels).
2. **Consistent Batch Dimension Convention**: Choose one convention and apply it everywhere. If the title states that the Batch dimension `B` is omitted for a single-sample view, remove `B` from all stage shape labels and index annotations. If `B` is kept, reflect it consistently across the title, tensors, and learnable parameter broadcast notes.
3. **Accurate Code and Operator Notation**: Use valid integer axis indices for reduction ops (e.g., `mean(dim=1)` or `dim=2` matching the displayed tensor rank) rather than dimension size symbols like `dim=C`. Label reduction operations accurately (e.g., "reduced via aggregation" rather than "merged/flattened").
4. **Explicit Multi-Input Roles and Axis Names**: For operations like Cross-Attention, explicitly label incoming arrows with `Q` and `K, V` so the output sequence length change is immediately clear. Whenever two edges of a block share the same numeric size (e.g., 32 x 32), label each axis with its semantic name (such as window dimension vs. feature dimension).
5. **Data Provenance (for Data Plots)**: Trace 100% of plotted values to verified source metrics. Clearly state dataset, lookback/horizon length, and single-seed vs. multi-seed (mean and std) scope in labels or captions.
6. **Concrete Numerical Slice Examples (for Explanatory Diagrams)**: When illustrating how a tensor operation works, extract a small concrete slice (e.g., `t=0` across `C=3` channels), display exact input vectors, highlight the corresponding target row(s) on the output matrix slab, and connect them to concise callout boxes.

### 3. Generate and Self-Audit the Output

Inspect every generated image or rendered chart against this checklist before delivering:

- **Dimension Math**: Verify shapes flow validly from input to output across every linear layer, concatenation, reduction, and attention block.
- **Visual Scale**: Check that every block height, width, and depth matches its labeled numerical dimension under the unified scale (especially auxiliary blocks like Query, concatenated slabs, paired output slabs, and narrow output heads).
- **Text and Terminology**: Check for typos, mismatched bilingual terms (e.g., `slope` vs. `shift`), missing or asymmetric edge labels on paired slabs, overlapping text, or clipped borders.
- **Clarity**: Keep backgrounds clean white or light off-white, use harmonized stage color coding, and maintain legible contrast.

### 4. Evolve the Skill Over Time

When the user points out a new visual error, layout preference, or recurring figure pattern during daily work, propose distilling it into a concise general rule and update this skill after confirmation so future figures inherit the improvement automatically.

## Gotchas

- **Silent Scale Drift in AI Diagrams**: Image generators frequently draw auxiliary blocks (like Query matrices) too small or narrow output heads too tall. Always specify exact relative height/width alignments against neighboring blocks in the generation or edit prompt.
- **Title vs. Label Contradiction**: Copying `[B, ...]` into stage labels while the title says "omitting Batch B" is a common oversight; audit title and labels together.
- **Dimension Symbol as Axis Index**: Writing `dim=C` or `dim=T` looks intuitive at a glance but is invalid framework syntax; always convert to the exact integer axis index or use plain-language phrasing.
