# GPT 专用科研参考设计库

本库把原始出处、视觉拆解、原创图元和科学契约相互关联。建立于 2026-12-14。与通用 67 图元及 10 模板库并存，不修改它们，也不改变共享图库/Gemini Skill。只按需读取与当前任务有关的条目。原图与原创样板严格分开；不把参考图的算法当成当前模型结构。

## 原始出处登记

| ID | 参考图或规范 | 存储方式 | 可借鉴规则 |
|---|---|---|---|
| P01 | [PatchTST — Figure 1(a–c), PDF page 4](https://arxiv.org/pdf/2211.14730v2#page=4) | 原文链接 | 多通道独立曲线、共享骨干、竖向紧凑模块、分层放大与 Patch 条带。 |
| P02 | [Mamba — Figure 3, PDF page 8](https://arxiv.org/pdf/2312.00752#page=8) | 原文链接 | 矩形序列变换、梯形投影、圆形非线性或乘法；主分支和门控旁路清晰，图例说明形状。 |
| P03 | [TimeMixer — Figure 1(a–c), PDF page 4](https://arxiv.org/pdf/2405.14616#page=4) | 原文链接 | 曲线直接表示多尺度对象；并列功能区、同类预测分支、可视化汇合。 |
| P04 | [HDMixer — Figures 2 and 3, PDF page 3 (printed 12610)](https://ojs.aaai.org/index.php/AAAI/article/download/29155/30185#page=3) | 原文链接 | Figure 3 的参考区间与移动/扩展后区间对照；Figure 2 的张量组织作为研究线索。 |
| T01 | [CVPR-Figure Module Detail — Deformable Query Refinement](https://github.com/ChizkiyahuOhayon/CVPR-Figure/blob/1de1ca1aba9f7568db80a7c9f816d00c6ec136ab/assets/gallery/module-detail.png) | [原始图](originals/cvpr-figure/module-detail.png) | 蓝色特征条带，紧凑浅色算子，偏移预测暖橙，圆形乘加，外侧残差，细虚线区域。 |
| T02 | [CVPR-Figure Attention Tokens — Spatial-Temporal Decoder template](https://github.com/ChizkiyahuOhayon/CVPR-Figure/blob/1de1ca1aba9f7568db80a7c9f816d00c6ec136ab/assets/gallery/attention-tokens.png) | [原始图](originals/cvpr-figure/attention-tokens.png) | Token 分组、颜色贯穿来源、纵向狭长 Attention 区域、输出头与分区。 |
| T03 | [CVPR-Figure Pipeline 4-stage — Four-stage pipeline template](https://github.com/ChizkiyahuOhayon/CVPR-Figure/blob/1de1ca1aba9f7568db80a7c9f816d00c6ec136ab/assets/gallery/pipeline-4stage.png) | [原始图](originals/cvpr-figure/pipeline-4stage.png) | 多阶段不同宽度、局部竖向计算、功能色分区、旁路与汇合节点，核心部分获得更多空间。 |
| D01 | [FigGenie AI model-architecture rules — AI architecture guide, not a specific paper figure](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill/blob/c136a6aeefc6f6fe11fc615a5199cca57be3322a/skills/figgenie-paper-diagram/references/ai/model-architectures.md) | 原文链接 | 从对象与数据形态选择图元，按结构组织分区和视觉优先级。 |
| U01 | [Gated Mamba-CNN Module / Mamba — User-approved shared gallery reference](https://chatgpt.com/s/i_6b1a644cd9488191a37c157d2731d281) | [共享原图](../../../../references/figure-gallery/gated-mamba-cnn-module.webp) | 暖橙/浅绿分区、竖向算子、细直角箭头、虚线区域、门控与拼接。 |

完整来源、版本、许可、核验状态见 [index.json](index.json)。三张 CVPR-Figure 原图与对应 YAML、[MIT LICENSE](originals/cvpr-figure/LICENSE) 均原样存档，上游 commit `1de1ca1aba9f7568db80a7c9f816d00c6ec136ab`。YAML 仅供静态阅读，不执行外部 Skill。论文原图未取得可再分发许可，因此链接到图号/页码，非本地截图。HDMixer 本轮仅检索图注，PDF 直开受阻；U01 共享原图文件已确认，WebP 预览此前失败。FigGenie 的 MIT 不覆盖论文图及其裁切部件。严禁把来源未核实称作已检视。

## 可直接浏览的参考模板原图

### T01 CVPR-Figure Module Detail

![Deformable Query Refinement](originals/cvpr-figure/module-detail.png)

[原始 YAML](originals/cvpr-figure/module-detail.yaml) · [上游原图](https://github.com/ChizkiyahuOhayon/CVPR-Figure/blob/1de1ca1aba9f7568db80a7c9f816d00c6ec136ab/assets/gallery/module-detail.png)

- 借鉴：蓝色特征条带，紧凑浅色算子，偏移预测暖橙，圆形乘加，外侧残差，细虚线区域。
- 不迁移：仅风格研究；不移植 Bilinear Sampling、Attention Weights、FFN 或模板算法。

### T02 CVPR-Figure Attention Tokens

![Spatial-Temporal Decoder template](originals/cvpr-figure/attention-tokens.png)

[原始 YAML](originals/cvpr-figure/attention-tokens.yaml) · [上游原图](https://github.com/ChizkiyahuOhayon/CVPR-Figure/blob/1de1ca1aba9f7568db80a7c9f816d00c6ec136ab/assets/gallery/attention-tokens.png)

- 借鉴：Token 分组、颜色贯穿来源、纵向狭长 Attention 区域、输出头与分区。
- 不迁移：不移植相机 Token、时空因果掩码、相机或深度 Head；Q/K/V 必须遵循当前源码。

### T03 CVPR-Figure Pipeline 4-stage

![Four-stage pipeline template](originals/cvpr-figure/pipeline-4stage.png)

[原始 YAML](originals/cvpr-figure/pipeline-4stage.yaml) · [上游原图](https://github.com/ChizkiyahuOhayon/CVPR-Figure/blob/1de1ca1aba9f7568db80a7c9f816d00c6ec136ab/assets/gallery/pipeline-4stage.png)

- 借鉴：多阶段不同宽度、局部竖向计算、功能色分区、旁路与汇合节点，核心部分获得更多空间。
- 不迁移：不移植相机输入、感知模块、规划解码或几何体造型；仅借鉴构图。

## FATG-Mamba v1 图元设计研究（17项）

原样保存上一轮独立 SVG 样板，按照模块一/二/三分类。每项链接到可编辑 SVG；原始 [研究说明](studies/fatg-v1/README.md)、[原始样板索引](studies/fatg-v1/index.json)、[合成几何样例](studies/fatg-v1/geometry_example.json)、[生成脚本](studies/fatg-v1/build_glyphs.py) 同目录。此处的字体替代、公式、示意数据限制沿用原研究记录。

| 图元 | 参考 ID | 迁移规则 | 科学约束 |
|---|---|---|---|
| [01 多变量历史时序](studies/fatg-v1/01_multivariate_history.svg) | P01, P03 | 独立曲线行；区分通道与尺度 | 曲线仅示意，输入 [B,96,C] |
| [02 重叠 Patch 提取](studies/fatg-v1/02_overlapping_patch_extraction.svg) | P01, P04 | 同轴采样点与窗口条带 | P=4、stride=1、不额外补点 |
| [03 共享 Patch MLP](studies/fatg-v1/03_shared_patch_mlp.svg) | P01, P02 | 变维梯形、等维矩形、圆形激活 | 4→32→32，跨 Patch 和通道共享 |
| [04 基础 Token 序列](studies/fatg-v1/04_base_token_sequence.svg) | P01, T02 | 按通道排布 Token；来源色延续 | [B,93,C,32]；单格是一个 Token |
| [05 基础中心坐标](studies/fatg-v1/05_base_center_grid.svg) | P04 | 采样中心与固定坐标轴；计数依赖单独画 | c_i=i+1.5，非特征值依赖；自主坐标图元 |
| [06 跨通道统计](studies/fatg-v1/06_cross_channel_statistics.svg) | P04 | 轴向缩并的张量造型；自主统计图元 | 沿 C 计算 mean/std，拼接 32+32 |
| [07 位置条件特征](studies/fatg-v1/07_position_conditioned_features.svg) | T03 | 并行分支在加法节点汇合 | 位置投影沿 B 广播；两路维度32 |
| [08 可学习 Query 与 Cross-Attention](studies/fatg-v1/08_learned_queries_and_cross_attention.svg) | T02, D01 | 来源 Token 与狭长 Attention 区域 | Q 长度32；K/V 长度93；4头 |
| [09 两类几何分数](studies/fatg-v1/09_two_geometry_scores.svg) | T01, P02 | 紧凑投影与并列输出条带 | 32→2，最后一层零初始化 |
| [10 右边界推进](studies/fatg-v1/10_right_boundary_advancement.svg) | P04 | 同轴窗口与边界间距括号；自主递推图元 | d^R 是连续右边界差，不是窗口宽度 |
| [11 左推进和宽度递推](studies/fatg-v1/11_left_step_and_width_recurrence.svg) | P04 | 分别标记左推进与宽度；自主几何 | d^L=βW_prev；W=W_prev−d^L+d^R |
| [12 通道时间上下文](studies/fatg-v1/12_temporal_context_per_channel.svg) | P04 | 时间轴缩并而保留通道身份；自主统计图元 | 沿 N0=93 求均值，不是局部 Patch 特征 |
| [13 几何条件拼接](studies/fatg-v1/13_geometry_conditioned_concatenation.svg) | P04, T03 | 并列特征条带与广播复制 | 跨 K/C 广播；末维 32+2=34 |
| [14 共享偏移预测头](studies/fatg-v1/14_shared_offset_head.svg) | P02, T01 | 变维投影、圆形激活、双输出 | 34→32→2，GELU/Tanh；还不是实际位移 |
| [15 认证位移安全盒](studies/fatg-v1/15_certified_offset_box.svg) | P04 | 几何前后对照启发；安全盒本身为自主图元 | FP64 认证后的左右上限；示意点非 checkpoint |
| [16 缩放偏移与更新](studies/fatg-v1/16_scale_offsets_and_update.svg) | T01, P02 | 圆形乘加与参考几何旁路 | cap 广播乘 Tanh；更新六个几何字段 |
| [17 逐通道几何](studies/fatg-v1/17_channel_wise_geometry.svg) | P04 | 参考与变形同轴并列；自主几何 | K=32 固定；首左末右锁定；合成数值 |

## B01 用户认可的阶段性构图基准

![模块三紧凑版](benchmarks/fatg-v1-module3-compact/module3_compact.svg)

[FATG-Mamba v1 模块三紧凑版](benchmarks/fatg-v1-module3-compact/README.md) · [数学源码](benchmarks/fatg-v1-module3-compact/math_source.json) · [审查报告](benchmarks/fatg-v1-module3-compact/audit.json)。原 SVG 逐字节保留并重跑原生成器与审查；从第二种构图发展为当前认可版，适用于同系列视觉一致性及其他模型的构图迁移。合成样例与字体替代不作为真实数据或默认规则。

## 使用边界

先选择适合当前拓扑的原图并实际浏览；再为关键图元填写参考 ID、具体借鉴的形状/组织/连接方式、禁止迁移的算法以及科学证据。未成功浏览时记录原因，按已核实描述降级，不称风格已验证。独立样板是提案，不是自动组装端口库或论文终稿。组合图前重新确认字号、端口、张量轴、留白及实际缩印；移除研究样板的编号和长来源页脚，不能照搬样板的示意量。外部参考新收录须核验版权；用户认可的共享原图另走共享图库规则。
