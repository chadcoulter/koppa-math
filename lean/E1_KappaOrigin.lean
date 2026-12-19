import Init

/-
# E1 — κ as an origin-indexed typed datum (start; full algebra next)

κ is tagged by its ORIGIN (intrinsic / inherited_shared / inherited_independent /
nonzero). κ is injective by (origin, value): different origins are different κ even
at the same value, and the origin decides the dispatch (shared cancels;
independent/intrinsic indeterminate; nonzero retains). This is the start of the
full algebra — the order field and the discrete↔continuous anchor law are the next
extension, not yet built. Kernel-checked, core Lean only.
-/

inductive Origin where
  | intrinsic | inheritedShared | inheritedIndependent | nonzero
  deriving DecidableEq, Repr

structure KappaO where
  origin : Origin
  value : Int
  deriving DecidableEq, Repr

/-- κ is injective by (origin, value): same pair iff equal. -/
theorem kappaO_injective {o1 v1 o2 v2} :
    (KappaO.mk o1 v1 = KappaO.mk o2 v2) ↔ (o1 = o2 ∧ v1 = v2) := by
  constructor
  · intro h
    exact ⟨congrArg KappaO.origin h, congrArg KappaO.value h⟩
  · intro h
    rcases h with ⟨rfl, rfl⟩
    rfl

/-- Different origins are different κ even at the same value (0). -/
theorem different_origin_same_value_distinguishable :
    KappaO.mk Origin.intrinsic 0 ≠ KappaO.mk Origin.inheritedShared 0 := by
  intro h
  have hz : Origin.intrinsic = Origin.inheritedShared := congrArg KappaO.origin h
  cases hz

/-- Typed dispatch by origin: shared cancels; independent/intrinsic indeterminate;
    nonzero retains. -/
def resolveO (k : KappaO) : String :=
  match k.origin with
  | .inheritedShared => "ratio"
  | .inheritedIndependent | .intrinsic => "indeterminate"
  | .nonzero => "retain"

theorem shared_cancels (v : Int) : resolveO (KappaO.mk .inheritedShared v) = "ratio" := rfl
theorem independent_indeterminate :
    resolveO (KappaO.mk .inheritedIndependent 0) = "indeterminate" := rfl
theorem intrinsic_indeterminate :
    resolveO (KappaO.mk .intrinsic 0) = "indeterminate" := rfl
theorem nonzero_retains (v : Int) : resolveO (KappaO.mk .nonzero v) = "retain" := rfl

#eval KappaO.mk Origin.intrinsic 0
#eval resolveO (KappaO.mk .inheritedShared 7)


/-!
Full algebra (order + lattice), kernel-checked in core Lean (no Mathlib).
κ is ordered by (origin rank, value); meet/join form a lattice. Proofs destructure
the structures so omega sees clean integer goals; cross-origin cases close by
contradiction from the rank.
-/

def rank : Origin → Nat
  | .intrinsic => 0
  | .inheritedIndependent => 1
  | .inheritedShared => 2
  | .nonzero => 3

/-- κ is ordered by (origin rank, value). -/
def kappaLE (a b : KappaO) : Prop :=
  rank a.origin < rank b.origin ∨ (rank a.origin = rank b.origin ∧ a.value ≤ b.value)

instance instDecidableRelKappaLE : DecidableRel kappaLE := fun a b => by
  unfold kappaLE; infer_instance

theorem kappaLE_refl (a : KappaO) : kappaLE a a := by
  unfold kappaLE; simp [rank]

theorem kappaLE_antisymm {a b : KappaO} (h1 : kappaLE a b) (h2 : kappaLE b a) : a = b := by
  cases a with | mk oa va => cases b with | mk ob vb =>
  cases oa <;> cases ob <;> simp [kappaLE, rank] at h1 h2 ⊢ <;> omega

theorem kappaLE_trans {a b c : KappaO} (h1 : kappaLE a b) (h2 : kappaLE b c) : kappaLE a c := by
  cases a with | mk oa va => cases b with | mk ob vb => cases c with | mk oc vc =>
  cases oa <;> cases ob <;> cases oc <;> simp [kappaLE, rank] at h1 h2 ⊢ <;> omega

theorem kappaLE_total (a b : KappaO) : kappaLE a b ∨ kappaLE b a := by
  cases a with | mk oa va => cases b with | mk ob vb =>
  cases oa <;> cases ob <;> simp [kappaLE, rank] <;> omega

-- Lattice: meet/join w.r.t. the linear order, with the lattice laws.
def kappaMeet (a b : KappaO) : KappaO := if kappaLE a b then a else b
def kappaJoin (a b : KappaO) : KappaO := if kappaLE b a then a else b

