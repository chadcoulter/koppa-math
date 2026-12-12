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

## Run

```bash
export PATH="$HOME/.elan/bin:$PATH"     # Lean 4.36.0
for f in Basic.lean ZeroRemainder.lean ZeroProvenance.lean KappaCore.lean; do lean "$f"; done
```

All four exit 0. `#eval` outputs:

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

`#eval` meanings: `compose (compose (2,6) (3,1)) (5,7) = (30,42)`;
`qnum 2 6 1 4 = 2`; `anchor 1 0 = (0,1)`, `anchor 2 0 = (0,2)`,
`anchor 0 0 = (0,0)`, `anchor 7 3 = (2,1)`; shared zero resolves to
`some (3,7)`, independent to `none`. KappaCore: `divAnchor 7 3 = (2,1)`,
`oneOverZero 5 0 = {q:=0, r:=5, kappa:=0}`, shared zero -> `some (3,7)`,
independent -> `none`, `obs (1,-1) = 0`.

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
  The full A9 transition matrix, A7 recomputation, A8 structural rules, and RTP
  remain spec-level / Lean-pending.
- Mathlib is deliberately not used (not present in the environment); the
  proofs use core `Nat`/`Int`, `omega`, `simp`, `decide`, and `rfl`.
