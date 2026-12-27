# Koppa math × photonic compute — expert panel report

Date: 2026-12-11. Scope: the koppa anchoring state (deferred computation,
recomputation/time-shift, `0dx`/`1/0dx` division-by-zero-via-remainder, zero
provenance) combined with the photonic compute stack — **SIMULATION, not
hardware**. Math, not hashing. Six seats (A–F), disjoint domains, each
delivering a runnable demo + application note + measured JSON against a correct
baseline.

**Verification status:** all seat scripts re-run exit 0; all deliverable schema
JSONs carry the 8 required keys (`application/end_user/use_cases/baseline/
measured/demo_path/bottom_line/falsifier`). Lean file (seat B) compiles clean,
axioms only `propext`/`Quot.sound`. Everything is simulation; no hardware or
throughput claims anywhere.

## What the panel was asked
"Come up with things we can do with this and the photonic compute."
Parent
position to attack with measurement: the anchor + photonic stack could combine
into buildable things. Product = concrete buildable opportunities with evidence,
not verdicts and not a novelty/theorem-status audit.

**koppa (the singularity concept)** — the ancient Greek letter that gives
this project its name. In the panel's domain, koppa refers to the singularity
concept: the computational mathematical transform that handles what is retained
at a zero boundary / computational singularity. This is the conceptual
namesake, distinct from the internal mathematical symbol.

The panel's mandate is to build concrete opportunities with evidence, not
to adjudicate internal nomenclature. The use of koppa (project namesake)
throughout this report refers to the ancient Greek letter that names this
framework; all retention, provenance, and shift-invariance discussions operate
within the koppa framework's conventions.

## Cross-seat synthesis (the important part)

1. **The anchor's durable differential is functional, not universal throughput.**   Retention metrics (differential, provenance, epoch), shift-invariance, and exactness at boundaries (no `0/0 → inf/nan`). Raw speed
   is workload-specific and frequently erases end-to-end:
   - B: fold 47–191× → end-to-end 0.9–1.9× (both paths pay large gcds).
   - C: sparse 18.5×/32×, dense only 4.88×/6.32× — sparsity, not a constant.
   - D: explicitly *not* a speed advantage; earns its keep on shift-invariance
     (1e30) and zero provenance; float32 is fine on well-scaled data.
   - A: ~640–920× per shift vs naive rebuild, but small-scale timing
     noise-dominated; durable claims are exactness+retention and naive's ~4×
     quadratic scaling.
   - E: no runtime claim (QFT is O(N²)); the result is zero-state retention
     (3000/3000) and correct branch masking.
   - F: F2 == pinv by construction (parity 0.0); its edge is behavioral
     (no NaN, no reset-on-recovery), not algorithmic.
   → Build on retention/provenance/shift-invariance/exactness; treat speedups as
   measured-per-workload with dense/static baselines stated.

2. **Contradictions / tensions.**
   - Speed vs retention: A/C/D/E all show the win is retention/correctness with
     conditional speed; A's headline speed is the most noise-sensitive — indicative.
   - "Same estimator" (F2==pinv) vs "new capability": F's edge is behavioral, not algorithmic.
   - Photonic mechanism: the cos² 2-coefficient linear primitive is irrelevant to
     most ideas (F flags this; A used nhf-core DEC-JZ / dynamic CRT / sha256,
     not the cos² MAC). The real mechanism is the anchor + exact/register arithmetic.
     Don't oversell "photonic" as the mechanism.

3. Simulation-only throughout; the photonic-core crates are a cos²/register model,
   not optics.

## Per-seat

**A — photonic_compute_architect.** Deferred `1/0dx`/zero-provenance recompute on
real primitives (nhf-core DEC-JZ, photonic-vre dynamic CRT, sha256 π). ~0.7–1.2 µs/shift
vs ~430–600 µs naive rebuild (~640–920×); 2000 shifts / 0 mismatches; naive scales
~4× quadratic, deferred flat; DEC-JZ exact-to-zero; 1/0dx injective, 0/0 distinct,
plain `1/0` raises while anchor doesn't. Controls F1–F6 pass (F4/F5/F6 fire).
Limits: `dt_verify` and 256-bit wide ALU not in workspace (used `Fraction`/register
ALU + bigint pair); fixed an O(k) event-copy bug; small-scale timing noise-dominated.
Artifacts: `seats/A/koppa_zero_anchor.py`, `APPLICATION_NOTE.md`, `measured.json`.

