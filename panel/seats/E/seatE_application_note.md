# Seat E — Zero-state resolution and recompute-under-shift in Q-Minsky registers

**Simulation only.** No photonic hardware is used or claimed. Amplitudes are
complex doubles; deferred pairs are exact `Fraction`s. "Photonic" here means the
Q-Minsky register model (QFT, controlled increment, branch decrement), not a
device.

## End user

A quantum/algorithm researcher who stores a deferred ratio `r = b/a` in a
register and needs the zero denominator to stay a *boundary* (with its kappa
datum) rather than collapsing to `0` or `inf`, and needs to re-resolve the ratio
after a time shift `(da, db)` exactly — including when the shift lands on `a = 0`.

## What the register does

A basis state `|s>` carries a deferred pair `(a, b)` with `r = b/a` plus a kappa
datum: the remainder the quotient discards when `a = 0`.

* `resolve(0, b)` → quotient `0` (convention), remainder `b`, kappa `b`. No
  exception, no collapse.
* **TAG mode**: the boundary branch keeps its amplitude and carries
  `kappa != 0`; norm stays 1, so the zero-state is retained, not deleted.
* **MASK mode**: the boundary amplitude is multiplied by exactly `0` and the
  state is renormalized (post-selection). Boundary prob `0.0`, valid prob `1.0`,
  norm `1.0`.
* **Recompute under shift**: re-resolving `(a+da, b+db)` is exact. The anchor
  difference identity `r' - r = (a*db - b*da) / (a*(a+da))` is exact
  (`8841/8841`) whenever `a*(a+da) != 0`, and **undefined on `3000/3000`**
  boundary shifts where `a = 0`; direct pair re-resolution is exact on all
  `3000/3000` of those. So at the boundary you must re-resolve from the pair —
  the formula cannot substitute.
* **Branch masking / interference**: 13 candidate shifts in superposition, one
  of them zero-denominator. One masked pass zeroes exactly that branch
  (`boundary prob 0.0`, `valid prob 1.0`, `norm 1.0`, QFT→IQFT residual `0.0`).
  The correct baseline must run 13 serial divisions and handles the bad one with
  1 exception and 1 skip.
* **Coherence / error check**: masked state norm `1.0`; a single-branch `pi`
  phase moves the interferometer readout `P(0)` from `1.0` to `0.715976331361`
  (drop `0.284023668639`), so a one-branch phase error is visible.

## Measured (default run, 3000 trials; `--quick` for 200)

| Quantity | Register / anchor | Correct baseline (serial `Fraction`) | Lossy path (float) |
|---|---|---|---|
| Zero-state `(a=0,b!=0)` kappa retained | 3000/3000 (100%) | n/a (raises `ZeroDivisionError`) | 0/3000 numerator kept (100% lost) |
| Recompute off-boundary, formula exact | 8841/8841 (100%) | 8841/8841 direct | — |
| Recompute at `a=0`, formula | undefined 3000/3000 | direct exact 3000/3000 | — |
| 13-branch mask | boundary prob 0.0, valid 1.0, norm 1.0 | 13 attempts, 1 exception, 1 skipped, 12 valid | — |
| Coherence | norm 1.0, QFT/IQFT residual 0.0 | — | — |
| Single-branch `pi` phase | `P(0)` 1.0 → 0.715976331361 | — | — |

Runtime is **not** an advantage: the register path is ~3x the serial baseline at
N=13 in Python because the QFT is O(N²). The measured differential is semantic
(no abort, exact kappa retention, one masked pass), not speed.

## Blocker and the workaround adopted

The shipped `photonic-qminsky` `qminsky_dec_branch` is a **modular** decrement:
decrementing level 0 wraps to `N-1`. Measured on the real crate at N=256:
`0 -> 255`, `wrap: true` (50/50 steps in the demo's modular model). That is a
collapsed zero, not a stop, so "decrement exact to zero" needs an explicit
boundary test. Workaround: the corrected register tests `level == 0`, stops, and
flags kappa; the demo asserts the crate behavior (`crate_wraps_at_zero`) and the
corrected behavior (`corrected_never_wraps`) as separate controls.

Cross-check against the real crate (`--rust`, builds `probes/`):
`dec_branch` from zero → level 255 (wrap true); QFT of `|0>` total prob 1.0;
IQFT after QFT `|amp0|^2` 1.0; QFT|1>IQFT `|amp1|^2` 1.0; `cinc` on `|+>|0>`
gives 64 nonzero levels with total prob 1.0.

## Run

```
python3 seatE_zero_state_demo.py --rust --json seatE_measured.json
```

Exit code 0 iff all 20 controls fire; 1 otherwise. `--quick` runs 200 trials.
The default run is self-contained (no cargo, ~1s). `--rust` additionally builds
and probes the real crate under `probes/`; the first build is ~2 min (cold,
427M target cache — delete `probes/target` to reclaim space, `--rust` rebuilds).
The JSON is machine-written from the same run, so its numbers match the console.

## Falsifier / controls (lightweight validation, not a gate)

20 checks must fire, e.g.: kappa retention 100%; float baseline loses the
numerator every trial; off-boundary formula match 100%; formula degenerate on
every `a=0` case; boundary direct exact 3000/3000; tag boundary prob `1/13` with
norm 1; mask boundary prob 0 and valid prob 1 with norm 1; QFT/IQFT residual 0;
baseline exactly 1 exception and 1 skip; coherence norm 1; interferometer drop
> 0.1; crate wraps at zero and the corrected path never wraps; QFT preserves
norm. If any fails, the run exits 1.

## Speculative

Using branch-masking as a genuine algorithmic speedup (superposition over many
shifts) is **SPECULATIVE**: this is N=13 in simulation with no quantum-advantage
claim. Future instrument: a real processor with N >> 13 shifts and an
operation-count/clock comparison against an exact serial baseline.

## Artifacts

* `seatE_zero_state_demo.py` — runnable prototype (exit 0 on all controls)
* `seatE_measured.json` — machine-written measurements, controls, bottom line
* `probes/` — Rust cross-check against the real `photonic-qminsky` crate
