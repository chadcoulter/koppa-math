# Applied / robotics / set-resolution landscape — Seat L2

**Scope.** Read-only survey of what is built and verified in the applied threads — R1–R3 (robotics),
T1–T2 / CLSCT (transform), S1–S3 (set resolution), N1–N5 (noise / remainder / attribution) — the
seams between them, the open items, and proposed applied experiments that compose with existing
work. Sources: the two panel files, the five scratch briefs, the repo and its seats. No repository
was modified.

**Status vocabulary.**
- **Lean-proven** — kernel-checked, no `sorry`/`axiom`.
- **Prototype-verified** — exit-0 script with named checks/cross-checks, deterministic, re-run
  clean; simulation only.
- **Spec-level** — Lean formalization pending.
- **Speculative** — prototype-level construction, not validated on real data; a future instrument
  is named.

All applied work is simulation/prototype: no hardware, throughput, or wall-time claims. Numbers are
measured work / map error / behavior, not speed. Edges are described by internal mechanism and
status, not by contrast with the normal case.

---

## 1. One-page picture

Koppa is an anchoring state that retains what a collapsed value discards: the zero-boundary datum
koppa, typed zero provenance, non-closure (report bracket / inconsistent / unconstrained rather than a
fabricated point), and a stigma that makes a partially closed result recomputable. The applied
threads are four lenses on the same mechanics:

- **Robotics (R1–R3):** a Fourier/STFT/Fourier-descriptor representation plus a per-scope stigma.
  The value is no fabrication/zero-fill in unknown regions, honest boundary/nullity/⊥, and
  resume/recompute only what moved (R1 40→0 fabricated; R2 3/17 minted with 0.0 mismatch; R3 2/15
  with stigma == full recompute exactly, while the baseline fabricates 0.420 m in unobserved bins
  and 1.786 m max on contradiction).
- **Transform (T1–T2):** SCT is a rule-parameterized linear solve plus a closure-record codomain
  (determinacy partition, nullity, affine family, provenance). T2 judges it
  close-to-variant-with-this-minimal-delta, not reduces-to-Fourier; it equals the FFT solve in the
  fully-closed circulant limit. CLSCT/P7 (affine constraint families + monotone closure) is the
  genuinely-new path; P7 is a demonstration, not a full implementation.
- **Set resolution (S1–S3):** predict the consistent set S(o), narrow by intersection, resolve to
  a singleton or report ∅/X, and validate candidates by membership/residual/narrowing. S3 adds
  exact Box×Range arcs, minimal cores/repairs, existential projection, and disjunction.
- **Noise/remainder (N1–N5):** retain (q, r, koppa) instead of collapsing; attribute residuals via
  typed provenance; report bracket/inconsistent instead of min-norm over-correction; integrate an
  unmodeled-influence and prior-conflict check.

The common substrate is the stigma model: per-scope `(kind, value/bracket, receipt, epoch, input
fingerprint with kind+taint)`; resume iff the scope's own fingerprint matches and not
force-reopened; only a fully closed result blocks by default; boundaries never block; ⊥ stays open;
validate per sub-scope, not root-only; a value-only fingerprint is a job-keyed cache in disguise.
Typed provenance keys on `(actor, zero kind, sign, scope/epoch)`, not the float. The common failure
mode is a value-only or root-only key serving stale progress; the common success is an honest open
state plus correct re-opening.

**Built vs open at a glance.** Built/verified: R1–R3 stigma maps and plans, the SCT prototype, the
S1–S3 set kernel and capabilities, N1–N5 estimator/attribution/bracketing, the Lean core and
AnchoredState/A10. Open: full CLSCT, T1 P2/P3/M2/M3/S3 fixes, durable stigma/restart-replay, the
calculus placement of stigma (e/π/sidecar), the koppa type, A7/A9 formalization, continuous
exactness/learned sets/scaling, exact-to-zero in the real `qminsky` crate and real-processor
op-count, and end-to-end integration into a runtime/photonic pipeline. See §4.

---

## 2. Built and verified — applied threads

### 2.1 Robotics R1–R3 — Fourier-style transform + stigma (not new transforms)

| seat | what it is / does | key measured facts | status / named scope |
|---|---|---|---|
| **R1** perception/state | 256-sample sensor signal, 8 scopes × 32. Scope `closed` only if all real measurements; `placeholder 0.0`/`unknown` → `boundary`; all-unknown → `bot` (no spectrum). Resume on own fp, re-open on change, only fully-closed blocks, boundaries never block, ⊥ open, `fully_closed`-on-boundary rejected. | S1 occlusion: zero-fill asserts 256 (RMSE 0.577, **40 fabricated**, band energy 15.72% low) vs partial asserts 192 (RMSE 6.6e-16, **0 fabricated**); a boundary scope is **non-unique** (two completions fit 1.3e-15 but differ 2.28 gap / 75.9 band energy). S2 gap shrinks: resume 6 / recompute 1 (17/136 bins), exact in recovered region; cached-global reuse stale (RMSE 2.213). S3 gap grows → 2 boundary + 1 bot, no abort. S6 value-only fingerprint collides placeholder-vs-measured zeros → naive reports `closed` (15.72% error); kind+taint separates. S7 root-only misses an injected stale coefficient; per-sub-scope catches 1/1. | Prototype-verified. Non-overlapping scopes block known samples inside a boundary scope (24/40) — finer scopes or per-boundary least-squares is the named fix. Per-scope spectra are not additive into a 256-pt spectrum (comparisons within one transform length). Fingerprinting amortizes under partial reuse, not full re-walk. |
| **R2** motion planning/control | Plan = 8 local motion primitives, each a truncated Fourier series (9 coeffs × 64), + 8 joint-limit scopes + plan fold = 17 scopes. Per-scope stigma `(kind,value,receipt,epoch,in_fp of own inputs with kind+taint)`. Resume only on own fp (never root-only, never value-alone); only fully-closed plan blocks; boundaries never block/can't be stamped `fully_closed`; ⊥ never resumed. | S1 occlusion 3/17 minted, 0.0 mismatch, fully_closed correct; S2 limit tightened 2/17, 0.0, partially_closed/boundary; S3 start shift 3/17, 0.0; S4 infeasible→relax 2/17 each way, 0.0, bot→recovery. Naive zero-fill FFT recon err 0.4666 and misclassifies closed block as bot (4.2302); truncate-at-gap 0.2448; correct fit-on-valid 0.00461 (~101× below zero-fill). Falsifiers fire: S2 `value_only`/`root_only` mint 0/17 and report the binding limit as `fully_closed` (stale `closed`); S1 `root_only` serves stale block-3 coeffs. Controls: fully-closed no-op blocks (0 minted); force-reopen 17/17 identical (default, not a lock); ⊥ re-evaluated never resumed; open-loop violates limit by 0.0500 while claiming `fully_closed`, closed-loop detects and claims no closure. | Prototype-verified. Cheap model: independent blocks, no cross-block continuity/collision constraints, no solver/re-planning policy (named future instrument). Differential is work counts; one local wall-clock aside labeled not throughput. |
| **R3** SLAM/mapping | 6-submap map, each local map a 9-bin truncated-Fourier descriptor (9 = 2·4+1, degree 4, exactly invertible), 5 odometry edges + 5 loop closures (`full`/`bearing 1-DoF`/`unverified`/`contradictory`) + fold = 17 scopes. Per-scope stigma kind+taint (mask, measurement type, taint id, and for closures the fingerprint of the odometry chain they must agree with). | S0 cold → 17/0 minted, partially_closed, boundary, nullity 8, no map; baseline `fully_closed` 0.160 m mean but **0.420 m in unobserved bins**, 3 bins + 2 closure corrections fabricated. S1 observe sub4 gap → 2/15, boundary nullity 5. S2 verify lc2 → 2/15, nullity 2. S3 verify lc1 → 2/15, **fully_closed nullity 0, 0.00070 m** (= baseline, no accuracy loss when closed). S4 odo edge +5 m makes lc4 contradictory → 7/10, **`bot`** (lc4 never resumed), no map; baseline `fully_closed` 1.786 m (max 5.18 m) — zero-fills lc4. Every stigma scenario equals full recompute exactly (0 kind mismatches, 0.0 value diff). Falsifiers S4: `value_only` (2 minted) and `root_only` (1 minted) stay stale and report `fully_closed` 0.028 m — **class error, not map error, is the reliable signal**. | Prototype-verified. `W_LC=100` covariance stand-in, `LC_TOL=2.5 m` prototype tolerance; simulation only. Not a new transform (close-to-variant: Fourier descriptor + stigma policy). Robust outlier hypothesis testing / full covariance graph are named future instrument scope. When redundant closures exist, a stale closure can leave map error small (0.028 m) while the closure class is wrong — watch class/nullity, not error. |

