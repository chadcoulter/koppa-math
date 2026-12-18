# Seat D — non-closure addendum: partially-closed deferred norm/softmax/CE + stigma

**End user:** an ML engineer who owns softmax/cross-entropy code with masked, impossible,
underflowing or unnormalized logits, and needs to know *which* classes are numerically open,
keep the retained log-score, and resume cheaply after a logit shift without silently
fabricating closed values.

**Companion:** `nonclosure_ml.py` (runnable, exit 0, 10/10 controls), `nonclosure_measured.json`
(this run's numbers), and the prior `ml_deferred_ml.py` / `measured.json`, which are **kept
unchanged** and imported by the addendum so the numbers come from the same code.

Run:

```bash
python3 nonclosure_ml.py                  # report, exit 0
python3 nonclosure_ml.py --json out.json  # raw dump
```

Pure standard library; the prior prototype is imported (`import ml_deferred_ml as M`) and not
modified. Simulation only — no hardware or throughput claims.

---

## 1. What non-closure changes here: closure is local/optional, not required

The prior D work already had per-class `kappa` (`ok` / `underflow` / `impossible` /
`zero_denominator`) and a deferred `(a, b) = b/a` pair. The non-closure reading adds the
claim that **no global closure is needed for any of it**, and makes that measurable:

| level | is closure required? | measured |
|---|---|---|
| one probability whose `w_i == 0` (underflow) | **no** — value `0.0` with the log-score `z_i − lse` retained is a valid local state | S5: loss and grad bit-identical with boundaries left open |
| the softmax row (normalizer + loss) | **no** — `T > 0` finite suffices; the row can be `partially_closed` | S1/S4: `partially_closed` rows resume and recompute correctly |
| the whole model / a scalar "everything resolved" | **no** — nothing downstream needs it | no scenario requires a fully closed root to produce a correct loss |

Only a **fully closed root** (every live class closed, `T > 0`) is reused *without any input
change* (S4: 5/5 scopes resumed, 0 reopened, 0 exp/log/div, bit-identical). That is the one
case where "closed" blocks re-opening by default — and it is not a lock: change an input and
the affected scopes reopen (S2). So closure is an **optimization and an audit state**, not a
precondition.

## 2. What "open" means operationally

Three states, all carried per class by `kappa` + a retained value:

- **`closed`** — a definite scalar `p_i = w_i / B`, log-score `z_i − lse` retained anyway.
- **`underflow`** — `w_i == 0` in the tensor but the exact mass is nonzero: boundary
  "quotient 0, remainder (log-score) retained". This is the 0dx shape applied to a class:
  the quotient is 0, the remainder is `z_i − lse`.
- **`impossible`** — masked / `−inf`: excluded by the row definition, mass exactly 0, logit
  deliberately *not* in the fingerprint (so a masked logit cannot reopen it).
- **`open_0dx`** — `T = 0` (all masked / zero total): no number at all, quotient 0,
  remainder retained, skip policy. This is the row-level 0dx.

"Partial softmax over open classes" is therefore well-defined but must be stated carefully:
the normalizer `B` always includes every live class's `w_i` (an underflow class contributes
`0.0` in float but its log-score is retained), so the vector over open classes is **not**
renormalized by dropping them — dropping a nonzero-mass class would change the loss. The
correct partial object is "some entries unresolved but the normalizer still covers them",
which is exactly what the deferred pair encodes.

## 3. Does the shift-invariance / non-finite fix hold under partial closure?

**Yes for the representation that keeps the shift separate; no for the one that bakes it in.**
This is the addendum's main measured result.

Row `[1000, 0, 0]`, true class 0, classes 1–2 underflow (`partially_closed`), shift `c`:

| shift | offset kept separate | shift baked into logits |
|---|---|---|
| 0 / 500 / 1e6 | 4/4 resumed, 0 reopened, 0 exp/log/div, bit-exact, `partially_closed` | 4/4 resumed, 0 reopened, but core rebuilt (3 exp, 1 log); still exact |
| **1e30** | **4/4 resumed, 0 reopened, 0 exp/log/div, bit-exact, loss finite** | **0/4 resumed, 4 reopened, 3/2/3 work, max prob err 0.6667, no boundary left — all classes fabricated as closed 1/3** |

Two things follow:

