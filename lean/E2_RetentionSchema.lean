import Init

/-!
# E2 — retention theorem schema: collapse non-injectivity vs anchor separation

The collapsed quotient is not injective: at divisor zero every numerator collapses
to the same quotient (0), and for b > 0 distinct numerators can share a quotient.
The anchored pair (quotient, remainder) is injective in the numerator at zero (the
remainder separates what the quotient collapses), and recombination q*b + r = a
recovers the value. This is the retention schema: collapse discards the remainder;
the anchor keeps it and separates. Kernel-checked, core Lean only (no Mathlib).
-/

def quot (a b : Nat) : Nat := a / b

def anchor (a b : Nat) : Nat × Nat := (a / b, a % b)

/-- The collapsed quotient at divisor zero is constant: every numerator collapses
to the same quotient (0). Collapse is non-injective. -/
theorem quotient_collapses_constant (a c : Nat) : quot a 0 = quot c 0 := by
  simp [quot, Nat.div_zero]

/-- At divisor zero the anchor is (0, a): the quotient collapses, the remainder
retains the numerator. -/
theorem anchorZero (a : Nat) : anchor a 0 = (0, a) := by
  simp [anchor]

/-- The anchored pair at divisor zero is injective in the numerator: the remainder
is what separates the numerators the quotient collapses. -/
theorem anchor_zero_injective {a c : Nat} (h : anchor a 0 = anchor c 0) : a = c := by
  have h' : (0, a) = (0, c) := by rw [anchorZero a, anchorZero c] at h; exact h
  exact congrArg Prod.snd h'

/-- Retention / recombination: the anchor recovers the value, a = (a/b)*b + a%b. -/
theorem anchor_recombines (a b : Nat) :
    (anchor a b).1 * b + (anchor a b).2 = a := by
  simp only [anchor]
  rw [Nat.mul_comm (a / b) b]
  exact Nat.div_add_mod a b

/-- Worked contrast: 1 and 2 collapse to the same quotient 0, but their anchors
differ (the remainder separates them), and the anchors recombine to 1 and 2. -/
example : quot 1 0 = quot 2 0 := rfl
example : anchor 1 0 ≠ anchor 2 0 := by simp [anchor]
example : (anchor 1 0).1 * 0 + (anchor 1 0).2 = 1 := by simp [anchor]
example : (anchor 2 0).1 * 0 + (anchor 2 0).2 = 2 := by simp [anchor]

#eval quot 1 0
#eval quot 7 3
#eval anchor 7 3
