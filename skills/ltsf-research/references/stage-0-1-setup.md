# Stage 0–1：立题排雷与干净底座冻结

## Stage 0：问题定义与顶会文献排雷

- **行动**：
  1. 调用 `deep-research` 冻结 2–3 个可回答的 RQ，必须同时检索**主流推进流派**与**批判/反面证据**（如调优固定基线反杀复杂模块、短窗过拟合分析）。
  2. 调用 `tech-paper-template` 定位论文类型（Technique vs New Problem），填完 7 格逻辑骨架并通过四项自洽检查（`Limitations → Key Idea → Challenges → Modules → Contributions`）。
- **准出门槛**：形成带一手核验引用的调研文档与逻辑自洽的论文骨架（落盘至项目 `docs/research/`）。
- **防坑提醒**：绝不凭模型名字或直觉拍脑袋加模块；凡是近期顶会已证伪的路径（如短窗纯连续可微边界），直接记录避坑不再重踩。

## Stage 1：干净基线与协议冻结

- **行动**：
  1. 建独立干净仓库（与历史试验仓彻底物理隔离），实现最小可运行单尺度基线 `B0`。
  2. 接入 `tfb-native` 训练与评估壳子（细则见 `tfb-protocol.md`），确保运行目录含完整配置指纹防覆盖。
  3. 依据 `parameter-governance.md` 创建项目专属 `docs/audit/PARAMETER_GOVERNANCE.md`，并在项目 `AGENTS.md` 添加强引用。
  4. 调用 `research-experiment-design` 跑通单元测试与基线锚点。
- **工程必检项（开跑前）**：
  - CPU 单元测试全绿（含维度、通道独立性/等变性、零数据泄露、运行目录防碰撞）。
  - 1-step CUDA 前向 + 反向冒烟通过（输出有限、全部可训练参数梯度非空且有限）。
- **准出门槛**：干净单尺度基线 `B0` 在代表数据集上跑出可复现 3 种子基准分，参数治理表已冻结。
