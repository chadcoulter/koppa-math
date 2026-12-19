import Init

/-!
# Kappa core library — the anchoring math, consolidated and kernel-checked

Lean 4.36 core only (no Mathlib, no `sorry`, no `axiom`). This is the core the
Python `kappa_core` library exposes: the anchored value (q, r, kappa), the division
anchor at zero, typed zero provenance (vs value-keyed conflation), and non-closure
(the four states, brackets vs points, null directions / min-norm erasure).

Sections:
A. Division anchor and the anchored value (q,r,kappa) — retention vs collapse.
B. Typed zero provenance vs value-keyed keys; intrinsic/inherited source; signed zero.
C. Non-closure: four states; a null direction is invisible to the observation;
   min-norm erases the true null value; a bracket (non-singleton) vs inconsistent
   (empty); a bracket is honest where a point would fabricate.
-/

/- -- A. Division anchor and anchored value --/

/-- The division-algorithm anchor (quotient, remainder) with a = (a/b)*b + a%b. -/
def divAnchor (a b : Nat) : Nat × Nat := (a / b, a % b)

/-- Total division identity, valid also at divisor zero. -/
theorem divAnchor_identity (a b : Nat) : (a / b) * b + a % b = a := by
  have h := Nat.div_add_mod a b            -- b * (a/b) + a%b = a
  rw [← Nat.mul_comm (a / b) b] at h
  exact h

/-- At divisor zero the anchor is (0, a): quotient collapses, remainder retains a. -/
theorem divAnchor_zero (a : Nat) : divAnchor a 0 = (0, a) := by
  simp [divAnchor, Nat.div_zero, Nat.mod_zero]

/-- The quotient component alone is constant (collapses) at divisor zero. -/
theorem quotient_collapses_at_zero (a b : Nat) (hb : b = 0) : a / b = 0 := by
  rw [hb, Nat.div_zero]

/-- The anchored pair is injective in the numerator at divisor zero, while the
quotient is not: the remainder is what the quotient discards. -/
theorem anchor_zero_injective {a c : Nat} (h : divAnchor a 0 = divAnchor c 0) : a = c := by
  have h' : (0, a) = (0, c) := by rw [divAnchor_zero a, divAnchor_zero c] at h; exact h
  exact congrArg Prod.snd h'

/-- The anchored value (q, r, kappa). -/
structure Kappa where
  q : Int
  r : Int
  kappa : Int
  deriving DecidableEq

/-- 1/0dx: quotient collapses to 0, the numerator n is retained in r. -/
def oneOverZero (n kappa : Int) : Kappa := { q := 0, r := n, kappa := kappa }

/-- 0/0dx: indeterminate; the remainder carries no numerator information. -/
def zeroOverZero (kappa : Int) : Kappa := { q := 0, r := 0, kappa := kappa }

/-- n = 0*0 + n: the remainder is the dividend at zero. -/
theorem division_identity_at_zero (n : Int) : n = 0 * 0 + n := by omega

/-- 1/0dx retains the numerator and collapses the quotient. -/
theorem oneOverZero_retains (n kappa : Int) :
    (oneOverZero n kappa).r = n ∧ (oneOverZero n kappa).q = 0 := ⟨rfl, rfl⟩

/-- 0/0dx is distinct from n/0dx for n ≠ 0: the indeterminate zero has no remainder info. -/
theorem zeroOverZero_ne_oneOverZero {n kappa : Int} (hn : n ≠ 0) :
    zeroOverZero kappa ≠ oneOverZero n kappa := by
  intro h
  have hr : (0 : Int) = n := by
    have := congrArg Kappa.r h
    simpa [zeroOverZero, oneOverZero] using this
  exact hn hr.symm

/-- 1/0dx is injective in the numerator (given retained kappa). -/
theorem oneOverZero_injective {n m kappa : Int}
    (h : oneOverZero n kappa = oneOverZero m kappa) : n = m := by
  have := congrArg Kappa.r h
  simpa [oneOverZero] using this

/-- kappa is retained and distinguishes anchors: same (q,r), different kappa. -/
theorem kappa_distinguished {q r k1 k2 : Int} (h : k1 ≠ k2) :
    ({ q := q, r := r, kappa := k1 } : Kappa) ≠ { q := q, r := r, kappa := k2 } := by
  intro heq
  exact h (congrArg Kappa.kappa heq)

/-- The anchored value recombines: q*d + r = a (the retention identity). -/
theorem kappa_recombines (a b : Nat) :
    (divAnchor a b).1 * b + (divAnchor a b).2 = a := by
  simp [divAnchor, divAnchor_identity]

/- -- B. Typed zero provenance vs value-keyed keys --/

inductive Prov where
  | shared | independent
  deriving DecidableEq

/-- Typed resolution: a shared zero cancels to the retained ratio; an independent
zero is indeterminate and is not cancelled. -/
def resolveTyped (tag : Prov) (U V : Nat) : Option (Nat × Nat) :=
  match tag with
  | .shared => some (U, V)
  | .independent => none

theorem shared_cancels (U V : Nat) : resolveTyped .shared U V = some (U, V) := rfl
theorem independent_refuses (U V : Nat) : resolveTyped .independent U V = none := rfl
theorem independent_ne_shared (U V : Nat) :
    resolveTyped .independent U V ≠ resolveTyped .shared U V := by
  simp [resolveTyped]