**R1–R3 synthesis.** They buy **correct partiality and no fabrication**, not wall-time: the stigma
layer equals full recompute on kind and value, resumes/recomputes only changed scopes, and turns a
zero-filled `fully_closed` into `boundary` + nullity or `bot`. The robotics-specific gap is not the
stigma mechanics; it is the scope decomposition and the covariance/tolerance model. R1's
boundary-scope limitation, R2's independent-block cheap model, and R3's covariance stand-in are
named scope edges, not defects of the stigma mechanism.

### 2.2 Transform T1–T2 / CLSCT — SCT close-to-variant; CLSCT/P7 the new path

| item | what it is / does | key measured facts | status / named scope |
|---|---|---|---|
| **T1 SCT** | Codomain is a closure record (scopes tagged `closed`/`boundary`/`open` with nullity/`undef`=⊥, each with kind+taint input fingerprint and receipt). Forward = least-fixpoint closure + exact Fraction Gaussian elimination of residual coupled components; inverse exact on closed scopes, returns the consistent set/nullity elsewhere — an honest partial analogue, invertible up to the bracket. | Hidden 9-sample block in a 64-integrator: SCT 0.0 exact vs FFT zero-fill 0.0914 / top-8 0.1280 / wrap 0.0914. Non-terminating tail (sources hidden past i<24) → SCT open nullity 1 (no value) vs FFT confident tail err 0.0772. Coupled block (N=12, ends-only anchors) SCT closes 12/12 by exact interpolation; no anchor → open nullity 2 (not fabricated). `a[0]==0` → `undef` never silently closed. Resume stigma: 1 span resumed / 1 reopened (value-only cache returns stale `boundary` where correct is `open`). Partial Plancherel analogue: two completions agreeing on observations give tail energies 0.1101 vs 62.2342; SCT reports nullity/no energy. | Prototype-verified, but with named implementation targets: **P2** one-sided causal chains report nullity 1 where the global consistent set has dimension 16 (N=32) or 40 (N=64); **P3** inconsistency is never detected (harmonic observations `(0,0,1,0,0)` reported all closed though the rule at i=1 requires 1/2); **M2** (no `d==0` skip) masked by the exact solver; **M3** (value pass tests `determined`) latent `KeyError: 9` on a backward-causal gap; **S3** is a tautology (`homogeneity_breaks_with_bracket = has_open2`). Disclosed limit: complete data → identity; fully-closed periodic convolution limit = FFT solve. |
| **T2** challenge | Tests whether SCT is genuinely non-Fourier and coherent; proposes CLSCT/P7 (affine constraint families + monotone closure) as the minimal addition that makes the style genuinely new. | Additivity/homogeneity: exact `SCT(obs+d)−SCT(obs)=SCT(d)` on closed scopes and exact joint homogeneity `SCT(λx,λf)=λSCT(x,f)` (19/19), but x-only scaling is affine, not linear (pos 3: 4→12; pos 4: 15/7→43/7). Rule dependence passes as a partition test with consistent data (1/23/0, 24/0/0, 1/0/23 closed/open/undef), but T1's "rule-independent" wording overstates it — a rule-dependent linear family is still linear. T1's S3 is a tautology; the measured fact is joint homogeneity in `(x,f)` and affine-in-`x`-alone, nullity scale-invariant. CLSCT/P7 reports **16 basis vectors** where T1 reports 1, shrinks **16→15** with one consistent observation, and has infimum energy **0 → x₂₀²** (non-decreasing under information). Laws idempotence/commutativity/extensivity/monotonicity hold in the prototype. | Prototype-verified. P7 is a demonstration, not a full CLSCT implementation. T1's exit-0 gate catches only M1/M4/M5; M2 is masked, M3 latent. No hardware/throughput claims. |
| **CLSCT** (target) | Affine constraint families (particular + nullspace basis) with a monotone closure operator; reports the basis, nullity, and infimum energy; closure adds information and shrinks the family. | Measured in the P7 demo: 16 vs 1 basis vectors, 16→15 with one consistent observation, infimum energy 0 → x₂₀², laws hold. | **Open** — full implementation not built. The target is the genuinely-new transform; the demo is the evidence that the shape is real, not a complete engine. |

**T1–T2 synthesis.** The numeric core of SCT is linear in `(x,f)` on closed scopes; the novelty is
the determinacy partition/record, not a kernel. In the fully-closed periodic limit it is the FFT
solve; on gapped data it is a dense exact solve while FFT zero-fill is biased. That is
close-to-variant with this minimal delta. The path to genuinely new is a constraint-lattice codomain
(affine families + monotone closure) that carries the ambiguity direction and has a real algebra.
The robotics seats are close-to-variant (Fourier/STFT/descriptor + stigma), correctly so; T1/T2 own
the transform question. The open work is CLSCT implementation plus T1's P2/P3/M2/M3/S3 fixes.

### 2.3 Set resolution S1–S3 — predict/narrow the consistent set, validate candidates

