# Seat J — Durable stigma: incremental evaluator with per-scope kind+taint stigma on a sparse DAG, persisted across restart

**Mid-term plan item 6, second half: BUILD DURABLE STIGMA (persistence/restart replay).**
Prototype: `J_durable_stigma.py` (stdlib only, deterministic, exit 0, re-run byte-stable);
measured JSON: `J_measured.json` (8-key schema: application/end_user/use_cases/baseline/measured/demo_path/bottom_line/falsifier).

**End user:** the runtime/data-pipeline engineer from seats C/F/G who keeps cached derived
results under non-closure — a result is *partially closed* (some scopes closed with a stigma,
others boundary/⊥) — and now also needs the state to survive a process death and come back
reconstructible, with the ability to answer *which scopes were resumed, which were re-opened,
and why* after a crash, without ever serving a stale or fabricated value.

---

## 1. What is built

A small incremental evaluator on a **sparse DAG** (3 scopes + 5 leaves in the measured
sequence; a 4-scope variant for the root-only control). Every scope carries a **stigma** —
a per-scope marker with:

```
kind      : "closed" | "boundary"      (a boundary never carries a fully_closed stamp)
value     : "Num(p/q)" | "Bnd(rem=,kappa=)"   (0/0 and nonzero/0 distinct via kappa)
receipt   : "R{epoch}:{scope}"           (minted on reopen/force-reopen)
epoch     : per-scope epoch (bumped when the input fingerprint or value changes)
in_fp     : input fingerprint over the OPERANDS' kind + value/kappa + taint
taint     : sorted leaf/producer set (propagates through the DAG)
```

Rules implemented exactly as the panel specifies:

* **Recompute iff** the stigma exists **and its OWN input fingerprint still matches**
  **and** it is not force-reopened; otherwise re-open + recompute + mint a new stigma.
  Validation is **per sub-scope**, never root-only.
* **Only a fully closed result blocks re-opening by default**: root scalar/terminal,
  every scope closed, all fingerprints valid, no boundary and no ⊥. Such a pass is
  `blocked` with **0 scopes recomputed** and every scope resumed from its stigma.
* **Boundaries never block**; a boundary root/bot is re-derived. **⊥ stays open**: a bot
  scope has no stigma (no receipt, no closure claim) and is re-derived on every pass.
* **A `fully_closed` stamp on a boundary is rejected** by `validate_stigma` on every mint
  (and a forged one is rejected in the demo).
* **Value-only key is a cache in disguise**: the control fingerprints the projected value
  only (boundary quotient 0, kappa and taint dropped), so `Num(0)` and `Bnd(0,0)` collide.
* **Root-only check is insufficient**: it can pass while a sub-scope is stale.

Arithmetic is total and partial: boundaries are absorbing for `+ - *` and division by a
boundary is indeterminate (fresh boundary), never collapsed to a number; `0/0` and
`nonzero/0` stay distinct (`Bnd(rem=0,kappa=0)` vs `Bnd(rem=n,kappa=1)`), matching
`kappa_core/zeros.py` (typed key vs value key) and `kappa_core/nonclosure.py`
(min-norm erasure / distinct zero fiber).

## 2. What the demo does

1. Builds the DAG and evaluates it (initial build: 3 scopes recomputed, no stigma yet).
2. Applies 6 updates carrying leaves forward: `y 5→10`, `z 2→4`, `x 3 & w 5`, **unchanged**
   (must be blocked), `y 10→0` (boundary re-resolve), then `y 0` with `force_reopen={s}`
   (force-reopen control on a boundary). After every step it compares the whole DAG to an
   **independent oracle** — full recompute from the leaves, no stigma — and records any
   mismatching scope.
3. Replays the same sequence under the **value-only key** control (to show where it fails
   and where it merely coincides).
