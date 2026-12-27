# Seat A — Non-closure addendum: partial closure and the stigma for recomputation

**Seat:** A (photonic compute architect) — re-send, non-closure reframe.
**Prior artifacts kept:** `koppa_zero_anchor.py`, `measured.json` (not re-derived;
the prototype was not re-run for its numbers).
**New artifacts:** `nonclosure_checks.py` (exit 0), `nonclosure_measured.json`
(detailed), `nonclosure_addendum.json` (8-key deliverable).
**Scope:** simulation only. No photonic-hardware, throughput, or speed claim.

---

## 1. Prior result — kept, not redone

From `APPLICATION_NOTE.md` / `measured.json` (2000 shifts, anchor `2/6`, seed 7):

| Quantity | Deferred (carry anchor+δ) | Naive from-scratch rebuild |
|---|---|---|
| per shift | **~0.9 µs** | **~527 µs** |
| total (2000) | ~1.8 ms | ~1.05 s |
| ratio | **~650× median** (416–924× across 5 runs) | 1× |
| scaling when k doubles | ~1.9–3.7× (≈linear) | ~3.6–4.8× (≈quadratic) |

- Exactness: deferred and naive agree on `(value, koppa, π-length)` at **all 2000
  steps — 0 mismatches**; **4 boundary steps** (`a == 0`), never raises.
- `1/0dx`: total anchor gives `(q,r)=(0,n)`, koppa=n retained, injective in n,
  `0/0=(0,0)` distinct; a plain numeric evaluation of `1/0` raises
  `ZeroDivisionError` while the anchor does not. A collapsed zero loses 5 of 5
  numerators.
- DEC-JZ (nhf-core): decrements exactly to zero in `a` iterations for every
  swept value; at 8 levels, `100` is not representable and **aliases to 4**
  (`100 % 8`) — the register triggers only for values its width holds.
- Dynamic CRT (photonic-vre, 14 moduli): recovers koppa=4,000,000,000 exactly;
  truncation to 9 moduli yields koppa mod product, not koppa.
- Prior falsifier: 6/6 pass (F1–F6).

A fresh run of the prior prototype reproduces the same invariant (0 mismatches,
4 boundary steps, all falsifiers green); its timings land in the same band
(0.47–0.80 µs deferred, 289–527 µs naive, ~610–613× total). Timings are
noise-dominated at a ~1 ms total; the equivalence and falsifier results are
not.

---

## 2. What non-closure changes in my domain

### 2.1 Is closure ever required, or only local/optional?

**Only local and optional — and only when a consumer contract demands a total
value.** In my domain the operation `b/a` is *partial*: undefined at `a == 0`.
The default path never closes it: a 2000-step trace performs **0 CLOSE
operations** (C2). The anchor's `div_anchor(n,0) = (0,n)` is a
**representation-level totalization** (a pair replaces the value), not closure
of the relation — the ratio value stays open (`None`), and that distinction is
the whole point.

Closure becomes required only when a downstream consumer needs a scalar at
`a == 0`. C1 puts three policies on one open anchor (`0/5dx`, koppa=5):

| Consumer policy | Downstream result |
|---|---|
| retain koppa | `5` |
| collapse to zero | `0` |
| halt / refuses | refused — closure undefined |

Three distinct outcomes from one anchor: **the math does not select a policy**,
so closure is a local consumer decision, not a global stance. Control: closing
where `a != 0` is refused (`closure_not_required_control`), so closure is not
available globally either. In set-calculus terms, CLOSE needs a terminal
contract Θ_x and a witness W_k; my receipt is a *stub* (policy + closed value +
`witness_ok`), which is a documented blocker (§5).

### 2.2 What does "open" mean operationally?

Open is a **first-class, monotone, evidence-bearing state**, not an exception
and not silence:

- `value is None` at `a == 0` — no `inf`, no `NaN`, no coercion to zero
  (C3: zero non-exact/coerced values in 2000 steps);
- `koppa` is retained at every boundary step (4/4) and stays in π after leaving
  the boundary;
- the state is decidable (`is_boundary`), shiftable (`shifted`), and hashable
  (digest) — so it can be observed, carried, and audited;
