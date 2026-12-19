# Seat H — Non-closure as co-induction / productive structures / lazy thunks

**Lane:** non-closure, co-induction/productive structures/lazy thunks (new seat, batch 1).
**Status:** prototype built and run (`H_coinduction_demo.py`, exit 0; `H_measured.json`, 12/12 self-checks true).
**Simulation only** — in-process Python timings and allocations, single machine. No hardware/throughput/photonic claim.

## The idea

Under non-closure some structures do not finish. A stream is **productive** when every finite
prefix is computable: there is no final value to wait for, only an ongoing relationship to
observe. This prototype makes that runnable as a lazy stream of memoized cells (lazy thunks)
plus a **stigma** per cell — the marker that records what is closed, to what value, at what
epoch, on what input fingerprint — so a partially-closed result can be **resumed** (unchanged
cells reused) and **re-opened** (cells whose inputs changed, or the not-yet-produced tail)
without being mistaken for fully closed.

The strict/eager baseline is a correct one: materialize the whole structure to a bound `N` and
truncate to the observed prefix `k` (same recurrence, same values, same modulus), plus a full
recompute for every repeated observation. It is not a strawman — it is the naive rebuild, and
at `k = N` it wins, which is the honest control.

## Model

- **Values:** `int`/`Fraction` (resolved), `Bnd(rem, kappa)` (boundary: division by zero,
  retains the operand and a zero-boundary kappa; `0/0` vs `nonzero/0` distinguished),
  `Bot` (non-termination / never produced).
- **Stigma(scope, value, receipt, epoch, in_fp, kind)** — `kind ∈ {closed, boundary, bot}`.
  The `in_fp` is the fingerprint of the cell's current inputs; it is what makes resumption a
  comparison instead of a recompute.
- **States (kept distinct):**
  - `fully_open` — nothing produced.
  - `partially_closed` — ≥1 cell produced, but the structure is not a finite fully-closed
    result: an infinite/productive tail is open, or a boundary/bot is present. This is the
    normal state of a stream, and it is *never* fully closed unless it is finite and exhausted.
  - `fully_closed` — finite stream, all cells closed, no boundary/bot. **Only this state
    blocks re-opening by default.**
- **Recompute rule:** re-observe the first `k`; resume a cell iff its stigma exists, its input
  fingerprint still matches, and it is not force-reopened; otherwise re-open and recompute,
  minting a fresh stigma. A boundary is never treated as a clean closed value; a stale-root
  "reuse the memoized prefix" variant is explicitly shown to go wrong.

## Measured (real run of `H_coinduction_demo.py`, exit 0)

### E1 — co-recursive stream: observe k vs materialize N then truncate

Stream: `s_i = (s_{i-1} + s_{i-2}) mod 2^32-7` (pure Fibonacci with all scales 1) — element `i`
is defined from the stream's own earlier elements (co-recursive), computed lazily and memoized.

| k | N | unused tail | lazy observe k | strict materialize N → truncate | strict/lazy | prefix exact? |
|---|---|---|---|---|---|---|
| 1000 | 1,000,000 | 999,000 | 0.0027 s | 0.1903 s | **70.3×** | yes |
| 5000 | 1,000,000 | 995,000 | 0.0148 s | 0.1814 s | **12.2×** | yes |
| 200,000 | 200,000 | 0 | 0.8152 s | 0.0370 s | 0.05× | yes |

The differential is the **unused tail**: observing 1000 of a million-element structure costs
what 1000 cells cost, not what a million cost. At `k = N` there is no unused tail and the
eager baseline wins, because per-cell stigma minting is real work (~4 µs/cell) that a bare int
loop does not pay. That is the crossover control, not a failure of the idea.

### E2 — repeated observation of the same prefix (reactive re-render / re-query)

`k = 3000`, first observe + 99 re-observes.

| variant | lazy total | strict total | strict/lazy | what happened |
|---|---|---|---|---|
| (a) with root stamp | 0.0091 s | 0.0461 s | **5.0×** | first observe builds 3000 cells; every unchanged re-observe is O(1) (~1 µs) and reuses the root |
| (b) per-cell stigma, no stamp | 0.3607 s | 0.0440 s | 0.12× (~8.3× slower) | every re-observe is O(3000) stigma checks; avoids recomputation but pays a provenance check per cell |
| (c) one late input changes at 2500 | — | — | 0.11× | 2500 resumed, 500 re-opened; lazy re-observe 0.0051 s vs strict full recompute 0.0006 s |

