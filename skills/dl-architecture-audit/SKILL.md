---
name: dl-architecture-audit
description: Use when reviewing or auditing PyTorch or deep-learning model architecture, forecast heads, normalization/RevIN boundaries, detach/no_grad gradient flow, optimizer/LR scaling, parameter bloat, train/val/test leakage, or cross-split distribution drift before launching GPU training (triggers on 审查模型代码、架构体检、检查设计缺陷、参数占比、幽灵梯度、防泄漏排查).
---

# DL Architecture Audit｜深度学习模型与训练设计缺陷体检

## Core Principle

**Read-only audit FIRST; numeric proof before opinion.** Never edit model code during an audit, never judge gradient/numerical safety by eyeballing code alone, and strictly separate **Source Fact (`file:line`)**, **Observed Probe Result**, and **Hypothesis to Falsify**.

Consult `../ltsf-research/references/research-lifecycle-governance.md` when tracing parameter/tensor ledgers or escalating design changes into Research Plan Mode.

## When to Use (and When NOT to)

- **Use before training or refactoring**: inspecting a new or modified `nn.Module`, forecast head, normalization wrapper, periodic/frequency prior, cross-channel module, or training loop for silent architectural or mathematical flaws.
- **Do NOT use** for post-training metric/log verification (use `research-result-audit`) or general web/CRUD code style review (use a general code reviewer).

## The 6 High-Risk Flaw Classes

| # | Flaw Class | What to Check Explicitly |
|---|---|---|
| 1 | **Parameter & Capacity Imbalance** | Compute exact per-submodule parameter share. Flag flatten heads (`Linear(N * D, H)`) holding `≥70%` of weights or `d_model/d_state` mismatched to dataset size (e.g., `<10k` vs `50k+` rows). |
| 2 | **Optimizer & Gradient-Scale Conflict** | Check whether a large backbone (SSM/Mamba/Transformer) and tiny head/aux module share one LR + fast decay schedule (`type3`), causing either head starvation or backbone early-stop divergence. |
| 3 | **Normalization & `.detach()` Phantom Gradients** | Audit every `.detach()`, `no_grad()`, and normalization (`RevIN/LayerNorm/RMSNorm`) boundary. Test whether a constant shift cancels in forward yet produces a non-zero phantom gradient in backward, or whether static additive priors sit *outside* instance norm and break under amplitude shift. |
| 4 | **Shallow-Model / LLM-Copy Redundancy** | Question deep-LLM habits (extra Post-Norm, redundant projections, over-wide FFN) on short sequences (`10–50` tokens) or 1–2 layer models. Verify auxiliary branches are **zero-initialized** so step 0 equals the baseline bit-for-bit. |
| 5 | **Prior Leakage & Cross-Split Drift** | Verify every scaler, periodic template, or empirical prior uses strictly `[:train_end]` (watch out for Dataset wrappers storing the full series). Run a no-GPU Train→Val→Test $R^2$ check so static priors cannot pass Val and blow up Test. |
| 6 | **High-Channel Complexity & Info Isolation** | Check channel-axis complexity (`O(C²)` vs `O(C·K)`) and peak VRAM at `C≥321`. Verify cross-channel blocks are Read-Only (do not corrupt local temporal tokens) and micro-batch gradient accumulation has no `BatchNorm` / cross-batch mismatch. |

## Mandatory Audit Workflow

1. **Static scan first** (read-only):
   ```bash
   python3 <skill_dir>/scripts/audit_model_code.py <model_or_train_paths...>
   ```
2. **1-minute CPU dynamic probes** (import helpers from `<skill_dir>/scripts/audit_model_code.py` on a dummy CPU batch — never skip!):
   - `summarize_params(model)` → exact per-module parameter share.
   - `check_zero_init_equivalence(base, cand, fn)` → verify step-0 identity (`<1e-5`) for controlled A/B.
   - `check_constant_shift_phantom_grad(model, param, loss_fn)` → catch `.detach()` phantom DC/scale gradients.
   - `check_two_step_grad_flow(model, loss_fn)` → catch zero-init saddle points and dead/non-finite tensors.
   - `check_split_cycle_r2(values, tr_end, va_end, te_end, W)` → catch Train→Val→Test periodic drift before GPU runs.
3. **Structured P0 / P1 / P2 report**:
   - **P0 (Hard defects)**: data leakage, phantom gradients, broken init equivalence, OOM, protocol breach.
   - **P1 (Core bottlenecks)**: capacity/head bloat, LR starvation/conflict, non-stationary prior failure, `O(C²)` scaling.
   - **P2 (Structural cleanup)**: redundant projections, minor speed/VRAM optimizations.
   - **Every finding MUST include**: exact `file:line`, observed probe evidence, and a **minimal falsification plan** (no-GPU check first, then a single-variable paired GPU ablation — never bundle 3+ edits together).

## Red Flags — STOP and Re-Check

| Rationalization | Reality |
|---|---|
| "The math looks clean just reading the code." | `.detach()` phantom gradients and `[:train_end]` slice bugs look completely clean by eye. Run the CPU probe. |
| "Let's fix all 4 architecture issues in one PR." | Bundled refactors destroy attribution. Rank P0→P2 and isolate one variable per ablation. |
| "It improved Val on dataset X, so the prior is sound." | A static prior can score `R² > +0.8` on Val and `R² < -1.5` on Test under seasonal shift. Check cross-split stats first. |
| "Gradient accumulation equals full batch size." | Only when zero `BatchNorm` or cross-batch statistics exist. Verify explicitly. |
