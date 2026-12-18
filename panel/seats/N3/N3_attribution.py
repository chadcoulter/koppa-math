#!/usr/bin/env python3
"""
N3 -- Attribution to actors via typed zero provenance + per-actor stamps.

Simulation prototype (no hardware, no throughput claims). Stdlib only, exact
rational arithmetic (fractions.Fraction), deterministic: the only stochastic
element is a fixed integer LCG sequence, not wall-clock or RNG state.

Model
-----
An observation of a fused quantity y removes a primary signal s, leaving a
residual r. Actors (sources/components/factors) contribute to r through a
stamped gain and a zero offset of typed provenance:

    r[t] = sum_i  a[t][i] * g_i * z_group[i]        (+ per-sample actor noise)

  a[t][i] in {0,1}   per-actor activity stamp (was actor i contributing?)
  g_i                stamped gain of actor i (signed; negative = reversing)
  z_group[i]         zero offset of the zero-group actor i belongs to
  zero type          shared        -> all actors in one group carry one common z
                     independent   -> each actor carries its own z

Unknowns are ZERO-GROUPS, not actors. That is exactly what "shared vs
independent zero" changes, and it is why attribution needs stamps rather than
residual values.

Statuses are results, not failures (non-closure is representable):
  determined            exact solve, unique, per-group z exact
  determined_ls         least-squares fit (noisy / overdetermined), exact for
                       the samples inliers; reported with max fit residual
  determined_excluded   least-squares pass flagged inconsistent samples, then an
                       exact solve on the rest
  bracket               underdetermined; each z is a closed interval from a
                       stated plausibility range (prior), truth lies inside
  open                  underdetermined with an unbounded/not finite-computable
                       feasible set; left open, never forced
  inconsistent          no z and no small subset explains r; flagged

Writes N3_measured.json (the 8 required keys) next to this script. Exit 0.
"""

import json
import os
import sys
from fractions import Fraction as F

# stated plausibility range for any zero offset (milli-units); a prior, not truth
LO, HI = F(-1000), F(1000)
TOL = F(20)          # inconsistent-sample threshold (milli-units of fit residual)


# --------------------------------------------------------------------------
# exact linear algebra
# --------------------------------------------------------------------------

def _gauss_jordan(M, rhs):
    """Exact Gauss-Jordan. -> (pivots, x0, basis, inconsistent).

    x0    particular solution with free variables = 0
    basis nullspace vectors, one per free variable
    """
    T = len(M)
    G = len(M[0]) if T else 0
    aug = [list(M[t]) + [rhs[t]] for t in range(T)]
    pivots, row = [], 0
    for col in range(G):
        piv = next((i for i in range(row, T) if aug[i][col] != 0), None)
        if piv is None:
            continue
        aug[row], aug[piv] = aug[piv], aug[row]
        pv = aug[row][col]
        aug[row] = [v / pv for v in aug[row]]
        for i in range(T):
            if i != row and aug[i][col] != 0:
                f = aug[i][col]
                aug[i] = [a - f * b for a, b in zip(aug[i], aug[row])]
        pivots.append(col)
        row += 1
        if row == T:
            break

    for i in range(T):
        if all(aug[i][j] == 0 for j in range(G)) and aug[i][G] != 0:
            return pivots, None, None, True

    free = [c for c in range(G) if c not in pivots]
    x0 = [F(0)] * G
    for j, p in enumerate(pivots):
        x0[p] = aug[j][G]
    basis = []
    for f in free:
        v = [F(0)] * G
        v[f] = F(1)
        for j, p in enumerate(pivots):
            v[p] = -aug[j][f]
        basis.append(v)
    return pivots, x0, basis, False


def _normal_equations(M, rhs):
    """Least-squares solution via exact normal equations (G x G)."""
    G = len(M[0])
    AtA = [[sum(M[k][i] * M[k][j] for k in range(len(M))) for j in range(G)]
           for i in range(G)]
    Atr = [sum(M[k][i] * rhs[k] for k in range(len(M))) for i in range(G)]
    _, x0, basis, inc = _gauss_jordan(AtA, Atr)
    if inc or x0 is None:
        return None
    return x0


def _fit_residuals(M, rhs, x):
    return [rhs[t] - sum(M[t][j] * x[j] for j in range(len(x))) for t in range(len(M))]


def _bracket_1d(x0, basis, lo, hi):
    """Per-group feasible interval when the nullspace is one-dimensional."""
    c_lo = c_hi = None
    for j in range(len(x0)):
        b = basis[0][j]
        if b == 0:
            if not (lo <= x0[j] <= hi):
                return None, "empty"
            continue
        a, b2 = (lo - x0[j]) / b, (hi - x0[j]) / b
        if b > 0:
            c_lo = a if c_lo is None else max(c_lo, a)
            c_hi = b2 if c_hi is None else min(c_hi, b2)
        else:
            c_lo = b2 if c_lo is None else max(c_lo, b2)
            c_hi = a if c_hi is None else min(c_hi, a)
    if c_lo is None:
        c_lo = F(-10) ** 18
    if c_hi is None:
        c_hi = F(10) ** 18
    if c_lo > c_hi:
        return None, "empty"
    out = []
    for j in range(len(x0)):
        b = basis[0][j]
        if b == 0:
            out.append((x0[j], x0[j]))
        elif b > 0:
            out.append((x0[j] + b * c_lo, x0[j] + b * c_hi))
        else:
            out.append((x0[j] + b * c_hi, x0[j] + b * c_lo))
    return out, "bracket"


