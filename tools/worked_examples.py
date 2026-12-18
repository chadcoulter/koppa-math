#!/usr/bin/env python3
"""
koppa-math worked examples and falsification checks (standard library only).

Center: 0dx (anchored zero-boundary state retaining the originating
differential/remainder) and 1/0dx (reciprocal resolution through that
anchored remainder), plus recomputation as dynamics change / time shift.

Nothing here resolves 1/0 to infinity or NaN: the anchor is the division
algorithm pair (quotient, remainder), which is total and retains the
numerator.  Exact rationals are used throughout (fractions.Fraction).
"""
from fractions import Fraction as F
import json
import random

RESULTS = {}

# ---------------------------------------------------------------------------
# 1. Division anchor: a = b*q + r, total at b = 0
# ---------------------------------------------------------------------------
def div_anchor(a: int, b: int):
    """Canonical division anchor (quotient, remainder), total at b == 0."""
    if b == 0:
        return (0, a)          # a = 0*0 + a
    q, r = divmod(a, b)
    return (q, r)


def check(name, cond, detail=None):
    RESULTS.setdefault("checks", {})[name] = {"pass": bool(cond), "detail": detail}
    if not cond:
        raise AssertionError(f"FAILED: {name} {detail or ''}")


# Division identity for all naturals in a range, including divisor zero.
bad = []
for a in range(0, 40):
    for b in range(0, 40):
        q, r = div_anchor(a, b)
        if a != b * q + r:
            bad.append((a, b, q, r))
check("F1a division_identity_all_a_b_0_39", not bad, bad[:5])

# Anchor at divisor zero is (0, a); quotient is constant, remainder is injective.
check("F1b anchor_zero_is_0_a", all(div_anchor(a, 0) == (0, a) for a in range(50)))
check("F1c quotient_collapses_at_zero",
      div_anchor(1, 0)[0] == div_anchor(2, 0)[0] == div_anchor(0, 0)[0] == 0)
check("F1d anchor_separates_numerators",
      len({div_anchor(a, 0) for a in range(20)}) == 20)
check("F1e anchor_zero_injective",
      all(div_anchor(a, 0) != div_anchor(c, 0) for a in range(20) for c in range(20) if a != c))
check("F1f zero_over_zero_is_distinct",
      div_anchor(0, 0) != div_anchor(1, 0) and div_anchor(0, 0) == (0, 0))

RESULTS["worked_1_over_0"] = {
    "1_over_0_anchor": div_anchor(1, 0),
    "2_over_0_anchor": div_anchor(2, 0),
    "0_over_0_anchor": div_anchor(0, 0),
    "note": "quotient component 0 is algorithmic; remainder retains the dividend",
}

# ---------------------------------------------------------------------------
# 2. Quotient rule and the zero-boundary anchor (1/t at t = 0)
# ---------------------------------------------------------------------------
def quotient_state(a, b, da, db):
    """Deferred derivative state (a^2, b'a - b a'), b' = b+db, a' = a+da."""
    return (a * a, db * a - b * da)


def qnum(a, b, da, db):
    return a * (b + db) - (a + da) * b


check("F2a qnum_identity",
      all(qnum(a, b, da, db) == quotient_state(a, b, da, db)[1]
          for a in range(-6, 7) for b in range(-6, 7)
          for da in range(-3, 4) for db in range(-3, 4)))

# r = 1/t: a = t, b = 1, at t = 0 -> a=0, b=1, da=1, db=0.
value_anchor_1_over_0 = div_anchor(1, 0)
deriv_anchor_at_zero = quotient_state(0, 1, 1, 0)
check("F2b derivative_anchor_is_zero_boundary",
      deriv_anchor_at_zero == (0, -1), deriv_anchor_at_zero)
check("F2c derivative_anchor_retains_minus_one",
      deriv_anchor_at_zero[1] == -1)
check("F2d value_and_derivative_anchors_differ",
      value_anchor_1_over_0 != deriv_anchor_at_zero)

# For t != 0 the quotient-rule state resolves to -1/t^2.
def resolve_pair(a, b):
    return None if a == 0 else F(b, a)


check("F2e quotient_rule_resolves_off_zero",
      all(resolve_pair(*quotient_state(t, 1, 1, 0)) == -F(1, t * t)
          for t in range(-5, 6) if t != 0))

RESULTS["worked_quotient_rule"] = {
    "value_anchor_1_over_0": value_anchor_1_over_0,
    "derivative_anchor_at_zero": deriv_anchor_at_zero,
    "resolved_derivative_off_zero_example": resolve_pair(*quotient_state(3, 1, 1, 0)),
    "note": "the anchor (0,-1) is the zero-boundary state with retained numerator -1",
}

# ---------------------------------------------------------------------------
# 3. Recomputation as dynamics change: finite-change quotient rule
# ---------------------------------------------------------------------------
def recompute(a0, b0, da, db):
    """New pair from the anchor (a0,b0) and the change (da,db)."""
    return (a0 + da, b0 + db)


def finite_difference_r(a0, b0, da, db):
    """r' - r = (a0*db - b0*da) / (a0*(a0+da)), denominators nonzero."""
    num = a0 * db - b0 * da
    den = a0 * (a0 + da)
    return F(num, den)


