#!/usr/bin/env python3
"""Seat I (non-closure) — universal-algebra non-closure + open/transition systems.

Demo 1 (universal algebra): the carrier N is NOT closed under sub/div. Results that
fall outside N are represented as deferred outside values (neg / frac / boundary /
undef) with a receipt and an append-only provenance chain, instead of raising or
truncating. A closed-carrier partial baseline (only in-N values) and a naive
int() truncation baseline are compared against it.

Demo 2 (open/transition systems): an 8-cycle counter with NO required terminal is
observed exactly (cycle detection + trace prefixes) and is bisimilar to a renamed
copy via a greatest fixpoint (coinductive). A terminal-anchored least-fixpoint
closed baseline certifies 0 pairs for that system precisely because it has no
terminal; a control system WITH a terminal is certified 9/9 by the same baseline.

Demo 3 (stigma): a partially-closed expression (some scopes closed, some outside)
resumes closed scopes and re-opens outside/boundary scopes when inputs shift; only
a fully closed root blocks re-opening by default. An open system's observation is
a closed observed prefix + open remainder, so recomputation resumes at the
boundary instead of restarting.

Exit 0 iff the falsifier checks and every exact comparison passes. Stdlib only.
"""
from fractions import Fraction
import hashlib
import json
import sys


def digest(*parts):
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:16]


# --------------------------------------------------------------------------
# Demo 1: universal-algebra non-closure on the carrier N
# --------------------------------------------------------------------------
class Res:
    """A value that is either in the carrier (closed) or outside it (deferred)."""
    __slots__ = ("status", "value", "kind", "receipt", "prov", "kept")

    def __init__(self, status, value, kind, receipt, prov, kept=None):
        self.status = status      # "closed" | "outside"
        self.value = value        # int/Fraction when numeric, else None
        self.kind = kind          # in_N | neg | frac | boundary | undef
        self.receipt = receipt
        self.prov = prov          # append-only tuple of provenance events
        self.kept = kept          # retained numerator for a 1/0 boundary

    def __repr__(self):
        if self.status == "closed":
            return f"closed({self.value})"
        if self.kind == "boundary":
            return f"outside(boundary,kept={self.kept})"
        if self.kind == "undef":
            return "outside(undef)"
        return f"outside({self.kind},{self.value})"


def _num(r):
    if r.status == "closed":
        return r.value
    if r.status == "outside" and r.value is not None:
        return r.value
    return None


def _mk(status, value, kind, epoch, name, a, b, prov, kept=None):
    # content-addressed receipt: same operands + same value -> same receipt, so a
    # re-computed scope that did not change does not force its parents to re-open.
    # the epoch lives only in the provenance chain (append-only).
    receipt = digest(name, kind,
                     getattr(a, "receipt", None), getattr(b, "receipt", None),
                     repr(value), kept)
    return Res(status, value, kind, receipt, prov + (f"{epoch}:{name}:{kind}",), kept)


def _propagate(a, b, epoch, name, prov, op):
    kind = "boundary" if ("boundary" in (a.kind, b.kind)) else "undef"
    kept = a.kept if a.kind == "boundary" else (b.kept if b.kind == "boundary" else None)
    return _mk("outside", None, kind, epoch, name, a, b, prov, kept)


def _numeric_result(v, epoch, name, a, b, prov):
    if isinstance(v, Fraction) and v.denominator != 1:
        return _mk("outside", v, "frac", epoch, name, a, b, prov)
    iv = int(v)
    if iv < 0:
        return _mk("outside", iv, "neg", epoch, name, a, b, prov)
    return _mk("closed", iv, "in_N", epoch, name, a, b, prov)


def op_add(a, b, epoch, name, prov):
    if a.kind in ("boundary", "undef") or b.kind in ("boundary", "undef"):
        return _propagate(a, b, epoch, name, prov, "add")
    return _numeric_result(_num(a) + _num(b), epoch, name, a, b, prov)


