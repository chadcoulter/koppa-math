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
3. Finish **S3** (Box×Range, minimal-conflicting-subset, existential projection, disjunction) and
   replace grid-relative "determined" with continuous exactness.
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
- S3 extension (building) + continuous exactness for "determined."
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
