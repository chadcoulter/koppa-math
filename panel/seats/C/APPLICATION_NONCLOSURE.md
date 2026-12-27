# Seat C — Non-closure addendum: partial closure, the stigma, and what it changes in the A10 recompute engine

**Re-send addendum for seat C (A10 recompute engine).** Prior artifacts are kept:
`koppa_runtime_engine.py`, `APP_NOTE.md`, `measured.json`. This addendum adds a
non-closure layer to the same engine — a per-scope **stigma** (marker) that makes
a **partially-closed** result recomputable — and measures what it changes. All
numbers are from re-running `koppa_runtime_engine.py` (Python, stdlib, simulation
only; no hardware or throughput claim).

**End user:** the same data-pipeline / reactive-systems engineer as before — one
who keeps cached derived results and must answer *what was closed, in which
epoch, on which basis, and what superseded it* — now also needs to answer
*which sub-result is still open, and how do I resume it without recomputing
everything or trusting a stale value*.

---

## 1. What non-closure changes for A10 (short answer)

1. **Closure is local/optional, not the global stance — and never required for
   correctness.** A10's CLOSE/EXTEND/REOPEN/RECLOSE stays, but it is now a
   claim about one scope (or the root) at one epoch, not a statement that the
   whole computation is finished. The engine classifies an expression as
   `fully_closed`, `partially_closed`, or `fully_open` instead of treating
   "has a value" as "closed". Closure is required only when you need the
   audit/blocking artifact — a receipt `C_k` that can block a bypass or be
   audited — never to make a value correct: a partially closed result is a
   valid, correct state, and the engine can sit in it indefinitely and still
   re-evaluate exactly. What non-closure adds is the ability to *stay* partial
   without losing progress or mistaking it for closed.
2. **`open` is operational, not a mood.** A scope is open when it has no usable
   stigma (never evaluated, or its input fingerprint no longer matches), when it
   is a boundary (zero denominator, koppa retained), or when it is downstream of an
   open scope. Open means *this scope must be re-evaluated* — it is not an error
   and not a terminal state. Fully open means no scope has a valid stigma.
3. **The stigma is what makes a partial result recomputable.** Per scope it
   stores `(kind: closed|boundary, a/b or koppa, receipt id, epoch, input fingerprint)`.
   On an update:
   - **resume** — fingerprint still matches → keep the value (cheap, no re-eval);
   - **re-open** — fingerprint changed, or forced, or the scope is a boundary
     whose inputs changed → re-evaluate and rewrite the stigma;
   - **block** — *only* a fully closed result (root closed, every scope a closed
     scalar, no boundary/bot) with **all** fingerprints matching may skip
     re-evaluation by default. A partial or boundary state never blocks: it must
     re-open. A stale marker (fingerprint mismatch) is detected and treated as
     open, never as closed.
4. **The ledger mapping.** A10 `CLOSED` with an active `C_k` is the only state
   that blocks a bypass by default: `apply_dynamics` while CLOSED is rejected
   (`DYNAMICS_WHILE_CLOSED_NEEDS_REOPEN`) and a material-cause `REOPEN` is
   required. A partially closed target (boundary root, no receipt) is `OPEN`:
   a correction applies directly, and `CLOSE` then succeeds — nothing was
   closed to bypass. So "only a fully closed result blocks re-opening by
   default" holds at both layers: the stigma layer (fully closed + matching
   fingerprints) and the ledger layer (active `C_k`).

Prior A10 behavior is unchanged and still 49/49: EXTEND keeps the receipt,
duplicate CLOSE emits none, REOPEN goes to epoch+1 with `C0` superseded but
retained, RECLOSE emits a fresh `C1` with the same extensional value but a
different receipt/epoch/horizon, stale/illegal transitions reject without
mutating state, provenance stays append-only.

---

## 2. The stigma, and the demo that shows it working

`evaluate_stigmas` walks the same deferred-pair DAG topologically and keeps one
stigma per scope. A scope is resumed iff its stored input fingerprint equals the
current parents' pairs and it is not forced; otherwise it is re-evaluated from
the parents' pairs and gets a fresh stigma. Because the fingerprint covers every
parent pair, a resumed stigma is exact by construction — the 300-update
cross-check below is the empirical confirmation.

