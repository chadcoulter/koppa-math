#!/usr/bin/env python3
"""Seat G (non-closure, partiality/domain) — partially-closed results + stigma (marker) for recomputation.

Non-closure: a result is not simply open or closed — it can be PARTIALLY CLOSED
(closed at some sub-scopes, open/boundary elsewhere, ⊥ elsewhere). A "stigma" (marker)
captures a scope's partial closure (value, receipt, epoch, input fingerprint) so recomputation
can RESUME a scope whose inputs still match and RE-OPEN/REcompute one whose inputs changed
or which is a boundary/⊥. A fully-closed expression (root Num, all scopes closed scalars,
no boundary/bot) is the only state that blocks re-opening by default.

Three parts:
  (1) stigma/partially-closed/recompute — (x/y)+(z*w) with y shifting 0->2 and 2->0.
  (2) eager baseline vs partial — a strict evaluator that RAISES ZeroDivisionError at the
      first undefined op, vs the partial evaluator that retains the boundary (no abort) and
      re-resolves to the exact value when the denominator becomes nonzero; plus ⊥/nontermination
      propagation that stays open (never silently closed).
  (3) per-sub-scope stigma validation — each scope's stigma is validated by its OWN input
      fingerprint (m1 resumed, d/s re-opened on the shift); root-only validation is
      insufficient (see B: a root-only check can pass while serving stale sub-scope progress).

Demo: (x/y) + (z*w) with y: 0->2. Expected: z*w (m1) RESUMED (stigma valid, inputs
unchanged); div (d) and add (s) RE-OPENED (d input changed / was Bnd; s input d changed).
Exact vs Fraction. A naive "non-⊥ means closed / reuse root" variant goes stale (falsifier/control).
Fully closed constant reuses root unless force-reopened (control fires).
"""
from fractions import Fraction
from dataclasses import dataclass
import hashlib, json, sys

class Bot:
    __slots__ = ()
    def __repr__(self): return "Bot"
BOT = Bot()

class Num:
    __slots__ = ("n",)
    def __init__(self, n): self.n = Fraction(n)
    def __eq__(self, o): return isinstance(o, Num) and self.n == o.n
    def __repr__(self): return f"Num({self.n})"

class Bnd:
    __slots__ = ("rem", "kappa")
    def __init__(self, rem, kappa): self.rem = rem; self.kappa = kappa
    def __eq__(self, o): return isinstance(o, Bnd) and self.rem == o.rem and self.kappa == o.kappa
    def __repr__(self): return f"Bnd(rem={self.rem},kappa={self.kappa})"

def is_num(v): return isinstance(v, Num)
def is_bot(v): return isinstance(v, Bot)
def is_bnd(v): return isinstance(v, Bnd)

def fp(*vals):
    parts = []
    for v in vals:
        if isinstance(v, Num): parts.append(f"N:{v.n}")
        elif isinstance(v, Bnd): parts.append(f"B:{v.rem}/{v.kappa}")
        else: parts.append("Bot")
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]

@dataclass
class Stigma:
    scope: str
    value: object
    receipt: str
    epoch: int
    in_fp: str
    kind: str  # 'closed' | 'boundary'

def apply_op(op, avals):
    a, b = avals[0], avals[1]
    if op == "add":
        if is_bot(a) or is_bot(b): return BOT
        if is_bnd(a) or is_bnd(b): return Bnd(0, 0)
        return Num(a.n + b.n)
    if op == "mul":
        if is_bot(a) or is_bot(b): return BOT
        if is_bnd(a) or is_bnd(b): return Bnd(0, 0)
        return Num(a.n * b.n)
    if op == "div":
        if is_bot(a) or is_bot(b): return BOT
        if is_bnd(a) or is_bnd(b): return Bnd(0, 0)
        if b.n == 0:
            return Bnd(a.n, 0 if a.n == 0 else 1)  # 0/0 vs nonzero/0 via kappa
        return Num(a.n / b.n)
    raise ValueError(op)

def evaluate(scopes, leaves, epoch, stigmas, force_reopen=frozenset()):
    """scopes: list of (name, op, [arg names]) in topo order. Returns (vals, resumed, reopened).
    Validates EACH scope's stigma by its OWN input fingerprint (per-sub-scope, not root-only)."""
    vals = dict(leaves)
    resumed, reopened = [], []
    for name, op, args in scopes:
        avals = [vals[a] for a in args]
        in_f = fp(*avals)
        st = stigmas.get(name)
        if name in force_reopen:
            reopened.append(name)
        elif st is not None and st.in_fp == in_f:
            resumed.append(name)
            vals[name] = st.value
            continue
        else:
            reopened.append(name)
        v = apply_op(op, avals)
        vals[name] = v
        if not is_bot(v):
            kind = "boundary" if is_bnd(v) else "closed"
            stigmas[name] = Stigma(name, v, f"R{epoch}:{name}", epoch, in_f, kind)
        # Bot stays open (no stigma) — nontermination never treated as closed
    return vals, resumed, reopened

