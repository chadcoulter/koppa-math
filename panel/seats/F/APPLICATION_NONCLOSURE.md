# Seat F — non-closure addendum: stigma, partial closure, and what becomes buildable

**Seat:** F (speculative design space: koppa anchor × photonic compute, simulation only)
**Addendum to:** `F_application_note.md`, `F_design_space.json`, `F_measured_run.json`
**Prototypes added:** `F_stigma_resume.py` (extends F1), `F_stigma_batch.py` (extends F3)
**Runner:** `F_stigma_run_all.py` → `F_stigma_measured.json` (5 demos exit 0; 13/13 prior checks; 12/12 prototype checks)
**Status:** simulation only. No hardware, no throughput, no photonic-speed claim.

This addendum does not redo the prototype. It keeps every prior number, answers
what non-closure changes for F's idea set, and adds one cheap prototype per
concrete idea that the stigma actually changes: F1 and F3. F4–F8 stay
SPECULATIVE with a named future instrument.

---

## 1. Prior numbers retained (unchanged, re-verified)

`F_stigma_run_all.py` re-runs the three originals and asserts the prior numbers:

| Demo | Prior result | Check |
|---|---|---|
| F1 | 20/20 SA0 faults flagged by provenance; 13/13 zero-signal faults invisible to a final-value check; 6/7 nonzero caught; 14/20 masked total; 0 clean false positives; 12 provenance records/job, ~1076 B | 13/13 prior checks pass |
| F2 | 600 steps; naive NaN on 200/600; pinv and anchor max err 0.611225 and agree to 0.0; reinit peaks 0.629190 in the 20-step recovery window vs anchor 0.047689; retained koppa = (−0.176205, 5.99) | pass |
| F3 | 240 records; 40 zero-total (25 retested, 15 not); 22 true-zero with total > 0; naive 0%: 6 false rejects + 15 silent guesses; naive 100%: 19 false accepts + 15 silent guesses; anchor 0/0, 0 silent guesses, 15 `NO_EVIDENCE`, 225 resolved; naive bucket 62 → anchor split 15/25/22 | pass |

Nothing above was re-derived or adjusted. The addendum's claims are additions
on top of these.

---

## 2. What non-closure changes in F's idea set

### 2.1 Is closure required, or only local/optional?

**Local/optional, not global.** In F's three demoed domains the computation never
needs a closed final scalar:

* **F1 (verification):** the unit of work is a *scope* — one register at one
  cycle with a provenance record. "Clean" is a property of a probed set, not of
  the program. A release verdict is the optional global event that happens to
  require every probed scope to be closed; the re-check itself is correct with
  most scopes open.
* **F2 (control):** the estimate is a recurrence, never a closed form. There is
  no moment at which the loop needs a closed scalar; there is only the current
  open estimate and the last valid measurement (koppa) that keeps it bounded.
* **F3 (quality):** per-record resolution is local (a retest resolves one
  record). The release gate is optional and can quarantine the open records
  instead of closing them by guessing.

Empirically in F1b: **17 of 40 clean jobs are fully closed** (all 12 scopes
computed scalars, no boundary/forced/unwritten) and **23 are partially
closed** — the datapath has division-by-zero boundaries. The scope-stigma
re-check was correct on all 40 clean jobs (0 false positives) and on all 20
faulted jobs. So full closure is not a precondition for a correct
re-computation; it is a stronger claim than the task needs.

**Closure is required only where a verdict must be sound and global** — e.g. a
"no fault anywhere" release sign-off, or a batch release that must not quarantine.
Those are policy events, not computation events. Under non-closure they are
opt-in and can be answered "partially closed, N scopes open" instead of
blocking.

### 2.2 What "open" means operationally

Not a boolean. Five operational states, each with a stigma record:

| State | Stigma `kind` | Resume? | Re-open? |
|---|---|---|---|
| closed scalar | `computed` | yes, if `in_fp` (operand value+kind+taint) still matches | only if forced or explicitly requested |
| boundary (zero denominator / no evidence) | `computed_boundary` / `boundary` | yes, if `in_fp` matches; koppa retained | yes when inputs move — the boundary must be re-resolved, not copied |
| forced / tainted | `forced` | never (never resumed as clean) | yes; the difference is the fault |
| never computed / unwritten | `unwritten` | no | yes |
| stale (inputs moved) | any old stigma | no | yes, and the old stigma is marked stale, not deleted |

The stigma record is:

```
scope, value, kind, producer, koppa, tainted_by, in_fp, receipt, epoch
```

* `in_fp` = fingerprint of the operands' **(value, kind, taint)** — provenance,
  not just value. This is the load-bearing field (see §5).
