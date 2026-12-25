#!/usr/bin/env python3
"""Read-only static + dynamic CPU architecture audit tool for PyTorch / DL models (v2 hardened).

All static findings are RISK SIGNALS requiring human/dynamic verification — never
automatic proof of a bug. All dynamic probes preserve caller model state, parameters,
gradients, training mode, and RNG states.
"""

from __future__ import annotations

import argparse
import ast
import copy
import math
import re
import sys
from pathlib import Path
from typing import Any, Callable


# ---------------------------------------------------------------------------
# 1. Static AST Scanner (pure stdlib; zero docstring/comment false positives)
# ---------------------------------------------------------------------------

_DETACH_NORM_HINTS = ("mean", "var", "std", "norm", "revin", "scale", "shift")
_LEAK_FN_HINTS = ("template", "cycle", "scaler", "standard", "fit", "init_")
_QUAD_ATTN_HINTS = re.compile(r"\b(MultiheadAttention|scaled_dot_product_attention|einsum|matmul)\b")
_HEAD_SCALE_HINTS = re.compile(r"\b(horizon|pred_len|seq_len|lookback)\b")
_SAFE_TRAIN_UPPER_NAMES = {"train_end", "tr_end", "n_train", "train_len", "train_size"}
_LEAK_BOUND_TOKENS = ("test", "val", "valid")
_SPLIT_ACCESS_ATTRS = {"values", "data", "series"}


def _expr_names(node: ast.AST) -> set[str]:
    names: set[str] = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name):
            names.add(sub.id)
        elif isinstance(sub, ast.Attribute):
            names.add(sub.attr)
        elif isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            names.add(sub.value)
    return names


def _is_train_dataset_attr(node: ast.AST) -> bool:
    """Detect `splits['train'].values` or `train_ds.values` / `train_split.series`."""
    if not isinstance(node, ast.Attribute) or node.attr not in _SPLIT_ACCESS_ATTRS:
        return False
    val = node.value
    if isinstance(val, ast.Subscript):
        sl = val.slice
        if isinstance(sl, ast.Constant) and isinstance(sl.value, str) and sl.value.lower() == "train":
            return True
    if isinstance(val, ast.Name) and "train" in val.id.lower():
        return True
    return False


def _is_ends_zero(node: ast.AST) -> bool:
    """Detect `ends[0]` / `split_ends[0]`."""
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
        if "end" in node.value.id.lower():
            sl = node.slice
            if isinstance(sl, ast.Constant) and sl.value == 0:
                return True
    return False


def _classify_slice_upper(upper: ast.AST | None) -> tuple[str, str]:
    """Classify upper bound of a slice on a train dataset array.

    Returns (status, detail):
      - ('safe', ...)      explicit train boundary (e.g. `train_end`, `ends[0]`)
      - ('risk_p0', ...)   unbounded `[:]`, val/test reference, or `train_end + positive`
      - ('manual_p2', ...) dynamic/unknown bound needing manual check
    """
    if upper is None:
        return "risk_p0", "Unbounded slice `[:]` on train array: may include Val/Test if underlying array is full series."
    if isinstance(upper, ast.Name):
        low = upper.id.lower()
        if low in _SAFE_TRAIN_UPPER_NAMES:
            return "safe", f"explicit train bound `{upper.id}`"
        if any(tok in low for tok in _LEAK_BOUND_TOKENS):
            return "risk_p0", f"Slice upper bound `{upper.id}` references val/test split!"
        return "manual_p2", f"Dynamic slice upper bound `{upper.id}`: verify manually it never exceeds train_end."
    if _is_ends_zero(upper):
        return "safe", "explicit train bound `ends[0]`"
    if isinstance(upper, ast.Subscript) and isinstance(upper.value, ast.Name) and "end" in upper.value.id.lower():
        sl = upper.slice
        if isinstance(sl, ast.Constant) and isinstance(sl.value, int) and sl.value >= 1:
            return "risk_p0", f"Slice upper bound `{upper.value.id}[{sl.value}]` exceeds train_end (`[0]`)!"
    if isinstance(upper, ast.BinOp) and isinstance(upper.op, ast.Add):
        left_safe = (isinstance(upper.left, ast.Name) and upper.left.id.lower() in _SAFE_TRAIN_UPPER_NAMES) or _is_ends_zero(upper.left)
        right_pos = isinstance(upper.right, ast.Constant) and isinstance(upper.right.value, (int, float)) and upper.right.value > 0
        if left_safe and right_pos:
            return "risk_p0", f"Slice upper bound adds +{upper.right.value} beyond train_end!"
    names = {n.lower() for n in _expr_names(upper)}
    if any(any(tok == n or n.startswith(tok + "_") or n.endswith("_" + tok) for tok in _LEAK_BOUND_TOKENS) for n in names):
        return "risk_p0", "Slice upper bound expression references val/test!"
    return "manual_p2", "Complex slice upper bound on train array: manually verify it stays within [:train_end]."