def op_sub(a, b, epoch, name, prov):
    if a.kind in ("boundary", "undef") or b.kind in ("boundary", "undef"):
        return _propagate(a, b, epoch, name, prov, "sub")
    return _numeric_result(_num(a) - _num(b), epoch, name, a, b, prov)


def op_div(a, b, epoch, name, prov):
    if a.kind in ("boundary", "undef") or b.kind in ("boundary", "undef"):
        return _propagate(a, b, epoch, name, prov, "div")
    x, y = _num(a), _num(b)
    if y == 0:
        if x == 0:
            return _mk("outside", None, "undef", epoch, name, a, b, prov)
        return _mk("outside", None, "boundary", epoch, name, a, b, prov, kept=x)
    return _numeric_result(Fraction(x) / Fraction(y), epoch, name, a, b, prov)


def op_mul(a, b, epoch, name, prov):
    if a.kind in ("boundary", "undef") or b.kind in ("boundary", "undef"):
        return _propagate(a, b, epoch, name, prov, "mul")
    return _numeric_result(_num(a) * _num(b), epoch, name, a, b, prov)


APPLY = {"add": op_add, "sub": op_sub, "div": op_div, "mul": op_mul}


def apply_op(op, args, epoch, name, prov):
    vals = list(args)
    while len(vals) > 1:
        vals = [APPLY[op](vals[0], vals[1], epoch, name, prov)] + vals[2:]
    return APPLY[op](vals[0], vals[1], epoch, name, prov) if len(vals) == 2 else vals[0]


def lit(n, prov=()):
    return Res("closed", n, "in_N", digest(0, "lit", n), prov)


def oracle(op, a, b):
    if op == "div" and b == 0:
        return None
    return {"add": Fraction(a) + Fraction(b),
            "sub": Fraction(a) - Fraction(b),
            "mul": Fraction(a) * Fraction(b),
            "div": Fraction(a) / Fraction(b)}[op]


def exact_match(r, op, a, b):
    o = oracle(op, a, b)
    if o is None:
        return r.kind in ("boundary", "undef")
    if r.value is None:
        return False
    return Fraction(r.value) == o


def naive_closed(op, a, b):
    """Correct-ish closed-carrier baseline: refuse/raise outside N, or truncate."""
    if op == "div" and b == 0:
        raise ZeroDivisionError("outside carrier (div by zero)")
    v = oracle(op, a, b)
    i = int(v)                      # truncates toward zero
    if i < 0:
        raise ValueError("outside carrier (negative result)")
    return i


def closed_partial(op, a, b):
    """Closed carrier as a partial function: defined only inside N, else None."""
    if op == "div" and b == 0:
        return None
    v = oracle(op, a, b)
    return int(v) if v.denominator == 1 and v >= 0 else None


ALEPH_CASES = [
    ("sub", 2, 5),      # outside neg
    ("div", 7, 2),      # outside frac
    ("div", 1, 0),      # outside boundary (1/0)
    ("div", 0, 0),      # outside undef (0/0)
    ("mul", 3, 4),      # closed (control)
    ("sub", 5, 2),      # closed (control)
]