- π is append-only and strictly monotone (length == step index after every
  shift), and every past boundary step is **recoverable with its datum from π
  alone** (4/4 replayed, koppa == b at each);
- a rewritten receipt changes the chain digest (tamper-evident);
- the default path never closes, so openness is the default stance, with
  closure entering only by consumer choice (C1).

So "open" operationally means: *the outside of the partial operation is
represented as a total carrier state with a retained datum and an audit trail,
and nothing is forced to resolve.*

### 2.3 Does the deferred 1/0dx recompute get stronger/different under non-closure?

The **measured equivalence does not change** — 0 mismatches over 2000 steps,
4 boundary steps — but the **claim gets stronger and re-read**:

- Under a closure-centric reading, the 4 boundary steps are "exceptions
  handled" and the recompute is a workaround around them.
- Under non-closure, the 4 boundary steps are **open observations**: the
  carrier is total at every step, the *operation* is partial only at `a == 0`,
  and the recompute never needs a value there. The deferred path is total over
  every step including open ones, with partiality explicit (eager resolve
  undefined at exactly the 4 boundary steps, koppa retained, no coercion) and
  **productive**: the observation at sampled prefixes (1–5, 50, 500, 999, 1000,
  1500, 1999, 2000) is identical with or without the future shifts — no future
  knowledge required.

Cost-wise the prior ~650× differential is unchanged in kind: it is still
"incremental carry vs replay-from-origin", not "avoid an exception". Under
non-closure the reason is cleaner — you are recomputing around no exception,
you are carrying `(anchor, deltas)` and never materializing a value at `a == 0`.

---

## 3. Partially-closed result and its stigma (new)

A result under non-closure is not binary. `1/0dx` has a **natural
partially-closed state**:

- **division is closed** at the total anchor: `(q, r) = (0, 5)` for `5/0dx`;
- **ratio.value is open**: no numeric value, koppa = 5 retained.

That split is the partial closure. What it needs for recomputation is a
**stigma** — a marker recording *which scope/sub-result is closed, to what
value/receipt, at what time/epoch*, so a recompute can resume from the closed
scope instead of restarting, without mistaking partial for fully closed (which
would block re-opening) and without losing it as fully open.

### 3.1 Stigma shape (measured)

For `5/0dx`:

```json
{"scope_set": ["division", "ratio.value"],
 "closed_scopes": [{"scope": "division", "value": [0, 5],
                    "receipt": null, "epoch": 0}],
 "open_scopes": ["ratio.value"],
 "partial": true, "fully_closed": false,
 "resume_point": {"a": 0, "b": 5, "koppa": 5, "epoch": 0,
                  "pi_length": 0, "shift_index": 0}}
```

The stigma carries: scope, closed value `(q,r)`, receipt (cause/policy/witness
when a CLOSE occurred), epoch, π-length/shift index, and the open scopes.

### 3.2 What the checks show (`nonclosure_checks.py`, C5, exit 0)

| Check | Result |
|---|---|
| natural partial state of `1/0dx` | `partial=True`, `fully_closed=False`, division closed `(0,5)`, `ratio.value` open |
| stigma is a projection (rebuild from π + state) | matches scope sets, open-scope π evidence, resume point |
| `fully_closed=True` stamp on a boundary | **rejected** — "inconsistent: fully_closed with open scopes ['ratio.value']" (control must fire) |
| legit full closure on a resolved anchor (`3/9`) | validates, `fully_closed=True` |
| resume from stigma at boundary index 6, 1994 steps remaining | **0 mismatches** vs the full trace |
| facts survive without separate stored state | true (stigma rebuilt; π open-scope evidence present) |

### 3.3 Why this matters for recomputation

- **Keep partial progress:** the closed division scope `(q,r)` is the resume
  point; the recompute applies later deltas from there instead of redoing
  division from the origin (0 mismatches over 1994 remaining steps).
- **Don't mistake partial for fully closed:** a `fully_closed` stamp while
  `ratio.value` is open is rejected, so a partial result cannot block a later
  re-open.
- **Don't lose it as fully open:** the stigma is rebuilt from π + current
  fields, and the open scope is justified by a π boundary event, so discarding
  the stigma object loses nothing the provenance does not already carry.
