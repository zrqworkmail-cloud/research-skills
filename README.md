# Research Skills

面向 Codex 的科研实验、汇报与演示技能。每个技能独立存放在 `skills/<name>/`，工作流写在 `SKILL.md`，按需查阅的资料放在 `references/`。

| 技能 | 适用场景 | 调用示例 |
| --- | --- | --- |
| [ltsf-research](skills/ltsf-research/SKILL.md) | 长时序科研总控、TFB 协议、参数治理与子技能路由 | 按 TFB 协议与五级参数治理设计一轮消融并汇报。 |
| [research-experiment-design](skills/research-experiment-design/SKILL.md) | 受控消融、基线复用、冻结协议 | 用 `$research-experiment-design` 设计一组能单独检验几何步长的对照。 |
| [research-result-audit](skills/research-result-audit/SKILL.md) | 验收训练结果、配对复算、归档核验 | 用 `$research-result-audit` 核对这批三种子结果是否达到预定门槛。 |
| [research-progress-report](skills/research-progress-report/SKILL.md) | 导师汇报、组会口播、实验复盘 | 用 `$research-progress-report` 接着上次组会整理本月进展。 |
| [research-ppt](skills/research-ppt/SKILL.md) | 科研幻灯片提纲、可编辑 PPTX、讲稿 | 用 `$research-ppt` 把这份汇报稿做成 10 分钟组会 PPT，沿用我的模板。 |

## 安装

在使用 Codex 的 Linux 或 WSL 环境运行：

```bash
git clone https://github.com/zrqworkmail-cloud/research-skills.git
cd research-skills
bash scripts/link-research-skills.sh
```

脚本将技能链接到 `~/.agents/skills/`，重复运行会保留指向同一位置的链接。若已有同名技能，先核对旧版再迁移。原生 Windows 可将 `skills/` 下所需的技能目录复制到 `%USERPROFILE%\.agents\skills\`。使用链接安装时，更新 checkout 即可更新技能；复制安装时，更新后重新复制。

`research-ppt` 的底层 PPTX 渲染后端单点绑定在 [research-ppt/SKILL.md](skills/research-ppt/SKILL.md) 中（当前为 `slide-generator`）；其余外部子技能单点绑定在 [ltsf-research/SKILL.md](skills/ltsf-research/SKILL.md) 主路由表。增删、改名或禁用技能后，运行 `python3 scripts/check-skill-refs.py` 检查断链与重复绑定。

## 维护

- 通用流程和可公开示例放本库。项目数据、结果、权重和私有模板放各项目自己的工作区或归档。
- 本机项目路径、报告入口与特定协议可写在 `~/.config/research-skills/projects.md`。汇报技能按任务查阅相关条目。
- 新增技能时同步更新索引及安装脚本，并核对技能名、相对引用和安装行为。
