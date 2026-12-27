# Seat F — speculative design space: koppa anchor × photonic compute

**End user for this seat:** broad R&D / whoever decides what to build next.
**What this is:** an expansion of the design space, not a second implementation.
Three ideas are cheap enough to demo; the rest are labeled SPECULATIVE with a
future instrument and a first experiment. Nothing here needs a present control
to be listed. Nothing here re-derives the koppa math (see `MATH.md`,
`WORKED_EXAMPLES.md`, `lean/`); the anchor is used, not proved.

**Anchor in one line.** A = (R, koppa, τ, π, e): a deferred ratio `b/a`, the
zero-boundary datum koppa that survives when the denominator is zero, the dynamics
coordinate τ, append-only provenance π, and a closure receipt e. `0dx` retains
koppa (a boundary, not a collapsed zero); `n/0dx = (0, n, koppa)`; re-resolution after
a time shift uses (anchor, shifted dynamics), not a fresh division.

**What "photonic" means here.** Simulation only. `S = Σ w_k cos(θ_k−φ)` is a
two-coefficient linear function, useful for in-phase/quadrature-style
projections and useless as a general layer. The wide ALU (exact div/mod, 256-bit
limit) is the workhorse for the arithmetic; Q-Minsky-style registers carry
state; the cos² gate is only relevant where a 2-coefficient projection is the
actual computation. No demo below claims hardware, speed, or a photonic
advantage — each says what the photonic substrate would and would not buy.

---

## Ranked ideas

| # | Idea | Status | Demo | First experiment |
|---|------|--------|------|------------------|
| 1 | Hardware/DFT: a zero with provenance vs a zero without | concrete | F1 | 20 injected SA0 faults, 40 jobs |
| 2 | Control: zero-gain sensor is absence of information | concrete | F2 | 6 s double integrator, gain 0 for 2 s |
| 3 | Quality/regulatory: zero denominator is no evidence | concrete | F3 | 240 batch records, 40 with total = 0 |
| 4 | Photonic link: LO dropout / homodyne 0÷0 | SPECULATIVE | — | simulated LO power drop, koppa-retained reference |
| 5 | Astronomy: non-detection 0÷0 in a variability index | SPECULATIVE | — | inject non-detections, compare classification |
| 6 | Biology: zero-baseline fold change | SPECULATIVE | — | synthetic count matrix, DE flips |
| 7 | Physics/game: resting contact, zero relative velocity | SPECULATIVE | — | friction sweep, solver iterations/NaN |
| 8 | Compilers: division-by-zero triage with numerator witness | SPECULATIVE | — | fuzzed division corpus, triage precision |

---

## 1. Hardware/DFT — zero provenance vs value-only checking (demoed, F1)

**Application.** In a scanned/verified datapath, a stuck-at-zero (SA0) or
unwritten register produces a zero that is indistinguishable from a correctly
computed zero when you only look at the final value. The anchor keeps the
provenance of every zero, so a zero with a computed producer (including a
division-by-zero boundary that retains koppa) is not confused with a zero that
arrived through a stuck or missing source.

**End user.** DFT/verification engineer writing test benches and coverage
checks; a verifier who must argue "this zero is real" in a diagnostic report.

**First experiment (done).** 12-register simulated datapath, 40 jobs, 20 injected
SA0 faults on registers from the cycle after their write. Two correct baselines:
(a) value-only comparison of the final output against the clean run; (b)
provenance flagging of any zero carrying a taint or a non-computed tag.

**Measured** (`F_measured_run.json`, script exit 0):
- 20/20 injected SA0 faults flagged by provenance; 0 clean-run false positives.
- 13/13 faults on zero-valued signals were **invisible** to the final-value
  check; 6/7 faults on nonzero signals were caught by it. (One nonzero fault
  was also masked by cancellation — reported, not hidden.)
- Bookkeeping cost: 12 provenance records/job, ~1.1 kB/job, versus 0 for the
  value-only checker.
- The division path exercised the total anchor legitimately: a zero divisor
  writes `computed_boundary` with koppa = retained dividend, which is **not**
  flagged — that is the point of koppa.

**Falsifier.** A clean run that flags a computed zero, a forced zero that
escapes unfagged, or zero masking among zero targets (then the comparison is
vacuous).

**Photonic fit.** The wide ALU's exact div/mod is what would carry the division
path; the cos² gate is irrelevant here. This is an architecture/verification
idea, not a photonic-speed idea.

---