- **Re-open still works:** C4 shows REOPEN is a new epoch that retains the old
  receipt in π, clears the active receipt, and does **not** choose the new
  public state — A9 recomputes it from anchor+shift (`(1,12) → 12`, differing
  from the closed policy value `5`, matching the naive replay).

**Recompute rule the stigma implies:** resume closed scopes, keep open scopes
open, and stamp `fully_closed` only when *all* scopes are closed. The default
path needs no stigma at all (0 closures); it appears at a boundary, and it is
derived, not independent state.

---

## 4. What non-closure adds to the prior result

- **Openness is the default, not a fallback:** 0 CLOSE in the default 2000-step
  path; the 4 boundary steps are open observations with koppa retained and
  recoverable from π (C2).
- **Closure is a three-way consumer choice** with distinct downstream outcomes
  (5 / 0 / refused), and is unavailable where `a != 0` (C1) — local/optional,
  not global.
- **A third state exists:** partially closed (division closed, value open) at
  every boundary — neither "open" nor "closed" (C5).
- **The stigma makes partial closure recomputation-safe:** 0 mismatches
  resuming from boundary index 6 over 1994 steps; misuse (fully closed while
  open) is rejected; the stigma is derivable and cannot be lost as fully open
  (C5).
- **Prior results unchanged:** 0 mismatches / 2000, 4 boundary steps, prior
  falsifier 6/6, and the C1–C5 checks all pass (exit 0).

---

## 5. Blockers and workarounds

| Blocker | Workaround adopted |
|---|---|
| `koppa` is a single current datum (overwritten when leaving the boundary); past koppa live only in π | C2/C5 replay π to recover every boundary datum; future instrument = koppa-set/Merkle root in the anchor state, rather than pretending the current field is cumulative |
| Closure receipt is a stub, not a full set-calculus `C_k` (no Θ_x, W_k, rule profile) | `witness_ok` recorded; the check does not claim a full `C_k`; future instrument = Θ_x/W_k-bearing receipt |
| `koppa` has no formal type; no Mathlib; receipts are runtime dicts | exact `Fraction`/bigint arithmetic keeps values exact; claims are operational (state/receipt/audit), not kernel-checked |
| Stigma is rebuilt from π + state, not a state field (anchor schema unchanged) | C5 rebuilds and compares scope sets/open-scope evidence/resume point; future instrument = stigma/root field if O(1) access without π replay is needed |
| Prior limits stand: `dt_verify` exact-rational CLI absent; 256-bit wide ALU absent; fixed-width register ALU used with measured aliasing (100 → 4 at 8 levels) | `Fraction`/bigint exact oracle; register ALU for the DEC-JZ trigger only, with the representability limit measured, not hidden |

---

## 6. Run and artifacts

```
python3 nonclosure_checks.py     # exit 0; writes nonclosure_measured.json + nonclosure_addendum.json
```

Runtime ~0.6 s. Exit 0 iff all of C1–C5 pass, the prior invariant holds
(0 mismatches / 2000), and the prior falsifier is still green.

| File | Status | Purpose |
|---|---|---|
| `koppa_zero_anchor.py` | prior, kept | deferred 1/0dx anchor + recompute vs naive (exit 0) |
| `measured.json` | prior, kept | prior measured numbers (regenerated on each prior-script run; timings vary) |
| `nonclosure_checks.py` | new | C1–C5 non-closure checks, exit 0 |
| `nonclosure_measured.json` | new | detailed measured results incl. blockers/workarounds |
| `nonclosure_addendum.json` | new | 8-key addendum deliverable |
| `helper/` | prior | Rust driver over `nhf-core` + `photonic-vre` |

**Bottom line:** non-closure adds a third state to seat A's result — partially
closed, with a stigma — and makes it operationally usable: division closed at
`(0,n)`, ratio open, stigma recording scope/value/receipt/epoch/π-length,
resumable with 0 mismatches, refusing to over-claim full closure, and derivable
from π so nothing is lost as fully open. Closure remains local and optional,
required only when a consumer contract needs a total value; the default path
never closes.

Simulation only — no photonic-hardware or throughput claim.