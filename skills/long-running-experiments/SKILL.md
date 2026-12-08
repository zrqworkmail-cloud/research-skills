---
name: long-running-experiments
description: Run or manage training jobs and batch experiments expected to take more than 1 minute (script packaging, background launch, single startup check, flag files, and metrics-only summary).
---

# 长耗时训练与批量实验

执行预计超过 1 分钟的训练或批量实验时，遵守以下流程：

1. **脚本化打包**：启动前把整批实验写入一个独立的 Shell 或 Python 脚本，禁止逐组手动触发。Shell 脚本启用 `set -e`，Python 脚本遇错退出。每组单独写日志，脚本在正常结束或失败退出时自动生成汇总表，并按结果写入 `DONE.flag` 或 `FAILED.flag`。
2. **后台启动与单次检查**：默认用 `nohup ... > run.log 2>&1 &` 后台启动（在支持异步通知的宿主中可直接利用后台任务机制）。只做一次启动检查，确认进程已拉起、前几秒无启动报错，且 GPU 任务已正常占用 GPU。随后汇报 PID、日志路径和预计耗时，立即结束当前回合；等用户说「查结果」再一次性读取最终摘要。
3. **短任务例外与禁轮询**：仅当预计少于 10 分钟且用户明确要求一步到位时，才在前台同步执行，或单次 `wait "$PID"` 直至脚本退出。禁止通过短间隔 `sleep` 加反复检查进程、GPU 或日志来等待训练结束。
4. **轻量验收与自动体检**：验收只读取最终 `metrics.json` 或汇总脚本的输出，禁止整份打印训练日志；并在查结果时顺手调用 `research-result-audit` 自带的只读脚本 `python3 ~/.agents/skills/research-result-audit/scripts/diagnose_runs.py <run_dirs...>`（或 `--latest N`）附带输出曲线与残差体检摘要。
