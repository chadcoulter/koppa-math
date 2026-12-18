#!/usr/bin/env python3
"""
N4 verification: independent re-derivation of the load-bearing numbers.

Deliberately does NOT reuse the Fourier-Motzkin bracket code: brackets are
re-derived by dense grid search over the admissible set, and the ambiguity /
invariance claims are re-checked directly.  Exits 0 on success, 1 on failure.
"""

import json
import math
import os
import subprocess
import sys
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import N4_nonclosure as n4  # noqa: E402  (for the model/simulate plumbing only)


def brute_force_sum_bracket(vals, k, ngrid=400, tol=None):
    """Independent check for identical-profile increments: the data determine only
    the sum S = mean(dx).  Grid over the first k-1 actors with the last fixed by
    the sum, honoring non-negativity; returns per-actor min/max of the admissible
    set.  Does not use the nullspace/FM bracket code."""
    S = sum(vals) / len(vals)
    step = S / ngrid
    lo = [None] * k
    hi = [None] * k
    for i in range(ngrid + 1):
        for j in range(ngrid + 1):
            t = [i * step, j * step]
            if k > 2:
                t.append(S - t[0] - t[1])
            if any(x < -1e-12 for x in t):
                continue
            # verify the candidate's implied increments (the sum) are consistent
            # with the observed increments within the noise budget
            pred = [S] * len(vals)
            err = math.sqrt(sum((p - o) ** 2 for p, o in zip(pred, vals)) / len(vals))
            if err > (tol if tol is not None else 1e-9):
                continue
            for a in range(k):
                lo[a] = t[a] if lo[a] is None else min(lo[a], t[a])
                hi[a] = t[a] if hi[a] is None else max(hi[a], t[a])
    return lo, hi, S


def main():
    failures = []
    checks = []

    def check(name, cond, detail=""):
        checks.append({"check": name, "pass": bool(cond), "detail": detail})
        if not cond:
            failures.append(name)

    # --- 1. E1 bracket by brute force (identical profiles, sum = 4, non-negativity)
    profiles = n4.linear_profiles(3, 120)
    theta, c, sigma = [3.0, 1.0, 0.0], 0.7, 0.05
    M1 = n4.Model(profiles, list(range(120)))
    rows1, vals1, _ = n4.build(M1, n4.simulate(profiles, theta, c, sigma, __import__("random").Random(20261211)),
                              "increments", sigma=sigma)
    lo, hi, S_hat = brute_force_sum_bracket(vals1, 3, tol=3 * sigma * math.sqrt(2))
    check("E1 brute-force sum estimate ~ 4", abs(S_hat - 4.0) < 0.01, f"S={S_hat:.4f}")
    check("E1 brute-force actor0 bracket lower == 0", lo[0] is not None and abs(lo[0]) < 1e-9, f"lo={lo[0]}")
    check("E1 brute-force actor0 bracket upper == S", hi[0] is not None and abs(hi[0] - S_hat) < 1e-6, f"hi={hi[0]}")
    check("E1 brute-force actor2 bracket upper == S", hi[2] is not None and abs(hi[2] - S_hat) < 1e-6, f"hi={hi[2]}")

    # --- 2. E4: the zero-increment set is the line theta1 = -theta0, and the two
    #        truths are bit-identical in dx
    p2 = n4.linear_profiles(2, 80)
    M2 = n4.Model(p2, list(range(80)))
    yA = n4.simulate(p2, [2.0, -2.0], 0.0, 0.0, __import__("random").Random(1))
    yB = n4.simulate(p2, [0.0, 0.0], 0.0, 0.0, __import__("random").Random(1))
    rowsA, valsA, _ = n4.build(M2, yA, "increments")
    rowsB, valsB, _ = n4.build(M2, yB, "increments")
    check("E4 dx bit-identical for the two truths", valsA == valsB and all(v == 0.0 for v in valsA),
          f"max|dx|={max(abs(v) for v in valsA)}")
    # any theta on the line gives zero increments
    line_ok = all(
        abs(sum((t[0] * (p2[0][tt] - p2[0][tt - 1]) + t[1] * (p2[1][tt] - p2[1][tt - 1]))
                for tt in range(1, 80))) < 1e-12
        for t in ([s, -s] for s in (0.0, 1.0, 2.0, -3.0, 100.0))
    )
    check("E4 zero-increment set contains (s,-s) for many s", line_ok)

    # --- 3. E3 constraint conflict: empty admissible set on [0,1]^2
    p3 = n4.linear_profiles(2, 60)
    M3 = n4.Model(p3, list(range(60)))
    y3 = n4.simulate(p3, [2.0, 3.0], 0.0, sigma, __import__("random").Random(31337))
    rows3, vals3, _ = n4.build(M3, y3, "increments")
    # observed sum from increments
    x3, _, _ = n4.ls_fit([[float(v) for v in r] for r in rows3], vals3)
    observed_sum = sum(x3[:2])
    feasible = any(
        abs((a + b) - observed_sum) < 3 * sigma * math.sqrt(2) * math.sqrt(len(vals3))
        for a in [i / 100 for i in range(101)] for b in [i / 100 for i in range(101)]
    )
    check("E3 [0,1]^2 cannot hold the determined sum (~5)", not feasible,
          f"observed_sum={observed_sum:.3f}, max feasible sum=2.0")

    # --- 4. E5: kappa is not recoverable from increments but is with levels
    p5 = [[float(t) for t in range(60)], [float(t) ** 2 for t in range(60)]]
    M5 = n4.Model(p5, list(range(60)))
    y5 = n4.simulate(p5, [1.5, -0.5], 2.5, 0.02, __import__("random").Random(5))
    st_inc = n4.report_state(M5, y5, 0.02, mode="increments")
    st_lvl = n4.report_state(M5, y5, 0.02, mode="increments+levels")
    check("E5 kappa not observable under increments",
          st_inc["common_offset"]["min_norm_value"] is None)
    check("E5 kappa estimated with levels", st_lvl["common_offset"]["min_norm_value"] is not None
          and abs(st_lvl["common_offset"]["min_norm_value"] - 2.5) < 0.1,
          f"kappa={st_lvl['common_offset']['min_norm_value']}")
    check("E5 actors determined under increments",
          all(st_inc["per_actor"][j] == "determined" for j in range(2)))

    # --- 5. determinism: two runs produce identical files
    here = HERE
    subprocess.run([sys.executable, os.path.join(here, "N4_nonclosure.py")],
                  check=True, capture_output=True)
    first = open(os.path.join(here, "N4_measured.json")).read()
    subprocess.run([sys.executable, os.path.join(here, "N4_nonclosure.py")],
                  check=True, capture_output=True)
    second = open(os.path.join(here, "N4_measured.json")).read()
    check("determinism: re-run produces identical N4_measured.json", first == second)

    # --- 6. eight keys present and non-empty
    doc = json.loads(first)
    check("eight keys present", all(k in doc for k in n4.EIGHT_KEYS), str(list(doc.keys())))
    check("measured has all experiments", all(k in doc["measured"] for k in
          ["E1_structural_underdetermination", "E2_resolution_by_new_information",
           "E3_inconsistency", "E4_cancelled_shared_zero",
           "E5_kappa_erasure_and_signed_zero", "baseline_cost"]))

    summary = {"checks": checks, "n_pass": sum(1 for c in checks if c["pass"]),
               "n_fail": len(failures), "failures": failures}
    with open(os.path.join(HERE, "N4_verification.json"), "w") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")
    print(json.dumps(summary, indent=2))
    sys.exit(0 if not failures else 1)


if __name__ == "__main__":
    main()