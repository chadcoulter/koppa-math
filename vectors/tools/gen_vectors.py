#!/usr/bin/env python3
"""Generate the language-agnostic conformance vectors from the verified Python core.

Imports kappa_core (the verified library) and writes vectors/*.json plus manifest.json.
Rationals are emitted as {"num":int,"den":int}; floats appear only in retention_float.json
(with a per-case tolerance). Run from the repo root:  python3 vectors/tools/gen_vectors.py
The Go runner (go/cmd/vectorcheck) checks the Go core against these same vectors.
"""
from __future__ import annotations

import json
import os
import sys
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from kappa_core.anchor import (
    div_anchor, division_identity, one_over_zero_dx, zero_over_zero_dx,
    division_identity_at_zero, one_over_zero_injective, kappa_distinguished,
    nonzero_kappa_is_not_collapsed, collapse_recombines_exact,
)
from kappa_core.zeros import (
    Prov, ZeroSource, resolve_typed, typed_vs_value_key_conflates,
)
from kappa_core.nonclosure import (
    classify_2x2, min_norm_zero_fiber, null_direction_invisible, four_states_demo,
)
from kappa_core.retention import anchor_split, collapse_identity_demo, saturation_demo, build_increment, collapse_vs_anchor, first_difference_noise_var, variance, rmse, cost_of_discarding


def frac(fr):
    return {"num": fr.numerator, "den": fr.denominator}


def conv(v):
    if isinstance(v, tuple):
        return [conv(x) for x in v]
    if isinstance(v, Fraction):
        return frac(v)
    if isinstance(v, dict):
        return {k: conv(x) for k, x in v.items()}
    return v


def classify_case(mid, m, y, bounds):
    state, report = classify_2x2(m, y, bounds=bounds)
    expect = {"state": state.value}
    expect.update(conv(report))
    return {"id": mid, "op": "classify_2x2",
            "args": list(m) + list(y) + list(bounds), "expect": expect}


def anchor_cases():
    cases = []
    for a in range(-6, 7):
        for b in list(range(1, 7)) + [0]:
            cases.append({"id": f"anchor.div_anchor_{a}_{b}", "op": "div_anchor",
                          "args": [a, b], "expect": {"q": div_anchor(a, b)[0], "r": div_anchor(a, b)[1]}})
    for a in range(-6, 7):
        for b in range(1, 7):
            cases.append({"id": f"anchor.division_identity_{a}_{b}", "op": "division_identity",
                          "args": [a, b], "expect": division_identity(a, b)})
    for n in range(-5, 6):
        for k in range(3):
            cases.append({"id": f"anchor.one_over_zero_{n}_{k}", "op": "one_over_zero_dx",
                          "args": [n, k],
                          "expect": {"q": one_over_zero_dx(n, k).q, "r": one_over_zero_dx(n, k).r, "kappa": one_over_zero_dx(n, k).kappa}})
    for k in range(3):
        cases.append({"id": f"anchor.zero_over_zero_{k}", "op": "zero_over_zero_dx",
                      "args": [k], "expect": {"q": 0, "r": 0, "kappa": k}})
    for n in range(-5, 6):
        cases.append({"id": f"anchor.div_identity_at_zero_{n}", "op": "division_identity_at_zero",
                      "args": [n], "expect": division_identity_at_zero(n)})
    for n1 in range(-4, 5):
        for n2 in range(-4, 5):
            for k in range(3):
                cases.append({"id": f"anchor.one_over_zero_inj_{n1}_{n2}_{k}", "op": "one_over_zero_injective",
                              "args": [n1, n2, k], "expect": one_over_zero_injective(n1, n2, k)})
    for q in range(3):
        for r in range(3):
            for k1 in range(3):
                for k2 in range(3):
                    cases.append({"id": f"anchor.kappa_dist_{q}_{r}_{k1}_{k2}", "op": "kappa_distinguished",
                                  "args": [q, r, k1, k2], "expect": kappa_distinguished(q, r, k1, k2)})
    for q in range(3):
        for r in range(3):
            for k in range(3):
                cases.append({"id": f"anchor.nonzero_kappa_{q}_{r}_{k}", "op": "nonzero_kappa_is_not_collapsed",
                              "args": [q, r, k], "expect": nonzero_kappa_is_not_collapsed(q, r, k)})
    for a in range(-20, 21):
        for b in range(1, 10):
            cases.append({"id": f"anchor.collapse_recomb_{a}_{b}", "op": "collapse_recombines_exact",
                          "args": [a, b], "expect": collapse_recombines_exact(a, b)})
    return cases


def resolve_typed_expect(prov, U, V):
    r = resolve_typed(prov, U, V)
    if r[0] == "indeterminate":
        return {"result": "indeterminate"}
    return {"result": r[0], "U": r[1], "V": r[2]}


