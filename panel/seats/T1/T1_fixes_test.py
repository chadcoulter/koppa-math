"""Regression tests + mutation harness for the T1 SCT defect fixes.

Fixes in T1_sct_fixed.py (T1_sct.py left unmodified as the original prototype):
  P2  report the GLOBAL nullity of the consistent set, not the last component's
  P3  enforce the rule on OBSERVED positions; inconsistent observations -> UNDEF
  S3  replace the tautological homogeneity_breaks_with_bracket = has_open2 with
      measured additivity / joint-homogeneity / x-only-affine-not-linear /
      nullity-scale-invariance
M2  d==0 skip in phase 1 (code guard present; behavioral impact is masked by the
      exact solver per T2, so the regression is a guard-presence test + a
      zero-pivot behavioral case)
M3  substitution pass tests `values` (not `determined`); regression is the
      backward-causal gap, which crashes the mutant with KeyError 9

Each fix has a regression check; M2/M3 additionally have a mutation harness that
re-introduces the bug and asserts the check catches it.
"""
import importlib.util
import json
import os
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIXED_PATH = os.path.join(HERE, "T1_sct_fixed.py")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load_src(src, name):
    path = os.path.join(tempfile.mkdtemp(), name + ".py")
    with open(path, "w") as fh:
        fh.write(src)
    return load(path, name)


m = load(FIXED_PATH, "t1_fixed")
SRC = open(FIXED_PATH).read()


def _closed_vals(rec):
    d = {}
    for s in rec["scopes"]:
        if s["kind"] == "CLOSED":
            for k, v in enumerate(s["values"]):
                d[s["start"] + k] = v
    return d


# ---- P2: global nullity, not last-component ---------------------------------
def check_p2(mm):
    from fractions import Fraction
    cases = [
        ("causal f<16 N32", 32, {i: Fraction(1, (i + 3)) for i in range(16)},
         mm.causal_rule(Fraction(1, 2), f_known=lambda i: i < 16,
                        f_value=lambda i: Fraction(1, (i + 3)))),
        ("harmonic f<16 N32", 32, {i: Fraction(1, (i + 3)) for i in range(16)},
         mm.Rule({-1: Fraction(1), 0: Fraction(2), 1: Fraction(1)},
                 f_known=lambda i: i < 16, f_value=lambda i: Fraction(1, (i + 3)))),
        ("backward causal f<16 N32", 32, {i: Fraction(1, (i + 3)) for i in range(16)},
         mm.Rule({1: Fraction(1, 2), 0: Fraction(1)},
                 f_known=lambda i: i < 16, f_value=lambda i: Fraction(1, (i + 3)))),
    ]
    rows = []
    ok = True
    for name, N, obs, rule in cases:
        true = mm.global_nullity(N, obs, rule)
        rec, _, _ = mm.sct(N, obs, rule)
        last = rec["scopes"][-1]["nullity"] if rec["scopes"] else None
        good = (last == true == rec.get("global_nullity"))
        ok = ok and good
        rows.append((name, true, last, rec.get("global_nullity"), good))
    # N=64 demo
    N64, obs64 = 64, {i: Fraction(1, (i + 3)) for i in range(24)}
    rule64 = mm.causal_rule(Fraction(1, 2), f_known=lambda i: i < 24,
                            f_value=lambda i: Fraction(1, (i + 3)))
    true64 = mm.global_nullity(N64, obs64, rule64)
    rec64, _, _ = mm.sct(N64, obs64, rule64)
    last64 = rec64["scopes"][-1]["nullity"] if rec64["scopes"] else None
    good64 = (last64 == true64 == rec64.get("global_nullity"))
    ok = ok and good64
    rows.append(("N64 demo", true64, last64, rec64.get("global_nullity"), good64))
    return ok, rows


# ---- P3: inconsistency on observed positions --------------------------------
def check_p3(mm):
    from fractions import Fraction
    N = 5
    obs = {0: Fraction(0), 1: Fraction(0), 2: Fraction(1), 3: Fraction(0), 4: Fraction(0)}
    rule = mm.harmonic_rule()
    rec, _, _ = mm.sct(N, obs, rule)
    bad = mm.observed_consistency(N, obs, rule)
    ok = (len(bad) > 0 and len(rec["undef"]) > 0
          and not (set(rec["closed"]) == set(range(N))))
    return ok, dict(bad=bad, undef=rec["undef"], inconsistent=rec.get("inconsistent"),
                    all_closed=set(rec["closed"]) == set(range(N)))


# ---- M3 regression: backward-causal gap resolves (mutant KeyError 9) ---------
def check_m3(mm):
    from fractions import Fraction
    N = 24
    rule = mm.Rule({1: Fraction(1, 2), 0: Fraction(1)},
                   f_known=lambda i: True, f_value=lambda i: Fraction(1, (i + 3)))
    x = [Fraction(0)] * N
    x[N - 1] = Fraction(1, 7)
    for i in range(N - 2, -1, -1):
        x[i] = Fraction(1, 2) * x[i + 1] + Fraction(1, (i + 3))
    gap = list(range(8, 15))
    obs = {i: x[i] for i in range(N) if i not in gap}
    try:
        rec, _, _ = mm.sct(N, obs, rule)
    except Exception as e:  # noqa: BLE001
        return False, f"EXC {type(e).__name__}: {e}"
    got = mm.values_of(rec)
    ok = (all(got.get(i) == x[i] for i in range(N) if i in rec["closed"])
          and len(rec["closed"]) == N
          and all(i in rec["closed"] for i in gap))
    return ok, f"closed={len(rec['closed'])}/24 gap_closed={all(i in rec['closed'] for i in gap)}"


