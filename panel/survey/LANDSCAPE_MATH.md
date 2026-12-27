# Koppa — Math / Formalization Landscape (Seat L1)

**Scope.** Read-only survey of `koppa-math/` (MATH.md, NOTES.md, RESEARCH_PLAN.md, PANEL.md,
WORKED_EXAMPLES.md, lean/, panel/ incl. NONCLOSURE_STIGMA_PANEL.md and seats N1–N5) and
`robotics-transform-nonclosure/` (ROBOTICS_NONCLOSURE_TRANSFORM_PANEL.md,
SETRESOLUTION_PANEL.md, seats R1–R3, S1–S3, T1–T2). No repo was modified; every probe was run
on a scratch copy or in `/home/ccoulter/.hermes/cache/scratch/koppa-noise/`.

**Capability-first framing.** This memo describes what each artifact **is** and **does**, with its
verification status, and proposes experiments as builds. It does not grade, and it contains no
"this cannot be done" claims. Edges are given by internal mechanism + status.

**Status labels used throughout**

| Label | Meaning |
|---|---|
| **Lean-proven** | Kernel-checked in Lean 4.36 core (`import Init`, no Mathlib, no `sorry`, no `axiom`). |
| **Prototype-verified** | Exit-0 script with named checks / cross-checks / re-run determinism (numbers as reported or as re-run here). |
| **Spec/prose** | Written contract, theorem list, or proof artifact in markdown; not machine-checked. |

---

## 0. What was verified for this memo (actual execution)

| Check | Command | Result |
|---|---|---|
| Core Lean files | `lean` on copies of `lean/Basic.lean`, `ZeroRemainder.lean`, `ZeroProvenance.lean`, `AnchoredState.lean` | all exit 0; `#eval` outputs match the README (`(30,42)`, `2`, `(0,1)`, `(0,2)`, `(0,0)`, `(2,1)`, `Res.some (3,7)`, `Res.none`) |
| Axiom set | `#print axioms` on 18 key theorems | only `propext`/`Quot.sound`; `a8_determinism`, `one_over_zero_dx_injective`, `koppa_distinguished`, `collapsed_not_separating` depend on no axioms; no `sorryAx` |
| Executable checks | `python3 tools/worked_examples.py` | exit 0, `all_checks_pass: true`, `n_checks: 20`, all 8 closure laws true |
| N1 prototype | re-ran `n1_prototype.py` on a scratch copy | exit 0, regenerated `N1_measured.json` **byte-identical** to the repo file |
| N4 verification | re-ran `N4_verify.py` on a scratch copy | exit 0, `n_pass: 13`, `n_fail: 0`, regenerated JSON **byte-identical** |
| Panel seat B Lean | `lean` on `panel/seats/B/DeferredAnchor.lean`, `NonclosureAnchor.lean` | both exit 0, no `sorry`/`axiom` (grep) |
| Core tactic availability | `by ring` / `by abel` / `by ring_nf` in core Lean 4.36 | `unknown tactic` — no `ring` in core |
| Candidate Lean seeds | `Proposals2.lean` (see E2/E3) | compiles; `qnum_eq'` by `omega`, `qnum_homo_ad` by explicit `Int.mul_assoc`/`mul_comm` rewrites, `retained_separates` by `Prod.snd` congruence |
| Prototype math seeds | uniform-quantization variance; in-span vs out-of-span unmodeled regressor | exact discrete uniform variance `(d²−1)/12` (the continuous `d²/12` figure N1 cites, in the discrete limit) for d = 1..59; in-span truths `(1,2)` ≡ `(3,0)` bit-identical increments, out-of-span distinguishable (max diff 4) |

Not re-run: R1–R3 / S1–S3 / T1–T2 (no Lean artifacts; their status is taken from the panel docs,
which report exit-0 scripts and deterministic JSONs). No hardware or throughput claims are made
anywhere in this memo.

---

## 1. Orientation: the objects the math is about

1. **Deferred pair** `(a, b)` standing for `b/a`; composition componentwise; resolution on demand.
   The pair is a *presentation* of a ratio, not the ratio. (Lean proves the presentation algebra.)
2. **Quotient-rule state** `Q(a,b,da,db) = (a², b'a − ba')`; its first component is the new
   denominator, its second the retained numerator. For `1/t` this is `(d², −1)` at every `d`,
   including `0`.
3. **Typed zero provenance** `ProjPair(SP, z, zero_tag)`; shared zeros cancel, independent zeros
   are `INDETERMINATE_0_0`. The Lean models the *dispatch* only.
4. **Total division anchor** `(q, r)` with `a = b·q + r`; total at `b = 0` by Lean's
   `a/0 = 0`, `a%0 = a`, giving `(0, a)`. The quotient collapses; the anchor is injective in `a`.
5. **Anchoring state** `A = (R, koppa, τ, π, e)`: deferred relation `R`, zero-boundary datum `koppa`,
   dynamics/time `τ`, append-only provenance `π`, active closure receipt `e`.
6. **`0dx`** = an anchor at a zero denominator that retains `koppa` (a boundary, not the number 0).
   **`1/0dx`** = reciprocal resolution through the division anchor: `(0, n, koppa)`.
   **`0/0dx`** = `(0, 0, koppa)`, indeterminate and distinct from `n/0dx` for `n ≠ 0`.
7. **A10** closure/reopening: CLOSE / EXTEND / REOPEN / RECLOSE, first-terminal prefix,
   duplicate-receipt law, single-active-receipt, epoch monotonicity, CLOSE and REOPEN not inverses.
8. **A9** public-state transitions (12 off-diagonal), A5 transforms (applicability vs success),
   A8 structural rules (five RESTRICTED), and the **stigma** (per-scope kind + value/bracket +
   receipt + epoch + input fingerprint with kind+taint).

The through-line: **retention**. A collapsed value discards the relationship; the anchor keeps a
typed retained datum plus provenance so the state can be re-resolved, audited, or reopened.

---

## 2. The Lean surface (verified)

### 2.1 Files and theorems

| File | Defines | Key theorems (exact names) | Status |
|---|---|---|---|
| `lean/Basic.lean` | `Pair := Int × Int`, `compose`, `identity`, `FracEq`, `qnum`, `quotientState` | `compose_assoc`, `compose_identity`, `fracEq_smul`, `qnum_eq`, `quotientState_denom_ne_zero`, `quotientState_resolves`, `inv_t_derivative_anchor` | Lean-proven |
| `lean/ZeroRemainder.lean` | `anchor a b := (a/b, a%b)` | `division_identity`, `anchor_zero`, `quotient_zero_const`, `anchor_zero_injective`, `anchor_zero_ne_of_ne` | Lean-proven |
| `lean/ZeroProvenance.lean` | `Prov`, `Res`, `resolve` | `shared_cancels`, `independent_refuses`, `independent_ne_shared`, `tag_matters` | Lean-proven |
| `lean/AnchoredState.lean` | `Anchor := (q, r, koppa)`, `divAnchor`, `oneOverZeroDx`, `zeroOverZeroDx`, `Cfg`, `close/extend/reopen/reclose`, `s1..s4` | `divAnchor_zero`, `one_over_zero_dx_quotient_collapses`, `one_over_zero_dx_retains`, `division_identity_at_zero`, `zero_over_zero_dx_ne_one_over_zero`, `one_over_zero_dx_injective`, `koppa_distinguished`, `nonzero_koppa_is_not_collapsed`, the 8 `law_*` theorems, `epoch_monotonicity`, `a8_determinism`, `a8_recompute_deterministic` | Lean-proven (see 2.2 for strength) |

`#print axioms` results (verified): the arithmetic theorems and the A10 laws depend only on
`propext`/`Quot.sound` (standard logic); `a8_determinism`, `one_over_zero_dx_injective`,
`koppa_distinguished` depend on no axioms. No `sorryAx` anywhere.

### 2.2 What those proofs say — and the strength at which they say it

These are facts about the **definitions**, and they are correct. The interesting question is what
a reader is entitled to infer.

