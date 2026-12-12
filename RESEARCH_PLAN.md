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
- **Worked/falsification checks:** `tools/worked_examples.py`, exit 0, 20/20 (division, quotient
  rule, time shift, recomputation, closure laws).
- **Spec-level (new in-repo, Lean formalization pending):** `0dx`/`1/0dx` as an anchored state;
  recomputation/time-shift semantics; link to A9/A10. (R-03 was "TO ATTACH".)
- **Prose contracts (Lean formalization pending):** closure/reopening algebra (A8/A9/A10), transition
  matrix, structural rules; RTP NP-completeness + PO-1..PO-12 (set-calculus proof artifacts).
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
- **T1 defects** (P2/P3/M2/M3/S3) and the **spec-level `0dx`/`1/0dx`** (Lean-pending) are documented
  open with their status: T1 defects are implementation targets; `0dx`/`1/0dx` needs Lean formalization.

## Open gaps / research targets
- Formalize in Lean the spec-level and prose pieces: the `0dx`/`1/0dx` anchored state (attach R-03),
  the closure/reopening algebra A8/A9/A10 + transition matrix/structural rules, and
  RTP NP-completeness + PO-1..12 — moving them from proposal/prose to kernel-checked.
- `κ` needs a formal type, and the stigma needs a place in the calculus (a field of `e`/`π`/a
  dedicated stigma value) — the open calculus question; **durable stigma** across restart;
  receipt-as-capability.
- **CLSCT/P7** is a working demonstration; full implementation is the next step; **T1 defects** to fix
  (P2 global per-scope nullity, P3 inconsistency→⊥/stigma, M2/M3 regression tests, tautological S3).
- **Set-resolution**: S3 (Box×Range, minimal-conflicting-subset, existential projection, disjunction);
  continuous exactness / learned sets / scaling are open targets; "determined" is reported relative
  to the grid, with continuous exactness as the goal.
- **Exact-to-zero decrement** in the real `qminsky` crate; **real-processor** large-register
  op-count/clock vs exact eager (measured on hardware); durable stigma.
- **Integration:** how the anchoring state + stigma + set-resolution + transform compose in a runtime,
  and with the photonic compute stack (simulation).

## Phased research plan
**Near-term — harden and close gaps**
1. Lean-formalize the spec-level `0dx`/`1/0dx` anchored state and A8/A10 closure/reopening +
   transition matrix; attach R-03 and move proposal/prose to kernel-checked.
2. Fix T1 defects (P2/P3/M2/M3/S3); complete **CLSCT/P7** (affine constraint families + monotone
   closure) and verify its monotonicity/injectivity behavior.
3. **S3 is complete** (27/27 checks; the four capabilities are measured in the Edges section) — next, replace grid-relative "determined" with continuous exactness.
4. Re-run every seat/script; apply the verification ladder (artifacts exist, exit 0, 8-key JSON,
   re-run, compare to ground truth); consolidate.

**Mid-term — formalize and integrate**
5. Formalize the resolution operator / Galois connection / set-inclusion invariants; place the stigma
   in the calculus (`e`/`π`/a dedicated stigma field); build **durable stigma** (persistence/restart replay).
6. Exact-to-zero decrement in the real `qminsky` crate; real-processor large-register op-count/clock
   vs exact eager.
7. Integrate anchoring state + stigma + set-resolution into a runtime prototype (simulation) with the
   photonic compute stack; measure the **functional** differential (partial-work avoidance,
   no-fabrication, correct partiality) on the workload.

**Long-term — new repo + build**
8. Stand up **CLSCT** and the **set-resolution predictor** as a new repo with tests (the genuinely-new
   pieces).
9. Compose into the koppa runtime / photonic pipeline; publish the consolidated plan + results;
   iterate on the open questions.

## Recommended next experiments
- Lean formalization of `0dx`/`1/0dx` + A8/A10 (attach R-03).
- Complete CLSCT; fix T1 defects.
- Continuous exactness for "determined" (S3 is complete) + CLSCT/T1 defects.
- Durable stigma / restart-replay prototype.

## Parent summary
Koppa is an anchoring-state / non-closure math initiative: a Lean-proven core (deferred pairs,
quotient rule, zero provenance, total division, `0/0` distinct), a spec-level `0dx`/`1/0dx` anchored
state awaiting Lean formalization, prose closure/reopening and RTP contracts, a 9-seat stigma panel,
and applied threads in robotics (Fourier-style transform + stigma), a new transform (SCT close-to-variant,
with CLSCT/P7 the path to a genuinely new transform), and set-math resolution (predict/narrow the
consistent set, validate candidates). The plan: kernel-check the spec/prose gaps (near-term), complete
CLSCT and S3 and fix T1 defects, then formalize the resolution operator/stigma/durable-stigma and
integrate into a simulated runtime, and stand up CLSCT + set-resolution as a new repo. The durable
value is functional — partial-work avoidance, no-fabrication, correct partiality, shift-invariance —
measured on the workload.
