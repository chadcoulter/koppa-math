#!/usr/bin/env python3
"""Python runner: checks kappa_core (the Python core) against the shared
language-agnostic vectors in ../vectors (manifest.json + per-op case files).

This is the fourth reference runner alongside Go (go/cmd/vectorcheck), Ruby
(runner_ruby) and Rust (runner_rust): all four read the same vectors and must
pass. Exit 0 iff every case passes (exact rational, or within per-case tol).
"""
from __future__ import annotations

import json
import os
import sys
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from kappa_core.anchor import (
    div_anchor, division_identity, one_over_zero_dx, zero_over_zero_dx,
    division_identity_at_zero, one_over_zero_injective, kappa_distinguished,
    nonzero_kappa_is_not_collapsed, collapse_recombines_exact,
)
from kappa_core.zeros import (
    Prov, ZeroSource, resolve_typed, value_key_zero, typed_key_zero,
    signed_zero_value_eq, typed_vs_value_key_conflates,
)
from kappa_core.nonclosure import (
    classify_2x2, min_norm_zero_fiber, null_direction_invisible, four_states_demo,
)
from kappa_core.retention import (
    anchor_split, collapse_identity_demo, saturation_demo, build_increment,
    variance, rmse, first_difference_noise_var, collapse_vs_anchor,
    cost_of_discarding,
)

_SOURCE = {
    "intrinsic": ZeroSource.INTRINSIC,
    "inherited_shared": ZeroSource.INHERITED_SHARED,
    "inherited_independent": ZeroSource.INHERITED_INDEPENDENT,
}
_PROV = {"shared": Prov.SHARED, "independent": Prov.INDEPENDENT}


def rat(x) -> dict:
    """Fraction/int -> the vector rational literal {"num":int,"den":int}."""
    if isinstance(x, Fraction):
        return {"num": x.numerator, "den": x.denominator}
    if isinstance(x, bool):
        return {"num": int(x), "den": 1}
    if isinstance(x, int):
        return {"num": x, "den": 1}
    f = Fraction(x)
    return {"num": f.numerator, "den": f.denominator}


def tuples_to_lists(o):
    if isinstance(o, tuple):
        return [tuples_to_lists(i) for i in o]
    if isinstance(o, list):
        return [tuples_to_lists(i) for i in o]
    if isinstance(o, dict):
        return {k: tuples_to_lists(v) for k, v in o.items()}
    return o


