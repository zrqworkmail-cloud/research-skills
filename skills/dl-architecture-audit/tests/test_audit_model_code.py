"""Positive, negative, and boundary regression tests for dl-architecture-audit (Section VIII)."""

from __future__ import annotations

import math
from pathlib import Path
import sys
import tempfile

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

torch.set_num_threads(4)
sys.path.insert(0, "/home/dmin/projects/research-skills/skills/dl-architecture-audit/scripts")
sys.path.insert(0, "/home/dmin/projects/M3-Next-Lab")

import audit_model_code as amc


def test_8_1_static_ast_leakage_and_no_grad() -> None:
    code = '''
def fit_template(splits, train_end, test_end, ends, k):
    """Docstring mentioning val and test should never trigger."""
    bad1 = splits["train"].values[:]
    bad2 = splits["train"].values[:test_end]
    bad3 = splits["train"].values[:train_end + 1]
    bad4 = splits["train"].values
    good1 = splits["train"].values[:train_end]
    good2 = splits["train"].values[0:train_end]
    good3 = splits["train"].values[:ends[0]]
    dyn = splits["train"].values[:k]
    return bad1, bad2, bad3, bad4, good1, good2, good3, dyn

def fit_clean(values, train_end):
    # comment mentioning test and val must NOT trigger
    return values[:train_end].mean()

class DummyMod:
    def forward(self, x):
        with torch.no_grad():
            alpha = x.mean()
        return x * alpha
'''
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as tf:
        tf.write(code)
        p = Path(tf.name)
    try:
        findings = amc.scan_python_file(p)
        by_line = {(f["line"], f["category"], f["severity"]) for f in findings}
        # Lines 4,5,6,7 are bad1..bad4 -> all P0 train_slice_leak_risk
        for ln in (4, 5, 6, 7):
            assert (ln, "train_slice_leak_risk", "P0") in by_line, f"Missed P0 on line {ln}: {findings}"
        # Lines 8,9,10 are good1..good3 -> ZERO flags!
        for ln in (8, 9, 10):
            assert not any(f["line"] == ln for f in findings), f"False positive on safe line {ln}: {findings}"
        # Line 11 is dynamic [:k] -> P2 manual verify
        assert (11, "train_slice_manual_verify", "P2") in by_line
        # Line 14 fit_clean (has `values` param and comment with test/val) -> ZERO flags!
        assert not any(f["line"] == 14 for f in findings), f"False positive on fit_clean: {findings}"
        # Line 20 torch.no_grad() in forward -> P1 no_grad_learnable_risk
        assert (20, "no_grad_learnable_risk", "P1") in by_line
    finally:
        p.unlink(missing_ok=True)


def test_8_2_summarize_params_shared_and_depth() -> None:
    class SharedParamM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.a = nn.Linear(2, 2, bias=False)
            self.b = nn.Linear(2, 2, bias=False)
            self.b.weight = self.a.weight  # shared 4 params
            self.c = nn.Sequential(nn.Linear(2, 3, bias=False))  # 6 exclusive params

    m = SharedParamM()
    r1 = amc.summarize_params(m, max_depth=1)
    assert r1["total_trainable"] == 10
    assert r1["total_shared_params"] == 4
    assert r1["modules"]["a"]["exclusive_params"] == 0 and r1["modules"]["a"]["shared_params"] == 4
    assert r1["modules"]["b"]["exclusive_params"] == 0 and r1["modules"]["b"]["shared_params"] == 4
    assert r1["modules"]["c"]["exclusive_params"] == 6 and r1["modules"]["c"]["shared_params"] == 0
    assert any("SHARED_PARAMETERS" in fl for fl in r1["flags"])

    r2 = amc.summarize_params(m, max_depth=2)
    assert "c.0" in r2["modules"] and r2["modules"]["c.0"]["exclusive_params"] == 6


def test_8_3_zero_init_equivalence_no_broadcast_and_state_restore() -> None:
    class M1(nn.Module):
        def forward(self): return torch.zeros(2, 1)

    class M2(nn.Module):
        def forward(self): return torch.zeros(2, 2)

    m1, m2 = M1(), M2()
    m1.train(); m2.train()
    res = amc.check_zero_init_equivalence(m1, m2, lambda m: m())
    assert res["passed"] is False and res["shape_match"] is False
    assert m1.training is True and m2.training is True

    # Identical tensors -> bitwise_equal=True
    m3 = M1()
    res_ok = amc.check_zero_init_equivalence(m1, m3, lambda m: m())
    assert res_ok["passed"] is True and res_ok["bitwise_equal"] is True


