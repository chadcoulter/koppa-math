# koppa-core vectors — language-agnostic conformance package

`spec: koppa-core-vector/1`

This directory is the shared, language-neutral test package for the koppa math
core. Each language implementation (Go, Rust, Ruby, …) implements the same core
ops and runs the same cases here. The cases are generated from the verified
Python core (`kappa_core/`) by `tools/gen_vectors.py`, so the expected values
come from the reference implementation, not from any one target language.

## Layout

- `manifest.json` — spec version + the list of case files.
- `anchor.json`, `zeros.json`, `nonclosure.json`, `retention.json` — exact cases
  (integers and rationals).
- `retention_float.json` — float/simulation cases with a per-case `tol`.
- `tools/gen_vectors.py` — regenerates all case files + manifest from the Python
  core (deterministic; do not hand-edit the generated JSON).

## Case schema

Each case file is a JSON array of cases:

```json
{"id": "anchor.div_anchor_7_3", "op": "div_anchor",
 "args": [7, 3], "expect": {"q": 2, "r": 1}}
```

- `id` — stable identifier.
- `op` — the operation name (see table below).
- `args` — positional arguments (JSON numbers; rationals are two ints in `args`
  for the exact-rational ops).
- `expect` — the expected result, in the same encoding the op returns.
- `tol` — optional; relative tolerance for numeric comparison (absolute floor 1).
  Omit / 0 for exact comparison. Only `retention_float.json` uses it.

## Encodings

- **Integers**: JSON numbers.
- **Rationals**: `{"num": <int>, "den": <int>}` (reduced; den > 0). Used for
  `anchor_split` outputs and `classify_2x2` reports (`solution`,
  `particular`, `bounds`, `bracket_x0`, `bracket_x1`).
- **Booleans / strings**: as usual. `classify_2x2` returns `state` as one of
  `determined` / `bracket` / `inconsistent` / `unconstrained`, plus the relevant
  report keys (`solution`, or `null_direction`/`particular`/`free_parameter`/
  `bounds`/`bracket_x0`/`bracket_x1`, or `note`).
- **Tolerance**: for `tol > 0`, each numeric leaf is compared as
  `|got - want| <= tol * max(1, |want|)`. Rationals and booleans/strings are
  always exact regardless of `tol`.

## Operations (the contract)

All integer args are `int64`-range. The Go reference implementation is
`go/kappa`; the runner is `go/cmd/vectorcheck`.

Anchor (`go/kappa/anchor.go`):
- `div_anchor(a, b) -> {q, r}` — floor-division anchor; at `b=0`, `(0, a)`.
- `division_identity(a, b) -> bool` — `a == b*q + r`.
- `one_over_zero_dx(n, k) -> {q: 0, r: n, kappa: k}`.
- `zero_over_zero_dx(k) -> {q: 0, r: 0, kappa: k}`.
- `division_identity_at_zero(n) -> bool`.
- `one_over_zero_injective(n1, n2, k) -> bool` — `== (n1 == n2)`.
- `kappa_distinguished(q, r, k1, k2) -> bool` — `== (k1 != k2)`.
- `nonzero_kappa_is_not_collapsed(q, r, k) -> bool`.
- `collapse_recombines_exact(a, b) -> bool`.

Zeros (`go/kappa/zeros.go`):
- `resolve_typed(tag, U, V) -> {result:"ratio",U,V} | {result:"indeterminate"} |
  {result:"nonzero_or_none",U,V}`; tag in `shared|independent|nonzero|none`.
- `value_key_zero() -> 0`.
- `typed_key_zero(source) -> {source, value: 0}`; source in
  `intrinsic|inherited_shared|inherited_independent`.
- `typed_vs_value_key_conflates(shared, independent) -> bool`.
- Signed zero modeled as `(val, sign)` (exact, cross-language; like the Lean `Sz`):
  `sz_value_key(val, sign) -> val`,
  `sz_typed_key(val, sign) -> {val, sign}`,
  `signed_zero_value_eq(v1,s1,v2,s2) -> bool` (value-equal),
  `signed_zero_typed_distinct(v1,s1,v2,s2) -> bool` (val/sign differ),
  - `recip_zero_sign(sign) -> 1|-1`,
    `recip_zero_distinguishes_signed(s1, s2) -> bool`.

    Deliberately NOT an exact vector: `zeros.reciprocal_signed_zero_edge` (the
    native-float ±0 reciprocal that raises or yields ∓inf) is language-specific.
    The exact contract uses the `(val, sign)` model above instead (matching the
    Lean `Sz`); implement that, and document any native float ±0 edge separately.