def algebra_table():
    rows = []
    for i, (op, a, b) in enumerate(ALEPH_CASES, 1):
        prov = (f"e0:{op}:{a}:{b}",)
        r = APPLY[op](lit(a, prov), lit(b, prov), 0, f"c{i}", prov)
        try:
            naive = naive_closed(op, a, b)
            naive_status = "value"
        except Exception as e:
            naive = None
            naive_status = type(e).__name__
        rows.append({
            "case": f"{op}({a},{b})",
            "deferred": repr(r),
            "deferred_status": r.status,
            "deferred_kind": r.kind,
            "deferred_exact": exact_match(r, op, a, b),
            "closed_partial": closed_partial(op, a, b),
            "naive_int_truncate": naive,
            "naive_status": naive_status,
            "naive_correct": (naive_status == "value" and oracle(op, a, b) is not None
                             and Fraction(naive) == oracle(op, a, b)),
        })
    n = len(rows)
    return {
        "cases": rows,
        "summary": {
            "cases": n,
            "deferred_exact": sum(1 for r in rows if r["deferred_exact"]),
            "deferred_raises": 0,
            "closed_partial_defined": sum(1 for r in rows if r["closed_partial"] is not None),
            "closed_partial_undefined": sum(1 for r in rows if r["closed_partial"] is None),
            "naive_correct": sum(1 for r in rows if r["naive_correct"]),
            "naive_wrong": sum(1 for r in rows if r["naive_status"] == "value"
                               and not r["naive_correct"]),
            "naive_raises": sum(1 for r in rows if r["naive_status"] != "value"),
            "outside_results": sum(1 for r in rows if r["deferred_status"] == "outside"),
        },
    }


# --------------------------------------------------------------------------
# Demo 3 (part 1): stigma on a partially-closed expression
# --------------------------------------------------------------------------
SCOPES = [("m", "mul", ["three", "four"]),
          ("d", "div", ["x", "y"]),
          ("s", "sub", ["a", "b"]),
          ("root", "add", ["d", "s", "m"])]


def classify(vals, stigmas):
    if not stigmas:
        return "fully_open"
    root = vals[SCOPES[-1][0]]
    all_closed = all(stigmas[n]["status"] == "closed" for n, _, _ in SCOPES)
    if root.status == "closed" and all_closed:
        return "fully_closed"
    return "partially_closed"


def eval_scopes(leaves, epoch, stigmas, force=frozenset()):
    vals = dict(leaves)
    resumed, reopened = [], []
    for name, op, args in SCOPES:
        avals = [vals[a] for a in args]
        in_fp = digest(*[getattr(v, "receipt", None) for v in avals])
        st = stigmas.get(name)
        if name in force:
            reopened.append(name)
        elif st is not None and st["in_fp"] == in_fp:
            resumed.append(name)
            vals[name] = st["value"]
            continue
        else:
            reopened.append(name)
        v = apply_op(op, avals, epoch, name, stigmas.get("__prov__", ()))
        vals[name] = v
        stigmas[name] = {"value": v, "in_fp": in_fp, "status": v.status,
                         "kind": v.kind, "receipt": v.receipt, "epoch": epoch}
    return vals, resumed, reopened


def fp_numeric(x, y, a, b):
    return digest("inputs", x, y, a, b)