def test_8_4_central_fd_phantom_and_real_matched_regression() -> None:
    # 1. Counterexample: (p - 0.5)^2 at p=0 MUST NOT false-positive!
    class QuadM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.p = nn.Parameter(torch.tensor([0.0], dtype=torch.float64))

        def forward(self): return (self.p - 0.5).pow(2).sum()

    qm = QuadM()
    r_quad = amc.check_constant_shift_phantom_grad(qm, qm.p, lambda m: m())
    assert r_quad["passed"] is True and r_quad["phantom_detected"] is False

    # 2. Counterexample: single-element phantom grad p0 - p0.detach() + p1 MUST be caught!
    class SinglePhantomM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.p = nn.Parameter(torch.tensor([0.0, 0.0], dtype=torch.float64))

        def forward(self): return (self.p[0] - self.p[0].detach()) + self.p[1]

    spm = SinglePhantomM()
    r_sp = amc.check_constant_shift_phantom_grad(spm, spm.p, lambda m: m())
    assert r_sp["passed"] is False and r_sp["phantom_detected"] is True

    # 3. Exact float32 tiny parameter restoration (1e-8 must NOT be wiped to 0!)
    class TinyM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.p = nn.Parameter(torch.tensor([1e-8], dtype=torch.float32))

        def forward(self): return (self.p * 2.0).sum()

    tm = TinyM()
    orig_val = tm.p.detach().clone()
    amc.check_constant_shift_phantom_grad(tm, tm.p, lambda m: m())
    assert torch.equal(tm.p.detach(), orig_val), "Param was mutated by float32 add/sub!"

    # 4. Real regression example: catches P1-1 & P1-2 (detached RevIN / stop alpha) and passes fixed diff mode!
    from m3_abc.models import M2ABCConfig, M2ABCModel

    class DummyScan(nn.Module):
        def __init__(self, d, **kw): super().__init__(); self.w = nn.Linear(d, d)
        def forward(self, x): return self.w(x)

    W, L, H, C = 144, 96, 96, 3
    t_ax = torch.arange(W, dtype=torch.float64)[:, None]
    u0 = torch.sin(2 * math.pi * t_ax / W + torch.tensor([[0.0, 0.5, 1.0]]))
    u0 = (u0 - u0.mean(dim=0, keepdim=True)) / u0.std(dim=0, keepdim=True)
    ph = torch.tensor([5, 40], dtype=torch.long)
    hp = (ph - L) % W
    x = 0.8 * u0[(hp.unsqueeze(1) + torch.arange(L).unsqueeze(0)) % W] + 0.1 * torch.randn(2, L, C, dtype=torch.float64)
    y = torch.randn(2, H, C, dtype=torch.float64)

    cfg_bad = M2ABCConfig(
        lookback=L, horizon=H, channels=C, d_model=16, headdim=16, head_bottleneck=4,
        rcf_mode="matched", matched_revin_grad_mode="detached", matched_alpha_grad_mode="stop", cycle_len=W,
    )
    cfg_good = M2ABCConfig(
        lookback=L, horizon=H, channels=C, d_model=16, headdim=16, head_bottleneck=4,
        rcf_mode="matched", matched_revin_grad_mode="diff", matched_alpha_grad_mode="diff", cycle_len=W,
    )
    m_bad = M2ABCModel(cfg_bad, init_unit_template=u0.float(), scan_factory=lambda d, **kw: DummyScan(d)).double()
    m_good = M2ABCModel(cfg_good, init_unit_template=u0.float(), scan_factory=lambda d, **kw: DummyScan(d)).double()
    with torch.no_grad():
        m_bad.cycle_matched.trust_gate.copy_(torch.tensor([0.5, 0.3, 0.4], dtype=torch.float64))
        m_bad.cycle_matched.delta_template.copy_(0.05 * torch.randn(W, C, dtype=torch.float64))
        m_good.load_state_dict(m_bad.state_dict(), strict=True)

    r_bad_gate = amc.check_constant_shift_phantom_grad(m_bad, m_bad.cycle_matched.trust_gate, lambda m: F.mse_loss(m(x, ph), y))
    r_bad_tpl = amc.check_constant_shift_phantom_grad(m_bad, m_bad.cycle_matched.delta_template, lambda m: F.mse_loss(m(x, ph), y))
    assert r_bad_gate["grad_mismatch_detected"] is True, "Failed to catch P1-1 detached RevIN gate bug!"
    assert r_bad_tpl["grad_mismatch_detected"] is True, "Failed to catch P1-2 frozen alpha bug!"

    r_good_gate = amc.check_constant_shift_phantom_grad(m_good, m_good.cycle_matched.trust_gate, lambda m: F.mse_loss(m(x, ph), y))
    r_good_tpl = amc.check_constant_shift_phantom_grad(m_good, m_good.cycle_matched.delta_template, lambda m: F.mse_loss(m(x, ph), y))
    assert r_good_gate["passed"] is True, f"Fixed gate failed FD: {r_good_gate}"
    assert r_good_tpl["passed"] is True, f"Fixed template failed FD: {r_good_tpl}"