1. **The non-finite fix survives partial closure** when the offset is a separate scalar: the
   underflow boundaries stay boundaries, the loss stays finite, and every probability is
   bit-identical to the unshifted row at `1e30` — where float32 naive gives inf/nan and a
   logsumexp recomputed from baked shifted logits collapses to uniform (prior D2: 0.4601
   drift, uniform at 1e30).
2. **Baking the shift destroys the boundary.** At `1e30`, `1e30 + 0` and `1e30 + 1000`
   collapse to the same float, so the rebuilt core sees a constant vector, classifies all
   three classes as `closed` at `1/3`, and leaves no kappa to audit. The failure is
   scale-dependent (1e6 is still fine; the float64 ulp at 1e30 is ~1e23), which is exactly
   why 1e30 is the stress point. Operational rule: **keep the shift as its own scalar;
   materializing `base + offset` into the vector forfeits both the resume and the boundary.**

## 4. The stigma: a partially-closed result + the marker that makes it recomputable

A stigma is one record per scope (row + each class): `kind`, `value` (or `None` at a
boundary), retained `log_score`, `receipt` (`e<epoch>:<scope>`), and an input fingerprint.
Two fingerprint modes matter:

- **anchor** — the scope's dependency coordinates (`mask`, centered logit, `B`). An offset
  change is not a change to these, so it resumes. A base-logit change moves `B` and reopens.
- **raw** — bytes of the logits. Baking a shift changes the bytes, so everything reopens
  *and* the rebuilt core is already wrong.

Recompute rules measured:

| event | row | classes | work (exp/log/div) | correct? |
|---|---|---|---|---|
| offset changes only (1e30) | resumed | 4/4 resumed | 0/0/0 | yes, bit-exact |
| one base logit changes | reopened | 4/4 reopened (B shared) | 4/2/4 | yes, 0.0 vs fresh |
| mask toggles a **zero-mass** class | reopened | 2 resumed (0,2), 1 reopened (1) | 2/2/0 | yes, kept values bit-identical |
| mask toggles a **nonzero-mass** class | reopened | 4/4 reopened (B changed) | 3/2/3 | yes |
| all masked (`T=0`) | reopened, `open_0dx`, loss `None` | 3 reopened | 0/0/0 | yes (no number) |
| fully closed row, inputs unchanged | resumed | 4/4 resumed | 0/0/0 | yes, bit-identical |
| fully closed row, **forced** reopen | reopened | 4/4 reopened | 4/2/4 | yes, same value |

The row scope reopens on *any* mask change because its fingerprint covers the exclusion set,
even when the class values do not change (zero-mass case) — the class-level resume still
saves the work. That is the honest granularity: row stigma is conservative, class stigma is
fine-grained.

Only the fully closed row is reused with no input change; every boundary or changed input
reopens exactly the scopes whose inputs moved, and a forced reopen of a fully closed row
returns the same value (S4). Nothing is treated as closed just because it is non-`⊥`.

## 5. What non-closure + the stigma add to the prior result

Prior numbers kept verbatim (`measured.json`, quoted in `nonclosure_measured.json →
measured.prior_preserved`): D1 deferred max abs error **0.0** vs exact on all resolvable
normalization cases; D2 deferred shift-invariance **0.0** at all shifts including `1e30`,
while logsumexp recomputed from baked shifted logits drifts **0.4601** and goes uniform;
D3 true-class-underflow **inf** (float32) vs finite **10000.69314718056** with
`kappa=underflow` and the log-score `−10000.69314718056` retained, and a fully masked row
`nan` vs explicit `0dx`; D4 stress batch **14/14 non-finite** for float32 vs
**1061.9849487180406/9** for logsumexp/deferred, training spread **1.1e-8**, 6/6 controls.

What the addendum adds on top:

1. **A partial-closure state machine, not just a kappa tag**: `fully_closed` /
   `partially_closed` / `open_0dx` per row, with the resume/reopen rule and the fully-closed
   exception (S3/S4). Prior D had the tag; it did not say what recomputation does with it.
2. **The offset/baked distinction**, which is the difference between a valid partial result
   and a fabricated one (S1, 1e30). Prior D2 showed the drift; this shows *why* it erases
   the boundary and what representation avoids it.