# ---- M2 regression: d==0 skip guard present + zero-pivot behavioral ----------
M2_SKIP_ANCHOR = ("                for d, c in rule.coeffs.items():\n"
                  "                    if d == 0 or c == 0:\n"
                  "                        continue  # the pivot is what we are solving for\n"
                  "                    j = i + d")


def check_m2(mm, src):
    from fractions import Fraction
    present = M2_SKIP_ANCHOR in src
    # behavioral: a zero-pivot rule must mark non-observed positions UNDEF, not crash
    N = 8
    obs = {0: Fraction(1), 7: Fraction(-1)}
    r_zero = mm.Rule({-1: Fraction(1), 0: Fraction(0), 1: Fraction(1)})
    rec, _, _ = mm.sct(N, obs, r_zero)
    beh = all(i in rec["undef"] for i in range(N) if i not in obs)
    return (present and beh), dict(skip_present=present, zero_pivot_undef=beh)


# ---- S3 real gate (not tautological) ---------------------------------------
def check_s3(mm, src):
    ok_gate, det = mm.check_not_fourier()
    demo = mm.demo_not_fourier()
    real = all(demo.get(k) for k in ("rule_dependent", "additivity_on_closed_scopes",
                                    "joint_scaling_exact",
                                    "x_only_scaling_affine_not_linear",
                                    "nullity_scale_invariant"))
    # the old tautological dict key must be gone from the code (comment allowed)
    tautological_code = '"homogeneity_breaks_with_bracket": has_open2' in src
    ok = ok_gate and real and not tautological_code
    return ok, dict(gate=ok_gate, real=real, tautological_code_removed=not tautological_code,
                    demo={k: demo.get(k) for k in
                          ("rule_dependent", "additivity_on_closed_scopes",
                           "joint_scaling_exact", "x_only_scaling_affine_not_linear",
                           "nullity_scale_invariant")})


# ---- mutation harness: re-introduce M2/M3 and assert the checks catch it ----
M2_OLD = ("                for d, c in rule.coeffs.items():\n"
          "                    if d == 0 or c == 0:\n"
          "                        continue  # the pivot is what we are solving for\n"
          "                    j = i + d")
M2_NEW = ("                for d, c in rule.coeffs.items():\n"
          "                    if c == 0:\n"
          "                        continue\n"
          "                    j = i + d")
M3_OLD = ("            if all(((i + d) in values or rule.coeffs[d] == 0)\n"
          "                   for d in rule.coeffs if d != 0):")
M3_NEW = ("            if all(((i + d) in determined or rule.coeffs[d] == 0)\n"
          "                   for d in rule.coeffs if d != 0):")


def mutate(src, old, new):
    assert old in src, "mutation anchor not found"
    return src.replace(old, new, 1)


def mutation_m2_catches():
    mut_src = mutate(SRC, M2_OLD, M2_NEW)
    mut = load_src(mut_src, "m2_mutant")
    orig_ok, _ = check_m2(m, SRC)
    mut_ok, _ = check_m2(mut, mut_src)
    return (orig_ok is True) and (mut_ok is False), dict(original_passes=orig_ok, mutant_caught=mut_ok is False)


def mutation_m3_catches():
    mut_src = mutate(SRC, M3_OLD, M3_NEW)
    mut = load_src(mut_src, "m3_mutant")
    orig_ok, _ = check_m3(m)
    try:
        mut_ok, _ = check_m3(mut)
    except Exception as e:  # noqa: BLE001
        mut_ok, _ = False, f"EXC {type(e).__name__}: {e}"
    return (orig_ok is True) and (mut_ok is False), dict(original_passes=orig_ok, mutant_caught=mut_ok is False)


def main():
    results = {}
    results["P2_global_nullity"], rows = check_p2(m)
    results["P2_rows"] = [list(r) for r in rows]
    results["P3_observed_inconsistency"], results["P3_detail"] = check_p3(m)
    results["M2_regression"], results["M2_detail"] = check_m2(m, SRC)
    results["M3_regression"], results["M3_detail"] = check_m3(m)
    results["S3_real_gate"], results["S3_detail"] = check_s3(m, SRC)
    results["M2_mutation_caught"], results["M2_mut_detail"] = mutation_m2_catches()
    results["M3_mutation_caught"], results["M3_mut_detail"] = mutation_m3_catches()

    ok = all(results[k] for k in (
        "P2_global_nullity", "P3_observed_inconsistency", "M2_regression",
        "M3_regression", "S3_real_gate", "M2_mutation_caught", "M3_mutation_caught"))
    out = {"all_pass": ok, "checks": results}
    out_path = os.path.join(HERE, "T1_fixes_result.json")
    with open(out_path, "w") as fh:
        json.dump(out, fh, indent=2, sort_keys=True)
        fh.write("\n")
    for k in ("P2_global_nullity", "P3_observed_inconsistency", "M2_regression",
              "M3_regression", "S3_real_gate", "M2_mutation_caught", "M3_mutation_caught"):
        print(("ok   " if results[k] else "FAIL ") + k)
    gates = ["P2_global_nullity", "P3_observed_inconsistency", "M2_regression",
             "M3_regression", "S3_real_gate", "M2_mutation_caught", "M3_mutation_caught"]
    npass = sum(1 for k in gates if results[k])
    print(f"\n{npass}/{len(gates)} gates pass")
    print("wrote", out_path)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
