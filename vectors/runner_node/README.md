# koppa-vectors-node

Node core + conformance runner for the koppa language-agnostic vectors
(`vectors/manifest.json` + the per-op case files). It is both:

  1. a **library** — `src/koppa.js` implements the koppa core (anchor, zeros,
     non-closure, retention) and is exportable for reuse; and
  2. a **runner** — checks that core against the shared 1031 vectors.

## Run

    node vectors/runner_node/src/runner.js          # from the repo root
    # or, from this directory:
    node src/runner.js                              # defaults to ../../vectors
    node src/runner.js /path/to/vectors              # explicit vectors dir
    npm run check                                   # same as the first

Exit 0 iff every case passes. The vectors are the same ones Go/Ruby/Rust/Python
check, so all five runners must agree.

## Use as a library

    const { runOp, compare, classify2x2, anchorSplit, buildIncrement } = require("koppa-vectors-node");

    runOp("div_anchor", [7, 3]);            // { q: 2, r: 1 }
    runOp("anchor_split", [1, 2, 1, 2]);    // anchored split of 1/2 by 1/2
    classify2x2([1, 1, 1, 1], [1, 1], [0, 1]);  // -> bracket state

`package.json` `main` is `src/koppa.js`, and the `bin` exposes
`koppa-vectorcheck` (the runner).

## Design notes

- **Exact ops use BigInt rationals** (normalized, denominator > 0) so the
  integer/rational cases (`div_anchor`, `anchor_split`, `classify_2x2`, …) are
  exact — no float drift. Rationals render as the vector literal
  `{"num": <int>, "den": <int>}`; integral outputs render as JSON numbers.
- **Float ops** (`build_increment`, `variance`, `rmse`, `first_difference_noise_var`,
  `collapse_vs_anchor`, `cost_of_discarding`, `collapse_identity_demo`,
  `saturation_demo`) use IEEE doubles, mirroring the formulas in
  `kappa_core/retention.py`; the deterministic simulation uses a BigInt SplitMix64
  + Box-Muller with the same sequence as the other runners. They are compared
  within each case's tolerance (`1e-9` relative), matching the other runners.
- The comparator is structural (exact for rational literals/bools/strings, tolerant
  for numerics), the same semantics as the Go/Ruby/Rust/Python runners.

No runtime dependencies; Node >= 18.
