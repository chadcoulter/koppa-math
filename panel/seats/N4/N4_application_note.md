# N4 — Non-closure / not over-correcting

**Seat:** N4 of the Koppa noise/isolation series. **Status:** simulation prototype, exact rational geometry, float data with an explicit noise budget. No hardware, no throughput, no wall-time claims.

**One line:** when `dx` carries signal *and* noise for several actors, the honest output is a *state* per actor — determined / bracketed / unconstrained — plus a named cause when the data contradict the model, and a statement of what new information resolves it; the alternative, forcing a point, is correct only on the identifiable projection and fabricates a zero-variance point in every direction the data cannot see.

**End user:** the estimator / fusion engineer deciding **when to commit a per-actor estimate versus hold it open** — multi-sensor state estimation, sensor zero-bias/offset calibration, and attribution of a residual or differential noise to specific sources. The decision they are making: commit now with a number (and risk an erased property), or hold open with a bracket and a resolution path (and risk latency). This prototype measures what each choice costs on the same data.

---

## 1. The measurement model (exact)

Discrete time `t = 0..N-1`, actors `j = 1..k` with parameters `θ_j`, and a common offset `koppa` (the zero-boundary datum / anchor):

```
x_t   = Σ_j θ_j φ_j(t) + koppa + ε_t                       (level observations)
dx_t  = x_t − x_{t−1} = Σ_j θ_j Δφ_j(t) + (koppa cancels) + (ε_t − ε_{t−1})   t = 1..N−1
```

Each measurement is a row `m` over the unknown vector `u = (θ_1..θ_k, koppa)`:

* differential row: `m[j] = φ_j(t) − φ_j(t−1)`, `m[koppa] = 0` → **koppa annihilated exactly**;
* level row: `m[j] = φ_j(t)`, `m[koppa] = 1`;
* isolated single-actor row: `m[j] = φ_j(t)` only (the channel sees one actor).

Geometry is computed exactly with `Fraction` arithmetic. With design matrix `M` (`r = rank(M)`, `d = k+1−r`):

* the identifiable projection is onto `row(M)`; the solution set is the affine family
  `{ u* + N v : v ∈ R^d }` where `N` is a basis of `null(M)`;
* **actor j is determined iff every null vector has zero j-th entry** (i.e. `e_j ⊥ null(M)`);
  otherwise the actor's admissible set is a slice of that family;
* the **bracket** for actor j is `[min, max]` of `θ_j` over `{u* + N v} ∩ Π_a [lo_a, hi_a]`, computed by exact Fourier–Motzkin elimination (`N4_nonclosure.py:fm_bounds`), with `None` for an unbounded side;
* **consistency** is a χ² test with per-row noise: differenced rows carry `σ√2` (the differenced noise is MA(1)), levels and isolated channels carry `σ`;
  `χ² = Σ (r_i/σ_i)²`, budget `dof + 6√(2·dof) + 15` (deliberately conservative because the differenced rows are not iid).

**Zero provenance** is a separate tag, because a zero in the data is not one thing:

| tag | meaning |
|---|---|
| `ZERO_INDEPENDENT` | value is zero and the actor's direction is determined (genuinely zero, observable as such) |
| `ZERO_UNKNOWN` | zero observed, but provenance cannot be separated from an annihilated offset or a cancellation |
| `ZERO_SHARED` | the quantity is annihilated by differencing / cancelled between actors, not measured as zero |

The min-norm point is used **only as a particular solution `u*` on the affine set** (it is a valid point of the solution set, not an estimate of the truth). All brackets are computed around it and are independent of which particular solution is chosen.

---

## 2. What the prototype reports (state vocabulary)

Per actor: `determined` (point + noise-limited interval), `bracket` (nonempty finite interval from the affine family + bounds), `unconstrained` (no finite bound in either direction — nothing touches that direction).

Global: `DETERMINED`, `UNDERDETERMINED` (with counts `n_bracket` / `n_unconstrained` and `open_actors`), or `INCONSISTENT` with `cause = data_vs_model | constraint_vs_data` and `inconsistent_actor`.

The discriminator is **whether the admissible set is empty**, not how wide the bracket looks:

* nonempty affine family → bracket / underdetermined (open report is correct);
* affine family reduced to a point by the data → determined;
* affine family nonempty but bounds make it empty → `INCONSISTENT (constraint_vs_data)`;
* data contradict the model beyond the noise budget → `INCONSISTENT (data_vs_model)`.

A second discriminator is **scaling with N**: for a fixed geometry, a bracket that shrinks as N grows was noise-limited and should have been reported determined; a bracket that is invariant to N is structural openness.

---

## 3. Measured results

