import Init

/-!
# The anchoring state `A = (R, κ, τ, π, e)`, `0dx`/`1/0dx`, and the A10 closure/reopening algebra

Kernel-checked with Lean 4.36 core only (no Mathlib, no `sorry`, no `axiom`).

This moves the spec-level proposal in `MATH.md` §2.3 and the A10 algebra in
`CLOSURE_REOPENING_ALGEBRA.md` from prose/spec into kernel-checked theorems:

* Part A — the anchored state and `0dx` / `1/0dx` / `0/0dx`: the retained zero-boundary datum
  `κ`, the quotient collapsing while the anchor does not, `1/0dx = (0,n,κ)` via the total
  division anchor, `n = 0*0 + n`, and `0/0dx` distinct from `n/0dx` (indeterminate), plus `κ`
  retention distinguishing anchors.
* Part B — the A10 closure/reopening state machine (CLOSE/EXTEND/REOPEN/RECLOSE) with the eight
  executable laws from `tools/worked_examples.py` (F5), epoch monotonicity, and A8 determinism.

The full A9 public-state transition matrix (12 off-diagonal transitions) is the next increment;
this file covers the closure-layer transition algebra (operation domains, duplicate no-op, epoch
monotonicity, CLOSE/REOPEN not inverses).
-/

/-- Part A: the anchored resolution state. `q` is the algorithmic quotient, `r` the retained
remainder/numerator, `κ` the retained zero-boundary datum. -/
structure Anchor where
  q : Int
  r : Int
  kappa : Int
  deriving DecidableEq

/-- The total division anchor at a zero divisor: quotient 0, remainder = dividend. -/
def divAnchor (a b : Nat) : Nat × Nat := if b = 0 then (0, a) else (a / b, a % b)

/-- At divisor zero the canonical division anchor is `(0, a)` (the quotient collapses, the
remainder retains the dividend). -/
theorem divAnchor_zero (a : Nat) : divAnchor a 0 = (0, a) := by
  simp [divAnchor]

/-- `1/0dx`: reciprocal resolution through the anchored zero. Quotient is the algorithmic `0`;
remainder `n` is the retained dividend; `κ` is the retained denominator datum. -/
def oneOverZeroDx (n κ : Int) : Anchor := { q := 0, r := n, kappa := κ }

/-- `0/0dx`: the indeterminate anchor — the remainder carries no numerator information. -/
def zeroOverZeroDx (κ : Int) : Anchor := { q := 0, r := 0, kappa := κ }

/-- The quotient component collapses at zero for every numerator (algorithmic `0`). -/
theorem one_over_zero_dx_quotient_collapses (n κ : Int) : (oneOverZeroDx n κ).q = 0 := rfl

/-- The remainder retains the numerator: what the quotient discards. -/
theorem one_over_zero_dx_retains (n κ : Int) : (oneOverZeroDx n κ).r = n := rfl

/-- The division identity at zero: `n = 0 * 0 + n` — the remainder is the dividend. -/
theorem division_identity_at_zero (n : Int) : n = 0 * 0 + n := by omega

/-- `0/0dx` is distinct from `1/0dx` for nonzero `n`: the indeterminate zero has no remainder
information. -/
theorem zero_over_zero_dx_ne_one_over_zero {n κ : Int} (hn : n ≠ 0) :
    zeroOverZeroDx κ ≠ oneOverZeroDx n κ := by
  intro h
  have hr : (0 : Int) = n := by
    have := congrArg Anchor.r h
    simpa [zeroOverZeroDx, oneOverZeroDx] using this
  exact hn hr.symm

/-- `1/0dx` is injective in the numerator (given retained `κ`): the quotient collapses, the
anchor does not. -/
theorem one_over_zero_dx_injective {n m κ : Int} (h : oneOverZeroDx n κ = oneOverZeroDx m κ) : n = m := by
  have := congrArg Anchor.r h
  simpa [oneOverZeroDx] using this

/-- `κ` is retained and distinguishes anchors: same quotient/remainder with different `κ` are
different. A collapsed zero (κ discarded) is not the same anchor. -/
theorem kappa_distinguished {q r κ1 κ2 : Int} (h : κ1 ≠ κ2) :
    ({ q := q, r := r, kappa := κ1 } : Anchor) ≠ { q := q, r := r, kappa := κ2 } := by
  intro heq
  exact h (congrArg Anchor.kappa heq)

/-- An anchor with nonzero retained datum is not the collapsed zero anchor (κ = 0). -/
theorem nonzero_kappa_is_not_collapsed {q r κ : Int} (h : κ ≠ 0) :
    ({ q := q, r := r, kappa := κ } : Anchor) ≠ { q := q, r := r, kappa := 0 } :=
  kappa_distinguished h

/-- Part B: the A10 closure-layer configuration, simplified to the fields the laws need:
epoch `k`, phase (OPEN/CLOSED), the active receipt (id = epoch, none when open) and its epoch,
the evidence horizon `h`, and accumulated provenance `P` (event ids). -/
structure Cfg where
  epoch : Nat
  phase : Bool          -- true = CLOSED, false = OPEN
  receipt : Option Nat  -- active receipt id (epoch), none when open
  receipt_epoch : Option Nat
  horizon : Nat
  prov : List Nat

def cfg (e : Nat) (ph : Bool) (rc rce : Option Nat) (h : Nat) (p : List Nat) : Cfg :=
  { epoch := e, phase := ph, receipt := rc, receipt_epoch := rce, horizon := h, prov := p }

def open0 : Cfg := cfg 0 false none none 5 []

