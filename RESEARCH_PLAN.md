# Koppa — research plan (the entire initiative)

**What koppa is:** an **anchoring state** for deferred computation **and** for recomputation as
dynamics change (including time shifting) — not just a hashing algorithm. `0dx`/`1/0dx` = division
by zero via the remainder / anchored differential, retaining the relationship rather than collapsing
it. The core idea is **non-closure mathematics**: the open, deferred, anchored relationship is **not
required to resolve/close into a scalar**; "resolve only what must be resolved." The
hashing/`FunctionToken`/"Koppa swap" (seal/verify, fixed handle) is a side mechanism. This plan covers
the whole initiative: the core math, the stigma/non-closure model, the panels, and the applied threads
(robotics, transforms, set-resolution).

## Where things stand (proven vs spec vs markdown)
- **Lean-proven** (core, no `sorry`; axioms only `propext`/`Quot.sound`): deferred-pair monoid;
  quotient-rule numerator identity; total-division identity, zero-divisor anchor `(0,a)`, injectivity
  at zero, `0/0` distinct; shared-vs-independent zero dispatch (`lean/Basic.lean`,
  `ZeroRemainder.lean`, `ZeroProvenance.lean`).
- **Worked/falsification checks:** `tools/worked_examples.py`, exit 0, 20/20 (division, quotient
  rule, time shift, recomputation, closure laws).
- **Spec-level proposal** (new in-repo, **not** kernel-checked): `0dx`/`1/0dx` as an anchored state;
  recomputation/time-shift semantics; link to A9/A10. (R-03 was "TO ATTACH".)
- **Markdown/prose contracts, not kernel-checked:** closure/reopening algebra (A8/A9/A10), transition
  matrix, structural rules; RTP NP-completeness + PO-1..PO-12 (set-calculus proof artifacts).
- **Prior panel (A–F, koppa × photonic compute):** 6 seats, simulation not hardware. Cross-seat
  synthesis: the anchor's durable differential is **functional, not universal throughput** — B fold
  47–191× → end-to-end 0.9–1.9×; C sparse 18.5/32, dense 4.88/6.32; D not a speed advantage;
  etc.
- **Extended panel (A–I, non-closure + the stigma):** 9 seats. Stigma model: partially-closed result
  + per-scope stigma (kind+taint input fingerprint, **per-sub-scope validation**, **only fully-closed
  blocks by default**, boundaries never block, ⊥ stays open, resume/reopen). Seats: A–F re-sends,
  G partiality/domain, H co-induction/productive, I open systems. Corrections carried: C dense
  4.88×/6.32× **withdrawn** (invalid harness; dense ~1.11×); D/H **not a wall-time win** (fingerprint
  cost); B/F **value-only key = cache in disguise** (fixed with kind+taint); E modular wrap is
  total-but-wrong-domain, not an open boundary; I halt bug fixed.
