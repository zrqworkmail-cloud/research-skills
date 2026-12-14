# FATG-Mamba v1 · 模块三紧凑版（用户认可的阶段性构图基准）

![模块三紧凑版](module3_compact.svg)

- 状态：2026-12-14 用户对紧凑版表示“目前看起来还可以”，随后同意作为阶段性风格基准归档；非正式论文定稿或同行评审。
- 科学范围：BNTD-v2 E4/E5，L=96，N0=93，K=32，D=32；依照先前核验的 `FATG-Mamba/fatg_mamba/bntd.py` 中 `forward` 与 `certified_budget`。合成几何样例，不是训练结果。
- 原始 [SVG](module3_compact.svg)：496×238 pt（约175×84 mm），较此前496×300 pt降高20.7%。普通标签最低6.5 pt。保留第二种构图的投影梯形、圆形激活、语义分区，并以图元12–17的组合表现整体张量、广播拼接、安全盒、实际偏移、参考旁路与窗口输出。
- 可迁移规则集中在下方三个通用规范入口。本样板不作为通用固定尺寸、拓扑或数据模板。

## 文件与复核

- [原始数学源码](math_source.json)：29个数学标签，SVG 的对应数学路径保留 data-tex。普通文字可编辑。
- [原始审查报告](audit.json)：45个普通标签+29个数学标签，14项合成数值/尺寸检查。归档前重新解压原始 `FATG_Module3_compact.zip`，执行原 `draw.py` 和 `audit_layout.py`，14/14 通过，Inkscape 74/74标签检测、无重叠/越界。复现 SVG 与用户认可原件 Git blob SHA-1 完全一致：`9271cb80f99e65f2cb0138f7396cfb31a8cb08da`；SHA-256 `23309778dd01558839cf1264e7db7f748d1c9c9846a0a573324f89bfeac69655`。
- 原始独立复现包 `FATG_Module3_compact.zip`（对话交付文件）含原生成脚本、审查脚本、原样例及预览，SHA-256 `f795d2d6789490c382f04d7cee01234682b7ce1b5de9871d81cc728be42136f0`。本目录存档 SVG、数学源码和报告，不冒称已复制完整专用生成器。通用 Skill 的已有绘图程序保持不变。
- [样例输入及17图元](../../studies/fatg-v1/README.md)：保留原图元研究，不自动视为成品端口库。
- 字体声明 Times New Roman，实测渲染 Tinos；公式为 STIX MathText 矢量路径。非规定字体的替代必须明示，不把这一例外推广为默认。
- 本案使用手工矢量编排及独立数值/标签检查，不代表通过通用 manifest 验证器，也不证明任意复杂图的科学正确、全局最优或发表质量。其他模型必须重新核验科学来源。原共享图库/Gemini 不改动。

## 迁移入口

[构图规范](../../../../references/layout-patterns.md) · [图元语法](../../../../references/visual-grammar.md) · [质量审查](../../../../references/quality-review.md) · [参考映射](../../../../references/reference-design-library.md)