| seat | what it is / does | key measured facts | status / named scope |
|---|---|---|---|
| **S1** formulation + prototype | Set model with a closure resolution operator on P(X) (extensive, monotone, idempotent; fixed points = observed consistent sets). Exact `Fraction`, irrational roots kept exact as `p+q√d/r`. Operations: bearing lines, range circles, coarse boxes, line∩box, line∩circle, plus a 3D affine particular+nullspace (two bearing planes → a line). Every analytic set cross-checked against brute-force grid enumeration. Scenario true target (2,2), occluded: bearing A → line; + band B → segment; + range C → genuine **bracket {(2,2),(4,4)}**; + bearing D → **singleton (2,2)**; contradictory range E → **∅ (inconsistent)**; no observation → X. | 6/6 analytic-vs-grid exact matches; 5/5 narrowing subset checks; closure properties pass; order-embedding/meet preservation 14/16 (2 Box×Range pairs skipped — circular arc outside the algebra, disclosed). The point-estimate baseline (midpoint (3,3)) is **inconsistent** with S(A,B,C) (squared distance 18 ≠ 20) and stays inconsistent after D, while the set version reports the bracket then the singleton. 3D: particular (−10,10,0), nullspace (1,−1,1), nullity 1, plane checks 4/4. | Prototype-verified. The robust invariant is **set inclusion** (the feasible set shrinks); a cost/energy functional is not monotonic in the brief's "non-increasing" sense — name the functional. Gap: Box×Range (circular arc) not implemented, so those lattice pairs are skipped; S2 took it as an edge case. |
| **S2** validation + edges + challenger | Validation prototype over a 61×61 grid (|X|=3721): observations = constraint + tolerance, S(O)=intersection, Res contractive/idempotent, rough-set L/U, minimal-conflict search, disjunction (union) observations, brute-force baseline. | Fast path equals fresh brute-force recompute on every demo prefix **and all 146 stress steps**; monotonicity S(new) ⊆ S(old) on **146/146** steps across 60 random sequences; Res contractive/idempotent with fixed points = resolved states (the ε-collapse correctly flagged as an extra assumption, not a fixed point). Demo occlusion narrows **441 → 121 → 92 → 9 → 1 determined (0.3,0.1)**; an opposite-quadrant observation gives **∅ with minimal conflict [1,5]** (the two bearings), then dropping it recovers determined. Point estimates are observation-relative: R3=(0.5,−0.2) is a valid member of S(O3) but goes stale under O4 (residual 0.2 vs tol 1e-9) — **membership is necessary, not determination**. All four states plus boundaries work: |X|−1 proper bracket (3720), tautology no-op, empty observation = X, singleton determined, 2-point bracket. | Prototype-verified. Challenger findings: the real invariant is **set inclusion**, not cost monotonicity (with fixed E=‖x−μ‖², min-E *rises* 0,0,0,0.04,0.1 while size and max-E fall — any cost claim must name its functional); **the set is not injective** ([O] vs [O,tautology] share a set → resolves to a set, not a cause; attribution not identifiable from S); **disconnected sets defeat a single box** (S=64 vs bbox=351, 287 poses in the box not in S — disjunction implemented 32+32=64 exact); **occlusion needs existential projection, not substitution** (hidden-y strip 1281 poses vs naive fix-y=0 21, 1260 consistent poses discarded); **tolerance is part of the observation** (sizes 1/5/13/29/49 for tol 0.01→0.20); grid-relative "determined" is a reported limitation. Continuous exactness/learned sets/scaling are SPECULATIVE. |
| **S3** extension — four capabilities | (1) **Box×Range (circular arc):** axis-aligned box ∩ circle/disk exact with circular-segment/arc metadata and exact irrational endpoints `(p+q√d)/r`; the skipped lattice pairs are computed, all 16 pass with 0 skipped. (2) **Minimal cores / minimum deletions:** from an inconsistent set, inclusion-minimal cores and the minimum deletion set. (3) **Existential projection:** quantify out a hidden coordinate (a pose is consistent if some hidden value works), not substitution. (4) **Disjunction (union) for disconnected brackets.** | (1) strip x[0,6] × disk r²=20 → 133/133 (endpoints (6,∓2√5)); small box x[1,4]y[−2,2] × disk r²=4 → 43/43 (5 endpoints, 4 arcs — tangent at (1,0) and (3,±2), genuinely splitting arcs); full disk 625/625; full box 25/25; disjoint 0/0; circle rim 4/4; 16/16 lattice, 0 skipped. (2) 6-observation case: four minimal cores [O2,O6],[O3,O6],[O4,O6],[O5,O6] (each removal-verified), unique minimum deletion {O6} (every other single drop still inconsistent), dropping O6 recovers the singleton. Helly-style case: three discs with pair sizes 25/4/4 but an empty triple — minimal core size 3, three single-drop repairs. Core (smallest inconsistent subset) and repair (minimum drop) are different questions. (3) 2D hidden-y strip: 1281 poses vs naive fix-y=0 21 (1260 discarded; 21 x-values × 61 witnesses). 3D free-z: 163 → 21 (x,y) pairs vs 1 at z=0 (best fixed-z 21 at z=0.6). Plane-determined-z: 134-pair projection vs a 17-pose max fixed-z slice — no single hidden value recovers it. (4) Disjunctive observation: 64 = 32+32 exact, while a single bounding box holds 351 (287 poses not in S); conjunction is empty; narrowing 1681→64. Narrowing chain 441→121→92→9→1; O6 contradiction/recovery; candidate validation R3=(0.5,−0.2) is a member of S(O3) but stale under O4, R4=(0.3,0.1) valid, (2.5,2.5) rejected, union bbox centre (0,0) not a member. 146/146 monotonicity and fast path == brute force on all 146 stress steps / 60 sequences. | Prototype-verified (27/27 checks, deterministic, 8 keys). Limits: grid-relative determination, exact-rational-only Cap 1, exponential core enumeration, axis-aligned 3D plane constraints; continuous-exactness/learned sets/scaling SPECULATIVE. Falsifier: any capability failing its grid cross-check, any monotonicity violation, or any candidate whose residual exceeds tolerance. |

**S1–S3 synthesis.** The frame gives a clean, testable capability: predict the consistent **set**,
narrow it with observations (set inclusion), resolve to a singleton when determined, report ∅ when
observations conflict, and validate candidates by membership + narrowing. It can tell you the set of
positions consistent with the data and whether a candidate is in it — not a single fabricated value,
and not the cause when the set is not injective. S3's four capabilities close the geometric
(Box×Range), diagnostic (minimal cores/repairs), occlusion (existential projection), and
multi-modal (disjunction) edges. The remaining set-resolution gaps are 3D/continuous exactness,
learned sets/scaling, and the attribution question (set not injective → cause needs provenance, not
set operations).

### 2.4 Noise/remainder/attribution N1–N5 — retention, typed provenance, honest open reporting

| seat | what it is / does | key measured facts | status / named scope |
|---|---|---|---|
| **N1** noise model + signal/remainder separation | `(q,r,koppa)` vs collapsed scalar; what the remainder carries that collapse discards; when separation is possible vs not (identifiable vs non-closure); `Var(r)` is not a noise meter. | `q·d+r` reproduces `dx` to ≤6.2e-18; collapse error = remainder RMS exactly; `Var(r)` saturates at `d²/12`, amplitude-blind (0.080–0.088 of `d²` across σ_ind 0.02→1.0) while first-difference tracks the floor (0.0017→1.878) and is invariant to shared noise 0→2.0; different bands (0.037/0.10) recover coefficients to 6.8e-4/7.9e-3; collinear (det=0) → no point, bracket `a∈[1.0,1.9]`; cost of discarding `r` grows ~195× (1.7e-4→3.3e-2); 6/6 edge assertions pass. | Prototype-verified. No SNR win when the noise floor dominates and there is one actor (2D per-increment SNR near 1: increment variance 7.7e-4 vs noise 1.3e-2) — the central claim is narrow: the anchored form preserves information and reports non-closure; it does not by itself improve SNR. Per-actor attribution is speculative/future instrument. |
| **N2** remainder as information carrier | Recover a level/offset annihilated by differencing from the retained remainder/koppa; identifiability (rank/nullity); when it fails. | Model `x=b+a·t+η`, `ker C=span{1}` annihilates `b`; with identical noise and `b` swept −1000…1000, quotient moves 4.55e-13 (machine precision) while baseline `b̂=0`, level error exactly `|b|` (collapse exactly blind); collapse level RMSE 3.0000 at every n; boundary remainder 0.2504 (n=64, theory 0.2471) / 0.1235 (n=256, theory 0.1246); E5 differential-only rank 1/nullity 1 (det 0) → absolute anchor rank 2 (det 383), `b1−b2` RMSE 0.2454 vs theory 0.2485; E6 bracket false-positive 0.0500 at b=0, 0.5 offset resolvable at σ≤1 not σ≥3; E7 common-mode c=3 → level bias 2.9996, iid coverage 0.0000; 27-style edges (signed zero, tie→sign flip, independent-zero bias `−b_ref`, structure mismatch leaks `a·t̄`). | Prototype-verified. The koppa estimator is ordinary OLS with an intercept — no new statistic. The gain is representational (typed/provenance-tagged retained level, retention as default, one non-closure rule across three collapses), separated explicitly from "what any careful method adds." |
| **N3** attribution to actors via typed provenance | Attribute a residual to actors/zero-groups via typed provenance + per-actor stamps; isolate vs conflate; ambiguous attribution stays open. | `r[t]=Σ a[t][i]·g_i·z_group[i]`, unknowns are zero-groups. S1 3 independent zeros → exact (400,−200,700), 12/12 rows; S2 shared zero → one unknown solved 250, split 250/750; S5 `A+B=−200=C` key → value-only mis-assigns 2 samples to C (C mean −200 vs true −100), koppa exact; S6a identical `r=0` exclusive → determined z=0 vs co-active cancelling → bracket; S7 30 noisy solo LSQ errors 0.162/0.046/0.049 milli; S8 +5000 spike → flagged/excluded, zeros exact (value-only folds 5400→A, A mean 2900); S9 unstamped gain drift → inconsistent, no point; 27/27 self-checks, 11 cases. | Prototype-verified. Gain/zero gauge aliasing: a gain error is exactly absorbable into a zero, so attribution to the actor survives but the zero/gain split does not (not separated here). `d≥2` null space returns `open` (implemented, untriggered). Needs the fusion stack to expose per-sample stamps (SPECULATIVE); future instrument: log of active flag, stamped gain, zero-group id, zero type. |
| **N4** non-closure / not over-correcting | Report honest per-actor state or global INCONSISTENT with named cause; show over-correction (min-norm) erasing real signal; what new info resolves. | 3 identical-profile actors, true (3,1,0), koppa=0.7: sum 4.0005 determined, per-actor bracket `[0,4.000455]` width flat ~4.000 (N=20→320) while sum 1σ falls 0.003635→0.000228; E2 isolated channels dim 3→2→1 (residual dim is koppa), actors bracket→determined (3.035804/0.954938/0.009207 vs true 3/1/0); E3 duplicate reads 1.5 apart → χ²=505.35 vs budget 139.18 INCONSISTENT/data_vs_model, bounds vs sum 5.001 INCONSISTENT/constraint_vs_data, non-negativity only → UNDERDETERMINED bracket `[0,5.000812]` (emptiness not width discriminates); E4 `θ=(2,−2)`≡`(0,0)` bit-identical dx, only sum determined, min-norm returns (0,0) — right for B, wrong by 2 for A, zero claimed variance; E5 increments determine actors (1.501715/−0.500022) with koppa unobservable (ZERO_SHARED), levels koppa=2.474966 (true 2.5); baseline min-norm (1.33321×3) vs true, per-actor errors 1.66679/0.33321/1.33321, erased magnitude 1.66679, null variance 0.0. Independent verify 13/13. | Prototype-verified. Fourier–Motzkin is exact but exponential in null-space dimension (demos k≤3, dim≤3); the χ² budget is conservative (`dof+6√(2·dof)+15`) because differenced rows aren't iid — a screen, not a calibrated tail test. The baseline is min-norm LS with pseudo-inverse covariance — correct on the identifiable projection, over-correcting only for the actor decomposition and koppa; not a strawman, and the note states what any careful method also contributes. |
| **N5** integrated multi-actor + adversarial edges | One end-to-end scenario combining noise elimination, remainder retention, provenance attribution, honest open reporting; then attack it (signed zero, independent/shared zeros, in-span unmodeled, prior conflict). | `dx_i=b_i+g_i·S+d_i·u+(e_0−e_i)`, LSQ on `[1,S,u]`, null-space brackets, prior-box inconsistent, unmodeled-influence check. C1 identifiable — B1 max err 0.0851, B2 0.000584, K RMS b/g/d 0.000201/0.000513/0.000584, noise elimination 0.044434→0.006140 (7.24×). C2 `u==S`/C3 constant S — B2 fabricates the non-identifiable split (A1 g 0.1652 vs truth 0.080), K brackets 9/9. C6 outside-basis unmodeled — B2 max err 0.6549, K flags all 3 and brackets 9/9. **C7 unmodeled fully in span (`w==S`) — no residual test sees it, K and B2 both fabricate (B2 0.8165, K 1.0004), K 2SE excludes truth 3/9.** C8 prior/data conflict — K inconsistent, B2 reports the data point. C4/C5 accidental matches. 45/45 numeric checks, byte-identical (sha 418db3dd…62ff). | Prototype-verified. **C7 is the boundary/primary falsifier:** an unmodeled actor fully in the span is invisible to residual tests — both K and B2 fabricate; K's 2SE excludes truth for 3/9. With a wide prior, K's prior check also passes. C4/C5 are accidental matches (K≈B2). Gain/zero gauge aliasing (N3); `d≥2` null space open (implemented, untriggered); FM exponential (N4). |