Story: `(x/y) + (z*w)`, with `d = x/y`, `m1 = z*w`, `s = d + m1`.

| Step | d | m1 | s (root) | State | Resumed / Re-opened |
|---|---|---|---|---|---|
| initial | closed 1/2 | closed 6 | closed 6.5 | fully_closed | — (fresh) |
| y: 2 → 0 | **boundary koppa=1** | closed 6 | **boundary koppa=1** | partially_closed | m1 resumed; d, s re-opened |
| y: 0 → 3 | closed 1/3 | closed 6 | closed 19/3 | fully_closed (recovered) | m1 resumed; d, s re-opened |
| z: 3 → 4 | **boundary koppa=1** (inputs unchanged) | closed 8 | closed 25/3 | fully_closed (recovered) | d resumed; s, m1 re-opened |

What this shows:

- A **boundary is retained with its koppa** and is distinct from a closed scalar
  (`0/1` vs `0/2` stay distinct; the prior 2,000-case time-shift check still
  passes with 0 mismatches).
- The closed sibling (`m1`) **keeps its progress** across the boundary and
  resumes when its own inputs match — partial closure does not discard the
  rest of the DAG.
- The boundary scope **re-opens when its input changes** and **resumes when it
  does not** — a boundary is a state, not a blocker.
- The root flips `fully_closed → partially_closed → fully_closed`, so a partial
  result is not mistaken for a closed one.
- A **naive "non-boundary root means closed, reuse the root"** variant goes
  stale at the first shift (it would report 6.5 where the truth is the
  boundary). That is the falsifier control.
- A **corrupted stigma** (input fingerprint wiped) is classified
  `partially_closed`, i.e. the marker is load-bearing: if the classifier could
  not detect a stale marker, the whole resume scheme would be unsound.

`demo_fully_closed_blocks` (5/5) pins the blocking rule: a fully closed `3*4`
with unchanged fingerprints resumes and reuses the root without re-evaluation;
an explicit force-reopen recomputes to the same value (control); a material
input change (3 → 6) re-opens it to 24 — a prior closed stigma does not block
re-opening; and a `1/0` boundary is `partially_closed`, never `fully_closed`.

`demo_partial_vs_full_ledger` (6/6) pins the ledger side: a boundary-root ledger
(`(0,1)`, terminal `EQ_3`) rejects `CLOSE` with `TERMINAL_NOT_SATISFIED`, stays
`OPEN` with no receipt, applies a correction directly, recomputes to `3`, then
closes `C0@3`; a fully closed ledger (`(2,6)`) rejects a dynamics change with
`DYNAMICS_WHILE_CLOSED_NEEDS_REOPEN` and requires `REOPEN` to epoch 1 with
`C0@3` superseded but retained.

**Tracked run:** 300 updates (150 sparse, 150 dense) on the 364-node / 200-leaf
DAG with stigma tracking: **0 mismatches** against a full rebuild after every
update, all stigmas equal the rebuild, **45,377 resumes / 3,823 re-openings**.

---

## 3. Does the sparse/dense speedup hold under partiality / partial closure?

Same 364-node / 200-leaf DAG, best-of-5, one run; run-to-run timing is roughly
±10–15%. All strategies are correct (each timed state verified against a full
rebuild). Naive = full rebuild; memo = global leaf-fingerprint cache.

Sparse single-leaf shift (150 updates):

| Strategy | ns/update | vs naive | vs engine |
|---|---:|---:|---:|
| Incremental engine (dirty propagation) | 5,661 | 19.85× | 1.00× |
| Simple memo (global fingerprint) | 158,752 | 0.71× | 28.04× |
| Stigma + dirty propagation, full audit marker | 13,407 | 8.38× | 2.37× |
| Stigma + dirty propagation, lean marker (fp, kind, a, b) | 7,618 | 14.75× | 1.35× |
| Stigma walk (O(V) per update, resumes clean scopes) | 187,540 | 0.60× | 33.13× |