random.seed(7)
fd_ok = True
worst = F(0)
for _ in range(3000):
    a0 = random.randint(-20, 20)
    b0 = random.randint(-20, 20)
    da = random.randint(-20, 20)
    db = random.randint(-20, 20)
    if a0 == 0 or a0 + da == 0:
        continue
    lhs = resolve_pair(*recompute(a0, b0, da, db)) - resolve_pair(a0, b0)
    rhs = finite_difference_r(a0, b0, da, db)
    if lhs != rhs:
        fd_ok = False
        worst = max(worst, abs(lhs - rhs))
check("F3a finite_difference_quotient_identity_3000", fd_ok, str(worst))

# Worked example: anchor (2,6) = 3. Common scaling (time shift with no dynamics change):
# (2*(2+d), 6*(2+d)) = (2+d)*(2,6) -> same value 3 for every d with 2+d != 0.
scaling_ok = all(resolve_pair(2 * (2 + d), 6 * (2 + d)) == F(3) for d in range(-1, 101))
check("F3b time_shift_common_scale_invariance", scaling_ok)

# Genuine dynamics change: b = 6 + 4d.  Recompute from the anchor plus deltas.
recomp = {}
for d in [-1, 0, 1, 2, 5]:
    a1, b1 = recompute(2, 6, d, 4 * d)
    recomp[d] = {"pair": [a1, b1], "value": str(resolve_pair(a1, b1)),
                 "from_anchor_plus_delta": str(resolve_pair(2, 6) + finite_difference_r(2, 6, d, 4 * d))}
# d = -2 drives the new denominator to zero: a boundary anchor, not a resolvable value.
a1, b1 = recompute(2, 6, -2, -8)
recomp["-2"] = {"pair": [a1, b1], "value": None, "from_anchor_plus_delta": None,
                "note": "zero denominator: retained zero-boundary anchor (0,-2)"}
check("F3c recomputation_matches_anchor_plus_delta",
      all(F(v["value"]) == F(v["from_anchor_plus_delta"])
          for k, v in recomp.items() if k != "-2"))
check("F3d zero_denominator_boundary_anchor",
      recomp["-2"]["pair"] == [0, -2] and recomp["-2"]["value"] is None)

RESULTS["worked_recomputation"] = {
    "anchor": [2, 6],
    "anchor_value": str(resolve_pair(2, 6)),
    "common_scaling_values": sorted({str(resolve_pair(2 * (2 + d), 6 * (2 + d)))
                                     for d in range(-1, 101)}),
    "genuine_change": recomp,
    "note": "anchor + deltas -> new pair; exact, no eager resolution of the whole chain",
}

# ---------------------------------------------------------------------------
# 4. Time shift of the zero boundary: anchor invariant, resolution shifts
# ---------------------------------------------------------------------------
# r = 1/t, derivative state (t^2, -1).  At the boundary t=0: (0,-1).
# Shift the boundary to t=d: pair (d^2, -1) resolves to -1/d^2.
shift = {}
for d in [-3, -1, 2, 5]:
    shift[d] = {"pair": [d * d, -1], "value": str(resolve_pair(d * d, -1))}
check("F4a boundary_anchor_numerator_invariant",
      all(quotient_state(d, 1, 1, 0) == (d * d, -1) for d in range(-5, 6)))
check("F4b resolution_changes_with_shift",
      len({v["value"] for v in shift.values()}) == len(shift))
RESULTS["worked_time_shift"] = {
    "boundary_anchor_at_zero": [0, -1],
    "shifted": shift,
    "note": "retained numerator -1 is invariant; the resolved value tracks the shift",
}

# ---------------------------------------------------------------------------
# 5. Closure / reopening mini state machine (A10-shaped), executable
# ---------------------------------------------------------------------------
OPEN, CLOSED = "OPEN", "CLOSED"


class Config:
    def __init__(self, epoch, phase, receipt, horizon, provenance, receipt_epoch=None):
        self.epoch = epoch
        self.phase = phase
        self.receipt = receipt
        self.receipt_epoch = receipt_epoch
        self.horizon = horizon
        self.provenance = provenance

    def copy(self, **kw):
        d = dict(epoch=self.epoch, phase=self.phase, receipt=self.receipt,
                 receipt_epoch=self.receipt_epoch, horizon=self.horizon,
                 provenance=list(self.provenance))
        d.update(kw)
        return Config(**d)


def close(cfg, terminal=True):
    """CLOSE only at the first terminal prefix; duplicate close is a no-op."""
    if cfg.phase != OPEN:
        return cfg, None                     # duplicate: no new receipt
    if not terminal:
        raise ValueError("CLOSE requires terminal contract")
    receipt = f"C{cfg.epoch}@{cfg.horizon}"
    return cfg.copy(phase=CLOSED, receipt=receipt, receipt_epoch=cfg.epoch,
                    provenance=list(cfg.provenance) + [f"CLOSE:{receipt}"]), receipt