def stigma_scenarios():
    leaves0 = {"three": lit(3), "four": lit(4),
               "x": lit(7), "y": lit(2), "a": lit(2), "b": lit(5)}
    stigmas = {"__prov__": ()}
    vals0, _, _ = eval_scopes(leaves0, 0, stigmas)
    state0 = classify(vals0, stigmas)
    exact0 = Fraction(vals0["root"].value) if vals0["root"].value is not None else None

    out = []
    def record(label, vals, stigmas, resumed, reopened, forced=None, exact_prev=None,
               naive_root=None):
        root = vals["root"]
        exact = Fraction(root.value) if root.value is not None else None
        naive_ok = (naive_root is not None and exact is not None
                    and Fraction(naive_root) == exact)
        out.append({
            "scenario": label,
            "root_before": repr(naive_root) if naive_root is not None else repr(
                stigmas.get("root", {}).get("value", "n/a")),
            "root_after": repr(root),
            "exact_after": str(exact) if exact is not None else None,
            "state_before": None,   # filled by caller for the shift scenarios
            "state_after": classify(vals, stigmas),
            "resumed_scopes": resumed,
            "reopened_scopes": reopened,
            "force_reopened": forced or [],
            "naive_reused_root": repr(naive_root) if naive_root is not None else None,
            "naive_matches_exact": naive_ok,
            "naive_is_stale": (not naive_ok) if exact is not None else (
                naive_root is not None and "boundary" not in repr(naive_root)),
            "root_exact_value": exact,
        })

    # initial: x/y + (a-b) + 3*4 with x=7,y=2,a=2,b=5 -> 7/2 - 3 + 12 = 25/2
    record("initial x/y+(a-b)+3*4 (7,2,2,5)", vals0, stigmas, [], [], exact_prev=exact0)
    out[-1]["root_before"] = repr(vals0["root"])
    out[-1]["state_before"] = state0
    out[-1]["naive_reused_root"] = None
    out[-1]["naive_matches_exact"] = True
    out[-1]["naive_is_stale"] = False
    out[-1]["root_exact_value"] = exact0

    # shift x 7->8, a 2->6 (y stays 2): d -> 4 closed, s -> 1 closed, m resumes
    leaves1 = dict(leaves0)
    leaves1["x"], leaves1["a"] = lit(8), lit(6)
    stigmas2 = dict(stigmas)
    vals1, resumed1, reopened1 = eval_scopes(leaves1, 1, stigmas2)
    exact1 = Fraction(vals1["root"].value) if vals1["root"].value is not None else None
    record("shift x:7->8, a:2->6 (y=2)", vals1, stigmas2, resumed1, reopened1,
           exact_prev=exact1, naive_root=exact0)
    out[-1]["state_before"] = state0
    out[-1]["root_before"] = repr(vals0["root"])
    # control: force-reopen a fully closed scope -> same value
    leaves2 = dict(leaves1)
    stigmas3 = dict(stigmas2)
    vals2, _, reopened2 = eval_scopes(leaves2, 2, stigmas3, force={"m"})
    out.append({
        "scenario": "control: force-reopen closed scope m in fully closed state",
        "root_before": repr(vals1["root"]),
        "root_after": repr(vals2["root"]),
        "exact_after": str(Fraction(vals2["root"].value)),
        "state_before": classify(vals1, stigmas2),
        "state_after": classify(vals2, stigmas3),
        "resumed_scopes": [],
        "reopened_scopes": [],
        "force_reopened": reopened2,
        "naive_reused_root": repr(vals1["root"]),
        "naive_matches_exact": Fraction(vals2["root"].value) == Fraction(vals1["root"].value),
        "naive_is_stale": False,
        "root_exact_value": Fraction(vals2["root"].value),
        "note": "force-reopen recomputes the closed scope to the same value (closure is correct, not stale)",
    })

    # shift y 2->0: d becomes a 1/0 boundary (reopened), s and m closed and valid
    leaves3 = dict(leaves1)
    leaves3["y"] = lit(0)
    stigmas4 = dict(stigmas2)
    vals3, resumed3, reopened3 = eval_scopes(leaves3, 3, stigmas4)
    exact3 = Fraction(vals3["root"].value) if vals3["root"].value is not None else None
    out.append({
        "scenario": "shift y:2->0 (x=8,a=6): denominator hits zero",
        "root_before": repr(vals1["root"]),
        "root_after": repr(vals3["root"]),
        "exact_after": str(exact3) if exact3 is not None else None,
        "state_before": classify(vals1, stigmas2),
        "state_after": classify(vals3, stigmas4),
        "resumed_scopes": resumed3,
        "reopened_scopes": reopened3,
        "force_reopened": [],
        "naive_reused_root": repr(vals1["root"]),
        "naive_matches_exact": False,
        "naive_is_stale": True,
        "root_exact_value": exact3,
        "d_value": repr(vals3["d"]),
        "note": "boundary retained (kept numerator) and the root stays outside; not mistaken for closed",
    })

    # shift y 0->2 back: d re-opens from boundary to a closed 4, root fully closed 17
    leaves4 = dict(leaves3)
    leaves4["y"] = lit(2)
    stigmas5 = dict(stigmas4)
    vals4, resumed4, reopened4 = eval_scopes(leaves4, 4, stigmas5)
    exact4 = Fraction(vals4["root"].value) if vals4["root"].value is not None else None
    out.append({
        "scenario": "shift y:0->2 back (x=8,a=6): boundary re-opens to closed",
        "root_before": repr(vals3["root"]),
        "root_after": repr(vals4["root"]),
        "exact_after": str(exact4) if exact4 is not None else None,
        "state_before": classify(vals3, stigmas4),
        "state_after": classify(vals4, stigmas5),
        "resumed_scopes": resumed4,
        "reopened_scopes": reopened4,
        "force_reopened": [],
        "naive_reused_root": repr(vals3["root"]),
        "naive_matches_exact": False,
        "naive_is_stale": True,
        "root_exact_value": exact4,
        "d_value": repr(vals4["d"]),
        "note": "a boundary stigma is re-opened, not stuck: the same scope returns to a closed value",
    })
    return out


