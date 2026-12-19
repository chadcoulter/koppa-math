#!/usr/bin/env python3
"""Generate vectors/edge.json: edge cases around the core, expectations from the
(fixed) kappa_core. Added to the manifest so all five runners exercise them.

Covers: division by zero / floor-division negatives, anchor_split ties and
negatives, all four classify states including the corrected rank-1 bracket and a
free-x0 bracket, contradictory-y inconsistency, signed-zero edges, and float
edges (variance/rmse with n<2, short first-difference, sigma=0, T=1).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # repo root
from vectors.runner_python.run import run_op  # noqa: E402  (uses fixed kappa_core)

# (op, args) edge cases. d != 0 for anchor_split*/collapse* (divisor zero is
# covered separately by div_anchor/one_over_zero_dx).
CASES = [
    # ---- anchor: division by zero + floor-division negatives ----
    ("div_anchor", [0, 1]), ("div_anchor", [5, 0]), ("div_anchor", [-7, 3]),
    ("div_anchor", [7, -3]), ("div_anchor", [-7, -3]), ("div_anchor", [0, 0]),
    ("div_anchor", [123, 10]), ("div_anchor", [-123, 10]),
    ("division_identity", [-7, 3]), ("division_identity", [7, -3]),
    ("division_identity", [5, 0]), ("division_identity", [-5, 0]),
    ("one_over_zero_dx", [-5, 0]), ("one_over_zero_dx", [3, 1]), ("one_over_zero_dx", [0, 2]),
    ("zero_over_zero_dx", [0]), ("zero_over_zero_dx", [1]),
    ("division_identity_at_zero", [-5]), ("division_identity_at_zero", [0]),
    ("one_over_zero_injective", [-4, -4, 0]), ("one_over_zero_injective", [3, 4, 0]),
    ("kappa_distinguished", [0, 0, 0, 0]), ("kappa_distinguished", [0, 0, 0, 1]),
    ("nonzero_kappa_is_not_collapsed", [0, 0, 0]), ("nonzero_kappa_is_not_collapsed", [1, 2, 3]),
    ("collapse_recombines_exact", [-20, 1]), ("collapse_recombines_exact", [7, -3]),
    ("collapse_recombines_exact", [5, 0]),
    # ---- anchor_split: ties, negatives, exact multiples ----
    ("anchor_split", [1, 1, 2, 1]),      # tie: 1/2
    ("anchor_split", [-1, 1, 2, 1]),     # negative v, tie
    ("anchor_split", [3, 2, 1, 1]),      # tie: 1/2
    ("anchor_split", [4, 2, 2, 1]),      # exact multiple, r=0
    ("anchor_split", [-4, 2, 2, 1]),     # negative exact multiple
    ("anchor_split", [1, 3, 1, 2]),      # non-tie
    ("anchor_split_recombines", [1, 1, 2, 1]),
    ("anchor_split_recombines", [-1, 1, 2, 1]),
    ("anchor_split_recombines", [3, 2, 1, 1]),
    ("anchor_split_recombines", [5, 1, 2, 1]),
    # ---- zeros ----
    ("resolve_typed", ["nonzero", -2, 4]),
    ("resolve_typed", ["none", 5, -1]),
    ("typed_key_zero", ["intrinsic"]),
    ("typed_key_zero", ["inherited_independent"]),
    ("typed_vs_value_key_conflates", ["intrinsic", "intrinsic"]),
    ("typed_vs_value_key_conflates", ["intrinsic", "inherited_shared"]),
    ("sz_value_key", [-3, True]),
    ("sz_typed_key", [-3, True]),
    ("signed_zero_value_eq", [0, False, 0, True]),
    ("signed_zero_value_eq", [0, False, 5, False]),
    ("signed_zero_typed_distinct", [0, False, 0, True]),
    ("signed_zero_typed_distinct", [0, False, 5, False]),
    ("recip_zero_sign", [True]),
    ("recip_zero_distinguishes_signed", [True, True]),
    # ---- nonclosure: all states, negatives, free-x0, contradictory-y ----
    ("classify_2x2", [-1, -2, -2, -4, -3, -6, -1, 2]),  # consistent rank-1 (neg) -> bracket
    ("classify_2x2", [1, 0, 1, 0, 1, 2, 0, 1]),          # contradictory y -> inconsistent
    ("classify_2x2", [0, 1, 0, 2, 3, 6, -1, 2]),          # free-x0 bracket
    ("classify_2x2", [2, 0, 0, 2, 4, 6, 0, 1]),           # determined (neg-free)
    ("classify_2x2", [-2, 0, 0, -2, -4, -6, -1, 1]),      # determined neg
    ("classify_2x2", [1, 2, 2, 4, 3, 6, -1, 2]),          # the fixed bracket_neg
    ("classify_2x2", [1, 0, 0, 0, 1, 1, 0, 1]),           # 0=nonzero inconsistent
    ("classify_2x2", [0, 0, 0, 0, 0, 0, 0, 1]),           # unconstrained
    ("min_norm_zero_fiber", []),
    ("null_direction_invisible", []),
    ("four_states_demo", []),
    # ---- retention float edges ----
    ("variance", [[]]),
    ("variance", [[5.0]]),
    ("variance", [[1.0, 2.0, 3.0, 4.0]]),
    ("rmse", [[1.0, 2.0, 3.0], [1.0, 2.0, 3.0]]),
    ("rmse", [[1.0, 2.0, 3.0, 4.0], [1.0, 2.0]]),         # unequal lengths (min)
    ("first_difference_noise_var", [[1.0, 2.0, 3.0, 4.0]]),
    ("first_difference_noise_var", [[5.0]]),               # <2 diffs -> 0
    ("build_increment", [1, 1, 0.5]),                      # T=1
    ("build_increment", [0, 1, 0.5]),                      # T=0 -> []
    ("collapse_vs_anchor", [[-1.5, 0.0, 2.5], 0.25]),
    ("collapse_vs_anchor", [[0.37, -1.2, 2.5], 0.25]),
    ("cost_of_discarding", [[-1.5, 0.0, 2.5], [0.0, 0.0, 0.0], 0.25]),
    ("collapse_identity_demo", [-1.5, 0.0, 2.5, 0.25]),     # flat: values..., d
    ("saturation_demo", [64, 3, 0.25, 0.0, 0.5]),           # sigma=0 included
]


def main():
    out_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # vectors/ (parent of tools/)
    cases = []
    for i, (op, args) in enumerate(CASES):
        got = run_op(op, args)
        cases.append({"id": f"edge.{op}_{i}", "op": op, "args": args,
                      "expect": got, "tol": 1e-9})
    # exact-rational cases should be tol-free; set tol 0 for non-float ops
    float_ops = {"variance", "rmse", "first_difference_noise_var", "build_increment",
                 "collapse_vs_anchor", "cost_of_discarding", "collapse_identity_demo",
                 "saturation_demo"}
    for c in cases:
        if c["op"] not in float_ops:
            c["tol"] = 0
    with open(os.path.join(out_dir, "edge.json"), "w") as f:
        json.dump(cases, f, indent=1, sort_keys=True, default=str)
    print(f"wrote edge.json: {len(cases)} cases")


if __name__ == "__main__":
    main()
