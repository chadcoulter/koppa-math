#!/usr/bin/env python3
"""Verify the core kappa math library: exact identities + typed edges + retention.

Deterministic (fixed seeds / exact rational arithmetic), exit 0 on success,
writes KAPPA_CORE_MEASURED.json with the 8-key structure used across the panel.
No hardware/throughput claims.
"""
from __future__ import annotations

import json
import math
import os
import sys

# Make the repo root importable when run as `python3 kappa_core/verify_core.py`.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kappa_core.anchor import (
    div_anchor, division_identity, one_over_zero_dx, zero_over_zero_dx,
    division_identity_at_zero, one_over_zero_injective, kappa_distinguished,
    nonzero_kappa_is_not_collapsed, collapse_recombines_exact,
)
from kappa_core.zeros import (
    Prov, ZeroSource, resolve_typed, typed_vs_value_key_conflates,
    signed_zero_value_eq, signed_zero_typed_distinct, reciprocal_signed_zero_edge,
)
from kappa_core.nonclosure import (
    ResolutionState, classify_2x2, min_norm_zero_fiber, null_direction_invisible,
    collinear_bracket_not_point, inconsistent_not_bracket, four_states_demo,
)
from kappa_core.retention import (
    collapse_identity_demo, saturation_demo, first_difference_noise_var, anchor_split,
)


def _check(name, cond, detail=""):
    return {"check": name, "pass": bool(cond), "detail": detail}


def run_anchor():
    out = []
    out.append(_check("division_identity_nonzero", all(division_identity(a, b) for a in range(-6, 7) for b in range(1, 7))))
    out.append(_check("division_identity_zero_divisor", all(division_identity(a, 0) for a in range(-6, 7))))
    out.append(_check("div_anchor_zero_is_(0,a)", all(div_anchor(a, 0) == (0, a) for a in range(-6, 7))))
    out.append(_check("division_identity_at_zero", all(division_identity_at_zero(n) for n in range(-5, 6))))
    out.append(_check("one_over_zero_retains_numerator",
                      all(one_over_zero_dx(n, k).r == n for n in range(-5, 6) for k in range(3))))
    out.append(_check("zero_over_zero_is_indeterminate",
                      all(zero_over_zero_dx(k) == type(one_over_zero_dx(0, k))(0, 0, k) for k in range(3))))
    out.append(_check("one_over_zero_injective",
                      all(one_over_zero_injective(n1, n2, k) == (n1 == n2)
                          for n1 in range(-4, 5) for n2 in range(-4, 5) for k in range(3))))
    out.append(_check("kappa_distinguished",
                      all(kappa_distinguished(q, r, k1, k2) == (k1 != k2)
                          for q in range(3) for r in range(3) for k1 in range(3) for k2 in range(3))))
    out.append(_check("nonzero_kappa_not_collapsed",
                      all(nonzero_kappa_is_not_collapsed(q, r, k) or k == 0
                          for q in range(3) for r in range(3) for k in range(3))))
    out.append(_check("collapse_recombines_exact",
                      all(collapse_recombines_exact(a, b) for a in range(-20, 21) for b in range(1, 10))))
    out.append(_check("anchor_recombines_exact",
                      all(one_over_zero_dx(n, k).recombine(1) == n for n in range(-5, 6) for k in range(3))))
    return out


def run_zeros():
    out = []
    r_shared = resolve_typed(Prov.SHARED, 3, 7)
    r_indep = resolve_typed(Prov.INDEPENDENT, 3, 7)
    out.append(_check("shared_cancels", r_shared == ("ratio", 3, 7)))
    out.append(_check("independent_indeterminate", r_indep == ("indeterminate",)))
    out.append(_check("typed_distincts_shared_vs_independent", r_shared != r_indep))
    out.append(_check("value_key_conflates_zeros", typed_vs_value_key_conflates(ZeroSource.INHERITED_SHARED, ZeroSource.INHERITED_INDEPENDENT)))
    out.append(_check("signed_zero_value_eq", signed_zero_value_eq(0.0, -0.0)))
    out.append(_check("signed_zero_typed_distinct", signed_zero_typed_distinct(0.0, -0.0)))
    out.append(_check("reciprocal_signed_zero_edge_stdlib_raises",
                      "raises ZeroDivisionError" in reciprocal_signed_zero_edge(-0.0)
                      and "raises ZeroDivisionError" in reciprocal_signed_zero_edge(0.0),
                      "plain Python float division by zero raises ZeroDivisionError (numpy would give ∓inf); the +0/-0 distinction is the sign bit, tested above"))
    return out


