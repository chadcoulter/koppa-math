# Seat A — koppa deferred / zero-provenance / 1-0dx on photonic-core primitives

**End user:** photonic/kernel integrator — the person wiring a deferred numeric
kernel into a register/ALU subsystem where a denominator can hit zero at a time
shift and the result must still be recoverable.

**What this is.** A runnable prototype that represents `1/0dx` and a deferred
ratio with zero provenance, and recomputes them under a time shift, using the
real photonic-core primitives (simulation — not hardware).

## Representation

Anchor `A = (R, koppa, τ, π, e)` with `R = (a, b)` meaning the ratio `b/a`:

- **`1/0dx`** is not computed by dividing. It is the *total division anchor*:
  at divisor `0`, `div_anchor(n, 0) = (q, r) = (0, n)`, so `n/0dx = (0, n, koppa)`
  with `koppa = n` retained. The quotient `0` is the algorithmic quotient at a zero
  divisor; the remainder `n` is the retained dividend. `0/0dx = (0,0,koppa)` is
  distinct from `1/0dx` and `2/0dx`.
- **Deferred ratio** `(a, b)` is *unresolved* (`None`, a boundary) when `a == 0`
  and resolves to `b/a` otherwise. Nothing is materialized as `inf`/`NaN`.
- **Provenance π** is an append-only sha256 hash chain, empty at construction
  ("zero provenance") and never shortened. Each shift appends one event
  `{cause, da, db, a, b, koppa, boundary}`; the anchor's digest recomputes from
  the chain.
- **koppa** is the retained zero-boundary datum (`b` when `a == 0`), and it stays in
  the history after the anchor leaves the boundary, so a collapsed zero (numeric
  `0` only) loses `n` — measured: 5 of 5 numerators lost.

## Primitives used (real paths)

| Primitive | Call | Use |
|---|---|---|
| `nhf-core` `ArithmeticUnit::dec_jz` / `inc_with_initial` | `helper dec_jz/inc` | register DEC-JZ as the boundary trigger: decrements exactly to zero and counts iterations |
| `photonic-vre` `CrtSelection` / `Modulus::ALL` | `helper crt` | the 14-modulus dynamic-CRT set (3…47) to carry/recombine koppa |
| `photonic-compute` hashing primitive | `hashlib.sha256` (same primitive as `pcomp/live.py:77`) | provenance chain |

Thin Rust driver: `helper/` (path-depends on `nhf-core` + `photonic-vre`,
built `--release --offline`). The Python script builds it if absent.

`dt_verify` (deterministic-labs exact-rational CLI) is **not present** in this
workspace, so exact arithmetic uses Python `int`/`Fraction` — the same guarantee
(exact, no float/bitwise). The brief's 256-bit wide ALU is also not present in
`photonic-core`; the fixed-width register ALU is used instead, and its
representability limit is measured below rather than hidden.

## Run

```
python3 koppa_zero_anchor.py     # exit 0 on success; writes measured.json
```

Runtime ~3 s. Exit code is 0 only if the falsifier passes and the deferred path
matches the naive baseline on every step.

## Measured (2000 shifts, anchor `2/6`, 4 boundary steps, 0 mismatches)

| Quantity | Deferred | Naive from-scratch rebuild |
|---|---|---|
| per shift | **~0.9 µs** | **~527 µs** |
| total (2000) | ~1.8 ms | ~1.05 s |
| ratio | **~650× median** (416–924× across 5 runs) | 1× |

- Exactness: deferred and naive agree on `(value, koppa, π-length)` at **all 2000
  steps — 0 mismatches**. Both are exact; the difference is cost and what is
  retained, not correctness.
- Scaling when `k` doubles: naive **~3.6–4.8× (≈4×, quadratic)**; deferred
  **~1.9–3.7×** (its per-step cost is flat at ~1 µs; the scaling estimate is
  noise-dominated at a ~1 ms total).
- Boundary: the deferred path returns a boundary anchor with `koppa` retained at
  every `a == 0` step (4 of 2000), and never raises. The naive rebuild also
  detects the boundary, but only by replaying everything.

## Other measured results

- **1/0dx**: anchor injective in `n` at zero (`1/0 ≠ 2/0 ≠ …`); `0/0 = (0,0)`
  distinct from both; a plain numeric evaluation of `1/0` raises
  `ZeroDivisionError` while the anchor does not (the refusal hook — the anchor
  never performs the division).
- **DEC-JZ**: for `a ∈ {0,1,2,3,5,8,17,63}` at 128 levels, iterations `== a`,
  `final_counter == 0`, `loop_terminated == true` — exact-to-zero, no division.
  Fixed-width limit: at 8 levels, `100` is not representable and **aliases to
  `4`** (`100 % 8`), terminating in 4 iterations — so the register is the
  trigger only for values its width can hold; the deferred pair carries the
  bigint.
- **Dynamic CRT**: the 14-moduli set (product 59 bits) recovers `koppa =
  4,000,000,000` exactly; dropping moduli until the product no longer covers
  `koppa` (9 moduli) yields `koppa mod product`, not `koppa` — the recombination is
  load-bearing.

## Falsifier (lightweight validation, not a gate)

Checks that could fail: F1 no value at `a == 0`; F2 π append-only + chain
rehash; F3 koppa retained across a boundary crossing and a later recovery; F4 `0/0`
distinct from `1/0`, `2/0`; F5 DEC-JZ trigger is target-specific (a non-zero
target stops there and never reports 0); F6 CRT truncation must *not* recover
koppa.

Controls that must fire: F4, F5, F6. Current result: **all pass, 0 failures**.

## Files

- `koppa_zero_anchor.py` — the runnable prototype (exit 0).
- `measured.json` — generated by the script; keys `application/end_user/
  use_cases/baseline/measured/demo_path/bottom_line/falsifier`.
- `helper/` — Rust driver over `nhf-core` + `photonic-vre`.

**Scope:** simulation only. No photonic-hardware speed claim is made or implied.