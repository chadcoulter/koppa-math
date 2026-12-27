# Seat B — deferred exact ratios with remainder retention and O(1) time-shift recomputation

**End user:** numerical/scientific computing engineer building streaming normalizers,
gains and scale factors whose denominator can hit zero (sensor counts, calibration
divisors, running averages) and who needs exact values without re-resolving a chain
every time the time base moves.

**Artifacts:** `deferred_exact.py` (runnable, exit 0), `DeferredAnchor.lean` (core-only
proofs), `seat_B_results.json` (this run's measured numbers + required keys).

Run:

```bash
python3 deferred_exact.py                 # prints report, exits 0
python3 deferred_exact.py --json-out out.json
lean DeferredAnchor.lean                  # exit 0, no sorry/axiom
```

## 1. The representation

A deferred ratio is a triple `(a, b, koppa)` standing for `b/a` when `a ≠ 0`.

- `a ≠ 0`: ordinary exact rational, reduced only when a value is needed (one gcd).
- `a = 0`: the anchored zero-boundary state `0dx`. The quotient is the convention `0`,
  the **remainder `b` is retained**, and `koppa` records the boundary. So `n/0dx → (0, n)`,
  `0/0 → (0, 0)`, and no path raises or yields NaN/Inf.
- Division is deferred too: `n/d` builds `(d, n)`, so `n/0` is constructed, not evaluated.

Operations are total and componentwise, so no operation needs a side condition:

| op | result | note |
|---|---|---|
| `mul` | `(a₁a₂, b₁b₂)` | zero anchor not absorbing: `(0,n)·(p,q) = (0, n·q)` |
| `add` | `(a₁b₂+a₂b₁, a₁a₂)` | cross-multiplied; `(0,n)+(p,q) = (n·p, 0)` |
| `shift(x, da, db)` | `(a+da, b+db)` | one step of dynamics/time change, O(1) |
| `delta(x, da, db)` | `r'−r = (a·db − da·b) / (a·(a+da))` | quotient-rule numerator, exact |
| `compare` | cross-multiplied, no division | anchors ordered by retained remainder (value undefined) |

The point of retaining `b` at `a = 0` is that the boundary does not destroy the
information a later shift needs: after `(0,n)·(p,q)` and a shift by `(da·p, 0)` the
pair is `(da·p, n·q)` and resolves as soon as `da·p ≠ 0`.

## 2. What was measured (this run, `seat_B_results.json`)

**Correctness (exact, 2000 random cases):** delta identity 0 mismatches over 1966
resolvable cases (34 boundary cases skipped by design); division totality 0 bad in
2000 divisions including zero denominators, remainder always equals the dividend;
retention under composition 0 violations in 500; all B1 answers agree across
deferred / scratch / Fraction.

**B1 — deferred accumulation vs recompute-from-scratch** (200 queries, 30-digit
operands, fold phase timed alone so the shared gcd is not mixed in):

| k | deferred build | scratch fold-only | fold speedup | end-to-end vs scratch | vs Fraction |
|---|---|---|---|---|---|
| 20 | 0.0000s | 0.0018s | 46.9x | 0.90x | 1.84x |
| 50 | 0.0001s | 0.0149s | 187.6x | 1.54x | 3.45x |
| 100 | 0.0002s | 0.0458s | 190.7x | 1.22x | 2.88x |
| 200 | 0.0010s | 0.1482s | 144.9x | 1.34x | 3.53x |

The algorithmic difference is the fold: `k` big-int multiplications per query for
recompute-from-scratch vs `1` for the deferred accumulator. End-to-end speedups are
only ~1–1.9x because both paths pay 200 gcds of large numbers per query — the gcd is
the bottleneck at these sizes, not the fold. The clean statement is the phase number
(47–191x on the fold) plus the identical answers (`answers_agree: true` everywhere).

**B2 — exact ordering vs float64** (60 values, including 53-bit near-ties):
float64 sort displaces **17 of 60** positions from the exact order; exact comparison
has 0 antisymmetry and 0 transitivity violations. Cost: 613 ns per exact cross-multiplied
compare vs 287 ns for float64 — about 2x slower per comparison, bought with exactness.

**B3b — O(1) shift vs replaying the change log from the anchor** (step time is flat;
replay grows with the log):

| k | step ns/step | replay ns/step | total ratio |
|---|---|---|---|
| 50 | 203.9 | 2606.3 | 12.8x |
| 200 | 197.9 | 7976.5 | 40.3x |
| 800 | 197.5 | 37560.3 | 190.1x |

This is the cleanest measured differential: the incremental path is O(1) per step
(~198 ns and flat), the replay baseline is O(k) per step, so the ratio grows with `k`.
All intermediate and final pairs were asserted equal between the two paths.

## 3. Provable invariants (`DeferredAnchor.lean`, Lean 4.36 core, no Mathlib)

Compiled clean, exit 0, no `sorryAx` (only core `propext`/`Quot.sound`):

- `fraceq_zero_collapses` — cross-multiplication equality **cannot** distinguish
  `(0,n)` from `(0,m)`; the value relation alone loses the boundary information.
- `zero_anchor_injective`, `anchor_pairs_distinct` — the pair `(0,n)` is injective in `n`,
  which is why the representation carries the remainder and `koppa` rather than a quotient.
- `compose_total`, `retention_mul`, `shift_after_zero_mul` — composition is total and the
  remainder is multiplicative: `(0,n)·(p,q) = (0, n·q)`, and after a shift by `(da·p, 0)`
  the pair is `(da·p, n·q)`.
- `add_zero_anchor_finite` — `(0,n) + (p,q) = (n·p, 0)`, i.e. adding a finite ratio to a
  zero anchor yields a zero anchor with a scaled remainder, not an exception.
- `delta_num`, `delta_cross` — the quotient-rule numerator equals `a·db − da·b`, and the
  cross-multiplied form of `r'−r` needs no division (so no side condition in Lean).
- `shift_determines`, `gauge_nonzero` — the shifted pair is exactly anchor+deltas, and
  common scaling is value-invariant for nonzero pairs.

The *fractional* form of the delta identity involves division, which core Lean without
Mathlib does not give me a clean tactic for; it is verified fractionally in Python on
2000 exact cases (0 mismatches) instead. Honest gap: `koppa` has no formal type yet, so the
Lean file proves the Int-level laws the representation rests on, not a typed
`1/0dx` object.

## 4. Falsifier / controls (lightweight, not a gate)

11 checks that could fail, and 5 controls that must fire — a control is a known-bad
variant that must violate the same property, so a check that passes vacuously is caught:

- C1: the delta formula with the `-da·b` term omitted differs on 492/500 cases → the
  delta check is live.
- C2: float64 sort displaces 17/60 positions vs exact → the ordering check is live.
- C3: a multiply that drops the remainder gives `(0,0)` instead of `(0,21)` → retention
  is live.
- C4: `Fraction(1,0)` raises while deferred `1/0` returns the anchor → totality is live.
- C5: ignoring `db` changes the value on 494/500 cases → the shift check is live.

Exit code is nonzero if any check fails or any control fails to fire.

## 5. Limits (stated, not blockers)

- Bit size of the unreduced pair grows roughly linearly in chain length; that is the
  price of deferring reduction, and it is why reduction is on demand.
- End-to-end gains over recompute-from-scratch are modest at small `k` because the
  per-query gcd dominates; the algorithmic win shows in the fold phase and in B3b.
- Anchor ordering uses the retained remainder, not a value (there is none).
- `koppa` remains untyped in Lean (gap listed in the brief); the fractional identity is
  exhaustively checked, not machine-checked in Lean.