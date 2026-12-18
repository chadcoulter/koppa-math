# N2 — Remainder as information carrier

**Seat:** N2 (disjoint lens: what the retained remainder / division-anchor remainder /
quotient-rule numerator can recover about a parameter buried in `dx` noise).
**Status:** simulation prototype, pure stdlib, fixed seed. No hardware, calibration,
or throughput claim. **SPECULATIVE** as a general method: the results are exact for
the modelled linear record and the measured failure modes are conditional on that model.

## 1. What this is / what it does

A measurement record `x_t = b + a*t + eta_t` is decomposed into a **quotient**
(the zero-mean part a differencing collapse keeps), a **remainder** (the level in
`ker C`), and a **kappa anchor datum** (scale `d`, anchor position `t0`, reference
zero). The prototype then asks one question: *what does the remainder recover about
the buried offset `b` that a collapsed/truncated representation cannot?*

It does three things:

1. **Extracts** `b` from `(quotient, remainder, kappa)` when the anchor is present,
   and measures the extraction against the exact sampling variance.
2. **Shows the collapse baseline is exactly blind to `b`** — not merely noisier —
   because `b` lies in `ker C`.
3. **Reports non-closure** when the anchor is missing, the zeros are independent, or
   the noise model is wrong: rank/nullity, bias floors, and brackets instead of a
   fabricated point.

Second and third routes: a division anchor `x = q*d + n` and a quotient-rule numerator
`y = (x_i - x_ref)/d`, where the numerator carries `b_i - b_ref`.

## 2. End user

Signal/estimator designer or measurement analyst who must recover a buried parameter
(additive offset, zero-boundary numerator, or scale) from a differential/increment
record that carries both signal and noise, and who must know when that parameter is
identifiable and when to report a bracket or leave it open.

## 3. Exact formulas

**Model and decomposition**

```
x_t = b + a*t + eta_t,        eta ~ N(0, sigma^2) iid
C   = first difference (n-1) x n
ker C = span{1}                 so C*(b*1) = 0: differencing annihilates the offset
x = x_Q + x_R
x_Q = C^+ C x                   zero-mean part (quotient), in row space of C
x_R = (I - C^+ C) x = mean(x)*1 (remainder), in ker C
quotient q = C x;  remainder r = mean(x);  kappa = (d, t0, reference zero)
```

**Extraction from kappa** (fitted value at the anchor position `t0`):

```
b_hat(t0) = r - slope * (tbar - t0)
t0 = tbar (centroid)  ->  b_hat = r,                      Var = sigma^2 / n
t0 = 0   (boundary)   ->  b_hat = r - slope*tbar,          Var = sigma^2 (1/n + tbar^2/Sxx)
Sxx = sum (t - tbar)^2 = n(n^2 - 1)/12
```

The raw remainder `r` is the level at the **centroid**, i.e. `b + a*tbar`, not `b`.
Recovering `b` at a boundary is an extrapolation whose variance grows with how far
`t0` sits from `tbar`. This is not a defect of the remainder; it is what `kappa`
(specifies `t0`) buys and costs.

**Baseline (collapse/truncate):** keep the quotient, set the remainder to 0.

```
slope_base = mean(increments) = (x_n - x_0)/(n-1)     (endpoint-difference slope)
b_hat_base = 0                                        (remainder truncated)
```

**Division anchor:** `x = q*d + n`, `|n| <= d/2`, tie rule named in kappa.
Reconstruction `q*d + n = x` is exact; truncation keeps `q*d` and drops `n`, so the
error is `|n| <= d/2`. `n` alone determines `b` only modulo `d`.

**Quotient-rule numerator:** `y = (x_i - x_ref,i)/d`. With structure matched
(same trend, paired times), the numerator is

```
N_i = (b - b_ref) + (eta_i - eta_ref,i)
```

so the expectation is `b - b_ref`: shared zero (`b_ref = 0`) gives `b`; independent
zero gives the difference, with bias `-b_ref`.

**Underdetermination.** With two actors and only a differential channel, the design
columns for `(b1, b2)` are `[1, -1]`, rank 1, nullity 1; only `b1 - b2` is
identifiable. Adding an absolute anchor column `[1, 0]` gives rank 2.

