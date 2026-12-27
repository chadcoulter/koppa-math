import Init

/-
# E1 — koppa as an origin-indexed typed datum (start; full algebra next)

koppa is tagged by its ORIGIN (intrinsic / inherited_shared / inherited_independent /
nonzero). koppa is injective by (origin, value): different origins are different koppa even
at the same value, and the origin decides the dispatch (shared cancels;
independent/intrinsic indeterminate; nonzero retains). This is the start of the
full algebra — the order field and the discrete↔continuous anchor law are the next
extension, not yet built. Kernel-checked, core Lean only.
-/

inductive Origin where
  | intrinsic | inheritedShared | inheritedIndependent | nonzero
  deriving DecidableEq, Repr

structure KoppaO where
  origin : Origin
  value : Int
  deriving DecidableEq, Repr

/-- koppa is injective by (origin, value): same pair iff equal. -/
theorem koppaO_injective {o1 v1 o2 v2} :
    (KoppaO.mk o1 v1 = KoppaO.mk o2 v2) ↔ (o1 = o2 ∧ v1 = v2) := by
  constructor
  · intro h
    exact ⟨congrArg KoppaO.origin h, congrArg KoppaO.value h⟩
  · intro h
    rcases h with ⟨rfl, rfl⟩
    rfl

/-- Different origins are different koppa even at the same value (0). -/
theorem different_origin_same_value_distinguishable :
    KoppaO.mk Origin.intrinsic 0 ≠ KoppaO.mk Origin.inheritedShared 0 := by
  intro h
  have hz : Origin.intrinsic = Origin.inheritedShared := congrArg KoppaO.origin h
  cases hz

/-- Typed dispatch by origin: shared cancels; independent/intrinsic indeterminate;
    nonzero retains. -/
def resolveO (k : KoppaO) : String :=
  match k.origin with
  | .inheritedShared => "ratio"
  | .inheritedIndependent | .intrinsic => "indeterminate"
  | .nonzero => "retain"

theorem shared_cancels (v : Int) : resolveO (KoppaO.mk .inheritedShared v) = "ratio" := rfl
theorem independent_indeterminate :
    resolveO (KoppaO.mk .inheritedIndependent 0) = "indeterminate" := rfl
theorem intrinsic_indeterminate :
    resolveO (KoppaO.mk .intrinsic 0) = "indeterminate" := rfl
theorem nonzero_retains (v : Int) : resolveO (KoppaO.mk .nonzero v) = "retain" := rfl

#eval KoppaO.mk Origin.intrinsic 0
#eval resolveO (KoppaO.mk .inheritedShared 7)


/-!
Full algebra (order + lattice), kernel-checked in core Lean (no Mathlib).
koppa is ordered by (origin rank, value); meet/join form a lattice. Proofs destructure
the structures so omega sees clean integer goals; cross-origin cases close by
contradiction from the rank.
-/

def rank : Origin → Nat
  | .intrinsic => 0
  | .inheritedIndependent => 1
  | .inheritedShared => 2
  | .nonzero => 3

/-- koppa is ordered by (origin rank, value). -/
def koppaLE (a b : KoppaO) : Prop :=
  rank a.origin < rank b.origin ∨ (rank a.origin = rank b.origin ∧ a.value ≤ b.value)

instance instDecidableRelKoppaLE : DecidableRel koppaLE := fun a b => by
  unfold koppaLE; infer_instance

theorem koppaLE_refl (a : KoppaO) : koppaLE a a := by
  unfold koppaLE; simp [rank]

theorem koppaLE_antisymm {a b : KoppaO} (h1 : koppaLE a b) (h2 : koppaLE b a) : a = b := by
  cases a with | mk oa va => cases b with | mk ob vb =>
  cases oa <;> cases ob <;> simp [koppaLE, rank] at h1 h2 ⊢ <;> omega

theorem koppaLE_trans {a b c : KoppaO} (h1 : koppaLE a b) (h2 : koppaLE b c) : koppaLE a c := by
  cases a with | mk oa va => cases b with | mk ob vb => cases c with | mk oc vc =>
  cases oa <;> cases ob <;> cases oc <;> simp [koppaLE, rank] at h1 h2 ⊢ <;> omega

theorem koppaLE_total (a b : KoppaO) : koppaLE a b ∨ koppaLE b a := by
  cases a with | mk oa va => cases b with | mk ob vb =>
  cases oa <;> cases ob <;> simp [koppaLE, rank] <;> omega

-- Lattice: meet/join w.r.t. the linear order, with the lattice laws.
def koppaMeet (a b : KoppaO) : KoppaO := if koppaLE a b then a else b
def koppaJoin (a b : KoppaO) : KoppaO := if koppaLE b a then a else b