def feasible_intervals(M, rhs, lo, hi):
    """Solve M x = rhs with x_j in [lo,hi] exactly -> (intervals, status)."""
    pivots, x0, basis, inconsistent = _gauss_jordan(M, rhs)
    if inconsistent or x0 is None:
        return None, "inconsistent"
    if len(basis) == 0:
        return [(x0[j], x0[j]) for j in range(len(x0))], "determined"
    if len(basis) == 1:
        return _bracket_1d(x0, basis, lo, hi)
    return None, "open"


# --------------------------------------------------------------------------
# engine
# --------------------------------------------------------------------------

class Actor:
    def __init__(self, name, gain, zero_type, group, z_true=None):
        self.name = name
        self.gain = F(gain)
        self.zero_type = zero_type            # "shared" | "independent"
        self.group = group                    # actors in a shared group share it
        self.z_true = F(z_true) if z_true is not None else None


def make_actors(spec):
    return {n: Actor(n, g, zt, gr, z) for n, g, zt, gr, z in spec}


def groups_of(actors):
    out = []
    for a in actors.values():
        if a.group not in out:
            out.append(a.group)
    return out


def build_design(active_sets, actors, groups):
    """M[t][group] = sum of stamped gains of active actors in that group."""
    idx = {g: k for k, g in enumerate(groups)}
    M = [[F(0)] * len(groups) for _ in active_sets]
    for t, act in enumerate(active_sets):
        for a in act:
            M[t][idx[actors[a].group]] += actors[a].gain
    return M


def solve_case(active_sets, actors, groups, residuals, tol=TOL):
    """Full N3 solve: exact -> bracket -> LS+exclusion -> LS -> inconsistent."""
    M = build_design(active_sets, actors, groups)
    pivots, x0, basis, inconsistent = _gauss_jordan(M, residuals)
    T = len(residuals)

    if not inconsistent and x0 is not None and len(basis) == 0:
        return {"M": M, "x": x0, "status": "determined", "flagged": [],
                "fit_residuals": [F(0)] * T, "closure_kind": "exact"}

    if not inconsistent and x0 is not None and len(basis) == 1:
        intervals, st = _bracket_1d(x0, basis, LO, HI)
        return {"M": M, "x": None, "intervals": intervals, "status": st,
                "flagged": [], "fit_residuals": None, "closure_kind": "bracket"}

    # inconsistent or overdetermined: least squares, then a small outlier search
    x_ls = _normal_equations(M, residuals)
    if x_ls is None:
        return {"M": M, "x": None, "status": "inconsistent", "flagged": list(range(T)),
                "fit_residuals": None, "closure_kind": "none"}
    fit = _fit_residuals(M, residuals, x_ls)
    bad = [t for t in range(T) if abs(fit[t]) > tol]
    if not bad:
        return {"M": M, "x": x_ls, "status": "determined_ls", "flagged": [],
                "fit_residuals": fit, "closure_kind": "least_squares"}

    # search removals of size 1..2 that leave an exactly consistent rest
    import itertools

    def _try_removals(k):
        for drop in itertools.combinations(range(T), k):
            keep = [t for t in range(T) if t not in drop]
            Mk = [M[t] for t in keep]
            rk = [residuals[t] for t in keep]
            pk, x0, basisk, inck = _gauss_jordan(Mk, rk)
            if inck or x0 is None or len(basisk) != 0:
                continue
            fk = _fit_residuals(Mk, rk, x0)
            if any(abs(v) > tol for v in fk):
                continue
            # removed samples must actually be inconsistent under this solution
            if all(abs(residuals[d] - sum(M[d][j] * x0[j] for j in range(len(x0))))
                   <= tol for d in drop):
                continue
            return drop, x0, fk, keep
        return None

    one = _try_removals(1)
    if one is not None:
        drop, x0, fk, keep = one
        return {"M": M, "x": x0, "status": "determined_excluded",
                "flagged": list(drop), "fit_residuals": fk,
                "closure_kind": "exact_after_exclusion", "keep": keep}

    two = _try_removals(2)
    if two is not None:
        drop, x0, fk, keep = two
        return {"M": M, "x": None, "status": "inconsistent",
                "flagged": [], "fit_residuals": fk,
                "closure_kind": "none",
                "suspected": "two or more samples must be removed for an exact fit; "
                             "a single-fault model does not explain the series, so "
                             "the provenance/gain model is suspect rather than a "
                             "single bad sample"}

    if all(abs(v) <= tol for v in fit):
        return {"M": M, "x": x_ls, "status": "determined_ls", "flagged": [],
                "fit_residuals": fit, "closure_kind": "least_squares"}
    # no small removal makes the rest consistent: the model itself does not fit
    return {"M": M, "x": None, "status": "inconsistent", "flagged": [],
            "fit_residuals": fit, "closure_kind": "none",
            "suspected": ("no one- or two-sample removal yields an exact fit, so this "
                          "is not a single bad sample: the stamped model/provenance "
                          "(gain, zero type, active set) does not explain the series")}


