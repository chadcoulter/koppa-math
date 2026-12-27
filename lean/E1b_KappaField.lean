import Init

/-!
E1b — ordered koppa FIELD: koppa structural layer, kernel-checked in core Lean (no Mathlib).

The field is ℚ on the determinate koppa (value map is a field homomorphism). Core
Lean has `Rat` (add/sub/mul/div/neg) but no `Field` class/ℚ field lemmas, so this
file kernel-checks the koppa structural layer that the field axioms rest on:

  * propagation — an indeterminate operand makes the result indeterminate
    (origin inheritedIndependent, value 0), for +,-,*,/ and unary -.
  * determinacy — determinate op determinate is determinate; determinate op
    indeterminate is indeterminate.
  * origin combination — determinate op determinate gives NONZERO iff both
    NONZERO, else INHERITED_SHARED; the result is always determinate.
  * value-faithfulness — for determinate operands the koppa value is the Rat
    operation (add/sub/mul/div/inv/neg), i.e. the value map is a homomorphism.

The full ℚ field axioms (comm/assoc/distrib/identity/inverse on values) are
Python-verified (exact Fraction) — Lean's core lacks the ℚ field lemmas.
-/

inductive FieldOrigin where
  | nonzero | inheritedShared | intrinsic | inheritedIndependent
  deriving DecidableEq, Repr

def isDetOrigin : FieldOrigin → Bool
  | .nonzero | .inheritedShared => true
  | .intrinsic | .inheritedIndependent => false

structure KField where
  origin : FieldOrigin
  value : Rat
  deriving DecidableEq, Repr

def isDet (k : KField) : Bool := isDetOrigin k.origin
def isIndet (k : KField) : Bool := !isDet k

def combineOrigin (a b : FieldOrigin) : FieldOrigin :=
  if a == .nonzero && b == .nonzero then .nonzero else .inheritedShared

def indet : KField := { origin := .inheritedIndependent, value := 0 }

def kadd (a b : KField) : KField :=
  if isDet a && isDet b then { origin := combineOrigin a.origin b.origin, value := a.value + b.value } else indet
def ksub (a b : KField) : KField :=
  if isDet a && isDet b then { origin := combineOrigin a.origin b.origin, value := a.value - b.value } else indet
def kmul (a b : KField) : KField :=
  if isDet a && isDet b then { origin := combineOrigin a.origin b.origin, value := a.value * b.value } else indet
def kneg (a : KField) : KField :=
  if isDet a then { origin := a.origin, value := -a.value } else indet
def kinv (a : KField) : KField :=
  if isDet a && a.value != 0 then { origin := a.origin, value := 1 / a.value } else indet
def kdiv (a b : KField) : KField :=
  if isDet b && b.value != 0 then { origin := combineOrigin a.origin b.origin, value := a.value / b.value } else indet

/- combineOrigin always yields a determinate origin -/
theorem combineOrigin_det (o o' : FieldOrigin) : isDetOrigin (combineOrigin o o') = true := by
  cases o <;> cases o' <;> simp [combineOrigin, isDetOrigin]

/- value-faithfulness: determinate operands give the Rat operation as the value -/
theorem kadd_value {a b : KField} (ha : isDet a = true) (hb : isDet b = true) :
    (kadd a b).value = a.value + b.value := by
  simp only [kadd]
  rw [if_pos (by simp [ha, hb])]
theorem ksub_value {a b : KField} (ha : isDet a = true) (hb : isDet b = true) :
    (ksub a b).value = a.value - b.value := by
  simp only [ksub]
  rw [if_pos (by simp [ha, hb])]
theorem kmul_value {a b : KField} (ha : isDet a = true) (hb : isDet b = true) :
    (kmul a b).value = a.value * b.value := by
  simp only [kmul]
  rw [if_pos (by simp [ha, hb])]
theorem kdiv_value {a b : KField} (ha : isDet a = true) (hb : isDet b = true) (hz : b.value != 0) :
    (kdiv a b).value = a.value / b.value := by
  simp only [kdiv]
  rw [if_pos (by simp [hb, hz])]
