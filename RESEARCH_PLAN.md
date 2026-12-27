# Koppa — research plan (the entire initiative)

**What koppa is:** an **anchoring state** for deferred computation **and** for recomputation as
dynamics change (including time shifting). It is the mechanism that keeps a relationship open and
anchored rather than forcing it to a scalar — `0dx`/`1/0dx` resolves division by zero via the
remainder / anchored differential, retaining the relationship. Alongside it runs the
hashing/`FunctionToken`/"Koppa swap" (seal/verify, fixed handle), which is a distinct additional
mechanism. The guiding discipline is **non-closure mathematics**: resolve only what must be resolved,
retaining the open, deferred, anchored relationship until it must be resolved. This plan covers the
whole initiative: the core math, the stigma/non-closure model, the panels, and the applied threads
(robotics, transforms, set-resolution).

## Where things stand (proven vs spec vs prose)
- **Lean-proven** (core, no `sorry`; axioms only `propext`/`Quot.sound`): deferred-pair monoid;
  quotient-rule numerator identity; total-division identity, zero-divisor anchor `(0,a)`, injectivity
  at zero, `0/0` distinct; shared-vs-independent zero dispatch (`lean/Basic.lean`,
  `ZeroRemainder.lean`, `ZeroProvenance.lean`).
- **Lean-proven — anchoring state + A10** (`lean/AnchoredState.lean`, no `sorry`/`axiom`): the
  anchored state `A = (R, koppa, τ, π, e)` and `0dx`/`1/0dx`/`0/0dx` — the quotient collapses while the
  anchor retains the numerator, `n = 0*0 + n`, `0/0dx` indeterminate and distinct from `n/0dx`,
  `koppa` retained and distinguishing anchors — plus the A10 closure/reopening algebra: the 8 executable
  laws (EXTEND preserves the receipt, duplicate CLOSE is a no-op, REOPEN epoch+1 with retention,
  RECLOSE fresh receipt, CLOSE/REOPEN not inverses, stale reopen rejected, REOPEN-on-OPEN
  undefined, provenance monotone), epoch monotonicity, and A8 determinism.
- **Lean-proven — core koppa library** (`lean/KoppaCore.lean`, no `sorry`/`axiom`): the division
  anchor and its identity/zero/injectivity; the anchored value `(q,r,koppa)` at zero (`1/0dx`
  retains `n`, `0/0dx` indeterminate and distinct, `1/0dx` injective in `n`, `koppa` retained and
  distinguishing, `n = 0*0+n`, recombination `q*d+r = a`); typed zero provenance vs value-keyed
  conflation (shared cancels / independent refuses / value-keyed conflates zeros / typed keys by
  source / signed zero value-equal but sign-distinct / reciprocal sign); and non-closure (the four
  states, a null direction invisible to the observation, min-norm erasing the true null value, a
  bracket being non-singleton vs inconsistency being empty). The Python core `koppa_core/` implements
  the same core and passes 36/36 deterministic checks (8-key JSON).
- **Worked/falsification checks:** `tools/worked_examples.py`, exit 0, 20/20 (division, quotient
  rule, time shift, recomputation, closure laws).
- **Remaining spec-level (Lean pending):** recomputation/time-shift semantics, the full origin-indexed
  `koppa` type and algebra (a structure + core properties are in `lean/KoppaCore.lean`), A7 executable
  recomputation, and the full A9 public-state transition matrix (12 off-diagonal
  transitions). (R-03 was "TO ATTACH"; the anchored-state and A10 derivations are now attached.)
- **Prose contracts (Lean formalization pending):** the structural rules (A8) and
  RTP NP-completeness + PO-1..PO-12 (set-calculus proof artifacts).
- **Prior panel (A–F, koppa × photonic compute):** 6 seats, simulation (no hardware). Cross-seat
  synthesis: the anchor's durable value is **functional** — partial-work avoidance, no-fabrication,
  correct partiality, shift-invariance — and that is what survives end to end: B fold 47–191× gives
  end-to-end 0.9–1.9×; C gives sparse 18.5/32 and dense 4.88/6.32; D earns its keep on
  shift-invariance; etc.