## 4. Baseline, and what the koppa representation adds

The baseline is **collapse/truncate**: fit the quotient only, force the level to 0.
This is correct, not a strawman — differencing is the right way to remove drift, and
it is genuinely blind to any constant. The baseline is competent at the slope
(RMSE tracks `sigma*sqrt(2)/(n-1)` for the endpoint-difference slope, and the koppa
OLS slope tracks `sigma/sqrt(Sxx)`) and exactly blind to `b`.

What the koppa representation adds over *any careful method*: careful OLS with an
intercept also recovers `b`. The additions are representational and operational —
the quotient/remainder/kappa triple makes the retained level a first-class, typed,
provenance-tagged object with a named anchor; retention becomes the default rather
than a discipline the caller must remember; and the same representation covers three
distinct collapses (differencing, division truncation, ratio numerator) with one
non-closure rule. No new statistic is claimed.

## 5. Measured results

All from `python3 n2_prototype.py` (seed `20261211`, deterministic; re-runs are
byte-identical). Theory columns are the exact sampling variances.

**E1 — the collapsed quotient is invariant to `b`.** Same noise, only `b` swept
over `{-1000, -3, -1, 0, 1, 3, 1000}`, `n=256`:

| quantity | measured |
|---|---|
| max change in quotient across the whole `b` sweep | `4.55e-13` (machine precision) |
| baseline `b_hat` | `0.0` for every `b` |
| baseline level error | exactly `|b|` (asserted for all 7 values) |
| koppa boundary error at `b=3` | within one sigma of 0 (single realization) |

The baseline's output does not move when the buried parameter moves. That is the
falsification of the baseline as an estimator of `b`, and it is exact, not statistical.

**E2 — error vs `n`, `b=3`, `sigma=1`.** RMSE (1500 reps per point):

| n | collapse level | boundary remainder (theory) | centroid level (theory) | slope: collapse (theory) | slope: remainder (theory) |
|---|---|---|---|---|---|
| 8   | 3.0000 | 0.6493 (0.6455) | 0.3549 (0.3536) | 0.2064 (0.2020) | 0.1545 (0.1543) |
| 16  | 3.0000 | 0.4792 (0.4774) | 0.2457 (0.2500) | 0.0962 (0.0943) | 0.0551 (0.0542) |
| 32  | 3.0000 | 0.3452 (0.3454) | 0.1774 (0.1768) | 0.0466 (0.0456) | 0.0187 (0.0191) |
| 64  | 3.0000 | 0.2504 (0.2471) | 0.1257 (0.1250) | 0.0219 (0.0224) | 0.0069 (0.0068) |
| 128 | 3.0000 | 0.1705 (0.1757) | 0.0884 (0.0884) | 0.0111 (0.0111) | 0.0023 (0.0024) |
| 256 | 3.0000 | 0.1235 (0.1246) | 0.0605 (0.0625) | 0.0055 (0.0055) | 0.0008 (0.0008) |

Collapse error is exactly `|b| = 3` at every `n` and never shrinks. Remainder error
tracks theory within ~3% and shrinks as `1/sqrt(n)`; the boundary/centroid gap is the
anchor-position factor (`~2x` in RMSE at these `n`, exactly
`sqrt(1/n + tbar^2/Sxx)` vs `1/sqrt(n)`). The koppa slope is ~7x tighter than the
endpoint-difference slope at `n=256` but both are far below the level error.

**E3 — division anchor (`d=1`).** Reconstruction error `0.0` for all test values
including `±1e6 ± 0.3`; max truncation error `0.5000` = `d/2` (attained at the
half-anchor tie `b=2.5`), so truncation is bounded as claimed. `n` alone gives `b mod d`:
`0.3, 1.3, 2.3, 1e6+0.3` all yield `n ≈ 0.3` (spread `4.66e-11`, which is double
precision at `1e6`, not anchor error). Tie rule at `b=2.5`: half-up gives
`(q,n)=(3,-0.5)`, half-down gives `(2,+0.5)`; both sum to `2.5` exactly and the
remainder's sign flips. Signed zero: `x=+0.0` gives `n=+0.0`, `x=-0.0` gives `n=-0.0`,
numerically equal, sign bit different.

