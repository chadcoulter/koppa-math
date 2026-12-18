# N5 — Integrated multi-actor worked prototype + adversarial edges

**Seat:** N5 (integration of N1–N4: noise elimination, remainder retention,
attribution, non-closure).
**Scope:** simulation/prototype only. No hardware, no throughput, no wall-time
claims. Deterministic, stdlib + numpy, exits 0, re-runs byte-identical.
**Artifacts:** `n5_prototype.py`, `N5_measured.json` (the 8 required keys).

**End user:** the multi-actor estimation/fusion engineer who fuses several
sensors or actuators that share a common signal and a common disturbance, needs
per-actor offsets and scale/leak properties, and must know when the data cannot
separate them.

---

## 1. What this is (capability-first)

One worked end-to-end scenario that combines the four operations into a single
estimator, each compared with a correct baseline:

1. **Noise elimination** by differencing against an ideal reference: the shared
   ambient term cancels exactly; only independent noise survives.
2. **Remainder retention** through an anchored representation `dx = q*L + r` with
   a signed nearest-anchor residual `kappa`: the quotient is the coarse grid
   count, the remainder is the sub-anchor information a collapse destroys, and
   `kappa` carries the sign/direction (including signed zero).
3. **Attribution** of the residual to typed actor provenance (actor offset,
   actor scale, shared-drift leak, independent noise, intrinsic vs inherited
   zero), so equal values or equal zeros from different actors are not conflated.
4. **Non-closure**: when the remainder underdetermines the split, report a
   bracket over the null-space family inside a prior box; when the data conflict
   with the prior, report `inconsistent`; never fabricate a point.

The scenario: three actors `A1..A3` observe one primary signal `S(t)` plus a
shared environmental drift `u(t)`; each has a constant offset `b_i` and a
relative scale error `g_i`; a fourth, non-actor influence is a per-sensor
coupling `d_i` to `u(t)`. A reference channel (actor 0) is ideal:
`b_0 = g_0 = d_0 = 0`.

```
raw_i(t) = S(t) + b_i + g_i*S(t) + d_i*u(t) + n_c(t) + e_i(t)
raw_0(t) = S(t) + n_c(t) + e_0(t)
```

`n_c` is shared ambient noise (identical in every channel); `e_i` are independent
per-actor noises. This is the "noise enters via dx" condition: the differential
is the measurement.

---

## 2. Exact formulas

**Differential / noise elimination**

```
dx_i(t) = raw_i(t) - raw_0(t)
        = b_i + g_i*S(t) + d_i*u(t) + (e_0(t) - e_i(t))
        = b_i + g_i*S(t) + d_i*u(t) + nu_i(t)
```

`n_c` cancels exactly. Surviving independent noise is `nu_i = e_0 - e_i` at
`sqrt(2)` amplification; a single-channel path keeps `n_c` and pays for it.

**Anchored (koppa-style) representation** — per sample, per channel:

```
dx = q*L + r          q = floor(dx / L)   integer quotient (anchor grid)
      r = dx - q*L    retained remainder, r in [0, L)
kappa = dx - round(dx / L)*L    signed nearest-anchor residual, |kappa| <= L/2
```

`L = 1.0` span. `q` is the coarse count; `r` is the sub-anchor remainder;
`kappa` carries the sign of the offset from the nearest anchor and preserves
`-0.0` vs `+0.0` (the sign bit of `r` is stored, not lost by `==`).

**Estimator** — per actor, OLS on the common design `X = [1, S, u]`:

```
min_p ||X p - dx_i||^2 ,  p = [b_i, g_i, d_i]
```

Solved through the 3x3 Gram eigendecomposition (Jacobi, stdlib) with a
pseudoinverse: identified eigenvalues inverted, null eigenvalues dropped
(min-norm solution). Standard errors come from `sigma^2 * pinv(X^T X)`.

