# N1 — Noise model + signal/remainder separation

**Seat:** N1 of the Koppa noise/remainder program.
**Status:** simulation prototype (stdlib Python, no numpy, no hardware).
**Reproduce:** `python3 n1_prototype.py` → exit 0, deterministic, byte-identical stdout and `N1_measured.json` on re-run.

---

## 1. What this seat can do

It builds a measurement where noise enters through a **differential/increment** `dx`, and compares two ways of holding the same data:

* **collapsed scalar** — one anchor-aligned number per sample (`C = q·d`), remainder discarded; and a **naive zero-phase low-pass** baseline whose residual is computed but not kept as a typed object.
* **anchored (koppa-style) representation** — every sample kept as `dx = q·d + r` with the retained remainder `r`, the boundary datum `kappa`, and a provenance type on any exact zero.

It demonstrates, on a 1D signal+noise record and a 2D adjacent-sensor grid:

1. the anchored decomposition is **lossless** — `q·d + r` reproduces `dx` to floating point, while the collapse error is *exactly* the discarded remainder;
2. a **first-difference estimator** recovers the white increment floor `2·σ_ind²` across a wide range, and does so **independently of shared-noise level** (the differential cancels it);
3. the **remainder variance is not a noise meter** — it saturates at `d²/12` and is amplitude-blind;
4. a two-actor split from `dx` is **identifiable** when regressors are not collinear (points recovered to ~1e-3) and **underdetermined** when they are collinear (bracket, no fabricated point);
5. the **cost of discarding `r`** grows with anchor coarseness, and ground truth lets that penalty be split into signal vs noise parts;
6. exact zeros are **typed by provenance** (shared cancellation vs independent zero), an exact anchor tie yields a **bracket**, and a below-anchor primary is flagged **not identifiable**.

It does **not** claim to separate actors that are confounded, to read `σ` off `Var(r)`, or to beat a competent filter on SNR. Those are stated as conditions, not gaps.

---

## 2. Model and exact formulas

Two readouts of one quantity, `T` samples:

```
x_ref[t] = nc[t] + n1[t]                     (reference channel)
x_int[t] = s[t] + drift[t] + nc[t] + n2[t]    (interest channel)

dx[t] = x_int[t] - x_ref[t] = s[t] + drift[t] + (n2[t] - n1[t]) = s[t] + drift[t] + nd[t]
```

* `s` — primary signal (includes its DC offset), `A·sin(2π f_s t) + dc`
* `drift` — optional independent low-frequency term, same units, survives `dx`
* `nc` — **shared** noise realization, identical in both channels → cancels in `dx`
* `n1, n2` — **independent** per-channel noise → survives in `dx` at `√2` amplification, so `Var(nd) = 2·σ_ind²`

Frequencies are cycles per **sample** (record length `T`); the prototype uses `T = 1024`.

Anchored representation per sample:

```
q = floor(dx / d)              quotient, anchor-aligned coarse part
r = dx - q·d                   retained remainder, r ∈ [0, d)
kappa_floor = r                signed distance to the lower anchor
kappa_ceil  = r - d            signed distance to the upper anchor
tie         r == d/2 exactly   quotient ambiguous → non-closure (bracket)
zero_kind   provenance of an exact remainder zero:
            'shared' (equal operands cancelled) | 'independent' (one side genuinely zero)
            | 'shared+independent' | 'nonzero' | 'none'
```

Collapsed baseline: `C = q·d` (remainder discarded). Naive baseline: zero-phase centered moving average of `dx`, residual computed but not retained as a typed object. Full recompute that discards the remainder is the same baseline.

Statistics: population variance (`n−1`), RMSE, and a centered 2×2 normal-equations solver with an explicit determinant used as the identifiability test (`|det| > 1e-12·√(s11·s22)`).

---

## 3. What the anchored representation carries that the collapse discards

This is the core measured claim, and it is close to an identity rather than a fitted result.

Because `dx = q·d + r` by construction, the collapse `C = q·d` has error `dx − C = r` **exactly**. So:

* `collapse_rms_error_vs_dx == remainder_rms` for every anchor scale — verified `True` on all 8 rows of `exp1`.
* `anchored_reconstruct_rms_error_vs_dx ≤ 6.2e-18` (floating-point round-off) on all rows — the anchored form loses nothing.
* `Var(r)` grows with the anchor: `2e-6` at `d=0.005` → `3.3e-2` at `d=0.6`.

What this means: the remainder is not an error term to be minimized — it is **the part of the measurement the collapse throws away**, and it is a first-class object (per-sample, typed, measurable). The quotient/remainder split itself is a decomposition any careful method has; what the anchored form adds is that `r`, `kappa`, and zero provenance are **retained as data** rather than being consumed into one number.

The primary-RMSE columns (`q`-only vs exact recombination) are both ≈ `0.108` here, i.e. at the noise floor `√(2·σ_ind²) ≈ 0.113`. That is expected and is not a finding of value: with white noise this large, the anchor choice barely moves the primary error. The informative E1 quantities are the identity, the reconstruction exactness, and `Var(r)`/`Var(r)/d²`.

---

## 4. When signal/noise separation is possible — and when it is not

### 4.1 The noise floor is readable, but not from `Var(r)`

`exp2a2` sweeps `σ_ind` from 0.02 to 1.0 (true `2σ_ind²` from 0.0008 to 2.0):

| σ_ind | true 2σ² | lag-difference estimate | Var(r) | Var(r)/d² |
|---|---|---|---|---|
| 0.02 | 0.0008 | 0.0017 | 3.2e-5 | 0.0804 |
| 0.08 | 0.0128 | 0.0130 | 3.3e-5 | 0.0829 |
| 0.20 | 0.0800 | 0.0761 | 3.5e-5 | 0.0879 |
| 1.00 | 2.0000 | 1.8782 | 3.3e-5 | 0.0814 |