def _has_exact_split_token(ident: str, targets: tuple[str, ...]) -> bool:
    """Match whole word/underscore tokens (`val`, `val_end`, `test_set`) without matching `values`."""
    parts = [p for p in re.split(r"[^a-z0-9]+", ident.lower()) if p]
    return any(p in targets for p in parts)


def scan_python_file(path: Path) -> list[dict[str, Any]]:
    """Return structured P0/P1/P2 static risk signals with exact line numbers."""
    text = path.read_text(encoding="utf-8", errors="ignore")
    lines = text.splitlines()
    findings: list[dict[str, Any]] = []

    def add(severity: str, category: str, lineno: int, message: str) -> None:
        snippet = lines[lineno - 1].strip() if 1 <= lineno <= len(lines) else ""
        findings.append(
            {
                "severity": severity,
                "category": category,
                "file": str(path),
                "line": lineno,
                "message": message,
                "snippet": snippet[:120],
            }
        )

    try:
        tree = ast.parse(text, filename=str(path))
    except SyntaxError as exc:
        add("P0", "syntax_error", exc.lineno or 1, f"Failed to parse Python AST: {exc.msg}")
        return findings

    # Build parent map & docstring line set
    parent_map: dict[ast.AST, ast.AST] = {}
    docstring_lines: set[int] = set()
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parent_map[child] = node
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)
            ):
                s = node.body[0].lineno
                e = node.body[0].end_lineno or s
                docstring_lines.update(range(s, e + 1))

    # AST-level checks
    for node in ast.walk(tree):
        # 1. Train-array subscript/slice leakage checks (8.1)
        if _is_train_dataset_attr(node):
            parent = parent_map.get(node)
            if isinstance(parent, ast.Subscript) and parent.value is node:
                sl = parent.slice
                if isinstance(sl, ast.Slice):
                    status, msg = _classify_slice_upper(sl.upper)
                    if status == "risk_p0":
                        add("P0", "train_slice_leak_risk", parent.lineno, msg)
                    elif status == "manual_p2":
                        add("P2", "train_slice_manual_verify", parent.lineno, msg)
                else:
                    add("P2", "train_slice_manual_verify", parent.lineno, "Non-slice subscript on train array: verify manually.")
            else:
                add(
                    "P0",
                    "train_slice_leak_risk",
                    node.lineno,
                    "Unsliced access to train dataset `.values/.data/.series`: verify whether Dataset stores the full series.",
                )

        # 2. `.detach()` and `nn.Parameter` checks
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr == "detach":
                lineno = node.lineno
                src = lines[lineno - 1] if 1 <= lineno <= len(lines) else ""
                if any(h in src.lower() for h in _DETACH_NORM_HINTS):
                    add(
                        "P0",
                        "phantom_grad_risk",
                        lineno,
                        "`.detach()` in normalization/statistics path: verify upstream learnable params get exact FD gradients.",
                    )
                else:
                    add(
                        "P2",
                        "detach_audit",
                        lineno,
                        "`.detach()` found: confirm gradient cutoff is intentional and does not sever an active path.",
                    )
            elif isinstance(node.func, ast.Attribute) and node.func.attr == "Parameter":
                src = lines[node.lineno - 1]
                if "zeros" not in src and "ones" not in src:
                    add(
                        "P2",
                        "param_init_audit",
                        node.lineno,
                        "Non-zero `nn.Parameter` init: if part of an auxiliary branch, confirm zero-init residual gate.",
                    )

        # 3. `torch.no_grad()` wrapping learnable paths (catches P1-2 style frozen alpha!)
        if isinstance(node, ast.With):
            is_no_grad = False
            for item in node.items:
                ctx = item.context_expr
                if isinstance(ctx, ast.Call) and isinstance(ctx.func, ast.Attribute) and ctx.func.attr == "no_grad":
                    is_no_grad = True
            if is_no_grad:
                # Check if inside a forward/compute method (not @torch.no_grad eval helper or init/diagnostic)
                enclosing = parent_map.get(node)
                while enclosing is not None and not isinstance(enclosing, ast.FunctionDef):
                    enclosing = parent_map.get(enclosing)
                if isinstance(enclosing, ast.FunctionDef) and enclosing.name in ("forward", "compute_slices", "_forward"):
                    # Flag if body writes/computes variables used later (beyond pure logging/diag)
                    assigned = {
                        t.id
                        for sub in node.body
                        for t in ast.walk(sub)
                        if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store)
                    }
                    non_diag = [a for a in assigned if not a.startswith(("diag", "log", "_"))]
                    if non_diag:
                        add(
                            "P1",
                            "no_grad_learnable_risk",
                            node.lineno,
                            f"`torch.no_grad()` inside `{enclosing.name}` assigns {sorted(non_diag)[:4]}: verify it does not freeze gradients w.r.t. learnable upstream params.",
                        )

        # 4. Fitting/template helper AST identifier check (never matches `values` or comments!)
        if isinstance(node, ast.FunctionDef):
            fn_lower = node.name.lower()
            if any(h in fn_lower for h in _LEAK_FN_HINTS):
                # Inspect only AST Name & non-docstring string constants inside body
                used_idents: set[str] = set()
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Name):
                        used_idents.add(sub.id)
                    elif isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                        if getattr(sub, "lineno", -1) not in docstring_lines:
                            used_idents.add(sub.value)
                has_val = any(_has_exact_split_token(i, ("val", "valid", "validation")) for i in used_idents)
                has_test = any(_has_exact_split_token(i, ("test",)) for i in used_idents)
                if has_val or has_test:
                    add(
                        "P1",
                        "split_leak_manual_verify",
                        node.lineno,
                        f"Helper `{node.name}` references val/test identifier(s) in AST: manually verify strict Train-only fit boundary.",
                    )

    # Line-level regex checks (skipping comments and docstrings)
    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or lineno in docstring_lines:
            continue
        code_part = line.split("#", 1)[0]
        if re.search(r"\bBatchNorm[123]d\b|\bSyncBatchNorm\b", code_part):
            add(
                "P1",
                "microbatch_batchnorm",
                lineno,
                "BatchNorm detected: gradient accumulation / micro-batching is NOT equivalent to full batch size.",
            )
        if "nn.Linear(" in code_part and _HEAD_SCALE_HINTS.search(code_part) and "*" in code_part:
            add(
                "P1",
                "flatten_head_bloat",
                lineno,
                "Multiplicative Linear projection involving horizon/lookback: measure exact parameter share vs backbone.",
            )
        if _QUAD_ATTN_HINTS.search(code_part):
            lower = line.lower()
            if "channel" in lower or "c," in lower or ", c" in lower:
                add(
                    "P1",
                    "complexity_audit",
                    lineno,
                    "Attention/matmul near channel axis: verify O(C^2) vs O(C*K) peak VRAM on high-channel datasets.",
                )

    sev_rank = {"P0": 0, "P1": 1, "P2": 2}
    findings.sort(key=lambda x: (sev_rank.get(x["severity"], 9), x["line"]))
    return findings