**Non-closure (bracket / inconsistent)** — when `rank(X) < 3`, let `v` be the
null vector and `p0` the min-norm point. The solution family is
`p(alpha) = p0 + alpha*v`. With per-property prior boxes
`boxes = [b_range, g_range, d_range]`, the admissible `alpha` interval is the
intersection of the one-dimensional intervals each box induces:

```
alpha_lo = max_k ( (plo_k - p0_k)/v_k , (phi_k - p0_k)/v_k ) ordered
alpha_hi = min_k ( ... )
```

If no `alpha` satisfies all boxes → `inconsistent`. Otherwise the reported
bracket for property `k` is the family range over `[alpha_lo, alpha_hi]`, widened
by the estimation interval `p_k ± 2*SE_k`. For full rank, the bracket is the
`2*SE` interval; if the point lies outside a prior box, the status is
`inconsistent` (prior/data conflict) rather than a point.

**Unmodeled-influence check** — after the fit, correlate the residual with an
outside-basis regressor `w(t)`; if `|corr| > 3/sqrt(T)`, flag it and refuse a
confident point (bracket at the prior box). If `w` lies in the span of `X`, the
residual correlation is ~0 and no residual test can see it (C7).

**Attribution / provenance** — each residual carries a tag: `actor_offset`,
`actor_scale`, `shared_leak`, `independent` (the `e_0 - e_i` term), or a zero
tag `intrinsic_zero` / `inherited_shared_zero` / `positive_zero` /
`negative_zero`. Attribution keys on `(actor, zero_kind, sign)`, not on the
float value; a value-only key (`dict[r] = actor`) collapses equal values and
`+0.0`/`-0.0`.

---

## 3. Baselines (both correct; neither a hidden strawman)

- **B1 coarse-only collapse** — keeps only `q*L`, discards `r`. The analyst may
  still regress the integer counts, but the representation is quantized to step
  `L`. This is the naive collapse/fabricate baseline for the shipped coarse
  path. *Stated caveat: B1 discards the remainder by construction — that is the
  point of the comparison, and it is stated rather than hidden.*
- **B2 value-only careful point fit** — full-precision floats, OLS on `[1, S, u]`
  per actor, minimum-norm when rank deficient, no provenance and no non-closure.
  This is the fair "careful analyst" baseline: it has the same information as
  the koppa path in the full-precision case. It is **not** a strawman: it
  matches K whenever the design is identifiable.

---

## 4. Measured results

All numbers below are computed by `n5_prototype.py` and written to
`N5_measured.json` (rounded to 12 decimals). T = 240 samples, 3 actors,
`sigma_e = 0.004`, `sigma_c = 0.05`, `L = 1.0` span. Truth offsets
`(0.030, -0.050, 0.012)`, scales `(0.080, -0.120, 0.030)`, leaks
`(0.250, -0.150, 0.080)` in spans.

