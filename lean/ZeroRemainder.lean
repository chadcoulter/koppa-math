import Init

/-!
# Division by zero via the remainder

The anchoring state at a zero denominator is the division-algorithm pair
`(q, r)` with `a = b * q + r`.  Natural-number division and modulo in Lean
4.36 are *total*: `a / 0 = 0` and `a % 0 = a`.  Hence the canonical anchor
at divisor zero is `(0, a)`, not infinity and not a collapsed undefined.

This file proves:

* the division identity holds for every divisor, including zero;
* the anchor at divisor zero is `(0, a)`;
* the quotient component alone collapses at zero (`1/0 = 2/0 = 0`), while
  the anchored pair is injective in the numerator;
* `0/0` is the distinct pair `(0, 0)`, i.e. the indeterminate anchor.

No `axiom`, `sorry`, or `admit`.
-/

/-- The division-algorithm anchor for `a / b`: `(quotient, remainder)`. -/
def anchor (a b : Nat) : Nat × Nat := (a / b, a % b)

/-- Total division identity, valid also at divisor zero. -/
theorem division_identity (a b : Nat) : a = b * (a / b) + a % b := by
  rw [Nat.div_add_mod]

/-- At divisor zero the canonical quotient is `0` and the remainder is the
dividend. -/
theorem anchor_zero (a : Nat) : anchor a 0 = (0, a) := by
  simp [anchor, Nat.div_zero, Nat.mod_zero]

/-- The quotient component alone is constant at divisor zero. -/
theorem quotient_zero_const (a b : Nat) (hb : b = 0) : a / b = 0 := by
  rw [hb, Nat.div_zero]

/-- The anchored pair is injective in the numerator at divisor zero, while
the quotient is not.  This is the formal content of "the remainder is what
the quotient discards". -/
theorem anchor_zero_injective {a c : Nat} (h : anchor a 0 = anchor c 0) : a = c := by
  have h' : (0, a) = (0, c) := by
    rw [anchor_zero a, anchor_zero c] at h
    exact h
  exact congrArg Prod.snd h'

theorem anchor_zero_ne_of_ne {a c : Nat} (h : a ≠ c) : anchor a 0 ≠ anchor c 0 := by
  intro heq
  exact h (anchor_zero_injective heq)

/-- Worked cases: `1/0` anchors to `(0,1)`, `2/0` to `(0,2)`, `0/0` to
`(0,0)`. -/
example : anchor 1 0 = (0, 1) := anchor_zero 1
example : anchor 2 0 = (0, 2) := anchor_zero 2
example : anchor 0 0 = (0, 0) := anchor_zero 0

/-- The quotients agree at zero; the anchors do not. -/
example : (1 : Nat) / 0 = 2 / 0 := by simp
example : anchor 1 0 ≠ anchor 2 0 := anchor_zero_ne_of_ne (by decide)

/-- `0/0` is distinct from `1/0` as an anchor: the indeterminate zero has
no remainder information. -/
example : anchor 0 0 ≠ anchor 1 0 := anchor_zero_ne_of_ne (by decide)

/-- The remainder is the dividend at zero: `1 % 0 = 1`, `2 % 0 = 2`. -/
example : (1 : Nat) % 0 = 1 := Nat.mod_zero 1
example : (2 : Nat) % 0 = 2 := Nat.mod_zero 2

#eval anchor 1 0
#eval anchor 2 0
#eval anchor 0 0
#eval anchor 7 3