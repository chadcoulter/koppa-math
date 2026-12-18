"""Non-closure / not over-correcting: the four states, brackets vs points, and null directions.

Resolution states, by what each contains internally:
  DETERMINED   - the consistent set is a single point (full rank).
  BRACKET      - the consistent set is a proper non-empty set (rank deficiency,
                 consistent); we report the family/null direction and a bracket
                 over a stated parameter range, never a fabricated point.
  INCONSISTENT - the consistent set is empty (the equations contradict); detected
                 by inconsistency (empty), NOT by bracket width.
  UNCONSTRAINED - the consistent set is the whole space (no constraining equation).

Core facts, exact (Fraction) arithmetic:
  * a null direction is invisible to the observation: obs(2,-2) = obs(0,0) = 0,
    so a residual/min-norm test cannot distinguish the true null value from the
    zero -- and min-norm returns (0,0), erasing the true (2,-2) (N4 E4 / N5 C7).
  * a collinear split is a bracket, not a point (same regressor, one DOF).
  * contradiction is emptiness (INCONSISTENT), distinct from a wide bracket
    (BRACKET): emptiness, not width, discriminates.
"""
from __future__ import annotations

from enum import Enum
from fractions import Fraction


class ResolutionState(Enum):
    DETERMINED = "determined"
    BRACKET = "bracket"
    INCONSISTENT = "inconsistent"
    UNCONSTRAINED = "unconstrained"


def _solve_2x2(m, y, bounds):
    """Exact 2x2 linear solve. m = (a0,b0,a1,b1), y=(y0,y1), bounds=(t_lo,t_hi).

    Returns (state, report).  BRACKET reports the null direction and the bracket
    of each coordinate over the free parameter t in bounds (linear, so endpoints).
    """
    a0, b0, a1, b1 = m
    y0, y1 = Fraction(y[0]), Fraction(y[1])
    det = a0 * b1 - a1 * b0
    if det != 0:
        x0 = (y0 * b1 - y1 * b0) / det
        x1 = (a0 * y1 - a1 * y0) / det
        return ResolutionState.DETERMINED, {"solution": (x0, x1)}

    def bracket(u, v):
        return (min(u, v), max(u, v))

    rows = [(a0, b0, y0), (a1, b1, y1)]
    # a row with zero coefficients and a nonzero target is an immediate contradiction
    if any(r[0] == 0 and r[1] == 0 and r[2] != 0 for r in rows):
        return ResolutionState.INCONSISTENT, {"note": "0 = nonzero"}
    nonzero = [r for r in rows if r[0] != 0 or r[1] != 0]
    if not nonzero:
        return ResolutionState.UNCONSTRAINED, {"note": "no constraining equations"}

    def row_proportional(ra, rb, ry, ba, bb, by):
        # row (ra,rb,ry) proportional to base (ba,bb,by) <=> all 2x2 minors vanish
        return (ra * bb - rb * ba == 0
                and ra * by - ry * ba == 0
                and rb * by - ry * bb == 0)

    base = nonzero[0]
    if not all(row_proportional(r[0], r[1], r[2], base[0], base[1], base[2]) for r in nonzero):
        return ResolutionState.INCONSISTENT, {"note": "contradictory equations"}

    # consistent rank 1 -> one DOF -> bracket over the free parameter
    if base[0] != 0:
        free_is_x0 = False
        null_dir = (-base[1], base[0])
    else:
        free_is_x0 = True
        null_dir = (base[1], -base[0])

    def coord(t):
        tf = Fraction(t)
        if free_is_x0:
            x0 = tf
            x1 = (base[2] - base[0] * x0) / base[1]
        else:
            x1 = tf
            x0 = (base[2] - base[1] * x1) / base[0]
        return (x0, x1)

    t_lo, t_hi = Fraction(bounds[0]), Fraction(bounds[1])
    return ResolutionState.BRACKET, {
        "null_direction": null_dir,
        "particular": coord(0),
        "free_parameter": "x1" if not free_is_x0 else "x0",
        "bounds": (t_lo, t_hi),
        "bracket_x0": bracket(coord(t_lo)[0], coord(t_hi)[0]),
        "bracket_x1": bracket(coord(t_lo)[1], coord(t_hi)[1]),
    }


def classify_2x2(m, y, bounds=(0, 1)):
    """Public wrapper: classify a 2x2 system and return (state, report)."""
    return _solve_2x2(m, y, bounds)


# ---- null direction / min-norm erasure (N4 E4 / N5 C7) ----
def obs_sum(v):
    """The observation: sum of the two actor contributions. A null direction
    (1,-1) is annihilated."""
    return v[0] + v[1]


def norm(v):
    return abs(v[0]) + abs(v[1])


def min_norm_zero_fiber():
    """For observation 0, the minimal-norm representative is (0,0) (norm 0).
    The true null value (2,-2) also has observation 0 but norm 4 -- so min-norm
    erases it. Both are invisible to obs_sum; only the norm/anchor distinguishes."""
    true_v = (2, -2)
    min_v = (0, 0)
    return {
        "true": true_v,
        "true_obs": obs_sum(true_v),
        "true_norm": norm(true_v),
        "min_norm_repr": min_v,
        "min_norm_obs": obs_sum(min_v),
        "min_norm_norm": norm(min_v),
        "same_observation": obs_sum(true_v) == obs_sum(min_v),
        "erased": true_v != min_v,
        "erasure_per_component": (true_v[0] - min_v[0], true_v[1] - min_v[1]),
        "invisible_to_residual": True,
    }


def null_direction_invisible():
    """The null direction (1,-1) maps to 0, same as the zero, so the observation
    cannot distinguish the true null value from the zero."""
    nul = (1, -1)
    zero = (0, 0)
    return {
        "null_direction": nul,
        "null_obs": obs_sum(nul),
        "zero_obs": obs_sum(zero),
        "indistinguishable_by_observation": obs_sum(nul) == obs_sum(zero),
        "null_nonzero": nul != zero,
    }


def collinear_bracket_not_point():
    """Same regressor for both actors (collinear): one DOF -> bracket, not point.
    Example: 2 actors, observation x0 + x1 = 1 (identical unit regressors), and
    a physical bound x0 in [0,1]. The split is not identified; the bracket is
    x0 in [0,1], x1 = 1 - x0."""
    state, report = classify_2x2((1, 1, 1, 1), (1, 1), bounds=(0, 1))
    return {"state": state.value, "report": {k: (str(v) if not isinstance(v, tuple) else v) for k, v in report.items()}}


def inconsistent_not_bracket():
    """Contradiction 0 = 1 is INCONSISTENT (empty), not a wide bracket."""
    state, report = classify_2x2((1, 0, 0, 0), (1, 1), bounds=(0, 1))
    return {"state": state.value, "note": report.get("note")}


def four_states_demo():
    return {
        "determined": classify_2x2((1, 0, 0, 1), (2, 3), bounds=(0, 1))[0].value,
        "bracket": classify_2x2((1, 1, 1, 1), (1, 1), bounds=(0, 1))[0].value,
        "inconsistent": classify_2x2((1, 0, 0, 0), (1, 1), bounds=(0, 1))[0].value,
        "unconstrained": classify_2x2((0, 0, 0, 0), (0, 0), bounds=(0, 1))[0].value,
    }


__all__ = [
    "ResolutionState", "classify_2x2", "obs_sum", "norm", "min_norm_zero_fiber",
    "null_direction_invisible", "collinear_bracket_not_point", "inconsistent_not_bracket",
    "four_states_demo",
]
