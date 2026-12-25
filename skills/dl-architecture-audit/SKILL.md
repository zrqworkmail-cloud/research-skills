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
| 1 | **Parameter & Capacity Imbalance** | Compute deduplicated per-submodule parameter share (`exclusive` vs `shared`). Flag flatten heads (`Linear(N * D, H)`) holding `≥70%` of weights or `d_model/d_state` mismatched to dataset size. |
| 2 | **Optimizer & Gradient-Scale Conflict** | Check whether a large backbone and tiny head/aux module share one LR + fast decay schedule (`type3`), causing head starvation or backbone early-stop divergence. |
| 3 | **Normalization, `.detach()` & `no_grad()` Gradient Errors** | Audit every `.detach()` and `torch.no_grad()` on learnable upstream paths. Verify with **central finite differences** (per-channel DC, scale, and random directions) — detaching normalization statistics *after* a learnable input alters gradients even when full-cycle templates are zero-mean (window means are non-zero when $W \nmid L$, and std depends on the template!). |
| 4 | **Shallow-Model / LLM-Copy Redundancy** | Question deep-LLM habits (extra Post-Norm, redundant projections, over-wide FFN) on short sequences (`10–50` tokens). Verify auxiliary branches are **zero-initialized** and distinguish **bitwise equality** from **tolerance equality**. |
| 5 | **Prior Leakage, Cache Identity & Cross-Split Drift** | Verify every scaler/prior slices strictly `[:train_end]` and every cached run validates a full config/code/protocol SHA-256 fingerprint. Inspect Train→Val→Test template $R^2$ for drift, and **never use Test $R^2$ to pick periods, models, or hyperparams**. **Input-parity redline**: flag any unilateral external phase/cycle-index input (e.g. `RCF` / `t % W`) compared against raw-`x` baselines as a protocol-fairness **P0** (`RCF` is formally disabled on the `M3-Patch-Bi` main line). |
| 6 | **High-Channel Complexity & Info Isolation** | Check channel-axis complexity (`O(C²)` vs `O(C·K)`), hub collapse (gather/dispatch entropy + representation cosine similarity), Read-Only forward non-mutation, and micro-batch equivalence (absence of `BatchNorm` is necessary but NOT sufficient — also verify dropout RNG streams and floating-point reduction order). |

## Mandatory Audit Workflow

1. **Static scan first** (read-only; static hits are **risk signals**, NOT confirmed defects):
   ```bash
   python3 <skill_dir>/scripts/audit_model_code.py <model_or_train_paths...>
   ```
2. **1-minute CPU dynamic probes** (state-preserving by default — never mutate caller weights, grads, mode, or RNG):
   - `summarize_params(model, max_depth=1)` → deduplicated exclusive/shared parameter shares.
   - `check_zero_init_equivalence(base, cand, fn)` → exact shape/dtype/finiteness + bitwise vs tolerance check.
   - `check_constant_shift_phantom_grad(model, param, loss_fn)` → central FD across per-channel DC, scale, and random directions (handles non-differentiable kinks).
   - `check_two_step_grad_flow(model, loss_fn)` → checks every step loss/grad/param finiteness + **post-final-step forward check** on an isolated copy.
   - `check_split_cycle_r2(values, tr_end, va_end, te_end, W, phases=...)` → periodic template $R^2$ (guards zero-variance series and missing bins).
3. **Structured P0 / P1 / P2 report**:
   - Every finding MUST include exact `file:line`, observed probe evidence, and a **minimal falsification plan** (no-GPU check first, then single-variable paired GPU ablation).
   - Any new detector added to `audit_model_code.py` MUST ship with positive, negative, and boundary unit tests in `tests/test_audit_model_code.py`.

## Hard Rules & Red Flags

| Rationalization | Reality |
|---|---|
| "Static scan found zero issues (or flagged a leak), so we're done." | Static risk $\neq$ confirmed bug, and zero static hits $\neq$ bug-free. Always run dynamic CPU probes. |
| "Our periodic template is zero-mean, so window mean is zero." | False whenever $W \nmid L$ (e.g. Weather $W=144, L=96$), and `RevIN` std still depends on the template. |
| "There is no BatchNorm, so micro-batching is 100% identical." | Only without dropout/RNG divergence and ignoring float reduction order. Check dropout paths too. |
| "Outputs matched within `1e-5`, so it's bit-identical." | Separate `bitwise_equal` (`torch.equal`) from `within_tol` explicitly. |
| "The dynamic check passed on the live model." | Never pollute the caller's model/grads/RNG; clone or restore exact snapshots in `finally`. |