def zeros_cases():
    cases = []
    tagmap = {"shared": Prov.SHARED, "independent": Prov.INDEPENDENT,
              "nonzero": Prov.NONZERO, "none": Prov.NONE}
    for tag, prov in tagmap.items():
        for U, V in [(3, 7), (0, 1), (5, 0), (-2, 4)]:
            cases.append({"id": f"zeros.resolve_typed_{tag}_{U}_{V}", "op": "resolve_typed",
                          "args": [tag, U, V], "expect": resolve_typed_expect(prov, U, V)})
    cases.append({"id": "zeros.value_key_zero", "op": "value_key_zero", "args": [], "expect": 0})
    for src in ["intrinsic", "inherited_shared", "inherited_independent"]:
        cases.append({"id": f"zeros.typed_key_zero_{src}", "op": "typed_key_zero",
                      "args": [src], "expect": {"source": src, "value": 0}})
    for sh in ["inherited_shared", "inherited_independent", "intrinsic"]:
        for ind in ["inherited_shared", "inherited_independent", "intrinsic"]:
            cases.append({"id": f"zeros.typed_vs_value_{sh}_{ind}", "op": "typed_vs_value_key_conflates",
                          "args": [sh, ind], "expect": typed_vs_value_key_conflates(
                              ZeroSource[sh.upper()], ZeroSource[ind.upper()])})
    # signed zero modeled as (val, sign) -- exact, cross-language (like the Lean Sz)
    for val, sign in [(0, False), (0, True), (5, False), (-3, True)]:
        cases.append({"id": f"zeros.sz_value_key_{val}_{int(sign)}", "op": "sz_value_key",
                      "args": [val, sign], "expect": val})
        cases.append({"id": f"zeros.sz_typed_key_{val}_{int(sign)}", "op": "sz_typed_key",
                      "args": [val, sign], "expect": {"val": val, "sign": sign}})
    for v1, s1, v2, s2 in [(0, False, 0, True), (0, True, 0, False), (5, False, 5, False),
                           (0, False, 5, False), (0, True, 0, True)]:
        cases.append({"id": f"zeros.signed_zero_value_eq_{v1}_{int(s1)}_{v2}_{int(s2)}", "op": "signed_zero_value_eq",
                      "args": [v1, s1, v2, s2], "expect": v1 == v2})
        cases.append({"id": f"zeros.signed_zero_typed_distinct_{v1}_{int(s1)}_{v2}_{int(s2)}", "op": "signed_zero_typed_distinct",
                      "args": [v1, s1, v2, s2], "expect": (v1, s1) != (v2, s2)})
    for sign in [False, True]:
        cases.append({"id": f"zeros.recip_zero_sign_{int(sign)}", "op": "recip_zero_sign",
                      "args": [sign], "expect": -1 if sign else 1})
    for s1, s2 in [(False, True), (True, False), (False, False), (True, True)]:
        cases.append({"id": f"zeros.recip_zero_dist_{int(s1)}_{int(s2)}", "op": "recip_zero_distinguishes_signed",
                      "args": [s1, s2], "expect": s1 != s2})
    return cases


def nonclosure_cases():
    cases = [
        {"id": "nonclosure.four_states_demo", "op": "four_states_demo", "args": [],
         "expect": four_states_demo()},
        {"id": "nonclosure.min_norm_zero_fiber", "op": "min_norm_zero_fiber", "args": [],
         "expect": min_norm_zero_fiber()},
        {"id": "nonclosure.null_direction_invisible", "op": "null_direction_invisible", "args": [],
         "expect": null_direction_invisible()},
        classify_case("nonclosure.classify_determined", [1, 0, 0, 1], [2, 3], [0, 1]),
        classify_case("nonclosure.classify_bracket", [1, 1, 1, 1], [1, 1], [0, 1]),
        classify_case("nonclosure.classify_inconsistent", [1, 0, 0, 0], [1, 1], [0, 1]),
        classify_case("nonclosure.classify_unconstrained", [0, 0, 0, 0], [0, 0], [0, 1]),
        classify_case("nonclosure.classify_bracket_neg", [1, 2, 2, 4], [3, 6], [-1, 2]),
        classify_case("nonclosure.classify_determined_neg", [-1, 2, 3, -1], [0, 1], [0, 1]),
    ]
    return cases


