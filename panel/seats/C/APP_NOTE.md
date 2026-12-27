# Seat C — Application note: the koppa anchor as runtime recompute/closure primitives

**End user:** a data-pipeline / reactive-systems engineer who keeps cached derived
results (ratios, aggregates, normalized scores) and must keep them correct when
inputs, evidence, or rule profiles change — and must be able to answer *what was
closed, in which epoch, on which basis, and what superseded it*.

**Deliverables:** `koppa_runtime_engine.py` (runnable, stdlib only, exits 0 on
success), this note, and `measured.json` (keys: application, end_user, use_cases,
baseline, measured, demo_path, bottom_line, falsifier). Simulation in Python;
no hardware or photonic claim.

---

## 1. Anchor → runtime primitive

| Anchoring state A = (R, koppa, τ, π, e) | Meaning in the math | Runtime construct in this engine |
|---|---|---|
| `R` = deferred pair `(a,b)` for `r = b/a` | the unresolved ratio; the anchor that survives a time shift | `Dag` node stores `(a,b)`; `resolve(a,b)` returns `VALUE b/a` or `BOUNDARY` |
| `koppa` = zero-boundary datum | retained numerator/remainder when `a = 0` (a boundary, not a collapsed zero) | `resolve()` returns `BOUNDARY{koppa=b, quotient=0}`; `(0,1)`, `(0,2)`, `(0,0)` stay distinct |
| `τ` = dynamics/time coordinate (epoch + active Context/Authority/rule profile) | the shifted dynamics applied to the invariant anchor | `Ledger.tau` (shift added to the anchor), `Ledger.epoch`, `Receipt.rule_profile` |
| `π` = append-only monotone provenance (`≤_P`) | history grows, never rewritten | `Provenance` hash chain; `prefix_of()` proves `P_k ≤_P P_(k+1)` after every operation |
| `e` = closure receipt | immutable record of one closure event | frozen `Receipt`: `rid, epoch, target, contract, rule_profile, horizon n*, evidence_horizon, state, value, pair_a/b, prov_head, witness` |

Two runtime behaviors fall out of that mapping:

* **Deferred computation + time-shift.** Re-resolve from the retained pair and the
  shift: `(a,b) ← (a+Δa, b+Δb)`, then resolve exactly. The finite-change identity
  `r' − r = (a·Δb − b·Δa) / (a·(a+Δa))` was checked against direct resolution on
  2,000 random exact cases (50 of them landing on a zero boundary) with 0
  mismatches, 0 common-scale mismatches, and distinct zero anchors retained.
* **Closure/reopen with receipts and epochs.** `CLOSE` emits `C_k` at the *first*
  terminal horizon; `EXTEND` grows the evidence horizon without touching the
  receipt; a duplicate `CLOSE` on the same basis is a no-op that emits nothing;
  `REOPEN` on the active receipt with a material, relevant cause that breaks the
  terminal contract goes to `epoch+1`, supersedes but retains `C_k`, and leaves
  `C_active = ∅`; `RECLOSE` is `CLOSE` in the new epoch and always emits a fresh
  receipt. `REOPEN` never chooses the new public state — the subsequent
  recomputation does (recorded separately as `last_recompute`).

## 2. What the demo actually does

Story pair: anchor `(2,6)` → value `3`, terminal contract `EQ_3` (finite and equal
to 3), rule profile `R1`.

1. **CLOSE.** Admit horizons 3 and 4 (both terminal); `CLOSE(3)` → `C0@3`,
   epoch 0, horizon 3, value `"3"`, pair `(2,6)`.
2. **EXTEND.** `EXTEND(5)` with terminal still satisfied → same `C0@3`, epoch 0,
   evidence horizon 5, receipt count still 1.
3. **Duplicate CLOSE.** `CLOSE(3)` again on the identical basis → `NOOP`, no new
   receipt. `CLOSE(5)` while closed → rejected
   `SECOND_EPOCH_RECEIPT_FORBIDDEN` (a later horizon cannot replace the recorded
   closure horizon; reclosure requires a reopen).
4. **First-terminal law.** A separate ledger with terminals at 3 and 5: `CLOSE(5)`
   is rejected `NOT_FIRST_TERMINAL` (first is 3); closing before the terminal
   (horizon 2) is rejected the same way and emits no receipt.
5. **REOPEN.** Material dynamics shift `Δ = (−2,−8)` → pair `(0,−2)` →
   `BOUNDARY`, terminal `EQ_3` false → epoch 1, phase OPEN, `C0@3` superseded but
   retained in `receipts` and `superseded`, `C_active = ∅`. Reopening while still
   OPEN is rejected `REOPEN_ON_OPEN_UNDEFINED` (C0 is superseded and nothing is
   active).
6. **Recompute (A9), then RECLOSE (A10).** Correction `Δ = (+4,+14)` → pair
   `(4,12)` → value `3`; recomputation records `VALUE "3"` at epoch 1 (the reopen
   itself recorded only `PENDING`). New-epoch evidence at horizon 7, then
   `RECLOSE(7)` → `C1@7`, epoch 1, horizon 7, value `"3"`, pair `(4,12)`.
7. **CLOSE+REOPEN ≠ identity.** Path A (close only) ends at `C0@3` (epoch 0,
   horizon 3, value 3, pair `(2,6)`). Path B ends at `C1@7` (epoch 1, horizon 7,
   value 3, pair `(4,12)`). Same extensional value, different receipt, epoch,
   horizon, and pair; `C0@3` is still retained and still referenced in provenance.
   Reclosure is a new closure event, not reactivation of the old receipt.