def format_static_report(all_findings: list[dict[str, Any]], scanned_files: list[Path]) -> str:
    counts = {"P0": 0, "P1": 0, "P2": 0}
    for f in all_findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    out = [
        f"Static Architecture Audit (risk signals — verify dynamically): scanned {len(scanned_files)} file(s) -> "
        f"P0={counts['P0']}, P1={counts['P1']}, P2={counts['P2']}",
        "-" * 100,
    ]
    if not all_findings:
        out.append("No static risk patterns matched. Still run dynamic CPU probes (params, FD grad check, 2-step flow).")
        return "\n".join(out)
    for f in all_findings:
        out.append(
            f"[{f['severity']}] {f['file']}:{f['line']} ({f['category']})\n"
            f"     {f['message']}\n"
            f"     > {f['snippet']}"
        )
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 2. Dynamic PyTorch CPU Diagnostic Probes (state-preserving, hardened v2)
# ---------------------------------------------------------------------------

def _capture_rng() -> tuple[Any, Any]:
    import torch

    cpu_state = torch.get_rng_state()
    cuda_state = (
        torch.cuda.get_rng_state_all()
        if (torch.cuda.is_available() and torch.cuda.is_initialized())
        else None
    )
    return cpu_state, cuda_state


def _restore_rng(state: tuple[Any, Any]) -> None:
    import torch

    cpu_state, cuda_state = state
    torch.set_rng_state(cpu_state)
    if cuda_state is not None and torch.cuda.is_available():
        torch.cuda.set_rng_state_all(cuda_state)


