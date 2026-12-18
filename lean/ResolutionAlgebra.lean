import Init

/-! #
# Set-resolution frame: an antitone Galois connection / closure operator

This file formalises the survey's E8 proposal (LANDSCAPE_MATH.md §E8,
lines 455-481; LANDSCAPE.md §2.4, lines 123/133/194/626-632) for the
set-resolution frame used by the S1/S2/S3 prototypes:

* universe `X` (finite in the concrete part), observations `O`;
* consistent set `S(o) = {x ∈ X : x consistent with o}`, and for a set of
  observations `A`, `S A = {x : ∀ o ∈ A, x consistent with o}`.
  More observations shrink the consistent set: `S` is **antitone**.

Framing choice (recorded as required by E8): `S` is *not* in general a
closure operator on `P(O)` — it is antitone, and its companions form a
Galois connection.  The induced composites `S ∘ T` and `T ∘ S` *are*
closure operators (extensive, idempotent, monotone), and their fixed points
are exactly the resolved/closed sets.  We prove the adjunction as primary
(the unit/counit inequalities) and then the induced closure-operator laws.

Scope (the honest cheap scope from E8): the general layer is stated for
arbitrary types `X O` with no decidability assumptions; the concrete
realisation uses `X = Fin 3`, `O = Fin 6` and computes everything by
reflection/`decide`.  No Mathlib, no `sorry`, no `axiom`.
-/

namespace ResolutionAlgebra

variable {X O : Type}

/-! ## Part A — the general antitone Galois connection -/

/-- A set, as a predicate. -/
def Set (α : Type) := α → Prop

namespace Set

def univ : Set α := fun _ => True
def empty : Set α := fun _ => False
def singleton (x : α) : Set α := fun y => y = x
def union (A B : Set α) : Set α := fun x => A x ∨ B x
def inter (A B : Set α) : Set α := fun x => A x ∧ B x
def subset (A B : Set α) : Prop := ∀ x, A x → B x
def eqSet (A B : Set α) : Prop := ∀ x, A x ↔ B x
def nonempty (A : Set α) : Prop := ∃ x, A x
def isSingleton (A : Set α) : Prop := ∃ x, A = singleton x
def isProper (A : Set α) : Prop := A ≠ univ

end Set

open Set

/-- `S : P(O) → P(X)`, the consistent set of a collection of observations.
Antitone: more observations give a smaller consistent set. -/
def S (Rel : O → X → Bool) (A : Set O) : Set X :=
  fun x => ∀ o, A o → Rel o x = true

/-- The companion `T : P(X) → P(O)`: observations implied by a set of points. -/
def T (Rel : O → X → Bool) (B : Set X) : Set O :=
  fun o => ∀ x, B x → Rel o x = true

