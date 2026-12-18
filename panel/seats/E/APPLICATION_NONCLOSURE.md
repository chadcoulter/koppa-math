# Seat E — Non-Closure Addendum: Partially-Closed Deferred Registers and the Stigma

**Simulation only.** No photonic hardware is used or claimed. Amplitudes are complex
doubles; deferred pairs and kappa values are exact `Fraction`s. "Photonic" here means
the Q-Minsky register model (QFT, controlled increment, branch decrement), not a device.

This is a **re-send addendum**, not a redo of the prototype. The seat's earlier
artifacts are kept:
`seatE_zero_state_demo.py`, `seatE_application_note.md`, `seatE_measured.json`, `probes/`.
The prior script re-runs clean: exit 0, **20/20 controls** with `--rust` (18/18 in the
default run; the rust controls need the built probe). Only wall-clock fields differ on
re-check (`seconds_ratio_register_vs_baseline` 3.572 in the stored JSON vs 2.911 on the
re-check; every semantic number is identical). New artifacts: this note,
`seatE_nonclosure_addendum_demo.py`, and `nonclosure_addendum.json` (exit 0, 19/19 controls).

## End user

A quantum/algorithm researcher or runtime/PL designer who stores deferred ratios
`r = b/a` in registers and needs the zero denominator to stay a **boundary with its
kappa datum** rather than collapsing to `0`/`inf`, and needs to re-resolve or re-open
parts of that state after a time shift — including when a shift moves a scope onto or
off `a = 0` — while being able to resume the parts whose inputs did not change.

## 1. Is closure required, or only local/optional?

**Only local and optional. No global closure step is required for correctness or
recomputation in this domain.**

Operationally:

* `resolve(a, b)` is total on deferred pairs. It never raises on `a == 0`: it returns
  quotient convention `0` with remainder `b` carried as kappa. A register can be fully
  deferred and still be resolved later with no abort.
* Two evaluation policies were compared on 1500 registers, each with one guaranteed
  boundary and four closed scopes:

  | Policy | Value mismatches | Exceptions | Boundary kappa retained | Boundary collapsed to scalar |
  |---|---|---|---|---|
  | deferred-only (hold `Open(a,b)`, resolve at the end) | 0 | 0 | 1500/1500 | — |
  | local closure (collapse non-boundary scopes to `Num`; keep boundary as `Bnd`+kappa) | 0 | 0 | 1500/1500 | 0 |

  Deferred-only and local closure agree on every branch; the local policy never
  collapses a boundary to a scalar. Closure timing is a representation choice, not a
  correctness precondition.
* The anchor difference formula `r' − r = (a·db − b·da) / (a·(a+da))` is a **local
  optional shortcut**, not a closure requirement: exact on **8841/8841** off-boundary
  shifts (prior run), undefined/degenerate on **3000/3000** shifts with `a = 0`, where
  direct pair re-resolution is exact **3000/3000**. The formula simply does not apply
  at the boundary; the pair does.

So "closed" is a local state a scope can be in (a resolved scalar), not a gate the
register must pass. The open/deferred stance is the default; closure is an optional,
scope-local event that is safe exactly where `a != 0`.

## 2. What "open" means operationally: deferred pair vs true boundary vs modular wrap

Three distinct states, measured separately:

| State | Representation | Operation | Measured |
|---|---|---|---|
| Deferred / open | `Open(a, b)`, unresolved pair | resolve on demand: quotient `0`, remainder `b` as kappa, no exception | 50/50 kappa retained in the addendum; **3000/3000** in the prior run |
| True boundary (partially closed at this sub-scope) | `Bnd(rem=0, kappa=b)` | kappa kept; mask zeroes its amplitude; tag keeps it at prob `1/n` with norm 1 | **600/600** kappa retained after a shift; **300** boundary scopes resumed with kappa kept |
| Modular wrap (closed but the wrong object) | `dec_branch` from `0` → `N−1` at `N=256` | total function; no stop, no kappa | **50/50 wraps**, **0 stops**, **0 kappa**; corrected exact-to-zero: **50/50 stops**, **0 wraps**, **50 kappa** |

The modular decrement is the important contrast: it is **total but answers a different
question**. `0 -> 255` closes over the boundary by wrapping into the group; it is a
closed total answer in the wrong domain, not an open boundary. The corrected register
tests `level == 0`, stops, and sets kappa — that test is the difference between a
false closure and openness.

