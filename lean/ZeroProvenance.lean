import Init

/-!
# Zero provenance: shared vs independent zeros

Koppa's `ProjPair` rule: a shared zero factor may cancel
`(0*U)/(0*V) = U/V`; independent zeros are `INDETERMINATE_0_0` and must
not be cancelled.  This file formalizes the typed dispatch in core Lean.

The model is deliberately small: a provenance tag decides whether the zero
is shared, and resolution either yields the retained ratio `(U, V)` or the
distinguished indeterminate `none`.  This is the *dispatch*; the arithmetic
of `U/V` is the caller's obligation and is why the tag must be carried.

No `axiom`, `sorry`, or `admit`.
-/

inductive Prov where
  | shared
  | independent
  deriving DecidableEq

inductive Res where
  | some (pair : Nat × Nat)
  | none
  deriving DecidableEq

/-- Resolution of a zero-cancelling ratio, tagged by zero provenance. -/
def resolve (tag : Prov) (U V : Nat) : Res :=
  match tag with
  | .shared => .some (U, V)
  | .independent => .none

theorem shared_cancels (U V : Nat) : resolve .shared U V = .some (U, V) := rfl

theorem independent_refuses (U V : Nat) : resolve .independent U V = .none := rfl

theorem independent_ne_shared (U V : Nat) :
    resolve .independent U V ≠ resolve .shared U V := by
  simp [resolve]

/-- A shared zero is removable only once; the tag is what carries that
discipline, not the numerical value (both zeros are `0`). -/
theorem tag_matters (U V : Nat) :
    resolve .shared U V = .some (U, V) ∧ resolve .independent U V = .none :=
  ⟨shared_cancels U V, independent_refuses U V⟩

#eval resolve .shared 3 7
#eval resolve .independent 3 7