def _capture_training_modes(model: Any) -> dict[Any, bool]:
    """Capture per-submodule `.training` flags to preserve mixed train/eval graphs (P2-2)."""
    return {m: bool(m.training) for m in model.modules()}


def _restore_training_modes(modes: dict[Any, bool]) -> None:
    # Set `.training` directly (non-recursively) so shared submodules in DAGs are never clobbered.
    for m, was_training in modes.items():
        m.training = was_training


def summarize_params(model: Any, *, max_depth: int = 1) -> dict[str, Any]:
    """Deduplicated parameter breakdown honoring `max_depth`, separating exclusive vs shared params (8.2)."""
    if max_depth < 1:
        raise ValueError("max_depth must be >= 1")

    # Collect leaf-at-depth buckets
    buckets: list[tuple[str, set[int], dict[int, int]]] = []

    def _collect(mod: Any, prefix: str, depth: int) -> None:
        children = list(mod.named_children())
        if depth >= max_depth or not children:
            pids: set[int] = set()
            sizes: dict[int, int] = {}
            for p in mod.parameters():
                if p.requires_grad:
                    pids.add(id(p))
                    sizes[id(p)] = p.numel()
            buckets.append((prefix or "<root>", pids, sizes))
            return
        # Direct parameters owned by `mod` itself
        direct_ids = {id(p) for p in mod.parameters(recurse=False) if p.requires_grad}
        if direct_ids:
            direct_sizes = {id(p): p.numel() for p in mod.parameters(recurse=False) if p.requires_grad}
            buckets.append((f"{prefix}.<direct>" if prefix else "<direct_params>", direct_ids, direct_sizes))
        for cname, child in children:
            _collect(child, f"{prefix}.{cname}" if prefix else cname, depth + 1)

    _collect(model, "", 0)

    # Deduplicate across the entire model
    all_sizes: dict[int, int] = {}
    owners: dict[int, list[str]] = {}
    for bname, pids, sizes in buckets:
        for pid in pids:
            all_sizes[pid] = sizes[pid]
            owners.setdefault(pid, []).append(bname)

    total = sum(all_sizes.values())
    shared_ids = {pid for pid, ow in owners.items() if len(ow) > 1}
    total_shared = sum(all_sizes[pid] for pid in shared_ids)

    breakdown: dict[str, dict[str, Any]] = {}
    for bname, pids, _ in buckets:
        excl = sum(all_sizes[pid] for pid in pids if pid not in shared_ids)
        sh = sum(all_sizes[pid] for pid in pids if pid in shared_ids)
        tot_b = excl + sh
        breakdown[bname] = {
            "exclusive_params": excl,
            "shared_params": sh,
            "params": tot_b,
            "exclusive_pct": round(100.0 * excl / max(total, 1), 2),
            "pct": round(100.0 * tot_b / max(total, 1), 2),
        }

    flags = [
        f"HEAD_OR_MODULE_DOMINANCE: `{k}` holds {v['pct']:.1f}% ({v['params']:,}/{total:,}) of trainable params"
        for k, v in breakdown.items()
        if v["pct"] >= 70.0
    ]
    if total_shared > 0:
        flags.append(
            f"SHARED_PARAMETERS: {total_shared:,} trainable params are shared across multiple submodules "
            f"(per-module `pct` sums exceed 100%; use `exclusive_pct` for disjoint attribution)."
        )
    return {
        "total_trainable": total,
        "total_shared_params": total_shared,
        "max_depth": max_depth,
        "modules": breakdown,
        "flags": flags,
    }


