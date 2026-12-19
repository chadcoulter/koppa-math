# Seat K — integration runtime: A10 anchoring state + stigma + set-resolution

**Mid-term plan item 8: integrate anchoring state + stigma + set-resolution into a
runtime prototype (simulation) and measure the functional differential on a workload.**

Prototype: `K_integration_runtime.py` (stdlib + `kappa_core`, deterministic, exit 0,
re-run byte-stable). Measured JSON: `K_measured.json` (8-key schema:
application/end_user/use_cases/baseline/measured/demo_path/bottom_line/falsifier, plus
simulation_only/hardware_claim/wall_time_claim/cost_note).

## What is composed

One incremental evaluator carries three subsystems together:

1. **A10 anchoring state** (mirror of `lean/AnchoredState.lean` and
   `tools/worked_examples.py`): per-scope `phase/receipt/receipt_epoch/horizon/
   provenance` with `close/extend/reopen/reclose` obeying the closure laws —
   duplicate CLOSE emits no new receipt; EXTEND keeps the receipt; REOPEN requires
   the active receipt of the CURRENT epoch, bumps the epoch, and supersedes-but-
   retains the old receipt; RECLOSE emits a fresh receipt in the reopened epoch;
   REOPEN-on-OPEN and stale-reopen are rejected; a fully_closed stamp on a
   boundary/inconsistent is rejected.
2. **Per-scope stigma** (kind closed|boundary|inconsistent|open, value or
   `(a,b)`/kappa, receipt, epoch, input fingerprint, taint): recompute iff the
   stigma exists AND its own input fingerprint matches AND not force-reopened;
   per-sub-scope validation (not root-only); only a fully-closed result blocks
   re-open by default; boundaries never block; bot stays open (no stigma, no
   receipt, never silently closed); fully_closed-on-boundary rejected.
3. **Set resolution** `S:P(O)->P(X)` to four states (`determined`/`bracket`/
   `inconsistent`/`unconstrained`) via `kappa_core.nonclosure.classify_2x2` /
   `four_states_demo` / `min_norm_zero_fiber` plus a local general candidate-set S.
   **The resolution state drives the A10 phase and stigma kind:** determined->
   CLOSED/closed, bracket->BOUNDARY/boundary, inconsistent->INCONSISTENT/
   inconsistent, unconstrained->OPEN/no stigma.

The arithmetic scopes (anchored values via `kappa_core.anchor`/`zeros`) and the
resolution scopes share the evaluator, stigma store, and A10 state; the composition
block records the mapping. Anchored-value checks (`div_anchor`, `one_over_zero_dx`,
`zero_over_zero_dx`, `kappa_distinguished`, injectivity, `collapse_recombines_exact`,
typed-vs-value-key) run in the workload.

## Workload and measurement

Small hand-built scoped workload: arithmetic DAG (leaves x,y,z,w; `m1=z*w`,
`d=x/y`, `s=d+m1` root) plus four 2x2 resolution scopes (`res_det` full rank,
`res_brk` collinear, `res_inc` contradiction, `res_unc` zero rows). An 8-update
sequence drives it: two partial updates, an unchanged fully-closed pass (blocked,
0 work), force-reopen controls (recompute to the same value with an epoch bump),
a 1/0 boundary then a 0/0 boundary (distinct, no stale value), and force-reopens
on the boundary scopes.

Functional differential (not wall-time) vs an independent full-recompute oracle
and vs a value-only key / root-only check:

- **Partial-work avoidance:** 13 scope evaluations avoided out of 27 across 9 passes
  (14 incremental vs 27 full recomputes); the unchanged fully-closed pass is
  blocked with 0 work; force-reopens recompute to the same value with an epoch bump.
- **No-fabrication:** 0 mismatches vs the oracle at every step; the value-only key
  and the root-only check both FAIL on their controls (wrong value on forced-equal
  inputs; root correct while sub-scopes d/c are stale) while kind+taint per-sub-scope
  validation succeeds.
- **Correct partiality:** 1/0 re-resolves and stays distinct from 0/0; the bot stays
  open and is re-derived with no stigma; fully-closed unchanged blocked with 0 work;
  force-reopen same value.
- **Set-resolution four-state correctness:** all four states observed, each matching
  the reference narrowing (`classify_2x2`), and driving the correct A10 phase/stigma
  kind (composition block).
- **A10 laws** all hold (unit-tested + preserved in the sequence).
- **Durability:** append-only journal + atomic snapshot; a simulated crash mid-update
  is recovered by reloading the checkpoint and replaying the good journal lines; a
  torn line is rejected, the reconstructed state equals a full recompute from the
  replayed leaves, the uncommitted update is not resurrected, and continuation
  matches the oracle.

## Controls and falsifiers (all fire)

Value-only key and root-only check fail on forced-equal / root-correct-but-stale
inputs while kind+taint per-sub-scope succeeds; a boundary root is not blocked and
re-resolves (1/0 distinct from 0/0); a bot scope has no stigma and the root is not
fully closed; a fully-closed root with unchanged inputs is blocked with 0 reopens
and force-reopen recomputes to the same value; a torn journal line is rejected and
reconstruction equals a full recompute; all four resolution states match the
reference narrowing and drive the correct A10 phase/stigma kind; duplicate close
emits no new receipt and a stale reopen is rejected.

## Caveats / limits (scope, not results)

Simulation only on a small hand-built workload — no hardware, no photonic compute
stack here (the photonic compute is the abstract substrate), no wall-time, throughput,
speedup, or dense/sparse benchmark. Fingerprinting is real work that amortizes only
under partial reuse; a full re-walk has no advantage. The store is a JSON file journal
+ atomic snapshot in a temp directory, not a hardened WAL (the torn-line demo is a
single truncated line, not crash-injection at every bytecode boundary). No GC/aggregation
of superseded receipts; retention grows with scope churn. Epochs are per-scope and bump
on any fingerprint/value change or force-reopen; a global transaction epoch is a design
question. The value-only and root-only controls are strawman baselines (a real job-keyed
cache or a full per-scope check would behave differently). No claim that composed stigma
beats a full recompute on a full re-walk; it does not.

## Re-run

```bash
python3 panel/seats/K/K_integration_runtime.py --json panel/seats/K/K_measured.json
```
Exit 0 iff every control fires; prints the 8-key JSON (and writes it with `--json`).