**E4 — zero provenance in the ratio numerator** (`b=3`, `n=256`, 1500 reps):

| reference | mean bias | std |
|---|---|---|
| shared (`b_ref=0`) | `-0.0042` | 0.0889 |
| independent (`b_ref=2`) | `-2.0042` | 0.0889 |
| independent (`b_ref=5`) | `-5.0042` | 0.0889 |
| independent (`b_ref=10`) | `-10.0042` | 0.0889 |

Bias is exactly `-b_ref` and the noise floor is unchanged. At `n=64` vs `n=1024`,
the independent bias stays `-5.0073` / `-4.9991` while the std falls `0.1862 ->
0.0440`: the bias floor does not average out. A structure mismatch (reference static
while the actor trends) leaks `a*tbar = 89.2528` against expected `89.25`.

**E5 — underdetermination.** Two actors, independent zeros, differential channel only:

| design | normal matrix | det | rank | nullity |
|---|---|---|---|---|
| differential only | `[[128,-128],[-128,128]]` | 0 | 1 | 1 |
| + absolute anchor | `[[129,-127],[-127,128]]` | 383 | 2 | 0 |

Shifting `(b1,b2) -> (b1+7.5, b2+7.5)` changes the differential channel by `2.8e-14`
(machine precision), so any reported point for `(b1,b2)` is unconstrained. The
identifiable combination `b1-b2` is estimated with RMSE `0.2454` over 500 reps
(theory `0.2485`); one realization gives `4.607` vs true `5.0` (`0.393` error),
labeled as a single draw.

**E6 — remainder equals noise (`b=0`, `n=64`, 4000 reps).** The false-positive rate
of a 95% bracket that excludes zero is `0.0500` at `sigma=1` (by construction), and
`std_b_hat / theory = 0.9929`; nominal coverage of the true zero is `0.9494`. A
`0.5` offset is resolvable at `sigma <= 1` (half-width `0.484`) and not at
`sigma >= 3` (half-width `1.453`). So with a true zero, the remainder is pure noise:
~5% of records still report a nonzero offset, and one realization is not evidence.

**E7 — common-mode / structured noise.** Adding a constant `c=3.0` to every sample:
slope bias `2.6e-4` (differencing removes it), level bias `2.9996` (the remainder
mean carries it), and nominal iid 95% coverage of the true `b` is `0.0000`. The
extraction is unbiased only under the noise model it is conditioned on; a structured
term omitted from that model is a bias with a floor, not a variance that shrinks.

## 6. Identifiability conditions

`b` (or the chosen level) is recoverable from the remainder **iff** all of:

1. **An absolute anchor is retained.** At least one datum fixes the zero/level; a
   record differenced end-to-end has an empty remainder (`dim ker C` component
   discarded) and `b` is not identifiable. With two actors and only differences,
   only `b1-b2` is identifiable (rank 1 / nullity 1).
2. **The noise model is correct.** iid (or explicitly modeled correlation). A
   common-mode or unmodeled structured term biases the level by that term while the
   bracket stays narrow (E7: coverage 0).
3. **The anchor position and zero/tie conventions are pinned.** `t0` sets the target
   parameter and its variance; an unpinned tie rule makes the remainder's sign
   ambiguous at half-anchors; an unpinned zero convention conflates `b` with `b-b_ref`.
4. **The parameter exceeds the resolution/bracket.** If `|b|` is below the
   resolvability limit (`z95 * sigma_eff` for the anchor), the estimate is
   statistically indistinguishable from zero; the correct output is a bracket, not a
   point. At `b=0` this is the normal case, not an exception.

Structural identifiability (rank / support) and estimability (SNR vs the bracket
width) are separate: E5 is structurally determined but the combination still has
noise; E6 is structurally identifiable but practically unresolvable at high sigma.

## 7. Edges: internal mechanism and status