def check_zero_init_equivalence(
    base_model: Any,
    cand_model: Any,
    forward_fn: Callable[[Any], Any],
    *,
    atol: float = 1e-5,
    seed: int = 0,
) -> dict[str, Any]:
    """Verify exact shape/dtype/finiteness + bitwise vs tolerance equivalence without mutating caller state (8.3)."""
    import torch

    rng_saved = _capture_rng()
    base_modes = _capture_training_modes(base_model)
    cand_modes = _capture_training_modes(cand_model)
    try:
        base_model.eval()
        cand_model.eval()
        with torch.no_grad():
            torch.manual_seed(seed)
            y_base = forward_fn(base_model)
            torch.manual_seed(seed)
            y_cand = forward_fn(cand_model)
        shape_match = tuple(y_base.shape) == tuple(y_cand.shape)
        dtype_match = y_base.dtype == y_cand.dtype
        all_finite = bool(torch.isfinite(y_base).all().item() and torch.isfinite(y_cand).all().item())
        if not shape_match:
            return {
                "passed": False,
                "bitwise_equal": False,
                "within_tol": False,
                "shape_match": False,
                "dtype_match": dtype_match,
                "all_finite": all_finite,
                "base_shape": list(y_base.shape),
                "cand_shape": list(y_cand.shape),
                "max_abs_diff": float("inf"),
                "atol": atol,
            }
        bitwise = bool(dtype_match and torch.equal(y_base, y_cand))
        max_diff = float((y_cand.double() - y_base.double()).abs().max().item()) if all_finite else float("inf")
        within_tol = bool(all_finite and max_diff <= atol)
        return {
            "passed": bool(shape_match and dtype_match and all_finite and within_tol),
            "bitwise_equal": bitwise,
            "within_tol": within_tol,
            "shape_match": shape_match,
            "dtype_match": dtype_match,
            "all_finite": all_finite,
            "max_abs_diff": max_diff,
            "atol": atol,
        }
    finally:
        _restore_training_modes(base_modes)
        _restore_training_modes(cand_modes)
        _restore_rng(rng_saved)