- **Extended panel (A–I, non-closure + the stigma):** 9 seats. Stigma model: a partially-closed result
  + per-scope stigma (kind+taint input fingerprint, **per-sub-scope validation**, **only fully-closed
  blocks by default**, boundaries never block, ⊥ stays open, resume/reopen). Seats: A–F re-sends,
  G partiality/domain, H co-induction/productive, I open systems. Corrections carried: C's dense
  4.88×/6.32× was an invalid harness (dense ~1.11×); D/H trade fingerprint cost for shift-invariance /
  co-induction benefits; B/F keyed on value only and were fixed with kind+taint so entries cannot
  collide; E's modular wrap is total but restricted to its intended domain (fixed); I's halt bug fixed.
- **Applied thread — robotics + transforms** (`robotics-transform-nonclosure/`): R1 perception/state,
  R2 planning/control, R3 SLAM/mapping (Fourier-style transform + stigma; report the boundary/nullity
  instead of fabricating or zero-filling, and resume/recompute on new data); T1 **Stigmal Closure
  Transform (SCT)** — a closure-record transform with a least-fixpoint/exact-solve forward and minimal
  delta; in the fully-closed limit it coincides with the FFT solve, while the closure record extends
  the codomain beyond a fixed orthonormal basis. T2 challenge → **CLSCT/P7** (affine constraint
  families + monotone closure) builds the genuinely-new transform (16 basis vectors vs SCT's 1;
  monotone nullity/energy).
- **Applied thread — set-math resolution** (same repo): S1 set model + closure resolution operator
  (predict the consistent SET, narrow by set inclusion, resolve to a singleton or report ∅); S2
  validation + edge cases + challenger (146/146 monotonicity, brute-force agreement; the invariant is
  **set inclusion** — the feasible set shrinks — with existential projection for occlusion, disjunction
  for disconnected brackets, tolerance-as-observation, and a set that is not injective so attribution/
  cause is a separate question from the set); **S3 extension**: Box×Range circular arc,
  minimal-conflicting-subset/unsat-core, existential projection, disjunction.
- **Applied thread — noise / remainder / actors** (same repo; `panel/KOPPA_NOISE_REMAINDER_PANEL.md`
  + `panel/seats/N1..N5`, simulation/prototype only): N1 noise model + signal/remainder separation
  (`(q,r,koppa)` vs collapsed scalar; `q·d+r` reproduces `dx` to ≤6e-18 while collapse error = remainder
  RMS; `Var(r)` is not a noise meter — saturates at `d²/12`, amplitude-blind — while a first-
  difference estimator tracks the floor and cancels shared noise; collinear → bracket not point;
  cost of discarding `r` grows ~195×). N2 remainder as information carrier (recover the level/offset
  annihilated by differencing — collapse exactly blind, quotient 4.6e-13 vs baseline 0; the estimator
  is OLS+intercept; the gain is representational). N3 attribution to actors via typed zero provenance
  (value-only conflates, stamps attribute — a shared-sum mis-assigns 2 samples; independent zeros
  flagged indeterminate; ambiguous stays bracketed). N4 non-closure / not over-correcting (min-norm
  erases real signal — errors 1.667/0.333/1.337, erased 1.667, zero claimed variance; the open
  report keeps actors bracketed and flags inconsistency by emptiness not width). N5 integrated
  prototype + adversarial edges (matches the good baseline when identifiable, brackets what the
  baseline fabricates, inconsistent on prior/data conflict — but an unmodeled actor fully in the span
  is invisible to residual tests: both it and the baseline fabricate). Cross-seat: koppa's
  contribution here is representational/structural — retention-as-default, typed-provenance
  attribution, honest-open-over-over-correction — not a new estimator that beats OLS/LSQ on
  identifiable data, and not visibility into in-span unmodeled actors (N5 C7 is the falsifier/boundary).

## Edges — documented, proven, described internally
Each edge is recorded with its **internal mechanism** (what happens inside it) and its **verification
status**; none is defined by contrasting it with the surrounding general case. Status labels:
*Lean-proven* = kernel-checked; *prototype-verified* = exit-0 script with named checks/cross-checks;
*spec-level* = Lean formalization pending.