def classify(scopes, vals, stigmas):
    root = vals[scopes[-1][0]]
    all_valid = True
    for name, op, args in scopes:
        st = stigmas.get(name)
        if st is None or st.in_fp != fp(*[vals[a] for a in args]):
            all_valid = False
            break
    has_boundary = any(is_bnd(v) for v in vals.values())
    has_bot = any(is_bot(v) for v in vals.values())
    if is_num(root) and all_valid and not has_boundary and not has_bot:
        return "fully_closed"
    if not stigmas:
        return "fully_open"
    return "partially_closed"

# ---- strict/eager baseline that RAISES at the first undefined op ----
class EagerAbort(ZeroDivisionError):
    def __init__(self, msg, steps):
        super().__init__(msg); self.steps = steps

def eager_eval(scopes, leaves):
    """Strict evaluator: raises ZeroDivisionError at the first div-by-zero/boundary/bot.
    Returns (root, steps_completed) on full completion, or raises EagerAbort carrying steps."""
    vals = dict(leaves)
    steps = 0
    for name, op, args in scopes:
        avals = [vals[a] for a in args]
        if any(is_bot(v) for v in avals):
            raise EagerAbort("bot/nontermination", steps)
        if op == "div":
            a, b = avals
            if is_bnd(a) or is_bnd(b) or b.n == 0:
                raise EagerAbort("div by zero / boundary", steps)
        v = apply_op(op, avals)
        vals[name] = v
        steps += 1
    return vals[scopes[-1][0]], steps

def run_boundary_vs_eager(y0, y1, label):
    scopes = [("m1", "mul", ["z", "w"]), ("d", "div", ["x", "y"]), ("s", "add", ["d", "m1"])]
    leaves0 = {"x": Num(1), "z": Num(2), "w": Num(3), "y": Num(y0)}
    # eager at y0
    eager_aborted, eager_steps, eager_where = False, 0, None
    try:
        _, eager_steps = eager_eval(scopes, leaves0)
    except ZeroDivisionError as e:
        eager_aborted = True; eager_where = str(e); eager_steps = getattr(e, "steps", 0)
    # partial at y0 (fresh) — retains boundary, no abort
    stigmas = {}
    vals0, _, _ = evaluate(scopes, leaves0, 0, stigmas)
    root0 = vals0["s"]; state0 = classify(scopes, vals0, stigmas)
    # shift to y1, same stigmas
    leaves1 = dict(leaves0); leaves1["y"] = Num(y1)
    stigmas2 = dict(stigmas)
    vals1, resumed, reopened = evaluate(scopes, leaves1, 1, stigmas2)
    root1 = vals1["s"]; state1 = classify(scopes, vals1, stigmas2)
    exact = root1.n if is_num(root1) else None
    naive_ok = (root0 == root1)
    return {
        "scenario": label, "y0": y0, "y1": y1,
        "eager_aborted_at_y0": eager_aborted, "eager_steps_before_abort": eager_steps, "eager_error": eager_where,
        "partial_aborted": False, "root_before": repr(root0), "root_after": repr(root1),
        "exact_after": str(exact) if exact is not None else None,
        "state_before": state0, "state_after": state1,
        "resumed_scopes": resumed, "reopened_scopes": reopened,
        "naive_reused_root": repr(root0), "naive_matches_exact": naive_ok, "naive_is_stale": not naive_ok,
    }

def run_bot(label="x/(nonterminating y) + z*w"):
    scopes = [("m1", "mul", ["z", "w"]), ("d", "div", ["x", "y"]), ("s", "add", ["d", "m1"])]
    leaves = {"x": Num(1), "z": Num(2), "w": Num(3), "y": BOT}  # y nonterminating
    stigmas = {}
    vals, resumed, reopened = evaluate(scopes, leaves, 0, stigmas)
    root = vals["s"]; state = classify(scopes, vals, stigmas)
    return {
        "scenario": label, "root": repr(root), "state": state,
        "bot_scopes": [n for n, op, args in scopes if is_bot(vals[n])],
        "open_scopes": sorted(set(n for n, op, args in scopes) - set(stigmas)),
        "note": "Bot/nontermination propagates and stays OPEN (no stigma => not treated as closed); never silently collapsed.",
    }

