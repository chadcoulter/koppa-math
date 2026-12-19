# Seat I — non-closure as universal-algebra non-closure + open/transition systems

**End user:** a systems/semantics researcher — someone who works on algebra
carriers, transition systems, bisimulation/equivalence checking, and incremental
observation of systems that may never halt, and who needs a runnable way to see
what an open or non-closed structure buys over a closed/terminal one.

**What this is.** One stdlib-only Python prototype with three demos, all driven by
a single script (exit 0, ~0.07 s, writes `I_measured.json` next to it):

1. **Universal-algebra non-closure.** The carrier ℕ is *not* closed under `sub`
   or `div`: `2-5 = -3`, `7/2 = 7/2`, `1/0` is a retained boundary, `0/0` is
   undefined. Those results are "outside" the carrier, so they are represented as
   deferred outside values (`neg` / `frac` / `boundary` / `undef`) with a
   content-addressed receipt and an append-only provenance chain — not raised and
   not truncated.
2. **Open/transition systems.** An 8-state counter that ticks modulo 8 has *no
   required terminal state*. It is observed exactly (cycle detection + trace
   prefixes, so the state at step 1003 is exact after 8 steps) and is bisimilar
   to a renamed copy via a **greatest fixpoint** (coinductive). A
   **terminal-anchored least fixpoint** closed baseline certifies 0 pairs for it
   because there is no terminal; a control system *with* a terminal is certified
   9/9 by the same baseline.
3. **Stigma (partially-closed results).** An expression `x/y + (a-b) + 3*4` is
   initially partially closed: `3*4` is closed, `7/2` and `2-5` are outside, root
   `25/2` outside. On a shift it resumes the closed scope and re-opens the
   outside ones (partially closed → fully closed → boundary → fully closed). A
   fully closed root with unchanged inputs resumes; only explicit force-reopen
   recomputes, and it returns the same value. For an open system the observation
   is a **closed observed prefix + open remainder**, so recomputation continues
   from the boundary instead of restarting.

## Representation

- **Outside value** (`Res`): `status` ∈ {`closed`, `outside`}, `kind` ∈
  {`in_N`, `neg`, `frac`, `boundary`, `undef`}, numeric `value` when the result
  has one, `kept` for a retained `1/0` numerator, `receipt` (content-addressed:
  same name/kind/operand receipts/value ⇒ same receipt, so a recomputed-but-
  unchanged scope does not force its parents to reopen), and `prov` (append-only
  `epoch:name:kind` events, never shortened).
- **Operations** (`op_add/sub/div/mul`) return a closed ℕ value when the exact
  result is in ℕ, otherwise an outside value; division by zero returns `boundary`
  (numerator retained) for `n/0`, `n≠0`, and `undef` for `0/0`. Exact arithmetic
  is `Fraction` (stdlib), so the oracle and the deferred path cannot drift.
- **Closed-carrier baselines.** `closed_partial` = the correct partial-function
  reading: defined only inside ℕ, else `None`. `naive_int_truncate` = the naive
  path: `int()` truncation, raising on negative or divide-by-zero. Both are shown
  next to the deferred result on every case.
- **Open observer.** Walk states, record the first occurrence index, stop on the
  first repeat → period and cycle start; the state at any `k ≥ cycle_start` is
  `prefix[cycle_start + (k - cycle_start) % period]`. Trace prefixes are the
  observation; a bounded driver that *requires* a terminal is the closed baseline.
- **Bisimulation.** `bisim_greatest` starts from all pairs and removes violations
  until a fixpoint (greatest/coinductive, valid with no terminal).
  `bisim_terminal_anchored` starts from terminal pairs and closes backwards
  (least fixpoint anchored at terminals — the closed/terminal method). A system
  with a terminal is the control that shows the baseline itself is correct.
- **Stigma record** per scope: `{value, status, kind, receipt, in_fp (input
  fingerprint), epoch}`. Rules: resume when the stored `in_fp` still matches and
  the scope is closed; re-open when the scope is outside/boundary or its inputs
  changed; a fully closed root with unchanged inputs resumes rather than reopens
  by default (explicit force-reopen is the only way past it).

## Run

```
python3 seatI_nonclosure_open_systems.py     # exit 0; writes I_measured.json
```

Exit 0 iff every falsifier check passes; the script also writes the JSON with the
8 required keys (`application/end_user/use_cases/baseline/measured/demo_path/
bottom_line/falsifier`) plus `simulation_only`/`hardware_claim`.

## Measured differential vs the closed/terminal baseline

### 1. Algebra non-closure (6 cases)

| case | deferred (outside) | closed partial | naive int truncation |
|---|---|---|---|
| `2-5` | outside(neg, -3) exact | ⊥ (None) | raises ValueError |
| `7/2` | outside(frac, 7/2) exact | ⊥ (None) | **3 (wrong)** |
| `1/0` | outside(boundary, kept=1) exact | ⊥ (None) | raises ZeroDivisionError |
| `0/0` | outside(undef) exact | ⊥ (None) | raises ZeroDivisionError |
| `3*4` | closed(12) exact | 12 | 12 (correct) |
| `5-2` | closed(3) exact | 3 | 3 (correct) |

Summary: deferred **6/6 exact, 0 raises, 4 outside**; closed partial defined on
**2/6** (the in-ℕ cases) and undefined on **4/6**; naive correct on **2/6**, wrong
on **1/6** (`7/2 → 3`), raises on **3/6**. What the open/non-closed view buys: a
result the closed carrier cannot express is still returned exactly, with the
boundary datum retained, instead of being ⊥, silently truncated, or an exception.

