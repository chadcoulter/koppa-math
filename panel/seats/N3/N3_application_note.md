# N3 — Attribution to actors via typed zero provenance + per-actor stamps

**Seat N3 of the Koppa series.** Simulation/prototype only: exact rational arithmetic on a
linear stamped model. No hardware, no throughput, no wall-time, no real-sensor claim.
Deterministic, stdlib-only, exit 0, re-run clean (byte-identical JSON, 27/27 self-checks).

End user: **multi-sensor / multi-actor fusion engineer** — someone combining several sensors
or components into one estimate who must know *which actor* a residual or noise came from,
*which property* (zero offset / gain) to recalibrate or distrust, and must not be handed a
fabricated per-actor number when the stamps cannot separate the actors.

---

## 1. What this is / what it does

A fused measurement is reduced by removing a primary signal, leaving a residual `r`. In this
prototype `r` is a *stamped sum over zero-groups*, not one number:

```
r[t] = Σ_i  a[t][i] · g_i · z_group[i]        (+ per-sample actor noise)

  a[t][i] ∈ {0,1}   per-actor activity stamp: was actor i contributing at t?
  g_i               stamped gain of actor i (signed; negative = reversing)
  z_group[i]        zero offset of the zero-group actor i belongs to
  zero type         shared      → all actors in one group carry ONE common z
                   independent  → each actor carries its own z
```

Three capabilities, each demonstrated by a case:

1. **Attribute a residual to actors, and isolate each actor's property.** When the stamped
   design has full column rank, every zero-group solves exactly and each sample decomposes
   into per-actor contributions that sum back to `r[t]` with zero error (S1, S2, S5, S6a,
   S8-after-exclusion). A shared zero group is *one* unknown and its total is split between
   the actors by their stamped gains (S2: A=250, B=750, sum 1000 = r).
2. **Keep unresolved attribution open instead of forcing a point.** When the stamps cannot
   separate actors, the same machinery returns a closed bracket from a stated plausibility
   range, or an explicit `open`/inconsistent status, and the forced point is computed only
   to be shown next to it — never reported as the answer (S3, S4, S4b, S6b, S9).
3. **Distinguish "zero" from "indeterminate" and from "fault".** `r = 0` can mean a zero
   offset (exclusive stamp), a cancellation of two nonzero offsets (co-active stamp), a
   corrupted sample (flagged inconsistent and excluded), or a stale/unstamped gain (whole
   model inconsistent). The typed zero provenance plus the stamp is what tells these apart
   (S6a vs S6b vs S8 vs S9).

The residual is *not* collapsed to a scalar at any point: the per-sample tuple
`(actor, gain, zero-group, stamp)` is retained, and the zero-type is part of the model
definition because it changes how many unknowns exist.

---

## 2. Standard concept mapping (and where koppa's typing enters)

| Concept | Role here |
|---|---|
| residual / remainder | `r[t]` after the primary signal is removed; the thing to attribute |
| provenance | which actor(s) and which zero-group produced each term, with the stamp that says so |
| zero-boundary datum koppa | the zero offset itself: a collapsed value discards *that* the term exists and where its zero sits |
| shared vs independent zero | number of unknowns: one per zero-group vs one per actor |
| identifiability / rank | full column rank → exact point; rank deficiency → bracket (d = 1 null direction) or open |
| least squares | noisy/over-determined case (S7); reported with max fit residual |
| outlier / inconsistency | sample no zero set explains (S8), or model/stamp mismatch that no small removal fixes (S9) |
| gauge freedom | gain and zero trade off for an actor that enters multiplicatively (§7, edge 7) |

The koppa-specific move is that the **zero type is a typed input, not an assumption**:
`shared` reduces the unknown count and makes co-active data solvable; `independent` keeps
one unknown per actor and can make the same data underdetermined. The engine reports which
regime it is in rather than silently picking one.

---

## 3. Exact formulas

* Model: `r[t] = Σ_i a[t][i] g_i z_group[i]`.
* Design matrix: `M[t][group] = Σ_{i active, group} g_i`.
* Solve: exact Gaussian–Jordan over `fractions.Fraction` (no floating point anywhere in the
  exact cases). Unknowns = zero-groups, not actors.
