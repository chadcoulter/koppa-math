"""Shared kappa-core wiring for the N-panel seats/runtime.

Every seat/runtime that needs the anchor / typed-zero-provenance / non-closure
primitives imports THIS module instead of re-deriving them.  Behind the
wrappers is the verified core (kappa_core/ 36/36 checks +
lean/KappaCore.lean 27 kernel-checked theorems).  The shaped
``anchor_split`` adapters are numerically identical to the seats' previous
local implementations (verified: 0 mismatches on signed zeros, tie cases, and
representative differentials), so wiring them in is behavior-preserving.

Shapes
------
anchor_split(x, L=1.0)            -> (q, r, kappa, r_sign, zero_kind)   # N5 shape
anchor_split_frac(value, d)       -> (q, r, kf, kc, tie)               # N1 shape (floats)

All other primitives are re-exported from kappa_core (retention / zeros /
nonclosure) so seats call the shared core directly.
"""
from __future__ import annotations

import math
import os
import sys

# walk up to the repo root (which holds kappa_core) and import it
_here = os.path.dirname(os.path.abspath(__file__))
_root = _here
for _ in range(8):
    if os.path.isdir(os.path.join(_root, "kappa_core")):
        break
    _parent = os.path.dirname(_root)
    if _parent == _root:
        break
    _root = _parent
if _root not in sys.path:
    sys.path.insert(0, _root)

from kappa_core.retention import (  # noqa: E402
    anchor_split as _core_anchor_split, collapse_vs_anchor, cost_of_discarding,
    rmse as core_rmse, variance, first_difference_noise_var, SplitMix64,
)
from kappa_core.zeros import (  # noqa: E402
    typed_key_zero, signed_zero_typed_distinct, resolve_typed, Prov, ZeroSource,
    INDETERMINATE,
)
from kappa_core.nonclosure import (  # noqa: E402
    min_norm_zero_fiber, null_direction_invisible, classify_2x2, ResolutionState,
    obs_sum, four_states_demo,
)

__all__ = [
    "anchor_split", "anchor_split_frac",
    "collapse_vs_anchor", "cost_of_discarding", "core_rmse", "variance",
    "first_difference_noise_var", "SplitMix64",
    "typed_key_zero", "signed_zero_typed_distinct", "resolve_typed", "Prov",
    "ZeroSource", "INDETERMINATE",
    "min_norm_zero_fiber", "null_direction_invisible", "classify_2x2",
    "ResolutionState", "obs_sum", "four_states_demo",
]


def anchor_split(x, L=1.0):
    """(q, r, kappa, r_sign, zero_kind) via kappa_core.retention.anchor_split.

    q = floor(x/L); r in [0, L); kappa = signed nearest-anchor residual (floor
    side if r <= L/2 else ceil side; tie -> floor).  r_sign / zero_kind from the
    sign of x (kappa_core.zeros distinguishes +0.0 / -0.0 by sign bit).
    """
    q, r, kf, kc, tie = _core_anchor_split(x, L)
    r = float(r)
    kappa = float(kf) if (tie or r <= L / 2.0) else float(kc)
    if r == 0.0:
        r_sign = -1.0 if (signed_zero_typed_distinct(x, 0.0)
                          and math.copysign(1.0, x) < 0) else 1.0
        zero_kind = "negative_zero" if r_sign < 0 else "positive_zero"
    else:
        r_sign = 1.0
        zero_kind = "nonzero"
    return int(q), r, kappa, r_sign, zero_kind


def anchor_split_frac(value, d):
    """(q, r, kf, kc, tie) via kappa_core.retention.anchor_split, floats.

    Matches the seats' previous local (q, r, r, r-d, tie) shape: kf = r,
    kc = r - d.
    """
    q, r, kf, kc, tie = _core_anchor_split(value, d)
    r = float(r)
    return int(q), r, r, r - float(d), bool(tie)