def retention_cases():
    cases = []
    splits = [(Fraction(1, 2), Fraction(1, 2)), (Fraction(1, 4), Fraction(1, 2)),
              (Fraction(7, 1), Fraction(3, 1)), (Fraction(-7, 1), Fraction(3, 1)),
              (Fraction(0, 1), Fraction(5, 1)), (Fraction(1, 3), Fraction(1, 2)),
              (Fraction(5, 2), Fraction(2, 1))]
    for i, (v, d) in enumerate(splits):
        q, r, kf, kc, tie = anchor_split(v, d)
        cases.append({"id": f"retention.anchor_split_{i}", "op": "anchor_split",
                      "args": [v.numerator, v.denominator, d.numerator, d.denominator],
                      "expect": {"q": q, "r": frac(r), "kappa_floor": frac(kf),
                                 "kappa_ceil": frac(kc), "tie": tie}})
        cases.append({"id": f"retention.anchor_split_recombines_{i}", "op": "anchor_split_recombines",
                      "args": [v.numerator, v.denominator, d.numerator, d.denominator],
                      "expect": (q * d + r) == v})
    return cases


def retention_helper_cases():
    cases = []
    for T, seed, sigma in [(8, 1, 0.5), (8, 2, 0.3), (16, 7, 1.0)]:
        cases.append({"id": f"retention_float.build_increment_{T}_{seed}_{sigma}", "op": "build_increment",
                      "args": [T, seed, sigma], "expect": build_increment(T, seed, sigma), "tol": 1e-9})
    for x in [[1.0, 2.0, 3.0, 4.0], [0.5, -0.5, 0.5, -0.5], [3.0]]:
        cases.append({"id": f"retention_float.variance_{len(x)}", "op": "variance",
                      "args": [x], "expect": variance(x), "tol": 1e-9})
    for a, b in [([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]), ([0.0, 0.0], [3.0, 4.0]), ([1.5, 2.5], [1.0, 3.0])]:
        cases.append({"id": f"retention_float.rmse_{len(a)}", "op": "rmse",
                      "args": [a, b], "expect": rmse(a, b), "tol": 1e-9})
    for dx in [[1.0, 2.0, 3.0, 4.0], [0.1, 0.2, 0.15, 0.3]]:
        cases.append({"id": f"retention_float.first_diff_{len(dx)}", "op": "first_difference_noise_var",
                      "args": [dx], "expect": first_difference_noise_var(dx), "tol": 1e-9})
    for values, d in [([0.37, -1.2, 2.5], 0.25), ([1.0, 2.0, 3.0, 4.0], 1.0), ([-0.5, 0.5], 0.5)]:
        coll, full, rs = collapse_vs_anchor(values, d)
        cases.append({"id": f"retention_float.collapse_vs_anchor_{len(values)}", "op": "collapse_vs_anchor",
                      "args": [values, d],
                      "expect": {"coll": [float(c) for c in coll],
                                 "full": [float(f) for f in full],
                                 "rs": [float(r) for r in rs]}, "tol": 1e-9})
    for values, target, d in [([0.37, -1.2, 2.5], [0.0, 0.0, 0.0], 0.25),
                             ([1.0, 2.0, 3.0], [1.0, 2.0, 3.0], 1.0),
                             ([-0.5, 0.5], [0.0, 0.0], 0.5)]:
        delta, mse_c, mse_f = cost_of_discarding(values, target, d)
        cases.append({"id": f"retention_float.cost_of_discarding_{len(values)}", "op": "cost_of_discarding",
                      "args": [values, target, d],
                      "expect": {"delta": delta, "mse_c": mse_c, "mse_f": mse_f}, "tol": 1e-9})
    return cases


def retention_float_cases():
    values = [0.37, -1.2, 2.5, 0.0, -0.0, 3.14159, -7.5, 1.0]
    d = 0.25
    ci = collapse_identity_demo(values, d)
    cases = [{"id": "retention_float.collapse_identity_demo", "op": "collapse_identity_demo",
              "args": values + [d], "expect": ci, "tol": 1e-9}]
    sat = saturation_demo()
    cases.append({"id": "retention_float.saturation_demo", "op": "saturation_demo",
                  "args": [512, 7, 0.02, 0.02, 0.08, 0.5, 1.0], "expect": sat, "tol": 1e-9})
    return cases


def main():
    out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    bundles = {
        "anchor.json": anchor_cases(),
        "zeros.json": zeros_cases(),
        "nonclosure.json": nonclosure_cases(),
        "retention.json": retention_cases(),
        "retention_float.json": retention_float_cases() + retention_helper_cases(),
    }
    manifest = {"spec": "koppa-core-vector/1",
                "description": "Language-agnostic conformance vectors for the koppa core (Go/Rust/Ruby/...). "
                               "Rationals are {\"num\":int,\"den\":int}; floats appear only in retention_float.json with a per-case tol.",
                "cases": list(bundles.keys())}
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
        f.write("\n")
    total = 0
    for name, cases in bundles.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            json.dump(cases, f, indent=1, sort_keys=True, default=str)
            f.write("\n")
        total += len(cases)
        print(f"  {name}: {len(cases)} cases")
    print(f"total {total} cases -> {out_dir}")


if __name__ == "__main__":
    main()