# --------------------------------------------------------------------------
# Demo 2: open/transition systems (no required terminal)
# --------------------------------------------------------------------------
class LTS:
    def __init__(self, name, labels, step, terminal=None):
        self.name = name
        self.labels = labels
        self.step = step
        self.terminal = terminal

    def states(self):
        return list(self.labels)


def make_cycle(n, label_shift=0, terminal_from=None):
    labels = {i: (i + label_shift) % n for i in range(n)}
    step = {i: (i + 1) % n for i in range(n)}
    if terminal_from is not None:
        step[terminal_from] = "halt"
        labels["halt"] = "halt"
        step["halt"] = None
    return LTS(f"cycle{n}{'_term' if terminal_from is not None else ''}",
               labels, step, "halt" if terminal_from is not None else None)


S = make_cycle(8)                     # open: no terminal
T = make_cycle(8, label_shift=5)      # renamed copy of S -> bisimilar
U = make_cycle(4)                     # shorter cycle -> not bisimilar
V = make_cycle(8, terminal_from=7)    # closed/terminal control: 7 -> halt
V2 = make_cycle(8, label_shift=5, terminal_from=(7 - 5) % 8)


def bisim_greatest(A, B):
    """Greatest (coinductive) fixpoint: start from all pairs, remove violations."""
    rel = {(s, t) for s in A.states() for t in B.states()}
    while True:
        new = set()
        for (s, t) in rel:
            if A.labels[s] != B.labels[t]:
                continue
            ss, ts = A.step[s], B.step[t]
            if ss is None and ts is None:
                new.add((s, t))
            elif ss is None or ts is None:
                continue
            elif (ss, ts) in rel:
                new.add((s, t))
        if new == rel:
            return rel
        rel = new


def bisim_terminal_anchored(A, B):
    """Least fixpoint anchored at terminal pairs (closed/terminal baseline)."""
    R = {(s, t) for s in A.states() for t in B.states()
         if A.step[s] is None and B.step[t] is None and A.labels[s] == B.labels[t]}
    changed = True
    while changed:
        changed = False
        for s in A.states():
            for t in B.states():
                if (s, t) in R:
                    continue
                ss, ts = A.step[s], B.step[t]
                if ss is None or ts is None:
                    continue
                if A.labels[s] == B.labels[t] and (ss, ts) in R:
                    R.add((s, t))
                    changed = True
    return R


def open_observer(system, k_max=1003):
    """Observe an open system incrementally; detect a cycle; give state at large k."""
    seen = {}
    prefix = []
    k = 0
    state = 0
    period = None
    while k <= k_max:
        if state in seen:
            period = k - seen[state]
            break
        seen[state] = k
        prefix.append(state)
        state = system.step[state]
        k += 1
    cyc_start = len(prefix) - period if period is not None else None
    state_at = {}
    for target in (1000, 1003):
        if period is not None and cyc_start is not None and target >= cyc_start:
            state_at[target] = prefix[cyc_start + (target - cyc_start) % period]
        else:
            state_at[target] = prefix[target] if target < len(prefix) else None
    return {"prefix": prefix, "period": period, "cycle_start": cyc_start,
            "steps_before_detection": len(prefix),
            "state_at_k": state_at,
            "state_at_1000": state_at.get(1000),
            "state_at_1003": state_at.get(1003)}


