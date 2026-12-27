# Koppa Math — an anchoring state for deferred computation, recomputation, and zero-boundary resolution (`0dx` / `1/0dx`)

**Status:** working mathematical specification (Dec 2026). Scope is **math**, not the
hashing / `FunctionToken` / fixed-handle seal mechanism. The token module's "remainder"
(a digest integer) is a different use of the word and is **not** used here.

**What is proven where**

| Claim | Status |
|---|---|
| Deferred-pair monoid; quotient-rule numerator identity; quotient-state denominator | Lean 4.36 core (`lean/Basic.lean`), no `sorry`/`axiom` |
| Total division identity, zero-divisor anchor `(0,a)`, injectivity at zero, `0/0` distinct | Lean 4.36 core (`lean/ZeroRemainder.lean`) |
| Shared vs independent zero dispatch (cancel vs `INDETERMINATE_0_0`) | Lean 4.36 core (`lean/ZeroProvenance.lean`) |
| 20 worked/falsification checks (division, quotient rule, time shift, recomputation, closure laws) | `tools/worked_examples.py`, exit 0, 20/20 |
| `0dx`/`1/0dx` as an anchored state; recomputation/time-shift semantics; link to A9/A10 | **Spec-level proposal** (new in this repo; R-03 was "TO ATTACH") |
| Closure/reopening algebra, transition matrix, structural rules | Set Calculus Core 0.1 prose contracts (A8/A9/A10), not machine-checked here |
| RTP NP-completeness and PO-1..PO-12 | Set Calculus proof artifacts (markdown lemmas), **not** Lean/Coq kernel-checked |

No new calculus is invented. The construction uses the 0.1.1 deferred pair, the
quotient-rule state, typed zero provenance, the division algorithm, and the
Set Calculus closure/reopening layer.

---

## 1. Sources and what is actually known

### koppa (the ancient Greek letter / project namesake)
- **koppa** (Ϙ) is the project namesake — the ancient Greek alphabet letter (numeric value 90 in isopsephy) that gives this project its name
- koppa represents **the singularity concept** — the computational mathematical transform that handles what is retained at a computational boundary
- This is the **project identity / conceptual namesake**; it provides the name for the entire framework

### koppa-0.1.1 (the source library)
- `Ratio(a,b)` is the deferred state for `b/a`; `quotient_derivative(da,db)` returns `(a², b'a − ba')`; `ProjPair` carries `p`, zero multiplicity `z`, and `zero_tag`, with shared-zero cancellation only when tags match and `INDETERMINATE_0_0` for independent zeros; `DeferredChain`/`LazyRelational` compose without resolving. The 0.1.1 README is explicit: this is standard log-domain/projective practice with a type-level interface, not a new calculus.

### The anchoring state (q, r, koppa-compound)
- The koppa-math framework works with an anchoring state composed of three parts: (q, r, koppa-compound)
- **q** = quotient (collapses to 0 at zero denominator)
- **r** = remainder (retained dividend at zero)
- **koppa-compound** = the zero-boundary datum that distinguishes anchors otherwise looking the same (e.g., `anchor 1 0 = (0,1)` vs `anchor 2 0 = (0,2)`)
- This structure — the anchoring state — is the mathematical object the framework works with
- It is **the koppa framework's core structure**: the project name invokes the ancient koppa letter, and the internal mathematical structure uses koppa as its zero-boundary component, organized within the koppa framework