def run_nonclosure():
    out = []
    fs = four_states_demo()
    out.append(_check("state_determined", fs["determined"] == "determined"))
    out.append(_check("state_bracket", fs["bracket"] == "bracket"))
    out.append(_check("state_inconsistent", fs["inconsistent"] == "inconsistent"))
    out.append(_check("state_unconstrained", fs["unconstrained"] == "unconstrained"))
    mn = min_norm_zero_fiber()
    out.append(_check("null_invisible_to_observation", mn["same_observation"] and mn["true_obs"] == 0))
    out.append(_check("min_norm_erases_true_null", mn["erased"] and mn["min_norm_repr"] == (0, 0) and mn["true"] == (2, -2)))
    out.append(_check("erasure_per_component", mn["erasure_per_component"] == (2, -2)))
    nd = null_direction_invisible()
    out.append(_check("null_direction_zero_observation", nd["null_obs"] == 0 and nd["zero_obs"] == 0))
    out.append(_check("null_direction_nonzero", nd["null_nonzero"]))
    cb = collinear_bracket_not_point()
    out.append(_check("collinear_is_bracket_not_point", cb["state"] == "bracket"))
    inc = inconsistent_not_bracket()
    out.append(_check("contradiction_is_inconsistent", inc["state"] == "inconsistent"))
    # bracket bounds are honest (contain the true family), not a fabricated point
    state, report = classify_2x2((1, 1, 1, 1), (1, 1), bounds=(0, 1))
    out.append(_check("bracket_contains_family",
                      state == ResolutionState.BRACKET
                      and report["bracket_x0"][0] <= 0.0 <= report["bracket_x0"][1]
                      and report["bracket_x1"][0] <= 1.0 <= report["bracket_x1"][1]))
    return out


def run_retention():
    out = []
    values = [0.37, -1.2, 2.5, 0.0, -0.0, 3.14159, -7.5, 1.0]
    d = 0.25
    ci = collapse_identity_demo(values, d)
    out.append(_check("collapse_error_equals_remainder_rms", ci["collapse_error_equals_remainder_rms"]))
    out.append(_check("anchored_reconstructs_exactly", ci["anchored_reconstructs_exactly"]))
    # exact rational anchor split: r in [0,d), tie at midpoint
    from fractions import Fraction
    q, r, kf, kc, tie = anchor_split(Fraction(1, 2), Fraction(1, 2))
    out.append(_check("exact_anchor_split_in_range", 0 <= r < Fraction(1, 2) and q == 1 and tie is False))
    q2, r2, _, _, tie2 = anchor_split(Fraction(1, 4), Fraction(1, 2))
    out.append(_check("exact_tie_is_bracket", tie2 and q2 == 0 and r2 == Fraction(1, 4)))
    # saturation: first-difference tracks the floor; remainder variance saturates
    sat = saturation_demo()
    ok_track = all(abs(row["first_difference_estimate"] - row["true_increment_variance"])
                   <= 0.35 * row["true_increment_variance"] + 1e-9 for row in sat)
    ok_saturate = sat[-1]["remainder_variance_over_d2"] < 0.15  # near 1/12 for large sigma
    out.append(_check("first_difference_tracks_floor", ok_track,
                      "; ".join(f"s={row['sigma_ind']}: est={row['first_difference_estimate']:.4f} "
                                f"true={row['true_increment_variance']:.4f}" for row in sat)))
    out.append(_check("remainder_variance_saturates", ok_saturate,
                      f"var(r)/d^2 at sigma=1.0 = {sat[-1]['remainder_variance_over_d2']:.4f} (limit 1/12={1/12:.4f})"))
    return out, sat


