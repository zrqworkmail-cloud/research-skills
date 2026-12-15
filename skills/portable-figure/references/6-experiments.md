# 6 · 实验图表：先锁比较口径

这一章不需要特定模型或服务。别先问“画哪种图”，先写下想证明的那一句话、比较对象、数据划分、独立单位，和反例会长什么样。材料不足，用清晰标记的 synthetic 模板演示版式，不给用户补一条“像真的”曲线。

## 最短入口

- 主结果、删换组件、收敛、预算和热图：读本章与 [组件参数](7-experiment-layout.md)；要排表再读 [表格](8-tables.md)。
- 格式：一份 runs.schema.json 对应一个固定数据集、一个协议、一个划分；另一份 diagnostics.schema.json 只覆盖单次拟合曲线、描述性消融和成对小矩阵。它们是不同任务，不能合并成一次拟合。模板 assets/run-blank.json 故意不合格，用来规划；复制 assets/run-example.json 或 assets/diagnostics-example.json 改成完整记录。JSON Schema 只验结构，必须再过 Python 语义检查。
- 已有 Python 3.10+ 时从本目录运行，目标路径必须不存在：

~~~sh
python scripts/experiments.py assets/run-example.json --gallery --out study
python scripts/experiments.py assets/diagnostics-example.json --out checks
python scripts/draw.py study/85mm/MSE-gain.json --entry generic -o gain-copy.svg
python -m unittest discover -s tests
~~~

第一条默认每种指标各画覆盖表、真实间距的多长度图、成对改善图；共同硬件台账齐全才画成本图。--gallery 额外放入固定的独立合成图样，永远不是传入数据的结果。第二条生成逐轮损失、正负消融、双热图。各自有 85、160、178 mm 三个独立版；--mm 85 可只做一版。程序返回 0 表示静态生成，1 表示至少一视图缺条件或过密、详见 manifest.json，2 表示输入或写入失败。返回 0 不是图稿或统计验收，必须另做实渲与语义核验。

## 一行是谁

**先锁表，再加数字**。由计划产生 method × horizon × seed 所有组合，不从“成功文件列表”倒推母集。方法、数据版本、切分范围、缺失掩码、窗口跨步、指标实施和预测源文件证据另存受控台账。开放示例只能用自造数据。正式结果不随模板公开。

| 输入 | 口径及拒收条件 |
|---|---|
| origin | kind 为 synthetic、owner 或 published；citation 给可查出处，rights 记录使用权与改动。印刷值不是原始逐种子记录。只有图片时可研究视觉结构；不得从曲线或色阶反推出逐点置信度。 |
| dataset、protocol | id 锁流程，splitKey 锁实际样本或时间边界，split 只能 train / validation / test 之一。history、timeUnit、targets 分开写；96 步不必然等于四天。selection 仅 fixed 或 validation。不能用测试曲线调参、早停或挑最好 seed。 |
| transform 与评价 | transform 记录去均值、归一化和是否逆变换；fitSpace 可训练集拟合、仅可见历史或不拟合；metricSpace 是 native / normalized / standardized。reduction 为 micro-elements、macro-windows 或 macro-channels。有效元素先求总误差再除总数，不等于先按窗平均；只有窗评估有效性相同才可等同。 |
| horizons、seeds | 上升的步长、唯一的计划种子。脚本只适合真正按 seed 分块的独立拟合：一个模型一个 H 一个 seed 一个拟合 run。一个多输出拟合同时产生多个 H、共享预训练、重采样/重复切分的相关设计，另写依赖表和分层分析，不要伪造多个 run 来强行套用。 |
| methods、metrics | 首行唯一 reference；其它 candidate、ablation。config 要能溯到代码、容量和训练设置。每个指标必须给 id、min / max、原单位与显示精度。已知 MSE、MAE、RMSE、MIS 越小越好，Accuracy、F1、R2 越大越好；Accuracy / F1 用 [0,1] 而非百分数。结果中所有指标列都要声明，不允许只保留赢家。 |
| scores | 每行有 method、horizon、seed、protocol、唯一 run、status、values 和 reason。成功 ok：全指标为有限数、原因 null。failed / missing / not-run / inapplicable：必须有原因，指标全部 null。未知不是零。原出处若同一行部分指标可用，另按各自可验证协议拆出并保留完整缺失台账；不要补值。 |
| inference | pairing 解释相同数据和分组是如何配对的。descriptive 优先；paired-t95 只在独立的种子间差值近似正态可辩护时启用，normalDifferences 是责任声明而非自动验证。只有均值和 SD、未配对，或重复为同一权重的多条路径时不要生成该区间。 |
| hardware 和 costs | 可都不报（null、[]）。可比时统一 id、设备/软件版本、精度、批量、H、预热次数、同步前向的每批毫秒与重复次数；每个方法保留全部原始 elapsedMs，参数量按个数，峰值内存用 MiB。一个耗时重复不是一次独立训练。硬件、精度或样本长度不同则拆图。 |