| Edge | Internal mechanism | Status |
|---|---|---|
| Signed zero | Decomposition preserves the sign bit: `-0.0` stays `-0.0` through `q*d+n`; numerically equal to `+0.0` | Exact/mechanism verified. Consequence: any sign-carrying feature (e.g. "offset is positive") is zero-convention dependent; use `copysign` and pin the convention. |
| Tie rule at half-anchor | `x/d = k + 0.5` admits two exact pairs `(k,+0.5)` and `(k+1,-0.5)`; both reconstruct `x` | Exact under a pinned rule; ambiguous under an unpinned rule. Pin the tie rule in kappa, or the remainder's sign is not well-defined. |
| Independent zeros | Numerator carries `b - b_ref`; the offset is a bias, not variance | Exact. The identifiable quantity is the difference; individual `b_i` require a shared/known zero. |
| Underdetermination | Design columns `[1,-1]` give rank 1, nullity 1; shifting both zeros leaves data unchanged to `2.8e-14` | Non-closure by construction: report the combination and an open orthogonal complement; a point is not identifiable. |
| Remainder equals noise (`b=0`) | Remainder is `mean(eta)`; `~5%` of 95% brackets exclude zero by construction; resolvability needs `|b| > z95*sigma_eff` | Honest false-positive rate measured (`0.0500`). Single realizations are not evidence; report the bracket. |
| Common-mode / unmodeled structure | Constant `c` cancels in the quotient but survives in the remainder mean; iid bracket ignores it | Bias floor `c` measured (`2.9996`); nominal coverage collapses to 0. Status: valid only under the modelled noise structure. |
| Structure mismatch in ratio | Static reference against a trending actor leaks `a*tbar` into the numerator | Bias floor `89.2528` vs expected `89.25`. Status: numerator assumes matched structure; mismatch is a bias. |
| Large `|b|` vs small `d` | `n = x - round(x/d)*d` inherits double-precision ulp of `x`; at `1e6` with `d=1` the mod-`d` group spread is `4.66e-11` | Reconstruction still exact; the remainder's last bits are float representation, not anchor resolution. Documented float limit, not an anchor failure. |
| Anchor position | `Var = sigma^2(1/n + (t0-tbar)^2/Sxx)`; centroid vs boundary differ by the anchor factor | Exact variance formula; boundary RMSE ~2x centroid at these `n`. Anchor placement is a kappa design choice, not a defect. |

## 8. Falsifier

A measurement where the remainder extraction does **not** recover `b`, or fabricates
it, outside its conditions:

- a constant/common-mode offset or an unmodeled structured term biases the level by
  that term while the iid bracket stays narrow (E7: coverage 0);
- independent zeros make the ratio numerator return `b - b_ref`, an error floor no
  `n` removes (E4: bias `-5.0042` at `n=256`, `-4.9991` at `n=1024`);
- with only a differential channel and two actors, any point for `(b1,b2)` is
  fabricated because the design matrix is rank 1 / nullity 1 (E5);
- at `b=0` the remainder is pure noise and ~5% of records report a nonzero offset
  (E6), so a single realization is not evidence;
- a benchmark that tests only `b=0` cannot distinguish koppa from the collapse
  baseline, because the baseline also returns 0 there.

A valid positive result requires `b != 0`, a pinned noise model, a pinned
anchor/tie/zero convention, and a bracket that contains the truth.

## 9. Demo path and reproducibility

```
python3 n2_prototype.py        # writes N2_measured.json, exit 0
```

Pure standard library (`json`, `math`, `random`, `sys`, `os`); no numpy, no network,
no wall-clock or hash-order dependence; explicit Box–Muller from a fixed seed;
fixed iteration order. Two consecutive runs produce a byte-identical JSON (verified).
Load-bearing numbers were re-run after every change and match closed-form sampling
variances within ~3%.

## 10. Scope limits

Simulation of a linear record with additive noise. Not a calibration procedure, not
hardware, not a throughput/speed claim, not evidence about nonlinear or quantized
sensors beyond the division-anchor route. The statistical estimator is ordinary OLS;
the contribution is the representation, the typed anchor/provenance, and the
non-closure rules. Generalizing to nonlinear actors or correlated/multi-actor
estimators is not established here.