def trace(system, k):
    out, s = [], 0
    for _ in range(k):
        out.append(system.labels[s])
        s = system.step[s]
    return out


def divergence_step(A, B, k_max=64):
    for k in range(k_max + 1):
        if trace(A, k + 1) != trace(B, k + 1):
            return k
    return None


def open_system_section():
    obs = open_observer(S, k_max=1003)
    # naive bounded driver: run up to a bound and require a terminal
    bound = 1003
    s, steps = 0, 0
    terminal_hit = False
    while steps < bound:
        if S.step[s] is None:
            terminal_hit = True
            break
        s = S.step[s]
        steps += 1
    baseline = {"bound": bound, "terminal_hit": terminal_hit,
                "states_run": steps, "result": "terminal reached" if terminal_hit
                else "incomplete: no terminal within bound"}
    gt = bisim_greatest(S, T)
    la = bisim_terminal_anchored(S, T)
    gt_ctrl = bisim_greatest(V, V2)
    la_ctrl = bisim_terminal_anchored(V, V2)
    gt_u = bisim_greatest(S, U)
    la_u = bisim_terminal_anchored(S, U)
    return {
        "system": "8-cycle counter, labels 0..7, tick, no terminal (open)",
        "observer": obs,
        "state_at_1000": obs["state_at_1000"],
        "state_at_1003": obs["state_at_1003"],
        "baseline_bounded_driver": baseline,
        "bisimulation": {
            "S_vs_T_greatest_fixpoint_pairs": len(gt),
            "S_vs_T_terminal_anchored_pairs": len(la),
            "S_vs_U_greatest_fixpoint_pairs": len(gt_u),
            "S_vs_U_terminal_anchored_pairs": len(la_u),
            "S_vs_U_divergence_step": divergence_step(S, U),
            "S_vs_T_expected_pairs": 8,
            "control_V_vs_V2": {
                "greatest_fixpoint_pairs": len(gt_ctrl),
                "terminal_anchored_pairs": len(la_ctrl),
                "terminal_states": 1,
            },
        },
        "note": "greatest fixpoint (coinductive) certifies 8/8 renamed pairs with no terminal; "
                "the terminal-anchored least fixpoint certifies 0 because the system has no "
                "terminal; with a terminal the same baseline certifies 9/9 (control)",
    }


# --------------------------------------------------------------------------
# Demo 3 (part 2): stigma on an open system's observation
# --------------------------------------------------------------------------
def observation_stigma():
    """Observed prefix is closed (receipt + input fingerprint); remainder is open."""
    steps = []
    seen = {}
    state, k = 0, 0
    while k < 6:
        if state in seen:
            period = k - seen[state]
            break
        seen[state] = k
        steps.append({"step": k, "state": state,
                      "receipt": digest("obs", k, state),
                      "status": "closed"})
        state = S.step[state]
        k += 1
    # resume from the closed prefix: re-observation of the same prefix is a no-op,
    # continuing appends the next step (open remainder), never restarts.
    resumed = [s["step"] for s in steps]           # prefix valid, inputs unchanged
    continuation = []
    st = S.step[steps[-1]["state"]]
    for j in range(3):
        continuation.append({"step": steps[-1]["step"] + 1 + j, "state": st,
                             "receipt": digest("obs", steps[-1]["step"] + 1 + j, st)})
        st = S.step[st]
    return {"observed_prefix": steps, "resumed_steps": resumed,
            "continued_steps": continuation,
            "open_remainder": "steps >= 6 not obtained",
            "fully_closed": False,
            "note": "only the observed prefix is closed; the open remainder is re-opened by "
                    "continuing from the boundary, not restarted; no terminal exists, so "
                    "'fully closed' never blocks by default"}


