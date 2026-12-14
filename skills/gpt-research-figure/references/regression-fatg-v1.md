# FATG-Mamba v1 real-model drawing regression (stage 6)

Source verified 2026-12-14 through AgentHub, workspace `wsl-projects/FATG-Mamba/fatg_mamba`: `model.py` (`FATGMamba.forward_with_diagnostics`), `geometry.py` (`BasePatchEncoder`, `GeometryGenerator`), `bntd.py` (`BNTDGeometry`, `certified_budget`), `config.py` (`FATGConfig`). Model variant scope E4/E5, L=96, P=4, stride=1, Dp=Dg=32, K=32, heads=4. No model edits, training or checkpoint inspection. Inputs are post-RevIN if enabled. Shapes are symbolic in B and C. The six geometry fields are separate tensors of the same shape; paired caps/logits are conceptual packed views, not additional implemented tensor operations.

## Reproduction

From skill root: `python scripts/regression_fatg_v1.py --skill . --out /tmp/fatg-v1-regression`. This uses `compose_figure.py` for actual node placement and orthogonal routes, then a source-specific editable vector glyph layer with unchanged bounds, port locations and declared edges. One explicitly routed shared-geometry bypass avoids a bad automatic route. Both graph and final SVG + manifest are audited. The script stops on errors. CairoSVG, Pillow, and fontconfig are required. Preserve the SVG and manifest pair. This is a representative regression example, not a generic renderer for arbitrary models. The final semantic rendering is deliberately authored, not claimed to be fully automatic. No third-party image assets copied.

## Scientific contract

1. Module 1: `x.unfold(1, 4, 1)` yields [B,93,C,4]; shared Linear(4,32), GELU, Linear(32,32) yields [B,93,C,32]. Center grid [93] is 1.5 through 93.5, using token count and fixed width/stride, not token values.
2. Module 2: per-time channel mean and standard deviation concatenate to [B,93,64]; summary projection [B,93,32]; add relative-center position projection [93,32] (broadcast); learned [32,32] queries expand across batch, attention Q=[B,32,32], K/V=[B,93,32], four heads. Head [B,32,2]; constrained right advances and left/width recurrence use the base first center. Six fields each [B,32]. Adaptive branch E1-E5; E0 has zero scores. Diagram depicts adaptive branch.
3. Module 3: temporal mean [B,C,32]; normalized center/width [B,32,2]. Both normalization and FP64 certification consume base geometry and centers; grouped graph node displays two distinct operations, not serial computation. Broadcast and concatenate to [B,C,32,34]; shared 34→32→2 with GELU then Tanh; scale the two normalized outputs by certified per-window caps (broadcast across C), add offsets to the original geometry and update all six fields. `g.out` and `g.res` expose the same reference geometry, not two computations. Leftmost left and rightmost right boundaries fixed, K stays 32. Local window sketches and curves are illustrative, not checkpoints, not numerically certified example values.

## Regression results

- Module 1: 5 graph nodes, 4 edges, 19 text labels; PASS_WITH_WARNINGS; 0 errors; warnings: Font fallback: Times New Roman -> Tinos. Width 496 pt, height 174 pt.
- Module 2: 10 graph nodes, 11 edges, 33 text labels; PASS_WITH_WARNINGS; 0 errors; warnings: Font fallback: Times New Roman -> Tinos. Width 496 pt, height 210 pt.
- Module 3: 10 graph nodes, 11 edges, 36 text labels; PASS_WITH_WARNINGS; 0 errors; warnings: Font fallback: Times New Roman -> Tinos. Width 496 pt, height 240 pt.

18 previous automation unit tests rerun successfully. All three final figures were rendered at 300 dpi and inspected; 96 dpi physical-width previews are provided for visual review. Original older drawings inspected as comparison. V2 improves physical size discipline, explicit ports, route checks, and compact scientific representation; old diagrams remain useful as teaching figures, and this comparison does not establish an objective aesthetic ranking. The new visual layer uses English Times New Roman declarations; actual render uses Tinos. No font files distributed.

## Findings and reusable improvements

- Automatic shortest/penalized routing can overlap unrelated lines in a densely shared geometry graph. First module-3 draft failed with an unrelated-wire overlap and crossing warnings. Use graph grouping only for operations with the same real dependencies; explicitly label the two computations, preserve all outputs and reference bypass. Explicit outside route plus re-audit is preferable to pretending every graph is optimally auto-routed.
- Label bounding checks caught edge-case overflow in module 1 and 2. But an SVG text-vs-shape touch inside a custom glyph may not be detected by the current validator: visually inspect it, increase padding, rerender. The validator's PASS does not certify arbitrary geometry, fonts, arrow junction semantics or scientific content.
- Prefer hybrid composition for non-rectangular scientific mechanisms: validated graph skeleton, semantic vector layer within fixed node bounds/ports, then validate final SVG/manifest and inspect the actual render at intended column width. Do not replace geometry with generic rectangles just to satisfy the composer. Do not add or remove scientific paths to improve aesthetics.
- Explicitly distinguish shape/metadata dependency (e.g., count only) from tensor-valued feature dependency. Bundle-level shape contracts need a written inventory of fields; same-shaped tensors are not necessarily interchangeable. A source may expose multiple ports for the same value if identified as such.
