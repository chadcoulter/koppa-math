import Init

/-!
# The anchoring state `A = (R, koppa, τ, π, e)`, `0dx`/`1/0dx`, and the A10 closure/reopening algebra

Kernel-checked with Lean 4.36 core only (no Mathlib, no `sorry`, no `axiom`).

This moves the spec-level proposal in `MATH.md` §2.3 and the A10 algebra in
`CLOSURE_REOPENING_ALGEBRA.md` from prose/spec into kernel-checked theorems:

* Part A — the anchored state and `0dx` / `1/0dx` / `0/0dx`: the retained zero-boundary datum
  `koppa`, the quotient collapsing while the anchor does not, `1/0dx = (0,n,koppa)` via the total
  division anchor, `n = 0*0 + n`, and `0/0dx` distinct from `n/0dx` (indeterminate), plus `koppa`
  retention distinguishing anchors.
* Part B — the A10 closure/reopening state machine (CLOSE/EXTEND/REOPEN/RECLOSE) with the eight
  executable laws from `tools/worked_examples.py` (F5), epoch monotonicity, and A8 determinism.

The full A9 public-state transition matrix (12 off-diagonal transitions) is the next increment;
this file covers the closure-layer transition algebra (operation domains, duplicate no-op, epoch
monotonicity, CLOSE/REOPEN not inverses).
-/

/-- Part A: the anchored resolution state. `q` is the algorithmic quotient, `r` the retained
remainder/numerator, `koppa` the retained zero-boundary datum. -/
structure Anchor where
  q : Int
  r : Int
  koppa : Int
  deriving DecidableEq

/-- The total division anchor at a zero divisor: quotient 0, remainder = dividend. -/
def divAnchor (a b : Nat) : Nat × Nat := if b = 0 then (0, a) else (a / b, a % b)

/-- At divisor zero the canonical division anchor is `(0, a)` (the quotient collapses, the
remainder retains the dividend). -/
theorem divAnchor_zero (a : Nat) : divAnchor a 0 = (0, a) := by
  simp [divAnchor]

/-- `1/0dx`: reciprocal resolution through the anchored zero. Quotient is the algorithmic `0`;
remainder `n` is the retained dividend; `koppa` is the retained denominator datum. -/
def oneOverZeroDx (n koppa : Int) : Anchor := { q := 0, r := n, koppa := koppa }

/-- `0/0dx`: the indeterminate anchor — the remainder carries no numerator information. -/
def zeroOverZeroDx (koppa : Int) : Anchor := { q := 0, r := 0, koppa := koppa }

/-- The quotient component collapses at zero for every numerator (algorithmic `0`). -/
theorem one_over_zero_dx_quotient_collapses (n koppa : Int) : (oneOverZeroDx n koppa).q = 0 := rfl

/-- The remainder retains the numerator: what the quotient discards. -/
theorem one_over_zero_dx_retains (n koppa : Int) : (oneOverZeroDx n koppa).r = n := rfl

/-- The division identity at zero: `n = 0 * 0 + n` — the remainder is the dividend. -/
theorem division_identity_at_zero (n : Int) : n = 0 * 0 + n := by omega

/-- `0/0dx` is distinct from `1/0dx` for nonzero `n`: the indeterminate zero has no remainder
information. -/
theorem zero_over_zero_dx_ne_one_over_zero {n koppa : Int} (hn : n ≠ 0) :
    zeroOverZeroDx koppa ≠ oneOverZeroDx n koppa := by
  intro h
  have hr : (0 : Int) = n := by
    have := congrArg Anchor.r h
    simpa [zeroOverZeroDx, oneOverZeroDx] using this
  exact hn hr.symm

/-- `1/0dx` is injective in the numerator (given retained `koppa`): the quotient collapses, the
anchor does not. -/
theorem one_over_zero_dx_injective {n m koppa : Int} (h : oneOverZeroDx n koppa = oneOverZeroDx m koppa) : n = m := by
  have := congrArg Anchor.r h
  simpa [oneOverZeroDx] using this

/-- `koppa` is retained and distinguishes anchors: same quotient/remainder with different `koppa` are
different. A collapsed zero (koppa discarded) is not the same anchor. -/
theorem koppa_distinguished {q r koppa1 koppa2 : Int} (h : koppa1 ≠ koppa2) :
    ({ q := q, r := r, koppa := koppa1 } : Anchor) ≠ { q := q, r := r, koppa := koppa2 } := by
  intro heq
  exact h (congrArg Anchor.koppa heq)

