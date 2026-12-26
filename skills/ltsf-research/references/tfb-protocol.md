# TFB 与 TSLib 评测协议红线（LTSF）

## 1. TFB（PVLDB 2024）官方评测红线（正式对标默认采用）

- **多变量评估口径**：统一 Rolling 滚动评估（`stride=1`）；**测试集严禁 `drop_last=True`**（避免漏测尾批样本）。
- **数据集标准切分与行数核验**：
  - `ETTh1 / ETTh2 / ETTm1 / ETTm2`：`60% / 20% / 20%`。**⚠️ 核心避坑（先裁总行数，再做 TFB 滚动切分）**：这两步必须分开核验——① **数据总行数裁剪**：TFB 原论文 Table 5（`arXiv:2403.20150v4`）、DUET、SRSNet 测评包里的 ETT 文件本身已预裁为 **20 个月标准版**（`ETTh1/2 = 14,400` 行、`ETTm1/2 = 57,600` 行）；② **TFB 滚动切分算法**：对裁剪后的序列按 `60/20/20`（`8640/2880/2880` 与 `34560/11520/11520`）划段、仅 Train 拟合 `StandardScaler`、测试集 `stride=1` 且 `drop_last=False`。若直接把 TFB 滚动切分用在本地 24 个月原始 CSV（`17,420 / 69,680` 行）上，会把分布漂移最重的第 19–24 个月卷进测试集（实测 ETTh1 同一模型 `17,420` 行 `0.4177` → `14,400` 行 `0.3691`，截掉的尾部 4 个月单测高达 `0.5022`）。`--split-protocol tfb-official` 保持滚动切分算法不变、仅在切分前将 ETT 截齐至官方行数；新旧口径严禁混表对比。
  - `Weather (52,696行) / Electricity (26,304行) / Traffic (17,544行)`：`70% / 10% / 20%`。
- **标准化红线**：`StandardScaler` **只能在训练集拟合**，再 `transform` 到验证集与测试集。
- **输入信息对等红线（禁单边 RCF / 外部周期相位，2026-12-25 固化）**：标准 LTSF 主表所有模型只允许接收相同的原始历史窗口 `x`；严禁单方面为自研模型引入依赖全局步或日历相位索引（如 `t % W`、显式周期模板 `RCF`）的外部周期先验，而对照基线未获同等输入（尤其当 `W > L` 时会直接引入超出回望窗的额外信息）。若专门研究显式周期外挂，必须另设独立章节为全部对照基线同口径接入并纳入 `CycleNet` 等显式周期方法同台比较。**`M3-Patch-Bi` 主线已正式禁用 `RCF`（全员锁死 `rcf_mode="none"`）**，以保持主表 100% 公平并控制实验总量。
- **标准窗口与预测步长**：
  - **模型定型期唯一主战场回望窗口**：`seq_len = 96`（架构探索、因果消融、模型定型与主表收口必须全部在 `L=96` 跑通跑好，定型期严禁主动排期 `L=336 / 512`）。
  - **论文完成后可选长窗扩展**：`seq_len ∈ {336, 512}`（长窗敏感性可测 `720 / 1440`），仅在论文主体定型完成后按需启动。
  - 长时序预测长度 `horizon`：`{96, 192, 336, 720}`；短时序（ILI / Covid / NN5 等）：`{24, 36, 48, 60}`，`seq_len ∈ {36, 104}`。

## 2. `tfb-native` 训练壳子默认锁死项

| 项目 | 正式标准值 | 说明 |
| :--- | :--- | :--- |
| 优化器 / `weight_decay` | `Adam` / `0.0` | 对齐 TFB `DeepForecastingModelBase` 及主流 Mamba 论文（S-Mamba / TimeMachine 等） |
| 损失函数 / 早停指标 | `MSE` / `val.mse` | 早停 `patience=10`，总轮数 `epochs=100`（训练期沿用官方 TFB `val shuffle=True + batch_mean`，不私改早停壳） |
| 学习率调度器 | `type3`（前 3 轮不变，第 4 轮起 `×0.9`） | TFB 基类默认；不私下换 `warmup-cosine` 占调度器便宜。若改 `type1`/`TST` 须全数据集锁死并明写 |
| 数值精度 / 梯度裁剪 | `FP32` / `None` | 排除混合精度与裁剪带来的额外变量 |
| 随机种子 | 固定多 seed（如 `{2025, 2026, 2027}`） | 报 `mean ± std`，严禁挑幸运种子 |