8. **Stale/illegal rejection.** 9 recorded rejections, each checked not to mutate
   state: `SECOND_EPOCH_RECEIPT_FORBIDDEN`, `REOPEN_ON_OPEN_UNDEFINED`,
   `STALE_RECEIPT_CANNOT_REOPEN` (after the new receipt `C1@7` is active, so the
   superseded `C0@3` is outside the reopen domain),
   `DYNAMICS_WHILE_CLOSED_NEEDS_REOPEN` (no bypass of an active closure),
   `IRRELEVANT_CAUSE`, `NON_MATERIAL_CAUSE`, `CAUSE_DOES_NOT_BREAK_TERMINAL`
   (a common scaling that preserves value 3 does not reopen), and two
   `NOT_FIRST_TERMINAL` cases.
9. **Receipt immutability and provenance.** Receipts are frozen dataclasses; an
   attempted field rewrite raises `FrozenInstanceError` and is recorded in
   provenance. Provenance is a hash chain; after every operation the code asserts
   the new chain starts with the previous entries (append-only), and epoch history
   is non-decreasing with exactly one increase per accepted reopen.

## 3. Measured differential

Single machine, Python 3.14, best of 5 repeats; DAG = 364 nodes / 200 leaves with
big-int (≈18-digit) values. Numbers below are from the committed `measured.json`
run; re-running produces small timing variation (same order of magnitude). Sparse = one leaf shifted per update; dense = all 200
leaves shifted per update. All three strategies are correct: 300 randomized
updates (150 sparse, 150 dense) were checked against a full rebuild after every
update — 0 mismatches, memo == rebuild.

| Workload | Incremental engine | Naive full rebuild | Simple memo (global fingerprint) |
|---|---:|---:|---:|
| Sparse single-leaf shift (150 updates) | **7,608 ns/update** (6.0 nodes avg, 1.7% of 364) | 140,794 ns/update | 243,419 ns/update |
| Dense all-leaf shift (80 updates) | 40,760 ns/update (364 nodes) | 198,960 ns/update | 257,718 ns/update |

Speedups: sparse **18.5× vs naive, 32.0× vs simple memo**; dense **4.88× vs naive,
6.32× vs memo**.

What the numbers say: on a sparse shift the engine recomputes 6 of 364 nodes and
is ~19× faster than rebuilding everything and ~32× faster than a memo that
invalidates on any leaf change. When every leaf changes, the engine recomputes
all 364 nodes and the advantage shrinks to ~4.9× (it still skips leaf
re-evaluation and result-list rebuild); the simple memo gets no benefit at all
because the fingerprint changes every time. The win is dependency tracking plus
sparsity — not a universal constant. Timings are interpreter-level costs on this
workload, not a throughput or scalability claim.

Time-shift primitive: 2,000 exact cases, 50 zero-boundary cases, 0 finite-change
mismatches, 0 common-scale mismatches, zero anchors distinct and retaining their
numerators.

Ledger: 49/49 ledger checks pass; 9 rejections recorded; path A final `C0@3` (epoch 0,
horizon 3, value 3, pair `(2,6)`) vs path B final `C1@7` (epoch 1, horizon 7,
value 3, pair `(4,12)`).

## 4. Falsifier and control (lightweight validation, not a gate)

**Falsifier:** if any of the 300 DAG updates produced engine pairs different from
a full rebuild, if the memo differed from a full rebuild, if any of the 49 A10
checks failed, or if a stale/illegal transition succeeded and mutated state, then
the incremental rule or the ledger legality is wrong and the measured differential
is void.

**Control that must fire:** the same 300-update cross-check and the A10 suite must
show 0 mismatches and 49/49 passing. The script exits 0 only when all of it
passes (it exits 1 otherwise). This is a self-check, not a release gate.

## 5. Speculative

SPECULATIVE: treating a closure receipt as a durable capability (only a holder of
`C_k` may recompile epoch `k+1`) and making the receipt/epoch chain crash-safe
across process restarts. Not exercised here. First instrument: a crash-injection
replay harness that kills the process between `REOPEN` and `RECLOSE`, resumes,
and asserts receipt retention, epoch continuity, and that no second epoch-`k`
receipt appears.

## 6. Limits and the workarounds adopted

* **In-memory only.** No durable receipt store or crash recovery in this
  prototype. Workaround: immutable receipts plus an append-only hash chain in
  memory; persistence/replay is the named next instrument above.
* **Static DAG shape.** The benchmark builds the graph once and only changes leaf
  values; no node insertion/removal or topological mutation during timing.
  Workaround: value-only updates, which is the common cache-invalidation case.
* **Leaf-level shifts need delta propagation.** The sparse win comes from
  dependency tracking and from pair-level `τ` shifts at the anchor boundary; a
  shift expressed only at raw leaves propagates through the derivation and costs
  O(n). The dense row is the measured boundary of that claim.
* **Timing scope.** Single-machine Python, best-of-5, one workload shape. Use the
  ratios and node counts as the signal, not the absolute microseconds.

## 7. Run

```
python3 koppa_runtime_engine.py                # demo + benchmarks + checks
python3 koppa_runtime_engine.py --json measured.json
```

Exit 0 when all checks pass (0 mismatches, 49/49 ledger checks, time-shift checks
clean); exit 1 otherwise.