* **`Anchor` is a flat `Int × Int × Int` triple.** `koppa` is a single `Int`. The spec's
  `A = (R, koppa, τ, π, e)` is **not** one Lean type: `Anchor` carries `(q, r, koppa)`; `Cfg` carries
  `(epoch, phase, receipt, receipt_epoch, horizon, prov)`. There is no theorem embedding one into
  the other, and no single object that is both the anchor and the closure state.
* **`0dx` is not a Lean constant.** `oneOverZeroDx n koppa` is `(0, n, koppa)` — the *reciprocal*
  resolution. The spec's `0dx = (R = (0,koppa), τ, π, e)` is the anchored zero state; Lean proves
  arithmetic *about* the reciprocal, not a theorem of the form "`0dx` retains `koppa` and `π`".
* **`divAnchor` is `Nat × Nat`; `Anchor` is `Int`.** The discrete division anchor and the `Int`
  anchor are unrelated definitions; no theorem connects `divAnchor a b` to `Anchor`.
* **The 8 A10 laws are statements about the canonical path** `OPEN_0 → CLOSE → EXTEND → REOPEN →
  RECLOSE` (`s1..s4`), each a `match` on those fixed lets. They are universal only in the trivial
  sense that the definitions are total. A general statement — "for every `Cfg` and every legal
  history, EXTEND preserves the active receipt" — is not the form of the theorem.
* **A8 is definitional.** `a8_determinism (c) (t) : close c t = close c t` and
  `a8_recompute_deterministic` are `(a+da,b+db) = (a+da,b+db)`. They record that the defined
  operations are functions; they do not state that re-resolution is independent of provenance/receipt,
  which is the substantive A8 claim.
* **A10 inputs are booleans, not predicates.** `close/extend/reclose` take `terminal : Bool`;
  `reopen` takes `breaks : Bool`. "First-terminal prefix", "material/relevant", and
  "protected-residual conservation" are not encoded: `Cfg` has no residual field, and the caller
  supplies the flags. So the A10 algebra is a *flagged model* of the prose axioms A10-1..A10-18,
  not a proof of those axioms.
* **No namespace.** The files declare no `namespace`, so all names are flat in the root namespace
  (verified: `AnchoredState.law_extend_preserves_receipt` is unknown; `law_extend_preserves_receipt`
  resolves). Harmless now, a rename-collision risk as files grow.
* **No Mathlib, and core Lean has no `ring`.** Polynomial identities therefore need explicit
  `Int.mul_assoc`/`mul_comm`/`mul_sub` rewrites. This is a real cost for the scaling/translation
  laws proposed below (verified: `by ring` is `unknown tactic`).

**Net:** the arithmetic core and the closure *path* are kernel-checked; the specification's
structural claims (5-field anchor, koppa's type, A9, A7, A8's five rules, determinism as independence
from provenance) are not.

---

## 3. The spec/prose surface (named gaps)