Operationally, **"open" = no closed scalar in the intended domain, carried as kappa**.
A modular wrap is not that; it is a closed total function that must not be read as the
boundary. This is also the prior blocker/workaround: the shipped
`photonic-qminsky` `qminsky_dec_branch` is modular (`0 -> 255`, wrap true, measured on
the real crate in `probes/`), so exact-to-zero decrement needed an explicit boundary
test; the corrected register implements it and the demo asserts the crate behavior and
the corrected behavior as separate controls.

## 3. Do the zero-state kappa and masking results hold under partial closure?

**Yes.** 300 shifted registers started partially closed (2 boundaries + 4 closed). The
shift changed `b0` (boundary → closed), `b2` (closed → boundary), and `b4` (closed →
closed); `b1`, `b3`, `b5` were unchanged. After re-resolution:

| Measurement | Result |
|---|---|
| Mask clean after shift (boundary prob `0.0`, valid prob `1.0`, norm `1.0`) | **300/300** |
| Boundary kappa retained after shift | **600/600** boundary scopes |
| Boundary scopes resumed with kappa kept | **300** (one per trial, `b1`) |
| Scope hits resumed / recomputes reopened | **900 / 900** (3 and 3 per trial) |
| Naive "non-boundary means closed / reuse old root" stale scope mismatches | **900** (3 per trial) |

The prior masking result is therefore not an artifact of uniform all-closed or all-open
registers. It holds on a mixed register, including a branch that was closed before the
shift and is a boundary after it (`b2`) and one that was a boundary before and is
closed after (`b0`): masking operates after re-resolution, so it zeroes the
post-shift boundary set, not the pre-shift one. TAG mode keeps each boundary at prob
`#boundary/#branches` with norm 1 (prior run: `1/13`, boundary prob `0.076923076923`,
norm `1.0`).

## 4. The stigma: how a partially-closed result is represented and made recomputable

Each scope carries a stigma:

```
Stigma(scope, value: Num | Bnd, receipt: "R{epoch}:{scope}", epoch,
       in_fp: input fingerprint, kind: "closed" | "boundary")
```

Recomputation rule per scope (with stigmas from the previous epoch):

1. `force_reopen` → **REOPEN** and recompute.
2. Inputs unchanged **and** scope fully closed → **RESUME** (reuse). This is the only
   case that **blocks re-opening by default**: a fully-closed result is a cache hit.
3. Inputs unchanged **and** scope boundary/partial → **RESUME** the stigma with kappa
   retained; it is partial, not a final scalar, so it does not block re-opening.
4. Inputs changed (for any scope, closed or boundary) → **REOPEN** and recompute; the
   result may be closed or boundary afterwards.

Measured on the 300-trial shift (section 3): **900 resumed**, **900 reopened**, **300**
boundary scopes resumed with kappa kept; the fully-closed control (4 branches, unchanged
inputs) resumed **4/4** with **0** reopens, and force-reopening `c1`, `c3` recomputed to
the same values. So the stigma is what makes a partial result recomputable: it keeps
the partial progress and records which sub-scope is closed to what value, receipt, and
epoch, so you can resume unchanged scopes and re-open only boundaries/changed inputs —
without mistaking partial for fully closed (which would wrongly block re-opening) or
for fully open (which would discard progress).

The strawman control proves the marker is load-bearing. A naive "non-boundary means
closed / reuse the old root" rule goes stale on **900 scope mismatches** over 300
trials: `b0` reuses its old `Bnd` after becoming closed, `b2` reuses its old `Num`
after becoming a boundary, and `b4` reuses a stale closed value. Without the stigma,
the shifted register is silently wrong; with it, the shift is exact.

## 5. What non-closure + the stigma add to the prior result

Prior numbers kept (re-verified by re-run):

| Prior quantity | Value |
|---|---|
| Zero-state `(a=0, b!=0)` kappa retained | **3000/3000** (float path loses numerator **3000/3000**) |
| Anchor formula exact off-boundary | **8841/8841** |
| Anchor formula degenerate at `a=0`; direct pair exact | **3000/3000** / **3000/3000** |
| 13-branch mask | boundary prob **0.0**, valid **1.0**, norm **1.0**; baseline **1 exception / 1 skip** |
| Coherence | norm **1.0**; QFT/IQFT residual **0.0**; single-branch π drop **0.284023668639** |
| Crate `dec_branch` from zero | **level 255 (wrap: true)**; corrected path never wraps |
| Prior controls | **20/20** with `--rust`, exit 0 |

What the addendum adds:

