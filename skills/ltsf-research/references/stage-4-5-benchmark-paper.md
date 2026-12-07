# Stage 4–5：受控选参、全矩阵主表与论文交付

## Stage 4：TFB 受控选参与多领域全矩阵主表

1. **受控超参选择（仅限架构封板后）**：
   - 在 `tfb-protocol.md` 规定的 **≤8 组固定网格**内，只调 🟡 通用超参（如 `d_model × dropout × lr`），🔵 主干专属默认锚点保持锁死。
   - 用同一固定 seed 跑完网格后，**脚本自动按 `val.mse`（复核逐元素精确口径 `val_diagnostics.element_mse` 以剔除尾批加权噪音）选第 1 名**（严禁看 `test.mse`）；建议同一数据集的 4 档预测步长共用 1 套选定超参。
2. **多领域全矩阵主表**：
   - 覆盖标准基准：`ETTh1, ETTh2, ETTm1, ETTm2, Weather, Electricity, Traffic` × `H ∈ {96, 192, 336, 720}` × 3 种子。
   - 至少包含一组统一短窗主表（`L = 96`）与一组长窗优势表（`L = 336` 或 `512`），与 TFB 官方 PatchTST / TimeMixer / iTransformer / DLinear / S-Mamba / MambaTS 逐格对齐。
   - 同步记录效率指标：总参数量、峰值显存、单 epoch / 推理耗时。
3. **强制审计**：全表完成后运行 `research-result-audit`，核验零协议混表、零缺格、最优**加粗**、次优下划线、相对变化率 `(current - baseline) / baseline * 100%`。

## Stage 5：可视化、论文写作与投稿自审

- **核心图表（联动 `figure-designer`）**：
  - Fig.1 动机图（用真实实验对比直击痛点，如主干×细粒度协同崩塌现象）；
  - Fig.2 整体架构图（1 对 1 映射方法模块与挑战）；
  - Fig.3 机理/消融图（相关性、门控/选择分布、跨窗口或超参敏感性平滑曲线）。
- **论文撰写与审计（联动 `intro-drafter` / `paper-writer` / `pre-submission-reviewer`）**：
  - 所有表格与图表数字 100% 溯源到本地 `metrics.json`；
  - 如实说明方法局限、负结果与适用边界（短窗 vs 长窗、小数据 vs 大数据）；
  - 打包匿名复现脚本、精确命令与数据哈希清单。