Row (a) is the reactive-systems payoff: 100 observations of an unchanged prefix cost about one
build. Rows (b)/(c) are the honest cost of the stigma: in CPython a per-cell provenance check
(or a re-minted stigma) costs more than a bare integer recompute, so incremental re-observation
wins on *unchanged* prefixes and on *partial* observation, not on a full re-walk with a dirty
suffix. The mechanism is exact (resumed/re-opened sets are correct and verified); it is not a
free per-element speedup.

### E3 — memory

`observe 20,000` of an infinite stream vs materialize 1,000,000: tracemalloc peak
9.15 MB vs 40.6 MB → **4.44×** less retained structure (the lazy retains the 20k memoized
cells; the strict materializes all N).

### E4 — stigma / partial closure on a productive structure

Stream `s_i = nums[i] / dens[i]` with `dens[2] = 0` (a boundary, not a zero).

| step | resumed | re-opened | state | boundary left? |
|---|---|---|---|---|
| observe 6 (boundary at index 2) | — | 0–5 | partially_closed | yes (`Bnd(rem=13,kappa=1)`) |
| re-observe 8, unchanged inputs (extend the open tail) | 0–5 | 6–7 | partially_closed | yes |
| change `dens[2]` 0 → 5, re-observe 8 | 0,1,3,4,5,6,7 (7 of 8) | 2 | partially_closed | **no** — all 8 closed; still `partially_closed` only because the stream is infinite (tail open) |
| force-reopen cell 2 after the fix (control) | 7 of 8 | 2 | — | recomputes to `Fraction(13,5)` — the stigma is a cache, not a lock |
| finite fully-closed `2/1,4/2,6/3,8/4`, observe 4 twice | — | — | fully_closed → fully_closed | no |
| ↳ second observe (unchanged) | — | — | fully_closed, `reused_root=true`, re-opened `[]` | blocks by default |
| ↳ force-reopen all 4 (control) | — | 0–3 | — | values stable |
| naive "memoized prefix = closed / reuse root" on an input change | — | — | — | **stale**: keeps `Bnd(rem=13,kappa=1)` at index 2 where the stigma path returns `Fraction(13,5)` |

The stigma is what makes the partially-closed row recomputable: the prefix is kept and resumed,
the open tail is extended, and a changed input re-opens exactly the cells whose inputs changed
(one cell, not the whole prefix). Only the finite, fully-closed stream blocks by default, and
force-reopen proves the block is a default, not a lock. The naive variant is the falsifier:
reusing the memoized prefix on an input change returns a stale boundary; the stigma-aware path
does not.

## What the stigma adds (and what it costs)

1. **Correct resumption** of still-valid cells (work not redone) and **correct re-opening** of
   changed/boundary cells (no stale reuse) — E4 rows 3, 5, 6.
2. A machine-checkable three-way state (`fully_open` / `partially_closed` / `fully_closed`),
   where only the last blocks by default — the gap the open/closed binary missed.
3. **Cost:** per-cell provenance is not free. It is amortized by partial observation (E1:
   12–70× while a tail is unused) and by unchanged re-observation (E2a: 5.0× over 100 rebuilds),
   and it is a net loss on a full re-walk with a dirty suffix (E2b/c) or a full build at `k = N`
   (E1 row 3). Use it for incremental/partial observation, not as a drop-in faster evaluator.

## Open questions (working seed)

- Where should the stigma live — in `e`, in `π`, or a separate epoch/provenance layer? The
  prototype keeps it a sidecar per cell.
- Is a boundary `Bnd` "closed" for resumption when its inputs are unchanged, or always open
  pending a decision? The prototype resumes it if the fingerprint matches, but classifies the
  structure as `partially_closed` whenever any boundary/bot is present.
- Version-based invalidation (a cell is dirty iff a dependency's version changed, an integer
  compare instead of a fingerprint) would cut the E2b/c check cost; not implemented here, and
  it would still not remove the stigma-minting cost on recomputed cells.

## Files

- `H_coinduction_demo.py` — prototype (stdlib; exits 0; prints JSON, writes `H_measured.json`).
- `H_measured.json` — 8-key result object (`application`, `end_user`, `use_cases`, `baseline`,
  `measured`, `demo_path`, `bottom_line`, `falsifier`) plus `simulation_only`/`hardware_claim`/
  `timing_note`; `measured.self_checks` carries 12 assertions (prefix equality, resumed/re-opened
  partitions, naive staleness, force-reopen equality, finite-closed blocking).
- Ratios are min-of-reps wall-clock on this machine and shift a few percent between runs;
  `H_measured.json` is authoritative for the numbers quoted above.