### REDSigm / Koppa deck
- `Koppa = "first change"`, `0dx` = zero-boundary resolution that **retains** the relationship (distinguishing zero/null/undefined/differential); `1/0dx` = reciprocal resolution via the anchored differential/remainder.
- `sources/REGISTER.md` marks R-03 (`0dx`/`1/0dx` formal examples) **TO ATTACH** — i.e. no canonical derivation existed when this spec was written.
- **Set Calculus Core** (`.../set-calculus/docs/set-calculus-core/`):
  `ANCHOR_FOUNDATIONAL_SPACE.md` (Anchor signature `A = <X,E,Ω+,Ω−,K,Σ_A,B,P,T,Adm>`,
  axioms A1–A10, provenance order `≤_P`, closure is propagation bounds not deletion),
  `RESOLUTION_TRANSITION_SEMANTICS.md` (A9: material cause, reclassification,
  reopening, 12 off-diagonal transitions, A9-1..A9-14),
  `CLOSURE_REOPENING_ALGEBRA.md` (A10: CLOSE/EXTEND/REOPEN/RECLOSE, first-terminal
  prefix, duplicate-receipt law, single-active receipt, epoch monotonicity,
  CLOSE and REOPEN are not inverses, A10-1..A10-18),
  `STRUCTURAL_PROOF_RULES.md` (A8: all five structural rules RESTRICTED),
  `TRANSFORM_SEMANTICS.md` (A5: applicability vs success, preservation, failure ≠ state).
- **RTP proofs** (`RTP_*.md`): canonical encoding `RTP-ENC-v1`, certificate `|C| ≤ 8N²`
  (stronger `5N²+2N+1`), verifier state `O(N²)`, verification `O(N⁵)`, `RTP ∈ NP`;
  `3SAT ≤p RTP_SAT`; `RTP` NP-hard; hence NP-complete for the bounded canonical
  problem. PO-1..PO-12 are reported PASS. These are **math proof artifacts**,
  not machine-checked proofs (no Lean/Coq/Isabelle files in the repo; the word
  "Lean" occurrences are incidental). The reduction is about graph/reconciliation
  transitions, **not** about ratios or `1/0`.

**Gap flagged:** there is no formal object in any source for `koppa = dx|_{t=0}`.
This spec treats `koppa` operationally (what the zero-resolution rule retains) and
says so; making it a formal type is open (§7).

---

## 2. Core definition

### 2.1 Deferred relational pair (from 0.1.1)

A `Pair` is `(a,b) ∈ ℤ²`, standing for `r = b/a` when `a ≠ 0`.

- **Composition:** `(a,b) ∘ (c,d) = (ac, bd)`; multiplicative and associative.
- **Identity:** `(1,1)`.
- **Resolution:** `res(a,b) = b/a`, on demand only.
- **Homomorphism:** when both denominators are nonzero,
  `res(x ∘ y) = res(x) · res(y)`. (Proved in 0.1.1 `seat1_ratio.lean` over `Rat`.)
- **Quotient rule:** for `r = b/a`,
  `r' = (b'a − ba')/a²`, represented by the deferred state
  `Q(a,b,da,db) = (a², b'a − ba')` with `b' = b+db`, `a' = a+da`.
  The numerator identity is exactly the finite-change identity
  `a(b+db) − (a+da)b = a·db − da·b` (Lean `qnum_eq`).
  For `r = 1/t`, `Q(d,1,1,0) = (d², −1)` at every boundary (Lean
  `inv_t_derivative_anchor`), and common scaling is value-invariant under
  cross-multiplication (Lean `fracEq_smul`).

`lean/Basic.lean` proves `compose_assoc`, `compose_identity`,
`qnum_eq`, `quotientState_denom_ne_zero`, `quotientState_resolves`
(the last is definitional projection; the nonzero side condition is the
previous theorem), `fracEq_smul` (common scaling is cross-multiplication-
equal), and `inv_t_derivative_anchor` (`Q(d,1,1,0) = (d²,−1)`).

### 2.2 Zero provenance (from `ProjPair`)

A zero is not just `0`; it carries a tag. `ProjPair.mul` keeps the tag and
sets it to `None` when two zeros with different tags multiply. `ratio`
cancels a shared zero (`0·U / 0·V = U/V`) only when tags are equal;
otherwise it returns `INDETERMINATE_0_0`. The discipline is typed:
independent zeros must not fabricate a finite ratio.

`lean/ZeroProvenance.lean` models the dispatch: `resolve .shared U V = some (U,V)`,
`resolve .independent U V = none`, and the two are distinct. This is the
*dispatch*; the arithmetic of `U/V` remains the caller's obligation.

### 2.3 The anchoring state

An **anchor** is a tuple

```
A = (R, koppa, τ, π, e)
```