**B — computational_mathematician.** Deferred exact ratios with remainder + `DeferredAnchor.lean`
(10 theorems). Delta identity 0/1966 mismatches; division totality 0/2000; retention 0/500;
shift ~198 ns/step flat vs replay up to 37.6 µs/step (up to ~190×); float64 sort displaces
17/60 orderings vs exact. Controls 5/5 fire. Limits: no Mathlib (fractional delta proven
cross-multiplied in Lean + exhaustive in Python); koppa has no formal type; fold→end-to-end gcd erasure.
Artifacts: `seats/B/deferred_exact.py`, `DeferredAnchor.lean`, `seat_B_results.json`, `APPLICATION_NOTE.md`.

**C — systems_runtime_compiler.** Recompute engine: A10 state machine (EXTEND/CLOSE/
REOPEN/RECLOSE), receipts/epochs, monotone SHA-π, dirty DAG propagation. Sparse single-leaf
7,608 ns/update (1.7% of nodes) vs naive 140,794 (18.5×) vs memo 243,419 (32×); dense
40,760 vs 198,960 (4.88×) vs 257,718 (6.32×). 300 randomized updates and 2000 time-shift
cases 0 mismatches; ledger path A ends `C0@3`, path B ends `C1@7` (same extensional value,
different receipt/epoch, C0 retained), CLOSE+REOPEN≠identity; 49/49 checks, 9 rejections
across 9 categories. Limits: in-memory only, static DAG, O(n) leaf delta; single-machine Python.
Artifacts: `seats/C/koppa_runtime_engine.py`, `APP_NOTE.md`, `measured.json`.

**D — ml_numerical_ml.** Deferred normalization + deferred softmax anchor (logit shift
O(1), bit-identical) + zero-provenance CE (per-class koppa). Deferred vs exact Fraction
0.0 error; shift-invariance 0.0 error at 0/500/1e6/1e30 (logsumexp recomputed from shifted
logits drifts 0.4601 at 1e30; float32 non-finite from shift 500); −1e4 class finite 10000.69
with koppa `underflow` (float32 inf); unnormalized batch float32 14/14 non-finite vs deferred
9 finite. Training: 3 arms converge (spread 1.15e-8) — honest limit, naive float32 fine on
well-scaled data. Controls 6/6 (F3/F6 fire). Limits: no numpy (ctypes binary32 sim);
exactness/speed are not advantages on well-scaled data.
Artifacts: `seats/D/ml_deferred_ml.py`, `APPLICATION_NOTE.md`, `measured.json`.

**E — quantum_quantuminfo.** Q-Minsky deferred-pair register (koppa, TAG vs MASK) for
zero-state resolution, recompute-under-shift, branch masking via QFT/interference (simulation).
Zero-state `(a=0,b≠0)` koppa retained 3000/3000 (float division 0/3000); anchor exact 8841/8841
off-boundary, undefined 3000/3000 at a=0, direct re-resolution exact 3000/3000; 13-branch mask
boundary prob 0.0, valid 1.0, norm 1.0, QFT→IQFT residual 0.0 (baseline 1 exception/1 skipped);
single-branch π phase P(0) 1.0→0.715976331361. 20/20 controls fire; `--rust` cross-checks the
real crate (dec_branch wraps 0→255 at N=256). Limits: shipped `qminsky_dec_branch` is modular,
not exact-to-zero (workaround: explicit boundary+koppa); no runtime claim (QFT O(N²));
masking-as-speedup SPECULATIVE with named instrument.
Artifacts: `seats/E/seatE_zero_state_demo.py`, `seatE_application_note.md`, `seatE_measured.json`, `probes/`.

**F — speculative_design_space.** Ranked ideas (see note): (1) hardware/DFT zero-provenance vs
value-only — 20/20 SA0 faults flagged, 13/13 zero-signal faults invisible to value-only, 0 false
positives; (2) control zero-gain sensor — naive NaNs 200/600, pinv and anchor max err 0.6112 agree
0.0, reinit-on-recovery 0.6292 vs anchor 0.0477; (3) regulatory zero-denominator=no evidence —
naive 0%/100% false rejects/accepts + silent guesses, anchor 0 silent + 15 explicit NO_EVIDENCE.
F4–F8 SPECULATIVE (photonic LO dropout, astronomy non-detection, biology zero-baseline, physics
resting contact, compiler DIVBYZERO triage) each with a named future instrument. F2==pinv by
construction (edge is behavioral); F1 masking includes one cancellation-hidden nonzero (reported,
not smoothed); cos² irrelevant to 1–3/6–8. Stdlib-only (no numpy).
Artifacts: `seats/F/F_application_note.md`, `F_design_space.json`, `F1/F2/F3_*.py`, `F_run_all.py`, `F_measured_run.json`.

