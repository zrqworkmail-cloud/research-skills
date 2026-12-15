# gemini · Portable Figure 1

若有获授权的原图，先分别列页面区域、边界和文字，再与正文核对科学方向。不要读取或依赖专用私有提示词；将视觉观察写回共享规格，输出活字而非栅格化图像。

## 共同规约

1. 从本目录返回上一级，先读 SKILL.md、policy.json、references/spec.md。独立填写 assets/ledger.md，按顺序读 references/1-geometry.md、2-ink.md、3-proof.md，教学图另读 4-teaching.md，所有入口交稿前回查 5-transfer.md。实验或表格先核 references/6-experiments.md，按 7-experiment-layout.md 和 8-tables.md 的准则生成及校验。架构图先读 references/9-architecture.md，先固定语义和延迟、再针对各宽度画图。轨迹、分量关系和图表核对另读 10-traces.md。序列变换、同心标记和多指标胜场先读 references/11-indexing.md，逐格核来源、层序和分母。 结果表、印刷复核和组件细节再查 references/12-publication.md、13-print-checks.md、14-visual-parts.md。
2. 不改变科学事实、使用权、预期标签或冻结的布局门槛。优先保留精确的输入规格；不要按接口改配色、覆盖权重或换字体。实际来源、许可、字体替换与未核验项要写明。
3. 入口只是本地配置，不调用模型。不能运行时按无工具路径。可运行时在上一级目录执行下列命令。静态报告无实测时会显示 incomplete。

~~~sh
python scripts/tablebook.py assets/run-example.json --switches assets/switch-example.json --entry gemini --out gemini-pages
python scripts/architecture.py assets/network.json assets/network-85.json --entry gemini --out gemini-graph
python scripts/draw.py assets/template.json --entry gemini -o gemini-example.svg
python scripts/audit.py assets/template.json --truth assets/template-truth.json --svg gemini-example.svg --mm 85 178
~~~