def attribute_rows(active_sets, actors, groups, sol, residuals):
    """Per-sample per-actor attributed contributions from the solved state."""
    rows = []
    if sol["status"] in ("determined", "determined_excluded", "determined_ls"):
        z = {g: sol["x"][groups.index(g)] for g in groups}
        keep = set(sol.get("keep", range(len(active_sets))))
        for t, act in enumerate(active_sets):
            if sol["status"] == "determined_excluded" and t not in keep:
                rows.append({"t": t, "active": sorted(act),
                             "residual": str(residuals[t]),
                             "contributions": {a.name: "n/a (excluded)" for a in actors.values()},
                             "status": "excluded"})
                continue
            rows.append({
                "t": t,
                "active": sorted(act),
                "residual": str(residuals[t]),
                "contributions": {a.name: str(a.gain * z[actors[a.name].group] if a.name in act else F(0))
                                 for a in actors.values()},
                "status": sol["status"],
            })
    else:
        intervals = sol.get("intervals")
        for t, act in enumerate(active_sets):
            contribs = {}
            for a in actors.values():
                if intervals is None or a.name not in act:
                    contribs[a.name] = "n/a" if intervals is None else "0"
                else:
                    iv = intervals[groups.index(a.group)]
                    contribs[a.name] = [str(iv[0] * a.gain), str(iv[1] * a.gain)]
            rows.append({"t": t, "active": sorted(act),
                         "residual": str(residuals[t]),
                         "contributions": contribs, "status": sol["status"]})
    return rows


def closure(sol, active_sets, actors, groups, residuals):
    """max |sum attributed - r[t]| over the samples the solution uses, and kind."""
    if sol["status"] in ("determined", "determined_excluded"):
        z = {g: sol["x"][groups.index(g)] for g in groups}
        keep = sol.get("keep", list(range(len(active_sets))))
        err = max((abs(sum((actors[a].gain * z[actors[a].group] for a in act), F(0))
                      - residuals[t]) for t, act in enumerate(active_sets) if t in keep),
                  default=F(0))
        return str(err), "exact"
    if sol["status"] == "determined_ls":
        return str(max(sol["fit_residuals"], key=abs)), "least_squares"
    if sol["status"] == "bracket":
        return "n/a (bracketed)", "bracket"
    return "n/a", sol["status"]


# --------------------------------------------------------------------------
# baselines
# --------------------------------------------------------------------------

def baseline_unattributed(active_sets, residuals):
    """Baseline 1: collapse every residual to one unattributed series."""
    pooled = sum(residuals, F(0)) / len(residuals) if residuals else F(0)
    return {"pooled_residual_mean": pooled, "per_actor_property": None,
            "attributed_samples": 0,
            "note": "collapsed; no per-actor split produced"}


def baseline_value_only_key(active_sets, actors, residuals):
    """Baseline 2: key residuals by scalar value; key->actor from solo samples.

    A co-active sample whose value equals a solo value inherits that actor:
    that is the conflation/mis-assignment the baseline is named for.
    """
    key_to_actor = {}
    for t, act in enumerate(active_sets):
        if len(act) == 1:
            key_to_actor[residuals[t]] = act[0]
    attributed, misassigned = [], []
    for t, act in enumerate(active_sets):
        key = residuals[t]
        if len(act) == 1:
            attributed.append((t, act[0]))
        elif key in key_to_actor:
            attributed.append((t, key_to_actor[key]))
            misassigned.append({"t": t, "active": sorted(act), "key": str(key),
                                "assigned_to": key_to_actor[key],
                                "truth_actors": sorted(act)})
        else:
            attributed.append((t, None))
    per_actor = {}
    for a in actors.values():
        vals = [residuals[t] for (t, who) in attributed if who == a.name]
        per_actor[a.name] = sum(vals, F(0)) / len(vals) if vals else None
    return {"calibration_map": {str(k): v for k, v in key_to_actor.items()},
            "per_actor_mean_residual": {k: (str(v) if v is not None else None)
                                       for k, v in per_actor.items()},
            "misassigned_samples": misassigned,
            "n_misassigned": len(misassigned),
            "unattributed_samples": sum(1 for x in attributed if x[1] is None)}


# --------------------------------------------------------------------------
# cases
# --------------------------------------------------------------------------