@[simp] theorem koppaMeet_eq_left {a b : KoppaO} (h : koppaLE a b) : koppaMeet a b = a := by simp [koppaMeet, h]
@[simp] theorem koppaMeet_eq_right {a b : KoppaO} (h : koppaLE b a) : koppaMeet a b = b := by
  by_cases hab : koppaLE a b
  · have hab' : a = b := koppaLE_antisymm hab h
    simp [koppaMeet, hab, hab']
  · simp [koppaMeet, hab]
@[simp] theorem koppaJoin_eq_right {a b : KoppaO} (h : koppaLE a b) : koppaJoin a b = b := by
  by_cases hba : koppaLE b a
  · have hab : a = b := koppaLE_antisymm h hba
    simp [koppaJoin, hba, hab]
  · simp [koppaJoin, hba]
@[simp] theorem koppaJoin_eq_left {a b : KoppaO} (h : koppaLE b a) : koppaJoin a b = a := by simp [koppaJoin, h]

theorem koppaMeet_idem (a : KoppaO) : koppaMeet a a = a := by simp [koppaMeet]
theorem koppaJoin_idem (a : KoppaO) : koppaJoin a a = a := by simp [koppaJoin]

theorem koppaMeet_comm (a b : KoppaO) : koppaMeet a b = koppaMeet b a := by
  by_cases h : koppaLE a b
  · by_cases hba : koppaLE b a
    · have hab : a = b := koppaLE_antisymm h hba
      simp [h, hba, hab]
    · simp [h, hba]
  · have hba : koppaLE b a := by have := koppaLE_total a b; simp [h] at this; exact this
    simp [h, hba]

theorem koppaJoin_comm (a b : KoppaO) : koppaJoin a b = koppaJoin b a := by
  by_cases h : koppaLE b a
  · by_cases hab : koppaLE a b
    · have hab' : a = b := koppaLE_antisymm hab h
      simp [h, hab, hab']
    · simp [h, hab]
  · have hab : koppaLE a b := by have := koppaLE_total a b; simp [h] at this; exact this
    simp [h, hab]

theorem koppaMeet_assoc (a b c : KoppaO) :
    koppaMeet (koppaMeet a b) c = koppaMeet a (koppaMeet b c) := by
  by_cases hab : koppaLE a b
  · by_cases hbc : koppaLE b c
    · have hac : koppaLE a c := koppaLE_trans hab hbc
      simp [hab, hbc, hac]
    · by_cases hcb : koppaLE c b
      · simp [hab, hbc, hcb]
      · rcases koppaLE_total b c with h | h <;> contradiction
  · have hba : koppaLE b a := by have := koppaLE_total a b; simp [hab] at this; exact this
    by_cases hbc : koppaLE b c
    · simp [hab, hba, hbc]
    · by_cases hcb : koppaLE c b
      · have hca : koppaLE c a := koppaLE_trans hcb hba
        simp [hab, hba, hbc, hcb, hca]
      · rcases koppaLE_total b c with h | h <;> contradiction

theorem koppaJoin_assoc (a b c : KoppaO) :
    koppaJoin (koppaJoin a b) c = koppaJoin a (koppaJoin b c) := by
  by_cases hba : koppaLE b a
  · by_cases hcb : koppaLE c b
    · have hca : koppaLE c a := koppaLE_trans hcb hba
      simp [hba, hcb, hca]
    · by_cases hbc : koppaLE b c
      · simp [hba, hcb, hbc]
      · rcases koppaLE_total b c with h | h <;> contradiction
  · have hab : koppaLE a b := by have := koppaLE_total a b; simp [hba] at this; exact this
    by_cases hcb : koppaLE c b
    · simp [hba, hab, hcb]
    · by_cases hbc : koppaLE b c
      · have hac : koppaLE a c := koppaLE_trans hab hbc
        simp [hba, hab, hbc, hac]
      · rcases koppaLE_total b c with h | h <;> contradiction

theorem koppaMeet_join_absorb (a b : KoppaO) :
    koppaMeet a (koppaJoin a b) = a ∧ koppaJoin a (koppaMeet a b) = a := by
  constructor
  · by_cases h : koppaLE a b
    · rw [koppaJoin_eq_right h, koppaMeet_eq_left h]
    · have hba : koppaLE b a := by have := koppaLE_total a b; simp [h] at this; exact this
      rw [koppaJoin_eq_left hba]
      exact koppaMeet_idem a
  · by_cases h : koppaLE b a
    · rw [koppaMeet_eq_right h, koppaJoin_eq_left h]
    · have hab : koppaLE a b := by have := koppaLE_total a b; simp [h] at this; exact this
      rw [koppaMeet_eq_left hab]
      exact koppaJoin_idem a