## 2. Control / dynamical systems — zero-gain is missing information (demoed, F2)

**Application.** A sensor whose gain reads 0 (calibration fault, dead channel
that does not raise a flag) sends a legitimate 0. Treating it as `p = 0` drags
the estimate; treating it as "no measurement" keeps the estimate bounded. The
anchor records the zero-gain event and retains the last valid measurement
(koppa) instead of collapsing or resetting.

**End user.** Controls/embedded dynamics owner of a sensor-fusion loop with
dropouts or zero-gain faults.

**First experiment (done).** Double integrator, 6 s, PD on the fused estimate;
gain = 0 for 2.0–4.0 s, then recovery. Four paired estimators on one plant and
one noise stream: naive (invert the gain directly → divides by 0), pinv/Kalman
(gain 0 at g = 0, correct, no reset), anchor (same update + event + retained
koppa + no reset), reinit (reset from the first valid measurement on recovery).

**Measured:**
- naive: NaN on 200/600 steps; the deployed loop loses the estimate.
- pinv and anchor: max error 0.6112 overall, 0.0391 during the dropout, and
  they agree to 0.00e+00 (the anchor is the same estimator, not a variant).
- reinit-on-recovery: 0.6292 in the 20-step recovery window vs 0.0477 for the
  anchor/no-reset policy — the reset, not the zero, is what costs the transient.
- retained koppa: last valid measurement `(z=−0.176, t=5.99 s)` held through the gap.

**Falsifier.** anchor vs pinv difference > 1e-9 (not the same estimator), no
NaN under naive (not actually zero-gain), or reinit not worse than anchor in
the recovery window (claim vacuous).

**Photonic fit.** A zero-gain channel is a hardware/calibration condition; the
fusion arithmetic is exact-int/Fraction-friendly, and a photonic receiver's
I/Q projection could supply the two coefficients — but the value here is the
provenance rule, not optical speed.

---

## 3. Quality / regulatory: zero denominator is no evidence (demoed, F3)

**Application.** Yield/pass-rate records with `total = 0`. Common defaults are
0% (reject) or 100% (accept); both are guesses. The anchor keeps
`(good, total)` with koppa = good, so "no evidence" stays distinct from a real
0% batch (`total > 0, good = 0`) and from a perfect batch.

**End user.** Quality/regulatory analyst or batch-release owner deciding
accept/reject/quarantine.

**First experiment (done).** 240 synthetic records: 40 with total = 0 (25 with
a retest that establishes the true yield, 15 without), 22 true-zero batches
with total > 0. Three policies: naive 0% default, naive 100% default, anchor
(no evidence → quarantine; retest resolves).

**Measured:**
- naive 0%: 6 false rejects, 0 false accepts, 15 silent guesses on the
  no-retest records, 0 explicit no-evidence.
- naive 100%: 19 false accepts, 0 false rejects, 15 silent guesses.
- anchor: 0 false accepts, 0 false rejects among resolved, 0 silent guesses,
  15 explicit `NO_EVIDENCE` (25 resolved by retest).
- Bucket conflation: the naive 0% default merges 62 records (40 unevidenced +
  22 true zero) into one bucket; the anchor splits 15 / 25 / 22.

**Falsifier.** Anchor produces a false accept/reject on a resolved record, or
silently accepts a no-retest zero-total record instead of saying NO_EVIDENCE.

**Photonic fit.** None needed; this is record semantics. A photonic inspection
line could supply the measurements, but the decision rule is the anchor.

---

## 4–8. SPECULATIVE (no present control required; instrument named)

**4. Photonic link: LO dropout / homodyne 0÷0 — SPECULATIVE.**
*Application.* A homodyne receiver's amplitude ratio `signal/LO` is 0/0 when the
local oscillator drops out; the naive result is inf/NaN and the link is
misread as dead. *End user.* Photonic link/beamformer owner diagnosing link
health. *First experiment.* Simulate an LO power drop (1 → 0) in a homodyne
model, compare "link dead" vs "LO off" vs "signal null" classification with a
koppa-retained LO reference and a time-shifted re-resolution. *Photonic fit.* The
cos² primitive gives the I/Q two-coefficient projection; the division/koppa is wide
ALU work. *Instrument.* A monitored-LO link with a reference-power tap and a
blind calibration sweep (real hardware campaign, not a simulation claim).
*Falsifier.* If the LO-drop and signal-null cases cannot be separated with a
retained reference, the idea has no purchase.