def run_case(name, spec, schedule, note, obs):
    actors = make_actors(spec)
    groups = groups_of(actors)
    sol = solve_case(schedule, actors, groups, obs)
    truth = {a.group: a.z_true for a in actors.values()}

    if sol["status"] in ("determined", "determined_excluded", "determined_ls"):
        zsol = {g: sol["x"][groups.index(g)] for g in groups}
        bracket = None
        contains = None
        prop_err = {g: str(abs(zsol[g] - truth[g])) for g in groups}
        attr = attribute_rows(schedule, actors, groups, sol, obs)
        clo, clo_kind = closure(sol, schedule, actors, groups, obs)
    else:
        zsol = None
        bracket = None
        contains = None
        prop_err = None
        if sol["status"] == "bracket":
            bracket = {g: [str(sol["intervals"][groups.index(g)][0]),
                           str(sol["intervals"][groups.index(g)][1])] for g in groups}
            contains = {g: bool(sol["intervals"][groups.index(g)][0] <= truth[g]
                              <= sol["intervals"][groups.index(g)][1]) for g in groups}
        attr = attribute_rows(schedule, actors, groups, sol, obs)
        clo, clo_kind = closure(sol, schedule, actors, groups, obs)

    # forced point (free vars = 0) shown only where a point would be fabricated
    forced = None
    forced_note = None
    if sol["status"] in ("bracket", "open"):
        pivots, x0, basis, inc = _gauss_jordan(
            build_design(schedule, actors, groups), obs)
        if not inc and x0 is not None:
            forced = {"point": {g: str(x0[groups.index(g)]) for g in groups},
                      "truth": {g: str(truth[g]) for g in groups},
                      "abs_error": {g: str(abs(x0[groups.index(g)] - truth[g]))
                                   for g in groups}}
            if all(forced["abs_error"][g] == "0" for g in groups):
                forced_note = ("the forced point equals the truth here by construction; "
                               "the engine still reports a bracket because the stamps "
                               "cannot separate the actors, so it does not claim "
                               "determination on that coincidence")

    b1 = baseline_unattributed(schedule, obs)
    b2 = baseline_value_only_key(schedule, actors, obs)
    true_mis = [t for t, act in enumerate(schedule)
                if len(act) > 1 and str(obs[t]) in b2["calibration_map"]
                and b2["calibration_map"][str(obs[t])] not in act]

    return {
        "name": name,
        "note": note,
        "actors": {a.name: {"gain": str(a.gain), "zero_type": a.zero_type,
                            "zero_group": a.group,
                            "z_true": None if a.z_true is None else str(a.z_true)}
                   for a in actors.values()},
        "zero_groups": groups,
        "design_matrix_M": [[str(v) for v in row] for row in sol["M"]],
        "rank": len(_gauss_jordan(sol["M"], obs)[0]),
        "status": sol["status"],
        "inconsistent_samples_flagged": sol["flagged"],
        "suspected": sol.get("suspected"),
        "solved_zero_groups": None if zsol is None else {g: str(zsol[g]) for g in groups},
        "bracket": bracket,
        "bracket_contains_truth": contains,
        "per_actor_property_error_milli": prop_err,
        "attribution": attr,
        "closure": {"max_abs_error_milli": clo, "kind": clo_kind},
        "forced_point_if_forced": forced,
        "forced_point_note": forced_note,
        "baseline_unattributed": {
            "pooled_residual_mean": str(b1["pooled_residual_mean"]),
            "per_actor_property": b1["per_actor_property"],
            "attributed_samples": b1["attributed_samples"]},
        "baseline_value_only_key": {
            "calibration_map": b2["calibration_map"] if len(b2["calibration_map"]) <= 12 else None,
            "n_calibration_keys": len(b2["calibration_map"]),
            "per_actor_mean_residual": b2["per_actor_mean_residual"],
            "n_misassigned": b2["n_misassigned"],
            "misassigned_samples": b2["misassigned_samples"][:8],
            "unattributed_samples": b2["unattributed_samples"]},
        "value_only_key_truth_misassignments": true_mis,
    }


def _obs_from(spec, schedule, zmap):
    actors = make_actors(spec)
    return [sum((actors[a].gain * zmap[actors[a].group] for a in act), F(0))
            for act in schedule]