- **The four resolution states, by what each contains internally** (S1/S2, prototype-verified):
  - *Determined* — the intersection collapses to exactly one consistent position. S1 33/33 incl.
    6/6 analytic-vs-grid and the closure laws; S2 narrows 441→121→92→9→1.
  - *Bracket* — two or more consistent positions; the intersection is a proper non-empty set. S1
    bracket {(2,2),(4,4)}; S2 a 3720-pose bracket and a 2-point bracket.
  - *Inconsistent* — the intersection is empty: the observations jointly force a contradiction.
    Internally Res returns ∅, and the minimal-conflict search names the smallest conflicting subset
    (S2 names [1,5]). S1 contradiction E→∅; S2 ∅ + minimal conflict.
  - *Unconstrained* — S(o)=X, the whole space; internally an empty observation gives X and a
    tautology is a no-op. S2 empty obs = X, tautology no-op.
  - Resolving a single point returns its whole consistent set, not a fabricated value — S1
    Res({(3,3)}) returns the segment.
- **Stigma boundaries, by internal behavior** (seats A/B/G, prototype-verified):
  - A boundary never blocks recomputation; only a fully-closed scope blocks. Internally a
    boundary/⊥ stays open and re-resolves, and a fully_closed stamp placed on a boundary is
    rejected. A catches the rejected stamp; B catches a stale sub-scope via per-sub-scope
    validation; G shows partiality/domain (eager aborts, partial retains and re-resolves, ⊥ open,
    fully-closed control).
  - ⊥ (bottom/non-termination) is a valid open state that stays open and never closes — G keeps
    ⊥ open; I works with open systems.
- **Circular-arc edge (Box×Range):** box ∩ disk is the part of the box inside the disk — a circular
  segment/arc, not a rectangle. S3: strip×disk 133/133, small box×disk 43/43 (tangent splits arcs,
  5 endpoints/4 arcs), full disk 625/625, full box 25/25, disjoint 0/0, rim 4/4; 16/16 lattice,
  0 skipped — exact endpoints `(p+q√d)/r` (prototype-verified).
- **Minimal-conflicting-subset / unsat-core:** from an empty intersection, the smallest subset of
  observations still inconsistent. S2 names [1,5]; S3: the 6-observation case has four minimal cores
  [O2,O6],[O3,O6],[O4,O6],[O5,O6] with unique minimum deletion {O6}, and a Helly size-3 core where
  every pair is consistent — core (smallest inconsistent subset) and repair (minimum drop) are
  different questions (prototype-verified).
- **Existential projection for occluded strips:** a pose is consistent if some hidden value works;
  internally quantify out the hidden dimension (keeps the valid strip poses). S2; S3: hidden-y strip
  1281 vs fix-y=0 21 (1260 discarded), 3D free-z 163→21 vs 1 at z=0, plane-determined-z 134 vs 17
  (prototype-verified).
- **Disjunction for disconnected brackets:** a disjunctive observation is a union — S=64 vs a single
  bbox=351, with 32+32=64 exact; conjunction empty; narrowing 1681→64. S2; S3 (prototype-verified).
- **Set-not-injective:** two observations can yield the same consistent set, so attribution/cause is
  a separate question from the set (S2: [O] vs [O,tautology]). Prototype-verified.
- **Tolerance as part of the observation:** the consistent-set size depends on tolerance (1/5/13/29/49
  for tol 0.01→0.20). S2, prototype-verified.
- **"Determined" is relative to the grid's resolution**; continuous exactness is the goal — the
  documented scope of the grid method (S2).
- **Anchoring state + A10 edges (Lean-proven, `lean/AnchoredState.lean`):** the quotient collapses
  while the anchor retains the numerator (`0dx` is a boundary, not a collapsed zero); `0/0dx` is
  indeterminate and distinct from `n/0dx`; `koppa` distinguishes anchors with the same `(q,r)`; EXTEND
  preserves the receipt, duplicate CLOSE emits none, REOPEN increments the epoch once and supersedes
  the old receipt into provenance, RECLOSE emits a fresh receipt, CLOSE/REOPEN are not inverses, a
  stale receipt and REOPEN-on-OPEN are rejected, and provenance/horizon do not move backward.
- **Remainder retention vs collapse (N1/N2, prototype-verified):** `(q,r,koppa)` retains the remainder a
  collapse discards; `q·d+r` reproduces `dx` to ≤6e-18 with collapse error equal to the remainder
  RMS, and the cost of discarding `r` grows (~195×) as the anchor scale grows. `Var(r)` is not a
  noise meter — it saturates at `d²/12`, amplitude-blind, while a first-difference estimator tracks
  the floor and cancels shared noise (differential). A level annihilated by differencing is exactly
  blind to collapse (N2: quotient 4.6e-13 vs collapsed baseline 0); that estimator is OLS+intercept.