## 3. TFB 合法超参搜索预算（≤8 组上限）

- **菜单范围**：`d_model ∈ {16, 32, 64, 128, 256, 512}`、`lr ∈ {1e-4, 5e-4, 1e-3, 2e-3, 5e-3, 1e-2}`、`batch_size ∈ {16, 32, 64, 128, 256}`（默认 `256`，OOM 减半）、`dropout ∈ {0.05, 0.1, 0.2, 0.3}`、`e_layers ∈ {1, 2, 3, 4}`。
- **执行规矩**：先以原论文默认起步，围绕 2–3 个关键通用超参拼出 **≤8 组**固定网格；**只看验证集选出 1 组**（训练早停不动官方 TFB 壳，但挑最终配置时优先复核同权重上的逐元素精确值 `val_diagnostics.element_mse` 以剔除尾批加权噪音），随后补齐 3 种子报测试集结果；同数据集 4 档预测长度建议共用 1 套选定超参防过拟合。

## 4. 实验协议工程固护与 Epoch 级断点续训（`--resume`）规范

- **完整指纹与防碰撞锁**：运行目录必须绑定「全量模型配置 + 训练配置 + 数据集 SHA256」指纹（`run-identity.json`）；写入锁 `.active` 记录 `pid + Linux boot_id + 进程 starttime`，拒绝并发覆写与错配指纹。
- **原子落盘**：`best.pt`、`last.pt`、`resume_state.pt`、`history.json`、`metrics.json` 一律采用「同目录临时文件 + `os.replace`」原子替换，防止中途断电损坏已有产物。
- **Epoch 级全状态断点续训（`--resume`）**：
  - 所有训练默认每轮结束后原子写入 `resume_state.pt`，完整保存 6 项状态：`model.state_dict()`、`optimizer.state_dict()`、`epoch` 与累计耗时、早停状态（`best_val_mse / best_epoch / bad_epochs / selected_val / history_log`）、学习率进度，以及全量 RNG 状态（`random / numpy / torch / cuda / DataLoader generator`）。
  - 正常完赛发布 `metrics.json` 后自动删除 `resume_state.pt`（零永久磁盘增量）；WSL 关机重启后，带 `--resume` 通过比对 `boot_id` 与进程 `starttime` 自动清理残留死锁并从下一轮续训；遇到已完赛目录校验指纹后自动 `SKIP`；遇到缺少 `resume_state.pt` 的旧版孤立 `best.pt` 时拒绝覆盖。
  - 必须通过单测验收「中途中断 + `--resume`」与「一口气跑满」在 `legacy` 和 `tfb-native` 两条路径上逐 epoch 误差及测试预测严格等价。
- **高通道与长窗防 OOM/换页的数学等价微批累积**：严禁像 TFB 默认 OOM 回退那样动态把 `batch_size` 减半（会静默改变有效批大小与梯度噪声）；统一按 **`batch_size × channels × lookback ≤ 786,432`**（等价于 `L=96` 上限 `8,192` 条序列，`L=336` 上限 `2,340` 条序列）自动切微批并按全局元素数归一累积梯度，既保证 `batch_size=256` 梯度数学 100% 等价，又彻底避免 16 GB 单卡在长窗触发系统内存换页。
- **可选可控训练开关（默认关闭、不改历史指纹）**：参考 TFB / DUET / SRSNet / SOFTS / TimeMixer 源码，训练壳可按需开放 `--loss {mse, mae, huber(0.5)}`、`--lradj {type3, type1, constant, onecycle}`、`--val-element-weighted`（附录无尾批噪音对照）、`--split-protocol tfb-official`（对齐 ETT 14,400/57,600 行）与 `--no-save-preds`（大表省盘）；默认值在指纹计算中省略以保持向后兼容，非默认值强制写入指纹与目录名物理隔离。
- **标杆参考实现**：`M3-Patch-Bi-Base`（私有仓 `zrqworkmail-cloud/M3-Patch-Bi-Base`）中的 `m3_patch_bi/{run_identity.py, train.py, data.py, cli.py}` 与 `tests/{test_data.py, test_run_identity.py, test_resume.py, test_borrowed_settings.py}`（48 项单测验证）。