## Ranked: what we can build

1. **Zero-provenance deferred recompute engine** (C engine + A's `1/0dx` anchor + A10
   receipts/epochs). Strongest concreteness: a runtime that anchors deferred ratios with zero
   provenance, recomputes under shift, and survives closure/reopen with durable receipts.
   First experiment: extend C's engine with A's anchor, add crash-injection between REOPEN and
   RECLOSE (C's named gap), benchmark sparse vs dense with the static/dynamic DAG caveat.
2. **ML shift-invariant zero-safe normalization/CE** (D) ported into a real numpy/torch loop.
   First experiment: plug D's deferred norm/CE into real training on unnormalized batches;
   measure shift-invariance and non-finite counts vs logsumexp/float32.
3. **Exact deferred arithmetic with remainder** (B) as the provable foundation; formalize `koppa`
   as a type (closes the main gap) and prove the fractional delta in Lean (with Mathlib or a
   dedicated lemma). First experiment: `koppa` as an inductive/structured type + the cross-multiplied
   identity promoted to the fractional form.
4. **Quantum zero-state / branch-masking register** (E) with exact-to-zero `dec_branch` in the
   real crate. First experiment: replace the modular branch with an exact-to-zero one; measure
   masking overhead vs naive and whether masking-as-speedup survives.
5. **Application-logic demos** (F1–F3): hardware zero-provenance fault checker, control
   zero-gain sensor, regulatory zero-denominator no-evidence — cheap, stdlib, real logic;
   harden F1 to catch cancellation-hidden faults (currently invisible to value-only). F4–F8
   need their named instruments before any claim.

## Recommended first experiment
Build #1: zero-provenance deferred recompute engine (C + A), with a crash-injection harness
between REOPEN and RECLOSE and a sparse-vs-dense benchmark. It is runnable, falsifiable,
measured, closes C's in-memory gap, and demonstrates A's retention across a crash. Concrete
success = sparse advantage holds under the realistic DAG, receipts survive simulated crash,
and `1/0dx` remains total with provenance.

## Falsifiers / what would change the assessment
- C+A sparse advantage vanishes under realistic dense/dynamic DAGs.
- D's shift-invariance doesn't transfer to numpy float64 real training.
- E's exact-to-zero `dec_branch` doesn't hold under the real crate's modular semantics.
- F1's provenance checker still misses cancellation-hidden faults.
- Still open (from koppa-math + seats): formalize `koppa`; discrete/continuous translation;
  RTP→anchor encoding lemma; durable receipts/crash recovery; dynamic graph; 256-bit ALU /
  `dt_verify` / numpy availability.

## Honesty block
All simulation; no hardware/throughput claims. A: `dt_verify`/256-bit ALU absent; noise-dominated
small scale; fixed O(k) bug. B: no Mathlib; koppa no formal type; fold→end-to-end gcd erasure.
C: in-memory, static DAG, O(n) leaf delta; single-machine Python. D: no numpy (ctypes sim);
not a speed advantage on well-scaled data. E: `qminsky_dec_branch` modular (0→255), used explicit
boundary+koppa; no runtime claim; masking-as-speedup SPECULATIVE. F: F2==pinv; F1 one hidden
nonzero; cos² irrelevant to 1–3/6–8; F4–F8 SPECULATIVE with instruments.

## Artifacts
Seat trees copied to `panel/seats/<A..F>/` (scripts, notes, schema JSONs); originals in the
scratch panel dir. This file is the consolidated report.

## Parent summary
The panel produced six concrete, verified application directions. The anchor's durable value is
retention, zero provenance, shift-invariance, and exactness at boundaries — not universal
speedup, which is workload-specific and often erases end-to-end. Recommended first build is a
zero-provenance deferred recompute engine (C+A) with crash injection; all demos were verified
exit 0 against measured baselines and are simulation-only. Main open gaps: formalize `koppa`, close
durable/dynamic/RTP-encoding work, and confirm the sparse advantage under realistic DAG shapes.