* Attribution: per sample, `contrib_i = a[t][i] · g_i · z_group[i]`; closure
  `max_t |Σ_i contrib_i − r[t]|`.
* Bracket: with a 1-D nullspace, `z(c) = x0 + B·c`, intersect every group's
  `[LO, HI] = [−1000, 1000]` milli-units on `c`, map back. `LO/HI` are a stated prior,
  not truth; bracket width is a property of that prior plus the stamps.
* Least squares (S7): normal equations in exact rationals, then outlier search that removes
  at most **one** sample for an exact fit; if two removals are needed the case is reported
  `inconsistent` with a "suspected provenance/gain model" note rather than silently
  deleting two samples.
* Inconsistency: no single removal yields an exactly consistent rest → no point, no
  attribution (`n/a`).

---

## 4. Measured results (from `N3_measured.json`; all numbers regenerated by the script)

| Case | Setup | Status | Result |
|---|---|---|---|
| S1 | 12 samples, A/B/C independent zeros, solo + co-active phases | `determined` | zA=400, zB=−200, zC=700 exact; max closure error **0**; 12/12 attribution rows exact |
| S2 | A,B share one zero (zAB=250), C independent (−100); 8 samples incl. solos | `determined` | zAB=250, zC=−100 exact; AB split **A=250, B=750** (sum 1000 = r); closure 0 |
| S3 | A,B independent, always co-active (never solo) | `bracket` | zA∈[−1000,1000], zB∈[−400, 266.67]; truth (400, −200) **inside**; forced point (−200, 0) misses by **600 / 200** |
| S4 | g_A=1, g_B=−1, both z=400, r=0 always | `bracket` | zA,zB∈[−1000,1000]; truth inside; forced (0,0) misses by **400 / 400** |
| S4b | S4 plus separable C (zC=−100) | `bracket` | zC=−100 **exactly**; zA,zB∈[−1000,1000]; forced (0,0,−100) misses 400/400/0 |
| S5 | A+B mixture sums to −200 = C's solo key | `determined` | koppa exact (400, −200, −100); **value-only key mis-assigns t=3,t=4 (A+B → C)**; C key-mean −200 vs truth −100 |
| S6a | A solo, zA=0, r=0 | `determined` | zA=0 exactly; key 0→A; 0 mis-assignments |
| S6b | A,B co-active, g_B=−1, both z=0, r=0 | `bracket` | [−1000,1000] both; forced (0,0) equals truth **by construction** — flagged `forced_point_note`, still not claimed determined |
| S7 | 30 solo samples (10 each), fixed LCG noise in [−1,1) milli-units | `determined_ls` | zA=400.162 (err 0.162), zB=−200.046 (err 0.046), zC=700.049 (err 0.049); max fit residual 2.881 milli-units; 0 flagged |
| S8 | S1 data + one spurious spike +5000 at t=7 (A solo, r=5400) | `determined_excluded` | flags **[7]** and marks that row `n/a (excluded)`, zeros exact again (400, −200, 700), closure 0 on kept samples; **value-only key folds 5400→A and gives A mean 2900** |
| S9 | A's true gain 1→3 at t=6 but stamped 1 throughout | `inconsistent` | no point, no attribution (`n/a`); no one- or two-sample removal yields an exact fit → "not a single bad sample: the stamped model/provenance … does not explain the series" |

Scoring block: 11 cases = 5 `determined` (S1, S2, S5, S6a, S8) + 1 `determined_ls` (S7) +
4 `bracket` (S3, S4, S4b, S6b) + 1 `inconsistent` (S9). `brackets_containing_truth: 4`,
`value_only_key_misassignments_total: 2`, `closure_exact_cases: 5`.
Self-check: **27/27 passed**; re-running produces a byte-identical JSON (sha256 matched) and
exits 0 from any working directory.

`measured` also carries the full per-sample attribution tables (contributions per actor per
sample), the design matrices, ranks, baselines, and the forced points, so every number above
is re-derivable from the JSON.

---

## 5. Baselines (both correct, both named in the brief — not strawmen)