### 2. Open transition system (8-cycle, no terminal)

| quantity | open observer | closed/terminal baseline |
|---|---|---|
| exact state at step 1003 | **3**, from 8 observed steps (period 8) | bound 1003, **1003 states run, no terminal → "incomplete"** |
| trace prefix length | unbounded (periodic) | stops at the bound / needs a terminal |
| bisimulation S vs renamed T | greatest fixpoint **8/8** pairs | terminal-anchored **0/8** (no terminal) |
| control: S+terminal vs T+terminal | greatest fixpoint 9/9 | terminal-anchored **9/9** (control) |
| S vs 4-cycle U | greatest fixpoint **0** pairs, divergence at **step 4** | 0 pairs (no terminal) |

The measured differential: an open system is observed exactly and compared
coinductively with **no terminal required** (8/8 renamed pairs), while a
terminal-anchored method certifies **0** for that same system; the control shows
the terminal-anchored method is not broken — it certifies 9/9 as soon as a
terminal exists. The bound-limited driver, by contrast, burns the whole bound and
still returns "incomplete".

### 3. Stigma on a partially-closed expression

`x/y + (a-b) + 3*4`, scopes `m=3*4`, `d=x/y`, `s=a-b`, `root=d+s+m`.

| scenario | root before → after | state | resumed | reopened | naive reused root |
|---|---|---|---|---|---|
| initial (7,2,2,5) | outside(frac, 25/2) → outside(frac, 25/2) | partially_closed | — | — | — |
| shift x:7→8, a:2→6 | outside(frac, 25/2) → closed(17) | partially_closed → fully_closed | `m` | `d`,`s`,`root` | 25/2 (stale) |
| control: force-reopen `m` (fully closed) | closed(17) → closed(17) | fully_closed → fully_closed | — | — (`m` forced) | 17 (same) |
| shift y:2→0 (x=8,a=6) | closed(17) → outside(boundary, kept=8) | fully_closed → partially_closed | `m`,`s` | `d`,`root` | 17 (stale) |
| shift y:0→2 back | outside(boundary, kept=8) → closed(17) | partially_closed → fully_closed | `m`,`s` | `d`,`root` | boundary (stale) |

Summary: 5 resumed scope events, 7 reopened events; the trajectory
partially_closed → fully_closed → partially_closed(boundary) → fully_closed is
reached; stale root reuse is flagged in **3/4** shift scenarios; the force-reopen
control returns the same value (closure is correct, not stale).

Open-system observation stigma: the observed prefix (steps 0–5) is closed with
receipts; recomputation resumes all 6 prefix steps and continues 3 new steps from
the boundary; the remainder (steps ≥ 6) is open and never treated as fully
closed (`fully_closed: False`).

## What observing an open/non-closed structure buys

- **Exact outside results.** A result the carrier cannot hold is returned exactly
  (`-3`, `7/2`, retained `1/0` numerator, distinct `0/0`) rather than ⊥, truncation,
  or an exception — 6/6 vs 2/6 defined in the closed baseline.
- **Unbounded observation with a bounded cost.** The open 8-cycle's state at step
  1003 is exact after 8 observed steps (period 8), while a bound-limited terminal
  driver needs the whole bound and still has no answer.
- **Coinductive equivalence without a terminal.** Greatest fixpoint certifies
  8/8 renamed pairs where the terminal-anchored least fixpoint certifies 0; the
  same baseline certifies 9/9 on a terminal-bearing control, so the gap is the
  closure assumption, not the checker.
- **Resumable partial results.** A partially closed expression resumes closed
  scopes, re-opens outside/boundary scopes, and only a fully closed root blocks
  re-opening by default; stale root reuse is detectable (3/4 shifts).
- **Open observations are prefix + remainder.** The closed prefix is kept and
  resumed; the open remainder is re-opened by continuing, never by restarting.

## Limits / blockers + workarounds

- Simulation only; no hardware or throughput claims. Numbers are deterministic
  counts/values from one stdlib run, not benchmarks.
- The algebra is ℕ with four operations; the outside taxonomy is
  `neg/frac/boundary/undef`. No claim about all algebras or about formalizing the
  koppa anchor (seats A/B/G carry that side); here the point is the observable
  difference between closed/terminal and open/non-closed handling.
- Bisimulation is computed on finite deterministic labeled transition systems; the
  greatest fixpoint is the standard coinductive one. Infinite-state systems are
  out of scope for this cheap prototype.
- First build added a `halt` state to the open system unconditionally, which
  polluted its state set (9 pairs instead of 8). Workaround: construct `halt` only
  when the system actually has a terminal; the open system then has exactly 8
  states and 8 pairs.
- Exactness uses stdlib `Fraction` (no external exact-rational oracle present);
  that is a stand-in for a big-rational primitive, not a performance claim.

## Falsifier and controls

- Check: deferred matches the exact `Fraction` oracle on all 6 cases (including
  `1/0` as retained boundary and `0/0` as undef); naive truncation is wrong at
  least once; the closed partial baseline is undefined on all outside cases; the
  stigma resumes closed scopes and re-opens a boundary; force-reopening a fully
  closed scope returns the same value; the open system has no terminal; greatest
  fixpoint certifies 8 renamed pairs while the terminal-anchored baseline certifies
  0 without a terminal and 9 with one; a 4-cycle diverges at step 4; the open
  observation resumes the full closed prefix and continues 3 steps.
- Control that must fire: the terminal-anchored baseline certifies the
  terminal-bearing control 9/9, and force-reopen of a fully closed scope returns
  the same value. If either fails, the baseline or the closure rule is broken.