* **Partial closure is representable and recomputable.** A mixed register (2 boundary +
  4 closed) shifts, reopens/resumes by stigma, and masks cleanly **300/300**; kappa
  survives **600/600** and **300** boundary scopes resume with it.
* **The stigma is load-bearing and measurable.** The naive stale-reuse control produces
  **900** scope mismatches; the stigma-based path is exact. Only a fully closed register
  blocks re-opening by default (4/4 resumed, 0 reopened); force-reopen reproduces values.
* **Closure is local/optional, not a global precondition.** Deferred-only vs local
  closure: **0** value mismatches, **0** exceptions, kappa **1500/1500**, and the local
  policy never collapses a boundary to a scalar. The anchor formula remains a local
  shortcut (8841/8841 exact; undefined at the boundary where the pair is exact).
* **"Open" is disambiguated from a modular wrap.** 50/50 modular wraps with 0 stops and
  0 kappa, versus 50/50 corrected stops with 0 wraps and 50 kappa; the deferred pair
  retains kappa 50/50. This matters because the shipped crate would otherwise silently
  close over the boundary.

Net: the prior result was about zero-state retention and recompute-under-shift. The
addendum shows the same representation supports **partial closure + stigma-driven
resumption/reopening**, and that the only state that blocks re-opening by default is a
fully closed result.

## 6. Blockers and workarounds (no stop)

* **Shipped `qminsky_dec_branch` is modular** (`0 -> 255` at N=256, wrap true, real crate
  in `probes/`). It cannot decrement exact-to-zero as-is. **Workaround:** the corrected
  register tests `level == 0`, stops, and flags kappa; the demo asserts the crate wrap
  and the corrected never-wrap as separate controls, and the rust cross-check confirms
  the crate behavior. **Future instrument:** a crate/build exposing an exact-to-zero
  branch decrement (or a boundary-aware primitive) to run the corrected path in the real
  crate rather than the Python model.
* **No runtime/throughput advantage is claimed.** The register path is ~2.9–3.8× the
  serial baseline at N=13 in Python because QFT is O(N²); the measured differential is
  semantic (no abort, exact kappa retention, one masked pass), not speed.
* **Scope shape limitation:** scopes here are leaf register branches. A DAG with
  dependent aggregates (the add/div shape in the G reference) is the natural next check
  for stigma propagation across scopes; it is not built here.

## 7. Artifacts, run, and controls

```
python3 seatE_nonclosure_addendum_demo.py --json nonclosure_addendum.json
```

Exit code 0 iff all **19** controls fire; `--quick` runs 100 trials. The JSON is
machine-written from the same run and carries the 8 required keys
(`application/end_user/use_cases/baseline/measured/demo_path/bottom_line/falsifier`)
plus `speculative`, `simulation_only`, `hardware_claim`; `all_controls_fire` is true.

Controls (lightweight validation, not a gate) include: register starts partially closed;
resumed and reopened counts nonzero; boundary scopes resumed keep kappa; the naive
strawman goes stale (>0 mismatches); every shifted trial is mask-clean; a fully closed
register reuses all scopes with 0 reopens and force-reopen reproduces values;
deferred-only vs local closure has 0 mismatches and 0 exceptions with kappa 1500/1500
and no boundary collapsed to a scalar; modular decrement wraps 50/50 and never stops,
the corrected path stops 50/50 and never wraps, and the deferred pair retains kappa
50/50. If any control fails, the run exits 1.

**Speculative.** Using stigma-driven resumption/masking as a genuine algorithmic speedup
over eager recompute is **SPECULATIVE**: this is simulation with small registers and no
quantum-advantage or wall-clock claim. **Future instrument:** a real processor/runtime
with large registers and an operation-count/clock comparison against an exact eager
`Fraction` baseline.

**Falsifier.** Fails if any control does not fire — e.g. the register never starts
partially closed; resumed/reopened counts are both 0; boundary kappa is not retained
after a shift; the naive strawman does *not* go stale; any shifted trial is not
mask-clean; a fully closed register reopens without a force; deferred-only vs local
closure differs on any value or raises; modular decrement ever stops or sets kappa; or
the corrected path wraps. Lightweight validation, not a gate.

## Files

* `seatE_nonclosure_addendum_demo.py` — runnable addendum prototype (exit 0 on all controls)
* `nonclosure_addendum.json` — machine-written addendum measurements, controls, bottom line
* `seatE_zero_state_demo.py`, `seatE_application_note.md`, `seatE_measured.json`, `probes/` — earlier seat files, unchanged