| condition | rank | K status | B1 max err | B2 max err | K point RMS (b / g / d) | K bracket coverage |
|---|---|---|---|---|---|---|
| C1 well-conditioned | 3 | point | 0.0851 | 0.000584 | 0.000201 / 0.000513 / 0.000584 | — |
| C2 `u == S` (collinear) | 2 | bracket | — | 0.0520 (6 fabrications) | — | 9/9 |
| C3 constant `S` | 2 | bracket | — | 0.0615 (5 fabrications) | — | 9/9 |
| C4 no shared leak | 3 | point | 0.0834 | 0.001434 | 0.000251 / 0.000652 / 0.001434 | — |
| C5 large offset (5.3 spans) | 3 | point | 0.0683 / 0.1262 / 0.0598 (off/scale/leak) | 0.000608 | 0.000210 / 0.000357 / 0.000608 | — |
| C6 unmodeled, mixed | 3 | bracket | — | 0.6549 (5 fabrications) | — | 9/9 |
| C7 unmodeled, in span | 3 | point | — | 0.8165 | 0.000371 / 0.8165 / 0.000725 | 6/9 (K's own 2SE) |
| C8 prior/data conflict | 3 | inconsistent | — | 0.000584 | — | — |

Key readings:

- **C1 (identifiable):** K matches B2 to within the noise floor; K point RMS
  `b 0.000201`, `g 0.000513`, `d 0.000584` vs B2 max error `0.000584`.
  K adds honesty, not accuracy, when the design is identifiable.
- **Noise elimination (C1):** single-channel residual RMS `0.044434` vs
  differential residual RMS `0.006140` — a `7.237x` reduction, consistent with
  cancelling `sigma_c = 0.05` and keeping `sqrt(2)*sigma_e`.
- **C2 / C3 (underdetermined):** B2 returns min-norm points that fabricate the
  non-identifiable split — e.g. C2 A1 `g = 0.1652` (truth `0.080`) and
  `d = 0.1652` (truth `0.250`); C3 A1 `b = 0.0535` (truth `0.030`) and
  `g = 0.0214` (truth `0.080`). K reports brackets that contain the truth 9/9:
  C2 A1 `g in [-0.1696, 0.3000]`, `d in [0.0304, 0.5000]`; C3 A1
  `b in [-0.0579, 0.1821]`, `g in [-0.3000, 0.3000]`.
- **C4 (naive accidental match):** with no shared leak (`d_i = 0`), K and B2
  agree (K RMS `b 0.000251`, `g 0.000652`, `d 0.001434`); there is no attribution
  work to do, so the integrated approach does not beat the careful baseline.
- **C5 (large offset vs anchor):** with offsets of 5+ spans, B1 resolves the
  offset (`0.0683` RMS) but its scale/leak errors stay at the anchor-grid floor
  (`0.1262` / `0.0598`); B2/K are at `0.0006`. The integrated advantage shrinks
  for the offset property — the coarse path is not useless for large offsets.
- **C6 (outside-basis influence):** B2 fabricates `g = 0.8819` (truth `0.080`)
  and `g = -0.7613` (truth `-0.120`) because the unmodeled influence is mostly
  in-span; K flags all three actors and brackets at the prior box, 9/9 covered.
- **C7 (in-span unmodeled — the limit):** with `w == S`, no residual signature
  exists; K does not flag and reports confident points that are wrong exactly
  like B2 (B2 max err `0.8165`, K max err `1.0004`). K's own 2SE intervals
  exclude truth for the 3 gain estimates (6/9 covered). This is the
  identifiability limit, not an implementation defect.
- **C8 (prior/data conflict):** full-rank data with a stale `b` prior of
  `±0.01` while the data say `b ≈ 0.03 / -0.05 / 0.012`; K reports
  `inconsistent` for all three actors and withholds a point, while B2 reports
  the data point (`0.000584` max error). Demonstrates the third non-closure
  status.

**Edges (synthetic, deterministic):**

| edge | value-only key | typed provenance | mechanism / status |
|---|---|---|---|
| E1 signed zero anchor | `dict` length 1 for `{0.0:'A1', -0.0:'A2'}` | length 2 | `-0.0` keeps `r_sign = -1`, `kappa = -0.0`, `zero_kind = negative_zero`; `0.0 == -0.0` is true, so a float key conflates them |
| E2 zero provenance | length 1 for three exact zeros | length 3 | one `intrinsic_zero` (A1) + one `inherited_shared_zero` realization across A2/A3; the typed key records the zero's provenance instead of counting three independent zeros |
| E3 identical residuals | length 2 for `[0.25, 0.25, -0.25]` | length 3 | A1/A2 share a residual value; the value key overwrites, the provenance key keeps both |
| E4 signed-zero division | stdlib raises `ZeroDivisionError` for both signs; numpy gives `-inf` for `1/-0.0` and `+inf` for `1/0.0` | sign-aware path checks the sign bit | the observable difference is the sign of the infinity; a value-only zero test cannot see it |

---

## 5. Adversarial attack: what the integrated approach does and does not do

**Where it adds value (measured):**

- It retains the sub-anchor remainder that B1 discards, so B1 is quantized to
  the anchor grid (C1: B1 max `0.0851` vs K `0.000584` RMS; C5: B1 scale/leak
  `0.1262`/`0.0598` where the offset is large).
- It reports a bracket, not a fabricated point, when the design is rank
  deficient (C2/C3: 9/9 truth coverage vs B2's 6/5 material fabrications).
- It refuses a confident point when an outside-basis influence is detectable
  (C6: flags all 3, 9/9 coverage) and when the data conflict with the prior
  (C8: `inconsistent`).
- It keeps typed zeros and equal residuals separate (E1–E3), which a value-only
  key conflates.

**Where it does not add value (measured, stated as limits):**

- C1/C4/C5: on identifiable designs K matches B2; the added value is honesty,
  not accuracy. A claim of "better estimates" would be falsified by these rows.
- C4: with no shared leak there is no attribution work; K and B2 coincide.
- C5: for offsets large relative to `L`, B1 resolves them; the remainder's
  advantage is specific to sub-anchor properties.
- C7: an unmodeled actor whose signature lies in the span of `X` is invisible to
  any residual test; K and B2 both fabricate. The prior box catches it only if
  the fitted value is implausible under the prior (C7 uses a wide `g` prior
  `±2.0` precisely to show this: K still reports a confident wrong point).

**Naive-baseline accidental matches (the falsifiable benchmark):**

- If the design is full rank and well-conditioned, K ≈ B2 (C1, C4) — the
  integrated approach does **not** beat the careful baseline on accuracy.
- If the property is large relative to the anchor, B1 also resolves it (C5
  offset) — the advantage is property-dependent.
- If there is no shared leak (C4) or a single actor, attribution is trivial and
  the approaches coincide.
- If an unmodeled actor is in span (C7), both fabricate; if its prior range is
  wide enough to include the biased estimate, K's prior check will not save it.

The claim is therefore scoped: **koppa's integrated representation adds
remainder retention on the coarse path and honest non-closure (bracket /
inconsistent) when the remainder underdetermines or conflicts with the prior;
it does not add accuracy when the design is identifiable, and it cannot
resolve an unmodeled actor that shares a signature with a modeled regressor.**

---

## 6. Edges by internal mechanism and status

- **Signed zero.** `anchor_split` computes `r = x - floor(x/L)*L`; for `x = -0.0`
  this yields `r = -0.0` and `kappa = -0.0` while `0.0 == -0.0` is true. A
  float-keyed store collapses them (E1: dict length 1); a key including the sign
  bit and zero kind keeps them (length 2). Division by the signed zero gives
  `-inf` vs `+inf` in IEEE-754/numpy (E4); stdlib raises for both. Status:
  demonstrated, deterministic.
- **Independent vs shared zeros.** A zero can be intrinsic to an actor's own
  path or inherited from a shared/cancelled reference. The typed key tags
  `intrinsic_zero` vs `inherited_shared_zero`; a value key sees three `0.0` and
  reports one entry (E2), losing the distinction between one intrinsic zero and
  a shared realization. Status: demonstrated.
- **Underdetermination.** Collinear `S`/`u` (C2) or constant `S` (C3) makes
  `rank(X) = 2`; the null vector trades `g` against `d` (or `b` against `g`).
  K's bracket is the null-space family intersected with the prior box, widened
  by `2*SE`; B2's min-norm point picks an arbitrary member and fabricates the
  split. Status: demonstrated, 9/9 truth coverage for K.
- **Fabrication by the isolation.** When the unmodeled influence is mostly in
  span, B2 attributes it to a gain and reports a confident wrong value (C6);
  when it is fully in span, even the residual test is blind and K reports the
  same confident wrong value (C7). Status: demonstrated; C7 is the limit.
- **Prior/data conflict.** A full-rank point outside the prior box is
  `inconsistent` with no bracket (C8), rather than a point chosen from either
  source. Status: demonstrated.
- **Naive accidental match.** Identifiable designs (C1), no leak (C4), and
  large offsets (C5) are cases where B1 or B2 already matches or beats the
  integrated path for that property; these are reported as matches, not failures
  of the implementation.

---

## 7. Falsifiable benchmark

The integrated approach **fails its claim** if, inside its stated conditions:

1. a full-rank identifiable case shows K point error materially worse than B2
   beyond the noise floor (C1/C4/C5 show the opposite: K ≈ B2);
2. a bracket excludes the truth in a case the design identifies (C2/C3 show 9/9
   coverage; an exclusion would falsify the bracket construction);
3. B1 matches K on a sub-anchor property where the remainder is the only
   carrier (C1/C5 show B1 at the anchor-grid floor, so this would falsify the
   retention claim);
4. an outside-basis unmodeled actor goes unflagged (C6 shows flags; a miss would
   falsify the residual test).

The known boundary (not a defect): an unmodeled actor in the span of `X` (C7)
is undetectable by any residual test, and K fabricates there just as B2 does;
with a wide prior, K's prior check also passes. Any claim of universal
isolation would be falsified by C7.

---

## 8. SPECULATIVE / future instrument

**SPECULATIVE (prototype-level, simulation only):** the integrated
provenance-carrying estimator above is a constructed demonstration, not a
validated production method. The bracket widths depend on the prior boxes and
on the `2*SE` choice; the unmodeled threshold `3/sqrt(T)` is a convention, not a
derived guarantee; and the scenario uses one common `S`, one `u`, and three
actors. Real multi-actor fusion may have time-varying topology, correlated
noise, and properties that are not linear in `S`/`u`.

**Future instrument (not built here):** a fusion service whose telemetry
contract carries the anchored triple `(q, r, kappa)` plus a typed provenance
header per sample, so the receiver can retain the remainder instead of collapsing
to a count, attach per-actor stamps, and emit `bracket` / `inconsistent`
messages with the null-space family and prior box rather than a bare point. The
instrument would need a residual monitor for outside-basis influences and an
explicit prior/version registry for the boxes; its value would be judged by the
same falsifiable benchmarks above on real data, not by this simulation.

---

## 9. Artifacts, demo path, determinism

- `n5_prototype.py` — stdlib (+ optional numpy for the signed-zero division
  edge) prototype; exits 0; deterministic (own SplitMix64 + Box-Muller, no
  global RNG, no timestamps, sorted JSON keys, fixed precision).
- `N5_measured.json` — the 8 keys: `application`, `end_user`, `use_cases`,
  `baseline`, `measured`, `demo_path`, `bottom_line`, `falsifier`; the
  `measured` object holds the scenario, 8 conditions, 4 edges, and the summary.

Run:

```
python3 n5_prototype.py                 # writes N5_measured.json next to the script
python3 n5_prototype.py --out other.json # redirect output
```

Verified: exit 0; two consecutive runs produce identical SHA-256
(`418db3dd7cd8f63ac805e1b6b53849b26c34779d018b4ee6706ce109337d62ff` for the
current build); `--out` produces a byte-identical file. Re-run any load-bearing
number with the script; the JSON is regenerated, not hand-edited.

---

## 10. Bottom line

The integrated prototype demonstrates, in one simulated scenario, that retaining
the anchored remainder plus typed provenance lets a multi-actor estimator (a)
eliminate shared noise by differencing, (b) resolve sub-anchor properties that
a coarse collapse quantizes away, (c) attribute residuals to the right actor
kind instead of conflating equal values or zeros, and (d) report a bracket or
`inconsistent` instead of fabricating a point when the remainder
underdetermines or conflicts with the prior. It does **not** beat a careful
value-only point fit on accuracy when the design is identifiable (it matches it),
and it cannot resolve an unmodeled actor whose signature lies in the model span
(C7) — that is the stated boundary and the primary falsifier.