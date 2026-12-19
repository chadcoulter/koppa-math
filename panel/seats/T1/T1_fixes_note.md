# T1 SCT defect fixes

Fixed SCT: `T1_sct_fixed.py`, derived from the T1 prototype. The original
`T1_sct.py` is left unmodified as the documented prototype with its known holes.

## Fixes

- **P2** — report the GLOBAL nullity of the consistent set (assemble the full
  system), not the last component's. One-sided chains now report the true global
  dimension (16/17/17 for N=32, 40 for the N=64 demo) instead of 1.
- **P3** — enforce the rule on OBSERVED positions; inconsistent observations
  become UNDEF (perp) with the violating indices recorded (`inconsistent`).
  Harmonic (0,0,1,0,0) now reports undef/inconsistent instead of all-closed.
- **S3** — replaced the tautological `homogeneity_breaks_with_bracket = has_open2`
  with measured properties via `_s3_real`: additivity on closed scopes, exact
  joint homogeneity in (x,f), x-only affine-not-linear, nullity scale-invariance.
  `check_not_fourier` now asserts them.

## Regression tests

`T1_fixes_test.py` — 7 gates: P2/P3/S3 fixed, M2/M3 regressions, and a mutation
harness that re-introduces M2 (remove the d==0 skip) and M3 (substitution tests
`determined`) and asserts the checks catch them. M2's behavioral impact is masked
by the exact solver (per T2), so its regression is a guard-presence test plus a
zero-pivot behavioral case.

Run: `python3 T1_fixes_test.py` — writes `T1_fixes_result.json`, exits 0 iff all
7 gates pass. Re-runs are byte-identical.

## Provenance

The original `T1_sct.py` (with the known holes) is untouched; fixes live in
`T1_sct_fixed.py` so the prototype remains as evidence.