脚本校验的是**声明的一致性**，看不出错填元数据、漏掉真实失败或同权重换名。交稿前用运行 ID、模型工件、输入样本清单、步数和复现实验协议逐个抽对。如输入来源含表题、图内标签与正文，先调用 diagnostics.consistency 独立核三者。两处一致也不能“投票消掉”一处矛盾，标 source-conflict 并保留读法。

## 汇总和误差线

1. 全计划数为 N。展示有效 n/N 与原因。逐行 mean 为可用值等权均值，SD 是样本标准差（n−1）；n=1 只给点，不写 SD=0；n=0 为 NA。SD 是拟合离散程度，不是均值标准误 SD/√n。min–max、10–90 分位、后验可信带、预测区间、置信区间和截断线均不可互换。
2. 越小越好的指标用 d = 参考 − 候选；越大越好反向。d>0 表示候选更优。对同一 H 取可交集的种子，先逐对求差，不能用两个样本集合各自的平均差替代；图上标齐 pair 数。组合方法不等于单因子消融；同时改宽度、优化器和训练长短时，结论只指整个配置。
3. 默认先在同一种子内等权平均**全部预注册 H**，再对完整种子块取均值；一块缺一个 H 就不把这块放进宏均值，并保留缺项标记。若需元素加权，先核分母和单位，另出表。四个 H × 三个种子不是十二个独立 seed；共享滑窗、相邻时间、通道或同权重下 100 个候选都不能冒充训练重复。
4. 成对均值的双侧 95% t 区间：d̄ ± t(0.975, n−1) × SD(d) / √n。仅在完整、n≥2、差值有变化且假设可辩护时给。n 小时展示各对，明确不稳定；小样本也不保证差值正态。相同差值时本工具不画伪精确须线。多行均为逐行未校正区间，不据此加星；要做联合主张，预先指定检验族、对照、校正和方向。单一长序列的时间重采样只说明该数据的波动，须另定义合理的时间块和相关性假设。
5. 证据不足时用描述版，必要时不画。尤其不要从逐组 SD 倒推配对差的 SD；缺协方差就缺信息。多个模型共享同一初始化、一个预训练多次微调、同一个划分多次解码时要给出嵌套层级，不能在这套简单模型里冒充独立。

## 依据与边界

- [NIST：两个均值之差与成对区间](https://www.itl.nist.gov/div898/handbook/prc/section3/prc312.htm)、[t 分位数](https://www.itl.nist.gov/div898/handbook/eda/section3/eda3672.htm)。脚本用正则化不完全贝塔函数和二分法求 0.975 分位；核验多个自由度与直接手算。
- [NeurIPS 论文检查表](https://neurips.cc/public/guides/PaperChecklist)：报告实验设定和不确定性来源。提交时另读目标会议当年的具体规范。
- 这里的字号和栏宽是内部校样门槛，不宣称属于某一刊物。没有工具时照样保留台账、公式、横纵轴范围、明确缺口和可复制的 SVG/表源码，标注未执行。