**N1–N5 synthesis.** Koppa's contribution here is representational and structural, not a new
estimator: retaining the `(q, r, koppa)` remainder as a typed, provenance-tagged object, attributing
residuals to actors via typed zero provenance instead of value-only keys, and reporting honest
bracket/inconsistent states instead of letting min-norm over-correction erase real signal. What it
does not do: improve SNR in a single-actor noise-dominated regime (N1), add a statistic beyond
OLS+intercept (N2), or see an unmodeled actor fully in the span (N5 C7, both fabricate). Those are
the falsifiers, not "limits" to apologise for — they bound where the representation helps.

### 2.5 Formal substrate and the calculus seam

- **Lean-proven core** (`lean/Basic.lean`, `ZeroRemainder.lean`, `ZeroProvenance.lean`): deferred-pair
  monoid; quotient-rule numerator identity; total-division identity, zero-divisor anchor `(0,a)`,
  injectivity at zero, `0/0` distinct; shared-vs-independent zero dispatch. No `sorry`/`axiom`.
- **Lean-proven anchoring state + A10** (`lean/AnchoredState.lean`): `A = (R, koppa, τ, π, e)` and
  `0dx`/`1/0dx`/`0/0dx`; the quotient collapses while the anchor retains the numerator;
  `0/0dx` indeterminate and distinct from `n/0dx`; koppa distinguishes anchors with the same `(q,r)`;
  the 8 A10 laws (EXTEND preserves receipt, duplicate CLOSE no-op, REOPEN epoch+1 with retention,
  RECLOSE fresh receipt, CLOSE/REOPEN not inverses, stale reopen rejected, REOPEN-on-OPEN undefined,
  provenance monotone); epoch monotonicity; A8 determinism. No `sorry`/`axiom`.
- **Worked/falsification checks:** `tools/worked_examples.py`, exit 0, 20/20.
- **Remaining spec-level:** recomputation/time-shift semantics, the formal type of koppa, A7 executable
  recomputation, the full A9 public-state transition matrix (12 off-diagonal transitions), structural
  rules (A8), RTP NP-completeness + PO-1..12 (markdown contracts, Lean pending).
- **Calculus seam:** the stigma is a sidecar in prototypes; the open question is whether it lives in
  `e`, in `π`, or in a dedicated stigma value. Durable stigma across restart and receipt-as-capability
  are named open. This is the seam between the Lean-proven core and the applied stigma engines: the
  core is kernel-checked, the stigma/recompute behavior is prototype-verified.

---

## 3. Cross-thread seams

| seam | what connects | status | what it enables |
|---|---|---|---|
| **Stigma substrate** | C's A10 recompute engine (sparse 19.85×, 300 updates 0 mismatches, 45,377 resumes / 3,823 re-openings; dense ~1.11× no advantage); F's stigma resume/batch (20/20 vs 14/20 value-only; 17/40 fully closed + 23/40 partial, 0 false positives); R1/R2/R3 per-scope stigma and falsifiers; T1's 1-span resume / 1-reopen; A's π-replay rebuild (0 mismatches / 1994 steps); E's deferred register (900 resumed / 900 reopened, boundary koppa 600/600); H's lazy cells (5.0× re-observe with root stamp). | Prototype-verified across C/F/R1–R3/T1/A/E/H; the per-scope rules are consistent. The open part is durable persistence and the calculus placement (e/π/sidecar). | A single stigma engine can back the robotics maps/plans, the set resolver, and the deferred register. The differentiator is per-sub-scope validation and kind+taint keys; value-only/root-only keys are the falsifiers. |
| **Retention ↔ transform partiality** | N1/N2's `(q, r, koppa)` and the annihilated level (`ker C=span{1}`) ↔ R1/R2/R3's partial coefficients / unobserved bins / boundary scopes. | Prototype-verified. The koppa estimator is OLS+intercept; the robotics transforms are Fourier-style close-to-variant. | Retention-as-default is a representational choice, not a new estimator. It labels what a collapsed/zero-filled value discards, which is exactly what R1's zero-fill and R3's unobserved bins do. |
| **Non-closure ↔ set resolution** | N4's null-space family ∩ prior box, emptiness-not-width inconsistency discrimination, and ⊥ ↔ S1/S2/S3's determined/bracket/∅/X, minimal cores, and projection. | Prototype-verified, with different engines (Fourier–Motzkin exact but exponential; grid + minimal-conflict search; exact rationals). | The same four states have a common vocabulary: determined / bracket / inconsistent / unconstrained. N4's "emptiness not width" and S2's ∅ vs bracket are the same discrimination; S3's core vs repair is the same minimal-inconsistent-subset question. |
| **Provenance ↔ attribution / closure fingerprints** | N3's typed keys (actor, zero kind, sign) and S5/S8 mis-assignments ↔ R3's closure fingerprints of the odometry chain and R1/R2's kind+taint scope fingerprints ↔ N5 E1–E4 signed-zero/zero-provenance edges. | Prototype-verified; the fusion-stack stamp contract is SPECULATIVE. | A stigma input fingerprint is itself a typed provenance record. Value-only keys are the failure mode (N3 S5 2 samples; S8 spike folded into A; R1 S6 15.72%; R3 S4 stale `closed` 0.028 m). |
| **Set not injective ↔ typed provenance** | S2's [O] vs [O,tautology] share a set → cause not identifiable from S ↔ N3's attribution when stamps exist. | Prototype-verified as two separate results; the combination is not yet built. | The set supplies the feasible region; provenance supplies the injectivity the set lacks. This is the cleanest conceptual seam in the landscape: attribution needs a stamp channel, not a bigger set. |
| **In-span unmodeled ↔ R3 leave-one-out contradiction** | N5 C7 (unmodeled fully in span → no residual signature; K and B2 both fabricate) ↔ R3's engine confirming `contradictory` via leave-one-out residual and the `bot` transition. | Prototype-verified separately; the combination is open. | R3's contradiction check is data-vs-data; N5's unmodeled check is data-vs-outside-basis. The gap is an unmodeled influence that lies in the model span — a different question. What extra structure (prior, cross-actor constraint, time-series model, second basis) would make it detectable is open. |
| **CLSCT affine families ↔ S1/S3 affine nullspace** | T2's CLSCT/P7 (affine constraint families + monotone closure; 16 vs 1 basis vectors; infimum energy monotone) ↔ S1's 3D affine particular+nullspace and S3's exact Box×Range/arc geometry. | Prototype-verified separately; CLSCT full implementation is open. | The affine family is the common object: S1/S3 solve constraint systems with a particular + nullspace; CLSCT carries that family as a codomain with a monotone closure. The set-resolution edge cases (arcs, disjunction, projection) become boundary/nullity cases in the transform codomain. |
| **Durable stigma ↔ runtime integration** | C's in-memory static DAG engine / F's batch resume / R3's in-process scopes / E's leaf register branches ↔ the Lean A10 algebra and the open durable-stigma/restart-replay item. | Prototype-verified per engine; durable persistence is open. | A runtime prototype can persist scope journals with receipts and replay after restart, then measure the functional differential (partial-work avoidance, no-fabrication, correct partiality) rather than wall-time. The Lean A10 laws give the closure/reopening semantics; the stigma placement question is still open. |