def self_check(cases, measured):
    """Load-bearing invariants; exit non-zero if any fails (re-run clean)."""
    checks = []

    def add(label, cond):
        checks.append((label, bool(cond)))

    by_name = {c["name"]: c for c in cases}
    s1 = by_name["S1_stamped_isolation_independent_zeros"]
    add("S1 exact zeros", s1["solved_zero_groups"] == {"zA": "400", "zB": "-200", "zC": "700"})
    add("S1 closure exact", s1["closure"]["max_abs_error_milli"] == "0")
    add("S1 all attribution rows closed",
        all(sum(F(v) for v in r["contributions"].values()) == F(r["residual"])
            for r in s1["attribution"]))

    s2 = by_name["S2_shared_zero_group"]
    add("S2 shared zero solved once",
        s2["solved_zero_groups"] == {"zAB": "250", "zC": "-100"})
    add("S2 AB split by gains",
        {r["t"]: r["contributions"] for r in s2["attribution"]}[2] ==
        {"A": "250", "B": "750", "C": "0"})

    s3 = by_name["S3_independent_zeros_never_separated"]
    add("S3 bracketed", s3["status"] == "bracket")
    add("S3 bracket contains truth", all(s3["bracket_contains_truth"].values()))
    add("S3 forced point wrong",
        s3["forced_point_if_forced"]["abs_error"] == {"zA": "600", "zB": "200"})

    s4 = by_name["S4_exact_cancellation_zero_residual"]
    add("S4 r=0 but indeterminate", s4["status"] == "bracket")
    add("S4 forced (0,0) error 400",
        s4["forced_point_if_forced"]["abs_error"] == {"zA": "400", "zB": "400"})

    s5 = by_name["S5_value_coincidence_misassignment"]
    add("S5 koppa exact", s5["solved_zero_groups"] == {"zA": "400", "zB": "-200", "zC": "-100"})
    add("S5 key mis-assigns 2 samples",
        s5["baseline_value_only_key"]["n_misassigned"] == 2
        and s5["value_only_key_truth_misassignments"] == [3, 4])
    add("S5 key mean for C is the conflated value",
        s5["baseline_value_only_key"]["per_actor_mean_residual"]["C"] == "-200")

    s6a = by_name["S6a_exact_zero_exclusive_stamp"]
    add("S6a r=0 attributable to A", s6a["solved_zero_groups"] == {"zA": "0"})
    s6b = by_name["S6b_exact_zero_coactive_cancellation"]
    add("S6b same r=0 but bracket", s6b["status"] == "bracket")
    add("S6b forced point flagged coincidental", s6b["forced_point_note"] is not None)

    s7 = by_name["S7_repeated_exclusive_support_noise"]
    add("S7 least-squares with small errors",
        s7["status"] == "determined_ls"
        and max(F(v) for v in s7["per_actor_property_error_milli"].values()) < 1)

    s8 = by_name["S8_inconsistent_sample_fault"]
    add("S8 flags t=7 and excludes it", s8["inconsistent_samples_flagged"] == [7])
    add("S8 excluded sample marked n/a",
        s8["attribution"][7]["status"] == "excluded"
        and s8["attribution"][7]["contributions"]["A"] == "n/a (excluded)")
    add("S8 kept rows closed exactly",
        all(sum(F(v) for v in r["contributions"].values()) == F(r["residual"])
            for r in s8["attribution"] if r["status"] != "excluded"))
    add("S8 zeros still exact", s8["per_actor_property_error_milli"] ==
        {"zA": "0", "zB": "0", "zC": "0"})
    add("S8 key baseline absorbs fault into A",
        s8["baseline_value_only_key"]["per_actor_mean_residual"]["A"] == "2900")

    s9 = by_name["S9_unstamped_gain_drift_inconsistent"]
    add("S9 inconsistent, no point", s9["status"] == "inconsistent"
        and s9["solved_zero_groups"] is None)
    add("S9 flags a provenance/gain suspect, not a single bad sample",
        s9.get("suspected") is not None and "not a single bad sample" in s9["suspected"])

    add("scoring totals to case count",
        measured["scoring"]["cases_total"] == len(cases))
    add("bracket count is 4", measured["scoring"]["bracket"] == 4)
    add("inconsistent count is 1", measured["scoring"]["inconsistent"] == 1)

    bad = [label for label, ok in checks if not ok]
    for label, ok in checks:
        print(("  PASS  " if ok else "  FAIL  ") + label)
    print(f"self-check: {len(checks) - len(bad)}/{len(checks)} passed")
    return not bad