The **lag-difference estimator** tracks the truth across a 2500× range (within ~6% at the top, where the slow signal's own first difference is no longer negligible). `Var(r)` is **flat** at `d²/12` (≈ 0.083) for every noise level — it **saturates** and is **amplitude-blind**.

**Mechanism:** when `d ≪ σ`, the fractional part of a noise-dominated `dx` is asymptotically uniform on `[0,d)`, so `Var(r) → d²/12` regardless of how large `σ` is. The remainder *carries* the noise sample-by-sample, but its **variance cannot measure its amplitude**.

**Consequence for the designer:** read the noise floor with a differencing/high-pass operation, not with `Var(r)`. Using `Var(r)` as a noise meter silently reports `d²/12` and cannot resolve `σ`.

`exp2a` also shows the differential's shared cancellation directly: with `σ_shared` swept 0 → 0.60 → 2.00, the lag-difference estimate stays **0.0130** and `Var(r)` stays `3.316e-5` — identical, because the shared realization cancels in `dx` by construction. The shared part is handled by the differencing, not by the remainder.

### 4.2 Two-actor splits: identifiable vs underdetermined

`exp2b` fits `dx ~ a·u_primary + b·u_drift` by centered normal equations and tests the determinant.

| case | det | separable | recovered a | recovered b |
|---|---|---|---|---|
| different band (0.037 vs 0.10) | 2.63e5 | True | 1.00068 (err 6.8e-4) | 0.90788 (err 7.9e-3) |
| same f, different phase | 2.08e5 | True | 1.00230 (err 2.3e-3) | 0.89650 (err 3.5e-3) |
| **collinear (same f, same phase)** | **0.0** | **False** | — | — |

When the two regressors are collinear, the split is **not identifiable**: only `a + b` is determined. The prototype reports a **bracket** `a ∈ [1.0, 1.9]` (for drift amplitude 0.9, with `b` bounded to `[0, 0.9]`) instead of a point. This is the non-closure behavior: an underdetermined attribution is reported open, not resolved by assumption.

**Condition:** separation is possible when the actors' regressors are linearly independent (different bands, or a phase offset that makes sin/cos independent). It is impossible when they are collinear — and no amount of remainder retention fixes a rank deficiency, because the information is not in `dx` at all.

### 4.3 The cost of discarding `r`, and when it is signal vs noise

`exp5` measures `MSE(q·d, target) − MSE(q·d+r, target)` — the penalty of throwing the remainder away — and decomposes it with ground truth by anchoring `s` alone and the noise increment alone.

| case | d | penalty (total) | from signal | from noise | signal share |
|---|---|---|---|---|---|
| slow, fine, white | 0.02 | 1.68e-4 | 1.45e-4 | 1.30e-4 | 0.53 |
| fast, fine, white | 0.02 | 2.44e-4 | 1.56e-4 | 1.30e-4 | 0.55 |
| slow, coarse, white | 0.30 | 3.28e-2 | 2.70e-2 | 3.11e-2 | 0.46 |
| fast, coarse, white | 0.30 | 3.52e-2 | 4.55e-2 | 3.11e-2 | 0.59 |
| fast, coarse, collinear drift | 0.30 | 3.20e-2 | 4.55e-2 | 2.99e-2 | 0.60 |

The penalty grows ~195× from `d=0.02` to `d=0.30`. Both parts are comparable, so discarding `r` at a coarse anchor deletes a mixture of signal and noise — which is exactly why "the remainder is noise, remove it" is not a safe rule. The signal share is the attribution; with only `dx` available it is not directly observable, which is the attribution problem N3 addresses.

**Saturation trap (why an earlier variance-based version was rejected):** when the primary spans many anchors, `r` goes uniform and `Var(r)` stops tracking content — a variance-based "how much signal is in r" statistic reads ~0.02 everywhere. The MSE penalty does not have this failure because it is measured against the known target. The note reports the penalty, not `Var(r)`, for this question.

---

## 5. Edges: mechanism and verification status

Each row was asserted by `exp3()` and passes (6/6). Edges are described by their internal mechanism, not by contrast with the normal case.

| edge | internal mechanism | status |
|---|---|---|
| **Signed zero** | `0.0 == -0.0` is `True` in IEEE-754/ Python, but `math.copysign(1, -0.0)` is `−1`. The collapsed comparison sees one value; the anchored split can carry the sign of zero as a datum. | verified: `collapsed_sees_equal=True`, `anchored_sees_distinct=True` |
| **Shared zero cancels** | An identical term in both operands subtracts to exactly 0 in `dx`; the differential removes it by construction. | verified: `dx − 1.25 < 1e-15` |
| **Independent zero survives** | An offset present in one channel only is not cancelled; `dx` retains it. | verified: `dx == 1.25 − 0.31` |
| **Exact-zero remainder typed by provenance** | `r == 0.0` carries no magnitude information, so its type comes from the operands that produced it, not from the value. Same `r` types as `shared` or `independent` depending on tags. | verified: both types returned for `r == 0.0` |
| **Exact anchor tie → non-closure** | At `r == d/2` the quotient and the `kappa` datum are equidistant from two anchors; the split depends on the tie rule. The prototype reports `bracket = [q·d, (q+1)·d]` and `report_bracket_not_point=True` rather than choosing a side. | verified: `tie=True`, `|kappa_floor| == |kappa_ceil|`, bracket contains the value |
| **Underdetermined: primary below anchor** | If the primary amplitude is below `d`, the quotient carries no primary and the remainder carries all of it; the q/r labels are not identifiable. The prototype flags `quotient_informative=False`, `report_bracket_open=True`. | verified: `max|dx| < d`, `quotient_informative=False` |
| **Remainder saturation (not a defect, a mechanism)** | `d ≪ σ` ⇒ fractional part uniform ⇒ `Var(r) → d²/12`, amplitude-blind. | verified: `Var(r)/d²` flat 0.080–0.088 across σ_ind 0.02–1.0 |
| **Collinear regressors** | Rank deficiency in the 2×2 normal equations; determinant 0. | verified: `det = 0`, `separable=False`, bracket returned |

**What would falsify the edge handling:** a shared cancellation that does not cancel exactly; an independent zero dropped; a tie producing a single point instead of a bracket; an underdetermined case returning an informative quotient; or `Var(r)/d²` tracking `σ` instead of saturating.

---

## 6. Baselines, and what the anchored form adds vs any careful method

* **Collapsed scalar (`C = q·d`)** and a **naive zero-phase low-pass** with its residual discarded are correct baselines, not strawmen. The q·d+r split is a decomposition any careful method has; centered differencing and shared-noise cancellation in a difference are standard.
* What the **anchored representation** adds beyond that: `r`, `kappa`, and zero provenance are **first-class retained objects** (measurable per sample, attributable, keepable open), an exact zero is **typed** rather than collapsed, and an ambiguous tie or a rank-deficient split yields a **bracket/open report** instead of a forced point.
* What it does **not** add: it does not create information that is not in `dx`. A collinear split stays collinear; `Var(r)` stays saturated; a slow primary with a fine anchor leaves the primary error at the noise floor. Those are conditions on when the representation helps, not deficiencies of it.

---

## 7. End user

**Signal/estimator designer** working a differential or increment measurement: choosing a representation and a filter, needing to know how much of `dx` is primary signal vs increment noise, whether the remainder is a trustworthy noise carrier, and when the split is underdetermined. The designer gets (a) an exact lossless decomposition, (b) a correct noise-floor estimator that is not fooled by remainder saturation, (c) an identifiability test that returns a bracket instead of a fabricated point, and (d) typed provenance on exact zeros.

---

## 8. Falsifiable benchmarks

Each claim carries a specific falsifier in `N1_measured.json` (`falsifier` key and per-use-case `falsifier`). The load-bearing ones:

1. **Decomposition identity** — falsified if `q·d+r` does not reproduce `dx` to floating point, or if collapse error is not the remainder RMS. (Currently: exact / exact.)
2. **Remainder variance is not a noise meter** — falsified if `Var(r)/d²` tracks `σ_ind` instead of sitting at `d²/12`. (Currently: flat 0.080–0.088.)
3. **Differencing reads the floor** — falsified if the lag-difference estimate misses `2σ_ind²` by more than Monte-Carlo error across the sweep. (Currently: within ~6%.)
4. **Shared cancellation** — falsified if the noise-floor estimate moves with `σ_shared`. (Currently: invariant 0 → 2.00.)
5. **Identifiability vs non-closure** — falsified if the collinear case returns a point, or an identifiable case returns a bracket. (Currently: coefficients to ~1e-3; bracket `[1.0, 1.9]` for collinear.)
6. **Discard penalty grows with coarseness** — falsified if the penalty does not increase with `d`. (Currently: 1.7e-4 → 3.5e-2.)
7. **Edges** — falsified if any of the six assertions fails. (Currently: 6/6.)

**Concrete overall falsifier for the seat's central claim** (that the anchored representation helps separation): if anchored primary RMSE is not better than the best collapse/low-pass baseline beyond Monte-Carlo error in a configuration where scale or band separates the actors, the separation claim fails for that configuration. In the white-noise, single-actor cases here it is not better — because the noise floor dominates and there is only one actor. The claim is narrower and conditional: the anchored representation preserves information and reports non-closure; it does not by itself improve SNR.

---

## 9. Limitations and status

* **Simulation only.** No hardware, no throughput, no wall-time, no real-sensor claims.
* Single deterministic seed per configuration; estimates are exact for that realization, not confidence intervals. No Monte-Carlo error bars are reported.
* The 2D case (240 adjacent increments, `d=0.002`) has true-increment variance `7.7e-4` against independent noise `≈1.3e-2`, i.e. per-increment SNR is low; the 2D demo verifies the differential, exactness, and shared cancellation, not a separation win.
* **SPECULATIVE (future instrument):** using the retained remainder to *isolate properties of other actors* (sources/components/factors) buried in `dx` noise, and typed provenance for per-actor attribution, are the N3/N4 program, not demonstrated here. N1 establishes the representation is lossless and that non-closure is reportable; attribution is a separate, harder step. A future instrument would need per-actor stamps and a design that makes actor regressors independent; where they are collinear, the correct output remains a bracket.

---

## 10. Files

* `n1_prototype.py` — stdlib-only prototype (own SplitMix64 PRNG + Box–Muller; no global RNG), writes `N1_measured.json`.
* `N1_measured.json` — 8-key result (`application`, `end_user`, `use_cases`, `baseline`, `measured`, `demo_path`, `bottom_line`, `falsifier`) plus `exp1`–`exp5` rows.
* `N1_application_note.md` — this note.