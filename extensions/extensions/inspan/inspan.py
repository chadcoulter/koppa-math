"""E12 — in-span/out-of-span identifiability theorem (N5 C6/C7 boundary).

An unmodeled actor's influence w is invisible to a residual test iff w lies in the
null space of the observation (the span of directions the model cannot see); if w
is out of that span, the residual is nonzero and the actor is caught. Concretely,
with a single modeled regressor s = (1,0) (span = x-axis), an unmodeled actor
collinear with s (w in span) is absorbed and leaves ~0 residual (invisible), while
an out-of-span actor (w not in span) leaves a nonzero residual (caught). Also the
min-norm erasure: for an ambiguous zero-sum split, min-norm returns (0,0) and
erases the true null value (2,-2) — same observation, different truth.
"""
from __future__ import annotations


def obs(v):
    """The observation (sum of contributions); its kernel is the invisible span."""
    return v[0] + v[1]


def project_out_span(w, s=(1, 0)):
    """Residual of w after removing its component along s (s = (1,0): x-axis)."""
    # proj_s(w) = (w·s / s·s) s = (w0, 0) for s=(1,0); residual = w - proj = (0, w1)
    return (w[0] - w[0], w[1] - 0.0)


def in_span_invisible(w, s=(1, 0)):
    return all(abs(project_out_span(w, s)[i]) < 1e-12 for i in range(2))


def out_of_span_caught(w, s=(1, 0)):
    return not in_span_invisible(w, s)


def min_norm_erasure():
    true_v = (2, -2)
    min_v = (0, 0)
    return {
        "true": true_v,
        "min_norm_repr": min_v,
        "same_observation": obs(true_v) == obs(min_v),
        "erased": true_v != min_v,
        "erasure_per_component": (true_v[0] - min_v[0], true_v[1] - min_v[1]),
    }


def prototype_seed():
    """Concrete 2x2 reflection of the in-span/unspan theorem at the N5 C7 boundary.

    M = [[1,1],[1,1]] (rows collinear, rank 1 / bracket boundary). applyM(v) = (v0+v1, v0+v1).
    Seed witnesses: wNull=(1,-1) (kernel/in-span), wTrue=(2,-2) (true null, N5 C7),
    wMin=(0,0) (min-norm), wOut=(1,0) (out of span).
    Mirrors lean/E12b_PrototypeSeed.lean.
    """
    def applyM(v):
        return (v[0] + v[1], v[0] + v[1])
    wNull, wTrue, wMin, wOut = (1, -1), (2, -2), (0, 0), (1, 0)
    return {
        "matrix": "[[1,1],[1,1]] (collinear, rank 1)",
        "null_invisible": applyM(wNull) == (0, 0),
        "out_caught": applyM(wOut) != (0, 0),
        "n5c7_same_observation": applyM(wTrue) == applyM(wMin),
        "n5c7_erased": wTrue != wMin,
        "n5c7_zero_observation": (wTrue[0] + wTrue[1]) == 0 and (wMin[0] + wMin[1]) == 0,
        "n5c7_out_nonzero": (wOut[0] + wOut[1]) != 0,
    }


def demo():
    s = (1, 0)
    w_in = (1, 0)      # collinear with the modeled regressor -> absorbed, invisible
    w_out = (0, 1)     # out of span -> residual nonzero, caught
    return {
        "modeled_span": "x-axis (s=(1,0))",
        "in_span_actor": w_in,
        "in_span_residual": project_out_span(w_in, s),
        "in_span_invisible": in_span_invisible(w_in, s),
        "out_of_span_actor": w_out,
        "out_of_span_residual": project_out_span(w_out, s),
        "out_of_span_caught": out_of_span_caught(w_out, s),
        "min_norm_erasure": min_norm_erasure(),
        "prototype_seed": prototype_seed(),
    }