**5. Astronomy: non-detection 0÷0 in a variability index — SPECULATIVE.**
*Application.* Flux/variability ratios with a non-detection (0 flux, finite
error) produce 0÷0 or inf; dropping the point biases variability
classification. *End user.* Time-domain survey analyst. *First experiment.*
Inject synthetic non-detections into real light curves; compare
variable/non-variable classification under inf/NaN-drop vs an
upper-limit-aware koppa. *Photonic fit.* None directly; this is statistics plus a
photometric zero-point. *Instrument.* A time-domain survey with a simultaneous
flux-standard field and a Bayes-factor non-detection pipeline.
*Falsifier.* If the classification agreement with the upper-limit-aware baseline
does not improve on objects whose non-detection is informative, drop the idea.

**6. Biology: zero-baseline fold change — SPECULATIVE.**
*Application.* Fold change with a zero count in the control condition is 1/0 or
0/0; naive gives inf/NaN and the gene is dropped or called induced. *End user.*
Computational biologist / assay analyst. *First experiment.* Synthetic count
matrix with zeros in the control condition; measure DE calls and false-discovery
cost under inf vs an explicit "indeterminate, needs more reads" koppa. *Photonic
fit.* None — counting and statistics. *Instrument.* A spike-in calibrated
absolute quantification with replicate-based zero modeling (e.g., isotope-labeled
standards plus a zero-count model). *Falsifier.* If the indeterminate bucket
does not change any DE call or reduce false discoveries, it is bookkeeping only.

**7. Physics/game engine: resting contact with zero relative velocity — SPECULATIVE.**
*Application.* At rest on a high-friction plane the contact constraint's mass/
impulse denominator degenerates; naive solvers produce NaN, jitter, or impulse
overshoot. The anchor keeps the normal direction and the impulse bound (koppa) and
re-resolves after a time shift. *End user.* Physics/game engine or robotics
simulator owner. *First experiment.* Sweep friction coefficient at rest; count
solver iterations/NaN/overshoot for naive vs an impulse-bound anchor. *Photonic
fit.* None for the solver; a photonic force/torque sensor could supply the
contact readout. *Instrument.* A rigid-body engine with a high-friction planar
contact sweep and a torque sensor. *Falsifier.* If the anchored solve is not
iteratively cheaper or more stable at the degeneracy, the idea is not worth
the representation.

**8. Compilers: division-by-zero triage with the numerator witness — SPECULATIVE.**
*Application.* Static analysis must distinguish "division denominator provably
nonzero" from "zero denominator possible"; the numerator is a witness that a
naive abort discards. *End user.* Compiler/verification engineer. *First
experiment.* Fuzzed division-heavy corpus; triage precision/recall for
"provably nonzero" vs "unknown" with the numerator retained, against naive
"assume zero → abort". *Photonic fit.* None. *Instrument.* A UBSan/ASan fuzzer
plus a symbolic executor over the corpus. *Falsifier.* If triage precision is
no better than aborting, the witness is not paying for itself.

---

## What we would build first

1. **F1 harness as a reusable coverage checker** (highest measured differential:
   13/13 masked faults caught, 0 false positives, ~1.1 kB/job bookkeeping).
2. **F2 as a fusion-loop regression test** (parity with the correct baseline,
   beats reset-on-recovery by 0.58 in the recovery window).
3. **F3 as a batch-release decision rule** (0/0 errors vs 6/19, 15 silent
   guesses made explicit).

Items 4–8 are design hypotheses. The cheapest next step is 4 (a simulated LO
drop), because it reuses the F1/F2 event-and-koppa machinery in a photonic-adjacent
setting; 5–8 need domain data before a demo is cheap.

## Environment notes

- The brief's Python bridge path (`~/Documents/photonic-compute/pcomp`) does
  not exist; the photonic tree is under `Photonic-research/`. Seat F does not
  need it (stdlib only, no numpy in this environment).
- All three demos are pure stdlib Python, exit 0, and are paired/run under
  `F_run_all.py`.

## Artifacts

- `F1_hw_zero_provenance.py`, `F2_control_sensor_dropout.py`,
  `F3_batch_evidence.py` — runnable, exit 0, each writes its JSON to stdout.
- `F_run_all.py` — runs all three, requires exit 0 + parse, writes
  `F_measured_run.json`.
- `F_design_space.json` — the required key set for the lead idea plus all
  ranked ideas (speculative ones carry `measured: null`, an instrument, and a
  first experiment).