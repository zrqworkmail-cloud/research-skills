---
name: ltsf-research
description: 长时序预测科研总控路由：做时序实验、对标 TFB、调参、设计消融、换窗口、写论文或做组会汇报/PPT 时优先触发，统一调度子技能并按需加载。
---

# LTSF Research（长时序科研总控与子技能路由）

> **入口关系**：跨 Skill 的首次路由与阶段交接由 `research-router` 负责。本 Skill 只负责长时序预测科研的具体总控；不要自行加载无关 Skill。用户直接点名本 Skill 时，按下方路由表处理。

> **省 Token 铁律**：严禁一次读完 `references/` 或同时加载多个子技能。按用户意图只读 **1 个**对应参考文件，只转交 **1 个**所需子技能；同会话已读文件不重复读。

## 全生命周期与 Plan Mode

科研任务涉及 Idea、架构、参数、数据处理、实现或实验时，先按需读取 `references/research-lifecycle-governance.md`。它是参数台账、数据/张量台账、边界审查和用户决策流程的唯一规范来源；不要在各子技能重复维护细则。

**Plan Mode 硬规则：** 凡会改变科学问题、模型结构、关键参数/数据处理、实验协议、指标、资源预算或结论口径的实质性选择，先列候选、权衡和推荐，等待用户选择；多项决策可集中用简短表单。用户未批准前只做分析和计划，不实现、不训练、不冻结。可逆且不影响科学结论的工程默认值可声明后采用。执行中出现新决策，暂停并再次询问。

## 统一调度路由表（按场景只开 1 格）

| 用户意图（日常口语即可触发） | 只读 1 份参考 | 统一调度的子技能（按需单开） |
| :--- | :--- | :--- |
| 调研文献、看顶会方案、定论文骨架、搭干净基线 `B0` | `references/stage-0-1-setup.md` | 调研→`deep-research`；骨架→`tech-paper-template`；评估→`idea-evaluator` |
| 查 TFB 切分、调度器、≤8 组预算 | `references/tfb-protocol.md` | — |
| 查参数权限、Idea 到落地的参数/数据/边界追踪 | `references/research-lifecycle-governance.md` + 必要时 `references/parameter-governance.md` | 冻结方案→`research-experiment-design` |
| 设计对照/消融、换长窗口、架构封板、查 loss 曲线异常 / 体检过拟合与残差 | `references/stage-2-3-ablation.md` | 设计→`research-experiment-design`；训练前模型架构体检→`dl-architecture-audit`；查账与体检→`research-result-audit` |
| 跑 TFB 全矩阵主表、画图、写论文/自审 | `references/stage-4-5-benchmark-paper.md` | 审计→`research-result-audit`；图→`figure-designer`；写→`intro-drafter` / `paper-writer` / `paper-polish`；审→`pre-submission-reviewer` |
| 写组会口播、导师周报/日报、做 PPT、同步 Notion | `references/reporting-and-sync.md` | 汇报→`research-progress-report`；PPT→`research-ppt` |

> **单点归口与缺失熔断**：外部子技能名仅在本表（及 `research-ppt` 渲染后端）单点绑定；若指定 skill 未安装或已禁用，立即停止并告知用户，严禁自行替换其他 skill。

## 8 条不可绕过的硬铁门

1. **只看 `val.mse` 决策**：选超参、选结构、早停严禁看 `test.mse` 或挑幸运种子。
2. **协议隔离**：`tfb-native` 与 `legacy` / TSLib 严禁混表；内部消融锁死非目标超参。
3. **阶段门禁**：未通 `B0` 与参数治理表不开新模块；3 种子未稳赢同容量对照不扩全矩阵；架构未封板不动 🟡 调参池。
4. **负结果不判死刑**：短窗/小数据未见效项标明**唤醒条件**挂起，不永久淘汰。
5. **先计划后执行**：实质性科研决策必须由用户确认；计划获批后才实施，范围变化重新确认。
6. **防过期禁忌与换季清仓**：除 🔴 协议红线外，凡文档/README 中「已冻结 / 已淘汰 / 暂定」均须绑定适用前提；每逢换窗口、换协议、换数据规模/通道数或封板前，主动质疑并复查旧前提是否过期，不盲从过时字条。
7. **输入信息对等（禁单边 RCF / 外部时钟外挂，2026-12-25 固化）**：标准 LTSF 主表仅允许输入原始历史窗口 `x`，严禁单方面为自研模型引入依赖全局步或日历相位索引（如 `t % W`、显式周期模板 `RCF / CycleNet` 等）的外部周期先验而不给所有对照基线同等输入；`M3-Patch-Bi` 主线已正式**禁用 `RCF`**（全员锁死 `rcf_mode="none"`），避免不公平对比与成倍增加基线复现实验量。
8. **模型定型期唯一主战场为 `L=96`（2026-12-26 固化）**：模型架构探索、因果消融、模型定型与主表收口阶段全部固定在标准回望窗 `L=96`（`H ∈ {96, 192, 336, 720}`）跑通跑好；**严禁在定型阶段主动建议或排期 `L=336 / 512` 长窗实验**。`L=336` 仅作为论文主体完成后的可选扩展项，未经用户明确要求不得提前触发。