def check_constant_shift_phantom_grad(
    model: Any,
    param: Any,
    forward_loss_fn: Callable[[Any], Any],
    *,
    shift_axis: int = 0,
    h: float = 1e-5,
    rtol: float = 1e-3,
    atol: float = 1e-5,
    num_random_dirs: int = 3,
    seed: int = 0,
) -> dict[str, Any]:
    """Central finite-difference directional gradient audit (8.4).

    Checks:
      1. Per-channel constant shift directions along `shift_axis` (detects single-channel phantom DC grads
         without false-triggering on symmetric quadratics like `(p - 0.5)^2` at `p = 0`).
      2. Scale direction `d = param / ||param||` when non-zero (catches frozen-alpha scale errors).
      3. Random unit directions (catches general detached-statistics gradient mismatches).

    Saves and restores exact parameter clone, all gradients, model mode, and RNG states in `finally`.
    """
    import torch

    rng_saved = _capture_rng()
    prev_modes = _capture_training_modes(model)
    orig_param = param.detach().clone()
    saved_grads = [None if p.grad is None else p.grad.detach().clone() for p in model.parameters()]
    try:
        model.eval()
        model.zero_grad(set_to_none=True)
        torch.manual_seed(seed)
        loss0 = forward_loss_fn(model)
        loss0_val = float(loss0.item())
        if loss0.requires_grad:
            loss0.backward()
        grad_is_none = param.grad is None
        # P1-4 fix: NEVER short-circuit when param.grad is None; treat AD as 0 and still run FD
        # so completely detached paths (e.g. `p.detach() * q`) are caught while truly unused params pass!
        g_ad = torch.zeros_like(orig_param, dtype=torch.float64) if grad_is_none else param.grad.detach().double().clone()

        def eval_at(p_val: Any) -> float:
            with torch.no_grad():
                param.copy_(p_val.to(param.dtype))
                torch.manual_seed(seed)
                return float(forward_loss_fn(model).item())

        def check_dir(name: str, d_raw: Any) -> dict[str, Any]:
            d = d_raw.double()
            norm = float(d.norm().item())
            if norm < 1e-12:
                return {"dir": name, "status": "skipped_zero_dir"}
            d = d / norm
            ad_val = float((g_ad * d).sum().item())
            lp = eval_at(orig_param.double() + h * d)
            lm = eval_at(orig_param.double() - h * d)
            fd_val = (lp - lm) / (2.0 * h)
            # One-sided kink check for non-differentiable boundaries (e.g. clamp/ReLU kinks)
            fd_right = (lp - loss0_val) / h
            fd_left = (loss0_val - lm) / h
            kink_gap = abs(fd_right - fd_left)
            if kink_gap > max(1e-2, 0.2 * max(abs(fd_right), abs(fd_left), 1e-6)):
                return {
                    "dir": name,
                    "status": "non_differentiable_boundary",
                    "ad": ad_val,
                    "fd_left": fd_left,
                    "fd_right": fd_right,
                    "mismatch": False,
                }
            abs_err = abs(ad_val - fd_val)
            tol = atol + rtol * abs(fd_val)
            mismatch = abs_err > tol
            phantom_dc = name.startswith("dc_") and (abs(fd_val) < atol) and (abs(ad_val) > atol)
            return {
                "dir": name,
                "status": "ok" if not mismatch else "mismatch",
                "ad": ad_val,
                "fd": fd_val,
                "abs_err": abs_err,
                "tol": tol,
                "mismatch": mismatch,
                "phantom_dc": phantom_dc,
            }

        results: list[dict[str, Any]] = []
        # 1. Per-channel / per-slice constant directions along shift_axis
        if param.ndim == 1:
            for idx in range(min(param.shape[0], 16)):
                d = torch.zeros_like(orig_param, dtype=torch.float64)
                d[idx] = 1.0
                results.append(check_dir(f"dc_elem_{idx}", d))
        else:
            axis = shift_axis % param.ndim
            other_shape = [s for i, s in enumerate(param.shape) if i != axis]
            total_slices = int(math.prod(other_shape))
            # Check up to 32 individual constant slices
            for flat_idx in range(min(total_slices, 32)):
                d = torch.zeros_like(orig_param, dtype=torch.float64)
                rem = flat_idx
                coords: list[int | slice] = []
                for dim_i, s in enumerate(param.shape):
                    if dim_i == axis:
                        coords.append(slice(None))
                    else:
                        coords.append(rem % s)
                        rem //= s
                d[tuple(coords)] = 1.0
                results.append(check_dir(f"dc_ch_{flat_idx}", d))

        # 2. Scale direction (catches frozen-alpha scale bug P1-2)
        if float(orig_param.double().norm().item()) > 1e-8:
            results.append(check_dir("scale_dir", orig_param.double()))

        # 3. Random unit directions
        gen = torch.Generator().manual_seed(seed + 17)
        for r_i in range(num_random_dirs):
            d = torch.randn(orig_param.shape, generator=gen, dtype=torch.float64)
            results.append(check_dir(f"rand_{r_i}", d))

        mismatches = [r for r in results if r.get("mismatch")]
        phantoms = [r for r in results if r.get("phantom_dc")]
        detached_grad_detected = bool(grad_is_none and len(mismatches) > 0)
        return {
            "passed": len(mismatches) == 0,
            "phantom_detected": len(phantoms) > 0,
            "grad_mismatch_detected": len(mismatches) > 0,
            "grad_is_none": grad_is_none,
            "detached_grad_detected": detached_grad_detected,
            "num_checked": len(results),
            "num_mismatches": len(mismatches),
            "num_phantom_dc": len(phantoms),
            "mismatches": mismatches[:6],
            "results": results,
        }
    finally:
        with torch.no_grad():
            param.copy_(orig_param)
        for p, g in zip(model.parameters(), saved_grads):
            p.grad = g
        _restore_training_modes(prev_modes)
        _restore_rng(rng_saved)