3. **Closure is not required for the loss or grad** (S5): bit-identical with boundaries open,
   retained log-scores `−1000` on the boundary classes. Prior D showed finite losses; this
   shows the boundary classes can stay unresolved entirely.
4. **The coupled-scope limit**: one base logit reopens all live classes because `B` is shared
   (S2). Partial closure helps only for changes that miss the normalizer (offset changes,
   zero-mass exclusion toggles). This is a real limit, not a hedge.
5. **An honest cost negative** (§6): the stigma does zero useful work but is not faster in
   pure CPython.

## 6. Cost: what does and does not hold

K sweep, one dominant class (K−1 underflow boundaries), per row:

| K | full eager (ns) | offset resume (ns) | baked resume (ns) | offset/full | work full → offset |
|---|---|---|---|---|---|
| 64 | 74,064 | 218,753 | 335,847 | 0.339 | 64/1/1 → 0/0/0 |
| 512 | 551,725 | 1,642,077 | 2,777,731 | 0.336 | 512/1/1 → 0/0/0 |
| 2048 | 2,676,402 | 8,457,048 | 12,888,166 | 0.316 | 2048/1/1 → 0/0/0 |

(Wall times are one run and vary ~±15% between runs; the ratio stays in 0.31–0.36.)

**The offset resume does zero exp/log/div but is ~3x slower per row in pure CPython**, and the
ratio is stable across K — the bottleneck is per-scope fingerprinting (one sha256 per class,
plus a dict copy), which costs more than the `exp` it saves at these K. So:

- **Measured win:** zero useful work, bit-exactness under a 1e30 offset, and an auditable
  partial state (which classes are open, with retained log-scores).
- **Not measured:** a wall-clock win. The prior D2 **443x** is the bare O(1) anchor shift
  (`m += c`, 65.6 ns vs 29,084 ns recompute at K=64) *without* stigma bookkeeping; adding
  per-scope stigma is what makes the resume path slower than recomputing in this prototype.
  A wall-time crossover is a scaling question, not demonstrated here — the future instrument
  is a cheaper fingerprint (integer/batched hashes) or a kernel where per-scope work dominates.

## 7. Blockers and workarounds

- **No numpy/scipy** (same as prior D): float32 is simulated with `ctypes.c_float` and IEEE
  division helpers; exactness comes from `Fraction`/60-digit `Decimal` in the prior prototype.
  Workaround unchanged; the addendum only reuses that core.
- **Stigma resume is not a speed win in pure Python** (§6): blocker for any throughput claim.
  Workaround: report *useful work* (exp/log/div) as the measured differential, which is
  exactly zero for an offset resume, and label wall-time as prototype-only. No speed claim is made.
- **Baked shifts lose small logits** (S1): not a code bug but a representation constraint.
  Workaround: the API takes base logits plus a separate `offset`, and the offset is excluded
  from every fingerprint because it cancels analytically. If a caller must materialize the sum,
  the boundary is gone — that is the demonstrated failure, not something the stigma can repair.

## 8. Controls / falsifier (10/10 pass; lightweight validation, not a gate)

Checks that must fire or pass as stated: **P1** offset-only 1e30 resume bit-exact with zero
reopened; **P2** baked shift reopens all scopes; **P3** baked 1e30 shows no boundary and
max prob err > 1e-3 (if it still showed a boundary, the "erased boundary" point would be
vacuous); **P4** one-logit change reopens all live classes; **P5** zero-mass mask toggle
resumes the other live classes with bit-identical values; **P6** nonzero-mass mask toggle
reopens all live classes; **P7** `T=0` is `open_0dx` with a `None` loss; **P8** loss and grad
bit-identical with boundaries open; **P9** a fully closed row reopens nothing on unchanged
inputs and still returns the same value when forced; **P10** the offset resume does zero
exp/log/div. If P3 fails to fire, or P1/P8/P9 fail, the demo semantics — not the idea — are
wrong.

## 9. Limits

Single-machine CPython, K sweep 64–2048, simulation only; no hardware, no throughput claim.
The wall-time crossover for stigma resume is not demonstrated (§6). The 1e30 baked failure is
scale-dependent (1e6 is fine), so it is a stress result, not a universal one. Nothing here
establishes behaviour inside a distributed or grad-accumulation kernel; that would need a
float64/f32 reference plus a shift/underflow/mask regression suite at production scale.