Non-closure (`go/kappa/nonclosure.go`):
- `obs_sum(v0, v1) -> int`, `norm(v0, v1) -> int` (L1).
- `min_norm_zero_fiber() -> object` (true `(2,-2)` vs min-norm `(0,0)`, same
  observation, erased, erasure per component).
- `null_direction_invisible() -> object`.
- `classify_2x2(m0,m1,m2,m3, y0,y1, tlo,thi) -> {state, ...report}` — exact
  rationals; bracket reports the null direction, particular, free parameter,
  bounds, and per-coordinate brackets over `[tlo,thi]`.
- `four_states_demo() -> {determined,bracket,inconsistent,unconstrained}`.

Retention (`go/kappa/retention.go`):
- `anchor_split(value_num,value_den, d_num,d_den) -> {q, r, kappa_floor,
  kappa_ceil, tie}` — exact rationals; `r` in `[0,d)`, `q` the floor quotient,
  `tie` when `r == d/2`.
- `anchor_split_recombines(value_num,value_den, d_num,d_den) -> bool`.
- `collapse_identity_demo(values..., d) -> object` (floats; tol).
- `saturation_demo(T, seed, d, sigma0..sigmaN) -> [rows]` (floats; tol) —
  `Var(r)/d^2` saturates near `1/12` while the first-difference estimator tracks
  `2*sigma^2`.
- `build_increment(T, seed, sigma_ind) -> [floats]` (tol) — deterministic
  differential increments (SplitMix64 + Box-Muller).
- `collapse_vs_anchor(values, d) -> {coll,full,rs}` (floats; tol) — collapsed /
  anchored / remainder splits.
- `first_difference_noise_var(dx) -> float` (tol) — `Var(dx[t+1]-dx[t])/2`.
- `variance(x) -> float` (tol) — sample variance.
- `rmse(a, b) -> float` (tol) — root-mean-square error.
- `cost_of_discarding(values, target, d) -> {delta,mse_c,mse_f}` (tol) —
  MSE(collapsed,target) - MSE(anchored,target) and the two MSEs.

Multi-list ops pass their lists as **nested JSON arrays** in `args` (e.g.
`variance` args = `[[x0,x1,...]]`). `collapse_identity_demo` and
`saturation_demo` use flat args (values…, d).

## Running it

Go reference runner (checks the Go core against these vectors):

```
cd go && go run ./cmd/vectorcheck          # reads ../vectors
# or, from the repo root:
go -C go run ./cmd/vectorcheck              # default ../vectors (CWD is go/ under -C)

# Ruby (stdlib only):
ruby vectors/runner_ruby/run.rb

# Rust (cargo; serde_json + num-rational):
cd vectors/runner_rust && cargo run -- ../   # pass the vectors directory

# Python (checks kappa_core directly; stdlib only):
python3 vectors/runner_python/run.py

# Node (core library + runner; no dependencies):
node vectors/runner_node/src/runner.js
```

Exit 0 iff every case passes (exact or within tolerance). The suite is 1031
core vectors plus `vectors/edge.json` (77 edge cases: div-by-zero, floor-division
negatives, `anchor_split` ties/negatives, all four classify states including a
free-x0 bracket and contradictory-y, signed zero, and float edges) = 1108 cases.
`go test ./...` runs the Go unit tests; `python3 tests/test_core_edges.py` runs
an independent hand-computed check of the core (catches logic errors that
self-generated vectors could encode — e.g. the classify proportionality bug).
All five reference runners (Go/Ruby/Rust/Python/Node) must pass the same 1108
vectors. The Python runner delegates to `kappa_core` (anchor/zeros/nonclosure/retention)
with thin adapters; the Node runner ships the core as a library
(`vectors/runner_node/src/koppa.js`, also the package `main`) with the same
adapters, so it is reusable, not just a checker.

Regenerating the vectors (after changing the Python core):

```
python3 vectors/tools/gen_vectors.py
```

## Using it from Rust / Ruby / another language

1. Implement the ops above with the same semantics: floor division
   (`a = b*q + r` with the canonical remainder), exact integers, and rationals
   (Rust `num-rational::Rational`; Ruby `Rational`). Model signed zero as an
   explicit `(val, sign)` rather than relying on native `+0/-0` if you want the
   exact vectors; native float `+0/-0` is a language-specific edge documented in
   the Python core but not part of the exact vectors.
2. Load `manifest.json` + each case file; dispatch `op` with `args`; compare to
   `expect` using the encodings and tolerance rules above.
3. The vectors are the contract: if your implementation passes all cases, it is
   conformant with the verified Python core. The Go runner is a reference
   implementation of the loader/comparator if you want a starting point.

Falsifier: any failing case, a non-deterministic re-run (the generator and runner
are deterministic; `retention_float.json` is tolerance-based for libm
differences), or a divergence from the Python core's behavior falsifies the
corresponding piece.