def check_two_step_grad_flow(
    model: Any,
    forward_loss_fn: Callable[[Any], Any],
    *,
    lr: float = 1e-2,
    steps: int = 2,
    clone_model: bool = True,
    seed: int = 0,
) -> dict[str, Any]:
    """Run `steps` Adam updates + post-final-step forward check without polluting caller model (8.5)."""
    import torch

    rng_saved = _capture_rng()
    work_model = copy.deepcopy(model) if clone_model else model
    prev_modes = _capture_training_modes(work_model)
    try:
        work_model.train()
        init_snap = {n: p.detach().clone() for n, p in work_model.named_parameters() if p.requires_grad}
        opt = torch.optim.Adam([p for p in work_model.parameters() if p.requires_grad], lr=lr)

        non_finite_grads: list[str] = []
        non_finite_params: list[str] = []
        per_tensor: dict[str, dict[str, Any]] = {}

        for step_idx in range(steps):
            opt.zero_grad(set_to_none=True)
            torch.manual_seed(seed + step_idx)
            loss = forward_loss_fn(work_model)
            if not torch.isfinite(loss).item():
                return {
                    "passed": False,
                    "error": f"non-finite loss at step {step_idx + 1}",
                    "post_step_forward_finite": False,
                }
            loss.backward()
            for name, p in work_model.named_parameters():
                if not p.requires_grad:
                    continue
                rec = per_tensor.setdefault(
                    name,
                    {"max_nonzero_ratio": 0.0, "max_grad_rms": 0.0, "init_was_zero": bool(init_snap[name].abs().max().item() == 0.0)},
                )
                if p.grad is not None:
                    if not torch.isfinite(p.grad).all().item():
                        non_finite_grads.append(name)
                    else:
                        g = p.grad.detach().float()
                        nz = float((g.abs() > 0).float().mean().item())
                        rms = float(g.square().mean().sqrt().item())
                        rec["max_nonzero_ratio"] = max(rec["max_nonzero_ratio"], nz)
                        rec["max_grad_rms"] = max(rec["max_grad_rms"], rms)
            opt.step()
            for name, p in work_model.named_parameters():
                if p.requires_grad and not torch.isfinite(p.detach()).all().item():
                    non_finite_params.append(name)

        # Mandatory post-final-step forward check (catches NaN/Inf induced by the last optimizer.step()!)
        with torch.no_grad():
            torch.manual_seed(seed + steps)
            post_loss = forward_loss_fn(work_model)
            post_finite = bool(torch.isfinite(post_loss).item())

        dead_params: list[str] = []
        partial_inactive: list[str] = []
        for name, p in work_model.named_parameters():
            if not p.requires_grad:
                continue
            upd_rms = float((p.detach() - init_snap[name]).float().square().mean().sqrt().item())
            rec = per_tensor[name]
            rec["param_update_rms"] = round(upd_rms, 8)
            rec["max_nonzero_ratio"] = round(rec["max_nonzero_ratio"], 4)
            rec["max_grad_rms"] = round(rec["max_grad_rms"], 8)
            if rec["max_nonzero_ratio"] == 0.0:
                rec["status"] = "zero_grad"
                dead_params.append(name)
            elif rec["max_nonzero_ratio"] < 1.0:
                rec["status"] = "partial_nonzero"
                partial_inactive.append(name)
            else:
                rec["status"] = "active"

        passed = (
            len(dead_params) == 0
            and len(non_finite_grads) == 0
            and len(non_finite_params) == 0
            and post_finite
        )
        return {
            "passed": passed,
            "post_step_forward_finite": post_finite,
            "total_trainable_tensors": len(init_snap),
            "active_tensors": len(init_snap) - len(dead_params),
            "dead_params": dead_params,
            "partial_inactive_params": partial_inactive,
            "non_finite_grads": sorted(set(non_finite_grads)),
            "non_finite_params": sorted(set(non_finite_params)),
            "per_tensor": per_tensor,
        }
    finally:
        _restore_training_modes(prev_modes)
        _restore_rng(rng_saved)