def test_8_5_two_step_grad_flow_post_step_nan_and_no_mutation() -> None:
    class SqrtM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.p = nn.Parameter(torch.tensor([0.0]))

        def forward(self): return torch.sqrt(0.015 - self.p).sum()

    sm = SqrtM()
    orig = sm.p.detach().clone()
    r = amc.check_two_step_grad_flow(sm, lambda m: m(), lr=1e-2, steps=2)
    assert r["passed"] is False and r["post_step_forward_finite"] is False
    # Caller's model must remain completely unmutated!
    assert torch.equal(sm.p.detach(), orig)


def test_8_6_split_cycle_r2_constant_and_explicit_phases() -> None:
    const_v = np.ones((240, 2))
    r_const = amc.check_split_cycle_r2(const_v, 120, 180, 240, 24)
    assert r_const["template_r2_val"] is None and r_const["status_val"] == "undefined_zero_variance"
    assert r_const["template_r2_test"] is None and r_const["status_test"] == "undefined_zero_variance"
    assert r_const["val_trap_warning"] is False

    # Pure stationary sine wave with explicit phase array -> template R^2 == 1.0
    ph = (np.arange(240) + 5) % 24
    sig = np.stack([np.sin(2 * np.pi * ph / 24.0), np.cos(2 * np.pi * ph / 24.0)], axis=1)
    r_sin = amc.check_split_cycle_r2(sig, 120, 180, 240, 24, phases=ph)
    assert r_sin["template_r2_val"] == 1.0 and r_sin["template_r2_test"] == 1.0
    assert r_sin["missing_bins"] == {"train": 0, "val": 0, "test": 0}


def test_8_7_detached_none_grad_detection() -> None:
    """Codex P1-4: distinguish genuinely unused param vs completely detached param vs normal differentiable."""
    class ThreePathM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.p = nn.Parameter(torch.tensor([1.0], dtype=torch.float64))
            self.q = nn.Parameter(torch.tensor([3.0], dtype=torch.float64))

    m = ThreePathM()
    # 1. Truly unused parameter -> grad is None, FD == 0 -> PASS
    r_unused = amc.check_constant_shift_phantom_grad(m, m.p, lambda mod: mod.q.square().sum())
    assert r_unused["passed"] is True and r_unused["grad_is_none"] is True and r_unused["detached_grad_detected"] is False

    # 2. Completely detached parameter (`p.detach() * q`, FD == 3) -> MUST FAIL and flag detached_grad_detected!
    r_detached = amc.check_constant_shift_phantom_grad(m, m.p, lambda mod: (mod.p.detach() * mod.q).sum())
    assert r_detached["passed"] is False and r_detached["grad_is_none"] is True and r_detached["detached_grad_detected"] is True

    # 3. Normal differentiable (`p * q`, AD == FD == 3) -> PASS
    r_ok = amc.check_constant_shift_phantom_grad(m, m.p, lambda mod: (mod.p * mod.q).sum())
    assert r_ok["passed"] is True and r_ok["grad_is_none"] is False and r_ok["detached_grad_detected"] is False