1. **Unattributed residual** — collapse `r[t]` to one series, report a pooled mean, produce
   no per-actor split. Observed: `per_actor_property: null`, `attributed_samples: 0` in every
   case. It cannot answer "which actor", which is the whole question.
2. **Value-only key that conflates** — key each residual by its scalar value, calibrate
   key→actor from solo samples, assign every other sample to whichever actor owns that key.
   Observed failures, measured:
   * S5: the A+B mixture (−200) equals C's solo key, so both mixture samples are assigned
     to C; C's mean residual becomes −200 while its true zero is −100 (a 100-unit conflation).
   * S8: the spike's key 5400 becomes a calibration entry `5400→A`, so the key baseline
     absorbs the fault into A's property (mean 2900) instead of rejecting it.
   * S2: with solo keys present (250→A, 750→B, −200→C), the AB/ABC mixtures (1000, 800) are
     simply **unattributed** — a value-only key has no representation for a shared-zero sum.
   * S1: all six co-active samples are unattributed (their keys are not solo keys).
   What it gets right: solo samples (S6a's `0→A`, S1's three solo keys).

**What koppa adds here vs. what any careful method adds.** Any careful method that is handed
per-actor stamps and a linear model can also do least squares and outlier rejection — S7 and
S8 are standard machinery. What the typed-koppa representation adds in this prototype is:
(a) the zero-type is an explicit model input, so shared vs independent changes the unknown
count *and* the reported status instead of being hidden in a solver choice; (b) the
per-actor stamped decomposition is retained per sample, so attribution survives any later
collapse or aggregation — the value-only baseline shows exactly what that collapse loses (the
active set); (c) non-closure is a first-class result (`bracket` / `open` / `inconsistent`)
with the forced point computed only for contrast, and the bad part quarantined per sub-scope
(one sample in S8, not the whole dataset); (d) the same representation is re-solvable when a
new stamp arrives (an excluded sample, a corrected gain, a late-arriving solo phase), which
is the resume/recompute behaviour rather than a one-shot fit.

---

## 6. Edges: internal mechanism + status (not deficiencies)

1. **Independent vs shared zeros.** Mechanism: unknowns are zero-groups. Shared → 1 unknown,
   co-active residual solvable and split by stamped gains (S2, exact). Independent → 2
   unknowns, 1 equation → 1-D null space → bracket (S3). Status: `determined` vs `bracket`,
   exact vs interval. Same data, different typing, different answer — the typing is doing
   the work.
2. **Exact zero with an exclusive vs co-active stamp.** Mechanism: with a=1, g≠0 the equation
   `a·g·z = 0` pins `z = 0`; with a cancelling partner the equation is `z_A − z_B = 0`,
   which pins neither. Identical `r = 0`, opposite attribution, decided entirely by the stamp
   and the zero type (S6a `determined` zA=0 vs S6b `bracket`). Status: determined vs bracket.
3. **Cancellation: zero residual ≠ zero contribution.** Mechanism: `g_A z_A + g_B z_B = 0`
   with `g_B = −g_A` leaves the unknowns unchanged and the design rank-deficient; `r = 0`
   carries no per-actor information. The forced point (free variables = 0) is (0,0), which
   misses the true 400 by 400 — so it must not be emitted as an answer (S4). Status: bracket
   + forced point shown for contrast only; S6b shows the same structure where the forced point
   coincides with truth, which is why the engine reports a bracket rather than citing the
   coincidence as verification.
4. **Value coincidence / conflation.** Mechanism: the key discards the active set, so a
   mixture and a solo observation with equal values collide (S5, t=3,4). Koppa attributes by
   stamp, so the same two samples resolve to A=400, B=−600. Status: baseline mis-assignment
   counted (2); koppa exact.
5. **Fault vs actor property.** Mechanism: a sample whose residual exceeds the tolerance
   (20 milli-units) under every candidate zero set is flagged and excluded; the rest still
   determine the zeros exactly (S8, flagged [7]). Status: `determined_excluded`, with the
   flagged index recorded. If two or more removals were needed, the case is reported
   `inconsistent` with a provenance-suspect note instead of deleting data quietly (S9 path).