def main():
    print("=" * 74)
    print("kappa core library verification (exact identities + typed edges + retention)")
    print("=" * 74)

    anchor_checks = run_anchor()
    zero_checks = run_zeros()
    nonclosure_checks = run_nonclosure()
    retention_checks, sat = run_retention()
    all_checks = anchor_checks + zero_checks + nonclosure_checks + retention_checks

    print("\n--- anchor (q,r,kappa) + division anchor ---")
    for c in anchor_checks:
        print(f"  {'PASS' if c['pass'] else 'FAIL'}  {c['check']}  {c['detail']}")
    print("\n--- zero provenance (typed vs value-keyed, signed zero) ---")
    for c in zero_checks:
        print(f"  {'PASS' if c['pass'] else 'FAIL'}  {c['check']}  {c['detail']}")
    print("\n--- non-closure (four states / null / min-norm / bracket) ---")
    for c in nonclosure_checks:
        print(f"  {'PASS' if c['pass'] else 'FAIL'}  {c['check']}  {c['detail']}")
    print("\n--- retention vs collapse (identity + saturation) ---")
    for c in retention_checks:
        print(f"  {'PASS' if c['pass'] else 'FAIL'}  {c['check']}  {c['detail']}")

    n_pass = sum(1 for c in all_checks if c["pass"])
    print(f"\n{n_pass}/{len(all_checks)} checks pass")

    measured = {
        "application": (
            "Any component that needs an anchored/division value (quotient, retained remainder, "
            "zero-boundary datum kappa) or must type exact zeros and report non-closure honestly. "
            "This is the reusable core the seats and a runtime would import instead of re-deriving."
        ),
        "end_user": (
            "Library consumer / integrator: choosing the anchored representation, typing zeros by "
            "provenance, and reporting determined/bracket/inconsistent/unconstrained without "
            "fabricating a point or canceling an independent zero."
        ),
        "use_cases": [
            {"id": "core-anchor", "what_it_does": "Division anchor and (q,r,kappa) retention; quotient collapses at zero, remainder retains n; kappa distinguishes anchors; exact recombine.",
             "exact_formula": "div_anchor(a,0)=(0,a); a=b*q+r; 1/0dx=(0,n,kappa); 0/0dx=(0,0,kappa); n=0*0+n",
             "result": f"{sum(1 for c in anchor_checks if c['pass'])}/{len(anchor_checks)} anchor checks",
             "falsifier": "If the quotient does not collapse at zero, if n is not retained, if kappa fails to distinguish, or if recombine is not exact, the anchor core is wrong."},
            {"id": "core-zeros", "what_it_does": "Typed zero dispatch (shared cancels, independent indeterminate) vs value-keyed conflation; intrinsic vs inherited source; signed zero value vs sign bit.",
             "exact_formula": "resolve_typed(SHARED)->(U,V); resolve_typed(INDEPENDENT)->indeterminate; value_key(0)==value_key(0); typed_key(source) distinct; copysign separates +0/-0",
             "result": f"{sum(1 for c in zero_checks if c['pass'])}/{len(zero_checks)} zero checks",
             "falsifier": "If an independent zero cancels, if a shared zero does not cancel, if value-keyed does not conflate, or if signed zero is not value-equal but sign-distinct, the provenance core is wrong."},
            {"id": "core-nonclosure", "what_it_does": "Four resolution states; bracket (not point) for a collinear split; inconsistency by emptiness not width; null direction invisible to the observation; min-norm erases the true null value.",
             "exact_formula": "classify_2x2 full rank->determined, rank1 consistent->bracket, contradictory->inconsistent, all-zero->unconstrained; obs(2,-2)=obs(0,0)=0; min_norm=(0,0)",
             "result": f"{sum(1 for c in nonclosure_checks if c['pass'])}/{len(nonclosure_checks)} non-closure checks",
             "falsifier": "If a collinear split returns a point, if contradiction returns a bracket, if the null direction is distinguishable by the observation, or if min-norm does not return (0,0) while erasing (2,-2), the non-closure core is wrong."},
            {"id": "core-retention", "what_it_does": "collapse error == RMS(r) and anchored reconstruction exact; Var(r) saturates at d^2/12 (amplitude-blind) while a first-difference estimator tracks the true increment variance.",
             "exact_formula": "q*d+r reproduces dx; collapse error = RMS(r); Var(r)/d^2 -> 1/12; Var(dx[t+1]-dx[t])/2 -> 2*sigma^2",
             "result": f"{sum(1 for c in retention_checks if c['pass'])}/{len(retention_checks)} retention checks; saturation rows: " +
                      "; ".join(f"s={row['sigma_ind']} est={row['first_difference_estimate']:.3f} true={row['true_increment_variance']:.3f} var(r)/d^2={row['remainder_variance_over_d2']:.3f}" for row in sat),
             "falsifier": "If collapse error != RMS(r), if anchored reconstruction is not exact, if the first-difference estimate misses the true variance by >35%, or if var(r)/d^2 does not saturate near 1/12, the retention core is wrong."},
        ],
        "baseline": (
            "A collapsed scalar C = q*d (remainder discarded) and a value-keyed/point-estimate "
            "path that fabricates a split or cancels by value. These are correct baselines for "
            "identifiable cases; the core adds typed provenance, honest non-closure (bracket/"
            "inconsistent, never a fabricated point), and exact retention identity -- not a new "
            "estimator that beats a correct full recompute on identifiable data."
        ),
        "measured": {
            "anchor_checks": anchor_checks,
            "zero_checks": zero_checks,
            "nonclosure_checks": nonclosure_checks,
            "retention_checks": retention_checks,
            "saturation_demo": sat,
            "n_checks": len(all_checks),
            "n_pass": n_pass,
        },
        "demo_path": (
            "python3 kappa_core/verify_core.py  (exit 0, deterministic, writes "
            "kappa_core/KAPPA_CORE_MEASURED.json). Exact rational anchor splits; fixed-seed "
            "deterministic noise for the saturation/differencing demo; no timestamps or global RNG."
        ),
        "bottom_line": (
            "The core kappa math is now a library: the anchored value (q,r,kappa) with the division "
            "anchor (0,a) at zero, kappa retained and distinguishing, typed zero provenance that "
            "does not conflate shared/independent/intrinsic zeros or signed zeros, non-closure that "
            "returns a bracket for collinear splits and inconsistent for contradictions (emptiness "
            "not width), and retention where collapse error equals the discarded remainder RMS and "
            "anchored reconstruction is exact. Honest limits: this is exact identity + typing + "
            "non-closure structure, not a new estimator -- on identifiable data it does not beat a "
            "correct full recompute, and the in-span unmodeled/null direction remains invisible to "
            "any observation-based test (min-norm erases it by construction; SPECULATIVE: a "
            "cross-actor/prior model would be needed to make an in-span influence detectable)."
        ),
        "falsifier": (
            "The library fails if: an independent zero cancels or a shared zero does not; value-keyed "
            "fails to conflate or typed fails to distinguish; a collinear split returns a point instead "
            "of a bracket; a contradiction returns a bracket instead of inconsistent; the null "
            "direction is distinguishable by the observation; min-norm does not return (0,0) while "
            "erasing (2,-2); collapse error != RMS(r); anchored reconstruction is not exact; the "
            "first-difference estimator misses the true variance by >35%; or var(r)/d^2 does not "
            "saturate near 1/12. Concrete: any failing check above, or a re-run that is not "
            "byte-identical."
        ),
    }

    out_dir = os.path.dirname(os.path.abspath(__file__))
    out_path = os.path.join(out_dir, "KAPPA_CORE_MEASURED.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(measured, f, indent=2, sort_keys=True, allow_nan=False, default=str)
        f.write("\n")

    print(f"\nwrote {out_path}")
    if n_pass != len(all_checks):
        print(f"FAILED: {len(all_checks)-n_pass} check(s) did not pass")
        return 1
    print("exit 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