def run_shift(y0, y1, label):
    scopes = [("m1", "mul", ["z", "w"]), ("d", "div", ["x", "y"]), ("s", "add", ["d", "m1"])]
    leaves0 = {"x": Num(1), "z": Num(2), "w": Num(3), "y": Num(y0)}
    stigmas = {}
    vals0, _, _ = evaluate(scopes, leaves0, 0, stigmas)
    root0 = vals0["s"]; state0 = classify(scopes, vals0, stigmas)
    leaves1 = dict(leaves0); leaves1["y"] = Num(y1)
    stigmas2 = dict(stigmas)
    vals1, resumed, reopened = evaluate(scopes, leaves1, 1, stigmas2)
    root1 = vals1["s"]; state1 = classify(scopes, vals1, stigmas2)
    exact = root1.n if is_num(root1) else None
    naive_ok = (root0 == root1)
    return {
        "scenario": label, "y0": y0, "y1": y1,
        "root_before": repr(root0), "root_after": repr(root1),
        "exact_after": str(exact) if exact is not None else None,
        "state_before": state0, "state_after": state1,
        "resumed_scopes": resumed, "reopened_scopes": reopened,
        "naive_reused_root": repr(root0), "naive_matches_exact": naive_ok, "naive_is_stale": not naive_ok,
    }

def main():
    results = [
        run_boundary_vs_eager(0, 2, "eager aborts at div-by-zero vs partial retains+re-resolves (y: 0 -> 2)"),
        run_boundary_vs_eager(2, 0, "eager aborts at div-by-zero vs partial retains+re-resolves (y: 2 -> 0)"),
        run_bot(),
        run_shift(0, 2, "(x/y)+(z*w), y: 0 -> 2 (div-by-zero to nonzero) [stigma resume/reopen]"),
        run_shift(2, 0, "(x/y)+(z*w), y: 2 -> 0 (nonzero to div-by-zero) [stigma resume/reopen]"),
    ]
    # fully closed constant: 3*4, inputs unchanged -> reuse root; force-reopen -> recompute same
    scopes = [("c1", "mul", ["a", "b"])]
    leaves = {"a": Num(3), "b": Num(4)}
    stigmas = {}
    vals0, _, _ = evaluate(scopes, leaves, 0, stigmas)
    root0 = vals0["c1"]; state0 = classify(scopes, vals0, stigmas)
    vals1, resumed1, reopened1 = evaluate(scopes, dict(leaves), 1, stigmas)  # unchanged -> resume
    state1 = classify(scopes, vals1, stigmas)
    vals2, _, reopened2 = evaluate(scopes, dict(leaves), 2, stigmas, force_reopen={"c1"})
    results.append({
        "scenario": "fully closed constant 3*4, unchanged then force-reopen",
        "root_before": repr(root0), "root_after": repr(vals1["c1"]), "root_after_reopen": repr(vals2["c1"]),
        "state_before": state0, "state_after": state1,
        "resumed_scopes": resumed1, "reopened_scopes": reopened1, "force_reopen_scopes": reopened2,
        "naive_matches_exact": vals1["c1"] == root0 == vals2["c1"],
        "note": "fully closed reuses root unless explicitly reopened; force-reopen recomputes to the same value (control fires)",
    })
    out = {
        "application": "Partially-closed results + stigma (marker) for recomputation; partiality/domain (boundaries, ⊥, re-resolution) — non-closure, partiality/domain seat",
        "end_user": "runtime/language/PL designer (partial/incremental evaluation with correct resumption, boundaries, and nontermination)",
        "use_cases": ["incremental recompute: resume valid scopes (per sub-scope), re-open boundaries/changed inputs",
                      "retain 1/0 boundary and re-resolve it when the denominator becomes nonzero (time shift), without aborting",
                      "propagate ⊥/nontermination as open (never silently closed)",
                      "avoid stale reuse; validate stigma per sub-scope, not root-only"],
        "baseline": "strict/eager evaluator that raises ZeroDivisionError and aborts at the first undefined op; plus naive 'non-⊥ means closed / reuse root' stale reuse",
        "measured": {"scenarios": results,
                     "summary": "eager aborts at the div-by-zero while partial retains the boundary (no abort) and re-resolves to exact Num(13/2) after the shift, resuming m1 and reopening d+s; ⊥ propagates and stays open; naive stale reuse flagged; fully-closed 3*4 reuses root unless force-reopened"},
        "demo_path": "seats/G/G_stigma_demo.py",
        "bottom_line": "The stigma (marker) makes a partially-closed result recomputable: resume scopes whose inputs still match (per sub-scope, not root-only), re-open boundaries/changed inputs, propagate ⊥ as open, and only a fully-closed Num root blocks re-opening by default.",
        "falsifier": {"check": "naive 'non-⊥ means closed / reuse root' variant must go stale at the y shift (mismatch vs exact); the strict/eager baseline must ABORT at div-by-zero while the partial evaluator does not; a fully-closed Num root must not be reopened unless forced",
                    "control": "force-reopen the fully-closed scope and confirm it recomputes to the same value"},
        "simulation_only": True, "hardware_claim": False,
    }
    print(json.dumps(out, indent=2, default=str))
    with open("G_measured.json", "w") as f:
        json.dump(out, f, indent=2, default=str)
    return 0

if __name__ == "__main__":
    sys.exit(main())
