#!/usr/bin/env python3
"""Portable read-only health check & error-anatomy diagnostics for experiment runs.

Works in any project whose run directories contain `metrics.json` and/or `history.json`
(and optionally `test_pred.npy` + `test_true.npy`). Pure stdlib for curve diagnostics;
`numpy` is loaded lazily only when `.npy` prediction arrays are present.

Usage:
  python3 diagnose_runs.py --latest 5
  python3 diagnose_runs.py runs/<run_name>
  python3 diagnose_runs.py --protocol tfb-native --only-flagged --no-preds
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


def _pick(mapping: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return default


def _analyze_curve(metrics: dict[str, Any], history: list[dict[str, Any]]) -> dict[str, Any]:
    tcfg = metrics.get("train_config", {}) if isinstance(metrics.get("train_config"), dict) else {}
    protocol = str(tcfg.get("training_protocol", metrics.get("training_protocol", "legacy")))
    loss_fn = str(tcfg.get("loss_fn", "mse"))
    default_max_ep = 100 if protocol == "tfb-native" else 60
    default_pat = 10 if protocol == "tfb-native" else 8
    max_ep = int(_pick(tcfg, "epochs", "train_epochs", default=default_max_ep))
    patience = int(_pick(tcfg, "patience", default=default_pat))
    ep_run = int(_pick(metrics, "epochs_run", default=len(history)))

    train_losses: list[float] = []
    val_losses: list[float] = []
    lrs: list[float | None] = []
    for row in history:
        tr = _pick(row, "train_loss", "train_mse", "train")
        va = _pick(row, "val_loss", "val_mse", "val")
        lr = _pick(row, "lr", "learning_rate")
        if tr is not None:
            train_losses.append(float(tr))
        if va is not None:
            val_losses.append(float(va))
        lrs.append(float(lr) if lr is not None else None)

    best_ep = int(_pick(metrics, "best_epoch", default=0))
    if best_ep <= 0 and val_losses:
        best_ep = min(range(len(val_losses)), key=lambda i: val_losses[i]) + 1

    best_idx = max(0, min(len(history) - 1, best_ep - 1))
    tr_best = train_losses[best_idx] if best_idx < len(train_losses) else float("nan")
    tr_last = train_losses[-1] if train_losses else float("nan")
    va_best = val_losses[best_idx] if best_idx < len(val_losses) else float("nan")
    va_last = val_losses[-1] if val_losses else float("nan")
    lr_best = lrs[best_idx] if best_idx < len(lrs) else None
    lr_last = lrs[-1] if lrs else None

    post_idx = min(len(history) - 1, best_idx + 5)
    tr_post5 = train_losses[post_idx] if post_idx < len(train_losses) else tr_last
    va_post5 = val_losses[post_idx] if post_idx < len(val_losses) else va_last

    tr_drop_5 = (tr_best - tr_post5) / tr_best * 100.0 if math.isfinite(tr_best) and tr_best > 0 else 0.0
    va_rise_5 = (va_post5 - va_best) / va_best * 100.0 if math.isfinite(va_best) and va_best > 0 else 0.0
    tr_drop_end = (tr_best - tr_last) / tr_best * 100.0 if math.isfinite(tr_best) and tr_best > 0 else 0.0
    va_rise_end = (va_last - va_best) / va_best * 100.0 if math.isfinite(va_best) and va_best > 0 else 0.0

    val_block = metrics.get("val", {}) if isinstance(metrics.get("val"), dict) else {}
    val_batch_mse = float(_pick(val_block, "mse", "loss", default=va_best))
    val_diag_block = metrics.get("val_diagnostics", {}) if isinstance(metrics.get("val_diagnostics"), dict) else {}
    val_elem_mse = float(_pick(val_diag_block, "element_mse", default=val_batch_mse))
    val_agg_diff_pct = (
        (val_batch_mse - val_elem_mse) / val_elem_mse * 100.0
        if math.isfinite(val_elem_mse) and val_elem_mse > 0
        else 0.0
    )

    max_bad_before_best = 0
    cur_bad = 0
    cur_best = float("inf")
    for vl in val_losses[: best_idx + 1]:
        if vl < cur_best or (protocol == "tfb-native" and vl == cur_best):
            cur_best = vl
            max_bad_before_best = max(max_bad_before_best, cur_bad)
            cur_bad = 0
        else:
            cur_bad += 1

    flags: list[str] = []
    if any(not math.isfinite(x) for x in train_losses + val_losses):
        flags.append("NON_FINITE")
    if 0 < best_ep <= 2:
        flags.append(f"VERY_EARLY_STOP(ep={best_ep})")
    elif 0 < best_ep <= 5:
        flags.append(f"EARLY_STOP(ep={best_ep})")
    if ep_run >= max_ep and (best_ep >= max_ep - 5 or (lr_last is not None and lr_last < 1e-7)):
        lr_tag = f"lr={lr_last:.1e}" if lr_last is not None else f"ep={ep_run}"
        flags.append(f"MAX_EP_OR_LOW_LR({lr_tag})")
    if tr_drop_end >= 5.0 and va_rise_end >= 2.0:
        flags.append(f"OVERFIT_DIVERGE(tr-{tr_drop_end:.1f}%/val+{va_rise_end:.1f}%)")
    if math.isfinite(va_best) and math.isfinite(va_last) and va_best > 0 and va_last > va_best * 1.20:
        flags.append(f"VAL_SPIKE(+{(va_last / va_best - 1) * 100:.0f}%)")
    if abs(val_agg_diff_pct) >= 1.0:
        flags.append(f"VAL_AGG_GAP({val_agg_diff_pct:+.1f}%)")
    if max_bad_before_best >= max(1, patience - 2):
        flags.append(f"NEAR_PATIENCE_RECOVERY({max_bad_before_best}/{patience})")
    if len(val_losses) >= 4 and ep_run < max_ep and val_losses[-1] < val_losses[-2] < val_losses[-3]:
        flags.append("STOPPED_WHILE_DESCENDING")

    return {
        "protocol": protocol,
        "loss_fn": loss_fn,
        "best_ep": best_ep,
        "ep_run": ep_run,
        "max_ep": max_ep,
        "patience": patience,
        "lr_best": lr_best,
        "lr_last": lr_last,
        "train_at_best": tr_best,
        "train_last": tr_last,
        "val_batch_mse": val_batch_mse,
        "val_elem_mse": val_elem_mse,
        "val_agg_diff_pct": val_agg_diff_pct,
        "post5_train_drop_pct": tr_drop_5,
        "post5_val_rise_pct": va_rise_5,
        "post_end_train_drop_pct": tr_drop_end,
        "post_end_val_rise_pct": va_rise_end,
        "flags": flags,
    }


def _analyze_val_diagnostics(metrics: dict[str, Any]) -> dict[str, Any]:
    diag = metrics.get("val_diagnostics")
    if not isinstance(diag, dict):
        return {}
    out: dict[str, Any] = {}
    segs = diag.get("by_horizon_segment", [])
    if segs:
        near = float(segs[0]["mse"])
        far = float(segs[-1]["mse"])
        out["horizon_segments"] = [
            {"range": f"{s['first_step']}-{s['last_step']}", "mse": float(s["mse"])} for s in segs
        ]
        out["horizon_drift_ratio"] = far / near if near > 0 else float("nan")
    by_ch = diag.get("by_channel", {})
    if isinstance(by_ch, dict) and by_ch:
        items = sorted(((k, float(v["mse"])) for k, v in by_ch.items()), key=lambda kv: -kv[1])
        total_mse_sum = sum(v for _, v in items)
        out["channel_count"] = len(items)
        out["top_worst_channels"] = [
            {
                "channel": k,
                "mse": v,
                "share_pct": (v / total_mse_sum * 100.0) if total_mse_sum > 0 else 0.0,
            }
            for k, v in items[:3]
        ]
    return out


def _analyze_predictions(run_dir: Path, chunk_size: int = 512) -> dict[str, Any] | None:
    pred_path = run_dir / "test_pred.npy"
    true_path = run_dir / "test_true.npy"
    if not (pred_path.is_file() and true_path.is_file()):
        return None
    try:
        import numpy as np
    except ImportError:
        return {"skipped": "numpy not installed"}

    pred = np.load(pred_path, mmap_mode="r")
    true = np.load(true_path, mmap_mode="r")
    if pred.shape != true.shape or pred.ndim != 3:
        return {"error": f"unexpected shape pred={pred.shape} true={true.shape}"}

    n, horizon, channels = pred.shape
    total_elems = n * horizon * channels
    if total_elems == 0:
        return {"error": "empty prediction array"}

    sum_p = sum_t = sum_e = 0.0
    sum_p2 = sum_t2 = sum_e2 = 0.0
    lags = [1] + ([24] if horizon > 24 else [])
    lag_prod = {lag: 0.0 for lag in lags}
    lag_e0 = {lag: 0.0 for lag in lags}
    lag_e1 = {lag: 0.0 for lag in lags}
    lag_e0_sq = {lag: 0.0 for lag in lags}
    lag_e1_sq = {lag: 0.0 for lag in lags}
    lag_cnt = {lag: 0 for lag in lags}

    for i in range(0, n, chunk_size):
        p = np.asarray(pred[i : i + chunk_size], dtype=np.float64)
        t = np.asarray(true[i : i + chunk_size], dtype=np.float64)
        e = p - t
        sum_p += p.sum()
        sum_t += t.sum()
        sum_e += e.sum()
        sum_p2 += np.square(p).sum()
        sum_t2 += np.square(t).sum()
        sum_e2 += np.square(e).sum()
        for lag in lags:
            a = e[:, :-lag, :]
            b = e[:, lag:, :]
            lag_prod[lag] += (a * b).sum()
            lag_e0[lag] += a.sum()
            lag_e1[lag] += b.sum()
            lag_e0_sq[lag] += np.square(a).sum()
            lag_e1_sq[lag] += np.square(b).sum()
            lag_cnt[lag] += a.size

    mean_p = sum_p / total_elems
    mean_t = sum_t / total_elems
    bias = sum_e / total_elems
    mse = sum_e2 / total_elems
    var_p = max(0.0, sum_p2 / total_elems - mean_p * mean_p)
    var_t = max(0.0, sum_t2 / total_elems - mean_t * mean_t)

    std_ratio = math.sqrt(var_p / var_t) if var_t > 0 else float("nan")
    nmse = mse / var_t if var_t > 0 else float("nan")
    bias_share_pct = (bias * bias) / mse * 100.0 if mse > 0 else 0.0

    autocorr = {}
    for lag in lags:
        cnt = lag_cnt[lag]
        ma = lag_e0[lag] / cnt
        mb = lag_e1[lag] / cnt
        cov = lag_prod[lag] / cnt - ma * mb
        va = max(0.0, lag_e0_sq[lag] / cnt - ma * ma)
        vb = max(0.0, lag_e1_sq[lag] / cnt - mb * mb)
        denom = math.sqrt(va * vb)
        autocorr[f"lag{lag}"] = cov / denom if denom > 0 else 0.0

    pred_flags: list[str] = []
    if math.isfinite(std_ratio) and std_ratio < 0.70:
        pred_flags.append(f"VARIANCE_COLLAPSE(std_ratio={std_ratio:.2f})")
    if bias_share_pct >= 5.0:
        pred_flags.append(f"HIGH_BIAS({bias_share_pct:.1f}%_of_MSE)")
    if math.isfinite(nmse) and nmse >= 0.85:
        pred_flags.append(f"WEAK_SKILL(NMSE={nmse:.2f})")
    if "lag24" in autocorr and abs(autocorr["lag24"]) >= 0.35:
        pred_flags.append(f"RESIDUAL_PERIODICITY(lag24={autocorr['lag24']:+.2f})")

    return {
        "shape": [n, horizon, channels],
        "test_mse_recomputed": mse,
        "nmse_vs_var": nmse,
        "r2": 1.0 - nmse if math.isfinite(nmse) else float("nan"),
        "bias": bias,
        "bias_share_pct": bias_share_pct,
        "std_ratio": std_ratio,
        "residual_autocorr": autocorr,
        "flags": pred_flags,
    }


def diagnose_run(run_dir: Path, *, include_preds: bool = True) -> dict[str, Any] | None:
    m_path = run_dir / "metrics.json"
    h_path = run_dir / "history.json"
    if not (m_path.is_file() or h_path.is_file()):
        return None
    metrics = json.loads(m_path.read_text(encoding="utf-8")) if m_path.is_file() else {}
    history = json.loads(h_path.read_text(encoding="utf-8")) if h_path.is_file() else []
    if not history:
        return None

    mcfg = metrics.get("model_config", {}) if isinstance(metrics.get("model_config"), dict) else {}
    curve = _analyze_curve(metrics, history)
    val_diag = _analyze_val_diagnostics(metrics)
    pred_diag = _analyze_predictions(run_dir) if include_preds else None

    all_flags = list(curve["flags"])
    if pred_diag and "flags" in pred_diag:
        all_flags.extend(pred_diag["flags"])

    val_elem = curve["val_elem_mse"]
    test_block = metrics.get("test", {}) if isinstance(metrics.get("test"), dict) else {}
    test_mse = float(test_block["mse"]) if "mse" in test_block else None
    test_mae = float(test_block["mae"]) if "mae" in test_block else None
    test_val_pct = (
        (test_mse - val_elem) / val_elem * 100.0
        if test_mse is not None and math.isfinite(val_elem) and val_elem > 0
        else None
    )

    params_block = metrics.get("parameters")
    params_total = params_block.get("total", 0) if isinstance(params_block, dict) else int(params_block or 0)

    return {
        "run_name": run_dir.name,
        "run_path": str(run_dir),
        "dataset": str(_pick(metrics, "dataset", default="?")),
        "lookback": _pick(mcfg, "lookback", "seq_len", default="?"),
        "horizon": _pick(mcfg, "horizon", "pred_len", default="?"),
        "seed": _pick(metrics, "seed", default="?"),
        "params": params_total,
        "test_mse": test_mse,
        "test_mae": test_mae,
        "test_vs_val_pct": test_val_pct,
        "curve": curve,
        "val_diagnostics": val_diag,
        "pred_diagnostics": pred_diag,
        "flags": all_flags,
    }


def _print_detail(rep: dict[str, Any]) -> None:
    c = rep["curve"]
    vd = rep["val_diagnostics"]
    pd = rep["pred_diagnostics"]
    status = "OK" if not rep["flags"] else " | ".join(rep["flags"])
    lr_str = (
        f"{c['lr_best']:.2e}->{c['lr_last']:.2e}"
        if c["lr_best"] is not None and c["lr_last"] is not None
        else "n/a"
    )
    print(f"\n=== {rep['run_name']} ===")
    print(
        f"  Task: {rep['dataset']} {rep['lookback']}->{rep['horizon']} | proto={c['protocol']} "
        f"| seed={rep['seed']} | params={rep['params']:,}"
    )
    print(
        f"  Curve: best_ep={c['best_ep']}/{c['ep_run']} (max {c['max_ep']}, pat {c['patience']}) "
        f"| lr={lr_str}"
    )
    print(
        f"  Train/Val: train={c['train_at_best']:.4f}->{c['train_last']:.4f} "
        f"(post5: tr-{c['post5_train_drop_pct']:.1f}%, val+{c['post5_val_rise_pct']:.1f}%) "
        f"| val_elem={c['val_elem_mse']:.4f} (batch_diff={c['val_agg_diff_pct']:+.2f}%)"
    )
    if rep["test_mse"] is not None:
        mae_s = f", MAE={rep['test_mae']:.4f}" if rep["test_mae"] is not None else ""
        tv_s = f" (drift ref vs Val: {rep['test_vs_val_pct']:+.1f}%)" if rep["test_vs_val_pct"] is not None else ""
        print(f"  Test (post-hoc): MSE={rep['test_mse']:.4f}{mae_s}{tv_s}")
    if vd:
        segs = vd.get("horizon_segments", [])
        if segs:
            seg_str = ", ".join(f"{s['range']}:{s['mse']:.4f}" for s in segs)
            print(f"  Val Horizon: {seg_str} (far/near={vd['horizon_drift_ratio']:.2f}x)")
        top_ch = vd.get("top_worst_channels", [])
        if top_ch:
            ch_str = ", ".join(f"{x['channel']}={x['mse']:.3f} ({x['share_pct']:.0f}%)" for x in top_ch)
            print(f"  Val Worst Channels (of {vd['channel_count']}): {ch_str}")
    if pd:
        if "skipped" in pd:
            print(f"  Test Anatomy: skipped ({pd['skipped']})")
        elif "error" in pd:
            print(f"  Test Anatomy: error ({pd['error']})")
        else:
            ac_str = ", ".join(f"{k}={v:+.2f}" for k, v in pd["residual_autocorr"].items())
            print(
                f"  Test Anatomy: NMSE={pd['nmse_vs_var']:.3f} (R2={pd['r2']:.3f}) "
                f"| std_ratio={pd['std_ratio']:.2f} | bias_share={pd['bias_share_pct']:.2f}% "
                f"| resid_ac({ac_str})"
            )
    print(f"  Verdict: {status}")


def _print_table(reports: list[dict[str, Any]]) -> None:
    header = (
        f"{'Dataset':11s} {'L->H':7s} {'Proto':10s} {'Ep':>6s} | "
        f"{'ValElem':>7s} {'TestMSE':>7s} {'T/V%':>6s} | "
        f"{'NMSE':>5s} {'StdR':>4s} {'Lag24':>6s} | {'Run / Flags'}"
    )
    print(header)
    print("-" * 115)
    for rep in reports:
        c = rep["curve"]
        pd = rep["pred_diagnostics"]
        lh = f"{rep['lookback']}->{rep['horizon']}"
        ep_s = f"{c['best_ep']}/{c['ep_run']}"
        tm_s = f"{rep['test_mse']:7.4f}" if rep["test_mse"] is not None else "   -   "
        tv_s = f"{rep['test_vs_val_pct']:+5.1f}%" if rep["test_vs_val_pct"] is not None else "   -  "
        nmse_s = f"{pd['nmse_vs_var']:.2f}" if pd and "nmse_vs_var" in pd else "  -  "
        std_s = f"{pd['std_ratio']:.2f}" if pd and "std_ratio" in pd else " -  "
        ac24 = pd["residual_autocorr"].get("lag24") if pd and "residual_autocorr" in pd else None
        ac_s = f"{ac24:+.2f}" if ac24 is not None else "  -   "
        short_name = rep["run_name"].split("--")[0][:34]
        flag_s = "OK" if not rep["flags"] else ", ".join(rep["flags"])
        print(
            f"{rep['dataset']:11s} {lh:7s} {c['protocol']:10s} {ep_s:>6s} | "
            f"{c['val_elem_mse']:7.4f} {tm_s} {tv_s} | "
            f"{nmse_s:>5s} {std_s:>4s} {ac_s:>6s} | {short_name} [{flag_s}]"
        )


def _discover_runs(args: argparse.Namespace) -> list[Path]:
    if args.run_dirs:
        return [Path(p).resolve() for p in args.run_dirs]
    root = Path(args.runs_root).resolve()
    if not root.is_dir():
        raise SystemExit(f"runs root not found: {root} (pass run_dirs or --runs-root)")
    candidates = [
        d for d in root.iterdir()
        if d.is_dir() and ((d / "metrics.json").is_file() or (d / "history.json").is_file())
    ]
    if args.latest is not None:
        def _mtime(d: Path) -> float:
            for fname in ("metrics.json", "history.json"):
                f = d / fname
                if f.is_file():
                    return f.stat().st_mtime
            return d.stat().st_mtime

        candidates.sort(key=_mtime, reverse=True)
        return candidates[: args.latest]
    return sorted(candidates)


def main() -> None:
    parser = argparse.ArgumentParser(description="Portable read-only health check for experiment runs.")
    parser.add_argument("run_dirs", nargs="*", help="Specific run directories to diagnose.")
    parser.add_argument(
        "--runs-root",
        default=str(Path.cwd() / "runs"),
        help="Root directory containing run subfolders (default: ./runs).",
    )
    parser.add_argument("--protocol", help="Filter by training protocol (e.g. tfb-native, legacy).")
    parser.add_argument("--dataset", help="Filter by dataset name (case-insensitive).")
    parser.add_argument("--latest", type=int, help="Inspect only the N most recently updated runs.")
    parser.add_argument("--only-flagged", action="store_true", help="Show only runs with warning flags.")
    parser.add_argument("--no-preds", action="store_true", help="Skip loading test_pred.npy / test_true.npy.")
    parser.add_argument("--detail", action="store_true", help="Always print full per-run cards.")
    parser.add_argument("--json-out", help="Optional path to save full diagnostic JSON.")
    args = parser.parse_args()

    run_dirs = _discover_runs(args)
    reports: list[dict[str, Any]] = []
    for d in run_dirs:
        rep = diagnose_run(d, include_preds=not args.no_preds)
        if rep is None:
            continue
        if args.protocol and rep["curve"]["protocol"] != args.protocol:
            continue
        if args.dataset and rep["dataset"].lower() != args.dataset.lower():
            continue
        if args.only_flagged and not rep["flags"]:
            continue
        reports.append(rep)

    print(f"Diagnosed {len(reports)} run(s) (flagged: {sum(1 for r in reports if r['flags'])}).")
    if not reports:
        return

    if args.detail or len(reports) <= 5:
        for rep in reports:
            _print_detail(rep)
    else:
        _print_table(reports)

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(reports, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nSaved JSON report to {out_path}")


if __name__ == "__main__":
    main()
