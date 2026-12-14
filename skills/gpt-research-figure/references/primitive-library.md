# 科研图元库 V2（第3阶段）

## 使用方法

先读 `assets/style-tokens.json`，再查 `assets/primitives/index.json`。按组件 ID 选择对应独立 SVG；源文件中的文字与形状均可编辑。索引提供类别、宽高（最终印刷 pt）、端口名称、坐标、方向、数据种类、科学语义和示例性质。图元中的端口坐标以其自身 viewBox 左上角为原点。嵌入 SVG 时统一比例与坐标变换，连线终点使用变换后的端口坐标，不连接外框中心，不将端口数据类型当成完整张量形状验证。箭头接入端口之前仍需核对来源、形状、广播、数学运算与残差关系。

| 类别 | 数量 | 用途 |
| --- | ---: | --- |
| 01_network | 25 | 网络层、投影、注意力、约束 |
| 02_tensor | 11 | 基础 Token、向量、矩阵、通道、几何量 |
| 03_operator | 6 | 数学运算节点 |
| 04_transform | 6 | 形状变换的精确小示例 |
| 05_time_series | 4 | 示意时序、多通道、多尺度、趋势/残差 |
| 06_geometry | 8 | 窗口、边界、锚定、位移、采样 |
| 07_connection | 7 | 数据/控制流、分支、残差、交叉与分区 |

图元库不是整图模板。矩阵格数、窗口位置、示意曲线不代表训练结果；标签为 Schematic / Example 的组件在用于实际模型时按真实源码重绘或保留清楚的示意标注。窗口数量、覆盖、重叠以及安全盒约束必须依据当前版本核验。颜色是语义角色，允许按当前图的语义改色而不是锁死模块颜色。Q/K/V 来源必须明确，Concat 轴和矩阵乘法顺序必须真实。无端口的注解图元不能作为计算节点连接。不要把组合图元的外部端口当成内部每条路径已验证。

## 再生与审查

在 Skill 根目录运行 `python scripts/build_primitives.py`，只依赖 Python 标准库和本地 style-tokens.json。生成单独 SVG 与 index.json。端口范围、SVG XML 解析和 ID 唯一性在生成时校验；每张图最终仍须渲染检查文字、箭头、缩印、科学正确性。SVG 的英文首选 Times New Roman，可兼容 Tinos、Liberation Serif；缺失字体应披露，不分发字体文件。中文仍按原规范使用思源黑体，复杂数学公式采用专业引擎。

独立图元已与十套 V2 架构模板配合使用；参见 `references/template-library.md` 和 `assets/templates/index.json`。已提供声明式 DAG 组装与配对 SVG/manifest 审查工具，见 `references/automation.md`；不保证任意拓扑的全局最优布局或完整科学验证。