def test_8_8_mixed_train_eval_state_preservation() -> None:
    """Codex P2-2: preserve per-submodule mixed train/eval flags on both normal return and exception."""
    class MixedM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.c1 = nn.Linear(2, 2)
            self.c2 = nn.Linear(2, 2)

        def forward(self, x):
            return self.c2(self.c1(x))

    def build_mixed():
        m = MixedM().double()
        m.train()
        m.c1.train()
        m.c2.eval()
        return m

    m1, m2 = build_mixed(), build_mixed()
    m2.load_state_dict(m1.state_dict())
    x = torch.randn(2, 2, dtype=torch.float64)

    # Normal return across all 3 probes
    r_eq = amc.check_zero_init_equivalence(m1, m2, lambda m: m(x))
    assert r_eq["passed"] is True
    assert m1.training is True and m1.c1.training is True and m1.c2.training is False
    assert m2.training is True and m2.c1.training is True and m2.c2.training is False

    r_fd = amc.check_constant_shift_phantom_grad(m1, m1.c1.bias, lambda m: m(x).square().mean())
    assert r_fd["passed"] is True
    assert m1.training is True and m1.c1.training is True and m1.c2.training is False

    r_2s = amc.check_two_step_grad_flow(m1, lambda m: m(x).square().mean(), clone_model=False)
    assert r_2s["passed"] is True
    assert m1.training is True and m1.c1.training is True and m1.c2.training is False

    # Exception path must ALSO restore mixed submodule modes!
    def boom(_m):
        raise RuntimeError("boom")

    for fn in (
        lambda: amc.check_zero_init_equivalence(m1, m2, boom),
        lambda: amc.check_constant_shift_phantom_grad(m1, m1.c1.bias, boom),
        lambda: amc.check_two_step_grad_flow(m1, boom, clone_model=False),
    ):
        try:
            fn()
            raise AssertionError("Expected RuntimeError")
        except RuntimeError:
            pass
        assert m1.training is True and m1.c1.training is True and m1.c2.training is False
        assert m2.training is True and m2.c1.training is True and m2.c2.training is False


def test_8_9_shared_submodule_mixed_train_eval_preservation() -> None:
    """Codex R3 P2-2: two parents (train & eval) sharing one Dropout keep shared submodule's exact mode."""
    class Branch(nn.Module):
        def __init__(self, drop: nn.Module) -> None:
            super().__init__()
            self.lin = nn.Linear(2, 2)
            self.drop = drop

        def forward(self, x):
            return self.drop(self.lin(x))

    class SharedDAG(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.shared_drop = nn.Dropout(0.1)
            self.p1 = Branch(self.shared_drop)
            self.p2 = Branch(self.shared_drop)

        def forward(self, x):
            return self.p1(x) + self.p2(x)

    def make_dag():
        m = SharedDAG().double()
        m.train()
        m.p1.train()
        m.p2.eval()
        # Shared child explicitly set to train AFTER p2.eval()
        m.shared_drop.train()
        return m

    m1, m2 = make_dag(), make_dag()
    m2.load_state_dict(m1.state_dict())
    x = torch.randn(2, 2, dtype=torch.float64)

    def assert_modes(mod):
        assert mod.training is True
        assert mod.p1.training is True
        assert mod.p2.training is False
        assert mod.shared_drop.training is True, "Shared submodule mode was clobbered by recursive train()!"

    assert amc.check_zero_init_equivalence(m1, m2, lambda m: m(x))["passed"] is True
    assert_modes(m1); assert_modes(m2)
    assert amc.check_constant_shift_phantom_grad(m1, m1.p1.lin.bias, lambda m: m(x).square().mean())["passed"] is True
    assert_modes(m1)
    assert amc.check_two_step_grad_flow(m1, lambda m: m(x).square().mean(), clone_model=False)["passed"] is True
    assert_modes(m1)

    def boom(_m):
        raise RuntimeError("forced")

    for fn in (
        lambda: amc.check_zero_init_equivalence(m1, m2, boom),
        lambda: amc.check_constant_shift_phantom_grad(m1, m1.p1.lin.bias, boom),
        lambda: amc.check_two_step_grad_flow(m1, boom, clone_model=False),
    ):
        try:
            fn()
            raise AssertionError("Expected RuntimeError")
        except RuntimeError:
            pass
        assert_modes(m1); assert_modes(m2)


def main() -> None:
    tests = [
        test_8_1_static_ast_leakage_and_no_grad,
        test_8_2_summarize_params_shared_and_depth,
        test_8_3_zero_init_equivalence_no_broadcast_and_state_restore,
        test_8_4_central_fd_phantom_and_real_matched_regression,
        test_8_5_two_step_grad_flow_post_step_nan_and_no_mutation,
        test_8_6_split_cycle_r2_constant_and_explicit_phases,
        test_8_7_detached_none_grad_detection,
        test_8_8_mixed_train_eval_state_preservation,
        test_8_9_shared_submodule_mixed_train_eval_preservation,
    ]
    for idx, fn in enumerate(tests, 1):
        fn()
        print(f"[{idx:02d}/{len(tests)}] PASS {fn.__name__}")
    print(f"\nALL {len(tests)}/{len(tests)} DL-ARCHITECTURE-AUDIT REGRESSION TESTS PASSED.")


if __name__ == "__main__":
    main()