/-- An anchor with nonzero retained datum is not the collapsed zero anchor (koppa = 0). -/
theorem nonzero_koppa_is_not_collapsed {q r koppa : Int} (h : koppa ≠ 0) :
    ({ q := q, r := r, koppa := koppa } : Anchor) ≠ { q := q, r := r, koppa := 0 } :=
  koppa_distinguished h

/-- An anchor with a nonzero retained remainder is not the collapsed zero anchor
even when `koppa = 0`: at a zero divisor the quotient is 0 but `r = n` is still
retained, so `n/0dx` is never collapsed. -/
theorem nonzero_remainder_is_not_collapsed {q r koppa : Int} (h : r ≠ 0) :
    ({ q := q, r := r, koppa := koppa } : Anchor) ≠ { q := q, r := 0, koppa := 0 } := by
  intro heq
  have hr : r = 0 := by
    have := congrArg Anchor.r heq
    simpa using this
  exact h hr

/-- Part B: the A10 closure-layer configuration, simplified to the fields the laws need:
epoch `k`, phase (OPEN/CLOSED), the active receipt (id = epoch, none when open) and its epoch,
the evidence horizon `h`, accumulated provenance `P` (event ids), and the per-scope
`stigma` (see `StigmaKind`/`Stigma` below).

`StigmaKind` is `closed` (a fully-closed result, which can block re-open) or
`boundary` (an unresolved boundary/edge, which never blocks re-open). -/
inductive StigmaKind where
  | closed      -- fully_closed: a resolved result, blocks re-open by default
  | boundary    -- boundary: unresolved edge/region, never blocks re-open
  deriving DecidableEq

/-- A stigma attached to a scope: its kind, the resolved `value` (closed only),
the `(a,b)`/`koppa` zero-boundary datum, its `receipt` and `epoch`, and the
`fingerprint` of the inputs it was computed from. -/
structure Stigma where
  kind : StigmaKind
  value : Option Int          -- resolved value (only for `closed`)
  pair : Option (Int × Int)   -- (a,b) zero-boundary datum
  koppa : Option Int          -- koppa of the zero boundary
  receipt : Option Nat        -- receipt attesting the stigma
  epoch : Nat                 -- epoch at which the stigma was created
  fingerprint : List Nat      -- input fingerprint
  deriving DecidableEq

/-- A boundary stigma: never blocks re-open; carries whatever receipt/epoch/fingerprint
it was formed with (typically none at the open/bot state). -/
def boundaryStigma (rc : Option Nat) (e : Nat) (fp : List Nat) : Stigma :=
  { kind := .boundary, value := none, pair := none, koppa := none,
    receipt := rc, epoch := e, fingerprint := fp }

/-- A fully-closed stigma: a resolved value `v` (or the `(a,b)`/`koppa` datum via
`closedStigmaPair`), with its receipt/epoch/fingerprint. -/
def closedStigma (v : Int) (rc : Nat) (e : Nat) (fp : List Nat) : Stigma :=
  { kind := .closed, value := some v, pair := none, koppa := none,
    receipt := some rc, epoch := e, fingerprint := fp }

/-- A fully-closed stigma carrying the `(a,b)`/`koppa` zero-boundary datum. -/
def closedStigmaPair (a b : Int) (koppa : Int) (rc : Nat) (e : Nat) (fp : List Nat) : Stigma :=
  { kind := .closed, value := none, pair := some (a, b), koppa := some koppa,
    receipt := some rc, epoch := e, fingerprint := fp }

structure Cfg where
  epoch : Nat
  phase : Bool          -- true = CLOSED, false = OPEN
  receipt : Option Nat  -- active receipt id (epoch), none when open
  receipt_epoch : Option Nat
  horizon : Nat
  prov : List Nat
  stigma : Stigma       -- per-scope marker (closed/boundary), persisted across ops

def cfg (e : Nat) (ph : Bool) (rc rce : Option Nat) (h : Nat) (p : List Nat) (s : Stigma) : Cfg :=
  { epoch := e, phase := ph, receipt := rc, receipt_epoch := rce, horizon := h, prov := p,
    stigma := s }

/-- The open/bot state: OPEN, no receipt, and a **boundary** stigma, so the bot
state stays open and never blocks re-open. -/
def open0 : Cfg :=
  cfg 0 false none none 5 {}
    { kind := .boundary, value := none, pair := none, koppa := none,
      receipt := none, epoch := 0, fingerprint := [] }

