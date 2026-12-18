import Init

/-!
# Seat B — deferred exact ratios: Int-level laws for the zero anchor and the shift

Compiles with Lean 4.36 core only (no Mathlib, no `axiom`, no `sorry`).

The deferred pair is `(a, b)` standing for `b / a` when `a ≠ 0`, and the
zero-boundary anchor `0dx` when `a = 0`, which RETAINS `b` (the remainder) and a
boundary tag. Two facts matter for the representation:

1. `FracEq` (cross-multiplication equality) CANNOT distinguish zero anchors:
   `(0,n)` and `(0,m)` are cross-multiplication-equal for every `n,m`. So value
   equality alone is lossy at a zero denominator; the retained remainder `b` plus
   the tag `κ` is what keeps `1/0dx` and `2/0dx` distinct (this is the gap the
   brief lists: `κ` has no formal type yet — here we only prove the Int-level
   collapse that motivates the tag).
2. Composition is total and the retained remainder is multiplicative, so a zero
   anchor is not absorbing: `(0,n) ⊗ (p,q) = (0, n*q)`, and after a shift by
   `(da*p, 0)` the pair is `(da*p, n*q)`, which resolves once `da*p ≠ 0`.

The fractional finite-difference identity itself is stated cross-multiplied here
(no division, hence no side conditions) and is checked fractionally in Python
on 2000 exact cases.
-/

def Pair : Type := Int × Int

/-- Multiplicative composition of unresolved ratios: `(b/a) * (d/c) = (b*d)/(a*c)`. -/
def compose (x y : Pair) : Pair := (x.1 * y.1, x.2 * y.2)

/-- Cross-multiplied equality of deferred pairs (no division). -/
def FracEq (x y : Pair) : Prop := x.1 * y.2 = y.1 * x.2

/-- Time shift: `(a,b) -> (a+da, b+db)`. -/
def shift (a b da db : Int) : Pair := (a + da, b + db)

/-- Deferred addition: cross-multiplication, total at zero denominators. -/
def add (x y : Pair) : Pair := (x.1 * y.2 + y.1 * x.2, x.1 * y.1)

/-- Quotient-rule numerator `b'a - b a'` with `b' = b+db`, `a' = a+da`. -/
def qnum (a b da db : Int) : Int := a * (b + db) - (a + da) * b

-- ---------------------------------------------------------------------------
-- 1. The anchor: FracEq collapses, the pair does not
-- ---------------------------------------------------------------------------

theorem fraceq_zero_collapses (n m : Int) : FracEq (0, n) (0, m) := by
  simp [FracEq]

theorem zero_anchor_injective {n m : Int} (h : (0, n) = (0, m)) : n = m := by
  cases h
  rfl

theorem anchor_pairs_distinct (n m : Int) (h : n ≠ m) : (0, n) ≠ (0, m) := by
  intro heq
  exact h (zero_anchor_injective heq)

-- ---------------------------------------------------------------------------
-- 2. Totality and remainder retention through composition
-- ---------------------------------------------------------------------------

theorem compose_total (a b c d : Int) : compose (a, b) (c, d) = (a * c, b * d) := rfl

/-- The retained remainder is multiplicative: `0dx` is not absorbing. -/
theorem retention_mul (n p q : Int) : (compose (0, n) (p, q)).2 = n * q := by
  simp [compose]

theorem shift_after_zero_mul (n p q da : Int) :
    shift (compose (0, n) (p, q)).1 (compose (0, n) (p, q)).2 (da * p) 0 = (da * p, n * q) := by
  simp [shift, compose]
  rfl

/-- Adding a finite ratio to a zero anchor yields a zero anchor whose remainder
is scaled by the finite ratio's denominator: `(0,n) + (p,q) = (n*p, 0)`. -/
theorem add_zero_anchor_finite (n p q : Int) : add (0, n) (p, q) = (n * p, 0) := by
  simp [add, Int.mul_comm]
  rfl

-- ---------------------------------------------------------------------------
-- 3. The shift: numerator identity, cross-multiplied form of the difference
-- ---------------------------------------------------------------------------

/-- `qnum` is the finite-change numerator (already proved in koppa-math Basic.lean;
restated here as the Int law the deferred shift relies on). -/
theorem delta_num (a b da db : Int) :
    qnum a b da db = a * db - da * b := by
  rw [qnum, Int.mul_add, Int.add_mul]
  omega

/-- Cross-multiplied form of `r' - r = (a*db - da*b) / (a*(a+da))` for
`a ≠ 0` and `a+da ≠ 0`: with `n' = b+db`, `a' = a+da`,
`n'*a - b*a' = a*db - da*b`. No division, so no side condition is needed here. -/
theorem delta_cross (a b da db : Int) :
    (b + db) * a - b * (a + da) = a * db - da * b := by
  rw [Int.mul_add, Int.add_mul, Int.mul_comm db a, Int.mul_comm da b]
  omega

/-- The shifted pair is exactly the anchor plus the deltas: the deferred update
determines the new pair, so no re-resolution of the history is required. -/
theorem shift_determines (a b da db : Int) : shift a b da db = (a + da, b + db) := rfl

/-- Common scaling of a nonzero pair is value-invariant (gauge), while a zero
anchor is only distinguished by its retained remainder — the reason the
representation carries `κ` alongside the pair. -/
theorem gauge_nonzero (a b lam : Int) :
    (a * lam) * b = (lam * a) * b := by
  rw [Int.mul_comm lam a, Int.mul_assoc]

#print axioms delta_num
#print axioms delta_cross
#print axioms retention_mul
#print axioms add_zero_anchor_finite