- `R` — the deferred relational state: a `Pair(a,b)`, or a `ProjPair` with
  zero multiplicity/tag when the denominator is zero.
- `koppa` — the **zero-boundary datum**: what the zero-resolution rule retains at
  the boundary. Operationally `koppa = dx|_{t=0}` in the analytic case, or the
  division-algorithm remainder in the discrete case, or the quotient-rule
  numerator `b'a − ba'` evaluated at the boundary. `koppa = ⊥` when `R` has no
  zero denominator.
- `τ` — the dynamics/time coordinate: the epoch/index and the active Context,
  Authority, and rule profile under which `R` was formed. (A10 epochs are
  closure epochs; dynamics time may be finer — see §7.)
- `π` — append-only provenance, ordered by `≤_P`: `P_i ≤_P P_{i+1}`.
  It records the originating pair, every recomputation cause and delta, and
  every closure/reopen/reclose event. It never shrinks.
- `e` — the active closure receipt, or `∅` if open.

**Resolution is partial.** `res(A)` is defined only when `R` has a nonzero
denominator and the zero/provenance conditions permit. Otherwise `A` is a
boundary state, not a value. This is the formal content of "unresolved is
not unknown" and of "diverged is not contradiction".

**`0dx` (the anchored zero).** `0dx` is an anchor whose `R` is a zero
denominator with retained datum `koppa`:

```
0dx := (R = (0, koppa), τ, π, e)
```

It denotes a **boundary**, not the real number `0`. Two anchors with the
same numerical zero are distinguished by `koppa` and `π`:

- a **true zero**: no unresolved relationship, nothing retained (`koppa = 0`
  in the discrete sense, no boundary provenance);
- a **collapsed zero**: an unresolved relationship whose `koppa` was discarded —
  numerically the same zero, but the anchor has lost what the Zero
  Resolution Principle says must be retained.

The distinction is the point: `0dx` is not "zero", it is "the zero boundary
of this relationship, with its originating differential/remainder still attached".