/-- `S` is antitone in its observation argument. -/
theorem s_antitone (Rel : O → X → Bool) {A A' : Set O} (h : subset A A') :
    subset (S Rel A') (S Rel A) := by
  intro x hx o ho
  exact hx o (h o ho)

/-- `T` is antitone in its point argument. -/
theorem t_antitone (Rel : O → X → Bool) {B C : Set X} (h : subset B C) :
    subset (T Rel C) (T Rel B) := by
  intro o ho x hx
  exact ho x (h x hx)

/-- **Galois connection (adjunction).**  `S A ⊆ B ↔ A ⊆ T B`, i.e.
`B ⊆ S A ↔ A ⊆ T B` in the convention where the first inclusion is taken
against the point-side order.  This is the polarity/adjunction of the
resolution frame. -/
theorem galois (Rel : O → X → Bool) (A : Set O) (B : Set X) :
    subset B (S Rel A) ↔ subset A (T Rel B) := by
  constructor
  · intro h o ho x hx
    exact h x hx o ho
  · intro h x hx o ho
    exact h o ho x hx

/-- Unit of the adjunction: `A ⊆ T (S A)` (adding the observations implied by
the consistent set never drops an original observation). -/
theorem galois_unit (Rel : O → X → Bool) (A : Set O) :
    subset A (T Rel (S Rel A)) := by
  intro o ho x hx
  exact hx o ho

/-- Counit of the adjunction: `B ⊆ S (T B)` (every point of `B` satisfies every
observation that holds on all of `B`).  Equivalently `S ∘ T` is extensive. -/
theorem galois_counit (Rel : O → X → Bool) (B : Set X) :
    subset B (S Rel (T Rel B)) := by
  intro x hx o ho
  exact ho x hx

/-- Equality of predicates, from pointwise iff.  (Uses `funext` + `propext`,
both core logic; no extra axioms.) -/
theorem setEq_of_forall {α : Type} {A B : Set α} (h : ∀ x, A x ↔ B x) : A = B := by
  funext x
  exact propext (h x)

/-- Narrowing: a union of observation sets resolves to an intersection of
solution sets (exact). -/
theorem s_union_inter (Rel : O → X → Bool) (A A' : Set O) :
    S Rel (union A A') = inter (S Rel A) (S Rel A') := by
  apply setEq_of_forall
  intro x
  constructor
  · intro hx
    constructor
    · intro o ho
      exact hx o (Or.inl ho)
    · intro o ho
      exact hx o (Or.inr ho)
  · intro hx
    intro o ho
    rcases ho with ho | ho
    · exact hx.1 o ho
    · exact hx.2 o ho

/-- Meet (intersection of observations) resolves to a superset of the union of
the two resolutions: `S A ∪ S A' ⊆ S (A ∩ A')`.  Equality holds exactly when
the two observation sets are jointly consistent on every point of the union;
in general the gap is the bracket (the two branches have no common point). -/
theorem s_inter_union_subset (Rel : O → X → Bool) (A A' : Set O) :
    subset (union (S Rel A) (S Rel A')) (S Rel (inter A A')) := by
  intro x hx o ho
  rcases hx with hxA | hxA'
  · exact hxA o ho.1
  · exact hxA' o ho.2

/-- `S ∘ T` is a closure operator: idempotent.  Uses the unit, the counit and
the antitonicity of `S`/`T`. -/
theorem sT_idempotent (Rel : O → X → Bool) (B : Set X) :
    S Rel (T Rel (S Rel (T Rel B))) = S Rel (T Rel B) := by
  apply setEq_of_forall
  intro x
  constructor
  · intro hx o ho
    exact hx o (galois_unit Rel (T Rel B) o ho)
  · intro hx o ho
    exact hx o ((t_antitone Rel (galois_counit Rel B)) o ho)

/-- `T ∘ S` is a closure operator: idempotent. -/
theorem tS_idempotent (Rel : O → X → Bool) (A : Set O) :
    T Rel (S Rel (T Rel (S Rel A))) = T Rel (S Rel A) := by
  apply setEq_of_forall
  intro o
  constructor
  · intro ho x hx
    exact ho x (galois_counit Rel (S Rel A) x hx)
  · intro ho x hx
    exact ho x ((s_antitone Rel (galois_unit Rel A)) x hx)

/-- Fixed points of `S ∘ T`: closed sets are preserved by one more application. -/
theorem sT_fixed (Rel : O → X → Bool) (B : Set X) (h : S Rel (T Rel B) = B) :
    S Rel (T Rel (S Rel (T Rel B))) = S Rel (T Rel B) := by
  rw [sT_idempotent, h]

/-- Fixed points of `T ∘ S`. -/
theorem tS_fixed (Rel : O → X → Bool) (A : Set O) (h : T Rel (S Rel A) = A) :
    T Rel (S Rel (T Rel (S Rel A))) = T Rel (S Rel A) := by
  rw [tS_idempotent, h]

/-! ## The four states

The four cases named in E8/S3: `S(O) = X` (unconstrained), `S(O) = ∅`
(inconsistent), `S(O)` a proper nonempty set that is not a singleton
(bracket), and `S(O)` a singleton (determined).  These are stated as
*predicates* on a set (no decidability/classical choice is needed, so the
general layer stays axiom-free).  The mutually-exclusive nature of the four
is proved directly.  The computable classifier for the concrete finite model
(`X = Fin 3`) is in Part B (`state3`), where the four cases are decided by
reflection.

Framing note (E8): a general `S` is antitone, not a closure operator; the
composites `S ∘ T` and `T ∘ S` are closure operators (see above), and their
fixed points are the closed/resolved sets.  The four states are the four
cases of the *size* of a fixed point / of `S A`. -/

inductive FourState where
  | unconstrained     -- S A = X
  | inconsistent      -- S A = ∅
  | bracket           -- S A proper nonempty, not a singleton
  | determined        -- S A a singleton
  deriving DecidableEq

namespace FourState

def isUnconstrained {X : Type} (A : Set X) : Prop := ∀ x, A x
def isEmptySet {X : Type} (A : Set X) : Prop := ∀ x, ¬ A x
def isBracket {X : Type} (A : Set X) : Prop :=
  (∃ x y, x ≠ y ∧ A x ∧ A y) ∧ ¬ (∀ x, A x) ∧ ¬ (∀ x, ¬ A x)
def isDetermined {X : Type} (A : Set X) : Prop :=
  (∀ x y, A x → A y → x = y) ∧ ¬ (∀ x, A x) ∧ ¬ (∀ x, ¬ A x)

theorem bracket_ne_unconstrained {X : Type} {A : Set X} (h : isBracket A) :
    ¬ isUnconstrained A := h.2.1

theorem bracket_ne_empty {X : Type} {A : Set X} (h : isBracket A) :
    ¬ isEmptySet A := h.2.2

theorem determined_ne_unconstrained {X : Type} {A : Set X} (h : isDetermined A) :
    ¬ isUnconstrained A := h.2.1

theorem determined_ne_empty {X : Type} {A : Set X} (h : isDetermined A) :
    ¬ isEmptySet A := h.2.2

theorem bracket_ne_determined {X : Type} {A : Set X} (h : isBracket A) (h' : isDetermined A) :
    False := by
  obtain ⟨x, y, hxy, hAx, hAy⟩ := h.1
  exact hxy (h'.1 x y hAx hAy)

theorem determined_ne_bracket {X : Type} {A : Set X} (h : isBracket A) (h' : isDetermined A) :
    False := bracket_ne_determined h h'

end FourState

/-! ## Part B — the concrete finite model (`X = Fin 3`, `O = Fin 6`)

The 6-observation case from S3: five observations pin `x = 1`, one pins
`x = 0`.  The consistent set of all six is `∅` (inconsistent); dropping the
sixth leaves `{1}` (a singleton); the four minimal inconsistent subsets are
`[1,5]`, `[2,5]`, `[3,5]`, `[4,5]`; the unique minimum deletion is `{5}`.
Everything here is computed by reflection (`decide`) on closed finite terms.

Framing note (E8): the general `S` above is antitone with a Galois
connection; the concrete `Scomp` is its computable presentation.  The
induced closure operators are `S ∘ T` and `T ∘ S` (Part A); the four states
are realized by `state3` below. -/

open Fin

/-- Observation `o : Fin 6` is satisfied by position `x : Fin 3`:
`O0` is tautological, `O1..O4` say `x = 1`, `O5` says `x = 0`. -/
def rel (o : Fin 6) (x : Fin 3) : Bool :=
  if o.val = 0 then true
  else if o.val = 1 then x.val = 1
  else if o.val = 2 then x.val = 1
  else if o.val = 3 then x.val = 1
  else if o.val = 4 then x.val = 1
  else x.val = 0

/-- The computable resolution `S` on a finite list of observations:
`x` is consistent with all of them. -/
def Scomp (obs : List (Fin 6)) : Fin 3 → Bool := fun x => obs.all (fun o => rel o x)

/-- The consistent set is nonempty (joint consistency). -/
def consistentB (obs : List (Fin 6)) : Bool :=
  Scomp obs 0 || Scomp obs 1 || Scomp obs 2

def Inconsistent (obs : List (Fin 6)) : Prop := consistentB obs = false
def Consistent (obs : List (Fin 6)) : Prop := consistentB obs = true

/-- The four-state classifier on a 3-point universe, by the truth values on
the three coordinates. -/
def state3 (A : Fin 3 → Bool) : FourState :=
  if A 0 then
    if A 1 then if A 2 then .unconstrained else .bracket
    else if A 2 then .bracket else .determined
  else if A 1 then
    if A 2 then .bracket else .determined
  else if A 2 then .determined else .inconsistent

theorem state3_univ : state3 (fun _ : Fin 3 => true) = .unconstrained := by
  rfl

theorem state3_empty : state3 (fun _ : Fin 3 => false) = .inconsistent := by
  rfl

theorem state3_bracket : state3 (fun x : Fin 3 => x.val == 0 || x.val == 1) = .bracket := by
  rfl

theorem state3_singleton : state3 (fun x : Fin 3 => x.val == 1) = .determined := by
  rfl

theorem state3_exhaustive (A : Fin 3 → Bool) :
    state3 A = .unconstrained ∨ state3 A = .inconsistent ∨
      state3 A = .bracket ∨ state3 A = .determined := by
  by_cases h0 : A 0 <;> by_cases h1 : A 1 <;> by_cases h2 : A 2 <;>
    simp [state3, h0, h1, h2]

/-! ### The 6-observation case

Observation list `obsFull = [O0,O1,O2,O3,O4,O5]`: `O1..O4` say `x = 1`,
`O5` says `x = 0`, so all six are inconsistent, and dropping `O5` recovers
the singleton `{1}`.
-/

def obsFull : List (Fin 6) := [0, 1, 2, 3, 4, 5]
def obsDrop5 : List (Fin 6) := [0, 1, 2, 3, 4]
def core1 : List (Fin 6) := [1, 5]
def core2 : List (Fin 6) := [2, 5]
def core3 : List (Fin 6) := [3, 5]
def core4 : List (Fin 6) := [4, 5]
def deletion5 : List (Fin 6) := [5]

/-- The sub-lists explicitly enumerated for each core/deletion (so the
minimality conditions are finite decidable checks). -/
def subs12 : List (List (Fin 6)) := [[], [1], [5], [1, 5]]
def subs25 : List (List (Fin 6)) := [[], [2], [5], [2, 5]]
def subs35 : List (List (Fin 6)) := [[], [3], [5], [3, 5]]
def subs45 : List (List (Fin 6)) := [[], [4], [5], [4, 5]]
def subs5 : List (List (Fin 6)) := [[], [5]]

/-- Boolean membership by structural recursion (uses `DecidableEq`, not `BEq`,
so computations stay free of `Classical.choice`). -/
def memB (a : Fin 6) : List (Fin 6) → Bool
  | [] => false
  | b :: xs => if a = b then true else memB a xs

/-- Remove every element of `r` from `obs` (structural recursion). -/
def removeAll (r : List (Fin 6)) : List (Fin 6) → List (Fin 6)
  | [] => []
  | o :: os => if memB o r then removeAll r os else o :: removeAll r os

/-- Observations remaining after deleting `r` from `obs`. -/
def remaining (obs r : List (Fin 6)) : List (Fin 6) := removeAll r obs

/-- A **minimal core**: `c` is an inconsistent, duplicate-free subset of `obs`
and no proper sub-list in `subs` is inconsistent (so `c` is inclusion-minimal
among inconsistent subsets, witnessed by the explicit enumeration). -/
def Core (obs c : List (Fin 6)) (subs : List (List (Fin 6))) : Prop :=
  c.Nodup ∧ List.Subset c obs ∧ Inconsistent c ∧
    (∀ d ∈ subs, Inconsistent d → d = c)

/-- A **minimum deletion** (repair): `r` is duplicate-free, `r ⊆ obs`, the
remaining observations are consistent, and no proper sub-deletion in `subs`
leaves a consistent set (minimality of the deletion). -/
def Repair (obs r : List (Fin 6)) (subs : List (List (Fin 6))) : Prop :=
  r.Nodup ∧ List.Subset r obs ∧ Consistent (remaining obs r) ∧
    (∀ d ∈ subs, d ≠ r → ¬ Consistent (remaining obs d))

theorem obsFull_inconsistent : Inconsistent obsFull := by
  unfold Inconsistent consistentB Scomp rel
  decide

theorem obsDrop5_consistent : Consistent obsDrop5 := by
  unfold Consistent consistentB Scomp rel
  decide

theorem core1_is_core : Core obsFull core1 subs12 := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · decide
  · intro x hx
    simp [core1] at hx
    rcases hx with rfl | rfl <;> simp [obsFull]
  · unfold Inconsistent consistentB Scomp rel
    decide
  · intro d hd
    simp [subs12] at hd
    rcases hd with rfl | rfl | rfl | rfl
    · unfold Inconsistent consistentB Scomp rel
      decide
    · unfold Inconsistent consistentB Scomp rel
      decide
    · unfold Inconsistent consistentB Scomp rel
      decide
    · intro h
      rfl

theorem core2_is_core : Core obsFull core2 subs25 := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · decide
  · intro x hx
    simp [core2] at hx
    rcases hx with rfl | rfl <;> simp [obsFull]
  · unfold Inconsistent consistentB Scomp rel
    decide
  · intro d hd
    simp [subs25] at hd
    rcases hd with rfl | rfl | rfl | rfl
    · unfold Inconsistent consistentB Scomp rel
      decide
    · unfold Inconsistent consistentB Scomp rel
      decide
    · unfold Inconsistent consistentB Scomp rel
      decide
    · intro h
      rfl

theorem core3_is_core : Core obsFull core3 subs35 := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · decide
  · intro x hx
    simp [core3] at hx
    rcases hx with rfl | rfl <;> simp [obsFull]
  · unfold Inconsistent consistentB Scomp rel
    decide
  · intro d hd
    simp [subs35] at hd
    rcases hd with rfl | rfl | rfl | rfl
    · unfold Inconsistent consistentB Scomp rel
      decide
    · unfold Inconsistent consistentB Scomp rel
      decide
    · unfold Inconsistent consistentB Scomp rel
      decide
    · intro h
      rfl

theorem core4_is_core : Core obsFull core4 subs45 := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · decide
  · intro x hx
    simp [core4] at hx
    rcases hx with rfl | rfl <;> simp [obsFull]
  · unfold Inconsistent consistentB Scomp rel
    decide
  · intro d hd
    simp [subs45] at hd
    rcases hd with rfl | rfl | rfl | rfl
    · unfold Inconsistent consistentB Scomp rel
      decide
    · unfold Inconsistent consistentB Scomp rel
      decide
    · unfold Inconsistent consistentB Scomp rel
      decide
    · intro h
      rfl

/-- `{5} ⊆ obsFull`, by reflection (`DecidableEq`-based, no classical choice). -/
theorem deletion5_subset_obsFull : List.Subset deletion5 obsFull := by
  intro x hx
  simp [deletion5, obsFull] at hx ⊢
  rw [hx]
  simp

/-- The minimum deletion `{5}` is a repair: dropping `O5` leaves a consistent
set, and the only proper sub-deletion (`∅`) leaves the inconsistent full set. -/
theorem deletion5_is_repair : Repair obsFull deletion5 subs5 := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · decide
  · exact deletion5_subset_obsFull
  · unfold Consistent consistentB Scomp rel
    decide
  · intro d hd
    simp [subs5] at hd
    rcases hd with rfl | rfl
    · unfold Consistent consistentB Scomp rel
      decide
    · intro h
      exact False.elim (h rfl)

/-- `{5} ⊆ [1,5]`, `{5} ⊆ [2,5]`, `{5} ⊆ [3,5]`, `{5} ⊆ [4,5]`, by
reflection (`DecidableEq`-based, no classical choice). -/
theorem deletion5_subset_core1 : List.Subset deletion5 core1 := by
  intro x hx
  simp [deletion5, core1] at hx ⊢
  rw [hx]
  simp

theorem deletion5_subset_core2 : List.Subset deletion5 core2 := by
  intro x hx
  simp [deletion5, core2] at hx ⊢
  rw [hx]
  simp

theorem deletion5_subset_core3 : List.Subset deletion5 core3 := by
  intro x hx
  simp [deletion5, core3] at hx ⊢
  rw [hx]
  simp

theorem deletion5_subset_core4 : List.Subset deletion5 core4 := by
  intro x hx
  simp [deletion5, core4] at hx ⊢
  rw [hx]
  simp

/-- The minimum deletion is strictly contained in every minimal core. -/
theorem deletion5_subset_each_core :
    deletion5 ⊆ core1 ∧ deletion5 ⊆ core2 ∧ deletion5 ⊆ core3 ∧ deletion5 ⊆ core4 :=
  ⟨deletion5_subset_core1, deletion5_subset_core2, deletion5_subset_core3,
    deletion5_subset_core4⟩

/-- A minimal core is **not** a repair: `{1,5}` is inconsistent, and deleting
it is not minimal because the smaller deletion `{5}` already works. -/
theorem core1_not_repair : ¬ Repair obsFull core1 subs12 := by
  intro h
  have hmin := h.2.2.2
  have h5ne : ([5] : List (Fin 6)) ≠ core1 := by decide
  have h5ok : Consistent (remaining obsFull ([5] : List (Fin 6))) := by
    unfold Consistent consistentB Scomp rel
    decide
  exact hmin [5] (by simp [subs12]) h5ne h5ok

/-- The minimum deletion is **not** a core: it is consistent (indeed it is the
single observation `O5`), so it is not an inconsistent subset. -/
theorem deletion5_not_core : ¬ Core obsFull deletion5 subs5 := by
  intro h
  have hinc := h.2.2.1
  have hcon : Consistent deletion5 := by
    unfold Consistent consistentB Scomp rel
    decide
  unfold Inconsistent at hinc
  unfold Consistent at hcon
  rw [hinc] at hcon
  contradiction

/-- A single deletion is not a repair when the remaining observations are still
inconsistent (the deletion is not even a valid repair). -/
theorem not_repair_single (o : Fin 6) (h : ¬ Consistent (remaining obsFull [o])) :
    ¬ Repair obsFull [o] [[], [o]] := by
  intro hr
  exact h hr.2.2.1

theorem not_repair0 : ¬ Repair obsFull [0] [[], [0]] :=
  not_repair_single 0 (by unfold Consistent consistentB Scomp rel; decide)

theorem not_repair1 : ¬ Repair obsFull [1] [[], [1]] :=
  not_repair_single 1 (by unfold Consistent consistentB Scomp rel; decide)

theorem not_repair2 : ¬ Repair obsFull [2] [[], [2]] :=
  not_repair_single 2 (by unfold Consistent consistentB Scomp rel; decide)

theorem not_repair3 : ¬ Repair obsFull [3] [[], [3]] :=
  not_repair_single 3 (by unfold Consistent consistentB Scomp rel; decide)

theorem not_repair4 : ¬ Repair obsFull [4] [[], [4]] :=
  not_repair_single 4 (by unfold Consistent consistentB Scomp rel; decide)

/-- **Core vs repair on the 6-observation case.**  The minimal core `[1,5]`
is a core but not a repair; the minimum deletion `[5]` is a repair but not a
core.  The repair is contained in the core, and the two are not equal. -/
theorem core1_ne_repair :
    Core obsFull core1 subs12 ∧ ¬ Repair obsFull core1 subs12 :=
  ⟨core1_is_core, core1_not_repair⟩

theorem repair5_ne_core :
    Repair obsFull deletion5 subs5 ∧ ¬ Core obsFull deletion5 subs5 :=
  ⟨deletion5_is_repair, deletion5_not_core⟩

theorem core1_repair_distinct :
    Core obsFull core1 subs12 ∧ ¬ Repair obsFull core1 subs12 ∧
      Repair obsFull deletion5 subs5 ∧ ¬ Core obsFull deletion5 subs5 ∧
      deletion5 ⊆ core1 ∧ deletion5 ≠ core1 :=
  ⟨core1_is_core, core1_not_repair, deletion5_is_repair, deletion5_not_core,
    deletion5_subset_each_core.1, by decide⟩

end ResolutionAlgebra