All numbers below are from `N4_measured.json` (`measured`), produced by `N4_nonclosure.py` (stdlib only, deterministic, exit 0, clean stderr). Independent re-derivation: `N4_verify.py` → 13/13 checks pass, writes `N4_verification.json`.

### E1 — structural underdetermination (3 actors, identical linear profiles)

True `θ = (3, 1, 0)`, `koppa = 0.7`, `σ = 0.05`. Identical profiles ⇒ every increment is `θ_0+θ_1+θ_2`; rank 1, family dim 3 (2 actor directions + `koppa`).

| mode | family dim | per actor | brackets |
|---|---|---|---|
| increments only | 3 | bracket / bracket / bracket | `[0, 4.000455]` each |
| increments + levels | 2 | bracket / bracket / bracket | `[0, 4.001586]` each; `koppa` estimated 0.643331 |

N-scaling, 200 seeds per N (identified sum's empirical 1-σ vs the actor bracket width):

| N | sum 1-σ | actor bracket width (median) |
|---|---|---|
| 20 | 0.003635 | 3.999931 |
| 40 | 0.001968 | 3.999961 |
| 80 | 0.000941 | 4.000008 |
| 160 | 0.000482 | 4.000035 |
| 320 | 0.000228 | 3.999980 |

The sum is determined and its 1-σ falls ~16× from N=20 to N=320 (≈ 1/√N); the per-actor bracket stays ≈ 4.000 and does not move. That is the measured signature of structural openness: more samples of the same profile cannot resolve it. The brute-force check in `N4_verify.py` independently re-derives `[0, 4.000455]` by grid search over the simplex, matching the Fourier–Motzkin bracket.

### E2 — new information resolves it (same system, isolated single-actor channels)

Adding an isolated channel that sees one actor at `t=1` removes one null direction per independent channel:

| information | family dim | per actor | brackets |
|---|---|---|---|
| none | 3 | bracket ×3 | `[0, 3.999949]` each |
| actor 0 | 2 | determined / bracket / bracket | `θ_0 = 3.035804`; `θ_1, θ_2 ∈ [0, 0.964145]` |
| actors 0, 1 | 1 | determined ×3 | `3.035804`, `0.954938`, `0.009207` |

True values were `(3, 1, 0)`; after two anchors every actor is determined to within σ, and the residual family dimension is 1 — the common offset `koppa`, not an actor. This is the "what new information resolves it" half of the seat: isolated channels (or a profile-distinct actor, or a calibration on that actor) resolve a null space one dimension at a time; more samples of the same profile do not.

### E3 — genuine inconsistency, with cause

Two distinct inconsistency mechanisms, both reported rather than hidden:

* **data vs model** — two duplicate reads of actor 0 at `1.25` and `2.75` with `σ = 0.05` (gap 1.5, 30σ): `χ² = 505.35` vs budget `139.18` → `INCONSISTENT`, `cause = data_vs_model`. Not a wide bracket, not a point.
* **constraint vs data** — bounds `θ_0, θ_1 ∈ [0,1]` while the increments determine `Σθ ≈ 5.001`: the affine set is nonempty but the constrained set is empty → `INCONSISTENT`, `cause = constraint_vs_data`, `inconsistent_actor = 0`.
* **control (the open report is correct here)** — the same increments with non-negativity only: consistent, `UNDERDETERMINED`, brackets `[0, 5.000812]` each. The discriminator is emptiness of the admissible set, not bracket width.

### E4 — cancelled / shared zero (identical data, two truths)

Two actors with identical profiles. Truth A `θ = (2, −2)` and truth B `θ = (0, 0)` produce **bit-identical increments** (`max|Δx| = 0.0`, all zero). Both report: only functional `θ_0+θ_1` determined (= 0 for both), per actor `unconstrained` with brackets `[−∞, +∞]`, zero tags `ZERO_UNKNOWN`.

The min-norm baseline returns `(0, 0)` for **both** — correct for B, wrong for A by 2 on actor 0 — while reporting zero variance in the null direction, and its estimate is invariant when the truth is moved along the null direction (see `baseline_cost`). The zero in `dx` is a *cancelled/shared* zero; no report can distinguish the two truths from these data, so the open report is the only correct one and the forced point is right 50% with no signal telling it which.

### E5 — koppa erasure and signed zero

Actors with profiles `t` and `t²`, `θ = (1.5, −0.5)`, `koppa = 2.5`, `σ = 0.02`:

| mode | actors | koppa |
|---|---|---|
| increments only | determined: `1.501715`, `−0.500022` | not observable (`min_norm_value = null`, `ZERO_SHARED`) |
| increments + levels | determined: `1.500795`, `−0.499994` | estimated `2.474966` |

Differencing annihilates `koppa` exactly; the differential-only report determines both actors but leaves `koppa` unobserved instead of asserting `0.0` as a measured value. With levels, `koppa` is retained (2.4750 vs true 2.5, within noise) and the actors tighten.

Signed zero: `−0.0 == 0.0` is `True` while `copysign(1, −0.0) = −1.0`; a zero test therefore cannot separate a cancelled increment from an absent one. In the `1e16` cancellation case the increments are exactly zero (`max|dx| = 0.0`) for two nonzero actors, which is the same trap at scale.

### Baseline cost (min-norm LS + pseudo-inverse covariance, increments only, true `θ = (3,1,0)`)

| quantity | value |
|---|---|
| min-norm point | `(1.33321, 1.33321, 1.33321)` |
| per-actor absolute error | `1.66679, 0.33321, 1.33321` |
| erased property magnitude | `1.66679` |
| reported variance in null direction | `0.0` |
| min-norm null component | `0.0` |
| estimate invariant to a 5.0 null-space truth perturbation | `true` |
| open bracket for actor 0 / actor 1 | `[0, 3.99963]` each |

The baseline is right on the sum (`4.000`) and wrong on individual actors by up to `1.667`, with zero claimed variance in the direction where the truth is unknown; the open report keeps the sum point and carries the bracket.

---

## 4. The correct baseline, and what the representation adds

**Baseline:** minimum-norm least squares with pseudo-inverse covariance — the standard force-a-point filter. It is *correct* for the identifiable projection (that projection is a well-defined functional of the data) and it is *over-correcting* for the actor decomposition: it returns a minimum-norm point with zero reported variance in the null directions, and a differential-only variant reports the annihilated `koppa` as exactly zero. This is a fair baseline, not a strawman: it is what a standard LS filter returns, and it is optimal for the projection.

**What the N4 representation adds, stated narrowly:**

1. the null-space dimension and which actors each null direction touches (so the report says *why* a value is open, not just that it is);
2. brackets from the affine family plus bounds, so the open report carries a measured interval instead of a bare "unknown";
3. zero provenance, so a zero is not reported as "off" when it may be annihilated or cancelled;
4. a named inconsistency cause and an emptiness test, so a genuinely contradictory dataset is not smoothed into a wide bracket;
5. a resolution path: which independent observation removes which null direction.

**What any careful method also adds** (so the claim is not oversold): a rank check and a residual/χ² test are standard; exact brackets over a box require an LP/Fourier–Motzkin step that is standard in small-dimensional estimation. The N4-specific content is the *open-report discipline* (states, provenance, cause, resolution path) applied to the `dx`-with-signal-and-noise setting, not the linear algebra itself.

---

## 5. When the open report is correct vs a genuine inconsistency

Use the admissible-set test, in this order:

1. **Fit test.** `χ²` against the per-row noise budget. Beyond budget → `INCONSISTENT (data_vs_model)`. (The budget is conservative because differenced rows are MA(1); a real conflict is orders of magnitude above it, as in E3: 505 vs 139.)
2. **Emptiness test.** Compute the affine family, intersect the bounds, and test whether any actor's slice is empty → `INCONSISTENT (constraint_vs_data)` with the actor. A nonempty family, however wide, is *not* an inconsistency.
3. **Scaling test.** If a bracket shrinks with N at fixed geometry, it was noise-limited; report `determined` with the noise-limited interval. If it is invariant to N, the openness is structural and the open report is correct.
4. **Provenance test.** A zero observed in `dx` with no separable provenance is `ZERO_UNKNOWN`/`ZERO_SHARED`, not `ZERO_INDEPENDENT`; only an anchor or a level observation can promote it.

So: the open report is correct when the admissible set is a nonempty family (bracket) or a point (determined); it is wrong to report a wide bracket when that set is empty — that is `INCONSISTENT` with a cause — and it is wrong to force a point when the set is a proper family, because the point is an artifact with zero reported variance.

---

## 6. Edges, by internal mechanism and status

* **Signed zero.** Mechanism: IEEE `−0.0 == 0.0` is `True`; the sign lives only in the sign bit. Status: a zero-only test is insufficient; the report carries provenance and (where relevant) the sign, and E5 shows `−0.0` with `equals_zero = True`, `sign_bit = −1.0`.
* **Shared vs independent zeros.** Mechanism: differencing annihilates `koppa` and any constant offset, and equal-and-opposite actors cancel exactly, so `dx` can be zero while actors are nonzero or while an actor is genuinely off. Status: from `dx` alone these are `ZERO_UNKNOWN`; a level or isolated channel promotes them (`ZERO_INDEPENDENT` when determined and zero, `ESTIMATED` when nonzero). E4/E5 demonstrate both.
* **Tautological / underdetermined.** Mechanism: identical profiles ⇒ rank 1 regardless of N; the data determine only the sum. Status: `bracket` (or `unconstrained` with no bounds), never a point; E1 shows the bracket invariant to N while the sum's 1-σ falls.
* **Constraint contradiction.** Mechanism: bounds intersecting an empty affine slice. Status: `INCONSISTENT (constraint_vs_data)`, not a bracket (E3).
* **Catastrophic cancellation.** Mechanism: `1e16`-scale opposite contributions cancel to exactly zero in `dx`. Status: the increment is a zero with `ZERO_SHARED` provenance; the actors are not zero, and a "zero means no signal" rule would erase them.
* **Duplicate/conflicting readings.** Mechanism: two rows on the same actor that cannot both be fit. Status: `INCONSISTENT (data_vs_model)` with `χ²` vs budget (E3).

---

## 7. Falsifiers (per use case)

1. *Per-actor offset/bias from differential data:* if a per-actor bracket width shrank with N at fixed geometry, the "structural" claim would fail (it would be noise-limited, so the report should have been determined).
2. *Resolution by isolated channels:* if adding an isolated channel did not reduce the family dimension by exactly one and shrink that actor's bracket to a noise-limited point, the resolution claim would fail.
3. *Residual attribution:* if the min-norm baseline's estimate moved under a null-space truth perturbation, the "zero reported variance / erased property" claim would fail; if the two E4 truths produced different `dx`, the ambiguity claim would fail.
4. *Commit-vs-hold:* if a dataset with a nonempty admissible set were reported `INCONSISTENT`, or one with an empty admissible set were reported `bracket`, the inconsistency discriminator would fail.
5. *koppa retention:* if `koppa` were recoverable from increments alone, the `ZERO_SHARED`/not-observable claim would fail.
6. *Signed zero:* if `−0.0 == 0.0` were `False` in the target runtime, the signed-zero edge would not apply as described (it is an IEEE-754 property, checked here directly).
7. *Determinism:* any difference between two runs of `N4_measured.json` falsifies reproducibility.

**Control:** re-run twice and diff; `N4_verify.py` must print `n_fail: 0` and exit 0; check the E1 table (width ≈ 4.0 constant, 1-σ falling), E2 family dims 3→2→1, E3 both `INCONSISTENT` causes plus the `UNDERDETERMINED` control, E4 bit-identical `dx` and min-norm `(0,0)` for both truths, E5 `koppa` null under increments and `2.474966` with levels.

---

## 8. Limits and non-claims (capability framing)

* Simulation prototype only: exact rational geometry, float data, small k (≤ 3 actors in the demos) and small null-space dimension (Fourier–Motzkin is exponential in the null-space dimension; it is exact and cheap here, not a general-purpose LP).
* The χ² budget is conservative and approximate for differenced (MA(1)) rows; it is a consistency screen, not a hypothesis test with calibrated tail probabilities.
* Brackets are exact for the linear model with box/bound constraints. For nonlinear actor models the same discriminator applies (emptiness of the admissible set, scaling with N, named cause), but the bracket would need a search rather than Fourier–Motzkin; that extension is not claimed here.
* The min-norm point is a particular solution, not an estimate of the truth; the report uses it only as a point on the affine set.
* Whether to commit or hold is a cost decision (cost of a wrong committed value vs cost of latency), not something the prototype decides; it supplies the bracket, the width, and the resolution path so the decision can be made with the erasure risk quantified. A narrow bracket that shrinks with N is a commit candidate; a bracket invariant to N is a hold candidate until the named information arrives.

**SPECULATIVE / future instrument:** a fusion front end that tags every measurement with its zero provenance (shared/independent/unknown), retains the level anchor `koppa` alongside the differential stream, and emits the per-actor state machine above as a first-class output (determined / bracket / unconstrained / inconsistent+cause) with a resolution request naming the observation that would remove each null direction. That instrument is **not built here**; this prototype is the arithmetic and the state logic it would run, and the labels are speculative until such a front end exists and is tested on real sensor data.

---

## 9. Artifacts and reproduction

```
N4_nonclosure.py     prototype; stdlib only; deterministic; exit 0; writes N4_measured.json
N4_verify.py         independent checks (grid-search brackets, bit-identity, emptiness, determinism)
N4_measured.json      8-key document: application / end_user / use_cases / baseline / measured /
                      demo_path / bottom_line / falsifier
N4_verification.json  output of N4_verify.py (13 checks)
N4_application_note.md   this note
```

```
python3 N4_nonclosure.py    # exit 0, writes N4_measured.json, prints a summary
python3 N4_verify.py        # exit 0, 13/13 checks, writes N4_verification.json
```

Both are deterministic: repeated runs produce byte-identical `N4_measured.json`, with empty stderr and exit 0. No hardware, timing, or throughput claims are made or implied.