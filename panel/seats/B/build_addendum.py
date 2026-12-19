#!/usr/bin/env python3
"""Build nonclosure_addendum.json from the prior seat B results and the addendum probe.

Run:  python3 build_addendum.py
Reads: seat_B_results.json (prior, kept), nonclosure_probe_results.json (this addendum)
Writes: nonclosure_addendum.json (8 required keys + nonclosure/prior/blockers sections)
"""
import json

prior = json.load(open("seat_B_results.json"))
probe = json.load(open("nonclosure_probe_results.json"))

doc = {
  "application": (
    "Non-closure addendum for deferred exact ratios: what 'open' means operationally, "
    "whether closure is ever required or only local/optional, and how a PARTIALLY CLOSED "
    "result is captured by a stigma (scope, closed value/receipt, epoch, dependencies) so "
    "recomputation can reuse valid sub-results and re-open stale ones without mistaking "
    "partial for full closure or losing the stigma. The representation is the seat B anchor "
    "(a,b,kappa) standing for b/a when a != 0, with a == 0 the open boundary 0dx that RETAINS "
    "the remainder b; division is deferred and total; a time/dynamics shift is O(1) "
    "(r' - r = (a*db - da*b)/(a*(a+da))). This addendum adds the boundary-participation bit "
    "tb (openness preservation) and the stigma for partial closure."
  ),
  "end_user": (
    "Numerical/scientific computing engineer building streaming normalizers, gains, scale "
    "factors and running averages whose denominator can hit zero, and who needs to recompute "
    "under a time shift or parameter change without silently turning an open boundary into a "
    "finite number or losing partial progress."
  ),
  "use_cases": [
    "Streaming normalization where a running denominator can reach 0: the anchor must stay open, keep its remainder, and never be silently replaced by a finite value (the shipped algebra did this on 62/500 boundary expressions via addition).",
    "Incremental recomputation under a time shift: O(1) per step vs O(k) replay (prior 190.13x at k=800), with any prefix a valid checkpoint (0..6000 in the addendum).",
    "Checkpoint/resume with partial progress: a stigma records which sub-scopes are closed, to what value, at what epoch, and on what dependencies, so recomputation reuses valid scopes and re-opens stale ones instead of restarting or trusting stale values.",
    "Exact ordering/comparison of deferred ratios where float64 ties or reverses near-equal values (prior: 17/60 positions displaced).",
    "Systems that must expose a scalar only at the edge (display, JSON number, external merge): closure is a local, optional, non-destructive consumer step, not an algebra requirement."
  ],
  "baseline": (
    "Correct baselines, not strawmen: (1) the seat B deferred algebra (a,b) vs recompute-from-scratch "
    "integer pairs with one gcd per query, and Fraction recompute-from-scratch that reduces every step "
    "(prior B1, identical answers); (2) float64 ordering as the incorrect-but-fast contrast (prior B2); "
    "O(k) replay-from-anchor vs O(1) incremental shift (prior B3b). For the addendum: the NAIVE (a,b) "
    "algebra vs the FLAGGED (a,b,tb) algebra vs a COLLAPSED sentinel, against a structural oracle "
    "('any node has a == 0 denominator'); an EAGER 'resolve and replace the object' design as the "
    "anti-pattern control; and a stigma reported as FULL when only partial, plus a dropped stigma, "
    "as stigma anti-pattern controls."
  ),
  "measured": {
    "prior_seat_B_kept": {
      "delta_identity": {"cases": 2000, "skipped_boundary": 34, "mismatches": 0,
                        "division_bad": 0, "retention_violations": 0},
      "accumulation_vs_scratch": [
        {"k": 20, "fold_speedup_vs_scratch": 46.9, "total_speedup_vs_scratch": 0.9, "total_speedup_vs_fraction": 2.08},
        {"k": 50, "fold_speedup_vs_scratch": 187.6, "total_speedup_vs_scratch": 1.54, "total_speedup_vs_fraction": 3.31},
        {"k": 100, "fold_speedup_vs_scratch": 190.7, "total_speedup_vs_scratch": 1.22, "total_speedup_vs_fraction": 3.01},
        {"k": 200, "fold_speedup_vs_scratch": 144.9, "total_speedup_vs_scratch": 1.34, "total_speedup_vs_fraction": 3.29}
      ],
      "ordering_vs_float64": {"values": 60, "float64_displaced_positions": 17,
                            "antisymmetry_violations": 0, "transitivity_violations": 0,
                            "exact_compare_ns": 613.3, "float_compare_ns": 286.8},
      "shift_vs_replay": [
        {"k": 50, "total_ratio": 12.78}, {"k": 200, "total_ratio": 40.3}, {"k": 800, "total_ratio": 190.13}
      ],
      "lean": {"file": "DeferredAnchor.lean", "theorems": 10, "sorry": False},
      "controls_fired": 5
    },
    "nonclosure_addendum_probe": {
      "runtime_seconds": probe["runtime_seconds"],
      "checks_passed": probe["checks"],
      "controls_fired": len(probe["controls"]),
      "P1_naive_silent_closure": {
        "trees": probe["p1"]["trees"],
        "naive_silent_closures": probe["p1"]["naive_silent_closures"],
        "naive_silent_closure_rate": probe["p1"]["naive_silent_closure_rate"],
        "flagged_tb_mismatches_vs_structural_oracle": probe["p1"]["flagged_tb_mismatches"],
        "flagged_silent_closures": probe["p1"]["flagged_silent_closures"],
        "finite_trees": probe["p1"]["finite_trees"],
        "naive_flagged_agree_when_finite": probe["p1"]["naive_flagged_agree_when_finite"],
        "finding": "the shipped (a,b) algebra is total but NOT open-preserving: addition of an anchor operand to a finite operand yields a resolvable pair and drops the boundary on 62/500 (12.4%) boundary trees; multiplication is boundary-conservative"
      },
      "P2_resolution_is_local_optional_non_destructive": {
        "steps": probe["p2"]["steps"],
        "injected_resolutions": probe["p2"]["injected_resolutions"],
        "final_identical_with_and_without_resolution": probe["p2"]["final_identical_with_and_without_resolution"],
        "eager_design_differs": probe["p2"]["eager_design_differs"],
        "finding": "10 explicit closures injected mid-pipeline leave the final deferred pair identical; the eager replace-on-resolve design diverges, so closure is local and non-destructive when it does not consume the object"
      },
      "P3_closure_surface": {
        "algebra_ops": probe["p3"]["algebra_ops"],
        "algebra_ops_needing_resolution": probe["p3"]["algebra_ops_needing_resolution"],
        "scalar_consumers": probe["p3"]["scalar_consumers"],
        "scalar_consumers_requiring_resolution": probe["p3"]["scalar_consumers_requiring_resolution"],
        "finding": "0/4 algebra ops need a scalar (all total on an anchor); 3/3 scalar consumers do"
      },
      "P4_productive_prefixes": {
        "k": probe["p4"]["k"],
        "observed_prefix_len": probe["p4"]["observed_prefix_len"],
        "checkpoint_prefixes": probe["p4"]["checkpoint_prefixes"],
        "all_prefix_resumes_equal": probe["p4"]["all_prefix_resumes_equal"],
        "finding": "an infinite lazy shift chain yields valid states at every finite prefix; checkpoints at 0,1,2,5,50,150,300,6000 all resume to the same final state; stopping early is observable"
      },
      "P5_boundary_round_trip": {
        "round_trips": probe["p5"]["round_trips"], "of": probe["p5"]["of"],
        "collapsed_failures": probe["p5"]["collapsed_failures"],
        "finding": "leaving 0dx and re-entering returns (0,n) exactly 1000/1000; the collapsed sentinel fails 1000/1000, so openness includes the retained remainder and reversibility"
      },
      "P6_partial_closure_and_stigma": {
        "inner_value": probe["p6"]["inner_value"],
        "root": probe["p6"]["root"],
        "scenarioA_shift_unrelated_leaf": probe["p6"]["scenarioA"],
        "scenarioB_shift_inside_closed_scope": probe["p6"]["scenarioB"],
        "scenarioC_buggy_full_stigma": probe["p6"]["scenarioC_buggy_full"],
        "scenarioD_dropped_stigma": probe["p6"]["scenarioD_dropped_stigma"],
        "scenarioE_full_stigma_reopened": probe["p6"]["scenarioE_full_stigma_reopened"],
        "anchor_open_not_closed": probe["p6"]["anchor_open_not_closed"],
        "stigma_partial_not_full": probe["p6"]["stigma_partial_not_full"],
        "finding": "stigma reuse/reopen decisions are correct (A: 1 reused/0 reopened/0 stale; B: 0/1/0) and the root matches the reference in every scenario; a stigma reported FULL reuses the stale inner (stale 1, inner 8/15 vs fresh 4/9) while the root remainder coincidentally stays 504, so the stigma must be validated per sub-scope; dropping the stigma stays correct but reuses 0 (progress lost); even a full stigma reopens on shift (1 reopened, root correct)"
      }
    }
  },
  "demo_path": "/home/ccoulter/.hermes/cache/scratch/koppa-panel/seats/B/nonclosure_probe.py",
  "bottom_line": (
    "Non-closure does not weaken the seat B result; it adds a correctness condition the prior framing "
    "did not state: the deferred algebra must preserve openness, not merely be total. The shipped (a,b) "
    "algebra is total but silently closes 62/500 (12.4%) boundary expressions through addition; adding "
    "the tb bit gives 0 mismatches against a structural oracle, 0 silent closures, and identical pairs "
    "on all 132 finite trees, at the cost of one boolean. Closure is never required by the algebra "
    "(0/4 ops need a scalar) and only by scalar consumers (3/3); it is local, optional and "
    "non-destructive (10 injected closures leave the final pair identical; the eager replace design "
    "diverges). Openness is observable without resolution, stable under the algebra (tb monotone, Lean), "
    "reversible (1000/1000 boundary round trips; the collapsed sentinel fails 1000/1000) and productive "
    "(9 lazy states match; checkpoints 0..6000 all resume). A partially closed result is carried by a "
    "stigma recording each closed sub-scope's value, epoch and dependencies plus the open scopes: reuse "
    "is 1/0/0 when an unrelated scope moves and 0/1/0 when a dependency moves, and a stigma wrongly "
    "reported FULL reuses a stale sub-scope (the root remainder can mask it at 504). Prior numbers are "
    "unchanged: 0 mismatches on 1966 resolvable delta cases, 0/2000 division failures, 0/500 retention "
    "violations, 144.9-190.7x fold speedup, 17/60 float64 ordering displacements, and 190.13x shift vs "
    "replay at k=800."
  ),
  "falsifier": {
    "checks_that_can_fail": [
      "P1_flagged_tb_matches_structural_oracle", "P1_naive_silent_closure_is_real",
      "P1_flagged_zero_silent_closure", "P1_naive_vs_flagged_agree_when_finite",
      "P2_resolve_injected_is_non_destructive", "P2_eager_replace_differs",
      "P2_resolution_never_raises", "P2_resolve_is_pure_and_idempotent_in_value",
      "P3_algebra_ops_total_on_boundary_need_no_resolution",
      "P3_scalar_consumers_require_resolution_3_of_3",
      "P4_infinite_chain_prefixes_match_finite_reference",
      "P4_checkpoint_at_any_prefix_resumes_to_same_state", "P4_stop_early_is_observable",
      "P4_far_state_from_lazy_stream", "P5_boundary_round_trip_exact",
      "P5_collapsed_sentinel_fails_round_trip", "P6_setup_inner_finite_root_anchor",
      "P6_stigma_partial_not_full", "P6_anchor_recorded_open_not_closed",
      "P6_reuse_unaffected_scope", "P6_reuse_returns_closed_inner",
      "P6_reuse_matches_reference", "P6_anchor_stays_open_with_remainder",
      "P6_reopen_shifted_subscope", "P6_reopen_matches_reference",
      "P6_root_anchor_can_mask_subscope_staleness",
      "P6_stigma_as_full_closes_reopening_wrong", "P6_dropped_stigma_correct_but_no_reuse",
      "P6_full_closure_is_re_openable"
    ],
    "controls_that_must_fire": [c["name"] for c in probe["controls"]],
    "controls_fired": len(probe["controls"]),
    "lean_checks": {
      "file": "NonclosureAnchor.lean",
      "theorems": 15,
      "exit": 0,
      "sorry": False,
      "axioms_sampled": "tb_mul_mono: propext/Classical.choice/Quot.sound; naive_add_can_silently_close, stigma_is_partial_not_full, reopening_a_stale_scope_opens_and_bumps_epoch: none",
      "what_would_falsify": "any theorem failing to compile, any #print axioms showing sorryAx, or a checked invariant that does not hold (e.g. tb not monotone, naive add not silently closable, stigma not partial, reopen not opening/bumping)"
    },
    "note": (
      "Each check is a property that could fail; each control is a known-bad variant that must violate "
      "the same property, so a check that passes vacuously is caught. Exit code is nonzero if any check "
      "fails or any control fails to fire. If the naive silent-closure count were 0, or the flagged tb "
      "mismatched the oracle, or a stale reopen did not change the value, the addendum's central claim "
      "would be falsified and K1/K2/K5 would fail to fire."
    )
  },
  "nonclosure": {
    "question_is_closure_required_or_local_optional": {
      "answer": "Closure is required only by consumers whose type demands a scalar (3/3 scalar consumers); the deferred algebra never requires it (0/4 ops) and can stay open indefinitely. It is local and optional, and when it is local it is non-destructive (10 injected closures, final pair identical). The eager replace-on-resolve design is the anti-pattern: it consumes the object and diverges.",
      "evidence": {"algebra_ops": 4, "algebra_ops_needing_resolution": 0,
                  "scalar_consumers": 3, "scalar_consumers_requiring_resolution": 3,
                  "injected_resolutions": 10, "final_identical": True,
                  "eager_differs": True}
    },
    "what_open_means_operationally": {
      "answer": "An object is open when it can be observed and acted on without resolution (compare, shift, compose, checkpoint), when openness is preserved by the algebra (tb monotone), when it is reversible (leave 0dx and return to (0,n) exactly), when it is productive (valid states at every finite prefix, any checkpoint resumes), and when no operation silently converts it to a scalar. 'Open' is not 'never resolved': it is 'not closed without an explicit, recorded event'.",
      "evidence": {"algebra_ops_total_on_anchor": 4, "silent_closure_naive": 62,
                  "silent_closure_flagged": 0, "round_trips_exact": "1000/1000",
                  "collapsed_failures": "1000/1000", "lazy_prefixes_matched": 9,
                  "checkpoints_resuming_equal": 8},
      "kappa_reading": "kappa is the open-boundary datum (the retained remainder / zero-denominator provenance), transported with the object, not a certificate consumed by a closure. The set-calculus e receipt is at most a local provenance/open-anchor receipt under non-closure, not a global closure certificate."
    },
    "does_the_result_get_stronger_or_different": {
      "answer": "Yes: it gains a stated correctness condition (openness preservation), a measured failure of the naive algebra against it (12.4% silent closures via addition; multiplication is boundary-conservative), a cheap one-boolean fix with identical behavior when there is no boundary, a measured closure surface (0/4 vs 3/3), productive-prefix semantics with no terminal state (checkpoints to 6000), and a stigma protocol for partial closure with reuse/reopen decisions and a per-scope validation rule. Prior measured numbers are unchanged.",
      "prior_numbers_unchanged": ["0 mismatches / 1966 resolvable delta cases", "0/2000 division failures",
                                 "0/500 retention violations", "144.9-190.7x fold speedup",
                                 "17/60 float64 displacements", "190.13x shift vs replay at k=800",
                                 "10 prior Lean theorems, clean"]
    },
    "stigma_partial_closure": {
      "definition": "A stigma is the record of partial closure: one entry per CLOSED sub-scope {id, value, pair at closure, epoch, deps (the leaves/quantities it depends on), faithful} plus the list of scopes that are still OPEN. An anchor is recorded with closed=false and no value: it is open, not a closure. A stigma is partial if anything is open; full only if every scope is closed with a value.",
      "why_it_matters": "Recomputation must not mistake partial for full (that blocks re-opening and serves a stale value) nor lose the stigma (that is correct but reuses 0, losing progress). Staleness is dependency-based: an unrelated scope moving does not invalidate a closed sub-scope; a dependency moving re-opens it and bumps its epoch.",
      "measured": {
        "setup": "inner = L1*L2 = 8/15 closed at epoch 0; root = inner * 0dx(0,7) * 9/2 = anchor (0,504), open",
        "A_shift_unrelated_leaf_L4": {"reused": 1, "reopened": 0, "stale": 0, "root_correct": True,
                                    "note": "inner reused as the closed 8/15; root still anchor 0,504"},
        "B_shift_dependency_L2": {"reused": 0, "reopened": 1, "stale": 0, "root_correct": True,
                                 "note": "inner reopened and fresh 4/9; root matches reference"},
        "C_buggy_full_stigma": {"stale": 1, "inner_correct": False, "root_correct": True,
                               "note": "reuses stale 8/15; root remainder coincidentally 504, so a root-only check misses it"},
        "D_dropped_stigma": {"reused": 0, "root_correct": True,
                            "note": "correct by recomputation but zero reuse: partial progress lost"},
        "E_full_stigma_on_shift": {"reopened": 1, "root_correct": True,
                                 "note": "even full=true is re-openable; the flag must not drive behavior"}
      },
      "per_scope_validation_rule": "Validate the stigma per sub-scope (compare the inner/scope value), not only at the root: at a total anchor the remainder can coincide across different inner values (504 either way), so a root-only check passes while a stale sub-scope is reused.",
      "lean": {
        "file": "NonclosureAnchor.lean",
        "model": "Scope{id, value, epoch, deps, closed}; stale by deps; isPartial/isFull; reopenOne (opens + bumps epoch when stale, keeps when fresh)",
        "theorems": ["stigma_is_partial_not_full", "anchor_recorded_open_not_closed",
                   "shifting_an_unrelated_scope_does_not_invalidate_inner",
                   "shifting_a_dependency_does_invalidate_inner",
                   "reopening_a_stale_scope_opens_and_bumps_epoch",
                   "reopening_a_fresh_scope_is_identity",
                   "tb_mul_mono", "tb_add_mono", "tb_shift_mono",
                   "mul_boundary_conservative", "naive_add_can_silently_close",
                   "flagged_add_records_boundary",
                   "reopenOne_opens_when_stale", "reopenOne_bumps_epoch_when_stale",
                   "reopenOne_keeps_when_fresh"],
        "exit": 0, "sorry": False
      }
    },
    "artifacts": {
      "probe": "nonclosure_probe.py (exit 0; 29 checks; 6/6 controls)",
      "probe_results": "nonclosure_probe_results.json",
      "lean": "NonclosureAnchor.lean (exit 0; 15 theorems; no sorry)",
      "prior_kept": ["deferred_exact.py", "DeferredAnchor.lean", "seat_B_results.json", "APPLICATION_NOTE.md"],
      "note": "Prior artifacts were not modified or redone; the addendum is additive."
    }
  },
  "blockers_workarounds": [
    {"blocker": "kappa has no formal type (prior gap, unchanged).",
     "workaround": "The addendum models the boundary datum as the retained remainder plus tb, and the stigma value as an Int-encoded closed value with String deps; a typed Fraction/receipt and a typed kappa remain a future Lean extension, not claimed here."},
    {"blocker": "Stigma dependency sets are explicit by construction, not inferred from a program dependence graph.",
     "workaround": "The probe records deps per closed scope by hand (L1,L2 for inner) and proves the reuse/reopen decisions; automatic dependency inference is the next instrument, not claimed."},
    {"blocker": "The tb oracle is empirical (500 trees vs a structural 'any node a==0' oracle), not a formal semantics.",
     "workaround": "Lean proves the propagation laws (tb monotone, mul boundary-conservative, naive add silently closes) and the concrete stigma/reopen cases; the empirical oracle validates the flagged implementation on 500 trees with 0 mismatches."},
    {"blocker": "Simulation only; no hardware or speed claims.",
     "workaround": "The probe's runtime is a probe runtime, not a performance claim; all prior performance numbers stay in the deferred/fold/replay measurements, and the addendum's contributions are correctness and protocol, not throughput."}
  ],
  "runtime_seconds": probe["runtime_seconds"]
}

with open("nonclosure_addendum.json", "w") as fh:
    json.dump(doc, fh, indent=2)
print("wrote nonclosure_addendum.json")
print("top-level keys:", list(doc))
print("checks:", probe["checks"], "controls:", len(probe["controls"]),
      "runtime:", probe["runtime_seconds"])