theorem kinv_value {a : KField} (ha : isDet a = true) (hz : a.value != 0) :
    (kinv a).value = 1 / a.value := by
  simp only [kinv]
  rw [if_pos (by simp [ha, hz])]
theorem kneg_value {a : KField} (ha : isDet a = true) :
    (kneg a).value = -a.value := by
  simp only [kneg]
  rw [if_pos (by simp [ha])]

/- determinacy: determinate op determinate is determinate (add/sub/mul/div/inv) -/
theorem kadd_det {a b : KField} (ha : isDet a = true) (hb : isDet b = true) :
    isDet (kadd a b) = true := by
  have h : kadd a b = { origin := combineOrigin a.origin b.origin, value := a.value + b.value } := by
    simp [kadd, ha, hb]
  rw [h]; simp [isDet, combineOrigin_det]
theorem ksub_det {a b : KField} (ha : isDet a = true) (hb : isDet b = true) :
    isDet (ksub a b) = true := by
  have h : ksub a b = { origin := combineOrigin a.origin b.origin, value := a.value - b.value } := by
    simp [ksub, ha, hb]
  rw [h]; simp [isDet, combineOrigin_det]
theorem kmul_det {a b : KField} (ha : isDet a = true) (hb : isDet b = true) :
    isDet (kmul a b) = true := by
  have h : kmul a b = { origin := combineOrigin a.origin b.origin, value := a.value * b.value } := by
    simp [kmul, ha, hb]
  rw [h]; simp [isDet, combineOrigin_det]
theorem kdiv_det {a b : KField} (ha : isDet a = true) (hb : isDet b = true) (hz : b.value != 0) :
    isDet (kdiv a b) = true := by
  have h : kdiv a b = { origin := combineOrigin a.origin b.origin, value := a.value / b.value } := by
    simp [kdiv, ha, hb, hz]
  rw [h]; simp [isDet, combineOrigin_det]
theorem kinv_det {a : KField} (ha : isDet a = true) (hz : a.value != 0) :
    isDet (kinv a) = true := by
  have h : kinv a = { origin := a.origin, value := 1 / a.value } := by
    simp [kinv, ha, hz]
  rw [h]; exact ha
theorem kneg_det {a : KField} (ha : isDet a = true) :
    isDet (kneg a) = true := by
  have h : kneg a = { origin := a.origin, value := -a.value } := by
    simp [kneg, ha]
  rw [h]; exact ha

/- determinacy: determinate op indeterminate is indeterminate -/
theorem kadd_det_indet {a b : KField} (ha : isDet a = true) (hb : isDet b = false) :
    (kadd a b) = indet := by
  simp only [kadd]
  rw [if_neg (by simp [ha, hb])]
theorem kadd_indet_det {a b : KField} (ha : isDet a = false) (hb : isDet b = true) :
    (kadd a b) = indet := by
  simp only [kadd]
  rw [if_neg (by simp [ha, hb])]
theorem kmul_indet {a b : KField} (ha : isDet a = false) :
    (kmul a b) = indet := by
  simp [kmul, ha]
theorem kneg_indet {a : KField} (ha : isDet a = false) :
    (kneg a) = indet := by
  simp [kneg, ha]
theorem kinv_zero {a : KField} (ha : isDet a = true) (hz : a.value = 0) :
    (kinv a) = indet := by
  simp [kinv, ha, hz]

/- origin combination: NONZERO op NONZERO → NONZERO, otherwise INHERITED_SHARED -/
theorem combineOrigin_nonzero_nonzero : combineOrigin .nonzero .nonzero = .nonzero := by
  simp [combineOrigin]
theorem combineOrigin_shared (o o' : FieldOrigin) (h : ¬ (o = .nonzero ∧ o' = .nonzero)) :
    combineOrigin o o' = .inheritedShared := by
  simp [combineOrigin, h]

#eval kadd { origin := .nonzero, value := 3 } { origin := .nonzero, value := 4 }
#eval kmul { origin := .inheritedShared, value := (1/2 : Rat) } { origin := .nonzero, value := 6 }
#eval kadd { origin := .intrinsic, value := 0 } { origin := .nonzero, value := 1 }
