"""Core kappa math library -- public exports.

Consolidates the anchoring state (q, r, kappa), the division anchor, typed zero
provenance, non-closure (four states / brackets / null directions / min-norm),
and retention-vs-collapse into one importable core.
"""
from .anchor import (
    Anchor, div_anchor, division_identity, one_over_zero_dx, zero_over_zero_dx,
    division_identity_at_zero, one_over_zero_injective, kappa_distinguished,
    nonzero_kappa_is_not_collapsed, collapse_recombines_exact,
)
from .zeros import (
    Prov, ZeroSource, INDETERMINATE, resolve_typed, value_key_zero, typed_key_zero,
    signed_zero_value_eq, signed_zero_typed_distinct, reciprocal_signed_zero_edge,
    typed_vs_value_key_conflates,
)
from .nonclosure import (
    ResolutionState, classify_2x2, obs_sum, norm, min_norm_zero_fiber,
    null_direction_invisible, collinear_bracket_not_point, inconsistent_not_bracket,
    four_states_demo,
)
from .retention import (
    SplitMix64, anchor_split, collapse_vs_anchor, rmse, variance,
    first_difference_noise_var, cost_of_discarding, build_increment,
    saturation_demo, collapse_identity_demo,
)

__all__ = [
    "Anchor", "div_anchor", "division_identity", "one_over_zero_dx", "zero_over_zero_dx",
    "division_identity_at_zero", "one_over_zero_injective", "kappa_distinguished",
    "nonzero_kappa_is_not_collapsed", "collapse_recombines_exact",
    "Prov", "ZeroSource", "INDETERMINATE", "resolve_typed", "value_key_zero",
    "typed_key_zero", "signed_zero_value_eq", "signed_zero_typed_distinct",
    "reciprocal_signed_zero_edge", "typed_vs_value_key_conflates",
    "ResolutionState", "classify_2x2", "obs_sum", "norm", "min_norm_zero_fiber",
    "null_direction_invisible", "collinear_bracket_not_point", "inconsistent_not_bracket",
    "four_states_demo",
    "SplitMix64", "anchor_split", "collapse_vs_anchor", "rmse", "variance",
    "first_difference_noise_var", "cost_of_discarding", "build_increment",
    "saturation_demo", "collapse_identity_demo",
]
