# Seat D — deferred ratios / zero-handling / stable probabilities in ML

**End user:** an ML engineer who trains or serves a classifier and owns the loss/normalization
code, where logits, weights or bias offsets can be unnormalized, rescaled, shifted by a
calibration constant, or contain masked/impossible classes — and needs finite, auditable
numbers instead of `nan`/`inf` or a silently wrong probability.

**Artifacts:** `ml_deferred_ml.py` (runnable, exit 0), `measured.json` (this run's numbers +
required keys), this note.

Run:

```bash
python3 ml_deferred_ml.py                 # report, exit 0
python3 ml_deferred_ml.py --json out.json  # raw dump
```

Pure standard library (Python 3.14). No numpy/scipy in this environment, so float32 is
simulated with `ctypes.c_float` rounding and IEEE division semantics (`0/0 → nan`,
`x/0 → ±inf`, the numpy/torch behaviour), and exactness comes from `fractions.Fraction` /
60-digit `Decimal`.

## 1. What is built

Three pieces, one script:

1. **Deferred normalization (D1).** A score is a deferred pair `(a, b) = b/a`; the total is
   accumulated by deferred cross-multiplication, so each probability is a deferred quotient
   that is not evaluated until resolved. A zero *total* makes every denominator `a_i·B = 0`,
   i.e. the anchored `0dx`: quotient `0`, the remainder `b_i·A` retained, and
   `kappa = "zero_denominator"`. Nothing raises and nothing silently becomes 0.
2. **Deferred softmax anchor (D2).** State `(m, w)` with `w_i = exp(z_i − m)`. A training-state
   time shift (every logit += c, e.g. a bias/calibration offset) is `m += c` — one float add,
   O(1), weights untouched. Probabilities depend only on `w` and `sum(w)`, so they are
   bit-identical before/after the shift; resolution is a deferred division per class.
3. **Zero-provenance cross-entropy (D3) + tiny training loop (D4).** Each probability carries
   `kappa`: `impossible` (masked/−inf), `underflow` (exp underflowed to 0 but the log-score is
   retained), or `ok`. A fully masked row has `T = 0` → `0dx` with a skip policy. D4 trains a
   4-class linear model on 180 standardized samples with three arms — float32 naive CE (every
   op rounded to binary32, naive softmax, no max subtraction), float64 logsumexp CE (correct
   baseline), and the deferred log-domain loss with deferred `(total, w)` pairs — then scores a
   14-sample unnormalized inference batch.

## 2. Measured differential (this run)

**D1 — deferred exact normalization vs exact Fraction vs float32.** 4 resolvable cases:
deferred max abs error vs exact is **0.0** in every case (including `10^18+1 / 10^18 / 1`).
float32 naive error is 1.19e-8, 9.93e-9, 2.29e-26 depending on scaling. Two zero-total
cases (`[0,0,0]` and the cancellation `[1,−1]`) are **0dx** with quotient 0 and retained
remainders `[0,0,0]` / `[1,−1]` and kappa set; float32 gives 3 and 2 non-finite values.

**D2 — softmax under a logit shift** (max abs error vs 60-digit Decimal):

| shift | deferred err / invariance | float32 naive non-finite | logsumexp recompute err |
|---|---|---|---|
| 0 | 0.0 / 0.0 | 0–2 (large logits overflow exp) | 0.0 |
| 500 | 0.0 / 0.0 | 4 | 0.0 |
| 1e6 | 0.0 / 0.0 | 4 | 0.0 |
| 1e30 | 0.0 / 0.0 | 4 | **0.4601** (normal case), 0.75 (others), drift becomes uniform |

At `1e30` the anchor shift is `m += 1e30` and leaves `w` untouched, so probabilities are
bit-identical to the unshifted ones; recomputing logsumexp from the shifted logits loses the
small logits to cancellation and returns a uniform distribution. Cost at K=64: one anchor shift
**65.6 ns** vs full recompute **29,084 ns** (~443x), though the win is the O(1) shift, not
throughput of resolution.

**D3 — cross-entropy with zero provenance:**

| case | float32 (masked) | float32 (mask dropped) | logsumexp | deferred |
|---|---|---|---|---|
| normal | 0.241311307 | 0.241311307 | 0.2413112967 | 0.2413112967 |
| true class underflows (−1e4) | **inf** | inf | 10000.69314718056 | 10000.69314718056, kappa `underflow`, log-score −10000.69314718056 retained |
| impossible masked | −0.0 | 1.0986122588657878 (spurious log 3) | 0.0 | 0.0, kappa `impossible` on masked classes |
| fully masked row | **nan** | nan | 0dx (no number) | 0dx, kappa `zero_denominator`, skip policy |
| huge true logit (1000) | **nan** | nan | 0.0 | 0.0, kappa `underflow` on the other classes |

**D4 — tiny training loop** (180 samples, 4 classes, 120 epochs, full-batch GD):

| arm | final loss | last-10 mean | nan batches | train acc |
|---|---|---|---|---|
| float32 naive | 0.7031091327260247 | 0.7031091282885585 | 0 | 0.80 |
| logsumexp | 0.7031091212655225 | 0.7031091212655226 | 0 | 0.80 |
| deferred | 0.7031091212655227 | 0.7031091212655226 | 0 | 0.80 |

Spread across arms 1.15e-8 — on well-scaled data the naive float32 arm is fine, which is the
honest limit of the claim. The differential appears on the **14-sample unnormalized stress
batch**: float32 naive mean loss **inf, 14/14 non-finite**; logsumexp **1061.9849487180406**,
deferred **1061.9849487180409**, 0 non-finite.

## 3. Controls (lightweight validation, not a gate)

6/6 pass: F1 no numeric value at a zero denominator; F2 deferred == exact on 2000 random
rational cases; F3 **control that must fire** — substituting the float32 resolver into the
deferred pipeline is flagged; F4 anchor shift is bit-exact over 300 random logit vectors ×
4 shifts; F5 zero total is 0dx with kappa, quotient 0, remainder preserved; F6 **control that
must fire** — logsumexp recomputed from 1e30-shifted logits is non-invariant (if it were
invariant, the D2 differential would be vacuous).

## 4. Blocker and workaround

No numpy/scipy in this environment. Workaround: binary32 rounding via `ctypes.c_float` and
IEEE division helpers, exact arithmetic via `fractions.Fraction`, and a 60-digit `Decimal`
reference. This is a faithful float32 simulation, not a GPU/numpy run; timings are single-machine
CPython and are comparative, not hardware numbers.

## 5. Limits (no hedging, just scope)

The deferred arm is not more accurate than float64 logsumexp on float64 data — both are 0.0 vs
Decimal — and it is not faster at resolving (still O(K) per row). Its measurable edges are
exact rational results (D1), bit-exact shift invariance where recompute breaks (D2), finite
losses with retained provenance where float32 gives inf/nan (D3), and a defined 0dx/skip
path instead of nan (D3/D4 stress). A larger claim — deferred rational accumulators inside a
distributed or grad-accumulation kernel — is not demonstrated here; the instrument that would
test it is a float64/f32 reference plus a shift/underflow/mask regression suite at production
scale.