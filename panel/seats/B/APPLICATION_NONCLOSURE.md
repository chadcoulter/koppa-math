# Seat B — NON-CLOSURE ADDENDUM: openness, partial closure, and the stigma

**Seat:** B (computational_mathematician) · **Re-send, non-closure addendum** (BRIEF v2)
**Prior artifacts kept, not redone:** `deferred_exact.py`, `DeferredAnchor.lean`,
`seat_B_results.json`, `APPLICATION_NOTE.md` (all exit 0 / clean; prior numbers unchanged).
**This addendum adds:** `nonclosure_probe.py` (exit 0, 29 checks, 6/6 controls),
`NonclosureAnchor.lean` (exit 0, 15 theorems, no `sorry`), `nonclosure_addendum.json`,
and this note. `build_addendum.py` regenerates the JSON from the two results files.

Run:

```bash
python3 nonclosure_probe.py                 # 29 checks, 6/6 controls, exit 0 (~0.03 s)
lean NonclosureAnchor.lean                  # exit 0, no sorry/axiom
python3 build_addendum.py                   # rewrites nonclosure_addendum.json
```

Simulation only. No hardware, throughput or speed claims; the probe's ~0.03 s runtime is
a probe runtime, not a performance number.

---

## 1. What non-closure changes in seat B's domain

Seat B shipped a **total** deferred algebra: `(a, b)` standing for `b/a`, `a = 0` the
anchored `0dx` that retains the remainder, division deferred so nothing raises, and an
O(1) shift. That answers "does it crash / can I defer it?" It does not answer the
non-closure question: **does the algebra preserve openness, or can it silently close an
open object?**

Measured (500 random expression trees, oracle = "any node has `a == 0`"):

| design | silent closures (boundary truth, final pair resolvable) | tb/oracle mismatches | silent closures with tb |
|---|---|---|---|
| NAIVE `(a,b)` (shipped) | **62/500 (12.4%)** | — | — |
| FLAGGED `(a,b,tb)` | 0 | **0** | 0 |
| naive vs flagged on finite trees | identical pairs on 132/132 | — | — |

