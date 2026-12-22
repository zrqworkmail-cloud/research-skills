#!/usr/bin/env python3
"""Read-only static + dynamic CPU architecture audit tool for PyTorch / DL models.

Usage (Static AST/Regex Scan — zero PyTorch required):
    python3 audit_model_code.py path/to/model.py path/to/train.py

Usage (Dynamic PyTorch CPU Probes — importable helpers):
    from audit_model_code import (
        summarize_params,
        check_zero_init_equivalence,
        check_constant_shift_phantom_grad,
        check_two_step_grad_flow,
        check_split_cycle_r2,
    )
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path
from typing import Any, Callable


# ---------------------------------------------------------------------------
# 1. Static AST & Regex Scanner (pure stdlib)
# ---------------------------------------------------------------------------

_DETACH_NORM_HINTS = ("mean", "var", "std", "norm", "revin", "scale", "shift")
_LEAK_CONTEXT_HINTS = ("template", "cycle", "scaler", "standard", "fit", "mean", "std", "init_")
_FULL_ARRAY_ATTRS = re.compile(r"\b(splits\[['\"]train['\"]\]\.(values|data|series))\b(?!\s*\[\s*:)")
_QUAD_ATTN_HINTS = re.compile(r"\b(MultiheadAttention|scaled_dot_product_attention|einsum|matmul)\b")
_HEAD_SCALE_HINTS = re.compile(r"(horizon|pred_len|seq_len|lookback)\b")


def scan_python_file(path: Path) -> list[dict[str, Any]]:
    """Return structured P0/P1/P2 static findings with exact line numbers."""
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

    # Parse AST first so we ignore docstrings & comments accurately
    try:
        tree = ast.parse(text, filename=str(path))
    except SyntaxError as exc:
        add("P0", "syntax_error", exc.lineno or 1, f"Failed to parse Python AST: {exc.msg}")
        return findings

    # Build set of docstring line ranges to skip in line-level checks
    docstring_lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
                s = node.body[0].lineno
                e = node.body[0].end_lineno or s
                docstring_lines.update(range(s, e + 1))

    # AST-level checks (zero docstring/comment false positives)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr == "detach":
                lineno = node.lineno
                src = lines[lineno - 1] if 1 <= lineno <= len(lines) else ""
                if any(h in src.lower() for h in _DETACH_NORM_HINTS):
                    add(
                        "P0",
                        "phantom_grad_risk",
                        lineno,
                        "`.detach()` inside normalization/statistics path: verify upstream learnable params do not receive phantom DC/scale gradients.",
                    )
                else:
                    add(
                        "P2",
                        "detach_audit",
                        lineno,
                        "`.detach()` found: confirm gradient cutoff is intentional and does not sever a cancelling path.",
                    )
            elif isinstance(node.func, ast.Attribute) and node.func.attr == "Parameter":
                src = lines[node.lineno - 1]
                if "zeros" not in src and "ones" not in src:
                    add(
                        "P2",
                        "param_init_audit",
                        node.lineno,
                        "Non-zero `nn.Parameter` initialization: if part of an auxiliary branch, confirm zero-init residual gate for controlled A/B.",
                    )
        elif isinstance(node, ast.FunctionDef):
            fn_lower = node.name.lower()
            if any(h in fn_lower for h in _LEAK_CONTEXT_HINTS):
                src = "\n".join(lines[node.lineno - 1 : (node.end_lineno or node.lineno)])
                if "val" in src.lower() and "test" in src.lower() and "fit" in fn_lower:
                    add(
                        "P0",
                        "split_leak_audit",
                        node.lineno,
                        f"Function `{node.name}` references val/test inside a fitting/stat helper: verify Train-only fit boundary.",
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
                "BatchNorm detected: gradient accumulation / micro-batching will NOT be mathematically equivalent to full batch size.",
            )
        if _FULL_ARRAY_ATTRS.search(code_part):
            add(
                "P0",
                "train_slice_leak_risk",
                lineno,
                "Access to `splits['train'].values/data/series` without explicit `[:train_end]` slice: check whether Dataset stores the full series.",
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
                    "Attention/matmul near channel axis: verify O(C^2) vs O(C*K) peak VRAM on high-channel datasets (e.g., C>=321).",
                )

    sev_rank = {"P0": 0, "P1": 1, "P2": 2}
    findings.sort(key=lambda x: (sev_rank.get(x["severity"], 9), x["line"]))
    return findings


def format_static_report(all_findings: list[dict[str, Any]], scanned_files: list[Path]) -> str:
    counts = {"P0": 0, "P1": 0, "P2": 0}
    for f in all_findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    out = [
        f"Static Architecture Audit: scanned {len(scanned_files)} file(s) -> "
        f"P0={counts['P0']}, P1={counts['P1']}, P2={counts['P2']}",
        "-" * 100,
    ]
    if not all_findings:
        out.append("No static risk patterns matched. Still run dynamic CPU probes (params, phantom-grad, 2-step grad flow).")
        return "\n".join(out)
    for f in all_findings:
        out.append(
            f"[{f['severity']}] {f['file']}:{f['line']} ({f['category']})\n"
            f"     {f['message']}\n"
            f"     > {f['snippet']}"
        )
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 2. Dynamic PyTorch CPU Diagnostic Probes (importable by audit scripts)
# ---------------------------------------------------------------------------

def summarize_params(model: Any, *, max_depth: int = 1) -> dict[str, Any]:
    """Return exact trainable parameter counts & percentages by top-level submodule."""
    total = sum(p.numel() for p in model.parameters() if p.requires_grad)
    breakdown: dict[str, dict[str, Any]] = {}
    for name, child in model.named_children():
        n = sum(p.numel() for p in child.parameters() if p.requires_grad)
        pct = (100.0 * n / total) if total > 0 else 0.0
        breakdown[name] = {"params": n, "pct": round(pct, 2)}
    direct = sum(p.numel() for p in model.parameters(recurse=False) if p.requires_grad)
    if direct > 0:
        breakdown["<direct_params>"] = {"params": direct, "pct": round(100.0 * direct / max(total, 1), 2)}
    flags = [
        f"HEAD_OR_MODULE_DOMINANCE: `{k}` holds {v['pct']:.1f}% ({v['params']:,}/{total:,}) of trainable params"
        for k, v in breakdown.items()
        if v["pct"] >= 70.0
    ]
    return {"total_trainable": total, "modules": breakdown, "flags": flags}


def check_zero_init_equivalence(
    base_model: Any,
    cand_model: Any,
    forward_fn: Callable[[Any], Any],
    *,
    atol: float = 1e-5,
) -> dict[str, Any]:
    """Verify candidate model with auxiliary branch matches base output identically at init (eval mode)."""
    import torch

    base_model.eval()
    cand_model.eval()
    with torch.no_grad():
        y_base = forward_fn(base_model)
        y_cand = forward_fn(cand_model)
        max_diff = float((y_cand - y_base).abs().max().item())
    return {"passed": max_diff <= atol, "max_abs_diff": max_diff, "atol": atol}


def check_constant_shift_phantom_grad(
    model: Any,
    param: Any,
    forward_loss_fn: Callable[[Any], Any],
    *,
    shift_axis: int = 0,
    delta: float = 1.0,
) -> dict[str, Any]:
    """Detect phantom DC gradients: forward invariant to constant shift along `shift_axis`, yet backprop grad != 0."""
    import torch

    model.eval()
    model.zero_grad(set_to_none=True)
    loss0 = forward_loss_fn(model)
    with torch.no_grad():
        param.add_(delta)
        loss1 = forward_loss_fn(model)
        param.sub_(delta)
    fwd_diff = float(abs(loss1.item() - loss0.item()))

    model.zero_grad(set_to_none=True)
    loss = forward_loss_fn(model)
    loss.backward()
    if param.grad is None:
        return {"phantom_detected": False, "fwd_loss_diff": fwd_diff, "dc_grad_max": 0.0, "ac_grad_rms": 0.0}
    g = param.grad.detach().float()
    dc_grad = g.mean(dim=shift_axis)
    ac_grad = g - dc_grad.unsqueeze(shift_axis)
    dc_max = float(dc_grad.abs().max().item())
    ac_rms = float(ac_grad.square().mean().sqrt().item())
    # Phantom gradient: forward nearly invariant (<1e-4) while backward DC gradient is significant (>1e-4)
    phantom = (fwd_diff < 1e-4) and (dc_max > 1e-4)
    return {
        "phantom_detected": phantom,
        "fwd_loss_diff": fwd_diff,
        "dc_grad_max": dc_max,
        "ac_grad_rms": ac_rms,
    }


def check_two_step_grad_flow(
    model: Any,
    forward_loss_fn: Callable[[Any], Any],
    *,
    lr: float = 1e-2,
    steps: int = 2,
) -> dict[str, Any]:
    """Run 2 Adam steps to verify zero-init branches escape saddle points and every trainable param receives grad."""
    import torch

    model.train()
    opt = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
    seen_nonzero: set[str] = set()
    non_finite: list[str] = []
    for _ in range(steps):
        opt.zero_grad(set_to_none=True)
        loss = forward_loss_fn(model)
        if not torch.isfinite(loss).item():
            return {"passed": False, "error": "non-finite loss", "dead_params": []}
        loss.backward()
        for name, p in model.named_parameters():
            if not p.requires_grad:
                continue
            if p.grad is not None:
                if not torch.isfinite(p.grad).all().item():
                    non_finite.append(name)
                elif p.grad.abs().max().item() > 0.0:
                    seen_nonzero.add(name)
        opt.step()
    all_trainable = [n for n, p in model.named_parameters() if p.requires_grad]
    dead = [n for n in all_trainable if n not in seen_nonzero]
    return {
        "passed": (len(dead) == 0 and len(non_finite) == 0),
        "total_trainable_tensors": len(all_trainable),
        "active_tensors": len(seen_nonzero),
        "dead_params": dead,
        "non_finite_params": non_finite,
    }


def check_split_cycle_r2(
    full_values: Any,
    train_end: int,
    val_end: int,
    test_end: int,
    cycle_len: int,
) -> dict[str, float]:
    """No-GPU X-ray: test whether a Train-only static periodic template generalizes to Val and Test."""
    import numpy as np

    v = np.asarray(full_values, dtype=np.float64)
    tr = v[:train_end]
    mu = tr.mean(axis=0)
    sd = np.where(tr.std(axis=0) > 1e-8, tr.std(axis=0), 1.0)
    vs = (v - mu) / sd

    def aligned_ac(s0: int, s1: int) -> Any:
        sub = vs[s0:s1]
        ph = np.arange(s0, s1) % cycle_len
        tpl = np.zeros((cycle_len, sub.shape[1]), dtype=np.float64)
        for p in range(cycle_len):
            m = ph == p
            if np.any(m):
                tpl[p] = sub[m].mean(axis=0)
        return tpl - tpl.mean(axis=0, keepdims=True)

    t_tr = aligned_ac(0, train_end)
    t_va = aligned_ac(train_end, val_end)
    t_te = aligned_ac(val_end, test_end)
    r2_va = float(1.0 - np.sum((t_va - t_tr) ** 2) / max(np.sum(t_va ** 2), 1e-12))
    r2_te = float(1.0 - np.sum((t_te - t_tr) ** 2) / max(np.sum(t_te ** 2), 1e-12))
    rms = lambda a: float(np.sqrt(np.mean(a ** 2)))
    return {
        "ac_rms_train": round(rms(t_tr), 4),
        "ac_rms_val": round(rms(t_va), 4),
        "ac_rms_test": round(rms(t_te), 4),
        "r2_val": round(r2_va, 4),
        "r2_test": round(r2_te, 4),
        "val_trap_warning": (r2_va > 0.3 and r2_te < 0.0),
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
    parser = argparse.ArgumentParser(description="Static architecture & training-math flaw scanner for PyTorch code.")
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
