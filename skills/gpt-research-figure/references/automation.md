# V2 自动组装与质量审查（第五阶段）

先核验科学结构、真实张量形状、符号与端口，再用 V2 图元和模板。自动组装使用声明式图结构，不从源码猜测计算图。仅在适合结构化节点/连线的论文图中使用；复杂数学、精确时间轴、非规则图仍可手工编排 SVG。

## 使用方式

依赖 Python 3.10+、Pillow、fontconfig (`fc-match`)；PNG 导出另需 CairoSVG。字体由环境提供，不随 Skill 分发。运行位置不限（下列路径相对 Skill 根目录）：

```bash
python scripts/compose_figure.py assets/examples/residual.json /tmp/residual.svg
python scripts/validate_figure.py /tmp/residual.svg --report /tmp/residual.report.json
python scripts/render_figure.py /tmp/residual.svg /tmp/residual.png --dpi 300
python scripts/test_automation.py
```

- `compose_figure.py` 输出 SVG 及同名 `.manifest.json`；保留成对文件。自动图布局在 DAG 上按拓扑深度分层，层内按输入顺序排列；复杂结构/循环可为所有节点提供 `x,y`，不能只指定部分坐标。布局不足时扩大版面或拆子图，不缩小字体。宽高单位为最终印刷 pt。
- `validate_figure.py` 审查由本组装器生成的 SVG + manifest（不声称能审查任意第三方 SVG 或旧固定模板）。输出 PASS / PASS_WITH_WARNINGS / FAIL、错误/警告/字体替换/人工检查项目；有错误时非零退出。修改图后应重新组装并复查，manifest SHA256 用于发现 SVG 变更，不是防恶意篡改的数字签名。
- `render_figure.py` 先执行审查，有错误停止，再按 SVG 的物理尺寸与 DPI 生成 PNG。警告不等于通过人工审查。检查 PNG 在目标栏宽、100% 和灰度时的实际表现；字体测量是 Pillow/fontconfig 的估计，不能代替最终渲染的字形与精确公式检查。

## 输入契约

JSON 顶层：`title`、`nodes`、`edges`、`external_inputs`，可选 `width_pt` / `height_pt`。节点 `id` 唯一、`primitive` 必须在图元索引内，或用 `label` 声明自定义短标签块（`role` 为 V2 色板角色；可选 `w,h,size_pt,ports`）。自定义端口包含 `name,x,y,direction,kind`，可选 `side`（left/right/top/bottom）；输入端口只允许一个驱动，未连接的输入明确列在 `external_inputs`。普通自定义块默认左右各一个 tensor 端口。固定图元保持其实际尺寸和端口。颜色、标签覆盖需自定义块或先合法重建原图元，不以缩放强行适配。

`shapes` 可将端口名映射到明确的轴列表，如 `["B","N","D"]`；相连端口两边都声明时要求字面相同，不自动执行广播、形状推理、符号代换或数学证明。需要转换时显式声明转换块及其前后形状。`context-dependent` 端口只用于必须人工确认的类型。边 `src`/`dst` 为 `node.port`，可选 `auxiliary`（虚线语义必须在最终图例说明）和 `via`（逃逸端口之间的正交中间点；不通过自动寻路，仍须审查）。同一输出可扇出；真实共享分叉加点，与交叉区分。

示例 `assets/examples/residual.json` 和 `assets/examples/cross_attention.json` 都是示意拓扑，Token 格数不是实际维度。当前自定义标签仅支持单行，中文与英文混合标签需拆分或手工排版，英文 Times New Roman、中文思源黑体；字体缺失时明确披露兼容替代。公式引擎与手工绘图规范不变。

## 检查范围与边界

正交可见网格搜索以路径长度、转弯和已有路径冲突惩罚选择路线；节点及保留标题/页脚区域视为障碍。无法找到路径则报错，复杂网络不保证全局最优、无交叉或符合全部审美规则。检查节点边界/间距、声明的端口类型与形状、连接方向与端点、实际 SVG 路径对应、线段进入无关节点/文字、无关线段重叠、部分线段交叉（警告）、字号、文字碰撞/裁切、调色板、物理尺寸、文件哈希；不推断语义、数学或真实训练结果。自动检查不包括任意 SVG 曲线路径/图形的精确相交、完整字形覆盖、专业公式解析、全局美观评分、所有线宽及复杂图例。旧模板需手工检查，或先转换为此 JSON 契约。检查报告必须如实披露这些边界。

测试 `test_automation.py` 包含 18 个用例（残差、Cross-Attention、独立避障、确定性及故意错误），运行结果以实际执行为准。第六阶段已完成 FATG-Mamba v1 E4/E5 的模块一至三绘图回归，参见 `references/regression-fatg-v1.md`。不得将通用示例当成真实模型图。

## 实战后的混合工作流

复杂科学图不要强制压成通用矩形流程图。先组装并审查真实计算图，保留节点 ID、尺寸、端口、边和形状契约；再以源代码约束定制可编辑科学图元。若语义图元由受控脚本替换，保留初稿审查报告并对最终 SVG/manifest 重新审查；不得手工改哈希来掩盖未经检查的修改。必要时用 `via` 或科学上等价的功能分组消除交叉、重叠；组内独立计算及各自输入输出须明确。区分形状/计数依赖与张量值依赖，复合几何包必须列出字段，多个同值输出端口必须注明同源。当前审查对自定义图元内部文字与形状的接触/遮挡覆盖有限，必须实际渲染复核并调整。案例只用于回归，不假设所有模型都适用同一固定布局。