The silent closures come from **addition**: `(0,1) + (2,3) = (2,0)`, a resolvable pair
with the boundary dropped. Multiplication is boundary-conservative — a product has a
zero denominator iff a factor does — which Lean proves
(`mul_boundary_conservative`). The one-boolean `tb` ("a boundary participated in this
pair's history") fixes it: 0 mismatches, 0 silent closures, and it changes nothing when
there is no boundary (identical pairs on every finite tree).

So non-closure adds a **correctness condition the prior framing did not state**: not
"total and never raises", but "never silently closes". Totality was a proxy; the real
property is openness preservation, and the shipped algebra fails it 12.4% of the time
through addition. That is the substantive difference non-closure makes here.

## 2. Is closure ever required, or only local/optional?

**Only by consumers whose type demands a scalar — never by the algebra.**

* Closure surface: **0/4 algebra ops** need a scalar (all total on an anchor;
  `mul`, `add`, `scale`, `neg` return the deferred type). **3/3 scalar consumers** do
  (`value`, `resolve`, JSON-number refusal) — at a boundary they produce no scalar.
* Closure is **local and non-destructive**: injecting **10 explicit closures** into a
  400-step pipeline leaves the final deferred pair **identical** to never resolving.
  The anti-pattern — resolve and *replace* the object (eager) — **diverges**. So a
  local closure is an observation, not a consumption, as long as the object is kept.
* The algebra never returns a scalar by construction: the ops return the deferred type;
  `resolve` is a separate, total-on-the-object / partial-into-scalar function that
  returns `none` at a boundary. There is no path by which composing or shifting closes
  anything.

"Open" therefore means operationally: observable and actionable without resolution
(compare, shift, compose, checkpoint), stable under the algebra, reversible, productive,
and never silently converted to a scalar. It does **not** mean "never resolved" — it
means "not closed without an explicit, recorded event".

## 3. Productive vs terminating, and koppa as open boundary

* **Productive, no terminal state.** An infinite lazy shift chain yields a valid deferred
  state per step; the first 9 lazy states equal the finite reference, and checkpoints at
  **0, 1, 2, 5, 50, 150, 300, 6000** all resume to the same final state. Stopping early
  is a valid observation, not an incomplete run. (Prior B3b: ~198 ns/step flat vs O(k)
  replay, 190.13x at k=800 — unchanged; the addendum adds the prefix/checkpoint semantics.)
* **koppa as open boundary, not closed receipt.** koppa is the boundary datum (the retained
  remainder / zero-denominator provenance), transported with the object. The anchor is
  *open*, not closed: it carries no value, and Lean records it as `closed = false` with
  `value = 0`. Departure and re-entry return `(0,n)` exactly **1000/1000**; a collapsed
  sentinel (remainder dropped) fails **1000/1000**. Under the closure reading, koppa would
  be discharged by the `e` receipt into a scalar; under non-closure it is carried and
  re-read, and the receipt is at most a local provenance/open-anchor record, not a
  global closure certificate.

## 4. Partially-closed results and the stigma (the added concept)

A result is not binary open/closed. It can be **partially closed**: some sub-scopes
closed to a value/receipt at an epoch, the rest open — including a total anchor, which
is open and carries no value. The **stigma** records that so recomputation can resume
correctly.

Record per **closed** sub-scope: `{id, value, pair at closure, epoch, deps (what it
depends on), faithful}`, plus the list of scopes still **open**. A stigma is
**partial** if anything is open; **full** only if every scope is closed with a value.
Staleness is dependency-based: an unrelated scope moving does not invalidate a closed
sub-scope; a dependency moving re-opens it and bumps its epoch.

Setup: `inner = L1*L2 = 8/15` closed at epoch 0; `root = inner * 0dx(0,7) * 9/2` =
anchor `(0,504)`, open. (Pairs are `(a,b) = b/a`.)

| scenario | action | reused | reopened | stale | root vs fresh | note |
|---|---|---|---|---|---|---|
| A | shift unrelated leaf `L4` | 1 | 0 | 0 | match | inner reused as closed 8/15; root still anchor 0,504 |
| B | shift dependency `L2` (inside inner) | 0 | 1 | 0 | match | inner reopened, fresh 4/9 |
| C | stigma reported **FULL** when partial | 1 (stale) | 0 | 1 | matches 504 | reuses stale 8/15; **root remainder coincides at 504**, so a root-only check misses it |
| D | stigma **dropped** | 0 | 0 | 0 | match | correct by recomputation, but **0 reuse** — partial progress lost |
| E | stigma `full: true`, shift | 0 | 1 | 0 | match | even full closure is re-openable; the flag must not drive behaviour |

Two findings worth stating plainly:

1. **Validate the stigma per sub-scope, not only at the root.** At a total anchor the
   remainder can coincide across different inner values (504 either way), so scenario C
   has a correct-looking root while the reused sub-scope is stale. A root-only check
   would pass and serve stale progress.
2. **Dropping the stigma costs reuse, not correctness** — recomputation is still exact,
   but reuses 0. And **full closure is not irrevocable**: a `full: true` stigma still
   reopens on a dependency shift (scenario E). Under non-closure, the full/partial flag
   is metadata, not a lock.

Lean (`NonclosureAnchor.lean`, core only, no Mathlib/sorry) models this directly:
`Scope{id, value, epoch, deps, closed}`, `stale` by dependencies, `isPartial`/`isFull`,
and `reopenOne` (opens and bumps the epoch when stale, identity when fresh). The
concrete theorems: stigma is partial and not full; the anchor is recorded open, not
closed; moving unrelated `L4` does not invalidate inner; moving `L2` does; reopening a
stale scope opens and bumps epoch 0→1; reopening a fresh scope is the identity. The
same file also carries the openness laws: `tb_mul_mono`, `tb_add_mono`, `tb_shift_mono`
(openness preserved), `mul_boundary_conservative`, `naive_add_can_silently_close` (the
12.4% phenomenon in one line), and `flagged_add_records_boundary`.

## 5. Prior results (kept, unchanged)

* Delta identity: 0 mismatches over 1966 resolvable cases (34 boundary skipped by
  design); division totality 0/2000; retention under composition 0/500.
* B1 deferred vs recompute-from-scratch: fold speedup 46.9x (k=20) → 190.7x (k=100) →
  144.9x (k=200); end-to-end vs scratch 0.90–1.54x, vs Fraction 2.08–3.53x; identical
  answers. (The gcd dominates end-to-end; the fold is the algorithmic win.)
* B2 exact vs float64 ordering: 17/60 positions displaced by float64; 0 antisymmetry and
  0 transitivity violations; 613.3 ns vs 286.8 ns per compare.
* B3b O(1) shift vs replay: 12.78x (k=50), 40.3x (k=200), **190.13x (k=800)**; step
  ~198 ns flat.
* Lean `DeferredAnchor.lean`: 10 theorems, clean, no `sorry`.
* 5 prior controls fired.

## 6. Blockers and workarounds (no stops)

* **koppa has no formal type** (prior gap, unchanged). *Workaround:* the addendum models the
  boundary datum as the retained remainder plus `tb`, and the stigma value as an
  Int-encoded closed value with String deps; a typed `Fraction`/receipt and typed koppa are
  a future Lean extension, not claimed.
* **Stigma dependencies are explicit by construction**, not inferred from a program
  dependence graph. *Workaround:* deps are recorded per closed scope by hand
  (`{L1,L2}` for inner) and the reuse/reopen decisions are proven; automatic inference
  is the next instrument.
* **The tb oracle is empirical** (500 trees vs a structural oracle), not a formal
  semantics. *Workaround:* Lean proves the propagation laws and concrete cases; the
  oracle validates the flagged implementation with 0 mismatches.
* **Simulation only.** *Workaround:* the probe runtime is not a performance claim; the
  addendum's contributions are correctness and protocol.

## 7. Falsifier (lightweight, not a gate)

29 checks that could fail, 6 controls that must fire (a known-bad variant must violate
the same property, so a vacuous check is caught; exit nonzero otherwise): K1 naive
silent closure must be > 0; K2 an `a==0`-only flag must disagree with the oracle > 0;
K3 the collapsed sentinel must fail the round trip > 0; K4 eager replace must differ > 0;
K5 a stigma reported FULL must reuse a stale sub-scope > 0; K6 a dropped stigma must
reuse 0. If the naive silent-closure count were 0, or the flagged tb mismatched the
oracle, or a stale reopen did not change the value, the central claim would fail and
K1/K2/K5 would not fire.

## 8. Artifacts

* `nonclosure_probe.py` — runnable, exit 0, 29 checks, 6/6 controls (~0.03 s).
* `nonclosure_probe_results.json` — the raw measured numbers.
* `NonclosureAnchor.lean` — 15 theorems, exit 0, no `sorry` (core only).
  `#print axioms` clean for the sampled theorems.
* `nonclosure_addendum.json` — 8 required keys (`application/end_user/use_cases/baseline/
  measured/demo_path/bottom_line/falsifier`) plus `nonclosure` (answers, stigma, Lean),
  `blockers_workarounds`, `runtime_seconds`.
* `build_addendum.py` — regenerates the JSON from the prior results + probe output.
* Prior artifacts untouched: `deferred_exact.py`, `DeferredAnchor.lean`,
  `seat_B_results.json`, `APPLICATION_NOTE.md`.