| Item | Where it lives | Status | What a formal statement would look like |
|---|---|---|---|
| **A9** 12 off-diagonal public-state transitions + A9-1..A9-14 | `set-calculus/.../RESOLUTION_TRANSITION_SEMANTICS.md`, cited in MATH.md §1/§5 | **Spec/prose** | An inductive `Transition` (12 constructors), a `step : PublicState → Cause → Option (PublicState × Witness)`, and theorems: material cause ⇒ exactly one transition; non-material ⇒ none; terminal equivalence; old receipt retained in `π` on reopen. |
| **koppa type** | MATH.md §7.1 ("what is the type of koppa … open"); Lean gives `koppa : Int` | **Spec/prose + coarse Lean** | An origin-indexed `koppa` (remainder / quotient numerator / differential coefficient / provenance) with a common carrier and agreement theorems where two origins are defined. |
| **A7** recomputation (closure → material cause → reopen → recompute → reclose; epoch +1; old receipt retained; fresh receipt; provenance monotone) | MATH.md §2.4, W5; executable mini-model 8/8; F3a/F6b scripts | **Spec/prose + executable** | A `reresolve : Anchor → Delta → Anchor` (or `Option`) function, the cocycle law for deltas, and epoch/provenance bookkeeping as theorems. |
| **A8 structural rules** (five RESTRICTED) | `set-calculus/.../STRUCTURAL_PROOF_RULES.md` | **Spec/prose** | The five rules as inference restrictions on the transition relation; a proof that the A9 step respects each. |
| **RTP NP-completeness + PO-1..PO-12** | `RTP_*.md` proof artifacts, cited in MATH.md §5 | **Spec/prose (math proof artifacts)** | `RTP-ENC-v1` as an inductive type, a `verify : Certificate → Bool`, soundness (`verify c = true → satisfying assignment`), and the `3SAT ≤p RTP_SAT` reduction as a theorem about the encoding. |
| **0dx/1/0dx as a single theorem** | MATH.md §2.3 (spec-level proposal); R-03 was "TO ATTACH" | **Spec/prose + arithmetic lemmas** | A theorem stating the anchored-zero definition and the reciprocal resolution in one place, with the `Int`↔`Nat` bridge made explicit. |
| **Stigma placement** (`e`, `π`, or a separate field) | RESEARCH_PLAN.md open gaps; prototypes use a sidecar | **Open / prose** | A `Stigma` structure in the anchor state; a soundness theorem for the resume rule (matching fingerprint + fully closed ⇒ reuse preserves the composite). |
| **Durable stigma across restart** | open gaps; C/E name it | **Not implemented** (in-memory prototypes) | Persistence/replay semantics: rebuild from `π` + state and prove equality with the pre-restart state (A's rebuild-from-π is prototype-only, 0 mismatches/1994 steps). |
| **Receipt-as-capability** | speculative, prior panel | **Prose/speculative** | A capability typing: a receipt authorizes exactly the transitions it names. |
| **Continuous / higher-order zeros** | MATH.md §6.4, §7.4 | **Not covered** (integer/Nat anchor) | Laurent / formal-power-series anchors; a simple-zero translation first, then higher order. |
| **Discrete↔continuous anchor translation** | MATH.md §6.3 ("not developed") | **Named gap** | A common carrier (truncated formal power series / linearized pair) plus a translation lemma at a simple zero. |

---

## 4. N1–N5 (noise/remainder panel): the math edges and where they land

All five are **prototype-verified** (exact rational arithmetic; N4 re-run 13/13 and byte-identical;
N1 re-run byte-identical). None is Lean-proven; none claims a new estimator.

| Seat | What it is / does (internal mechanism) | Math content | Status |
|---|---|---|---|
| **N1** | Anchored `(q, r, koppa)` with typed zero provenance; collapse baseline `q*d` discards `r`; differencing estimator for the noise floor; collinear regressors → bracket. | The decomposition `q·d + r` is exact; collapse error equals the remainder RMS by construction. `Var(r)` saturates at `d²/12` and is amplitude-blind — a quantizer property, not a noise meter (exact discrete uniform variance `(d²−1)/12`, confirmed for d = 1..59). Identifiability fails exactly when regressors are collinear (rank deficiency). | Prototype-verified. |
| **N2** | `x = b + a·t + η`; differencing annihilates the level; remainder OLS recovers `b` with error `σ/√n` × anchor-position factor; independent zeros give bias floor `b − b_ref`. | The level lies in the kernel of the differencing operator, so it is invisible in increments and needs a level anchor. The `σ/√n` term is the usual OLS rate; the independent-zero bias is model misspecification and does not shrink with `n`. | Prototype-verified (use cases UC1–UC4). |
| **N3** | Residual `r[t] = Σ_i a[t][i] g_i z_group[i]`; per-actor stamps; full rank → exact zeros; rank deficient → bracket; cancellation (`r = 0` with nonzero contributions) → indeterminate; value-only key mis-assigns 2 samples in S5. | The map from zero-groups to residuals is linear; its solution set is an affine space (particular + null space); rank deficiency ⟹ bracket; non-injectivity of the residual map ⟹ attribution is not identifiable from the residual alone. | Prototype-verified (exact rationals; S1/S2/S7/S8 exact, S3/S4/S4b/S6b brackets, forced point misses by 400). |
| **N4** | State taxonomy `DETERMINED` / `BRACKET` / `INCONSISTENT` / `UNCONSTRAINED`; structural bracket width ~4.0 invariant to N (20→320) while the identified sum's 1σ falls ~16×; min-norm baseline reports zero variance in null directions; E4 two truths bit-identical `dx`; `koppa` not observable under increments (`ZERO_SHARED`) but estimable with levels. | The admissible set is affine (`Ax = b`); its dimension is `n − rank`; bracket width tracks the null-space extent; the min-norm solution is the row-space projection, hence zero null component; two truths differing by a null vector give identical observations. Structural openness = nullity; noise-limited = standard-error shrinkage. | Prototype-verified (13/13, byte-identical re-run). |
| **N5** | Integrated K vs B1 (coarse) and B2 (careful value-only). C1 matches B2 when identifiable; C2/C3 bracket 9/9 while B2 fabricates 6/5; C6 outside-basis: K flags 9/9, B2 confident (max err 0.655); **C7 unmodeled actor in span: both fabricate** (K max err 1.000, B2 0.816, 6/9 coverage); C8 stale prior: K `INCONSISTENT`, B2 point. | Identifiability = whether the unmodeled signature lies in the column space of the modeled design. If in-span, the residual projector vanishes and the data are literally identical for different truths; if outside-span, a residual appears and can be flagged. | Prototype-verified (C1–C8). This is the precise edge of the "not for in-span unmodeled actors" limit. |

**The shared mathematical core of N1–N5.** A linear design map `A` (actors/groups/regressors),
an observation vector, and a residual projector. The four states are the four cases of
`rank(A)`, `rank([A|b])`, and the null space: determined (full column rank), bracket (rank
deficient but consistent), inconsistent (rank([A|b]) > rank(A)), unconstrained (zero rows). The
anchoring/stigma contribution is *which object is reported* (the affine set and its dimension,
not a chosen point) and *what triggers recomputation* (a fingerprint with kind+taint). The
retention claim is exactly the E2 schema below: the collapsed quotient cannot separate what the
retained datum separates.

**Where these edges land for formalization.** Each is a statement about a finite linear map and a
finite state type. The general rank/nullity theorems are Mathlib-sized; the concrete instances
(N4's 3-actor identical-profile case, N5's C6/C7 designs, N3's 3-group cases) are amenable to
`decide`/`native_decide` on explicit matrices in core Lean, with the general theorem left as a
prototype/mathematical result. That split — concrete reflection vs general theorem — is the cheap
scope for E8/E12.

---

## 5. Robotics thread: R1–R3, S1–S3, T1–T2 (no Lean artifacts in this repo)

Everything here is **prototype-verified** (scripts exit 0, deterministic 8-key JSON, re-run clean)
or **spec/prose**. There is not a single `.lean` file in `robotics-transform-nonclosure/`.

| Seat | Domain | Object | Status |
|---|---|---|---|
| **R1** | perception/state | 256-sample signal, 8×32 scopes, Fourier/STFT-style blocks + per-scope stigma (kind+taint, per-sub-scope validation). Zero-fill baseline fabricates (40/256, band energy 15.72% low); partial retains and re-resolves (0 fabricated). Boundary scope non-unique (two completions fit 1.3e-15, differ 2.28 gap / 75.9 band energy). Value-only fingerprint collides placeholder-vs-measured zeros → naive says `closed`; S7 root-only misses an injected stale coefficient. | Prototype-verified. Close-to-variant (Fourier/STFT + stigma policy). |
| **R2** | planning/control | 17 scopes (8 truncated-Fourier primitives + 8 joint-limit scopes + fold); resume on own-fingerprint, only fully-closed blocks, boundaries never block, ⊥ open. Zero-fill FFT recon err 0.4666 and misclassifies a closed block as bot (4.2302); correct fit-on-valid 0.00461 (~101× below). Falsifiers: `value_only`/`root_only` mint 0/17 and report the binding limit as `fully_closed`. | Prototype-verified. Close-to-variant; cheap model (independent blocks, no cross-block continuity/collision constraints, no solver/re-planning policy). |
| **R3** | SLAM/mapping | 6 submaps × 9-bin Fourier descriptor, 5 odometry edges + 5 loop closures, 17 scopes. Cold: 17/0 minted, nullity 8, no map; baseline `fully_closed` 0.160 m mean but 0.420 m in unobserved bins, 3 bins + 2 closure corrections fabricated. Contradiction → `bot`, baseline 1.786 m max (5.18 m). Every stigma scenario equals full recompute exactly (0 kind mismatches, 0.0 value diff). Class error, not map error, is the reliable signal. | Prototype-verified. Close-to-variant; `W_LC=100` covariance stand-in, `LC_TOL=2.5 m` prototype tolerance, simulation only. |
| **S1** | set resolution | Set model + closure resolution operator on `P(X)`; bearing lines, range circles, boxes, line∩box, line∩circle, 3D affine particular+nullspace. Occluded target: line → segment → bracket {(2,2),(4,4)} → singleton → ∅; `Res({(3,3)})` returns the whole segment. 6/6 analytic-vs-grid; 5/5 narrowing subset; 14/16 order-embedding/meet preservation (2 Box×Range pairs skipped — circular arc outside the algebra). | Prototype-verified. The operator is described as extensive/monotone/idempotent with fixed points = resolved sets; the **Galois-connection** formulation is listed as a possible formalism, not built. |
| **S2** | validation/edges | 61×61 grid (`|X| = 3721`); 146/146 monotonicity across 60 random sequences; fast path == brute force on all 146 steps; rough-set L/U; minimal-conflict search; disjunction (union); tolerance as part of the observation (sizes 1/5/13/29/49 for tol 0.01→0.20). Challenger findings: the real invariant is **set inclusion**, not a cost monotonicity (min-E can rise while size falls); **the set is not injective** (`[O]` vs `[O,tautology]` share a set, so cause is not identifiable from `S`); disconnected brackets defeat a single box (64 vs bbox 351); occlusion needs existential projection (hidden-y strip 1281 vs fix-y=0 21). | Prototype-verified. |
| **S3** | set-frame extension | Box×Range circular segment/arc with exact endpoints `(p+q√d)/r` (133/133, 43/43, 625/625, 25/25, 0/0, 4/4; 16/16 lattice, 0 skipped); minimal cores/minimum deletions (four cores [O2,O6],[O3,O6],[O4,O6],[O5,O6], unique minimum deletion {O6}; Helly size-3 case where every pair is consistent); existential projection (163→21 free-z, 134 vs 17 plane-determined-z); disjunction (64 = 32+32 vs bbox 351). | Prototype-verified (27/27). Limits: grid-relative determination, exact-rational-only, exponential core enumeration, axis-aligned 3D planes. |
| **T1** | Stigmal Closure Transform (SCT) | Codomain = closure record (scopes tagged closed/boundary/open, nullity/⊥, kind+taint fingerprint, receipt); forward = least-fixpoint closure + exact Fraction Gaussian elimination; inverse exact on closed scopes, consistent set/nullity elsewhere. Numeric core is linear in joint data `(x,f)` (exact additivity, exact joint homogeneity) and affine in `x` alone when `f ≠ 0`. Complete circulant data → identity and exactly the FFT circulant solve (<1e-9); gapped data → exact dense solve (FFT zero-fill 0.2787). | Prototype-verified. **T2 verdict: close-to-variant-with-this-minimal-delta**, not `reduces-to-Fourier`. Defects: P2 nullity underreport for one-sided chains (1 vs global 16/40), P3 inconsistency not detected (harmonic `(0,0,1,0,0)` reported all closed), M2/M3 fixes untested by the exit-0 gate. |
| **T2** | challenge | P1 linearity/affine structure measured; P4 rule dependence as a partition test (1/23/0, 24/0/0, 1/0/23); P5 complete SCT == FFT solve, gapped SCT == dense solve; P6 mutation harness (M1/M4/M5 caught, M2/M3 not); P7 CLSCT: affine constraint families (particular + nullspace basis) + monotone closure; 16 basis vectors where T1 reports 1, shrink 16→15 with one observation, infimum energy 0 → `x₂₀²` (non-decreasing under added information); laws idempotence/commutativity/extensivity/monotonicity hold in the prototype. | Prototype-verified. CLSCT is a demonstration, not a full implementation (causal-tail family computed by eliminating `f` analytically for that rule). |
| **T1/T2 synthesis** | transform question | SCT = rule-parameterized linear solve + determinacy partition/affine family/provenance record. Its numeric core is linear; its novelty is the codomain/record, not a kernel. Complete-data limit is exactly the FFT solve; partial/boundary/non-terminating data do not reduce. CLSCT (affine family + monotone closure) is the path to a genuinely new style, with a partial-Plancherel theorem (infimum energy non-decreasing under added information). | Prototype-verified verdict; the algebra is only demonstrated on a small family. |

**Internal mechanisms worth naming.**

* **Set resolution** is an antitone map `S : P(O) → P(X)` (more observations → smaller set), hence
  a Galois connection with adjoints; narrowing is meet-preservation; fixed points are the resolved
  sets; minimal cores/minimum deletions are two different combinatorial optimizations (core =
  smallest inconsistent subset, repair = minimum drop, and they differ). Existential projection is
  quantification out a hidden coordinate; disjunction is union; tolerance is part of the observation.
  The **set is not injective** in the observation, so attribution/cause is a separate question.
* **SCT** is a linear solve whose output is serialized as kinds/values/nullity/fingerprints/receipts.
  The complete-circulant limit is the FFT *solve* (a diagonalization), not a Fourier analysis;
  "identity not a spectrum" distinguishes the forward from an analysis, not from a Fourier-based solve.
* **CLSCT** replaces the scalar payload with an affine family `x = particular + Σ t_k basis_k` and
  makes the forward a monotone closure operator on the lattice of such families. The partial
  Plancherel is then nearly immediate: if the family shrinks under added information, the infimum
  over a subset is ≥ the infimum over the superset. The content is that the family *does* shrink
  (closure laws), not the inequality itself.
* **Stigma** is a per-scope keyed record; the load-bearing rule is that the key includes kind+taint
  and is validated per sub-scope. A value-only key is a job-keyed cache in disguise (forced 0 ==
  computed 0 → stale resume); a root-only key can pass while serving stale sub-scope progress.

---

## 6. Consolidated formalization gaps (named)

1. **The 5-field anchor is not a Lean type.** `Anchor = (q,r,koppa)`, `Cfg` separate; no embedding,
   no `0dx` constant, no `Nat`↔`Int` division bridge. *(E1, E10)*
2. **koppa has no origin type.** Lean `koppa : Int` is coarse; the spec says operational. *(E1)*
3. **A9 is prose only.** No transition type, no step function, no witness, no material-cause
   predicate, no 12-cardinality statement. *(E4)*
4. **A7 is prose + executable, not a Lean function.** No `reresolve`, no delta cocycle, no epoch
   theorem. *(E5)*
5. **A8 is reflexivity.** Determinism as independence from provenance/receipt is unstated;
   `a8_determinism` is `close c t = close c t`. *(E6)*
6. **A8's five structural rules are prose**, with "RESTRICTED" semantics unspecified. *(E4/E6 scope)*
7. **RTP is markdown proof artifacts.** No encoding, verifier, reduction theorem, or
   certificate-as-trajectory statement. *(E7)*
8. **The discrete/continuous anchor translation is not developed.** Different carriers; different koppa
   for the same "1/0" (dividend `n` vs numerator `b'a−ba'`). *(E3)*
9. **The projective/quotient structure is implicit.** `FracEq` is defined and `fracEq_smul` is proved,
   but `FracEq` is not shown to be an equivalence on the nonzero-denominator subset and `compose`
   is not proved well-defined on classes. The anchor is not formalized as a blow-up with `koppa` as a
   fiber coordinate. *(E10)*
10. **Stigma has no place in the calculus** and no soundness theorem for reuse; durable stigma and
    receipt-as-capability are unimplemented. *(E11)*
11. **Continuous/higher-order zeros are out of scope** for the integer anchor. *(E3b)*
12. **Prototype math is not kernel-checked:** rank/nullity, set-inclusion, closure laws, SCT/CLSCT
    laws, and the N1–N5 statistical claims are script-verified. Concrete instances can be reflected
    in Lean; the general theorems need Mathlib or bespoke development. *(E8, E9, E12)*

---

## 7. Proposed experiments

Each: **question / builds on / new result-mechanism / cheap scope / baseline / falsifiable
benchmark / dead-end conditions.** "Verified seed" means I compiled or ran it in scratch for this memo.

### E1 — koppa as an origin-indexed typed datum
* **Question.** What is the type of koppa, and can the three origins (division remainder, quotient-rule
  numerator, differential coefficient) be one type with a provenance tag rather than three informal
  notions?
* **Builds on.** `AnchoredState.lean` (`koppa : Int`), `ZeroRemainder.lean` (Nat remainder),
  `Basic.lean` (`qnum`), MATH.md §2.3/§7.1.
* **New result/mechanism.** `inductive KoppaKind | remainder | numerator | differential | provenance`
  plus `structure koppa (k : KoppaKind) (value : Int)`; a `koppa` carries origin and value, and
  `koppa_distinguished` lifts to `(kind, value)`: two Koppas with the same value but different origin
  are distinct. Add agreement theorems only where two origins are both defined (e.g. the `1/t`
  numerator at a simple zero vs the division remainder of a chosen linearization), and state the
  agreement as a *conditional* theorem with the side condition made explicit — do not assert an
  identity across unrelated origins.
* **Cheap scope.** ~100–150 lines core Lean; reuse `koppa_distinguished` (axiom-free). A coarse
  version (`koppa` with a kind tag, value `Int`) is the first milestone; a dependent version indexed
  by origin is the second. **Verified seed:** the existing `koppa_distinguished`/`nonzero_koppa_is_not_collapsed`
  compile and are axiom-free, so the extension point is real.
* **Baseline.** Current `koppa : Int` (Lean) and the spec's operational koppa (prose). Correct baseline: the
  Int version must be a coercion of the typed one, and every Int-level theorem must lift unchanged.
* **Falsifiable benchmark.** A table of ≥10 koppa-origin cases drawn from W1–W4 (1/0, 2/0, 0/0, `1/t`
  at 0 and at d, quotient numerator at a shift), each typed, with the Int projection recovering the
  original value. If the typed model cannot express a case the spec requires (higher-order zero,
  series coefficient, provenance-bearing koppa), the type is too coarse; if the algebra forces two
  distinct (kind, value) pairs to be equal, the type is ill-posed.
* **Dead-end conditions.** If no single value carrier works for all origins (differential needs a
  series, remainder a Nat/Int, numerator an Int), koppa must be a *dependent* type indexed by origin and
  the cheap version becomes three structures with a common interface. If the A5 retention law cannot
  be stated per origin without a side condition for each, the interface is too weak and the milestone
  should be split by origin rather than unified.

### E2 — Retention theorem schema (collapse non-injectivity vs anchor separation)
* **Question.** What is the general theorem behind "the anchor carries what the collapse discards"?
  Is it exactly non-injectivity of a projection?
* **Builds on.** `ZeroRemainder.anchor_zero_injective`, `AnchoredState.one_over_zero_dx_injective`,
  `koppa_distinguished`; the verified seed in `Proposals2.lean`.
* **New result/mechanism.** A parametrized schema: given a collapse `c : A → B` and a retained
  coordinate `π : A → D`, if `c` is constant on a family `F` where `π` separates `F`, then for every
  `f : B → X`, `f ∘ c` is constant on `F`; hence no function of the collapsed value can recover the
  family, and any claimed recovery `g : B → A` with `g ∘ c = id` fails. This turns a measurement
  ("anchored reconstruction is exact") into a theorem about information.
* **Cheap scope.** **Verified seed (core Lean, no Mathlib, no sorry):**
  `collapsed_constant`, `collapsed_not_separating` (no axioms), `retained_separates` (`propext`),
  plus `qnum_eq'` (`omega`) and `qnum_homo_ad` (explicit rewrites). Generalize the schema to any
  `Anchor` type and any collapse; the generalization is ~40 lines and is the actual deliverable.
* **Baseline.** The collapsed representation (quotient only) and the naive float scalar (`1/0` and
  `2/0` both `0`). These are correct baselines, not strawmen: they are what a collapse-based
  implementation must do.
* **Falsifiable benchmark.** Any downstream algorithm that claims to compute the retained remainder
  from the collapsed quotient alone. The schema refutes it on the `(1,0)`/`(2,0)` pair; the benchmark
  is a re-run of that algorithm on the pair, which must fail. Second benchmark: a claimed
  "recovery from q alone" that reports the remainder for 1/0 and 2/0 — it must be caught as
  non-computing, not as numerically wrong.
* **Dead-end conditions.** If the collapse is injective on the family in question, the theorem is
  vacuous and retention reduces to a definition; the schema is only useful where collapse is
  provably non-injective. Then the real deliverable becomes a **collapse-injectivity atlas**: for
  each candidate collapse (quotient, rounded scalar, value-only key, hash digest), state exactly
  which families it separates. If that atlas is empty (no non-injective collapses matter), the
  retention thesis loses its empirical base and the schema should not be built out.

### E3 — Discrete↔continuous anchor translation (the named gap)
* **Question.** What law relates the discrete division anchor `(q, r)` at `b = 0` and the continuous
  quotient-rule anchor `(a², N)` at `a = 0`, given that both collapse the quotient to 0 but retain
  different koppa (`n` vs `b'a − ba'`)?
* **Builds on.** `ZeroRemainder.anchor`/`anchor_zero`, `Basic.quotientState`/`inv_t_derivative_anchor`,
  MATH.md §6.3/§7.4, W1 vs W2.
* **New result/mechanism.** Two pieces. (i) **Homogeneity/scaling laws**: the quotient numerator is
  degree 1 in `(a, da)` with `(b, db)` fixed (verified: `qnum_homo_ad`), degree 2 if both pairs
  scale; the Nat remainder at zero is degree 1 in the dividend. So both koppa's are "degree 1 in the
  retained numerator, degree 0 in the denominator" — a shared homogeneity law that survives the
  representation change. (ii) **A common carrier**: a truncated formal power series or a
  `Linearized` pair (constant term, first coefficient), in which both anchors are order-0 truncations
  of one object, plus a translation lemma on the linearization (a, b, da, db) →
  (constant term, linear coefficient).
* **Cheap scope.** The scaling lemmas are ~20–40 lines core Lean (verified seed: `qnum_homo_ad`
  compiles; the all-scaled version needs one more `rw` chain). The `Linearized` carrier can be a
  custom structure with `rfl` definitions; no Mathlib. Higher-order zeros are a separate milestone
  (E3b), not part of the cheap scope.
* **Baseline.** The two anchors as separately defined (no translation), and the naive conflation
  "1/0dx = (0,1) = (0,−1)" — which merges two different koppa values and is the error the translation
  must prevent.
* **Falsifiable benchmark.** A family of functions (`1/t`, `t/(t+1)`, `sin t / t` at 0, a simple
  zero with a scale factor, and a double zero) where both anchors are computable; the translation
  lemma must hold on every simple-zero case. A double zero where the quotient numerator is 0 but
  the remainder is nonzero is a genuine boundary of the theorem — report it as a boundary, not a
  counterexample to smooth over.
* **Dead-end conditions.** If no common carrier exists without adding Laurent/pole structure, the
  translation is local to simple zeros; the honest deliverable is a simple-zero theorem plus a
  separate higher-order treatment. If the homogeneity law fails for a legitimate representation (e.g.
  a non-linear coordinate change), the "shared law" claim is false and the translation must be
  representation-specific. Dead-end for the higher-order case is a separate project, not a reason to
  stop the simple-zero result.

### E4 — A9 as an inductive 12-transition type with a total step function
* **Question.** Can the 12 off-diagonal public-state transitions be enumerated as a type with a
  total, deterministic step, and can the A9-1..A9-14 laws be theorems about that step?
* **Builds on.** `set-calculus/.../RESOLUTION_TRANSITION_SEMANTICS.md` (A9), MATH.md §2.4/A7,
  `AnchoredState.Cfg` (closure layer).
* **New result/mechanism.** `inductive Transition | …` with 12 constructors; `step : PublicState →
  Cause → Option (PublicState × Witness)`; `Fintype.card Transition = 12` by `decide`; theorems:
  every legal material cause yields exactly one transition, non-material yields none, terminal
  equivalence holds, and reopening retains the superseded receipt in `π`. The state type must carry
  `π`, `e`, epoch, and a residual for protected-residual conservation — that is the real work, not
  the enumeration.
* **Cheap scope.** ~200–350 lines core Lean. The 12-constructor enumeration, cardinality, and
  determinacy are `decide`/`rfl`; the laws need the state definition and the material-cause
  predicate. A discrete/receipt-only model first, with the continuous/public-state layer named but
  not encoded.
* **Baseline.** The prose A9 table and the executable mini-model (`worked_examples.py` closure laws
  8/8). The prose is the correct baseline; a strawman would be a simplified transition set.
* **Falsifiable benchmark.** A property test over a finite sample of states/causes: `step` agrees
  with the prose table; missing or extra edges change the cardinality; two constructors that behave
  identically on all states indicate over-merging and should be unified or the state refined.
  Any prose transition not represented is a missing edge; any represented transition with no prose
  row is an extra edge.
* **Dead-end conditions.** If `PublicState` needs infinite structure (continuous epochs, real
  residuals), the finite inductive covers only the discrete A9 model — scope explicitly to the
  discrete/receipt layer and label the rest. If the 12 transitions turn out to be generated by a
  smaller grammar, the enumeration is redundant and the grammar is the better object; that is a
  result, not a failure, and should redirect E4.

### E5 — A7 recomputation as a Lean function + delta cocycle
* **Question.** Can "recompute from anchor + Δ" be a total Lean function, and can the theorem that
  anchor + Δ determines the new pair (F6b) — and, more, that deltas compose — be proved?
* **Builds on.** `Basic.qnum`/`qnum_eq`, `worked_examples.py` F3a (3000 exact cases) and F6b,
  MATH.md W3b, A7.
* **New result/mechanism.** Define `reresolve (a b da db) : Pair := (a+da, b+db)` and prove the
  **cocycle/composition law**: applying Δ then Δ′ equals applying the summed Δ to the original pair
  (`reresolve (reresolve p da db) da' db' = reresolve p (da+da') (db+db')`). This is the formal
  content of "recomputation is a dynamics change, not a re-derivation": deltas compose, so the
  retained anchor plus the total delta determines the new pair, and the order of composition does
  not matter. Pair with the quotient-rule equality `qnum_eq` and the finite-change formula for the
  value change.
* **Cheap scope.** ~40–80 lines core Lean. The cocycle is definitional after `reresolve` is a
  plain function; the *value* version needs nonzero side conditions and `fracEq_smul`. Milestone 1:
  pair-level cocycle (no provenance). Milestone 2: lift to `Anchor`/`ProjPair` with zero tags —
  the provenance interaction is the hard part.
* **Baseline.** The 3000-case randomized exact test (F3a) and naive replay from scratch. Both are
  correct; the differential is determinism/commitment (order-independence, auditability), not accuracy.
* **Falsifiable benchmark.** Any order dependence (Δ then Δ′ ≠ Δ′ then Δ) or a pair not determined
  by anchor + Δ; the cocycle failing on a concrete `(a,b,da,db,da',db')` is the falsifier. A second
  benchmark: a recomputation that returns a different pair for the same anchor + total Δ when the
  deltas are applied in a different order.
* **Dead-end conditions.** If the dynamics carry state beyond the pair (zero tags, provenance), the
  pure-pair cocycle is only the no-provenance fragment; then the theorem must be lifted and the
  dead-end is the zero-tag/Provenance interaction under recomputation — a separate, harder lemma.
  If the cocycle holds only for commutative deltas, the dynamics are not a group action and the
  "recomputation as dynamics change" framing needs weakening.

### E6 — Substantive A8: resolution independent of provenance/receipt
* **Question.** What does A8 actually say, and can it be stated as: re-resolution depends only on
  `(R, koppa, τ, cause)` and not on `π` or `e`?
* **Builds on.** `AnchoredState.a8_determinism` (currently `close c t = close c t`), spec A8, the C
  engine's monotone SHA-π, and the rebuild-from-π prototype (0 mismatches/1994 steps).
* **New result/mechanism.** Split A8 into (i) **determinism** — the spec is a function, trivial in
  Lean — and (ii) **provenance independence** — `resolve` factors through the quotient by `(π, e)`,
  i.e. `resolve (a with π′) c = resolve a c` for any `π′` with the same `R, koppa, τ`. The substantive
  theorem is (ii). A third, genuinely useful statement is **audit sufficiency**: the original state
  can be rebuilt from `π` alone (this is what makes the receipt/provenance pair more than a cache).
* **Cheap scope.** Define `resolve` on `Anchor` (q, r, koppa) with a signature that omits `π`/`e`;
  independence is then `rfl`-shaped, which is why the type must actually carry `π`/`e` for the
  theorem to mean anything. Realistic scope: a small `Anchor` with `π` as a list and `e` as an
  option, plus a `resolve` that reads only `R, koppa, τ`; prove the independence by the definition not
  mentioning them (a proof-irrelevance/congruence lemma), and prove rebuild-from-`π` on a finite
  history by induction.
* **Baseline.** The current rfl-level `a8_determinism` and the C engine's deterministic replay
  (0 mismatches/300 updates). The correct baseline is the *spec's* independence claim, not the
  tautology.
* **Falsifiable benchmark.** A differential test between two configs differing only in `π`/`e` but
  with the same `(R, koppa, τ, cause)`: if the spec allows different results, A8 is violated; the
  benchmark is that pair. If no such scenario exists in the model, A8 is definitional and the
  theorem is trivial — the honest finding is that A8 needs a semantic model with hidden state (an
  interpreter with a cache) to be non-trivial.
* **Dead-end conditions.** If A8 is intended as "the spec is a function", formalizing it adds
  nothing; then the useful theorem is audit sufficiency (rebuild from `π`), and E6 should be
  renamed accordingly. If rebuild-from-`π` requires more than `π` (e.g. the receipt is a capability
  not a record), the audit-sufficiency claim fails and the receipt/capability question (E11) must
  precede it.

### E7 — RTP as an anchor trajectory, with verifier soundness and the reduction
* **Question.** Can the RTP certificate `(π, Δ, Ω)` be literally an anchor trajectory, and can the
  `3SAT ≤p RTP_SAT` reduction be a Lean theorem about `RTP-ENC-v1`?
* **Builds on.** `RTP_*.md` proof artifacts (RTP-ENC-v1, `|C| ≤ 8N²` (stronger `5N²+2N+1`),
  verifier `O(N⁵)`, verification `O(N⁵)`, `3SAT ≤p` via the seven-schema `R_SAT`, PO-1..PO-12),
  MATH.md §5 and §7.6.
* **New result/mechanism.** Formalize `RTPInstance`, `Certificate`, `verify : Certificate → Bool`;
  prove **soundness** (`verify c = true → exists assignment, …`) and the reduction's correctness
  (formula satisfiable ⟺ encoded RTP instance has a certificate). For the trajectory encoding:
  nodes = anchors/epochs, edges = re-resolution transitions, Klein = zero boundary, target =
  reconciled state; prove the certificate is a path in that transition system and that the
  `O(N²)`/`O(N⁵)` bounds transfer as a step-count model (a separate, explicit cost model, not a
  hidden assumption).
* **Cheap scope.** The verifier + soundness on a small bounded instance is the first milestone
  (core Lean, concrete finite graphs); the full `3SAT` seven-schema reduction is the second and is
  the expensive part. The `O(N⁵)` statement is best done as a parametric step-count lemma, not a
  runtime claim.
* **Baseline.** The existing markdown proof artifacts (PO-1..PO-12 reported PASS) as the specification
  of the reduction; a brute-force SAT/verification oracle as the computational baseline.
* **Falsifiable benchmark.** A certificate the verifier accepts but no assignment satisfies (soundness
  failure), or a satisfiable formula whose encoded instance has no accepted certificate (completeness
  failure), on a generated suite; plus a trajectory whose edges are not valid re-resolution steps
  (encoding failure).
* **Dead-end conditions.** If the RTP instance cannot be mapped to anchors without losing the
  reconciliation semantics (e.g. rules that are not re-resolution steps), the trajectory encoding is
  partial and should be scoped to the subset of rules that are transitions. If the `O(N²)`/`O(N⁵)`
  bounds do not survive the translation (certificate size grows), the complexity claim needs a new
  bound and the "cleanest formal link" framing (MATH.md §7.6) should be revised. Dead-end here is a
  scope result, not a reason to abandon the RTP artifacts.

### E8 — Set-resolution frame as a Galois connection / closure operator
* **Question.** Is the resolution operator exactly an antitone map with a Galois connection, and are
  the four states the four cases of the adjunction's unit/counit and fixed points?
* **Builds on.** S1/S2/S3 (`Res` extensive/monotone/idempotent, fixed points = resolved sets,
  146/146 monotonicity, set inclusion, brute-force agreement); SETRESOLUTION_PANEL.md.
* **New result/mechanism.** Define `S : P(O) → P(X)` antitone (more observations → smaller set),
  prove the adjunction with its adjoints, and derive: narrowing = meet-preservation; fixed points
  form a complete lattice; the four states are the cases of `S(O) = X`, `S(O) = ∅`, `S(O)` a proper
  nonempty set, and a singleton. Then formalize minimal cores/minimum deletions as two optimization
  problems and prove they differ (core ⊆ repair, not equal) on the 6-observation case by reflection.
* **Cheap scope.** Concrete finite `X` (a grid or a small explicit set) and finite observations;
  `Res` as a computable function; monotonicity/idempotence/contractivity by `decide`/induction on a
  finite lattice. General theorems (arbitrary `X`, arbitrary observations) are the second milestone.
  Core Lean has no Mathlib order/complete-lattice machinery, so the finite version is the honest cheap
  scope; the general version needs Mathlib or a custom lattice definition.
* **Baseline.** S1/S2's brute-force grid enumeration and the reported 146/146 monotonicity; the
  point-estimate baseline (midpoint) that is inconsistent with the bracket. Correct baseline: the
  brute-force consistent set, not a heuristic.
* **Falsifiable benchmark.** Any monotonicity violation, any idempotence failure, any fixed point
  that is not a resolved set, or a candidate whose residual exceeds tolerance — the same falsifiers
  S2 already names. Additional: an adjunction check (unit/counit inequalities) on sampled sets.
* **Dead-end conditions.** If `Res` is not a closure/interior operator but only a meet-preserving
  map, the "closure operator" framing should be replaced by the adjunction framing — that is a
  clarification, not a failure. If the finite case does not generalize (e.g. non-discrete `X`), the
  general theorem needs analysis/topology and is a separate project; the finite result still stands.

### E9 — CLSCT: affine constraint families + monotone closure, and partial Plancherel
* **Question.** Does replacing the scalar `kind + nullity` payload with an affine family
  (`particular + Σ t_k basis_k`) and a monotone closure operator give a genuine algebra and a
  theorem partial Plancherel, and does SCT equal the FFT solve in the complete circulant limit?
* **Builds on.** T1 `T1_sct.py`, T2 `T2_challenge.py`/P7 (16 basis vectors, 16→15 shrink, infimum
  0 → `x₂₀²`, laws hold in the prototype), ROBOTICS panel T1/T2 sections.
* **New result/mechanism.** (i) A closure operator on the lattice of affine families: extensive,
  idempotent, monotone, with information addition commutative and shrinking the family. (ii)
  **Partial Plancherel**: under added information the family shrinks, so the infimum energy is
  non-decreasing — the inequality is immediate from the shrinking family; the content is the closure
  laws that guarantee shrinking. (iii) The **complete-circulant limit**: SCT's fixed point equals the
  FFT diagonalization solve. This last one is a real linear-algebra theorem (circulant diagonalization
  by the DFT) and is the expensive part.
* **Cheap scope.** (i)+(ii) on a small finite-dimensional model over `Q` (explicit 3–16 dimensional
  families, `Fraction` arithmetic in Lean or Python): closure laws by reflection/decide; the infimum
  monotonicity by the subset argument. (iii) is the high-cost milestone: it needs DFT/circulant
  machinery (Mathlib) or a bespoke circulant-matrix proof; do not put it in the cheap scope.
  **Verified seed:** P7's prototype numbers (16 vs 1, 16→15, 0 → `x₂₀²`) are the prototype-verified
  starting point; the Lean version is not yet written.
* **Baseline.** T1's scalar-payload SCT and the FFT/zero-fill baseline. Correct baseline: the exact
  dense solve (T2 shows gapped SCT equals it), not FFT zero-fill, which is biased.
* **Falsifiable benchmark.** Any closure-law failure (idempotence/commutativity/extensivity/
  monotonicity), any family that grows under added information, any infimum that decreases under
  added information, or a complete-circulant case where SCT ≠ FFT solve beyond tolerance. The P7
  shrink 16→15 and the 0 → `x₂₀²` infimum are the concrete positive benchmarks.
* **Dead-end conditions.** If the affine-family closure is not a closure operator (e.g. information
  addition is not commutative or the family does not shrink), the "genuinely new style" claim fails
  and SCT stays close-to-variant. If the complete-circulant equality does not hold (different
  normalization/boundary conditions), the limit claim must be restated; the partial-data result is
  independent of it. If the full implementation is needed for arbitrary rules/stencils, the P7
  demonstration is not CLSCT and the milestone should be "P7 generalization" first.

### E10 — Projective-line / blow-up structure of the pair and the anchor
* **Question.** Is the deferred pair a presentation of `ℙ¹` (quotient by scaling) with boundary
  points, and is the anchor a blow-up at `0`/`∞` in which `koppa` is the exceptional-fiber coordinate?
* **Builds on.** `Basic.lean` (`Pair`, `FracEq`, `fracEq_smul`, `compose_assoc`, `compose_identity`,
  `inv_t_derivative_anchor`), `ZeroRemainder.lean` (`anchor_zero_injective`), MATH.md §2.1–2.3.
* **New result/mechanism.** Define `FracEq x y := x.1*y.2 = y.1*x.2`; prove it is an equivalence
  relation **on the subset with nonzero denominators** (the side condition is essential: `0/0` is
  not equivalent to anything under the ratio reading), and prove `compose` is well-defined on
  classes (if `x ~ x′` and `y ~ y′` then `x∘y ~ x′∘y′`). Then the anchor at zero is the fiber over
  the boundary point, with `koppa` as the extra coordinate — a blow-up, not a quotient. This is the
  structural reading of "retention": the quotient forgets the representative, the blow-up keeps it.
* **Cheap scope.** ~150–300 lines core Lean; the equivalence needs cancellation on integers
  (core has the needed `Int` lemmas but no `field_simp`/`ring`), and well-definedness of `compose`
  is cross-multiplication algebra. The blow-up/coordinate reading is a definitional layer plus the
  injectivity theorems already proved. **Verified seed:** `fracEq_smul` and `anchor_zero_injective`
  compile and are the two halves of the argument (scaling invariance; injectivity at zero).
* **Baseline.** The pair-as-ratio reading (`FracEq` without the equivalence/well-definedness proof)
  and the naive "the pair is just `(a,b)`" reading. Correct baseline: the presentation-level algebra
  already proved.
* **Falsifiable benchmark.** A pair with zero denominator that is asserted equivalent to a nonzero
  denominator (should be rejected by the side condition), or a composition that crosses equivalence
  classes and changes the class (well-definedness failure). Concrete: `(0,1) ~ (0,2)` under the
  naive cross-multiplication (`0*2 = 0*1`) — the side condition must exclude it, and the anchor
  injectivity theorem is exactly what distinguishes them.
* **Dead-end conditions.** If the equivalence fails on the intended domain (e.g. zero divisors in
  the coefficient ring), the projective reading needs a domain without zero divisors or a
  localization, and the cheap scope should move to `ℚ`/`ℤ` nonzero denominators explicitly. If the
  blow-up does not add structure beyond `(q,r,koppa)`, the framing is a metaphor, not a result, and the
  formal object should be the flat `Anchor` with the koppa field — which is already Lean-proven.

### E11 — Stigma as a first-class calculus field, with a reuse-soundness theorem and a stigma lattice
* **Question.** Does the stigma belong in the anchor state (a field), and can the resume rule be
  proved sound: matching fingerprint + fully closed ⇒ reuse preserves the composite value; and is
  "more closed" a partial order with the resume rule monotone?
* **Builds on.** `AnchoredState.Cfg` (`receipt`, `receipt_epoch`, `prov`, `horizon`), the stigma
  model in NONCLOSURE_STIGMA_PANEL.md and the robotics panel, A's rebuild-from-π, C's engine.
* **New result/mechanism.** (i) A `Stigma` structure `{kind, value-or-bracket, receipt, epoch,
  fingerprint with kind+taint}` as a field of the anchor/scope, with a guard type that makes a
  `fully_closed` stamp on a boundary unrepresentable (not merely rejected at runtime). (ii) A
  **reuse-soundness** theorem: if a scope's fingerprint matches and it is fully closed, substituting
  the reused value into the composite yields the same composite as recomputing (a simulation/refinement
  lemma, proved by substitution given the fingerprint's meaning). (iii) A **stigma lattice**: scopes
  ordered by informational content (open < boundary < closed, ⊥ as a distinct open), with meet =
  most conservative (stay open) and join = most closed; the resume rule is monotone in this order.
* **Cheap scope.** A small `Scope`/`Stigma`/`Composite` model in core Lean (~150–300 lines); the guard
  type is inductive; the reuse lemma is substitution once the fingerprint invariant is an explicit
  hypothesis; the lattice is a finite/flat order with `decide`. Durable stigma (persistence/replay)
  is a separate milestone and is not in the cheap scope.
* **Baseline.** The prototype sidecar stigma and the value-only/root-only baselines that fail
  (F: 14/20 vs 20/20; R2/R3 falsifiers). Correct baseline: the careful full-recompute and the
  value-only key, both of which the rule must beat or match on the right cases.
* **Falsifiable benchmark.** A scope with a matching fingerprint but a changed *input* not reflected
  in the key (must be caught), a boundary stamped fully closed (must be unrepresentable/rejected),
  a ⊥ scope resumed (must stay open), and a composite whose reused sub-scope value is stale but the
  key matches (must fail the fingerprint). Any stale reuse that the rule permits is the falsifier.
* **Dead-end conditions.** If the fingerprint cannot be defined per sub-scope without a global key
  (e.g. inputs are genuinely shared and mutable), the per-sub-scope rule weakens and the soundness
  theorem needs a different invariant. If the stigma lattice collapses (boundary and closed
  incomparable in practice), the monotonicity statement should be restricted to the closed/open
  fragment. If receipt-as-capability is needed for soundness (a receipt is not just a record),
  E11 must precede the calculus placement and the cheap scope shrinks to the guard+lattice.

### E12 — The in-span / out-of-span identifiability theorem (N5 C6/C7 boundary)
* **Question.** Can the exact boundary of N5 be stated as a theorem: an unmodeled actor whose
  signature lies in the column space of the modeled design is invisible to every residual test, while
  one outside the span produces a detectable residual?
* **Builds on.** N5 C6/C7 (K flags 9/9 outside-span with B2 max err 0.655; both fabricate in-span:
  K 1.000, B2 0.816, 6/9 coverage), N4 E4 (two truths bit-identical `dx`), N3 cancellation.
* **New result/mechanism.** Let `A` be the modeled design, `w` the unmodeled signature, `θ` the
  modeled truth, `δ` the unmodeled truth. The observation difference is `A·0 + w·δ` (or the
  corresponding increment). If `w ∈ col(A)`, the difference lies in `col(A)` and can be absorbed by
  re-parameterizing `θ` — the truths are observationally equivalent, so no residual test can separate
  them. If `w ∉ col(A)`, the difference has a component outside `col(A)` and the residual is nonzero.
  Formalize: `w ∈ col(A) → ∃ θ′, observations(θ′,0) = observations(θ,δ)`; `w ∉ col(A) →
  residual ≠ 0` for a concrete instance. The second direction is concrete-instance (a rank/minors
  computation), the first is a linear-algebra existence argument.
* **Cheap scope.** **Verified prototype seed (10 lines of Python):** with `w = S` (in span), truths
  `(1,2)` and `(3,0)` give bit-identical increments; with `w` alternating (out of span), they differ
  by max 4. A concrete 3-actor/3-regressor matrix in core Lean can be reflected (`decide`/minors) for
  both directions; the general theorem is Mathlib-sized (column space, rank). Lean scope: the concrete
  equivalence and the concrete nonzero residual; prototype scope: the general statement and random
  trials.
* **Baseline.** N5's B2 (minimum-norm/careful value-only) and K; both are correct baselines on the
  identifiable cases. The theorem's baseline is the *residual test* itself: it must be zero in-span
  and nonzero out-of-span.
* **Falsifiable benchmark.** Any in-span pair with a nonzero residual (the test would falsely flag),
  any out-of-span pair with an exactly zero residual (it would miss), or a "detection" claim that
  fires on in-span data. The verified prototype gives the positive controls (in-span identical,
  out-of-span max diff 4).
* **Dead-end conditions.** If the modeled design is rank-deficient, "column space" and "identifiable
  combination" blur; the theorem must be phrased in terms of the row space / identifiable
  combinations, and the in-span condition becomes "the unmodeled signature lies in the span of the
  *identifiable* columns." If the data are noisy, exact equivalence becomes a tolerance statement
  (the bracket covers the truth), and the sharp theorem is the noiseless case; the noisy version is
  a separate statistical statement. This is a scope boundary, not a failure of the noiseless result.

---

## 8. Adjacent math directions: what the structures *are*

* **The pair is a presentation of `ℙ¹`, plus boundary points.** Composition and cross-multiplication
  equality (`fracEq_smul`) are the projective equivalence; the Lean proves the presentation algebra,
  not the quotient. The anchor at zero is the fiber over the boundary with `koppa` as the extra coordinate
  (a blow-up). See E10.
* **koppa behaves as a density/coefficient, not a scalar.** The quotient numerator is degree 1 in
  `(a, da)` with `(b, db)` fixed and degree 2 if both pairs scale (verified for the first);
  the Nat remainder at zero is degree 1 in the dividend. So koppa's scaling law is representation-aware,
  and any "koppa is just a number" reading loses the transformation law. See E3.
* **Non-closure has several formal neighbourhoods, and the choice is a modeling decision, not a theorem.**
  Partiality/domain theory (⊥, continuous domains — G), co-induction/productive streams (H, I),
  universal-algebra non-closure (ℕ not closed under sub/div — I), open/transition systems (I), and
  rejection of the closure operator itself. The memo does not privilege one; each gives different
  theorems (domain induction vs bisimulation/greatest fixpoint vs algebra homomorphisms).
* **Set resolution is order theory.** An antitone map `P(O) → P(X)` is a Galois connection; narrowing
  is meet-preservation; fixed points form a lattice; minimal cores/repairs are combinatorial
  optimizations; existential projection is quantifier elimination; disjunction is union. The set is
  not injective, so attribution is a separate question. See E8.
* **SCT/CLSCT is linear algebra plus a closure operator.** The numeric core is linear in `(x,f)` and
  affine in `x` alone; the partition/record is the codomain; the complete circulant limit is the FFT
  diagonalization; CLSCT's affine families + monotone closure give the partial Plancherel via
  infimum monotonicity under a shrinking family. See E9.
* **N1–N5 is rank/nullity plus estimation theory.** The four states are rank cases of a linear map;
  structural openness is nullity; noise-limited openness is standard-error scaling; in-span
  unmodeled actors are invisible by the residual projector. See E12.
* **RTP is a standard NP-completeness skeleton** (polynomial encoding, certificate, verifier,
  reduction) with a trajectory interpretation as a path in a transition system. The math content is
  the reduction and the verifier's soundness, not the anchor story. See E7.
* **A10/A9 are transition-system / algebra content.** A10 is a state machine with a receipt and an
  epoch; A9 is a labeled transition relation with material causes. The interesting theorems are
  determinacy, retention/supersession, epoch monotonicity, and the non-inversibility of CLOSE/REOPEN —
  all of which the Lean proves on the canonical path and none of which it proves universally.

---

## 9. Recommended sequence (capability-first)

1. **E2 (retention schema)** — verified seed, ~40 lines to generalize, and it converts the panel's
   central measurement into a theorem. It also produces the collapse-injectivity atlas, which is
   useful independent of koppa.
2. **E12 (in-span/out-of-span)** — verified prototype seed, concrete Lean reflection, and it states
   the exact limit of N5/N4 in a falsifiable form. Cheap, and it protects the claims from
   overreach.
3. **E1 (koppa type)** — the named spec gap with a clear extension point (`koppa_distinguished` is
   axiom-free); coarse first, dependent second.
4. **E3 (discrete/continuous translation)** — builds on E1's koppa and E2's schema; the homogeneity
   lemma is already verified. Simple zeros first; higher order separate.
5. **E5 (A7 + cocycle)** — small, and it turns the 3000-case executable check into a composition
   theorem; the provenance lift is the follow-on.
6. **E4 (A9 12-transition type)** — the largest formalization (state type + 12 edges + laws), best
   after A7's function exists so the transition and recomputation layers share a state.
7. **E6 (substantive A8)** — depends on E5/E4 for a state with `π`/`e`; the audit-sufficiency
   version can go earlier.
8. **E11 (stigma field + lattice + reuse soundness)** — depends on a state that carries `π`/`e` and
   on the receipt/capability question; the guard+lattice can go before the full soundness theorem.
9. **E8 (set resolution Galois)** — prototype-verified material, finite reflection first; general
   order theory is Mathlib-shaped.
10. **E10 (projective/blow-up)** — foundational and elegant, but it changes the representation of
    `Pair`/`Anchor`; do it before locking the Lean surface if the projective reading is the goal.
11. **E9 (CLSCT + partial Plancherel)** — prototype-verified P7; the closure laws are feasible,
    the FFT-limit theorem is high-cost and should be a separate milestone with Mathlib.
12. **E7 (RTP trajectory)** — the highest-cost formalization (encoding + reduction + verifier);
    best after the verifier is written and the reduction is stable in prose, and it should use a
    step-count cost model rather than a runtime claim.

---

## 10. Status ledger and limits of this memo

**Lean-proven (verified by compilation/axiom check):** the deferred-pair monoid, quotient-rule
numerator and `1/t` anchor, total division identity and zero-divisor anchor with injectivity at
zero, shared/independent zero dispatch, the flat `Anchor` arithmetic (`0/0` distinct, `1/0dx`
injective in `n`, koppa-distinguished), the 8 A10-shaped laws on the canonical path, epoch monotonicity
on that path, and the two rfl-level A8 statements. Panel seat B's two Lean files also compile clean.

**Prototype-verified (re-run here where noted):** N1 and N4 (byte-identical regeneration), the
uniform-quantization variance identity, and the in-span/out-of-span equivalence. The remaining N1–N5
and all R1–R3/S1–S3/T1–T2 numbers are as reported in the panel docs (exit-0 scripts, deterministic
JSON, re-run clean); I did not re-run every prototype in this seat.

**Spec/prose:** A9, A7, A8's five rules, koppa's type, RTP/PO-1..12, stigma placement, durable stigma,
receipt-as-capability, continuous/higher-order zeros, and the discrete↔continuous translation.

**Not claimed here:** any hardware or throughput result; any new theorem in the repositories; any
characterization of what is "optimal" or "correct" beyond the stated falsifiers; and any claim that
the proposed experiments are the only viable ones. Each proposal is a build with a baseline, a
benchmark, and a stated dead-end so it can be judged by execution rather than by assertion.