def compare(got, want, tol):
    """Structural compare; rat literals exact, numerics within tol (relative)."""
    if (isinstance(want, dict) and set(want) == {"num", "den"}
            and isinstance(want["num"], int) and isinstance(want["den"], int)):
        if not (isinstance(got, dict) and set(got) == {"num", "den"}
                and isinstance(got["num"], int) and isinstance(got["den"], int)):
            return False
        return Fraction(got["num"], got["den"]) == Fraction(want["num"], want["den"])
    if isinstance(want, dict):
        return (isinstance(got, dict) and set(got) == set(want)
                and all(compare(got[k], want[k], tol) for k in want))
    if isinstance(want, list):
        return (isinstance(got, list) and len(got) == len(want)
                and all(compare(g, w, tol) for g, w in zip(got, want)))
    if isinstance(want, str):
        return isinstance(got, str) and got == want
    if isinstance(want, bool):
        return got is want
    if isinstance(want, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            return False
        if tol and tol > 0:
            return abs(float(got) - float(want)) <= tol * max(1.0, abs(float(want)))
        if isinstance(want, int) and isinstance(got, int):
            return got == want
        return Fraction(got) == Fraction(want)
    return False


def run_op(op, args):
    # ---- anchor ----
    if op == "div_anchor":
        q, r = div_anchor(args[0], args[1])
        return {"q": q, "r": r}
    if op == "division_identity":
        return division_identity(args[0], args[1])
    if op == "one_over_zero_dx":
        a = one_over_zero_dx(args[0], args[1])
        return {"q": a.q, "r": a.r, "kappa": a.kappa}
    if op == "zero_over_zero_dx":
        a = zero_over_zero_dx(args[0])
        return {"q": a.q, "r": a.r, "kappa": a.kappa}
    if op == "division_identity_at_zero":
        return division_identity_at_zero(args[0])
    if op == "one_over_zero_injective":
        return one_over_zero_injective(args[0], args[1], args[2])
    if op == "kappa_distinguished":
        return kappa_distinguished(args[0], args[1], args[2], args[3])
    if op == "nonzero_kappa_is_not_collapsed":
        return nonzero_kappa_is_not_collapsed(args[0], args[1], args[2])
    if op == "collapse_recombines_exact":
        return collapse_recombines_exact(args[0], args[1])
    # ---- zeros ----
    if op == "resolve_typed":
        tag, u, v = args
        res = resolve_typed(_PROV.get(tag, Prov.NONZERO), u, v)
        if res[0] == "indeterminate":
            return {"result": "indeterminate"}
        return {"result": res[0], "U": res[1], "V": res[2]}
    if op == "value_key_zero":
        return value_key_zero()
    if op == "typed_key_zero":
        src = typed_key_zero(_SOURCE[args[0]])
        return {"source": src[0].value, "value": src[1]}
    if op == "typed_vs_value_key_conflates":
        return typed_vs_value_key_conflates(_SOURCE[args[0]], _SOURCE[args[1]])
    if op == "sz_value_key":
        return args[0]                      # value-key view: the key is the value
    if op == "sz_typed_key":
        return {"val": args[0], "sign": args[1]}
    if op == "signed_zero_value_eq":
        return signed_zero_value_eq(args[0], args[2])   # value-keyed: ignore sign
    if op == "signed_zero_typed_distinct":
        return (args[0], args[1]) != (args[2], args[3])  # typed pair inequality
    if op == "recip_zero_sign":
        return -1 if args[0] else 1
    if op == "recip_zero_distinguishes_signed":
        return args[0] != args[1]
    # ---- nonclosure ----
    if op == "obs_sum":
        return args[0] + args[1]
    if op == "norm":
        return abs(args[0]) + abs(args[1])
    if op == "min_norm_zero_fiber":
        return tuples_to_lists(min_norm_zero_fiber())
    if op == "null_direction_invisible":
        return tuples_to_lists(null_direction_invisible())
    if op == "classify_2x2":
        return _classify(args[0:4], args[4:6], args[6:8])
    if op == "four_states_demo":
        return four_states_demo()
    # ---- retention exact ----
    if op == "anchor_split":
        v = Fraction(args[0], args[1])
        d = Fraction(args[2], args[3])
        q, r, kf, kc, tie = anchor_split(v, d)
        return {"q": q, "r": rat(r), "kappa_floor": rat(kf),
                "kappa_ceil": rat(kc), "tie": tie}
    if op == "anchor_split_recombines":
        v = Fraction(args[0], args[1])
        d = Fraction(args[2], args[3])
        q, r, _, _, _ = anchor_split(v, d)
        return q * d + r == v
    # ---- retention float (nested lists / flat demo args) ----
    if op == "build_increment":
        return build_increment(args[0], args[1], args[2])
    if op == "variance":
        return variance(args[0])
    if op == "rmse":
        return rmse(args[0], args[1])
    if op == "first_difference_noise_var":
        return first_difference_noise_var(args[0])
    if op == "collapse_vs_anchor":
        coll, full, rs = collapse_vs_anchor(args[0], args[1])
        return {"coll": [float(x) for x in coll],
                "full": [float(x) for x in full],
                "rs": [float(x) for x in rs]}
    if op == "cost_of_discarding":
        delta, mse_c, mse_f = cost_of_discarding(args[0], args[1], args[2])
        return {"delta": delta, "mse_c": mse_c, "mse_f": mse_f}
    if op == "collapse_identity_demo":
        return collapse_identity_demo(args[:-1], args[-1])   # flat: values..., d
    if op == "saturation_demo":
        t, seed, d = args[0], args[1], args[2]
        sigmas = args[3:]
        return saturation_demo(t, seed, sigmas, d)           # (T, seed, sigmas, d)
    raise ValueError(f"unknown op {op}")


def _classify(m, y, bounds):
    state, report = classify_2x2(m, y, bounds)
    if state.value == "determined":
        return {"state": "determined",
                "solution": [rat(report["solution"][0]), rat(report["solution"][1])]}
    if state.value == "inconsistent":
        return {"state": "inconsistent", "note": report["note"]}
    if state.value == "unconstrained":
        return {"state": "unconstrained", "note": report["note"]}
    return {  # bracket
        "state": "bracket",
        "null_direction": [int(v) for v in report["null_direction"]],
        "particular": [rat(report["particular"][0]), rat(report["particular"][1])],
        "free_parameter": report["free_parameter"],
        "bounds": [rat(report["bounds"][0]), rat(report["bounds"][1])],
        "bracket_x0": [rat(report["bracket_x0"][0]), rat(report["bracket_x0"][1])],
        "bracket_x1": [rat(report["bracket_x1"][0]), rat(report["bracket_x1"][1])],
    }


def main():
    vectors_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..", "vectors")
    with open(os.path.join(vectors_dir, "manifest.json")) as f:
        manifest = json.load(f)
    cases = []
    for rel in manifest["cases"]:
        with open(os.path.join(vectors_dir, rel)) as f:
            cases.extend(json.load(f))

    passed = failed = 0
    for tc in sorted(cases, key=lambda c: c["id"]):
        got = run_op(tc["op"], tc["args"])
        if compare(got, tc["expect"], tc.get("tol")):
            passed += 1
        else:
            failed += 1
            print(f"FAIL  {tc['id']}  (op={tc['op']} args={tc['args']!r})")
            print(f"  got:  {got!r}")
            print(f"  want: {tc['expect']!r}")

    print(f"\n{passed}/{len(cases)} Python vector cases pass")
    if failed:
        print("PYTHON VECTORCHECK FAILED")
        sys.exit(1)
    print("python vectorcheck exit 0")


if __name__ == "__main__":
    main()
