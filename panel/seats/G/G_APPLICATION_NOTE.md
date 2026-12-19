# Seat G — Partially-closed results and the stigma (marker) for recomputation

**Lane:** non-closure, partiality/domain (new seat, batch 1).
**Status:** prototype built and run (`G_stigma_demo.py`, exit 0; `G_measured.json`).
**Simulation only** — no hardware/photonics claim.

## The idea (stigma)
Under non-closure a result is not simply *open* or *closed*. It can be **partially closed**:
resolved/closed at some sub-scopes or boundary, but open elsewhere. A **stigma** (marker)
captures that partial closure — *which scope* is closed, *to what value/receipt*, *at what
epoch*, and *on what input fingerprint* — so recomputation can **resume** a scope whose
inputs still match and **re-open/recompute** one whose inputs changed or which is a
boundary. The stigma is what makes a partially-closed result *recomputable*:
keep the partial progress, don't mistake it for fully closed (which would wrongly
block re-opening), and don't lose it as fully open.

## Model (values, stigma, states)
- **Values:** `Bot` (non-termination), `Num(n)` (resolved scalar), `Bnd(rem, kappa)`
  (boundary / division by zero: quotient 0, remainder rem, zero-boundary datum kappa;
  `0/0` distinguished from `nonzero/0` via kappa).
- **Stigma(scope, value, receipt, epoch, in_fp, kind)** — `kind ∈ {closed, boundary}`.
- **Partial** = root + per-scope stigmas + open/closed scopes.
- **States (kept distinct):**
  - `fully_open` — no stigmas / everything open.
  - `partially_closed` — ≥1 stigma, but root is `Bnd`/`Bot`, or some scope open, or a
    boundary present. (The normal non-closure state.)
  - `fully_closed` — root `Num`, every scope closed, all input fingerprints still valid,
    no boundary/bot. **Only this state blocks re-opening by default.**
- **Recompute rule:** resume a scope iff its stigma exists *and* its input fingerprint
  still matches *and* it is not force-reopened; otherwise re-open and recompute, minting
  a fresh stigma. `Bnd`/`Bot` are never treated as fully closed; stigmas are never
  discarded as fully open.

## Measured (real run of `G_stigma_demo.py`, 6 scenarios, exit 0)
| scenario | result | state | resumed / reopened | notes |
|---|---|---|---|---|
| `(x/y)+(z*w)`, y: 0→2 (stigma) | `Bnd(0,0)` → `Num(13/2)` | partially_closed → fully_closed | `m1` / `d, s` | exact vs Fraction; naive stale (reuses old Bnd root) |
| `(x/y)+(z*w)`, y: 2→0 (stigma) | `Num(13/2)` → `Bnd(0,0)` | fully_closed → partially_closed | `m1` / `d, s` | exact=None (boundary); naive stale |
| eager vs partial, y: 0→2 | eager ABORTS (`ZeroDivisionError`, 1 step before abort) vs partial NO abort | — | — | partial retains boundary, re-resolves to `Num(13/2)` after shift |
| eager vs partial, y: 2→0 | eager completes (3 steps, y≠0) vs partial NO abort | — | — | partial retains `Bnd` on shift to 0 |
| `x/(nonterminating y) + z*w` (⊥) | root `Bot`, bot_scopes `d,s` | partially_closed | — | ⊥ propagates and stays OPEN (no stigma ⇒ not treated as closed) |
| fully closed `3*4`, unchanged then force-reopen | `Num(12)` → `Num(12)` → `Num(12)` | fully_closed → fully_closed | `c1` / force-reopen `c1` | reuses root unless forced; force-reopen recomputes same (control fires) |

Key behavior: on the y shift, the scope whose inputs did **not** change (`z*w`, m1) is
**resumed** from its stigma, while the scope whose input changed and was a boundary
(`x/y`, d) and its dependent (`add`, s) are **re-opened/recomputed** — and the result is
**exact** (`13/2` vs `Fraction`). The stigma is validated **per sub-scope** (each scope's
own input fingerprint), not root-only (B: a root-only check can pass while serving stale
sub-scope progress). The **strict/eager baseline aborts** at div-by-zero (after 1 step in)
while the partial evaluator **retains the boundary and does not abort**, then re-resolves to
the exact value when the denominator becomes nonzero. **⊥/nontermination propagates and stays
open** (never silently collapsed). A naive "non-⊥ means closed / reuse root" variant goes
**stale** — the falsifier/control. A fully-closed constant **reuses its root** unless
explicitly force-reopened, and force-reopen recomputes to the same value (control fires).

## What the stigma adds
1. Correct **resumption** of still-valid sub-results (work not redone).
2. Correct **re-opening** of boundaries/changed inputs (no stale reuse).
3. A machine-checkable distinction between **fully closed** (blocks re-open by default)
   and **partially closed** (recomputable) — the gap the old open/closed binary missed.

## Open questions (working seed)
- Where does the stigma live: in `e`, in `π`, or a separate field? (Prototype keeps it a
  sidecar per scope; the design question is whether the calculus needs it in the term or
  a provenance/epoch layer.)
- Is a boundary (`Bnd`) "closed" for resumption purposes when its inputs are unchanged, or
  always "open" pending a decision? (Prototype resumes it if the fp matches, but classifies
  the *expression* as partially_closed while any boundary is present.)
- Receipt granularity: what exactly does a receipt attest (value? provenance? epoch?).

## Files
- `G_stigma_demo.py` — prototype (stdlib; exits 0; prints JSON, writes `G_measured.json`).
- `G_measured.json` — 8-key result object (application, end_user, use_cases, baseline,
  measured{scenarios,summary}, demo_path, bottom_line, falsifier, simulation_only/hardware_claim).