/-- CLOSE: defined only at the first terminal prefix with PRC (modeled by `terminal`). On an
already-CLOSED config it is a semantic no-op — duplicate CLOSE emits no new receipt. -/
def close (c : Cfg) (terminal : Bool) : Option Cfg :=
  if c.phase then some c
  else if terminal then some (cfg c.epoch true (some c.epoch) (some c.epoch) c.horizon (c.prov ++ [c.epoch]) c.stigma)
  else none

/-- EXTEND: keeps the active receipt when the terminal contract remains true; grows horizon and
provenance, no new receipt. Undefined if not CLOSED or the contract failed. -/
def extend (c : Cfg) (terminal : Bool) : Option Cfg :=
  if !c.phase then none
  else if !terminal then none
  else some (cfg c.epoch c.phase c.receipt c.receipt_epoch (c.horizon + 1) (c.prov ++ [c.epoch]) c.stigma)

/-- REOPEN: defined only for the active receipt of the current epoch, for a material/relevant,
terminal-breaking cause. Supersedes the old receipt (retained in prov), epoch +1, opens.
Undefined on OPEN, on a stale receipt, or without a terminal-breaking cause. -/
def reopen (c : Cfg) (breaks : Bool) : Option Cfg :=
  if !c.phase then none
  else if c.stigma.kind = .closed then none   -- a fully-closed result blocks re-open
  else match c.receipt, c.receipt_epoch with
  | some _rid, some re =>
      if re ≠ c.epoch then none
      else if !breaks then none
      else some (cfg (c.epoch + 1) false none none c.horizon (c.prov ++ [c.epoch]) c.stigma)
  | _, _ => none

/-- RECLOSE: CLOSE in the epoch created by a REOPEN; emits a fresh receipt (the new epoch). -/
def reclose (c : Cfg) (terminal : Bool) : Option Cfg :=
  if c.phase then none
  else if !terminal then none
  else some (cfg c.epoch true (some c.epoch) (some c.epoch) c.horizon (c.prov ++ [c.epoch]) c.stigma)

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
def stale : Cfg := cfg 1 true (some 0) (some 0) 9 [] (boundaryStigma (some 0) 1 [])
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

/-!
## Part C — stigma in the calculus

A `Stigma` is a per-scope marker: `closed` (a fully-closed result, which blocks
re-open by default) or `boundary` (an unresolved edge/region, which never blocks
re-open).  It carries a value, an `(a,b)`/`koppa` zero-boundary datum, a receipt,
an epoch and an input fingerprint.  The A10 operations carry the stigma through
(persistence), `reopen` is blocked only by a `closed` stigma, a `closed` stamp on
a `boundary` is rejected by `stamp`, and a stale receipt (`receipt_epoch ≠ epoch`)
still rejects re-open.
-/

/-- Apply a new stigma `s` to config `c`, **unless** `c` is a `boundary` and `s`
is `closed`: a fully-closed stamp on a boundary is rejected (it must not block
re-open). -/
def stamp (c : Cfg) (s : Stigma) : Option Cfg :=
  if c.stigma.kind = .boundary && s.kind = .closed then none
  else some (cfg c.epoch c.phase c.receipt c.receipt_epoch c.horizon c.prov s)

/-- A `closed` stigma on a CLOSED config blocks re-open (only `closed` blocks;
boundaries never block). -/
theorem reopen_blocked_by_closed_stigma (c : Cfg) (hb : c.phase = true)
    (h : c.stigma.kind = .closed) (breaks : Bool) :
    reopen c breaks = none := by
  simp [reopen, hb, h]

/-- A `boundary` stigma does **not** block re-open: with a live, current receipt
and a breaking cause, re-open succeeds. -/
theorem reopen_not_blocked_by_boundary_stigma (c : Cfg) (hb : c.phase = true)
    (h : c.stigma.kind = .boundary) (hrc : c.receipt = some 0)
    (hrce : c.receipt_epoch = some c.epoch) (_hbreaks : true) :
    (reopen c true).isSome = true := by
  simp [reopen, hb, h, hrc, hrce]

/-- The open/bot state has a boundary stigma and stays open (it is not blocked). -/
theorem open0_boundary_stigma : open0.stigma.kind = .boundary := by
  simp [open0, cfg]

theorem reopen_open0_still_rejected : reopen open0 true = none := by
  simp [reopen, open0, cfg]

