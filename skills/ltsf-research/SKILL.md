---
name: ltsf-research
description: 长时序预测（LTSF）全流程科研主路由：覆盖立题排雷、TFB 协议红线、五级参数治理、单变量消融、跨窗口与全矩阵主表、以及学术汇报归档。采用渐进式按需加载，避免一次性注入无关上下文。
---

# LTSF Research（长时序预测科研总控）

> **Token 节约铁律**：严禁一次读取 `references/` 下的全部文件。每次只按当前任务定位并读取 **1–2 个**对应参考文件；同一会话已读过且未修改的文件不重复读取。通用方法直接转交已有 Skill，不重复展开。

## 按需路由表（用哪块，只读哪块）

| 当前任务 / 阶段 | 只读参考文件 | 联动已有 Skill（按需调用） |
| :--- | :--- | :--- |
| 查 TFB vs TSLib 协议、切分、调度、≤8 组预算 | `references/tfb-protocol.md` | — |
| 冻结参数权限、查主干默认锚点、登记挂起唤醒项 | `references/parameter-governance.md` | `research-experiment-design` |
| **Stage 0–1**：立题文献排雷、论文骨架、干净底座 | `references/stage-0-1-setup.md` | `deep-research`, `tech-paper-template` |
| **Stage 2–3**：最小因果消融、跨窗口扩展与架构封板 | `references/stage-2-3-ablation.md` | `research-experiment-design`, `research-result-audit` |
| **Stage 4–5**：≤8 组受控选参、TFB 全矩阵主表、论文交付 | `references/stage-4-5-benchmark-paper.md` | `research-result-audit`, `figure-designer`, `paper-writer`, `pre-submission-reviewer` |
| 导师周报、组会口播、答辩 PPT、Notion 同步 | `references/reporting-and-sync.md` | `research-progress-report`, `research-ppt` |

## 全局硬铁门（任何阶段不得绕过）

1. **只看验证集（`val.mse`）做决策**：选超参、选结构、早停一律只看验证集；严禁看测试集反推参数或挑幸运种子。
2. **协议隔离**：`tfb-native` 与 `legacy` / TSLib 切分严禁混表对比；内部消融必须锁死除目标模块外的所有超参与种子。
3. **阶段准入**：
   - 未跑通干净单尺度 `B0` 并建立项目 `docs/audit/PARAMETER_GOVERNANCE.md` → 不启动新模块训练。
   - 新模块在 3 种子配对下未稳赢同容量/同尺度对照 → 不扩全数据集烧卡。
   - 架构未封板 → 不动 🟡 受控超参池；封板后严格遵守 TFB ≤8 组预算。
4. **负结果不判死刑**：当前条件（如短窗 `L=96`、小数据）下未见效的参数/机制，必须记明**唤醒条件**挂起，而非永久淘汰。