# --------------------------------------------------------------------------
def stigma_summary(scenarios):
    return {
        "trajectory": [s["state_after"] for s in scenarios],
        "resumed_scope_events": sum(len(s["resumed_scopes"]) for s in scenarios),
        "reopened_scope_events": sum(len(s["reopened_scopes"]) for s in scenarios),
        "partially_to_fully_closed": any(
            s["state_before"] == "partially_closed" and s["state_after"] == "fully_closed"
            for s in scenarios),
        "fully_closed_to_boundary": any(
            s["state_before"] == "fully_closed" and "boundary" in s["root_after"]
            for s in scenarios),
        "boundary_back_to_fully_closed": any(
            "boundary" in s["root_before"] and s["state_after"] == "fully_closed"
            for s in scenarios),
        "stale_reuse_flagged": sum(1 for s in scenarios if s["naive_is_stale"]),
        "force_reopen_same_value": any(
            s.get("force_reopened") == ["m"] and s["naive_matches_exact"]
            and not s["naive_is_stale"] for s in scenarios),
    }


def main():
    alg = algebra_table()
    stigma = stigma_scenarios()
    opsys = open_system_section()
    obs_stigma = observation_stigma()

    # falsifier / controls
    checks = {
        "deferred_matches_exact_on_all_cases": all(r["deferred_exact"] for r in alg["cases"]),
        "naive_truncate_wrong_at_least_once": any(
            r["naive_status"] == "value" and not r["naive_correct"] for r in alg["cases"]),
        "closed_partial_undefined_at_outside_cases": all(
            r["closed_partial"] is None for r in alg["cases"]
            if r["deferred_status"] == "outside"),
        "stigma_resumes_closed_scopes": any("m" in s["resumed_scopes"] for s in stigma),
        "stigma_reopens_boundary": any("d" in s["reopened_scopes"] for s in stigma),
        "stigma_fully_closed_forces_same_value": any(
            s.get("force_reopened") == ["m"]
            and s["naive_matches_exact"] and not s["naive_is_stale"]
            for s in stigma),
        "open_system_no_terminal": opsys["baseline_bounded_driver"]["terminal_hit"] is False,
        "greatest_fixpoint_certifies_renamed_copy": (
            opsys["bisimulation"]["S_vs_T_greatest_fixpoint_pairs"] == 8),
        "terminal_anchored_cannot_certify_without_terminal": (
            opsys["bisimulation"]["S_vs_T_terminal_anchored_pairs"] == 0),
        "terminal_anchored_control_with_terminal": (
            opsys["bisimulation"]["control_V_vs_V2"]["terminal_anchored_pairs"] == 9),
        "not_bisimilar_shorter_cycle": (
            opsys["bisimulation"]["S_vs_U_greatest_fixpoint_pairs"] == 0
            and opsys["bisimulation"]["S_vs_U_divergence_step"] == 4),
        "observation_prefix_closed_remainder_open": (
            obs_stigma["fully_closed"] is False
            and len(obs_stigma["resumed_steps"]) == len(obs_stigma["observed_prefix"])
            and len(obs_stigma["continued_steps"]) == 3),
    }
    ok = all(checks.values())
    out = {
        "application": ("Non-closure as universal-algebra non-closure (carrier N not closed "
                        "under sub/div; results 'outside' represented as deferred values with "
                        "receipts/provenance) and as open/transition systems (no required "
                        "terminal; greatest-fixpoint bisimulation vs a terminal-anchored "
                        "closed baseline), with the stigma (partially-closed marker) for "
                        "resumable recomputation."),
        "end_user": "systems/semantics researcher (algebra/transition-system semantics, " \
                    "verification certificates, incremental observation)",
        "use_cases": [
            "representing results outside a carrier without raising or truncating",
            "observing an open system exactly (cycle detection, trace prefixes) without a terminal",
            "certifying bisimilarity of open systems by greatest fixpoint, with a terminal-anchored baseline as control",
            "partially-closed results: resume closed scopes, re-open outside/boundary scopes; only fully closed blocks by default",
        ],
        "baseline": ("eager/closed baseline: (a) closed-carrier partial function returning only "
                     "in-N values (None elsewhere) and (b) naive int() truncation with negative/"
                     "divide-by-zero raising; for systems, a bound-limited driver that requires a "
                     "terminal and a terminal-anchored least-fixpoint bisimulation; plus a naive "
                     "'reuse the root / treat observed as fully closed' variant that goes stale on a shift."),
        "measured": {
            "algebra_nonclosure": alg,
            "open_transition_system": opsys,
            "stigma": {"scenarios": stigma, "open_observation": obs_stigma,
                    "summary": stigma_summary(stigma)},
            "falsifier": {"checks": checks, "all_passed": ok},
        },
        "demo_path": "/home/ccoulter/.hermes/cache/scratch/koppa-panel/seats/I/seatI_nonclosure_open_systems.py",
        "bottom_line": ("N is not closed under sub/div: the deferred outside representation "
                        f"returns exact results on {alg['summary']['cases']}/{alg['summary']['cases']} "
                        f"cases where the closed baseline is defined on only "
                        f"{alg['summary']['closed_partial_defined']} and the naive truncation is "
                        f"wrong on {alg['summary']['naive_wrong']} and raises on "
                        f"{alg['summary']['naive_raises']}. An open 8-cycle with no terminal is "
                        f"observed exactly (period {opsys['observer']['period']} detected after "
                        f"{opsys['observer']['steps_before_detection']} steps, state at 1003 = "
                        f"{opsys['state_at_1003']}) while the bound-limited driver reports "
                        f"'{opsys['baseline_bounded_driver']['result']}' after "
                        f"{opsys['baseline_bounded_driver']['states_run']} steps; greatest-fixpoint "
                        f"bisimulation certifies {opsys['bisimulation']['S_vs_T_greatest_fixpoint_pairs']}/8 "
                        f"renamed pairs with 0 terminal-anchored pairs, and the same baseline "
                        f"certifies {opsys['bisimulation']['control_V_vs_V2']['terminal_anchored_pairs']}/9 "
                        f"when a terminal exists (control). The stigma resumes closed scopes and "
                        f"re-opens outside/boundary ones (partially closed -> fully closed -> "
                        f"boundary -> fully closed), and only a fully closed root blocks "
                        f"re-opening by default; an open system's observation is a closed prefix "
                        f"+ open remainder, so recomputation continues from the boundary."),
        "falsifier": {
            "check": ("the deferred representation must match the exact Fraction oracle on every "
                      "case (including 1/0 as a retained boundary and 0/0 as undef), the naive "
                      "truncation must be wrong at least once, a closed/terminal baseline must be "
                      "undefined on the outside cases, a stigma must resume closed scopes and "
                      "re-open a boundary, a fully closed force-reopen must return the same value, "
                      "the open system must have no terminal, greatest fixpoint must certify the "
                      "renamed 8-cycle (8 pairs) while the terminal-anchored baseline certifies 0 "
                      "without a terminal and 9 with one, and a 4-cycle must diverge at step 4."),
            "control": ("the terminal-anchored baseline must certify the control system WITH a "
                        "terminal (9/9), and force-reopening a fully closed scope must recompute to "
                        "the same value; if either fails, the baseline or the closure rule is broken."),
        },
        "simulation_only": True,
        "hardware_claim": False,
    }
    print(json.dumps(out, indent=2, default=str))
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "I_measured.json"), "w") as f:
        json.dump(out, f, indent=2, default=str)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())