* `koppa` = the retained boundary datum (retained dividend, partial numerator,
  last valid measurement).
* `receipt` / `epoch` = when and under which run the stigma was written.

**Default rule (the stigma's whole point):** a scope blocks re-opening only if it
is **fully closed** (Num/root scalar, all scopes closed, no boundary, no forced,
no unwritten, all fingerprints valid). Every other state may re-open; a state
with a valid matching stigma may **resume**. A partially closed result is
therefore recomputable: resume what still matches, re-open what moved or is a
boundary, and keep the partial progress instead of discarding it or mistaking it
for closed.

### 2.3 The stigma, in one worked micro-case (F1b, job 29)

Fault: `r4` stuck at 0 from cycle 5. Its write at cycle 4 landed clean, so `r4`
itself **resumed** with the clean stigma `(0, computed)`. Every scope that reads
`r4` re-opened and is **dirty by taint**, even though its value is unchanged:

| cyc | scope | status | value | kind | taint | dirty | clean value / kind |
|---|---|---|---|---|---|---|---|
| 0–3 | r0–r3 | RESUMED | 24, 364, 388, 8736 | computed | — | no | same |
| 4 | r4 | RESUMED | 0 | computed | — | no | 0 / computed (write landed before the fault) |
| 5 | r5 | REOPENED | 23130 | computed | {r4} | **yes** | 23130 / computed |
| 6–7 | r6, r7 | RESUMED | 8372, 348 | computed | — | no | same (do not read r4) |
| 8 | r8 | REOPENED | 23478 | computed | {r4} | **yes** | 23478 / computed |
| 9 | r9 | RESUMED | 135024 | computed | — | no | same (does not read r4) |
| 10–11 | r10, r11 | REOPENED | 152774, 152774 | computed | {r4} | **yes** | same / computed |

Root is **152774 before and after** — the value-only check says clean. The
stigma says four scopes are dirty, because the zeros that reached them came
from a forced register, not from computation. That is F1's result at scope
resolution: same value, different provenance. 4 scopes reopened, 8 resumed.

---

## 3. Prototype 1 — `F_stigma_resume.py` (extends F1; the top idea)

**Application.** An incremental re-check after an SA0 fault report: re-open the
faulted scope plus the scopes whose operands actually changed, resume the rest
with their epoch-0 stigma, and report per-scope status instead of one clean/dirty
bit. End user: DFT/verification engineer authoring test benches and coverage
checks; a verifier arguing "this zero is real".

**What it adds to F1.** F1 proved provenance beats value-only on a static
comparison. F1b makes the provenance *operational*: a per-scope stigma ledger,
a resume/re-open decision from operand fingerprints, and a dirty set that localises
the fault. Same 40 jobs / 20 injected SA0 faults / same clean ledger (verified
identical to F1's per-register values, tags, taints and koppa for all 40 jobs).

**Measured** (`F_stigma_measured.json` → `prototypes`):

| Measure | F1b |
|---|---|
| Faults detected by scope-stigma re-check | **20/20** |
| Faults masked by value-only final-root check | 14/20 (13/13 zero-signal, 6/7 nonzero) — identical to F1 |
| Stale job-keyed cache control (reuses the ledger because job inputs are unchanged) | **20/20 clean verdicts → 0/20 detected** |
| Clean-run false positives | 0/40 |
| Scope evaluations: full recompute vs scope-stigma re-check | 240 vs **101** |
| Scopes resumed / reopened (20 faults) | 139 resumed, 101 reopened (mean 5.05, max 10 per fault) |
| Clean jobs fully closed / partially closed | 17 / 23 — re-check still correct on all 40 |
| Closure required for correctness | No (`closure_required_for_correct_recheck: false`) |

**Controls that fired.** The job-keyed cache — the plausible "just cache the
last job" design — reported clean verdicts on 20/20 injected faults, i.e. it
sees nothing, because it keys on the job inputs and never looks inside the
dataflow. The value-only check masks 14/20. Only the scope stigma re-check
detects all 20 at less than half the full-recompute scope evaluations.

**Falsifier.** Fail if the scope re-check misses an injected fault, if a clean
job produces a dirty scope, if the job-keyed control also detects faults (then
the stigma is not load-bearing and the demo is vacuous), or if full closure were
required for a correct re-check while partially closed jobs exist.

**Photonic fit.** Unchanged from F1: the wide ALU's exact div/mod would carry
the division path; the cos² gate is irrelevant. This is an architecture and
verification idea, not a photonic-speed idea.

---

## 4. Prototype 2 — `F_stigma_batch.py` (extends F3)

**Application.** A retest arrives for one batch record: re-open exactly that
record, re-decide it from the retested (good, total), and resume every other
record with its epoch-0 stigma. End user: quality/regulatory analyst or
batch-release owner.

**Measured** (`F_stigma_measured.json` → `prototypes`):

| Measure | F3b |
|---|---|
| Retest events | 25 |
| Scope re-opens / resumes | **25** (1.0 per event) / **5975** (239 per event) |
| Whole-table control re-opens / resumes | 6000 / 0 (240 per event) |
| No-event control re-opens / resumes | **0** / 240 (must fire: no over-opening) |
| Final re-check after all retests | 0 re-opens / 240 resumed |
| Final `NO_EVIDENCE` / resolved | 15 / 225 |
| Anchor policy | 0 false accepts, 0 false rejects, 225 resolved |
| Naive 0% / naive 100% (retained from F3) | 6 false rejects / 19 false accepts |

**First-event trace.** `Z024`: old stigma `boundary`, old decision
`NO_EVIDENCE`; retest (7, 149) arrives; re-check re-opens `[Z024]`, resumes 239,
new decision `FAIL`; the 15 no-retest records remain open
(`Z025`–`Z039`). The 15 stay open by default — they are not silently converted
to 0% or 100%.

**What non-closure adds here.** F3's policy already refused to guess. F3b shows
the *incremental* version: a partially evidenced batch is a set of scopes in
different states (closed computed, open boundary, resolved-by-retest), and a
retest is a scoped input change, not a reason to re-decide the batch. The
whole-table control costs 240× more re-opens for the same 25 facts.

**Falsifier.** Fail if scope re-opens ≠ 25, if the final open count ≠ 15, if the
no-event control re-opens anything (over-opening), or if the anchor policy
errs on a resolved record.

---

## 5. Which of the 8 ideas become meaningfully more buildable

| # | Idea | Before | Under non-closure + stigma | Status / next step |
|---|---|---|---|---|
| 1 | Hardware/DFT zero provenance | static value-only vs provenance checker | **demoed as incremental scope re-check** (F1b): 20/20 at 101/240 scope evals, per-scope resume/re-open, dirty set localises the fault; job-keyed cache control 0/20 | Concrete. Next: reuse as a regression/coverage checker; real campaign needs scan/diagnostic access |
| 2 | Control zero-gain sensor | anchor == pinv (same estimator), reset costs the transient | the retained koppa is already a stigma; the natural extension is a per-sensor ledger (last valid measurement, epoch, input key) so a dropout re-opens the measurement scope and the predictor resumes. Not separately demoed here; prior parity 0.0 stands | Concrete conceptually; cheap next step is a small F2b ledger demo (reuses the F2 loop), or fold into the F1b harness |
| 3 | Quality/regulatory zero denominator | policy: quarantine vs 0%/100% defaults | **demoed as per-record stigma** (F3b): retest re-opens 1 of 240, 15 stay explicitly open, 0/0 anchor errors | Concrete. Next: wire to a real batch/retest feed and a release policy |
| 4 | Photonic LO dropout / homodyne 0÷0 | SPECULATIVE | non-closure gives it a specifiable shape: an open scope with koppa = retained LO reference and a reason code, re-resolved on the next LO epoch, instead of NaN/inf "link dead". Still needs a link model and a reference tap | **SPECULATIVE**; future instrument: monitored-LO link with reference-power tap + blind calibration sweep. Cheapest next demo if the parent wants one (reuses F1b/F2 event+koppa machinery), but it stays speculative until that pre-test exists |
| 5 | Astronomy non-detection 0÷0 | SPECULATIVE | open scope with an upper-limit bound instead of dropping the point; classification becomes a decision over bounded evidence, not a missing value | **SPECULATIVE**; instrument: time-domain survey with flux-standard field and Bayes-factor non-detection pipeline |
| 6 | Biology zero-baseline fold change | SPECULATIVE | open scope with "indeterminate, needs more reads" and the retained count; DE calls become explicit per-gene states | **SPECULATIVE**; instrument: spike-in calibrated absolute quantification with replicate-based zero modeling |
| 7 | Physics resting contact, zero relative velocity | SPECULATIVE | open constraint scope with the normal direction and impulse bound (koppa), re-resolved after a time shift; no NaN state to scrub | **SPECULATIVE**; instrument: rigid-body engine with high-friction planar contact sweep + torque sensor |
| 8 | Compilers div-by-zero triage with numerator witness | SPECULATIVE | open "unknown denominator" scope carrying the numerator witness; triage resumes known paths and re-opens only the ambiguous ones | **SPECULATIVE**; instrument: UBSan/ASan fuzzer + symbolic executor over a division-heavy corpus |

Summary: the three concrete ideas gain an operational incremental story
(F1 demoed, F3 demoed, F2 implied by its own koppa/parity result). The five
speculative ideas gain *specifiable* open-scope semantics — what is open, what
koppa retains, what re-opens it — but no present data or instrument, so they stay
SPECULATIVE with the instruments named above. Non-closure makes them easier to
specify, not demoable.

---

## 6. Cheap clarifying check for the top idea (F1)

Two checks, both already in `F_stigma_resume.py`:

1. **Is the stigma load-bearing, or is the ledger enough?** Run the re-check
   with a job-keyed cache (reuse the whole epoch-0 ledger because the job
   inputs are unchanged, no per-scope fingerprints). Result: clean verdicts on
   20/20 injected faults — the fault is invisible. With per-scope
   value+kind+taint fingerprints: 20/20 detected. The stigma, not the ledger,
   is what makes re-opening correct.
2. **Is closure required?** Count fully closed clean jobs: 17/40; 23 are
   partially closed (division boundaries). The re-check is correct on all 40
   with 0 false positives, and `closure_required_for_correct_recheck` is false.
   A policy that demanded full closure would have rejected 23/40 healthy jobs
   for no reason.

A third, smaller check: the value-only baseline masks 14/20 (13/13 among zero
targets), so the comparison is not vacuous — there is real masking to explain.

---

## 7. What non-closure + the stigma add to the prior result

* F1's 20/20 becomes an **incremental, scoped** re-check: 101 scope evaluations
  instead of 240, 139 scopes resumed, and a per-scope dirty set that says
  *where* the fault is (r5/r8/r10/r11 via taint {r4}) rather than only that the
  job is dirty. The masked-fault class is explained mechanistically: same value,
  different provenance — not numerical cancellation.
* The **job-keyed cache control (0/20)** shows the earlier "just keep the last
  result" design would have missed every fault; the stigma is load-bearing, not
  bookkeeping.
* **Closure is shown not required**: 17/40 clean jobs fully closed, 23 partial,
  re-check correct on all 40, 0 false positives. Full closure is a release
  policy, not a computation precondition.
* F3's 0/0 anchor errors become an **incremental** story: 25 record re-opens
  for 25 retests, 5975 resumes, 6000 for the whole-table control, 0 for the
  no-event control; 15 records remain explicitly open instead of being guessed.
* F4–F8 gain specifiable open-scope/koppa/reason semantics, still speculative with
  named instruments.

**Blocker + workaround.** The first F1b version fingerprinted operands by
*value only*. That made a forced 0 read indistinguishable from a computed 0:
all 12 scopes resumed, 0/20 faults detected, and the small case showed every
scope RESUMED with the clean root. Workaround: include the operand's **kind and
taint** in `in_fp` (`value|kind|tainted_by`), so a forced zero is a different
key from a computed zero. After the fix: 20/20 detected, 101 scope evaluations,
and the small case shows exactly four dirty scopes (r5/r8/r10/r11) with values
identical to clean. This is itself a finding: a provenance ledger that keys on
values alone is a job-keyed cache in disguise.

Environment notes: the brief's `~/Documents/photonic-compute/pcomp` path does not
exist (prior note), and this environment has no numpy; both demos are stdlib-only
and do not need them. No other blocker.

---

## 8. Artifacts and how to run

```
F_stigma_resume.py     F1 stigma ledger + scope resume/re-open re-check (exit 0)
F_stigma_batch.py      F3 per-record stigma + retest re-open (exit 0)
F_stigma_run_all.py    runs all five demos, asserts prior + prototype checks,
                       writes F_stigma_measured.json (exit 0)
APPLICATION_NONCLOSURE.md   this note
nonclosure_addendum.json    8-key addendum + non-closure fields + per-idea table
```

```
python3 F_stigma_run_all.py     # 5 demos OK, 13/13 prior checks, 12/12 prototype checks
```

Prior artifacts are untouched: `F1_hw_zero_provenance.py`,
`F2_control_sensor_dropout.py`, `F3_batch_evidence.py`, `F_run_all.py`,
`F_measured_run.json`, `F_design_space.json`, `F_application_note.md`.

**Limits.** Synthetic datapath and synthetic batch records; no scan access, no
real retest feed, no hardware. The F1b ledger is per-register and in-memory; a
real checker would need the same stigma record emitted by the toolflow and a
defined epoch boundary (what counts as a new run). F2's stigma ledger is the
natural next demo, not yet built. F4–F8 remain SPECULATIVE with the instruments
named in §5.