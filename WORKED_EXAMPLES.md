# Worked examples — raw record

Reproduce with:

```bash
cd /mnt/c/Users/ccoulter/Documents/GitHub/koppa-math
python3 tools/worked_examples.py > /tmp/wx.json   # exit 0
for f in lean/Basic.lean lean/ZeroRemainder.lean lean/ZeroProvenance.lean; do lean "$f"; done
```

Environment: Python 3.14 (standard library only; `fractions.Fraction` for exact
rationals), Lean 4.36.0 core (`elan`), no Mathlib, no numpy/mpmath needed.

---

## 1. Python executable checks (20/20, exit 0)

```
PASS  F1a division_identity_all_a_b_0_39  -- []
PASS  F1b anchor_zero_is_0_a
PASS  F1c quotient_collapses_at_zero
PASS  F1d anchor_separates_numerators
PASS  F1e anchor_zero_injective
PASS  F1f zero_over_zero_is_distinct
PASS  F2a qnum_identity
PASS  F2b derivative_anchor_is_zero_boundary  -- [0, -1]
PASS  F2c derivative_anchor_retains_minus_one
PASS  F2d value_and_derivative_anchors_differ
PASS  F2e quotient_rule_resolves_off_zero
PASS  F3a finite_difference_quotient_identity_3000  -- 0
PASS  F3b time_shift_common_scale_invariance
PASS  F3c recomputation_matches_anchor_plus_delta
PASS  F3d zero_denominator_boundary_anchor
PASS  F4a boundary_anchor_numerator_invariant
PASS  F4b resolution_changes_with_shift
PASS  F5 closure_a10_laws  -- []
PASS  F6a recomputation_deterministic
PASS  F6b anchor_plus_delta_determines_pair
ALL: True N: 20
```

`F3a` exhaustively checks the finite-change quotient identity on 3000 random
exact-integer cases (nonzero denominators); `F1a` checks `a = b*(a/b)+a%b`
for all `0 ≤ a,b < 40`, including `b = 0`. The closure block checks the eight
A10-shaped laws (extend preserves receipt, duplicate CLOSE emits none, REOPEN
needs the active current-epoch receipt, RECLOSE is fresh, CLOSE+REOPEN ≠
identity, stale reopen rejected, REOPEN on OPEN rejected, provenance monotone).

---

## 2. Python worked values (excerpts from `/tmp/wx.json`)

### `1/0`, `2/0`, `0/0`

```json
{
  "1_over_0_anchor": [0, 1],
  "2_over_0_anchor": [0, 2],
  "0_over_0_anchor": [0, 0],
  "note": "quotient component 0 is algorithmic; remainder retains the dividend"
}
```

### Quotient rule / zero boundary (`r = 1/t`)

```json
{
  "value_anchor_1_over_0": [0, 1],
  "derivative_anchor_at_zero": [0, -1],
  "resolved_derivative_off_zero_example": "-1/9",
  "note": "the anchor (0,-1) is the zero-boundary state with retained numerator -1"
}
```

### Recomputation (anchor `(2,6) = 3`, dynamics `b = 6 + 4d`)

```json
{
  "anchor": [2, 6],
  "anchor_value": "3",
  "common_scaling_values": ["3"],
  "genuine_change": {
    "-1": {"pair": [1, 2], "value": "2", "from_anchor_plus_delta": "2"},
    "0":  {"pair": [2, 6], "value": "3", "from_anchor_plus_delta": "3"},
    "1":  {"pair": [3, 10], "value": "10/3", "from_anchor_plus_delta": "10/3"},
    "2":  {"pair": [4, 14], "value": "7/2", "from_anchor_plus_delta": "7/2"},
    "5":  {"pair": [7, 26], "value": "26/7", "from_anchor_plus_delta": "26/7"},
    "-2": {"pair": [0, -2], "value": null, "from_anchor_plus_delta": null,
           "note": "zero denominator: retained zero-boundary anchor (0,-2)"}
  },
  "note": "anchor + deltas -> new pair; exact, no eager resolution of the whole chain"
}
```

### Time shift of the zero boundary