**`1/0dx` (reciprocal resolution via the remainder).** Let `n` be an integer
numerator and `0dx = (0,koppa)` an anchored zero. Use the **total division
anchor**: for all integers `a,b` with the canonical division algorithm
`a = b·q + r`, at `b = 0` the canonical pair is `(q,r) = (0,a)`. (This is
Lean's total `Nat`/`Int` division convention: `a/0 = 0`, `a%0 = a`.) Then

```
1/0dx := (q, r, koppa) = (0, 1, koppa)
n/0dx := (0, n, koppa)
```

The identity `n = 0·0 + n` holds by construction. **This is not a claim that
`1/0 = 0`.** The quotient component `0` is the algorithmic quotient at a zero
divisor; the remainder `n` is the retained dividend; `koppa` is the retained
denominator datum. If a scalar is required, the spec does **not** invent one:
the anchor supplies a state from which `n` and `koppa` are recoverable, and any
scalar projection is an explicit convention (here: quotient `0`), made visible
rather than hidden inside an infinity/NaN.

`0/0dx` is `(0,0,koppa)`: the indeterminate anchor, distinct from `1/0dx` and
from `2/0dx`, because the remainder carries no numerator information.

### 2.4 Minimal axioms

| # | Axiom | Status |
|---|---|---|
| A1 | Deferred composition is associative with identity `(1,1)` | Lean `compose_assoc`, `compose_identity` |
| A2 | Resolution is multiplicative under composition when denominators are nonzero | 0.1.1 seat1 (`Rat`); not reproved here |
| A3 | Quotient-rule state `(a², b'a−ba')`; numerator identity; nonzero denominator iff `a≠0` | Lean `qnum_eq`, `quotientState_denom_ne_zero` |
| A4 | Shared zero cancels; independent zero is indeterminate | Lean `ZeroProvenance`; 0.1.1 `ProjPair` |
| A5 | Zero retention: at a zero denominator, `koppa` and `π` are retained; no collapse to ∞/NaN | Spec (A5 is a design requirement, not yet a Lean theorem) |
| A6 | Division anchor is total: `a = b(a/b) + a%b` for all `b`, including `b=0`, where it is `(0,a)` | Lean `division_identity`, `anchor_zero` |
| A7 | Recomputation: closure → material cause → reopen → recompute → reclose; epoch +1 on reopen; old receipt retained; fresh receipt on reclose; provenance monotone | Spec, mapped to A10; executable mini-model in the tool (8/8 laws) |
| A8 | Determinism: same anchor + same cause + same dynamics → same re-resolution | Spec + executable determinism check |

A5 and A7 are the parts that are still specification rather than proof.
Everything numeric in §3 is Lean or executable.

---

## 3. Worked examples

Raw, runnable output: `WORKED_EXAMPLES.md` (from `tools/worked_examples.py`,
exit 0, 20/20 checks). Summary:

### W1 — `1/0` via the remainder (discrete)

`div_anchor(a,b) = (q,r)` with `a = bq + r`, total at `b=0`:

| `a` | `b` | anchor `(q,r)` | quotient `q` | remainder `r` |
|---|---|---|---|---|
| 0 | 0 | `(0,0)` | 0 | 0 |
| 1 | 0 | `(0,1)` | 0 | 1 |
| 2 | 0 | `(0,2)` | 0 | 2 |
| 7 | 3 | `(2,1)` | 2 | 1 |

The quotient is constant (`1/0 = 2/0 = 0`) but the **anchor is injective in
the numerator** at zero: `1/0 ≠ 2/0` as anchors, and `0/0 = (0,0)` is
distinct from both. This is the formal content of "the remainder is what the
quotient discards". It is a total, canonical division-algorithm representation,
not a claim that the quotient is a meaningful real number.

Contrast: IEEE `1/0` raises/`inf` (or is undefined); `0/0` is NaN; 0.1.1
`ProjPair` returns `INDETERMINATE_0_0` for independent zeros. The anchor
instead retains `(0,n)` and stays computable/recomputable.

### W2 — quotient rule at the zero boundary (analytic)

For `r = 1/t`: `a=t`, `b=1`, `a'=1`, `b'=0`. At `t=0`:

- value anchor: `(a,b) = (0,1)` → division anchor `(0,1)` (`1/0`);
- derivative anchor: `Q = (a², b'a − ba') = (0, −1)`.

The derivative anchor is a zero-boundary state `0dx` with retained numerator
`koppa = −1 = (b'a − ba')|_{t=0}`. It is **not** NaN and **not** ∞; it is the
first-order coefficient that the collapsed value would destroy. Off the
boundary (`t=3`) the same state resolves to `−1/9`, matching `−1/t²`.

This is the analytic face of `0dx`/`1/0dx`: the zero is a boundary with a
retained differential, and the quotient rule gives the numerator to retain.

### W3 — recomputation as dynamics change

Anchor `A0 = (2,6)`, value `3`.

**(a) Time shift with no dynamics change (common scaling).**
`(2(2+d), 6(2+d)) = (2+d)·(2,6)` for `d ≠ −2`, so the resolved value is `3`
for every such `d` (checked `d ∈ [−1,100]`). The pair moved; the value did
not: gauge/scale invariance. The anchor still carries the old pair and the
scaling factor, so nothing was lost.

**(b) Genuine dynamics change.** Let `b = 6 + 4d` (so `Δa = d`, `Δb = 4d`).
The finite-change quotient rule gives

```
r' − r = (a·Δb − b·Δa) / (a(a+Δa))
```

with `a=2,b=6`. Exact results:

| `d` | new pair | value | from anchor+Δ |
|---|---|---|---|
| −1 | `(1,2)` | `2` | `2` |
| 0 | `(2,6)` | `3` | `3` |
| 1 | `(3,10)` | `10/3` | `10/3` |
| 2 | `(4,14)` | `7/2` | `7/2` |
| 5 | `(7,26)` | `26/7` | `26/7` |
| −2 | `(0,−2)` | boundary, no value | — |

The last row is the important one: the recomputation drives the denominator
to zero, and the result is the retained zero-boundary anchor `(0,−2)`, not a
crash and not a silently dropped term. The anchor plus the deltas determine
the new pair exactly (`F6b`), and 3000 random exact cases satisfy the
finite-change identity (`F3a`).

### W4 — time shift of the zero boundary: anchor invariant, resolution shifts

For `r=1/t`, the derivative anchor at `t=d` is `(d², −1)`: the retained
numerator `−1` is invariant, while the resolved value `−1/d²` changes:

| boundary `d` | anchor | value |
|---|---|---|
| 0 | `(0,−1)` | boundary |
| −3 | `(9,−1)` | `−1/9` |
| −1 | `(1,−1)` | `−1` |
| 2 | `(4,−1)` | `−1/4` |
| 5 | `(25,−1)` | `−1/25` |

**Recomputation/time-shift relation:** the anchor is the invariant; the
resolution is a function of `(anchor, shifted dynamics)`. Re-resolution after
a shift is not a re-derivation from scratch — it consumes the retained
`(numerator, denominator, koppa)` plus the shift, which is exactly what makes
it auditable and cheap. If the shift is a common scaling, the value is
invariant (W3a); if the shift changes the dynamics, the value changes by the
finite-change rule (W3b); if it hits a zero boundary, the result is a new
`0dx` with the retained numerator (W4, W3 last row).

### W5 — recomputation as closure/reopening (A10-shaped)

Executable mini-model of the A10 laws (all 8 true):

```
OPEN_0 --CLOSE--> CLOSED<C_0@5> --EXTEND--> CLOSED<C_0@6>   (same receipt)
CLOSED<C_0@6> --CLOSE (duplicate)--> no new receipt
CLOSED<C_0@6> --REOPEN (material, relevant, terminal-breaking)-->
        OPEN_1, C_0 superseded but retained in provenance
OPEN_1 --RECLOSE--> CLOSED<C_1@...>   (fresh receipt, epoch 1)
```

Invariants exercised: extend preserves the active receipt; duplicate CLOSE
emits no receipt; REOPEN increments epoch and retains the superseded receipt;
RECLOSE emits a fresh receipt; CLOSE then REOPEN is not identity; a stale
receipt cannot be reopened; REOPEN on OPEN is undefined; provenance is
monotone. This is a model of the prose A10 rules, not a proof of A10 itself.

Tie-back: the numeric re-resolution of W3/W4 is an A5 `Transform` result; if
it changes the public state, A9 requires a material cause and a transition
witness; if the result is terminal, A10 CLOSE requires the first-terminal
prefix and protected-residual conservation. Neither layer substitutes for
the other.

---

## 4. Falsifiable claims

| # | Claim | Test / theorem | If falsified |
|---|---|---|---|
| F1 | `a = b(a/b) + a%b` for all naturals, including `b=0`; at `b=0` the anchor is `(0,a)` | Lean `division_identity`, `anchor_zero`; script F1a–F1f | Total division does not reduce to `(0,a)` at zero, or the identity fails |
| F2 | The quotient collapses at zero (`1/0 = 2/0 = 0`) but the anchored pair does not: `anchor 1 0 ≠ anchor 2 0`, `anchor 0 0 ≠ anchor 1 0` | Lean `anchor_zero_ne_of_ne` + `decide`; script F1c–F1f | The anchor loses numerator information, or the quotient is not constant |
| F3 | `a(b+db) − (a+da)b = a·db − da·b` (quotient-rule numerator / finite-change numerator) | Lean `qnum_eq` | Algebraic identity fails |
| F4 | For `r=1/t`, the zero-boundary derivative anchor is `(0,−1)`; off zero it resolves to `−1/t²` | Script F2b–F2e | Retained numerator is not `−1`, or off-zero resolution is wrong |
| F5 | Common scaling is value-invariant: `res(λa,λb) = res(a,b)` for `λ≠0` | Script F3b (`d ∈ [−1,100]`) | Gauge anomaly: rescaling changes the resolved value |
| F6 | Finite-change recomputation matches the exact quotient rule (3000 random exact cases) and is deterministic; anchor+deltas determine the pair | Script F3a,F3c,F3d,F6a,F6b | Any exact rational mismatch, order dependence, or pair not determined by anchor+Δ |
| F7 | Time shift of the zero boundary keeps the numerator `−1` while the resolved value tracks `−1/d²` | Script F4a,F4b | Numerator not invariant, or resolution independent of the shift |
| F8 | A10-shaped closure laws: extend preserves receipt, duplicate CLOSE emits none, REOPEN needs the active current-epoch receipt, RECLOSE is fresh, CLOSE+REOPEN ≠ identity, stale reopen rejected, provenance monotone | Script closure laws (8/8) | Duplicate receipt, stale reopen succeeds, reused receipt, epoch decrease, or provenance shrink |
| F9 | Shared zero cancels, independent zero is indeterminate, and the two are distinct | Lean `shared_cancels`, `independent_refuses`, `independent_ne_shared` | Independent zeros cancel, or shared zeros do not |

F1–F9 are deliberately concrete: each has a theorem or a runnable assertion
and a stated falsifier. None is a "the design feels right" claim.

---

## 5. Status of the Resolution Transition Problem proofs

What the set-calculus repo establishes (as its own proof artifacts):

- `RTP` is a finite decision problem over an Anchor projection; certificate
  `C = <π, Δ, Ω>`, `|C| ≤ 8N²` (stronger `5N²+2N+1`), verifier `O(N⁵)`,
  hence `RTP ∈ NP`.
- `3SAT ≤p RTP_SAT` via the seven-schema `R_SAT`; `RTP_SAT` NP-hard; the
  bounded canonical `RTP` is NP-complete.
- PO-1..PO-12 are reported PASS, including canonical encoding (PO-1),
  assignment memory (PO-2), fixed rule set (PO-3), polynomial primitive
  checks (PO-4), assignment exclusivity/completeness (PO-5/6), clause
  soundness/no-bypass/terminal equivalence (PO-7/8/9), provenance
  monotonicity (PO-10), certificate bounds (PO-11), polynomial construction
  (PO-12).

What that status **is not**:

- These are mathematical proof artifacts in markdown (lemmas, cases, QED),
  not machine-checked proofs. No Lean/Coq/Isabelle/rocq files were found in
  the repo; "PASS" is the repository's proof claim, not a kernel verdict.
- The RTP is about finite graph/reconciliation transitions. It does **not**
  mention ratios, deferred pairs, `0dx`, or `1/0`. There is no theorem in
  the repo linking them.
- `R-03` in the REDSigm register is "TO ATTACH": the canonical
  `0dx`/`1/0dx` derivation was not present. This spec supplies a proposed
  derivation, clearly labeled as new, not as an existing proof.

Relevant to the anchor: **PO-10 (provenance monotonicity)** is the closest
match — append-only `P_i ≤_P P_{i+1}`, assertion lineage retained, no
erasure/impersonation — which is exactly the `π` requirement in §2.3. The
`O(N²)` certificate / `O(N⁵)` verifier bounds give a complexity frame if one
encodes a recomputation as an RTP instance (nodes = anchors/epochs, edges =
re-resolution transitions, Klein = zero boundary, target = reconciled
state). That encoding is **not** done here; doing it would be the next
formal step, and it would need a translation lemma from anchor re-resolution
to `RuleOK` transitions.

---

## 6. Known / missing / best-supported reading

**Known (grounded).** Deferred pairs are standard log-domain/projective
practice, not a new calculus; composition is associative/multiplicative;
the quotient rule gives `(a², b'a−ba')`; `ProjPair` gives a typed
shared/independent zero discipline; `DeferredChain`/scans compose without
eager resolution; Set Calculus gives a closure/reopening partial algebra and
an A9 transition contract; RTP proof artifacts claim NP-completeness.

**Missing / not claimed.**

1. A formal type for `koppa = dx|_{t=0}`. Currently `koppa` is operational
   (remainder / quotient-rule numerator / differential). This is the main
   gap.
2. A machine-checked `0dx`/`1/0dx` derivation. It is a spec + Lean lemmas
   about the division anchor and quotient rule, not a single theorem "1/0dx
   = ...".
3. A translation between the discrete division anchor `(q,r)` and the
   continuous quotient-rule anchor `(a²,N)`. They are different
   representations; a law relating them at a zero boundary is not developed.
4. Continuous/Laurent treatment of zeros of higher order, and of
   `0/0` as a limit versus an indeterminate state. Not claimed.
5. Executable semantics tying A5 transforms to A9 transitions and A10
   closures end-to-end. The repo has separate pieces (script, mini-model,
   prose contracts), not one integrated interpreter.
6. Any compression claim: the unresolved pair is not compressed (bits grow
   roughly linearly), per the 0.1.1 known limits.

**Best-supported reading (conservative).**

- `0dx` = an anchor that retains the zero-boundary relationship and its
  originating differential/remainder instead of collapsing it; numerically
  it may look like `0`, but the anchor is `(R,koppa,τ,π,e)`.
- `1/0dx` = reciprocal resolution through the total division anchor:
  `(q,r) = (0,n)` with the denominator's `koppa` retained. It is a state, not
  a scalar; the quotient `0` is explicit algorithmic convention, and the
  remainder `n` is the information the quotient discards.
- Recomputation as dynamics change / time shift = re-resolution from the
  retained anchor plus the change (finite-change/quotient rule), wrapped in
  the closure/reopening discipline: material cause → reopen (epoch +1,
  old receipt retained) → recompute → reclose (fresh receipt). Common
  scaling leaves the value invariant; genuine dynamics change moves it by
  the finite-change rule; hitting zero yields a new anchored boundary.

This reading adds only `koppa` and the time/epoch/provenance coordinates to the
existing pair; it does not add a new algebra beyond the division algorithm
and the quotient rule.

---

## 7. Open questions

1. What is the type of `koppa` — differential, remainder, formal power-series
   coefficient, or a provenance-bearing expression? Until fixed, A5 is a
   requirement, not a theorem.
2. Should anchors support arithmetic (addition/composition of `0dx` states),
   or only resolution/recomputation? Arithmetic would need a ring/field-like
   structure with explicit zero rules; not developed.
3. Is `τ` the A10 closure epoch or a finer dynamics time? The two are not
   the same; conflating them would hide causes.
4. Does the continuous case need Laurent/formal-power-series anchors for
   higher-order zeros? The integer division anchor does not cover them.
5. What is the exact A5→A9→A10 interface: which Transform results are
   "material", which are terminal, and which require reopening before the
   new state is active?
6. Can an RTP instance be built so that its certificate is literally an
   anchor trajectory, and do the existing `O(N²)`/`O(N⁵)` bounds survive the
   translation? This is the cleanest way to make the RTP link formal.

---

## 8. Artifacts and commands

```
koppa-math/
  NOTES.md                     project framing (pre-existing)
  MATH.md                      this specification
  lean/Basic.lean              Pair monoid, quotient-rule numerator, quotient state
  lean/ZeroRemainder.lean      total division anchor, 1/0 vs 2/0 vs 0/0, injectivity
  lean/ZeroProvenance.lean     shared vs independent zero dispatch
  tools/worked_examples.py     20 executable checks + worked examples (stdlib only)
  WORKED_EXAMPLES.md           raw outputs and Lean/compile record
```

Commands (from `koppa-math`):

```bash
# Lean 4.36 core, no Mathlib
for f in lean/Basic.lean lean/ZeroRemainder.lean lean/ZeroProvenance.lean; do lean "$f"; done

# worked examples and falsification checks
python3 tools/worked_examples.py > /tmp/wx.json   # exit 0, 20/20
```

Lean results: all three files exit 0; `#eval` gives
`compose ... = (30,42)`, `qnum 2 6 1 4 = 2`,
`anchor 1 0 = (0,1)`, `anchor 2 0 = (0,2)`, `anchor 0 0 = (0,0)`,
`resolve shared (3,7) = some (3,7)`, `resolve independent (3,7) = none`.
`#print axioms` shows only `propext`/`Quot.sound` (standard logic axioms),
no `sorryAx`, no additional axioms. See `WORKED_EXAMPLES.md` for the full log.