Dense all-leaf shift (80 updates, all 364 nodes dirty):

| Strategy | ns/update | vs naive | vs engine |
|---|---:|---:|---:|
| Incremental engine (real full recompute) | 145,977 | 1.11× | 1.00× |
| Simple memo | 186,429 | 0.87× | 1.28× |
| Stigma + dirty, full audit marker | 386,800 | 0.42× | 2.65× |
| Stigma + dirty, lean marker | 308,857 | 0.53× | 2.12× |
| Stigma walk | 349,295 | 0.47× | 2.39× |

Reading:

- **Sparse: the speedup holds under partiality — with a compact marker.** A
  lean marker costs 1.35× the plain engine and still gives 14.75× vs naive.
  The full audit marker (rid/epoch/value/koppa) costs 2.37× the engine and still
  gives 8.4×. The win is dependency tracking plus a small marker, not the
  marker alone.
- **The stigma walk is not a speed strategy.** A whole-graph fingerprint walk
  is O(V) per update (159 scopes resumed/update on average sparse) and is
  *slower than a naive rebuild* (0.60× sparse, 0.47× dense). Stigma without a
  dirty frontier buys no speedup; it must be attached to the dirty set.
- **Dense: no advantage, and markers cost more than a rebuild.** With every
  node dirty the engine recomputes all 364 nodes and is only 1.11× naive
  (it skips leaf re-evaluation and result-list rebuild, nothing more). Adding
  a per-scope marker makes it *slower* than a naive rebuild (lean 0.53×, full
  0.42×), because the marker write per dirty scope exceeds the recompute it
  enables. So the sparse win is real, the dense win is not, and marker
  maintenance is the dense limit — a maintenance-cost limit, not a recompute
  limit.

Dense runs are noisier than sparse (engine 108k–112k ns, naive 156k–198k ns
across repeated runs; the committed run is 145,977 vs 162,499). The stable
conclusion is dense ≈ 1.1–1.4× the engine vs naive — no meaningful advantage
at a full dirty fraction — and markers 2.4–3.3× the engine, i.e. slower than a
naive rebuild. Sparse is stable to within a few percent across runs
(engine ~5.5–5.7k ns, lean ~6.2–6.7k ns, rich ~9.3–9.7k ns, walk ~140–152k ns).

**Correction / withdrawn number.** The dense row in the prior `measured.json`
(engine 40,760 ns vs naive 198,960 ns, "4.88×") was **not a valid engine
measurement**: that harness version bumped all 200 leaves but never recomputed
the DAG, so the "engine" timed only leaf writes. Re-running with a real full
recompute (`Dag.propagate_all` over the cached topo order, 364 nodes) gives
145,977 ns vs 162,499 ns naive (1.11×). The prior dense 4.88× / 6.32× figures
are withdrawn and superseded by this row; the sparse row is unaffected and
reproduces (prior 18.5×/32.0×, current 19.85×/28.04×). `measured.json` is
left untouched as the prior artifact; this addendum carries the correction.

---

## 4. What non-closure + the stigma add to the prior result

- **Per-scope resumability instead of whole-entry invalidation.** The prior
  simple memo invalidated on any leaf change; the stigma resumes clean scopes
  and re-opens only the scopes whose inputs moved (300 updates: 45,377 resumes
  vs 3,823 re-openings).
- **Boundaries are first-class and retained.** `0dx` keeps koppa, stays distinct
  from other boundaries, and is neither "closed" nor an error; a boundary root
  is `partially_closed`, so it cannot silently block or silently satisfy a
  terminal contract.
- **A testable notion of "closed".** `fully_closed` requires root closed, every
  scope a closed scalar, no boundary/bot, and all fingerprints matching. That
  is what may block re-evaluation by default; anything less must re-open. The
  stale-marker check proves the classifier is not vacuous.
- **A ledger-level statement of the same rule.** Only an active `C_k` (fully
  closed receipt) blocks a bypass; a partial/boundary target is `OPEN` and
  takes a correction directly. "Reopen only what is open; only a full close
  blocks by default" is now measured at both layers.
