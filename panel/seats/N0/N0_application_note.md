# N0 — N-panel first experiment (retention-by-default estimator + typed attribution + honest open reporting)

**Seat:** N0 — synthesis of N1–N5, the N-panel's first experiment.
**Scope:** simulation/prototype only. No hardware, no throughput, no wall-time claims. Deterministic (fixed seeds, own SplitMix64 + Box-Muller, sorted JSON keys, fixed precision), exits 0, re-runs byte-identical. `python3 n0_first_experiment.py --verify` runs the load-bearing claims (10/10) and exits nonzero on failure.

**Artifacts:** `n0_first_experiment.py`, `N0_first_experiment.json` (the 8 required keys).

**Core use (imported, not re-derived):** the anchored triple, retention/collapse erasure, typed zero provenance, and non-closure / min-norm erasure all come from `kappa_core` (`retention`, `zeros`, `nonclosure`). The N5 estimation model (scenario, OLS, rank-aware bracket, B1/B2) is the model this is built on; the experiment's own anchor/provenance/non-closure measurements use kappa_core instead of re-deriving them.

---

## 1. What this is

A retention-by-default estimator that keeps the anchored `(q, r, kappa)` triple of every differential measurement (`dx = q*L + r`, `r` in `[0, L)`, `kappa` the signed nearest-anchor residual), attributes residuals/zeros by **typed provenance** (actor kind, zero source, sign — not float value), and reports **honest open output**: a bracket that covers the truth when the design is rank-deficient, `inconsistent` (withholding the point) on prior/data conflict, a refusal of a confident point when a detectable outside-basis influence exists, and — the falsifier — an **explicit disclosure** that an in-span unmodeled actor is invisible to any residual test rather than a claim of universal isolation.

It is built on N1–N5 and run on the N5 **C1 / C2 / C6 / C8** conditions plus a deliberate **C7** in-span unmodeled actor (`w == S`), against **B1 collapsed-scalar** (`q*L` only, discards `r`) and **B2 min-norm value-only point** baselines, measuring **erased and attributed quantities (not wall-time)**.

## 2. Exact formulas

- **Anchor / retention:** `dx = q*L + r`, `r in [0,L)`, `kappa = dx - round(dx/L)*L` (`|kappa| <= L/2`, signed). Collapse to `q*L` (B1) discards `r`; `collapse_error == RMS r` and `cost_of_discarding = MSE(q*L) - MSE(q*L+r) = mean(r^2)`; `q*L + r` reconstructs exactly. (`kappa_core.retention.anchor_split` / `collapse_vs_anchor` / `cost_of_discarding`.)
- **Min-norm erasure (C7 / N4-E4 limit):** `obs(2,-2) = obs(0,0) = 0`; min-norm returns `(0,0)`, erasing the true null `(2,-2)`. Invisible to any residual/min-norm test. (`kappa_core.nonclosure.min_norm_zero_fiber`.)
- **Typed provenance:** a zero/residual is keyed by `(actor, zero_kind, sign)`; `intrinsic_zero` vs `inherited_shared_zero`, and `+0.0` vs `-0.0` (sign bit), stay distinct where a value key collapses them. Shared zeros cancel (`resolve_typed(SHARED,U,V) -> (ratio,U,V)`); independent zeros are indeterminate (`(indeterminate,)`). (`kappa_core.zeros`.)
- **Non-closure / open reporting:** `rank < 3` -> null-space family `p(alpha) = p0 + alpha*v` bracketed within the prior box (or `inconsistent` if no box member fits); a full-rank point outside the prior box -> `inconsistent`; `corr(residual, w) > 3/sqrt(T)` with `w` outside the basis -> flag and refuse a confident point; `w` in the span (C7) -> undetectable, disclosed. (`kappa_core.nonclosure.classify_2x2` for the 2x2 states; the 3-actor bracket is the N5 model.)

## 3. Measured results (T=240, 3 actors, `sigma_e=0.004`, `sigma_c=0.05`, `L=1.0`)