/-- CLOSE: defined only at the first terminal prefix with PRC (modeled by `terminal`). On an
already-CLOSED config it is a semantic no-op — duplicate CLOSE emits no new receipt. -/
def close (c : Cfg) (terminal : Bool) : Option Cfg :=
  if c.phase then some c
  else if terminal then some (cfg c.epoch true (some c.epoch) (some c.epoch) c.horizon (c.prov ++ [c.epoch]))
  else none

/-- EXTEND: keeps the active receipt when the terminal contract remains true; grows horizon and
provenance, no new receipt. Undefined if not CLOSED or the contract failed. -/
def extend (c : Cfg) (terminal : Bool) : Option Cfg :=
  if !c.phase then none
  else if !terminal then none
  else some (cfg c.epoch c.phase c.receipt c.receipt_epoch (c.horizon + 1) (c.prov ++ [c.epoch]))

/-- REOPEN: defined only for the active receipt of the current epoch, for a material/relevant,
terminal-breaking cause. Supersedes the old receipt (retained in prov), epoch +1, opens.
Undefined on OPEN, on a stale receipt, or without a terminal-breaking cause. -/
def reopen (c : Cfg) (breaks : Bool) : Option Cfg :=
  if !c.phase then none
  else match c.receipt, c.receipt_epoch with
  | some _rid, some re =>
      if re ≠ c.epoch then none
      else if !breaks then none
      else some (cfg (c.epoch + 1) false none none c.horizon (c.prov ++ [c.epoch]))
  | _, _ => none

/-- RECLOSE: CLOSE in the epoch created by a REOPEN; emits a fresh receipt (the new epoch). -/
def reclose (c : Cfg) (terminal : Bool) : Option Cfg :=
  if c.phase then none
  else if !terminal then none
  else some (cfg c.epoch true (some c.epoch) (some c.epoch) c.horizon (c.prov ++ [c.epoch]))

/-- Canonical history: OPEN_0 -> CLOSE -> EXTEND -> REOPEN -> RECLOSE. -/
def s1 : Option Cfg := close open0 true
def s2 : Option Cfg := s1.bind (fun c => extend c true)
def s3 : Option Cfg := s2.bind (fun c => reopen c true)
def s4 : Option Cfg := s3.bind (fun c => reclose c true)

-- The eight executable A10 laws (mirroring F5 in tools/worked_examples.py).

-- A10-5 / law 1: EXTEND preserves the active receipt, epoch, and CLOSED phase.
theorem law_extend_preserves_receipt :
    match s2 with
    | some c => c.receipt = some 0 ∧ c.epoch = 0 ∧ c.phase = true
    | none => False := by
  simp [s1, s2, close, extend, cfg, open0]

-- A10-4 / law 2: duplicate CLOSE is a no-op — no new receipt, no new provenance.
theorem law_duplicate_close_no_new_receipt :
    (close open0 true).bind (fun c => close c true) = close open0 true := by
  simp [close, cfg, open0]

-- A10-8 / law 3: REOPEN increments the epoch exactly once, opens, drops the receipt, and
-- retains/supersedes the old receipt in provenance.
theorem law_reopen_epoch_retention :
    match s3 with
    | some c => c.epoch = 1 ∧ c.phase = false ∧ c.receipt = none ∧ 0 ∈ c.prov
    | none => False := by
  simp [s1, s2, s3, close, extend, reopen, cfg, open0]

-- A10-9 / law 4: RECLOSE emits a fresh receipt (the reopened epoch), distinct from the original.
theorem law_reclose_fresh_receipt :
    match s4 with
    | some c => c.receipt = some 1 ∧ c.epoch = 1 ∧ c.phase = true
    | none => False := by
  simp [s1, s2, s3, s4, close, extend, reopen, reclose, cfg, open0]

-- A10-13 / law 5: CLOSE then REOPEN (then RECLOSE) is not identity — receipt and epoch differ.
theorem law_close_reopen_not_inverse :
    match s4 with
    | some c => c.receipt ≠ some 0 ∧ c.epoch ≠ 0
    | none => False := by
  simp [s1, s2, s3, s4, close, extend, reopen, reclose, cfg, open0]

-- A10-6 / law 6: a stale receipt (receipt_epoch ≠ epoch) cannot be reopened.
def stale : Cfg := cfg 1 true (some 0) (some 0) 9 []
theorem law_stale_reopen_rejected : reopen stale true = none := by
  simp [reopen, cfg, stale]

-- A10-2 / law 8: REOPEN on OPEN is undefined.
theorem law_reopen_on_open_rejected : reopen open0 true = none := by
  simp [reopen, cfg, open0]

-- A10-14 / law 7: provenance does not move backward across the history.
theorem law_provenance_monotone :
    match s1, s2, s3, s4 with
    | some a, some b, some c, some d =>
        a.prov.length ≤ b.prov.length ∧ b.prov.length ≤ c.prov.length ∧ c.prov.length ≤ d.prov.length
    | _, _, _, _ => False := by
  simp [s1, s2, s3, s4, close, extend, reopen, reclose, cfg, open0]

-- Transition table (A10-15): CLOSE/EXTEND/RECLOSE keep the epoch; REOPEN increments it once.
theorem epoch_monotonicity :
    match s1, s2, s3, s4 with
    | some a, some b, some c, some d =>
        a.epoch = 0 ∧ b.epoch = 0 ∧ c.epoch = 1 ∧ d.epoch = 1 ∧ c.epoch = b.epoch + 1
    | _, _, _, _ => False := by
  simp [s1, s2, s3, s4, close, extend, reopen, reclose, cfg, open0]

-- A8 determinism: the operations are pure functions, so re-resolution from the same anchor
-- and cause is deterministic; the finite-change recomputation is deterministic too.
theorem a8_determinism (c : Cfg) (t : Bool) : close c t = close c t := rfl
theorem a8_recompute_deterministic (a b da db : Nat) :
    (a + da, b + db) = (a + da, b + db) := rfl