- **An honest cost model.** The marker is cheap per clean scope and expensive
  per dirty scope when written every update; the sparse win survives with a
  lean marker, the dense case does not. That is a design constraint (mark
  selectively / lazily), not a reason to drop the mechanism.

What it does **not** add: no durability (markers are in-memory), no crash
recovery, no hardware/photonic claim, and no new claim about the underlying
koppa math — the anchor, koppa, τ, π, and the A10 algebra are used as-is.

---

## 5. Blockers and the workarounds adopted

| Blocker | Workaround adopted | Status |
|---|---|---|
| Stigmas are in-memory only; no durable store or restart replay | In-memory markers + input fingerprints; every resume validates the fingerprint, so a stale marker is detected, not trusted | Measured; persistence/replay is the named next instrument |
| Per-scope marker writes make dense updates slower than a rebuild | Benchmark uses a lean marker (fp, kind, a, b) for the timing row and the full audit marker in the demo; recommendation: mark selectively / lazily, not every scope every update | Measured (dense lean 0.53× vs naive) |
| Prior dense benchmark row did not recompute (harness artifact) | Added `Dag.propagate_all` with a real full recompute; corrected dense numbers reported; prior 4.88×/6.32× withdrawn | Corrected here |
| Boundary propagation in the scope evaluator needed explicit division semantics (a generic pair division would turn 1/0 into 0) | `add_div` / `_pair_from_parts` treat a zero denominator as a boundary and retain koppa (divisor boundary koppa = divisor numerator; dividend boundary koppa = numerator × denominator) | Implemented; 0 mismatches over 300 updates |
| Timing noise across runs | Best-of-5, same workload, ratios reported with ±10–15% caveat; the dense correction is structural (a missing recompute), not a timing artifact | Noted |

---

## 6. Speculative (labeled, with the future instrument)

- **SPECULATIVE:** stigma as a durable per-scope marker in a persistent cache
  that survives process restart, with fingerprint validation on load and no
  resume from a stale marker. Not exercised here. First instrument: a
  restart/replay harness that kills the process between updates, reloads
  stigmas, revalidates fingerprints, and asserts (a) every resumed scope's
  inputs still match, (b) no scope resumes from a mismatched marker, and
  (c) a boundary stigma is retained with koppa, not collapsed to a value.
- **SPECULATIVE:** treating a closure receipt as a durable capability (only a
  holder of `C_k` may recompile epoch k+1), extended with the stigma so a
  partially closed epoch can resume per scope. First instrument: crash injection
  between REOPEN and RECLOSE with stigma reload, asserting receipt retention,
  epoch continuity, and no second epoch-k receipt.

---

## 7. Falsifier and control (lightweight validation, not a gate)

**Falsifier:** if any of the 300 stigma-tracked updates produced pairs different
from a full rebuild, if any stigma differed from the rebuild, if any of the
12 partial-closure / 5 fully-closed-block / 6 partial-vs-full-ledger checks
failed, if a stale marker were classified closed, or if a boundary were
treated as blocking, then the stigma rule or the classifier is wrong and the
measured differential is void.

**Control that must fire:** the same 300-update cross-check must show 0
mismatches and all stigmas equal the rebuild; the 23 demo checks must all pass;
and the script must exit 0 only when all of it passes (exit 1 otherwise). The
dense correction is a control too: the dense engine must perform a real recompute
(364 nodes), which is why the prior 4.88× row is withdrawn. This is a
self-check, not a release gate.

---

## 8. Run and artifacts

```
python3 koppa_runtime_engine.py                  # demo + benchmarks + checks, exit 0
python3 koppa_runtime_engine.py --json nonclosure_addendum.json
```

Files: `koppa_runtime_engine.py` (extended; prior behavior intact, 49/49 A10),
`APPLICATION_NONCLOSURE.md` (this note), `nonclosure_addendum.json` (8-key
schema with the addendum block under `measured.nonclosure_addendum`), prior
`measured.json` / `APP_NOTE.md` unchanged apart from the correction note
appended to `APP_NOTE.md`.