4. **Root-only control**: a 4-scope DAG where the root value is unchanged by cancellation
   (`d*m1 = 6/5` before and after) while `d` and `m1` change; a root-only evaluator passes
   the root check and serves stale `d`/`c`; per-sub-scope validation reopens `d, m1, s, c`
   and everything is correct.
5. **Value-only forced-equal control**: `m = x*y` with `x=0`, `y = 0/0` boundary in pass 0
   and `y = 0` in pass 1. Both input projections are `0`; the value-only key resumes the
   stale `Bnd(0,0)` and the root comes out `Bnd(0,0)` instead of `Num(1)` — a confident
   wrong value. kind+taint reopens `m` and `q` and matches.
6. **Boundary case**: `(x/y)+(z*w)` with `y: 0→2→0`. `1/0` is `Bnd(rem=1,kappa=1)`, distinct
   from `0/0`; the root re-resolves to exact `13/2` on the way out and back to a boundary
   on the way in, with `m1` resumed and `d,s` re-opened — no stale `13/2`.
7. **⊥ case**: `y` nonterminating; `d` and `s` are ⊥ with no stigma, root not fully closed,
   not blocked; a second pass re-opens `d,s` again (⊥ can never be "resumed").
8. **Fully-closed blocking + force-reopen control**: `3*4` unchanged → blocked, 0 work,
   no reopens; force-reopen recomputes `c1` to the same value. A boundary scope force-reopened
   with unchanged inputs recomputes, keeps its value, and bumps its epoch.
9. **Durability**: appends a journal line per stigma/leaf change with a monotonic `seq`,
   and an atomic snapshot (`os.replace` of a temp file) as a checkpoint. Simulates a crash
   after update1 is checkpointed and update2 is journaled but not checkpointed, with a
   **torn partial line** appended and a `CRASH` marker. On restart it reloads the
   checkpoint, replays only the good journal lines after it (leaves then stigmas/opens),
   drops the torn line (never interpreted), reconstructs scope values from the replayed
   leaves+stigmas, checks them against a full recompute from the replayed leaves, confirms
   the uncommitted update3 is **not** resurrected, then continues with update3 and checks
   against the oracle again.

## 3. Measured functional differential (not wall-time)

Sequence: 3 scopes, 7 passes (initial + 6 updates), 21 total scope evaluations if every pass
recomputed everything.

| pass | change | resumed | reopened | blocked | work | matches oracle |
|---|---|---|---|---|---|---|
| 0 | initial | – | m1,d,s | no | 3 | yes |
| 1 | y 5→10 | m1 | d,s | no | 2 | yes |
| 2 | z 2→4 | d | m1,s | no | 2 | yes |
| 3 | x 3, w 5 | – | m1,d,s | no | 3 | yes |
| 4 | unchanged | m1,d,s | – | **yes** | 0 | yes |
| 5 | y 10→0 (boundary) | m1 | d,s | no | 2 | yes |
| 6 | y 0, force s | m1,d | s (forced) | no | 1 | yes |

Totals (kind+taint stigma, including the initial build): **8 resumed / 13 re-opened / 1 blocked
step / 0 mismatch steps / 8 scopes of work avoided** vs **21 full-recompute scope evaluations**
(13 incremental). The blocked pass is the only one where the root-level rule skips work;
every other pass reopens the minimum downstream set (e.g. pass 1 reopens `d,s` and resumes
`m1`; pass 2 reopens `m1,s` and resumes `d`).

**No-fabrication:** 0 mismatches vs the oracle at every pass under kind+taint. The value-only
control returns a confident wrong root on forced-equal inputs (`Bnd(0,0)` vs truth `Num(1)`),
which is precisely the failure the kind+taint fingerprint prevents. The root-only control
serves stale `d=1/5` and `c=1/5` while the root still reads `6/5`; per-sub-scope validation
leaves 0 wrong scopes.

