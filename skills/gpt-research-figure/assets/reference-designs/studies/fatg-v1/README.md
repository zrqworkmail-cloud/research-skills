# FATG-Mamba: reference-to-component design studies

17 independently editable SVG component proposals for FATG-Mamba v1 E4/E5, based on source-checked contracts from the preceding regression. Not a completed architecture figure or third-party figure crop. Proposed role colors and layouts use V2; use the links below to view the actual references. Mathematical paths retain source in data-tex attributes. Actual preview fonts Tinos and STIX Math. No fonts bundled. All token counts shown in grids are schematic unless stated; window examples use the prior synthetic geometry file, not checkpoint output. 240 x 142 pt per specimen; 496 pt atlas width. Source-gallery approved WEBP located via AgentHub and GitHub but the binary preview transport did not render it; only its recorded style description is available.

## Reference figures inspected

- [PatchTST Fig. 1](https://arxiv.org/pdf/2211.14730#page=4)
- [Mamba Fig. 3](https://arxiv.org/pdf/2312.00752#page=8)
- [HDMixer Fig. 2 and 3](https://ojs.aaai.org/index.php/AAAI/article/download/29155/30185#page=3)
- [TimeMixer Fig. 1](https://arxiv.org/pdf/2405.14616#page=4)
- [CVPR-Figure Module Detail](https://raw.githubusercontent.com/ChizkiyahuOhayon/CVPR-Figure/main/assets/gallery/module-detail.png)
- [CVPR-Figure Attention Tokens](https://raw.githubusercontent.com/ChizkiyahuOhayon/CVPR-Figure/main/assets/gallery/attention-tokens.png)
- [CVPR-Figure Pipeline](https://raw.githubusercontent.com/ChizkiyahuOhayon/CVPR-Figure/main/assets/gallery/pipeline-4stage.png)
- [FigGenie AI](https://raw.githubusercontent.com/Sleepy-Avacado/FigGenie-paper-diagram-skill/main/skills/figgenie-paper-diagram/references/ai/model-architectures.md)

## Component mapping

### 01 Multivariate History
- Source: PatchTST Fig. 1(a); TimeMixer Fig. 1
- Transfer: Independent waveform rows, consistent channel axis
- Contract: Input [B,96,C]; post-RevIN if enabled; shown curves illustrative.
- File: `01_multivariate_history.svg`

### 02 Overlapping Patch Extraction
- Source: HDMixer Fig. 3; PatchTST Fig. 1
- Transfer: Aligned point samples and rectangular windows; exact stride
- Contract: First three patches have 4 samples, stride 1; partial excerpt; no padding.
- File: `02_overlapping_patch_extraction.svg`

### 03 Shared Patch MLP
- Source: Mamba Fig. 3; PatchTST Fig. 1
- Transfer: Trapezoid only for dimension change; activation as circle; shared weights
- Contract: Linear 4 to 32, GELU, Linear 32 to 32, weights shared over all patches and channels.
- File: `03_shared_patch_mlp.svg`

### 04 Base Token Sequence
- Source: CVPR-Figure Attention Tokens; PatchTST Fig. 1
- Transfer: Token strips arranged by channel and time; persistent blue provenance
- Contract: Base tokens Z [B,93,C,32]; each cell denotes one 32-D token; not 32 raw points.
- File: `04_base_token_sequence.svg`

### 05 Base Center Grid
- Source: HDMixer Fig. 3; original coordinate glyph
- Transfer: Point centers and a separate count-only dependency, not feature values
- Contract: Coordinates c_i=i+1.5, i=0,...,92, from fixed P/stride and N0=93.
- File: `05_base_center_grid.svg`

### 06 Cross-Channel Statistics
- Source: HDMixer Fig. 2; original tensor reduction
- Transfer: Explicit axis-oriented reduction and concatenated mean/std vectors
- Contract: At each base patch, reduce over C; mean/std both D=32, concatenate to 64.
- File: `06_cross_channel_statistics.svg`

### 07 Position-Conditioned Features
- Source: CVPR-Figure Pipeline 4-stage
- Transfer: Parallel feature and position paths meet at a visible addition
- Contract: Summary Linear 64 to 32; relative centers Linear 1 to 32; broadcast position across batch.
- File: `07_position_conditioned_features.svg`

### 08 Learned Queries and Cross-Attention
- Source: CVPR-Figure Attention Tokens; FigGenie AI
- Transfer: Colored source tokens flank a narrow attention region; outputs follow queries
- Contract: Learned Q [32,32] expands to [B,32,32]; F supplies K and V [B,93,32]; four heads; output [B,32,32].
- File: `08_learned_queries_and_cross_attention.svg`

### 09 Two Geometry Scores
- Source: CVPR-Figure Module Detail; Mamba Fig. 3
- Transfer: Projection to paired output strips; avoid generic long text blocks
- Contract: Linear 32 to 2; slope and overlap logits for each of 32 queries; zero initialized head.
- File: `09_two_geometry_scores.svg`

### 10 Right-Boundary Advancement
- Source: HDMixer Fig. 3; original FATG geometry
- Transfer: Same-coordinate windows and measured right-boundary step
- Contract: Three actual synthetic windows from 32; d^R is distance between consecutive right edges, not width.
- File: `10_right_boundary_advancement.svg`

### 11 Left Step and Width Recurrence
- Source: HDMixer Fig. 3; original FATG geometry
- Transfer: Aligned window bars; bracket for width and separate left-step measure
- Contract: Left advance beta times previous width; new width = previous width - left advance + right advance.
- File: `11_left_step_and_width_recurrence.svg`

### 12 Temporal Context per Channel
- Source: HDMixer Fig. 2; original tensor reduction
- Transfer: Long token rows collapse along time while channel identity remains
- Contract: Temporal mean over N0=93, preserves C and D=32; not channel mean or local context.
- File: `12_temporal_context_per_channel.svg`

### 13 Geometry-Conditioned Concatenation
- Source: HDMixer Fig. 2; CVPR-Figure Pipeline
- Transfer: Parallel tensor strips converge along feature axis; show replicated positions
- Contract: Broadcast context across K=32 and normalized center/width across C; concat 32+2=34.
- File: `13_geometry_conditioned_concatenation.svg`

### 14 Shared Offset Head
- Source: Mamba Fig. 3; CVPR-Figure Module Detail
- Transfer: Compact projection blocks and circular activation; two signed outputs
- Contract: Shared Linear 34 to 32, GELU, Linear 32 to 2, Tanh; not actual offsets until scaled by caps.
- File: `14_shared_offset_head.svg`

### 15 Certified Offset Box
- Source: HDMixer Fig. 3; original FATG safety-box glyph
- Transfer: True Cartesian allowed displacement domain with actual point and zero center
- Contract: Local certified example: per-window left/right cap from source-replicated FP64 test; not checkpoint output.
- File: `15_certified_offset_box.svg`

### 16 Scale Offsets and Update
- Source: CVPR-Figure Module Detail; Mamba Fig. 3
- Transfer: Circle operators with explicit cap input and visible reference bypass
- Contract: Broadcast caps across C; multiply Tanh outputs by cap; add to reference boundaries; recompute all six fields.
- File: `16_scale_offsets_and_update.svg`

### 17 Channel-Wise Geometry
- Source: HDMixer Fig. 3; original FATG before/after
- Transfer: Reference and two channel rows on one time axis; no magnified fake changes
- Contract: All 32 windows plotted with identical scale; fixed first-left and last-right; synthetic data, not a checkpoint.
- File: `17_channel_wise_geometry.svg`

## Reproduce
`python build_glyphs.py` (numpy, matplotlib, cairosvg, Pillow). This is a design review sample, not a verified final full model figure. Do not blindly join samples; remove panel headings and source footer, fit topology, check scientific connections, fonts, actual column width, and final rendering.