| condition | K status | K flags | coverage | B2 fabrications | erased / attributed highlights |
|---|---|---|---|---|---|
| C1 identifiable | point ×3 | — | 9/9 (point) | 0 | B1 erasure: RMS r ≈ 0.43 (per actor), `collapse_error == RMS r`; K ≈ B2 (Kmax 0.00089 vs B2max 0.00058) — koppa adds honesty, not accuracy, when identifiable |
| C2 collinear `u==S` | bracket ×3 | — | 9/9 | 6 | K brackets the g/d split; B2 min-norm fabricates it; min-norm erases the true null (2,-2)->(0,0) |
| C6 outside-basis influence | bracket ×3 | all True | 9/9 | 5 | K flags all 3 and brackets; B2 stays confident and misattributes the influence to gain |
| C8 prior/data conflict | inconsistent ×3 | — | n/a (withholds) | 0 | K reports `inconsistent`, `K_point_n=0`; B2 reports the data point |
| C7 in-span (`w==S`) | point ×3 | **none** (not flagged) | 6/9 | 0 | **Falsifier:** K does not flag and reports confident wrong points exactly as B2 does; both misattribute the gain (K gain err = B2 gain err = 1.00035); the open reporting discloses the in-span limit |

Erasure is measured per actor (`remainder_rms_r`, `collapse_cost_mean_r2`, `collapse_error_equals_remainder_rms`, `anchored_reconstructs_exactly`) via kappa_core; attribution via typed-vs-value key lengths and per-actor kind (B2 has no provenance); open reporting via statuses, bracket coverage, inconsistency detection, unmodeled flags, and the explicit C7 disclosure.

## 4. Edges

- **E1 signed zero:** `+0.0`/`-0.0` anchor with distinct sign; value key length 1, provenance key length 2; `signed_zero_typed_distinct` True.
- **E2 zero provenance:** one intrinsic + one inherited-shared realization; value key length 1, typed key length 3; `resolve_typed` shared→ratio, independent→indeterminate.
- **E3 identical residual:** value key collapses A1/A2 (len 2), provenance keeps all (len 3).
- **E4 signed-zero division:** stdlib raises for both signs; IEEE-754/numpy gives ±inf (the sign is the observable).
- **E5 core non-closure four states:** determined / bracket / inconsistent / unconstrained via `kappa_core.nonclosure.classify_2x2`; min-norm erasure True; null direction observation-indistinguishable True.

## 5. Falsifiable benchmark

The experiment fails its claim if, inside its stated conditions: (a) C1 shows K materially worse than B2 beyond the noise (it matches); (b) a bracket excludes the truth in an identified case; (c) B1 matches K on a sub-anchor property where the remainder is the carrier; (d) a detectable outside-basis actor (C6) goes unflagged; or (e) **C7 is not disclosed as undetectable** — e.g. claiming universal isolation, or failing to report that K and B2 both fabricate the gain in C7. `--verify` checks (a)–(e) plus the core identities (10/10).

**Known limit (not a defect):** an unmodeled actor in the span of `X` (C7) is undetectable by any residual test; K and B2 both fabricate the gain there. Any claim of universal isolation is falsified by C7.

## 6. Bottom line

The retention-by-default estimator keeps `(q,r,kappa)`, measures what B1's collapse erases (the remainder `r`, with `collapse_error == RMS r`), attributes by typed provenance instead of letting a value key conflate equal values/zeros, and reports honest open output — truth-covering brackets (C2), flags + brackets on detectable outside-basis influence (C6), `inconsistent`/withhold on prior conflict (C8), and an explicit in-span disclosure (C7). It does not beat B2 on accuracy when identifiable (C1) and cannot resolve an in-span actor (C7). The added value is remainder retention on the coarse path, typed attribution, and honest non-closure **with disclosure of the limit** — not a better point estimate.

## 7. Determinism / demo path

```
python3 n0_first_experiment.py              # writes N0_first_experiment.json, exits 0
python3 n0_first_experiment.py --verify      # 10/10 claims, exits nonzero on failure
python3 n0_first_experiment.py --out x.json  # redirect
```
Verified: exit 0; two consecutive runs byte-identical (sha256 match); `--verify` 10/10. The JSON is regenerated, not hand-edited.