- **Typed provenance attributes; value-only keys conflate (N3, prototype-verified):** per-actor
  stamps vs residual values; a shared-sum key (A+B=C) mis-assigns 2 samples, independent zeros must
  be flagged indeterminate not canceled, ambiguous attribution stays bracketed; gain/zero can alias
  (a gain error is absorbable into a zero — attribution to the actor survives, the zero/gain split
  does not).
- **Non-closure beats over-correction (N4, prototype-verified):** min-norm over-corrects the actor
  decomposition (errors 1.667/0.333/1.337, erased 1.667, zero claimed variance on a null direction);
  the honest open report keeps underdetermined actors bracketed and flags inconsistency by emptiness
  not width; Fourier–Motzkin is exact but exponential in null-space dim (demos k≤3, dim≤3).
- **In-span unmodeled actors are invisible to residual tests (N5, prototype-verified):** an unmodeled
  actor whose influence lies in the span of the modeled basis cannot be seen by any residual test —
  both the anchored estimator and the baseline fabricate (N5 C7); outside-basis unmodeled is caught
  (C6), prior/data conflict is reported as inconsistent (C8); on identifiable designs the anchored
  estimator adds non-closure, not accuracy.
- **T1 defects** (P2/P3/M2/M3/S3) remain implementation targets; the **spec-level remainder** —
  the `koppa` type, A7 recomputation, and the full A9 public-state transition matrix — is Lean-pending.

## Open gaps / research targets
- Lean-formalize what remains: the **A9 public-state transition matrix** (12 off-diagonal
  transitions), **A7 recomputation**, the structural rules (A8), and
  RTP NP-completeness + PO-1..12 — the `0dx`/`1/0dx` anchored state, the A10 algebra, and the
  core koppa library (division anchor, koppa properties, typed provenance, non-closure/null/min-norm)
  are done (`lean/AnchoredState.lean`, `lean/KoppaCore.lean`).
- The stigma still needs a place in the calculus (a field of `e`/`π`/a dedicated stigma value) —
  the open calculus question (koppa itself now has a formal structure and core properties in
  `lean/KoppaCore.lean`); **durable stigma** across restart; receipt-as-capability.
- **CLSCT/P7** is a working demonstration; full implementation is the next step; **T1 defects** to fix
  (P2 global per-scope nullity, P3 inconsistency→⊥/stigma, M2/M3 regression tests, tautological S3).
- **Set-resolution**: S3 (Box×Range, minimal-conflicting-subset, existential projection, disjunction);
  continuous exactness / learned sets / scaling are open targets; "determined" is reported relative
  to the grid, with continuous exactness as the goal.
- **Exact-to-zero decrement** in the real `qminsky` crate; **real-processor** large-register
  op-count/clock vs exact eager (measured on hardware); durable stigma.
- **Integration:** how the anchoring state + stigma + set-resolution + transform compose in a runtime,
  and with the photonic compute stack (simulation).
- **N-panel boundary/falsifiers to keep honest:** an unmodeled actor fully in the span (N5 C7) is
  the primary falsifier — no residual test sees it; instrument it with a cross-actor/prior/time-series
  model that could make an in-span influence detectable. Gain/zero gauge separation (N3) and a
  calibrated χ² tail for differenced/non-iid rows (N4) are open. N2's estimator is OLS+intercept —
  position the gain as representational, not accuracy; N1 has no SNR win in a single-actor,
  noise-dominated regime.
- Real-stack exposure of per-sample stamps (active flag, stamped gain, zero-group id, zero type) is
  SPECULATIVE until the fusion/estimation stack exposes them; cost here is representational, not
  wall-time (no throughput claim).

## Landscape survey (2026-12-11) — themes, seams, gaps, and other experiments

Read-only survey of both repos + the four briefs (`LANDSCAPE.md`, `LANDSCAPE_MATH.md`,
`LANDSCAPE_APPLIED.md` in `scratch/koppa-noise/`). Its execution claims were re-verified here:
`tools/worked_examples.py` 20/20 exit 0, all five `lean/*.lean` (incl. `KoppaCore.lean`) compile clean,
`panel/seats/B/*.lean` compile, N1 and N4 deterministic, `N4_verify` 13/13.

