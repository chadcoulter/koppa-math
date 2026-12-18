import Init

/-!
# Koppa math: the deferred relational pair

Core definitions (no Mathlib; Lean 4.36 core only).

A `Pair` is the unresolved relational state `(a, b)`, standing for `b / a`
when `a ≠ 0`.  Composition is componentwise multiplication; resolution is
on demand and is *not* part of the state.  This file proves the monoid structure, the quotient-rule numerator identity,
gauge invariance, and the `1/t` zero-boundary anchor.

No `axiom`, `sorry`, or `admit`.
-/

/-- Deferred relational pair `(a, b)`, representing `b / a` when `a ≠ 0`. -/
def Pair : Type := Int × Int

/-- Multiplicative composition of unresolved ratios: `(b/a) * (d/c) = (b*d)/(a*c)`. -/
def compose (x y : Pair) : Pair := (x.1 * y.1, x.2 * y.2)

/-- Identity pair: `1 = 1/1`. -/
def identity : Pair := (1, 1)

/-- Composition is associative. -/
theorem compose_assoc (x y z : Pair) :
    compose (compose x y) z = compose x (compose y z) := by
  simp [Pair, compose, Int.mul_assoc]

/-- The identity pair is a two-sided identity. -/
theorem compose_identity (x : Pair) : compose identity x = x ∧ compose x identity = x := by
  cases x with
  | mk a b =>
    constructor <;> simp [Pair, compose, identity]

/-- Cross-multiplied equality of deferred pairs (no division): `a/b = c/d`
is represented by `a*d = c*b` when denominators are nonzero. -/
def FracEq (x y : Pair) : Prop := x.1 * y.2 = y.1 * x.2

/-- Common scaling is value-invariant (gauge): `(a,b)` and `(λa,λb)` are the
same cross-multiplied ratio. This is the formal content of the time-shift
no-dynamics-change case. -/
theorem fracEq_smul (a b lam : Int) : FracEq (a, b) (lam * a, lam * b) := by
  simp [FracEq, Int.mul_comm, Int.mul_left_comm]

/-- The quotient-rule numerator `b'a - b a'` as a computable function,
with `b' = b + db` and `a' = a + da`. -/
def qnum (a b da db : Int) : Int := a * (b + db) - (a + da) * b

/-- It equals the finite-change numerator `a * db - da * b`. -/
theorem qnum_eq (a b da db : Int) :
    qnum a b da db = a * db - da * b := by
  rw [qnum, Int.mul_add, Int.add_mul]
  omega

/-- The quotient-rule state `(a^2, b'a - b a')` has nonzero denominator
exactly when `a ≠ 0`. -/
def quotientState (a b da db : Int) : Pair := (a * a, db * a - b * da)

theorem quotientState_denom_ne_zero (a b da db : Int) (ha : a ≠ 0) :
    (quotientState a b da db).1 ≠ 0 := by
  simpa [quotientState] using ha

/-- The quotient-rule state resolves to the usual quotient-rule derivative
by projection (on demand).  The nonzero-denominator side condition is
carried by `quotientState_denom_ne_zero`. -/
theorem quotientState_resolves (a b da db : Int) :
    (quotientState a b da db).2 / (quotientState a b da db).1
      = (db * a - b * da) / (a * a) := by
  rfl

/-- For `r = 1/t`, the quotient-rule state at `t = d` is `(d², −1)`: the
retained numerator is `−1` at every boundary, including zero. -/
theorem inv_t_derivative_anchor (d : Int) :
    quotientState d 1 1 0 = (d * d, -1) := by
  simp [quotientState]
  rfl

#eval compose (compose (2, 6) (3, 1)) (5, 7)
#eval qnum 2 6 1 4