@[simp] theorem kappaMeet_eq_left {a b : KappaO} (h : kappaLE a b) : kappaMeet a b = a := by simp [kappaMeet, h]
@[simp] theorem kappaMeet_eq_right {a b : KappaO} (h : kappaLE b a) : kappaMeet a b = b := by
  by_cases hab : kappaLE a b
  · have hab' : a = b := kappaLE_antisymm hab h
    simp [kappaMeet, hab, hab']
  · simp [kappaMeet, hab]
@[simp] theorem kappaJoin_eq_right {a b : KappaO} (h : kappaLE a b) : kappaJoin a b = b := by
  by_cases hba : kappaLE b a
  · have hab : a = b := kappaLE_antisymm h hba
    simp [kappaJoin, hba, hab]
  · simp [kappaJoin, hba]
@[simp] theorem kappaJoin_eq_left {a b : KappaO} (h : kappaLE b a) : kappaJoin a b = a := by simp [kappaJoin, h]

theorem kappaMeet_idem (a : KappaO) : kappaMeet a a = a := by simp [kappaMeet]
theorem kappaJoin_idem (a : KappaO) : kappaJoin a a = a := by simp [kappaJoin]

theorem kappaMeet_comm (a b : KappaO) : kappaMeet a b = kappaMeet b a := by
  by_cases h : kappaLE a b
  · by_cases hba : kappaLE b a
    · have hab : a = b := kappaLE_antisymm h hba
      simp [h, hba, hab]
    · simp [h, hba]
  · have hba : kappaLE b a := by have := kappaLE_total a b; simp [h] at this; exact this
    simp [h, hba]

theorem kappaJoin_comm (a b : KappaO) : kappaJoin a b = kappaJoin b a := by
  by_cases h : kappaLE b a
  · by_cases hab : kappaLE a b
    · have hab' : a = b := kappaLE_antisymm hab h
      simp [h, hab, hab']
    · simp [h, hab]
  · have hab : kappaLE a b := by have := kappaLE_total a b; simp [h] at this; exact this
    simp [h, hab]

theorem kappaMeet_assoc (a b c : KappaO) :
    kappaMeet (kappaMeet a b) c = kappaMeet a (kappaMeet b c) := by
  by_cases hab : kappaLE a b
  · by_cases hbc : kappaLE b c
    · have hac : kappaLE a c := kappaLE_trans hab hbc
      simp [hab, hbc, hac]
    · by_cases hcb : kappaLE c b
      · simp [hab, hbc, hcb]
      · rcases kappaLE_total b c with h | h <;> contradiction
  · have hba : kappaLE b a := by have := kappaLE_total a b; simp [hab] at this; exact this
    by_cases hbc : kappaLE b c
    · simp [hab, hba, hbc]
    · by_cases hcb : kappaLE c b
      · have hca : kappaLE c a := kappaLE_trans hcb hba
        simp [hab, hba, hbc, hcb, hca]
      · rcases kappaLE_total b c with h | h <;> contradiction

theorem kappaJoin_assoc (a b c : KappaO) :
    kappaJoin (kappaJoin a b) c = kappaJoin a (kappaJoin b c) := by
  by_cases hba : kappaLE b a
  · by_cases hcb : kappaLE c b
    · have hca : kappaLE c a := kappaLE_trans hcb hba
      simp [hba, hcb, hca]
    · by_cases hbc : kappaLE b c
      · simp [hba, hcb, hbc]
      · rcases kappaLE_total b c with h | h <;> contradiction
  · have hab : kappaLE a b := by have := kappaLE_total a b; simp [hba] at this; exact this
    by_cases hcb : kappaLE c b
    · simp [hba, hab, hcb]
    · by_cases hbc : kappaLE b c
      · have hac : kappaLE a c := kappaLE_trans hab hbc
        simp [hba, hab, hbc, hac]
      · rcases kappaLE_total b c with h | h <;> contradiction

theorem kappaMeet_join_absorb (a b : KappaO) :
    kappaMeet a (kappaJoin a b) = a ∧ kappaJoin a (kappaMeet a b) = a := by
  constructor
  · by_cases h : kappaLE a b
    · rw [kappaJoin_eq_right h, kappaMeet_eq_left h]
    · have hba : kappaLE b a := by have := kappaLE_total a b; simp [h] at this; exact this
      rw [kappaJoin_eq_left hba]
      exact kappaMeet_idem a
  · by_cases h : kappaLE b a
    · rw [kappaMeet_eq_right h, kappaJoin_eq_left h]
    · have hab : kappaLE a b := by have := kappaLE_total a b; simp [h] at this; exact this
      rw [kappaMeet_eq_left hab]
      exact kappaJoin_idem a