Themes: retention-as-default in four guises; typed provenance over value keys (a value-only or
root-only fingerprint is a job-keyed cache in disguise); honest open reporting over min-norm
over-correction; the estimator is not the contribution (N2 is OLS+intercept; N4's min-norm is
correct on the identifiable projection); stigma is cost, not speed, except under partial reuse
(C dense ~1.11×, D ~3×/row, H 0.05× at k=N); each thread names a closure assumption it refuses.

Deepest shared seam — identifiability from the collapse: N2 (differencing annihilates the level),
N3 (a gain error is exactly absorbable into a zero), N5 C7 (an unmodeled actor fully in the span
leaves no residual signature; K and the baseline both fabricate; K's 2SE excludes truth 3/9), and
S2 (the consistent set is not injective, so cause is not identifiable). Any new statistic that
doesn't confront this boundary reproduces C7.

Gaps by area: core (full origin-indexed koppa algebra, anchor arithmetic, order field, discrete↔continuous
anchor law, integrated A5→A9→A10 interpreter); stigma (durable across restart, receipt-as-capability,
DAG propagation, calibrated χ²); transform (full CLSCT, T1 P2/P3/M2/M3/S3, closed-limit equality
measured not proved); set (continuous exactness, Galois connection, scaling); integration (no
end-to-end runtime; mid-term item 7 unbuilt). koppa now has a formal structure and core properties in
`lean/KoppaCore.lean` (built after this survey); E1 below (origin-indexed typed datum / full algebra)
remains.

Other potential experiments (beyond N1–N5), ranked. Math/formalization (E1–E12):
E1 koppa origin-indexed typed datum + anchor arithmetic (closes the biggest core gap); E2 retention
theorem schema (collapse non-injectivity vs anchor separation; verified seed); E3 discrete↔continuous
anchor translation; E4 A9 as a 12-transition inductive with a total step; E5 A7 recomputation as a
Lean function + delta cocycle; E6 substantive A8 (independence from provenance/receipt); E7 RTP as an
anchor trajectory with verifier soundness; E8 set-resolution as a Galois connection/closure operator;
E9 CLSCT (affine constraint families + monotone closure) + partial Plancherel; E10 projective-line /
blow-up structure of the pair; E11 stigma as a first-class calculus field with reuse-soundness and a
stigma lattice; E12 the in-span/out-of-span identifiability theorem (N5 C6/C7 boundary).
Applied (E1–E8): E1 provenance-audited set resolution (certificate: minimal inconsistent core with
provenance, or a projection frontier / minimal resolving set); E2 existential projection in an
incremental estimator; E3 durable stigma / restart-replay runtime engine (persist scope journals with
receipts/epochs/parent hashes, replay after arbitrary kill); E4 full CLSCT + T1 defect fixes
(highest novelty, highest risk); E5 differential/increment sensor with retained remainder and typed
zero provenance; E6 in-span unmodeled actor detection (prior-driven or model-class change; a negative
result is valid); E7 co-inductive partial observation in a streaming loop; E8 3D/continuous
set-resolution hardening.

Ranked cheap first moves: E2 retention schema (verified seed, generalizes the panel's retention claim);
E12 in-span/out-of-span theorem (concrete Lean reflection + prototype seed); E1 koppa full algebra (extends
KoppaCore's structure); then E3 translation and E5 A7+cocycle (small); E4/E7/E11/E9 are larger or
riskier.

## Phased research plan
**Near-term — harden and close gaps**
1. **Lean-formalized** — `lean/AnchoredState.lean` (0dx/1/0dx theorems, 8 A10 laws, epoch
   monotonicity, A8 determinism; no `sorry`/`axiom`). Next: the A9 public-state transition matrix
   and the remaining spec/prose (`koppa` type, A7, structural rules); R-03 attached.
2. T1 defects (P2/P3/M2/M3/S3) fixed in `panel/seats/T1/T1_sct_fixed.py` with regression
   tests + a mutation harness (`T1_fixes_test.py`, 7/7 gates); the original `T1_sct.py` is
   left unmodified as the prototype. Next: complete **CLSCT/P7** (affine constraint families +
   monotone closure) and verify its monotonicity/injectivity behavior.
3. **S3 is complete** (27/27 checks; the four capabilities are measured in the Edges section) — next, replace grid-relative "determined" with continuous exactness.
4. Re-run every seat/script; apply the verification ladder (artifacts exist, exit 0, 8-key JSON,
   re-run, compare to ground truth); consolidate.
5. **N-panel first experiment** (retention-by-default `(q,r,koppa)` estimator + typed-provenance
   attribution + honest open reporting, built on N1–N5): run it on the N5 C1/C2/C6/C8 conditions plus
   a deliberate in-span unmodeled actor (C7), against collapsed-scalar and min-norm baselines,
   measuring erased/attributed quantities (not wall-time). This tests the load-bearing claims cheaply;
   the in-span boundary (C7) is the known falsifier.

**Mid-term — formalize and integrate**
6. ~~Formalize the resolution operator / Galois connection / set-inclusion invariants; place the stigma
   in the calculus (`e`/`π`/a dedicated stigma field); build **durable stigma** (persistence/restart replay).~~ **Done** — see "Done — mid-term item 6" below.
7. Exact-to-zero decrement in the real `qminsky` crate; real-processor large-register op-count/clock
   vs exact eager.
8. Integrate anchoring state + stigma + set-resolution into a runtime prototype (simulation) with the
   photonic compute stack; measure the **functional** differential (partial-work avoidance,
   no-fabrication, correct partiality) on the workload.

**Done — mid-term item 8**
- Integration runtime (`panel/seats/K/K_integration_runtime.py` + K_measured.json + note):
  composes A10 anchoring state (close/extend/reopen/reclose with receipts/epochs/horizon/
  provenance, matching the Lean closure laws), per-scope kind+taint stigma (per-sub-scope
  validation, only-fully-closed-blocks-reopen, boundary/bot rules), and four-state set
  resolution (`koppa_core.nonclosure.classify_2x2`/`four_states_demo`/`min_norm_zero_fiber`)
  where the resolution state drives the A10 phase/stigma kind (determined->CLOSED/closed,
  bracket->BOUNDARY/boundary, inconsistent->INCONSISTENT/inconsistent, unconstrained->OPEN/open).
  Verified: exit 0, byte-stable, 8 keys, all_pass true, 0 mismatches vs the full-recompute
  oracle, 13 scope evaluations avoided of 27 across 9 passes (14 incremental; 1 blocked step
  with 0 work; force-reopen to the same value with an epoch bump); all four resolution states
  observed and matching the reference narrowing and driving the correct A10 phase/kind; all
  A10 laws true; controls fire (value-only key and root-only check fail on forced-equal /
  root-correct-but-stale inputs while kind+taint per-sub-scope succeeds; 1/0 distinct from
  0/0; bot open never blocked/silently closed; fully-closed unchanged blocked with 0 work
  and force-reopen same-value; torn journal line rejected, reconstruction equals full
  recompute, uncommitted update not resurrected). koppa_core imported and used (anchor,
  nonclosure, zeros). Simulation only on a small hand-built workload — no wall-time,
  throughput, speedup, or dense/sparse claim.

**Done — mid-term item 6**
- Resolution operator / Galois connection / set-inclusion (`lean/ResolutionAlgebra.lean`): S:P(O)->P(X)
  antitone with companion T, galois unit/counit, sT/tS idempotent closure operators, four-state
  classifier, and minimal cores subset-but-not-equal-to-minimum-deletions on a 6-observation case
  (core1_ne_repair / repair5_ne_core / core1_repair_distinct; consistentB all_six=false, drop_O5=true,
  core1=false, singletons=true). Finite scope; general lattice is the Mathlib milestone. Axiom-free
  (propext/Quot.sound only). All six lean/*.lean compile exit 0.
- Stigma in the calculus (`lean/AnchoredState.lean`): Cfg gained a `stigma` field (Stigma: kind
  closed|boundary, value/(a,b)/koppa, receipt, epoch, fingerprint); new laws reopen_blocked_by_closed_stigma,
  reopen_not_blocked_by_boundary_stigma, stamp_fully_closed_on_boundary_rejected, stigma_persists_*,
  law_provenance_monotone_includes_stigma, reopen_boundaryCfg_ok; prior 8 closure laws + A8 determinism
  preserved. Axiom-free; file compiles exit 0.
- Durable stigma / restart replay (`panel/seats/J/J_durable_stigma.py` + J_measured.json + note): incremental
  evaluator with per-scope kind+taint stigma on a sparse DAG, append-only journal + atomic snapshot,
  crash/restart/replay; functional differential vs full-recompute oracle and vs a value-only key.
  Verified: exit 0, byte-stable (sha cd4dd49e…), 8 keys, all_pass true, 0 mismatches vs oracle,
  controls fire (value-only key fails on forced-equal inputs = cache-in-disguise while kind+taint
  succeeds; root-only passes while sub-scope stale; 1/0 distinct from 0/0; bot never blocked;
  fully-closed unchanged blocked with 0 work and force-reopen same-value; torn journal line rejected;
  reconstruction equals full recompute from replayed leaves). Simulation only — no wall-time/throughput
  claim; small hand-built DAG.

**Long-term — new repo + build**
9. Stand up **CLSCT** and the **set-resolution predictor** as a new repo with tests (the genuinely-new
   pieces).
10. Compose into the koppa runtime / photonic pipeline; publish the consolidated plan + results;
    iterate on the open questions.

## Recommended next experiments
- **N-panel first experiment** (retention-by-default `(q,r,koppa)` estimator + typed-provenance attribution + honest open reporting, built on N1–N5): run on the N5 C1/C2/C6/C8 conditions plus a deliberate in-span unmodeled actor (C7), against collapsed-scalar and min-norm baselines, measuring erased/attributed quantities (not wall-time). The in-span boundary (C7) is the known falsifier.
- Keep the N-panel falsifiers honest: no SNR win single-actor noise-dominated (N1); estimator is OLS+intercept (N2); in-span unmodeled invisible to residual tests (N5 C7); gain/zero aliasing (N3); Fourier–Motzkin exponential (N4).
- Core koppa library is built (`koppa_core/` 36/36 deterministic checks + `lean/KoppaCore.lean` 27 kernel-checked theorems); wire it into the N-panel first experiment (near-term item 5) so the seats/runtime import the shared anchor/provenance/non-closure core instead of re-deriving it.
- Survey cheap first moves (beyond N1–N5): E2 retention theorem schema (verified seed); E12 in-span/out-of-span identifiability theorem (Lean reflection + prototype seed); E1 koppa full algebra (extends KoppaCore); then E3 translation and E5 A7+cocycle. (E4/E7/E11/E9 larger or riskier.)
- A9 public-state transition matrix + remaining spec/prose (`koppa` type, A7, structural rules); R-03 attached (anchored state + A10 already Lean-proven).
- Complete CLSCT; fix T1 defects.
- Continuous exactness for "determined" (S3 is complete) + CLSCT/T1 defects.
- Durable stigma / restart-replay prototype — **done** (`panel/seats/J`, exit 0 / byte-stable / all controls fire); see "Done — mid-term item 6" below.

## Parent summary
Koppa is an anchoring-state / non-closure math initiative: a Lean-proven core (deferred pairs,
quotient rule, zero provenance, total division, `0/0` distinct), a Lean-proven anchoring state and
A10 closure/reopening algebra (`lean/AnchoredState.lean`: the `0dx`/`1/0dx`/`0/0dx` theorems and
the 8 closure laws, epoch monotonicity, A8 determinism, no `sorry`/`axiom`), prose structural-rule
and RTP contracts, a 9-seat stigma panel, and applied threads in robotics (Fourier-style transform +
stigma), a new transform (SCT close-to-variant, with CLSCT/P7 the path to a genuinely new transform),
and set-math resolution (predict/narrow the consistent set, validate candidates), and a noise/remainder/actors panel (N1–N5: retention-as-default, typed-provenance attribution, non-closure/open-reporting — representational rather than a new estimator, with the in-span unmodeled actor as the boundary/falsifier). The plan: kernel-check
the remaining spec/prose gaps — the A9 transition matrix, `koppa` type, A7, structural rules, RTP
(near-term) — complete CLSCT and fix T1 defects, formalize the resolution operator/stigma and build durable stigma and the integration runtime
(done, items 6 and 8), and stand up CLSCT + set-resolution as a
new repo (long-term). The durable value is functional — partial-work avoidance, no-fabrication,
correct partiality, shift-invariance — measured on the workload.