```json
{
  "boundary_anchor_at_zero": [0, -1],
  "shifted": {
    "-3": {"pair": [9, -1], "value": "-1/9"},
    "-1": {"pair": [1, -1], "value": "-1"},
    "2":  {"pair": [4, -1], "value": "-1/4"},
    "5":  {"pair": [25, -1], "value": "-1/25"}
  },
  "note": "retained numerator -1 is invariant; the resolved value tracks the shift"
}
```

### Closure / reopening mini-model (8/8 true)

```json
{
  "extend_preserves_receipt": true,
  "duplicate_close_no_new_receipt": true,
  "reopen_epoch_and_retention": true,
  "reclose_fresh_receipt": true,
  "close_reopen_not_inverse": true,
  "stale_reopen_rejected": true,
  "provenance_monotone": true,
  "reopen_on_open_rejected": true
}
```

---

## 3. Lean 4.36 core (no Mathlib) — compile and `#eval` log

`lean/Basic.lean` (exit 0):

```
(30, 42)
2
```

`lean/ZeroRemainder.lean` (exit 0):

```
(0, 1)
(0, 2)
(0, 0)
(2, 1)
```

`lean/ZeroProvenance.lean` (exit 0):

```
Res.some (3, 7)
Res.none
```

Theorems in `Basic.lean`: `compose_assoc`, `compose_identity`, `qnum_eq`,
`quotientState_denom_ne_zero`, `quotientState_resolves`, `fracEq_smul`
(common scaling is cross-multiplication-equal), and
`inv_t_derivative_anchor` (`Q(d,1,1,0) = (d²,−1)`).

Theorems in `ZeroRemainder.lean`: `division_identity`, `anchor_zero`,
`quotient_zero_const`, `anchor_zero_injective`, `anchor_zero_ne_of_ne`,
plus `example` checks for `(0,1)`, `(0,2)`, `(0,0)`, `1/0 ≠ 2/0` as anchors,
and `0/0 ≠ 1/0`.

Theorems in `ZeroProvenance.lean`: `shared_cancels`, `independent_refuses`,
`independent_ne_shared`, `tag_matters`.

No `axiom`, `sorry`, or `admit` occurs in any file (grep-verified).

`#print axioms` (appended in a scratch copy) results:

```
Basic.lean
  compose_assoc                 depends on [propext]
  compose_identity              depends on [propext]
  qnum_eq                       depends on [propext, Quot.sound]
  quotientState_denom_ne_zero   depends on [propext]
  quotientState_resolves        does not depend on any axioms

ZeroRemainder.lean
  division_identity             depends on [propext]
  anchor_zero                   depends on [propext]
  quotient_zero_const           depends on [propext]
  anchor_zero_injective         depends on [propext]
  anchor_zero_ne_of_ne          depends on [propext]

ZeroProvenance.lean
  shared_cancels                does not depend on any axioms
  independent_refuses           does not depend on any axioms
  independent_ne_shared         depends on [propext]
  tag_matters                   does not depend on any axioms
```

`propext` and `Quot.sound` are core Lean logic axioms, not additional
assumptions introduced by these proofs; there is no `sorryAx`.

---

## 4. What the record does and does not show

Shows:

- the total division anchor is `(0,a)` at divisor zero and is injective in
  the numerator, while the quotient is constant;
- the quotient-rule numerator identity and the `(0,−1)` derivative anchor
  for `1/t` at zero;
- exact recomputation from anchor + deltas, including the zero-denominator
  boundary case `(0,−2)`;
- time shift preserves the retained numerator while the value tracks `−1/d²`;
- an A10-shaped closure/reopen model satisfies its eight stated laws.

Does not show:

- a machine-checked theorem named `1/0dx = ...` (no such formal object/type
  for `koppa` exists yet);
- a proof that the Set Calculus A8/A9/A10 prose contracts are correct (the
  mini-model only checks the eight implemented laws);
- any RTP theorem about ratios or `1/0` (RTP is graph/reconciliation; R-03
  was "TO ATTACH");
- any compression or performance claim (the anchor is not compressed; bits
  grow roughly linearly).