# Lean 4.36 core proofs (no Mathlib)

Koppa math core claims, in Lean 4.36.0 **core** only (no Mathlib, no `sorry`,
no `axiom`, no `admit`). Each file is self-contained and compiles with `lean`.

## Files

| File | Contents | Key theorems |
|---|---|---|
| `Basic.lean` | Deferred pair `Pair(a,b)`, composition, quotient-rule numerator, quotient state, gauge, `1/t` anchor | `compose_assoc`, `compose_identity`, `qnum_eq`, `quotientState_denom_ne_zero`, `quotientState_resolves`, `fracEq_smul`, `inv_t_derivative_anchor` |
| `ZeroRemainder.lean` | Total division anchor `(a/b, a%b)`, zero divisor, `0/0` | `division_identity`, `anchor_zero`, `quotient_zero_const`, `anchor_zero_injective`, `anchor_zero_ne_of_ne` |
| `ZeroProvenance.lean` | Shared vs independent zero dispatch | `shared_cancels`, `independent_refuses`, `independent_ne_shared`, `tag_matters` |
| `KappaCore.lean` | Consolidated core kappa library: division anchor, anchored value `(q,r,kappa)`, typed zero provenance vs value-keyed conflation, signed zero, non-closure (null direction / min-norm erasure / bracket vs inconsistent) | `divAnchor_identity`, `divAnchor_zero`, `anchor_zero_injective`, `oneOverZero_retains`, `zeroOverZero_ne_oneOverZero`, `oneOverZero_injective`, `kappa_distinguished`, `kappa_recombines`, `shared_cancels`, `independent_ne_shared`, `valueKey_conflates`, `typedKey_distinguishes`, `signed_zero_value_eq`, `signed_zero_typed_distinct`, `recip_zero_distinguishes_signed`, `obs_nul_zero`, `min_norm_erases_true_null`, `bracket_not_point`, `inconsistent_is_empty` |
| `AnchoredState.lean` | A10 anchoring state Cfg (epoch/phase/receipt/receipt_epoch/horizon/prov) with close/extend/reopen/reclose, the `0dx`/`1/0dx`/`0/0dx` theorems and 8 closure laws, epoch monotonicity, A8 determinism, plus a **stigma field** (Stigma: kind closed|boundary, value/(a,b)/kappa, receipt, epoch, fingerprint) and stigma laws (stigma persists across close/extend/reopen/reclose; provenance monotone incl. stigma; fully_closed stamp on a boundary rejected; only fully-closed blocks reopen by default) | reopen_blocked_by_closed_stigma, reopen_not_blocked_by_boundary_stigma, stamp_fully_closed_on_boundary_rejected, stigma_persists_close/extend/reopen/reclose/history, law_provenance_monotone_includes_stigma, reopen_boundaryCfg_ok, a8_determinism |
| `ResolutionAlgebra.lean` | Set-resolution frame S:P(O)->P(X) as an antitone Galois connection with companion T (unit/counit), induced closure operators (sT/tS idempotent), four-state classifier (unconstrained/inconsistent/bracket/determined), and minimal cores vs minimum deletions (core subset but not equal to repair on a 6-observation case) — finite scope | s_antitone, t_antitone, galois, galois_unit, galois_counit, s_union_inter, sT_idempotent, tS_idempotent, core1_ne_repair, repair5_ne_core, core1_repair_distinct |

## Run

```bash
export PATH="$HOME/.elan/bin:$PATH"     # Lean 4.36.0
for f in Basic.lean ZeroRemainder.lean ZeroProvenance.lean KappaCore.lean AnchoredState.lean ResolutionAlgebra.lean; do lean "$f"; done
```

All six exit 0. `#eval` outputs:

```
# Basic.lean
(30, 42)
2

# ZeroRemainder.lean
(0, 1)
(0, 2)
(0, 0)
(2, 1)

# ZeroProvenance.lean
Res.some (3, 7)
Res.none

# KappaCore.lean
(2, 1)
{ q := 0, r := 5, kappa := 0 }
some (3, 7)
none
0
```

# AnchoredState.lean
true
true

# ResolutionAlgebra.lean
false
true
false
true
true
determined
determined
unconstrained
inconsistent

`#eval` meanings: `compose (compose (2,6) (3,1)) (5,7) = (30,42)`;
`qnum 2 6 1 4 = 2`; `anchor 1 0 = (0,1)`, `anchor 2 0 = (0,2)`,
`anchor 0 0 = (0,0)`, `anchor 7 3 = (2,1)`; shared zero resolves to
`some (3,7)`, independent to `none`. KappaCore: `divAnchor 7 3 = (2,1)`,
`oneOverZero 5 0 = {q:=0, r:=5, kappa:=0}`, shared zero -> `some (3,7)`,
independent -> `none`, `obs (1,-1) = 0`. AnchoredState: `reopen_blocked_by_closed_stigma` and `reopen_not_blocked_by_boundary_stigma` both true. ResolutionAlgebra: `consistentB` all_six=false, drop_O5=true, core1=[1,5]=false, singletons [1]/[5]=true; `state3` on {1}/{0}/univ/empty = determined/determined/unconstrained/inconsistent.

## Axiom check

No `sorryAx`. `#print axioms` on a scratch copy shows only core logic
axioms (`propext`, `Quot.sound`); some theorems are axiom-free. There are
no additional assumptions and no `sorry`.

## Scope / limits

- These prove the *algebraic* core: pair monoid, quotient-rule numerator,
  total division anchor, typed zero dispatch, the anchored value `(q,r,kappa)`
  and its core properties (retained / distinguishing / injective / division
  identity / recombination), and non-closure (null direction invisible to the
  observation, min-norm erasing the true null value, bracket non-singleton vs
  inconsistency empty).
- `kappa` has a formal structure and its core properties in `KappaCore.lean`.
  The full A9 transition matrix, A7 recomputation, and RTP remain spec-level
  / Lean-pending; A8 structural rules (with the stigma field) are in `AnchoredState.lean`.
- `ResolutionAlgebra.lean` proves the finite-scope set-resolution frame (Galois
  connection, induced closure operators, four states, core-vs-repair distinctness);
  the general complete-lattice structure is the Mathlib milestone.
- Mathlib is deliberately not used (not present in the environment); the
  proofs use core `Nat`/`Int`, `omega`, `simp`, `decide`, and `rfl`.