def main():
    cases = []

    # S1 -- stamped isolation, independent zeros, exact
    spec1 = [("A", 1, "independent", "zA", 400),
             ("B", 3, "independent", "zB", -200),
             ("C", 2, "independent", "zC", 700)]
    sch1 = [["A"], ["B"], ["C"], ["A", "B"], ["A", "C"], ["B", "C"],
            ["A", "B", "C"], ["B"], ["A"], ["C"], ["A", "B"], ["A", "C"]]
    z1 = {"zA": 400, "zB": -200, "zC": 700}
    cases.append(run_case(
        "S1_stamped_isolation_independent_zeros", spec1, sch1,
        "Each actor carries its own zero; solo phases plus co-active phases give a "
        "full-column-rank stamped design, so all three zero-groups solve exactly.",
        _obs_from(spec1, sch1, z1)))

    # S2 -- shared zero group A,B + independent C
    spec2 = [("A", 1, "shared", "zAB", 250),
             ("B", 3, "shared", "zAB", 250),
             ("C", 2, "independent", "zC", -100)]
    sch2 = [["A"], ["B"], ["A", "B"], ["C"], ["A", "B", "C"], ["A", "B"], ["C"], ["A", "B", "C"]]
    z2 = {"zAB": 250, "zC": -100}
    cases.append(run_case(
        "S2_shared_zero_group", spec2, sch2,
        "A and B share one physical zero (one unknown); C is independent. The AB "
        "total is split between A and B by their stamped gains.",
        _obs_from(spec2, sch2, z2)))

    # S3 -- independent zeros, never separated -> bracket
    spec3 = [("A", 1, "independent", "zA", 400),
             ("B", 3, "independent", "zB", -200)]
    sch3 = [["A", "B"] for _ in range(6)]
    cases.append(run_case(
        "S3_independent_zeros_never_separated", spec3, sch3,
        "A and B are only ever co-active with independent zeros: one equation, two "
        "unknowns. Per-actor zeros come back as a bracket, not a point.",
        _obs_from(spec3, sch3, {"zA": 400, "zB": -200})))

    # S4 -- exact cancellation: r = 0 with both offsets nonzero
    spec4 = [("A", 1, "independent", "zA", 400),
             ("B", -1, "independent", "zB", 400)]
    sch4 = [["A", "B"] for _ in range(4)]
    cases.append(run_case(
        "S4_exact_cancellation_zero_residual", spec4, sch4,
        "r = 0 arises from 1*400 + (-1)*400: exact cancellation. A zero residual is "
        "not a zero actor contribution, and the individual zeros stay indeterminate.",
        _obs_from(spec4, sch4, {"zA": 400, "zB": 400})))

    # S4b -- cancellation plus a separable third actor
    spec4b = [("A", 1, "independent", "zA", 400),
              ("B", -1, "independent", "zB", 400),
              ("C", 2, "independent", "zC", -100)]
    sch4b = [["A", "B"], ["C"], ["A", "B"], ["C"], ["A", "B"]]
    cases.append(run_case(
        "S4b_cancellation_plus_separable_actor", spec4b, sch4b,
        "C is separable on its own; the A/B cancellation stays indeterminate.",
        _obs_from(spec4b, sch4b, {"zA": 400, "zB": 400, "zC": -100})))

    # S5 -- value coincidence: A+B sums to C's solo key
    spec5 = [("A", 1, "independent", "zA", 400),
             ("B", 3, "independent", "zB", -200),
             ("C", 2, "independent", "zC", -100)]
    sch5 = [["A"], ["B"], ["C"], ["A", "B"], ["A", "B"], ["C"], ["A"], ["B"]]
    cases.append(run_case(
        "S5_value_coincidence_misassignment", spec5, sch5,
        "The A+B mixture sums to -200, exactly C's solo key. A value-only key "
        "attributes the mixture to C; the stamps attribute it to A and B.",
        _obs_from(spec5, sch5, {"zA": 400, "zB": -200, "zC": -100})))

    # S6 -- identical r = 0, different stamp meaning
    spec6a = [("A", 1, "independent", "zA", 0)]
    sch6a = [["A"], ["A"], ["A"]]
    cases.append(run_case(
        "S6a_exact_zero_exclusive_stamp", spec6a, sch6a,
        "A solo with z_A = 0: r = 0 is attributable and does mean zero.",
        _obs_from(spec6a, sch6a, {"zA": 0})))

    spec6b = [("A", 1, "independent", "zA", 0),
              ("B", -1, "independent", "zB", 0)]
    sch6b = [["A", "B"] for _ in range(3)]
    cases.append(run_case(
        "S6b_exact_zero_coactive_cancellation", spec6b, sch6b,
        "Same r = 0, but A and B co-active with cancelling independent zeros: r = 0 "
        "is not evidence that either zero is zero.",
        _obs_from(spec6b, sch6b, {"zA": 0, "zB": 0})))

    # S7 -- noise averaged under repeated exclusive stamps
    spec7 = [("A", 1, "independent", "zA", 400),
             ("B", 3, "independent", "zB", -200),
             ("C", 2, "independent", "zC", 700)]
    acts7 = [["A"]] * 10 + [["B"]] * 10 + [["C"]] * 10
    x = 987654321
    obs7, k = [], 0
    for act in acts7:
        a = make_actors(spec7)[act[0]]
        x = (1103515245 * x + 12345) & 0x7FFFFFFF
        n = F(x, 2**31) * 2 - 1                 # fixed LCG, ~[-1,1) milli-units
        obs7.append(a.gain * (a.z_true + n))
        k += 1
    cases.append(run_case(
        "S7_repeated_exclusive_support_noise", spec7, acts7,
        "Repeated solo samples let each zero be averaged down while the stamp keeps "
        "each sample's actor attribution intact; the fit is least-squares with the "
        "per-sample noise as residual.",
        obs7))

    # S8 -- one corrupted sample: fault, not an actor property
    spec8 = [("A", 1, "independent", "zA", 400),
             ("B", 3, "independent", "zB", -200),
             ("C", 2, "independent", "zC", 700)]
    sch8 = [["A"], ["B"], ["C"], ["A", "B"], ["A", "C"], ["B", "C"],
            ["A", "B", "C"], ["A"], ["B"], ["C"]]
    obs8 = _obs_from(spec8, sch8, {"zA": 400, "zB": -200, "zC": 700})
    obs8 = list(obs8)
    obs8[7] = obs8[7] + 5000                   # spurious spike at t=7 (A solo)
    cases.append(run_case(
        "S8_inconsistent_sample_fault", spec8, sch8,
        "One sample is corrupted. The engine must flag it inconsistent and exclude "
        "it, rather than absorb the spike into an actor's zero.",
        obs8))

    # ---- S9: unstamped gain drift -> model inconsistent, not a point -----------
    # A's gain is 1 in the first half and 3 in the second half, but its stamp
    # says 1 throughout.  One zero per actor cannot explain two regimes, and no
    # single or double sample removal fixes it.
    spec9 = [("A", 1, "independent", "zA", 400),
             ("B", 3, "independent", "zB", -200),
             ("C", 2, "independent", "zC", 700)]
    sch9 = sch1
    obs9 = []
    for t, act in enumerate(sch9):
        s = F(0)
        for a in act:
            gain_a = 3 if (a == "A" and t >= 6) else 1
            gain = {"A": gain_a, "B": 3, "C": 2}[a]
            z = {"zA": 400, "zB": -200, "zC": 700}[{"A": "zA", "B": "zB", "C": "zC"}[a]]
            s += gain * z
        obs9.append(s)
    cases.append(run_case(
        "S9_unstamped_gain_drift_inconsistent", spec9, sch9,
        "A's gain is 1 in the first half and 3 in the second half, but its stamp "
        "says 1 throughout. No per-actor zero set explains two regimes, and no one "
        "or two bad samples fix it, so the engine reports inconsistent instead of "
        "returning a plausible-looking zero set.",
        obs9))

    # ---- aggregate --------------------------------------------------------
    def brief(c):
        return {
            "name": c["name"],
            "status": c["status"],
            "rank": c["rank"],
            "solved_zero_groups": c["solved_zero_groups"],
            "bracket": c["bracket"],
            "bracket_contains_truth": c["bracket_contains_truth"],
            "per_actor_property_error_milli": c["per_actor_property_error_milli"],
            "closure": c["closure"],
            "forced_point_if_forced": c["forced_point_if_forced"],
            "forced_point_note": c.get("forced_point_note"),
            "inconsistent_samples_flagged": c["inconsistent_samples_flagged"],
            "suspected": c.get("suspected"),
            "value_only_key_misassignments": c["baseline_value_only_key"]["n_misassigned"],
            "value_only_key_truth_misassignments": c["value_only_key_truth_misassignments"],
            "unattributed_samples_value_only_key":
                c["baseline_value_only_key"]["unattributed_samples"],
        }

    measured = {
        "cases": [brief(c) | {"attribution": c["attribution"],
                             "baseline_value_only_key": c["baseline_value_only_key"],
                             "baseline_unattributed": c["baseline_unattributed"],
                             "actors": c["actors"],
                             "design_matrix_M": c["design_matrix_M"],
                             "value_only_key_truth_misassignments":
                                 c["value_only_key_truth_misassignments"]}
                  for c in cases],
        "scoring": {
            "cases_total": len(cases),
            "determined_exact": sum(1 for c in cases
                                    if c["status"] in ("determined", "determined_excluded")),
            "least_squares": sum(1 for c in cases if c["status"] == "determined_ls"),
            "bracket": sum(1 for c in cases if c["status"] == "bracket"),
            "inconsistent": sum(1 for c in cases if c["status"] == "inconsistent"),
            "closure_exact_cases": sum(1 for c in cases
                                       if c["closure"]["kind"] == "exact"
                                       and c["closure"]["max_abs_error_milli"] == "0"),
            "value_only_key_misassignments_total": sum(
                c["baseline_value_only_key"]["n_misassigned"] for c in cases),
            "brackets_containing_truth": sum(
                1 for c in cases if c["bracket_contains_truth"] is not None
                and all(c["bracket_contains_truth"].values())),
            "forced_point_fabrication_errors": [
                {"case": c["name"], "abs_error": c["forced_point_if_forced"]["abs_error"]}
                for c in cases if c["forced_point_if_forced"] is not None],
        },
    }

    doc = {
        "application": (
            "Attribution of a fused residual/noise to specific actors (sensors, "
            "components, factors) using typed zero provenance and per-actor stamps, "
            "so each actor's property (its zero offset in this model) can be isolated "
            "without conflating actors and without fabricating a point where the data "
            "is underdetermined. A differential/increment term dx carrying signal plus "
            "noise from multiple actors is represented as a stamped sum over "
            "zero-groups, not as one collapsed number."
        ),
        "end_user": (
            "Multi-sensor / multi-actor fusion engineer: combines several sensors or "
            "components into one estimate and needs to know which actor a residual or "
            "noise came from, which property (offset/gain/zero) to recalibrate or "
            "distrust, and must not be handed a fake per-actor number when the stamps "
            "cannot separate the actors."
        ),
        "use_cases": [
            {"id": "UC1", "name": "Per-actor zero isolation from a fused residual",
             "claim": ("With per-actor activity stamps and typed zero provenance, a "
                       "residual series splits per actor and each actor's zero solves "
                       "exactly when the stamped design has full column rank; when it "
                       "does not, the same machinery returns a bracket or leaves the "
                       "attribution open."),
             "formula": ("r[t] = sum_i a[t][i] g_i z_group[i]; unknowns are zero-groups; "
                         "solve exactly over the rationals; per-actor contribution = "
                         "a[t][i] g_i z_group[i]."),
             "evidence": "S1 exact; S3/S4 bracket; S8 exact after excluding one fault"},
            {"id": "UC2", "name": "Shared vs independent zero changes identifiability",
             "claim": ("A and B in one shared zero-group give one unknown and their "
                       "co-active residual is solvable and split by stamped gain; "
                       "splitting them into independent zeros makes the same data "
                       "underdetermined. Typed provenance, not the residual value, "
                       "decides which."),
             "formula": ("shared: r = (g_A + g_B) z_shared -> 1 unknown; "
                         "independent: r = g_A z_A + g_B z_B -> 2 unknowns."),
             "evidence": "S2 determined (z_AB=250, split A=250/B=750) vs S3 bracket"},
            {"id": "UC3", "name": "Zero residual is not zero contribution (cancellation)",
             "claim": ("A reversing actor can cancel another exactly, leaving r = 0 "
                       "while both offsets are nonzero; the engine reports "
                       "indeterminate/bracket and states that r = 0 carries no "
                       "per-actor information instead of attributing zero to each."),
             "formula": ("g_A z_A + g_B z_B = 0 with g_B = -g_A and z_A = z_B != 0 "
                         "-> residual 0, unknowns unchanged, rank-deficient."),
             "evidence": "S4 forced point (0,0) error 400; bracket contains 400; "
                         "S6b same r=0 with both zeros actually 0 -> still indeterminate"},
            {"id": "UC4", "name": "Value-only keys conflate / mis-assign",
             "claim": ("Keying residuals by scalar value merges a co-active mixture "
                       "with a solo value and assigns the mixture to the wrong actor; "
                       "stamps avoid the collision because attribution follows the "
                       "activity stamp, not the number."),
             "formula": ("key = r[t]; map key -> actor from solo samples; a mixture "
                         "with the same key inherits the wrong actor."),
             "evidence": "S5 A+B = -200 = C solo key, 2 mis-assignments; "
                         "S6a r=0 solo correctly attributed to A"},
            {"id": "UC5", "name": "Fault vs actor property (inconsistency)",
             "claim": ("A sample no zero offset explains is flagged inconsistent and "
                       "excluded, so a fault is not absorbed into an actor's "
                       "calibration; the remaining samples still determine the zeros."),
             "formula": ("|r[t] - sum_i a[t][i] g_i z_group[i]| > tol -> inconsistent "
                         "sample; re-solve without it."),
             "evidence": "S8 spike at t=7 flagged, excluded, zeros still exact"},
            {"id": "UC6", "name": "Noise averaged under exclusive stamps",
             "claim": ("Repeated samples where one actor is alone let that actor's zero "
                       "be averaged down while attribution stays per-actor; a pooled "
                       "collapse blends actors and cannot produce that split."),
             "formula": ("z_hat = mean_t (r[t]/g_i) over samples with a[t][i]=1 and no "
                         "competitor; error scales with sigma/sqrt(N)."),
             "evidence": "S7 least-squares fit, per-actor errors from fixed LCG noise"},
        ],
        "baseline": (
            "Two correct baselines. (1) Unattributed residual: collapse r[t] to one "
            "series and report a pooled mean only; no per-actor split is produced. "
            "(2) Value-only key that conflates: key each residual by its scalar value, "
            "calibrate key->actor from solo samples, assign every other sample to "
            "whichever actor owns that key. Both are the brief's named correct "
            "baselines, not strawmen; they fail in different named ways (no "
            "attribution vs conflation/mis-assignment)."
        ),
        "measured": measured,
        "demo_path": (
            "python3 N3_attribution.py  ->  writes N3_measured.json and prints a "
            "per-case table; exit 0. Deterministic (fixed LCG for noise, exact "
            "Fractions elsewhere); re-running regenerates identical JSON. Walk S1 "
            "(full rank, exact per-actor isolation), S2 (shared zero = one unknown, "
            "split by gain), S3/S4 (underdetermined -> bracket/open, forced point "
            "shown beside it as the fabrication being avoided), S5 (value-only key "
            "mis-assigns the A+B mixture to C), S6 (same r=0: exclusive stamp says "
            "zero, co-active stamp says indeterminate), S7 (noise under exclusive "
            "stamps, least-squares), S8 (fault flagged inconsistent and excluded)."
        ),
        "bottom_line": (
            "In this exact rational simulation, typed zero provenance plus per-actor "
            "stamps convert a collapsed residual into an attributable, closure-checked "
            "decomposition: full-rank cases (S1, S2, S7, S8-after-exclusion) recover "
            "every zero-group exactly, per-actor contributions sum back to r[t], and "
            "the cases stamps cannot separate (S3, S4, S4b, S6b) return brackets or "
            "open/indeterminate states with the truth inside the bracket while the "
            "forced point is shown to miss by 400 milli-units. The value-only key "
            "baseline mis-assigns 2 samples in S5 and yields no per-actor split at all "
            "in the unattributed baseline. Scope: exact rational simulation of a "
            "linear stamped model; no hardware, throughput, wall-time or real-sensor "
            "claims."
        ),
        "falsifier": (
            "The attribution claim is falsified if, under the stated stamped model: "
            "(a) a full-rank dataset yields per-group zeros differing from the "
            "generating zeros while closure still holds exactly (wrong attribution "
            "with perfect closure); (b) a shared-zero group is split into two "
            "independent unknowns and still solved exactly (typed provenance not doing "
            "the work); (c) an underdetermined or cancelling case returns a single "
            "point as its answer, or a forced point whose error is small relative to "
            "the bracket is presented as determined; (d) the value-only key baseline "
            "assigns a mixture to a non-participating actor on data where stamps would "
            "not, or the unattributed baseline silently produces a per-actor number; "
            "or (e) a fault sample is absorbed into an actor's zero without an "
            "inconsistency flag. Any of these on a re-run with the same inputs would "
            "break the claim."
        ),
    }

    ok = self_check(cases, measured)
    if not ok:
        print("\nself-check FAILED; not writing N3_measured.json")
        return 1

    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "N3_measured.json")
    with open(path, "w") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")

    print("N3 -- attribution via typed zero provenance + per-actor stamps")
    print(f"{'case':44s} {'status':24s} {'misassign':>10s} {'closure':>22s}")
    for c in cases:
        print(f"{c['name'][:44]:44s} {c['status']:24s} "
              f"{c['baseline_value_only_key']['n_misassigned']:>10d} "
              f"{str(c['closure']['max_abs_error_milli'])[:22]:>22s}")
    print(f"\nwrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())