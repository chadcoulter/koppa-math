# Lean 4.36 core proofs (no Mathlib)

Koppa math core claims, in Lean 4.36.0 **core** only (no Mathlib, no `sorry`,
no `axiom`, no `admit`). Each file is self-contained and compiles with `lean`.

## Files

| File | Contents | Key theorems |
|---|---|---|
| `Basic.lean` | Deferred pair `Pair(a,b)`, composition, quotient-rule numerator, quotient state, gauge, `1/t` anchor | `compose_assoc`, `compose_identity`, `qnum_eq`, `quotientState_denom_ne_zero`, `quotientState_resolves`, `fracEq_smul`, `inv_t_derivative_anchor` |
| `ZeroRemainder.lean` | Total division anchor `(a/b, a%b)`, zero divisor, `0/0` | `division_identity`, `anchor_zero`, `quotient_zero_const`, `anchor_zero_injective`, `anchor_zero_ne_of_ne` |
| `ZeroProvenance.lean` | Shared vs independent zero dispatch | `shared_cancels`, `independent_refuses`, `independent_ne_shared`, `tag_matters` |

## Run

```bash
export PATH="$HOME/.elan/bin:$PATH"     # Lean 4.36.0
for f in Basic.lean ZeroRemainder.lean ZeroProvenance.lean; do lean "$f"; done
```

All three exit 0. `#eval` outputs:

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
```

`#eval` meanings: `compose (compose (2,6) (3,1)) (5,7) = (30,42)`;
`qnum 2 6 1 4 = 2`; `anchor 1 0 = (0,1)`, `anchor 2 0 = (0,2)`,
`anchor 0 0 = (0,0)`, `anchor 7 3 = (2,1)`; shared zero resolves to
`some (3,7)`, independent to `none`.

## Axiom check

No `sorryAx`. `#print axioms` on a scratch copy shows only core logic
axioms (`propext`, `Quot.sound`); some theorems are axiom-free. There are
no additional assumptions and no `sorry`.

## Scope / limits

- These prove the *algebraic* core: pair monoid, quotient-rule numerator,
  total division anchor, and the typed zero dispatch.
- They do **not** prove a formal `0dx`/`1/0dx` theorem: `κ` has no formal
  type yet. The spec (`../MATH.md`) defines `0dx`/`1/0dx` operationally and
  labels that part as spec-level.
- Mathlib is deliberately not used (not present in the environment); the
  proofs use core `Nat`/`Int`, `omega`, `simp`, and `rfl`.