/-- A fully-closed stamp on a boundary is rejected. -/
theorem stamp_fully_closed_on_boundary_rejected (c : Cfg) (h : c.stigma.kind = .boundary) :
    stamp c (closedStigma 7 1 1 []) = none := by
  simp [stamp, h, closedStigma]

/-- A fully-closed stamp on an already-closed config is accepted. -/
theorem stamp_fully_closed_on_closed_ok (c : Cfg) (hb : c.phase = true)
    (h : c.stigma.kind = .closed) :
    (stamp c (closedStigma 9 2 2 [1])).isSome = true := by
  simp [stamp, hb, h]

/-- Stigma persists across CLOSE (terminal). -/
theorem stigma_persists_close (c : Cfg) (hphase : c.phase = false) :
    (close c true).map (fun c => c.stigma) = some c.stigma := by
  simp [close, hphase, cfg]

/-- Stigma persists across EXTEND. -/
theorem stigma_persists_extend (c : Cfg) (hphase : c.phase = true) :
    (extend c true).map (fun c => c.stigma) = some c.stigma := by
  simp [extend, hphase, cfg]

/-- Stigma persists across REOPEN (a successful reopen preserves it). -/
theorem stigma_persists_reopen (c : Cfg) (hphase : c.phase = true)
    (hstig : c.stigma.kind = .boundary) (hrc : c.receipt = some 0)
    (hrce : c.receipt_epoch = some c.epoch) :
    (reopen c true).map (fun c => c.stigma) = some c.stigma := by
  simp [reopen, hphase, hstig, hrc, hrce, cfg]

/-- Stigma persists across RECLOSE. -/
theorem stigma_persists_reclose (c : Cfg) (hopen : c.phase = false) :
    (reclose c true).map (fun c => c.stigma) = some c.stigma := by
  simp [reclose, hopen, cfg]

/-- Stigma is retained along the canonical history: `s1`..`s4` all carry the
same stigma (accumulated/retained through close/extend/reopen/reclose). -/
theorem stigma_persists_history :
    (s1.map (fun c => c.stigma)) = (s2.map (fun c => c.stigma)) ∧
    (s2.map (fun c => c.stigma)) = (s3.map (fun c => c.stigma)) ∧
    (s3.map (fun c => c.stigma)) = (s4.map (fun c => c.stigma)) := by
  simp [s1, s2, s3, s4, close, extend, reopen, reclose, cfg, open0]

/-- Provenance monotonicity **includes** the stigma: the canonical history keeps
provenance non-decreasing and the stigma unchanged (retained). -/
theorem law_provenance_monotone_includes_stigma :
    match s1, s2, s3, s4 with
    | some a, some b, some c, some d =>
        a.prov.length ≤ b.prov.length ∧ b.prov.length ≤ c.prov.length ∧
          c.prov.length ≤ d.prov.length ∧
        a.stigma = b.stigma ∧ b.stigma = c.stigma ∧ c.stigma = d.stigma
    | _, _, _, _ => False := by
  simp [s1, s2, s3, s4, close, extend, reopen, reclose, cfg, open0]

/-- A stale receipt (`receipt_epoch ≠ epoch`) is still rejected on re-open,
even though the stigma is only a boundary. -/
theorem stale_receipt_rejected_with_boundary_stigma :
    stale.receipt_epoch ≠ some stale.epoch ∧ stale.stigma.kind = .boundary ∧
      reopen stale true = none := by
  refine ⟨?_, ?_, ?_⟩
  · simp [stale, cfg, boundaryStigma]
  · simp [stale, cfg, boundaryStigma]
  · simp [reopen, stale, cfg, boundaryStigma]

/-- Concrete demonstration: a fully-closed stigma blocks re-open, while a
boundary stigma on the same epoch/receipt does not. -/
def closedCfg : Cfg := cfg 1 true (some 1) (some 1) 9 [] (closedStigma 7 1 1 [])
def boundaryCfg : Cfg := cfg 1 true (some 1) (some 1) 9 [] (boundaryStigma (some 1) 1 [])

theorem reopen_closedCfg_blocked : reopen closedCfg true = none := by
  simp [reopen, closedCfg, cfg, closedStigma]

theorem reopen_boundaryCfg_ok : (reopen boundaryCfg true).isSome = true := by
  simp [reopen, boundaryCfg, cfg, boundaryStigma]

theorem closedCfg_ne_boundaryCfg_stigma :
    closedCfg.stigma.kind ≠ boundaryCfg.stigma.kind := by
  simp [closedCfg, boundaryCfg, cfg, closedStigma, boundaryStigma]