6. **Unstamped gain drift / stale provenance.** Mechanism: one zero per actor cannot explain
   two gain regimes, and no one- or two-sample removal fixes it → inconsistent, no point
   (S9). Status: `inconsistent`, attribution `n/a`. This is the "stigma / partially closed"
   case: the bad scope is the gain provenance, not the whole dataset, and the correct action
   is a re-stamp/recompute, not a fabricated zero set.
7. **Gain/zero gauge aliasing (found while building S9; not separated by this prototype).**
   Mechanism: an actor entering multiplicatively has its gain and its zero trade off exactly —
   doubling A's observed gain is indistinguishable from doubling z_A, so a gain error can be
   absorbed into a zero and still close exactly (an early S9 construction with A gain 1→2
   returned zA=800 with zero closure error). Status: **not separated here**; separating gain
   from zero needs an independent gain reference or a stamped gain change. Consequence for
   the end user: attribution to the *actor* survives this aliasing; the *property* (zero vs
   gain) does not, and the honest report is "actor A's term is determined, its zero/gain
   split is not".
8. **Null space dimension ≥ 2.** Implemented as `open` (no finite vertex enumeration for
   d ≥ 2), but no case in this suite triggers it — every underdetermined case here has d = 1.
   Status: implemented, untriggered. The bracket also inherits the stated prior: widening
   [−1000, 1000] widens every bracket; the bracket is a feasibility interval under a prior,
   not a probability statement.
9. **No statistical noise model in the exact cases.** S7 uses a fixed integer LCG in
   [−1, 1) milli-units, not a fitted σ; "error ~ σ/√N" is stated as a scaling, and the
   measured S7 errors (0.162 / 0.046 / 0.049 milli-units) are what that particular seed
   produced. Status: deterministic simulation, not a noise-model guarantee.

---

## 7. Falsifier (per `N3_measured.json → falsifier`)

The attribution claim is falsified if, under the stated stamped model: (a) a full-rank dataset
yields per-group zeros differing from the generating zeros while closure still holds exactly
(wrong attribution with perfect closure); (b) a shared-zero group is split into two
independent unknowns and still solved exactly (typed provenance not doing the work); (c) an
underdetermined or cancelling case returns a single point as its answer, or a forced point
whose error is small relative to the bracket is presented as determined; (d) the value-only
key baseline assigns a mixture to a non-participating actor on data where stamps would not,
or the unattributed baseline silently produces a per-actor number; or (e) a fault sample is
absorbed into an actor's zero without an inconsistency flag. Any of these on a re-run with
the same inputs would break the claim. Concretely, the load-bearing checks are the 27 self-checks in the script (S1 exact zeros + closed rows, S2 gain split, S3/S4 forced-point
errors, S5's two mis-assignments and C's conflated mean, S6a/S6b status split, S7 sub-milli-
unit errors, S8 flag index [7] + exact recovery + key absorbing 2900, S9 inconsistent with
no point).

---

## 8. Scope, labels, and how to run

* **Simulation/prototype only.** Exact rational arithmetic; no hardware, throughput,
  wall-time, or real-sensor claims. The noise case is a fixed deterministic sequence.
* **SPECULATIVE:** that a real fusion stack would expose per-actor activity stamps and typed
  zero provenance (shared vs independent) at all, and that this representation would survive
  nonlinear/quantization effects. The arithmetic here is proven; the deployment claim is not.
* **Future instrument:** a logging/fusion layer that records, per sample, per actor: active
  flag, stamped gain, zero-group id, and zero type — the four inputs this prototype assumes.
  Without those stamps the attribution problem collapses back to the value-only baseline.
* Run: `python3 N3_attribution.py` → writes `N3_measured.json` next to the script, prints the
  case table and 24 self-check lines, exit 0. Deterministic; re-running regenerates identical
  bytes. No third-party packages (stdlib only; `fractions`, `json`, `os`, `sys`, `itertools`).
* Files: `N3_attribution.py`, `N3_measured.json` (8 keys: `application`, `end_user`,
  `use_cases`, `baseline`, `measured`, `demo_path`, `bottom_line`, `falsifier`).