---

## 4. Gaps and open items (built vs open)

**Built and verified, with named scope edges (not defects):**
- R1: non-overlapping scopes block known samples inside a boundary scope (24/40) — finer scopes or
  per-boundary least-squares is the named fix; per-scope spectra not additive into a 256-pt spectrum.
- R2: cheap model has independent blocks, no cross-block continuity/collision constraints, no
  solver/re-planning policy; differential is work counts, one local wall-clock aside labeled not
  throughput.
- R3: `W_LC=100` covariance stand-in, `LC_TOL=2.5 m` prototype tolerance; robust outlier hypothesis
  testing / full covariance graph are future-instrument scope; no real sensor / loop-closure detection
  / global optimality claims.
- T1: P2 one-sided nullity, P3 inconsistency never detected, M2 masked by the exact solver, M3 latent
  `KeyError: 9`, S3 tautology; complete data → identity and fully-closed circulant limit = FFT solve
  are disclosed, not flaws for partial data.
- T2/CLSCT: P7 is a demonstration, not a full CLSCT; T1's "rule-independent" wording overstates
  rule dependence; the S3 non-homogeneity argument is mis-specified (the separate source `f`, not the
  bracket, breaks x-only linearity).
- S1: Box×Range gap (now S3); order-embedding/meet preservation 14/16 with 2 circular-arc pairs
  skipped; cost/energy monotonicity is not the invariant — set inclusion is.
- S2: grid-relative "determined"; continuous exactness/learned sets/scaling SPECULATIVE; set not
  injective → cause not identifiable from S.
- S3: grid-relative determination, exact-rational-only Cap 1, exponential core enumeration,
  axis-aligned 3D plane constraints; continuous-exactness/learned sets/scaling SPECULATIVE.
- N1: no SNR win in a single-actor noise-dominated regime; `Var(r)` is not a noise meter.
- N2: koppa estimator is OLS+intercept — no new statistic.
- N3: gain/zero gauge aliasing; `d≥2` null space returns `open` (implemented, untriggered); needs
  per-sample stamps in a fusion stack (SPECULATIVE).
- N4: Fourier–Motzkin exponential in null-space dimension (demos k≤3, dim≤3); χ² budget is a
  conservative screen, not a calibrated tail test; baseline is min-norm LS, correct on the
  identifiable projection, over-correcting only for the actor decomposition and koppa.
- N5: C7 in-span unmodeled is invisible to residual tests — both K and B2 fabricate; C4/C5 are
  accidental matches; C5's advantage is property-dependent (large offsets are resolved even by B1).
- Formal substrate: A9 public-state transition matrix (12 off-diagonal), koppa type, A7, structural rules,
  and NP-completeness + PO-1..12 are spec-level / Lean-pending. Stigma placement (e/π/sidecar) and
  durable stigma are open.

**Open research/engineering items:**
1. Complete CLSCT (affine constraint families + monotone closure) and verify monotonicity/injectivity;
   fix T1 P2/P3/M2/M3/S3 and add M2/M3 regression tests.
2. Durable stigma / restart-replay; place stigma in the calculus (`e`/`π`/dedicated field);
   receipt-as-capability (integrity marker vs authenticated capability — the security claim is open).
3. Continuous exactness / learned sets / scaling for set resolution; replace grid-relative
   "determined"; close the Box×Range 3D and axis-aligned plane edges.
4. Exact-to-zero decrement in the real `qminsky` crate; real-processor large-register op-count/clock
   vs exact eager (E).
5. Integration: anchoring state + stigma + set-resolution + transform in a runtime prototype
   (simulation), with the photonic compute stack; measure the functional differential, not wall-time.
6. In-span unmodeled detection structure (N5 C7) and gain/zero gauge separation (N3); a calibrated
   χ² tail for differenced/non-iid rows (N4).
7. New sensors/estimators/actuators and new transform angles — see §5.

---

## 5. Proposed applied experiments (ranked by value / composability)

Each experiment is designed to compose with existing work, use a correct (non-strawman) baseline,
and have a falsifiable benchmark plus explicit dead-end conditions. Prototype scope is deliberately
small: stdlib/numpy, exact where the existing seats use exact arithmetic, simulation only.

---

### E1 — Provenance-audited set resolution: certificates, not just sets

**Question.** Can a consistent-set resolver carry per-observation/per-actor provenance and return a
certificate — a minimal inconsistent core with provenance, and for a bracket either a projection
frontier (which hidden/uncertain variable keeps it open) or a minimal resolving set (the smallest
additional observations that collapse it to a point) — so that cause/attribution becomes identifiable
when stamps exist, while remaining exact and monotone?

**Builds on.** S1/S2/S3 set model, resolution operator, minimal cores/repairs, existential projection,
disjunction; S2's set-not-injective finding ([O] vs [O,tautology]); R3's SLAM scopes and per-scope
stigma; N3's typed provenance and S5/S8 mis-assignments; N5 E1–E4 signed-zero/zero-provenance edges.

**New mechanism.** Provenance-augmented resolution. Each observation/constraint carries `(id, actor/type,
zero/sign tag, epoch, fingerprint, and for closures the chain fingerprint)`. Resolution returns
`(state, S or bracket, certificate)`: for ∅, an inclusion-minimal inconsistent core with the provenance
of each member; for a bracket, the projection frontier or a minimal resolving set, derived from the
set operations rather than a separate heuristic. The core is an inclusion-minimal inconsistent subset
(S3's core); the resolving set is a minimal deletion set (S3's repair) — the panel notes core and
repair are different questions, and the experiment must report them separately.

**Cheap prototype scope.** 2D pose/point, exact rational or 61×61 grid, 6–40 observations, 3–6
actors/sensors. Synthetic scenes with deliberate equal-value/different-provenance constraints (N3
S5-like), a shared-zero and an intrinsic-zero pair, a contradictory subset, and a disconnected bracket
(disjunction). Reuse S3's exact kernel and grid cross-check; add provenance keys and certificate
generation. ~500–800 lines stdlib, exit 0, deterministic, re-run clean.