- **Applied thread — robotics + transforms** (`robotics-transform-nonclosure/`): R1 perception/state,
  R2 planning/control, R3 SLAM/mapping (Fourier-style transform + stigma; stop fabrication/zero-fill,
  report boundary/nullity, resume/recompute); T1 **Stigmal Closure Transform (SCT)** — close-to-variant
  with minimal delta, **not reduces-to-Fourier** (equals the FFT solve only in the fully-closed limit);
  T2 challenge → **CLSCT/P7** (affine constraint families + monotone closure) is the path to
  **genuinely new** (16 basis vectors vs SCT's 1; monotone nullity/energy).
- **Applied thread — set-math resolution** (same repo): S1 set model + closure resolution operator
  (predict the consistent SET, narrow by set inclusion, resolve to singleton / report ∅); S2 validation
  + edge cases + challenger (146/146 monotonicity, brute-force agreement; refinements: set inclusion
  not cost monotonicity, existential projection for occlusion, disjunction for disconnected brackets,
  tolerance-as-observation, set-not-injective so cause/attribution isn't identifiable from the set);
  **S3 extension (in progress)**: Box×Range circular arc, minimal-conflicting-subset/unsat-core,
  existential projection, disjunction.

## Open gaps / research targets
- Formalize in Lean what is currently spec-level or markdown: the `0dx`/`1/0dx` anchored state
  (attach R-03), the closure/reopening algebra A8/A9/A10 + transition matrix/structural rules, and
  RTP NP-completeness + PO-1..12. Move proposal/prose → kernel-checked.
- `κ` has no formal type; the stigma is a **sidecar** (not in `e`/`π`/a separate field) — the open
  calculus question; **durable stigma** across restart; receipt-as-capability.
- **CLSCT/P7** is a demonstration, not a full implementation; **T1 defects** to fix (P2 global per-scope
  nullity, P3 inconsistency→⊥/stigma, M2/M3 regression tests, tautological S3).
- **Set-resolution**: S3 (Box×Range, minimal-conflicting-subset, existential projection, disjunction);
  continuous exactness / learned sets / scaling are SPECULATIVE; grid-relative "determined" is a
  reported limitation.
- **Exact-to-zero decrement** in the real `qminsky` crate; **real-processor** large-register
  op-count/clock vs exact eager (no hardware claims until then); durable stigma.
- **Integration:** how the anchoring state + stigma + set-resolution + transform compose in a runtime,
  and with the photonic compute stack (simulation).

## Phased research plan
**Near-term — harden and close gaps**
1. Lean-formalize the spec-level `0dx`/`1/0dx` anchored state and A8/A10 closure/reopening +
   transition matrix; kernel-check what is currently proposal/prose (attach R-03).
2. Fix T1 defects (P2/P3/M2/M3/S3); complete **CLSCT/P7** (affine constraint families + monotone
   closure) and verify its monotonicity/injectivity limits.
3. Finish **S3** (Box×Range, minimal-conflicting-subset, existential projection, disjunction) and
   resolve grid-relative "determined" via continuous exactness.
4. Re-run every seat/script; apply the verification ladder (artifacts exist, exit 0, 8-key JSON,
   re-run, compare to ground truth); consolidate.

**Mid-term — formalize and integrate**
5. Formalize the resolution operator / Galois connection / set-inclusion invariants; place the stigma
   in the calculus (`e`/`π`/separate field); build **durable stigma** (persistence/restart replay).
6. Exact-to-zero decrement in the real `qminsky` crate; real-processor large-register op-count/clock
   vs exact eager.
7. Integrate anchoring state + stigma + set-resolution into a runtime prototype (simulation) with the
   photonic compute stack; measure the **functional** differential (not universal throughput).

**Long-term — new repo + build**
8. Stand up **CLSCT** and the **set-resolution predictor** as a new repo with tests (they are the
   genuinely-new pieces).
9. Compose into the koppa runtime / photonic pipeline; publish the consolidated plan + results;
   iterate on the open questions.

## Recommended next experiments
- Lean formalization of `0dx`/`1/0dx` + A8/A10 (attach R-03).
- Complete CLSCT; fix T1 defects.
- S3 extension (building) + continuous exactness for "determined."
- Durable stigma / restart-replay prototype.

## Parent summary
Koppa is an anchoring-state / non-closure math initiative: a Lean-proven core (deferred pairs,
quotient rule, zero provenance, total division, `0/0` distinct), a spec-level `0dx`/`1/0dx` proposal
not yet kernel-checked, markdown-only closure/reopening and RTP contracts, a 9-seat stigma panel, and
applied threads in robotics (Fourier-style transform + stigma), a new transform (SCT close-to-variant,
with CLSCT/P7 the path to genuinely new), and set-math resolution (predict/narrow the consistent set,
validate candidates). The plan: kernel-check the spec/markdown gaps (near-term), complete CLSCT and
S3 and fix T1 defects, then formalize the resolution operator/stigma/durable-stigma and integrate into
a simulated runtime, and stand up CLSCT + set-resolution as a new repo. The durable value is
functional (partial-work avoidance, no-fabrication, correct partiality), not universal throughput.