/-- Zero source: intrinsic (the structure is zero) vs inherited shared vs inherited
independent. A value-keyed structure keys every zero by 0 (conflated); a typed
structure keys by source (distinguished). -/
inductive ZSrc where
  | intrinsic | inheritedShared | inheritedIndependent
  deriving DecidableEq

def valueKey (_s : ZSrc) : Nat := 0            -- every zero has value 0 -> one key
def typedKey (s : ZSrc) : Nat :=
  match s with
  | .intrinsic => 1
  | .inheritedShared => 2
  | .inheritedIndependent => 3

theorem valueKey_conflates : valueKey .inheritedShared = valueKey .inheritedIndependent := rfl
theorem typedKey_distinguishes : typedKey .inheritedShared ≠ typedKey .inheritedIndependent := by
  simp [typedKey]

/-- Signed zero: +0 and -0 have the same value (value-keyed conflates) but differ
by sign bit (typed distinguishes). Modeled as value + sign. -/
structure Sz where
  val : Int
  sign : Bool   -- true = negative
  deriving DecidableEq

def szValueKey (z : Sz) : Int := z.val               -- value-keyed: +0 and -0 both 0
def szTypedKey (z : Sz) : Int × Bool := (z.val, z.sign)  -- typed: sign included

def posZero : Sz := { val := 0, sign := false }
def negZero : Sz := { val := 0, sign := true }

theorem signed_zero_value_eq : szValueKey posZero = szValueKey negZero := rfl
theorem signed_zero_typed_distinct : szTypedKey posZero ≠ szTypedKey negZero := by
  simp [szTypedKey, posZero, negZero]

/-- The reciprocal distinguishes signed zero by the sign of the infinite result
(abstract model: sign of 1/0; plain Python raises, numpy gives ∓inf). -/
def recipZeroSign (z : Sz) : Int := if z.sign then -1 else 1
theorem recip_zero_distinguishes_signed : recipZeroSign negZero ≠ recipZeroSign posZero := by
  simp [recipZeroSign, negZero, posZero]

/- -- C. Non-closure: four states, null direction, min-norm erasure --/

inductive ResolutionState where
  | determined | bracket | inconsistent | unconstrained
  deriving DecidableEq

/-- The observation: sum of two actor contributions. A null direction (1,-1) is
annihilated: obs(2,-2) = obs(0,0) = 0, so a residual/min-norm test cannot
distinguish the true null value from the zero. -/
def obs (v : Int × Int) : Int := v.1 + v.2
def nul : Int × Int := (1, -1)
def minNormZeroRepr : Int × Int := (0, 0)
def norm (v : Int × Int) : Nat := Int.natAbs v.1 + Int.natAbs v.2

theorem obs_nul_zero : obs nul = 0 := by simp [obs, nul]
theorem obs_zero_eq_obs_nul : obs nul = obs (0, 0) := by simp [obs, nul]
theorem nul_ne_zero : nul ≠ (0, 0) := by simp [nul]

/-- The zero observation's minimal-norm representative is (0,0) (norm 0, the
minimum); the true null value nul has the same observation but norm 2, so min-norm
erases it. -/
theorem norm_zero_repr : norm minNormZeroRepr = 0 := by simp [norm, minNormZeroRepr]
theorem norm_nul : norm nul = 2 := by simp [norm, nul]
theorem norm_nonneg (v : Int × Int) : 0 ≤ norm v := Nat.zero_le _
theorem min_norm_erases_true_null :
    obs nul = obs minNormZeroRepr ∧ nul ≠ minNormZeroRepr ∧
    norm nul ≠ norm minNormZeroRepr := by
  have h1 : obs nul = obs minNormZeroRepr := obs_zero_eq_obs_nul
  have h2 : nul ≠ minNormZeroRepr := by simpa [minNormZeroRepr] using nul_ne_zero
  have h3 : norm nul ≠ norm minNormZeroRepr := by
    rw [norm_nul, norm_zero_repr]; decide
  exact ⟨h1, h2, h3⟩

/-- A bracket (non-singleton consistent set) is honest where a point would fabricate:
the solution set of obs = 0 contains at least the zero and the null direction, which
are distinct, so it is not a singleton — the report is a bracket, not a point. -/
theorem bracket_not_point :
    ∃ v1 v2 : Int × Int, obs v1 = 0 ∧ obs v2 = 0 ∧ v1 ≠ v2 :=
  ⟨nul, (0, 0), by simp [obs, nul], by simp [obs], nul_ne_zero⟩

/-- Inconsistency is emptiness, not width: the contradictory constraint 0 = 1 has no
solution, whereas the bracket case has at least two — so emptiness (inconsistent)
and non-singleton (bracket) are distinct. -/
theorem inconsistent_is_empty :
    ¬ ∃ (_ : Int × Int), (0 : Int) = 1 := by
  rintro ⟨_, h⟩
  exact (by decide : (0 : Int) ≠ 1) h

#eval divAnchor 7 3
#eval oneOverZero 5 0
#eval resolveTyped .shared 3 7
#eval resolveTyped .independent 3 7
#eval obs nul