def check_split_cycle_r2(
    full_values: Any,
    train_end: int,
    val_end: int,
    test_end: int,
    cycle_len: int,
    *,
    phases: Any | None = None,
    eps: float = 1e-12,
) -> dict[str, Any]:
    """No-GPU Train-only periodic TEMPLATE R^2 check across splits (8.6).

    Reports periodic *template* R^2 (NOT raw forecast R^2), guards against zero-variance /
    constant series (returning None + 'undefined_zero_variance' instead of 1.0), checks
    missing phase bins, supports explicit calendar phase arrays, and marks Test R^2 as
    strictly post-hoc diagnostic (never for hyperparameter or period selection).
    """
    import numpy as np

    v = np.asarray(full_values, dtype=np.float64)
    if v.ndim != 2:
        raise ValueError(f"expected 2D [T, C] array, got shape {v.shape}")
    if not (0 < train_end < val_end < test_end <= v.shape[0]):
        raise ValueError(f"invalid split bounds ({train_end}, {val_end}, {test_end}) for T={v.shape[0]}")
    if cycle_len < 2:
        raise ValueError("cycle_len must be >= 2")

    if phases is None:
        ph_all = np.arange(v.shape[0], dtype=np.int64) % cycle_len
    else:
        ph_all = np.asarray(phases, dtype=np.int64)
        if ph_all.shape != (v.shape[0],):
            raise ValueError(f"phases shape {ph_all.shape} != ({v.shape[0]},)")

    tr = v[:train_end]
    mu = tr.mean(axis=0)
    sd = np.where(tr.std(axis=0) > 1e-8, tr.std(axis=0), 1.0)
    vs = (v - mu) / sd

    def build_tpl(s0: int, s1: int) -> tuple[Any, int]:
        sub = vs[s0:s1]
        ph = ph_all[s0:s1]
        tpl = np.zeros((cycle_len, sub.shape[1]), dtype=np.float64)
        missing = 0
        for p in range(cycle_len):
            m = ph == p
            if np.any(m):
                tpl[p] = sub[m].mean(axis=0)
            else:
                missing += 1
        return tpl - tpl.mean(axis=0, keepdims=True), missing

    t_tr, miss_tr = build_tpl(0, train_end)
    t_va, miss_va = build_tpl(train_end, val_end)
    t_te, miss_te = build_tpl(val_end, test_end)

    def safe_r2(target: Any, ref: Any) -> tuple[float | None, list[float | None], str]:
        den = float(np.sum(target ** 2))
        per_ch: list[float | None] = []
        for c in range(target.shape[1]):
            dc = float(np.sum(target[:, c] ** 2))
            if dc <= eps:
                per_ch.append(None)
            else:
                per_ch.append(round(float(1.0 - np.sum((target[:, c] - ref[:, c]) ** 2) / dc), 4))
        if den <= eps:
            return None, per_ch, "undefined_zero_variance"
        return round(float(1.0 - np.sum((target - ref) ** 2) / den), 4), per_ch, "ok"

    r2_va, per_va, st_va = safe_r2(t_va, t_tr)
    r2_te, per_te, st_te = safe_r2(t_te, t_tr)
    rms = lambda a: round(float(np.sqrt(np.mean(a ** 2))), 4)
    val_trap = bool(r2_va is not None and r2_te is not None and r2_va > 0.3 and r2_te < 0.0)
    return {
        "metric_scope": "periodic_template_r2_not_forecast_r2",
        "policy_note": "diagnostic_only_do_not_tune_or_select_period_using_test_r2",
        "ac_rms_train": rms(t_tr),
        "ac_rms_val": rms(t_va),
        "ac_rms_test": rms(t_te),
        "missing_bins": {"train": miss_tr, "val": miss_va, "test": miss_te},
        "template_r2_val": r2_va,
        "template_r2_test": r2_te,
        "status_val": st_va,
        "status_test": st_te,
        "per_channel_template_r2_val": per_va,
        "per_channel_template_r2_test": per_te,
        "val_trap_warning": val_trap,
    }


def _collect_py_files(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        p = Path(raw).expanduser().resolve()
        if p.is_file() and p.suffix == ".py":
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(p.rglob("*.py")))
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Static architecture & training-math flaw risk scanner for PyTorch code.")
    parser.add_argument("paths", nargs="+", help="Python files or directories to audit (read-only).")
    parser.add_argument("--fail-on-p0", action="store_true", help="Exit with status 2 if any P0 risk is detected.")
    args = parser.parse_args(argv)

    files = _collect_py_files(args.paths)
    if not files:
        print("No .py files found in target paths.", file=sys.stderr)
        return 1

    all_findings: list[dict[str, Any]] = []
    for f in files:
        all_findings.extend(scan_python_file(f))

    print(format_static_report(all_findings, files))
    if args.fail_on_p0 and any(x["severity"] == "P0" for x in all_findings):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