**Correct baseline.** S3's plain set/resolution with no provenance (returns the same S/∅ but no
cause), and N3's value-only key control (mis-assigns equal values/zeros). Also R3's stigma map as
the "no cause" baseline: it reports class/nullity but not which constraint/actor caused it. Full
recompute/brute force for S.

**Falsifiable benchmark.** (a) Every reported core is inclusion-minimal and removal-verified (S3's
6-observation case + 200 random inconsistent scenes; no proper subset inconsistent). (b) Provenance
attribution matches ground-truth cause in ≥95% of scenes where stamps are present; the value-only
control must fail or mis-assign on the equal-value cases — this is a real implementation control, not
a strawman. (c) With provenance stripped, the certificate must degrade to "cause not identifiable from
the set" rather than invent one (S2's set-not-injective). (d) Monotonicity S(new) ⊆ S(old) on 146+
steps. (e) No candidate with residual > tolerance is accepted. (f) For ∅, minimal core size and
minimum deletion are reported separately and correctly (S3's core vs repair distinction).

**Dead-end conditions.** If minimal-core enumeration is exponential beyond ~10 observations (S3's
exponential core enumeration), restrict to small scenes or use branch-and-bound and report the exact
regime. If provenance adds no discriminative power where stamps are absent, the value is only in the
stamp channel — then the success criterion is the telemetry contract, not the resolver. If the minimal
resolving set is not unique, report the family and its cost, not a single answer. If the certificate's
"cause" is still not identifiable without stamps (expected per S2), do not claim attribution without
the stamp channel; the experiment is about the channel, not the set.

---

### E2 — Existential projection in an incremental estimator

**Question.** In an incremental pose/state estimator with hidden or unmodeled coordinates, does
projecting the consistent set (quantifying out hidden variables) instead of substituting a fixed value
change the declared closedness and the set of consistent poses — and where does projection equal
substitution by construction?

**Builds on.** S2/S3 existential projection (hidden-y strip 1281 vs fix-y=0 21; 3D free-z 163→21
vs 1 at z=0; plane-determined-z 134 vs 17), S3's 3D affine particular+nullspace, R3's SLAM scopes
and nullity, R2's plan scopes/boundaries, and N4's bracketing/inconsistent states.

**New mechanism.** Exact affine projection / Fourier–Motzkin or interval projection: quantify out
hidden coordinates **before** narrowing, distinguish a hidden value fixed by the prior/model from one
genuinely free, and carry the projection frontier/nullity. Use exact rational arithmetic where the
constraints are rational; Fourier–Motzkin for ≤3 hidden dimensions; an interval/convex relaxation
otherwise, reporting bracket/unknown rather than a point.

**Cheap prototype scope.** 2D/3D affine pose graph with one hidden coordinate (z, or a landmark
range), 20–100 constraints, exact `Fraction`. Scenes: hidden coordinate free (projection strictly
larger), fixed by prior (equal), inconsistent (projection empty), disconnected (disjunction). Compare
substitution vs projection; count poses, nullity, and closedness; brute-force grid cross-check.
~400–700 lines stdlib, exit 0, deterministic.

**Correct baseline.** Naive substitution/fix-hidden (S3's 21 vs 1281) and R3's full recompute/stigma
map; also a point-estimate baseline that fabricates one value. The substitution baseline is a real
implementation, not a strawman — it is what a naive estimator does.

**Falsifiable benchmark.** (a) Projection ⊇ substitution and strictly larger when the hidden coordinate
is free; equal when the prior/model fixes it. (b) Matches brute-force grid on the measured set within
grid resolution. (c) Monotonicity S(new) ⊆ S(old) on 146+ steps. (d) No `determined` when a free
hidden value remains (nullity > 0). (e) No candidate with residual > tolerance is accepted. (f) For
∅, the minimal core/repair is reported correctly (S3's core vs repair distinction).

**Dead-end conditions.** If the hidden coordinate is fixed by the model/prior, projection equals
substitution by construction — report no differential (not a failure of koppa). If exact projection is
exponential in hidden dimensions (Fourier–Motzkin), restrict to ≤3 hidden dims or use interval/convex
relaxations and say so. If grid resolution cannot resolve thin features, report the resolution limit
rather than claim continuous exactness. If the estimator's prior already fixes the hidden value, the
experiment's scope is the projection operator, not the estimator.

---

### E3 — Durable stigma / restart-replay runtime engine

**Question.** Does a persisted scope journal with kind+taint fingerprints, receipts, epochs, and parent
hashes survive restart/crash and remain correct under partial failure, and what is the useful-work /
cost trade-off?

**Builds on.** C's A10 engine (sparse 19.85×, 300 updates 0 mismatches, 45,377 resumes / 3,823
re-openings; dense ~1.11× no advantage); F's stigma resume/batch (20/20 vs 14/20 value-only; 17/40
fully closed + 23/40 partial; 0 false positives); R3's per-scope stigma and force-reopen; A's π-replay
rebuild (0 mismatches / 1994 steps); the Lean A10 laws (REOPEN epoch+1, stale reopen rejected,
CLOSE/REOPEN not inverses, provenance monotone).

**New mechanism.** Durable scope journal: `(scope id, kind, value/bracket, receipt, epoch, input
fingerprint with kind+taint, parent hashes, schema version)`. Resume on own-fp match and not
force-reopened; re-open on mismatch; persist/replay after an arbitrary kill; receipt as an integrity
marker (signed only if a real trust boundary is claimed). Include a "restart at every prefix" test and
a "partial failure" test (some scopes not persisted).

**Cheap prototype scope.** Extend C's engine with a JSON/SQLite journal; 200–500 updates on a sparse DAG
with one boundary and one ⊥; kill -9 at 30 checkpoints; restart and compare to full recompute; measure
resumed/reopened/mismatches and useful work (not wall-time). ~400–700 lines.

**Correct baseline.** C's in-memory engine (same updates, no restart), full recompute, and a value-only
key control (F's 14/20). Also a "journal without receipts" control to show the receipt/epoch matters
for stale reopen.

**Falsifiable benchmark.** 0 kind/value mismatches vs full recompute after every restart/force-reopen
on ≥300 updates; force-reopen 17/17 identical (default, not a lock); boundary never blocks; ⊥ never
resumed; a stale/old receipt is rejected; a value-only key fails the stale test (demonstrating the
requirement); durable state byte-identical across clean restarts (modulo ordering/timestamps).

**Dead-end conditions.** If durable stamps cost more than recompute in the sparse regime, the value is
auditability/restart, not speed — report useful work. If the receipt is not authenticated, call it an
integrity marker, not a capability/security token. If replay order or parent hashes are insufficient
(diamond dependencies), the journal needs a proper version/epoch scheme. If the crash window loses
uncommitted scopes, define the commit boundary explicitly.

---

### E4 — Full CLSCT + T1 defect fixes

**Question.** Does a full CLSCT (affine constraint families + monotone closure) deliver the genuinely-new
transform target — 16 basis vectors where SCT reports 1, 16→15 with one consistent observation,
infimum energy monotone non-decreasing under information — and can it fix T1's P2/P3/M2/M3/S3 while
staying honest about the complete-data limit?

**Builds on.** T1 SCT prototype, T2 challenge/P7 demo and defects, S1/S3 affine particular+nullspace and
exact Box×Range/arc geometry, N4 Fourier–Motzkin bracketing and inconsistent vs underdetermined, N5's
in-span/prior checks.

**New mechanism.** Constraint-lattice codomain: each scope's consistent set as `p0 + span(V)` (affine
family), with a monotone closure operator that adds information and shrinks the family; report basis,
nullity, infimum energy, and inconsistency (⊥) separately from bracketing. Verify idempotence /
commutativity / extensivity / monotonicity; verify energy monotonicity only on consistent sets, and
report ⊥ separately.

**Cheap prototype scope.** N=12–32 linear/pose constraints, one-sided and two-sided chains, hidden
blocks, inconsistent sets, `a[0]==0`/zero pivot, backward-causal gaps; exact `Fraction`; ≤3 hidden
dims for FM. Reuse T2's harness in a temp copy (never modify T1). ~600–1000 lines; exit 0 with named
checks.

**Correct baseline.** SCT (T1) and FFT/zero-fill (T1's disclosed limit), plus a dense exact solve
(T2: SCT on gapped data = dense exact solve). For the algebra, a plain nullspace solver + set
inclusion as the "no monotone closure" baseline.

**Falsifiable benchmark.** (a) 16 vs 1 basis vectors and 16→15 shrink with one consistent observation
(T2's measured P7 claim). (b) Nullity/energy monotone non-increasing under added information on
consistent sets; no energy increase. (c) P2 fixed: one-sided chain reports global consistent-set
dim 16 (N=32), not 1. (d) P3 fixed: inconsistent observations detected → ⊥/stigma, not "all closed".
(e) M2/M3 regressions pass; S3 replaced with a real measurement (joint homogeneity in `(x,f)`,
affine in `x` alone, nullity scale-invariant). (f) Not secretly Fourier: complete circulant limit
equals FFT solve (disclosed), but partial/boundary does not; additivity/homogeneity on closed scopes;
the algebra laws hold. (g) If the basis is just the nullspace of a linear solve and the monotone
closure adds no structure (laws fail or energy not monotone), the novelty is the record, not the kernel.

**Dead-end conditions.** If CLSCT collapses to SCT's solve plus a basis list with no algebra, then it
is close-to-variant after all — report that, do not claim genuinely new. If energy monotonicity fails
under inconsistent/⊥ inputs, restrict the claim to consistent sets and report ⊥ separately. If the
basis is only the nullspace and no monotone closure adds structure, the transform is a linear solve
with a record. If P2/P3 fixes require a different solver architecture, scope the fix to the prototype
and keep the full CLSCT as a separate build.

---

### E5 — Differential/increment sensor with retained remainder and typed zero provenance

**Question.** For a sensor/actuator whose measurement is a differential/increment dx carrying a buried
level/offset that differencing annihilates, does the `(q, r, koppa)` retention plus typed zero provenance
recover the buried level (or bracket it) where collapse/differencing is exactly blind, and where is it
not identifiable?

**Builds on.** N1 (`q·d+r` reproduces dx; collapse error = remainder RMS; `Var(r)` is not a noise
meter), N2 (`ker C=span{1}` annihilates `b`; quotient moves 4.55e-13 vs baseline `b̂=0`; level error
exactly `|b|`; rank/nullity; E5/E6/E7), N3 (typed provenance, signed zero, intrinsic vs inherited
zero), N4 (bracket/inconsistent; koppa unobservable in E5), N5 (integrated prototype; C1/C7).

**New mechanism.** A sensor telemetry model with per-sample `(value, sign, active flag, gain/zero-group
id, zero type, scope/epoch)` and an anchored representation `dx = qL + r`, koppa signed nearest-anchor
residual. A recovery estimator uses the retained remainder/koppa when the differencing operator annihilates
the level, and reports bracket/inconsistent when rank/nullity says it is not identifiable. Add a second
channel with different mixing (or a nonlinear interaction) only if it changes the span; otherwise it
does not help.

**Cheap prototype scope.** Simulate a differential pressure/encoder/force channel with a buried level
`b`, shared ambient noise, independent noise, and one or two confounders; 200–1000 samples; exact/rational
where possible; sweep `b` from 0 to large, noise levels, and confounder structures (`b` collinear with
`t`, `b` absorbed into gain, `b` in the span of a nuisance). Compare anchored recovery vs
collapsed/differenced baseline. ~400–700 lines.

**Correct baseline.** Collapsed scalar / differenced-only baseline (N2's `b̂=0`; N1's collapsed scalar),
and N5's B2 value-only careful fit as the "careful analyst" control. The baseline is correct on the
identifiable cases; the claim is about the annihilated/confounded cases.

**Falsifiable benchmark.** (a) Recovery of `b` when it is annihilated by differencing, with error → 0
as the remainder/koppa information is sufficient; the collapsed baseline error equals `|b|` (N2's exact
blindness). (b) Bracket contains truth 9/9 in underdetermined cases; no fabricated point. (c)
Inconsistent when prior/data conflict (N5 C8-style). (d) A claim of universal recovery is falsified by
any confounded/in-span case where the baseline and the koppa path both fail; report the identifiability
boundary. (e) No SNR claim in a single-actor noise-dominated regime (N1).

**Dead-end conditions.** If the buried level is not identifiable from the available structure (N2
rank/nullity), the open report is the capability, not a failure. If the sensor's noise floor dominates
and there is one actor, no SNR win (N1) — the claim is representational, not accuracy. If the confounder
is in span (N5 C7), no residual/remainder test sees it — the experiment should show the boundary, not
claim universal. If the telemetry contract cannot carry the stamps (E1/E8), the recovery is a spec, not
a build.

---

### E6 — In-span unmodeled actor: what structure makes it detectable?

**Question.** An unmodeled actor whose signature lies in the span of the modeled regressors leaves no
residual signature (N5 C7: K and B2 both fabricate). What additional structure — a narrower prior, a
cross-actor constraint, a time-series model, a second basis/channel, or a nonlinear interaction — makes
an in-span influence detectable, and where does it fail?

**Builds on.** N5 C6/C7/C8 (outside-basis vs in-span; prior conflict; C7 2SE excludes truth 3/9),
N3 gain/zero gauge aliasing, N4 E4 (`θ=(2,−2)`≡`(0,0)` bit-identical dx, only sum determined), R3's
leave-one-out contradiction check (data-vs-data, not unmodeled-in-span).

**New mechanism.** A "shadow/held-out basis" test plus structure-aware priors/constraints: add a
regressor that is a linear combination of existing ones but with a different time index or nonlinear
interaction; use a prior box narrower than the wide one; add a cross-actor equality/constraint that
fixes the gauge; use a time-series model that distinguishes a static gain from a time-varying leak.
Measure detection rate vs in-span angle and prior width; report the regime where each structure works
and where it fails.

**Cheap prototype scope.** 3–5 actors, 3 regressors `[1,S,u]`, in-span actor `w = a*S + b*u` with
`a,b` swept; add (i) narrow prior, (ii) second channel with different `u` mixing (changes span),
(iii) nonlinear interaction, (iv) cross-actor constraint. 200–500 samples, 50–200 in-span angles;
exact/normal equations; bracket when rank deficient. ~500–800 lines.

**Correct baseline.** N5's K and B2 as-is (both fabricate on C7); a min-norm LS with pseudo-inverse
covariance (N4's baseline, correct on the identifiable projection). The experiment must show the
baseline's failure, not a strawman.

**Falsifiable benchmark.** (a) Detection rate vs in-span angle/prior width; the experiment succeeds if
it catches a stated regime and fails in a stated regime. (b) A claim of universal in-span detection is
falsified by any escaped case. (c) The detected value's bracket contains truth when detection fires,
and the report is inconsistent/bracket when prior conflicts. (d) The second channel only helps if it
changes the span (a channel with the same regressors does not); otherwise no gain — report that.
(e) Gain/zero gauge aliasing: attribution to the actor may survive while the zero/gain split does not
(N3).

**Dead-end conditions.** If detection requires a prior narrower than the parameter range of interest,
the "detection" is prior-driven, not structure-driven — report the prior-width at which it fails. If
the second channel does not change the span, no gain. If the in-span actor is exactly absorbable and no
extra structure exists, the honest result is that the current model class cannot see it; the experiment
then proposes a model-class change (interaction/time-varying/cross-constraint), not a better residual
test. If the only fix is a wider prior, it does not detect; it accepts a wider bracket.

---

### E7 — Co-inductive partial observation in a streaming loop

**Question.** In a streaming robotics loop (sensor stream, incremental map), does partial/productive
observation with per-cell stigma give a usable trade-off at realistic k/N and with per-cell stigma, and
where is the break-even vs eager materialize-N?

**Builds on.** H's lazy cells with stigma (70.3×/12.2× at k=1000/5000 vs N=1M; 5.0× re-observe with
root stamp; 4.44× memory; ~4µs/cell; at k=N eager wins 0.05×), C/F stigma resume, R1's partial scopes
(17/136 bins), R3's map scopes.

**New mechanism.** Lazy scope cells with per-cell stigma and an explicit partial-observation policy
(observe k of N, resume on root stamp), plus a materialize-N eager baseline; measure work/memory/false-
stale at k/N ratios and when the consumer needs the full structure. Distinguish "partial
observation/audit/memory" from "speed" — H's real differential is zero useful work, partial observation,
auditability, and memory, not wall-time.

**Cheap prototype scope.** Synthetic stream N=1M cells, k=100–5000, 300 updates, per-cell stigma;
compare eager materialize-N, memoized-without-stigma (naive stale control), and lazy-with-stigma.
Include a consumer that needs the full structure (materialize) and one that needs a prefix/aggregate.
~300–600 lines.

**Correct baseline.** H's eager materialize-N and naive memoized prefix (stale). Both correct on the
full structure; the comparison is work/memory/useful output, not wall-time.

**Falsifiable benchmark.** Prefixes equal at k<N; at k=N eager must win (H's own 0.05×) — a claim of
speedup at k=N is falsified by H's result. Memory 4.44× less retained structure at the partial setting;
re-observe 5.0× with root stamp; 0 stale resumes on the stigma path and the naive control stale. A
claim of universal speed is falsified by the k=N crossover.

**Dead-end conditions.** If per-cell stigma (~4µs/cell) dominates and the consumer needs most cells, the
mechanism degrades to eager; then the useful scope is partial observation/audit/memory, not speed. If
the consumer needs a full aggregate that requires all cells, lazy observation has no work advantage. If
the root stamp is insufficient for per-scope invalidation, per-cell stamps are required and the cost
rises; report the invalidation granularity.

---

### E8 — 3D/continuous set-resolution hardening

**Question.** Do the S3 capabilities survive (a) 3D axis-aligned plane constraints (not just 2D), (b) 3D
Box×Range (box∩cylinder/cap), (c) learned/continuous inputs where exact rationals are unavailable, and
(d) scale beyond 61×61 — and where must the implementation report bracket/unknown instead of a point?

**Builds on.** S3's exact Box×Range 2D kernel (16/16 lattice, 0 skipped), S1's 3D affine
particular+nullspace, S2's grid cross-check/monotonicity, R3's map scope/nullity model, N1's
floating-point/scale behavior, and the open items (3D plane constraints, exact-rational-only Cap 1,
exponential core enumeration, continuous exactness/learned sets/scaling).

**New mechanism.** A 3D exact constraint kernel for axis-aligned boxes ∩ planes/cylinders/caps, plus an
interval/relaxation fallback for non-rational inputs; a sound approximation that reports uncertainty
rather than a false point; a scale plan with a grid-resolution-aware "determined" definition and an
explicit continuous-exactness boundary.

**Cheap prototype scope.** Synthetic 3D scenes: box∩plane, box∩cylinder/cap, 3D disjunction, 3D
existential projection (free-z / plane-determined-z), and small inconsistent sets with minimal cores.
Exact rational where possible, interval fallback otherwise; compare against a coarse dense grid and
constraint sampling; measure coverage, monotonicity, and where the fallback must report bracket/unknown.
~500–800 lines.

**Correct baseline.** S3's 2D exact kernel and 3D affine particular+nullspace; R3's map/nullity model;
a point-estimate baseline that fabricates a value. The 2D exact kernel is the correct baseline for the
2D cases; the 3D cases have no existing exact kernel, so the brute-force/grid and constraint-sampling
checks are the reference.

**Falsifiable benchmark.** (a) 3D cases match the grid/brute-force reference on the measured set within
grid resolution. (b) Monotonicity holds on 146+ steps. (c) No candidate with residual > tolerance is
accepted. (d) The fallback reports bracket/⊥ rather than a wrong point when exact rationals are
unavailable. (e) A capability failing its grid cross-check, a monotonicity violation, or an out-of-
tolerance candidate falsifies the claim. (f) If grid resolution cannot distinguish the set (thin
features), report the resolution limit rather than claim continuous exactness.

**Dead-end conditions.** If exact 3D arcs/cylinders are intractable beyond small sizes, the fallback
is the deliverable — a sound approximation that reports uncertainty, not a false point. If grid
resolution cannot distinguish the set, the experiment must report the resolution limit. If learned sets
are not exact, label them SPECULATIVE and define the validation boundary (membership/residual within
tolerance) rather than claiming a set. If 3D plane constraints reduce to the 2D kernel by construction
(axis-aligned), report no new geometry and scope the value to the 3D disjunction/projection edges.

---

## 6. Recommended build order and value/composability

| rank | experiment | threads composed | value | composability | main risk / dead-end |
|---|---|---|---|---|---|
| 1 | E1 provenance-audited set resolution | S3 + R3 + N3 | closes the set-not-injective / cause gap and the R3 class-error gap | high: reuses S3 exact kernel + R3 scopes + N3 keys | minimal-core enumeration; attribution needs the stamp channel |
| 2 | E2 existential projection in an incremental estimator | S2/S3 + R2/R3 | directly targets substitution vs projection; applied to maps/plans | high: S3 projection + R3/R2 scopes | projection == substitution when the prior fixes the hidden value; FM exponential in hidden dims |
| 3 | E3 durable stigma / restart-replay runtime engine | C/F/R3 + Lean A10 | integration into a runtime; durability is the open item | high: extends C's engine; Lean A10 semantics | durable cost vs recompute; receipt security claim; commit boundary |
| 4 | E4 full CLSCT + T1 defect fixes | T1/T2 + S1/S3 + N4 | the genuinely-new transform target; fixes known T1 gaps | medium–high: reuses affine algebra + N4 bracketing | may collapse to close-to-variant; needs solver architecture; ⊥/energy claim scope |
| 5 | E5 differential/increment sensor with retained remainder | N1/N2 + N3/N4 + R1/R3 | new sensor/estimator angle; recovers a level differencing annihilates | medium–high: reuses N1/N2 math + N3 provenance | identifiability boundary; no SNR win in single-actor noise; in-span confounder |
| 6 | E6 in-span unmodeled actor detection | N5 C7 + N3 + R3 | attacks the primary falsifier/boundary of the noise panel | medium: reuses N5/N4/N3 and R3's leave-one-out | may be prior-driven or require a model-class change; possible negative result |
| 7 | E7 co-inductive partial observation in a streaming loop | H + C/F + R1/R3 | streaming/runtime integration; memory/audit at partial observation | medium: extends H's lazy cells + stigma | k=N eager wins; per-cell cost; consumer needs full aggregate |
| 8 | E8 3D/continuous set-resolution hardening | S3 + R3 + N1 | practical coverage / gap-closer for 3D, continuous, scaled | medium: extends S3's kernel + R3's model | fallback/approximation; grid resolution limits; axis-aligned reduction |

**Why this order.** E1–E3 are the highest value/composability: they close named attribution/diagnosis
gaps, reuse the exact set kernel and the existing stigma engine, and produce an integrated runtime
prototype. E4 is the highest novelty payoff but the highest risk and dependency on T1 fixes; start it
after E1–E3 or in parallel only if the T1 P2/P3/M2/M3/S3 fixes are already in hand. E5–E8 are
adjacent-domain and gap-closing experiments; E5 is the strongest "new sensor/estimator" angle, E6 is
the primary falsifier probe, E7 is the streaming/runtime angle, and E8 is the practical hardening pass.

**Landscape summary.** The applied threads agree on a durable functional core: retain the remainder /
partial structure, key on kind+taint provenance, validate per sub-scope, re-open boundaries/changed
inputs/⊥, and let only a fully closed result block by default. What is built is a set of convincing
simulation prototypes with honest falsifiers; what is open is the integration and the genuinely-new
transform (CLSCT), durable stigma/restart-replay, continuous/3D exactness, and the in-span unmodeled
boundary. The seams are real: stigma is the shared recompute substrate, retention is the representational
bridge to transform partiality, non-closure is the common four-state vocabulary, and provenance is the
missing injectivity that turns a set into a cause. The experiments above are ordered to compose with
that substrate and to falsify the claims rather than assume them.

**Next actions if this landscape is accepted.** (1) Build E1 on S3's exact kernel + R3 scopes + N3
keys; (2) build E2 on S3 projection + R3/R2 scopes; (3) build E3 by extending C's engine with a journal
and A10-compliant receipts; (4) in parallel, fix T1 P2/P3/M2/M3/S3 and implement CLSCT; (5) use E5–E8 as the adjacent-domain probes, with the stated baselines and dead-end conditions.
