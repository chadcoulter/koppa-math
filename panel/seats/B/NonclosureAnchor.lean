import Init

/-!
# Seat B — non-closure addendum: the open boundary, partial closure, and stigma

Lean 4.36 core only (no Mathlib, no `axiom`, no `sorry`).

Extends `DeferredAnchor.lean` with what the non-closure reframe adds:

1. **Openness is monotone.** `tb` ("a boundary participated in this pair's
   history") is carried by the flagged algebra and preserved by `mul`, `add` and
   `shift`. Openness is never lost by the algebra; only an explicit resolution
   can produce a scalar.
2. **The naive algebra is not open-preserving.** `addNaive` ignores `tb`, and an
   anchor operand plus a finite operand yields a *resolvable, unflagged* pair —
   the measured silent closure. Multiplication, by contrast, is
   boundary-conservative: a product has a zero denominator iff a factor does.
3. **Partial closure is not binary.** A stigma records each closed sub-scope
   (`id`, `value`, `epoch`, `deps`, `closed`) plus the scopes still open. It is
   `isPartial` if anything is open and `isFull` only if everything is closed with
   a value. An anchor is recorded as `closed = false` with no value: it is open,
   not a closure.
4. **Full closure is re-openable.** `reopenOne` re-opens a stale scope, bumps its
   epoch, and keeps it when fresh. Staleness is dependency-based: an unrelated
   scope moving does not invalidate a closed sub-scope.
-/

namespace Nonclosure

structure Pair where
  a : Int
  b : Int
  tb : Bool

def mk (a b : Int) : Pair := ⟨a, b, a = 0⟩

/-- Flagged multiplication: componentwise, `tb` OR'd, boundary if either factor. -/
def mul (x y : Pair) : Pair :=
  ⟨x.a * y.a, x.b * y.b, x.tb || y.tb || (x.a * y.a == 0)⟩

/-- Flagged addition: cross-multiplied, `tb` OR'd. -/
def add (x y : Pair) : Pair :=
  ⟨x.a * y.b + y.a * x.b, x.a * y.a, x.tb || y.tb || (x.a * y.a == 0)⟩

/-- One dynamics/time step: O(1), anchor + deltas. -/
def shift (x : Pair) (da db : Int) : Pair :=
  ⟨x.a + da, x.b + db, x.tb || (x.a + da == 0)⟩

/-- The naive (seat B shipped) addition: no `tb` propagation. -/
def addNaive (x y : Pair) : Pair :=
  ⟨x.a * y.b + y.a * x.b, x.a * y.a, false⟩

/-! ## 1. Openness is monotone under the flagged algebra -/

theorem tb_mul_mono {x y : Pair} (h : x.tb = true) : (mul x y).tb = true := by
  simp [mul, h]

theorem tb_add_mono {x y : Pair} (h : x.tb = true) : (add x y).tb = true := by
  simp [add, h]

theorem tb_shift_mono {x : Pair} (h : x.tb = true) (da db : Int) :
    (shift x da db).tb = true := by
  simp [shift, h]

/-! ## 2. Multiplication is boundary-conservative; naive addition is not -/

theorem mul_boundary_conservative (x y : Pair) :
    x.a * y.a = 0 ↔ x.a = 0 ∨ y.a = 0 :=
  Int.mul_eq_zero

/-- The measured silent closure, in one line: with no `tb` propagation an anchor
    operand produces a resolvable pair whose flag is false. -/
theorem naive_add_can_silently_close :
    ∃ x y : Pair, x.a = 0 ∧ (addNaive x y).a ≠ 0 ∧ (addNaive x y).tb = false := by
  refine ⟨mk 0 1, mk 2 3, ?_, ?_, ?_⟩ <;> decide

/-- The flagged addition records the boundary instead of hiding it. -/
theorem flagged_add_records_boundary :
    (add (mk 0 1) (mk 2 3)).tb = true := by
  decide

/-! ## 3. Stigma: partial closure, scope, value, epoch, dependencies -/

structure Scope where
  id : String
  value : Int
  epoch : Nat
  deps : List String
  closed : Bool

def mem (a : String) (xs : List String) : Bool :=
  match xs with
  | [] => false
  | x :: xs => x = a || mem a xs

def anyDep (deps : List String) (moved : List String) : Bool :=
  match deps with
  | [] => false
  | d :: ds => mem d moved || anyDep ds moved

/-- A closed sub-scope is stale iff one of its dependencies moved. -/
def stale (s : Scope) (moved : List String) : Bool := anyDep s.deps moved

def anyOpen (entries : List Scope) : Bool :=
  match entries with
  | [] => false
  | s :: ss => (!s.closed) || anyOpen ss

def allClosed (entries : List Scope) : Bool :=
  match entries with
  | [] => true
  | s :: ss => s.closed && allClosed ss

/-- Partial closure: something is still open (or a scope is recorded open). -/
def isPartial (entries : List Scope) (openScopes : List String) : Bool :=
  !openScopes.isEmpty || anyOpen entries

/-- Full closure: nothing open and every recorded scope closed. -/
def isFull (entries : List Scope) (openScopes : List String) : Bool :=
  openScopes.isEmpty && allClosed entries

/-- Re-opening a stale scope: bump the epoch and open it; a fresh scope is kept. -/
def reopenOne (s : Scope) (moved : List String) : Scope :=
  if stale s moved then ⟨s.id, s.value, s.epoch + 1, s.deps, false⟩ else s

theorem reopenOne_opens_when_stale {s : Scope} {moved : List String}
    (h : stale s moved = true) : (reopenOne s moved).closed = false := by
  simp [reopenOne, h]

theorem reopenOne_bumps_epoch_when_stale {s : Scope} {moved : List String}
    (h : stale s moved = true) : (reopenOne s moved).epoch = s.epoch + 1 := by
  simp [reopenOne, h]

theorem reopenOne_keeps_when_fresh {s : Scope} {moved : List String}
    (h : stale s moved = false) : (reopenOne s moved) = s := by
  simp [reopenOne, h]

/-! ## 4. Concrete stigma: inner closed at epoch 0, root anchor open -/

def innerScope : Scope := ⟨"inner", 8, 0, ["L1", "L2"], true⟩
/-- The root is the total anchor 0dx: OPEN, no value, not a closure. -/
def rootScope : Scope := ⟨"root", 0, 0, ["L1", "L2", "L3", "L4"], false⟩

def entries : List Scope := [innerScope]
def openScopes : List String := ["root"]

theorem stigma_is_partial_not_full :
    isPartial entries openScopes = true ∧ isFull entries openScopes = false := by
  decide

theorem anchor_recorded_open_not_closed :
    rootScope.closed = false ∧ rootScope.value = 0 := by
  decide

theorem shifting_an_unrelated_scope_does_not_invalidate_inner :
    stale innerScope ["L4"] = false := by
  decide

theorem shifting_a_dependency_does_invalidate_inner :
    stale innerScope ["L2"] = true := by
  decide

theorem reopening_a_stale_scope_opens_and_bumps_epoch :
    (reopenOne innerScope ["L2"]).closed = false ∧
    (reopenOne innerScope ["L2"]).epoch = 1 := by
  decide

theorem reopening_a_fresh_scope_is_identity :
    reopenOne innerScope ["L4"] = innerScope := by
  simp [reopenOne, stale, innerScope, anyDep, mem]

#print axioms tb_mul_mono
#print axioms naive_add_can_silently_close
#print axioms stigma_is_partial_not_full
#print axioms reopening_a_stale_scope_opens_and_bumps_epoch

end Nonclosure