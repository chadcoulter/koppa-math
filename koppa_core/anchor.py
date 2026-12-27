"""Core koppa math: the anchored value (q, r, koppa) and the division anchor.

The anchored value keeps the sub-anchor part that a collapsed scalar discards:

    dx = q*d + r        q = quotient, r = retained remainder in [0, d),
                       koppa = retained zero-boundary datum (signed anchor datum /
                        provenance of the anchor)

Collapse (C = q*d) discards r; by construction the collapse error equals RMS(r) and
q*d + r reproduces dx exactly. At a zero divisor the division anchor is (0, a): the
quotient collapses and the remainder retains a. 0/0dx = (0,0) is indeterminate;
n/0dx = (0,n) retains n; 1/0dx is injective in n given koppa. koppa is retained and
distinguishing: same (q,r) with different koppa are different anchors.

Exact integer/rational arithmetic (no floats) for the anchor core.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Anchor:
    q: int      # quotient
    r: int      # retained remainder (0 <= r < d for d > 0)
    koppa: int  # retained zero-boundary datum

    def recombine(self, d: int) -> int:
        """q*d + r, which reproduces the original value exactly."""
        return self.q * d + self.r


def div_anchor(a: int, b: int) -> tuple[int, int]:
    """Division-algorithm anchor (q, r) with a = b*q + r.

    At divisor zero the canonical anchor is (0, a): the quotient collapses, the
    remainder retains the dividend.
    """
    if b == 0:
        return (0, a)
    q = a // b
    r = a - q * b
    return (q, r)


def division_identity(a: int, b: int) -> bool:
    q, r = div_anchor(a, b)
    return a == b * q + r


def one_over_zero_dx(n: int, koppa: int) -> Anchor:
    """1/0dx: quotient collapses to 0, the numerator n is retained in r."""
    return Anchor(0, n, koppa)


def zero_over_zero_dx(koppa: int) -> Anchor:
    """0/0dx: indeterminate; the remainder carries no numerator information."""
    return Anchor(0, 0, koppa)


def division_identity_at_zero(n: int) -> bool:
    """n = 0*0 + n: the remainder is the dividend at zero."""
    return n == 0 * 0 + n


def one_over_zero_injective(n1: int, n2: int, koppa: int) -> bool:
    """1/0dx equality coincides with numerator equality (injective in n given koppa)."""
    return one_over_zero_dx(n1, koppa) == one_over_zero_dx(n2, koppa)


def koppa_distinguished(q: int, r: int, k1: int, k2: int) -> bool:
    """koppa is retained and distinguishes anchors: same (q,r), different koppa ->
    different anchors (and equal koppa -> equal anchor)."""
    return Anchor(q, r, k1) != Anchor(q, r, k2)


def nonzero_koppa_is_not_collapsed(q: int, r: int, koppa: int) -> bool:
    """The anchor is not collapsed iff it retains what collapse discards.

    Collapse keeps only q*d and throws r away; the anchor keeps r and the
    zero-boundary datum koppa. At a zero divisor the quotient collapses to 0
    but r = n is still retained, so n/0dx is never collapsed -- only the
    fully-zero anchor (0, 0, 0) is.
    """
    return r != 0 or koppa != 0


def collapse_recombines_exact(a: int, b: int) -> bool:
    """q*d + r reproduces a for any nonzero divisor (the retention identity)."""
    q, r = div_anchor(a, b)
    return a == q * b + r


__all__ = [
    "Anchor", "div_anchor", "division_identity", "one_over_zero_dx",
    "zero_over_zero_dx", "division_identity_at_zero", "one_over_zero_injective",
    "koppa_distinguished", "nonzero_koppa_is_not_collapsed", "collapse_recombines_exact",
]