def extend(cfg, terminal=True):
    """EXTEND keeps the active receipt when the terminal contract still holds."""
    if cfg.phase != CLOSED:
        raise ValueError("EXTEND requires an active closure")
    if not terminal:
        raise ValueError("terminal contract failed: must REOPEN, not EXTEND")
    return cfg.copy(horizon=cfg.horizon + 1,
                    provenance=list(cfg.provenance) + [f"EXTEND@{cfg.horizon + 1}"]), None


def reopen(cfg, material=True, relevant=True, terminal_after=False):
    """REOPEN only on the active receipt of the current epoch, material/relevant cause."""
    if cfg.phase != CLOSED or cfg.receipt is None:
        raise ValueError("REOPEN requires the active closure receipt")
    if cfg.receipt_epoch != cfg.epoch:
        raise ValueError("REOPEN requires the receipt active in the current epoch")
    if not (material and relevant) or not terminal_after:
        raise ValueError("REOPEN cause must be material, relevant, and terminal-breaking")
    old = cfg.receipt
    new = cfg.copy(epoch=cfg.epoch + 1, phase=OPEN, receipt=None, receipt_epoch=None,
                   provenance=list(cfg.provenance) + [f"REOPEN:{old}", f"SUPERSEDED:{old}"])
    return new, old


def reclose(cfg, terminal=True):
    """RECLOSE is CLOSE in the reopened epoch; emits a fresh receipt."""
    if cfg.phase != OPEN:
        raise ValueError("RECLOSE requires an open (reopened) epoch")
    if not terminal:
        raise ValueError("RECLOSE requires terminal contract")
    receipt = f"C{cfg.epoch}@{cfg.horizon}"
    return cfg.copy(phase=CLOSED, receipt=receipt, receipt_epoch=cfg.epoch,
                    provenance=list(cfg.provenance) + [f"CLOSE:{receipt}"]), receipt


def check_close_reopen_laws():
    logs = {}
    # 1. close -> extend stays closed with the same receipt
    c = Config(0, OPEN, None, 5, [])
    c, r0 = close(c)
    c2, _ = extend(c)
    logs["extend_preserves_receipt"] = (c2.receipt == r0 and c2.epoch == 0
                                       and c2.phase == CLOSED)
    # 2. duplicate close emits no new receipt
    c3, dup = close(c2)
    logs["duplicate_close_no_new_receipt"] = (dup is None and c3.receipt == r0
                                             and len(c3.provenance) == len(c2.provenance))
    # 3. reopen increments epoch, supersedes but retains the old receipt
    c4, old = reopen(c2, terminal_after=True)
    logs["reopen_epoch_and_retention"] = (c4.epoch == 1 and c4.phase == OPEN
                                         and c4.receipt is None
                                         and f"SUPERSEDED:{old}" in c4.provenance)
    # 4. reclose emits a fresh receipt in the reopened epoch
    c5, r1 = reclose(c4)
    logs["reclose_fresh_receipt"] = (r1 != r0 and c5.receipt == r1 and c5.epoch == 1)
    # 5. CLOSE then REOPEN is not identity
    logs["close_reopen_not_inverse"] = (c5.epoch != 0 and c5.receipt != r0
                                       and len(c5.provenance) > len(c.provenance))
    # 6. stale receipt cannot be reopened
    try:
        reopen(Config(1, CLOSED, r0, 9, []), terminal_after=True)
        logs["stale_reopen_rejected"] = False
    except ValueError:
        logs["stale_reopen_rejected"] = True
    # 7. provenance monotone across the whole history
    logs["provenance_monotone"] = (
        len(c5.provenance) >= len(c2.provenance) >= len(c.provenance))
    # 8. reopening on an open config is undefined
    try:
        reopen(Config(2, OPEN, None, 3, []), terminal_after=True)
        logs["reopen_on_open_rejected"] = False
    except ValueError:
        logs["reopen_on_open_rejected"] = True
    return logs


RESULTS["closure_laws"] = check_close_reopen_laws()
check("F5 closure_a10_laws", all(RESULTS["closure_laws"].values()),
      [k for k, v in RESULTS["closure_laws"].items() if not v])

# ---------------------------------------------------------------------------
# 6. Determinism / provenance monotonicity of recomputation
# ---------------------------------------------------------------------------
def recompute_twice(a0, b0, da, db, extra=0):
    p1 = recompute(a0, b0, da, db)
    p2 = recompute(p1[0], p1[1], extra, 0)   # second material cause
    return p1, p2


det = all(recompute_twice(2, 6, d, 4 * d) == recompute_twice(2, 6, d, 4 * d)
          for d in range(-10, 11))
check("F6a recomputation_deterministic", det)
check("F6b anchor_plus_delta_determines_pair",
      all(recompute(2, 6, d, 4 * d) == (2 + d, 6 + 4 * d) for d in range(-10, 11)))

# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
RESULTS["summary"] = {
    "all_checks_pass": all(v["pass"] for v in RESULTS["checks"].values()),
    "n_checks": len(RESULTS["checks"]),
}
print(json.dumps(RESULTS, indent=2, default=str))
if not RESULTS["summary"]["all_checks_pass"]:
    raise SystemExit(1)