# koppa math — project notes

## The point (per Chad, 2026-12-11)
Koppa is an **anchoring state** for deferred computation **and** for recomputation
as dynamics change — including **time shifting**. It is **not just a hashing
algorithm**. Intended uses include **division by zero via the remainder**.

The hashing / `FunctionToken` / "Koppa swap" (`seal`/`verify`, fixed handle) is a
side mechanism. Prior packaging over-emphasized it and the actual math got lost
in it. This project is about the math.

## The actual math already in koppa-0.1.1 (anchors — NOT the hashing)
Source: `/mnt/c/Users/ccoulter/Koppa_Libraries/koppa-0.1.1/koppa/`

- `Ratio` = deferred relational state `(a, b)`; resolved `r = b/a` **on demand**.
  Quotient rule: `d(b/a) = (b'a − b a') / a²` → new state `(a², b'a − b a')`.
  Composition is multiplicative & associative; harmonic addition
  `Q_m + Q_n = Q_mn/(m+n)`. Nothing resolves eagerly.
- `SP` (scaled pair) and `ProjPair(SP, z, zero_tag)` carry **zero provenance**:
  shared-zero cancellation `0·U / 0·V = U/V` is valid only for a *shared* zero;
  independent zeros are `INDETERMINATE_0_0`. (`koppa/inference.py:241+`)
- **Zero Resolution Principle**: `Ϙ = dx|_{t=0}` — retain the originating
  differential state at the zero boundary; distinguish a true zero from a state
  whose unresolved relationships were prematurely collapsed to zero.
- `DeferredChain`, `LazyRelational`, prefix scans, deferred HMM inference — all
  deferred-resolution structures.

## Scope boundary for this project
- IN scope: the anchoring-state mathematics — deferred computation,
  recomputation as dynamics change (incl. time shifting), and division by zero
  via the remainder — built on the 0.1.1 structures above.
- OUT of scope (for now): the hashing / token-sealing / "Koppa swap". Treat it
  as a separate concern; do not let it re-colonize the math.

## Working seeds for the scientist (infer intended meaning; do not demand formal specs)
1. What exactly is an "anchoring state" (vs a deferred value)? What must it
   retain so it can be *recomputed* later?
2. Recomputation as dynamics change: when the dynamics/parameters shift (or time
   shifts), how does the anchor re-resolve without losing the originating state?
   Formalize the time-shift / recomputation relation.
3. Division by zero **via the remainder**: worked case (e.g. `1/0`) as an anchored
   deferred state resolved through the remainder / zero-provenance, not as
   undefined/infinity. Relate to `ProjPair` zero provenance and `Ϙ = dx|_{t=0}`.
4. Falsifiable claims: state what would prove the structure wrong; prefer Lean
   proofs for core claims where feasible.
5. Ground in the real 0.1.1 code/math; do not invent a new calculus unless
   justified. Report what is known, what is missing, and the best-supported
   reading.

## Links
- Prior art: `Koppa_Libraries/koppa-0.1.1` (math in `koppa/`, proofs in `lean4/`).
- Skill: `koppa-function-token-sealing` (APIs/scans/Lean panel) — for grounding.

## Math project status (2026-12-11)

Incorporated the REDSigm theory: `0dx` = anchored zero-boundary state that
retains the originating differential/remainder (not a collapsed zero);
`1/0dx` = reciprocal resolution through that anchored remainder. Grounded in
the local set-calculus core (`RESOLUTION_TRANSITION_PROBLEM.md`,
`RESOLUTION_TRANSITION_SEMANTICS.md`, `ANCHOR_FOUNDATIONAL_SPACE.md`,
`CLOSURE_REOPENING_ALGEBRA.md`, `STRUCTURAL_PROOF_RULES.md`,
`TRANSFORM_SEMANTICS.md`) and the RTP proof artifacts (PO-1..PO-12 reported
PASS; markdown proof artifacts, not machine-checked).

Artifacts in this repo:
- `MATH.md` — spec: anchor `(R,κ,τ,π,e)`, `0dx`/`1/0dx`, axioms, worked
  examples W1–W5, falsifiable claims F1–F9, RTP status, known/missing.
- `lean/Basic.lean`, `lean/ZeroRemainder.lean`,
  `lean/ZeroProvenance.lean` — Lean 4.36 core proofs (no Mathlib/sorry).
- `tools/worked_examples.py` — 20 executable checks (division anchor,
  quotient rule, time shift, recomputation, A10-shaped closure laws).
- `WORKED_EXAMPLES.md` — raw outputs and `#print axioms` record.

Out of scope: hashing/`FunctionToken`/fixed-handle sealing (side mechanism).
Note: `koppa/token.py` calls a digest integer a "remainder"; that is not the
algebraic remainder used here.