**Correct partiality:** boundary `1/0` is distinct from `0/0` and from `Num(0)`; the root
re-resolves `13/2` when `y` becomes nonzero and returns to a boundary (not the stale value)
when `y` returns to 0; `d,s` re-open and `m1` resumes. ⊥ stays open with no stigma, is never
blocked, and is re-derived on every pass. A fully closed root with unchanged inputs is
blocked (0 reopens, 0 work); force-reopen recomputes to the same value. A `fully_closed`
stamp on a boundary is rejected.

**Value-only key control:** on the main sequence it coincides with the correct answer only
because every changed leaf changes a projected value; on the forced-equal case it fails —
`m` is resumed (not re-opened), `q` is `Bnd(0,0)` vs truth `Num(1)`. That is the
cache-in-disguise failure the panel (B/F) and `kappa_core/zeros.py` predict.

**Durability / restart:** checkpoint seq 7; 10 good journal entries, 1 torn line rejected;
3 entries after the checkpoint replayed (leaves + `m1` + `s`); reconstruction equals a full
recompute from the replayed leaves; update2 present, uncommitted update3 absent; continuation
after restart matches the oracle (reopens `d,s`, resumes `m1`). Retained store: 3,632 bytes
(2,331 journal + 1,301 snapshot) for this tiny case — memory is the audit trail, not a
speedup.

**No wall-time claim.** Fingerprinting is real work that amortizes only under partial reuse;
a full re-walk has no advantage, and no dense/sparse speedup is asserted. The measured
quantity is functional: resumed/reopened counts, work avoided vs full recompute, mismatches,
and retained bytes.

## 4. Controls and falsifiers (all fire)

* value-only key fails on forced-equal inputs; kind+taint succeeds (0 mismatches).
* root-only check passes while `d`/`c` are stale; per-sub-scope validation catches them.
* fully closed + unchanged → blocked, 0 reopens; force-reopen → recomputes, same value.
* boundary root → not blocked; `1/0` ≠ `0/0` ≠ `Num(0)`; `fully_closed` stamp on a
  boundary rejected.
* ⊥ → no stigma, not blocked, re-derived every pass, never silently closed.
* torn journal line rejected; reconstruction equals full recompute from replayed leaves;
  uncommitted update not resurrected; continuation matches the oracle.

## 5. Caveats / honest limits

* **Simulation only** — no hardware, no throughput, no wall-time. The store is a JSON file
  journal + atomic snapshot in a temp directory, not a hardened WAL with fsync-per-commit
  scheduling tests; the torn-line demo is a single truncated line, not crash-injection at
  every bytecode boundary.
* The DAG is small and hand-built; the demo tests the mechanics (per-scope validation,
  blocking, boundaries, ⊥, force-reopen, replay), not scalability. Stigma/receipt retention
  grows with scope churn (no GC/aggregation of superseded receipts is implemented — the
  journal is append-only by design, the snapshot is the compact state).
* Epochs are per-scope and bump on any fingerprint/value change or force-reopen; a global
  epoch/transaction counter is left as a design question (panel open question: stigma in
  `e`/`π`/a dedicated field — here it is a sidecar store).
* The value-only control is a strawman keyed on the projected value; a real "job-keyed
  cache" control would also fail, but the point is the fingerprint must carry kind+taint.
* The root-only control demonstrates a stale sub-result with the root correct by cancellation;
  it does not claim a root-only check is always wrong — it is insufficient, not always wrong.
* No claim that durable stigma beats a full recompute on a full re-walk; it does not.

## 6. Re-run

```
python3 panel/seats/J/J_durable_stigma.py                 # prints the 8-key JSON, exit 0
python3 panel/seats/J/J_durable_stigma.py --json panel/seats/J/J_measured.json
```

Deterministic: fixed seeds/inputs, no timestamps, sorted JSON keys; two consecutive runs are
byte-identical (verified by sha256). Exit 0 when every control fires, non-zero if a control
fails (the script is its own test). Stdlib only (hashlib, json, os, tempfile, shutil,
fractions, sys).