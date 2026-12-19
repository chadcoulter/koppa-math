"""E2 — retention theorem schema: collapse non-injectivity vs anchor separation.

The collapsed quotient is NOT injective: at divisor zero every numerator collapses
to the same quotient (0), and for b > 0 distinct numerators can share a quotient
(a and a+b). The anchored pair (quotient, remainder) IS injective in the numerator
at zero (the remainder separates what the quotient collapses), and recombination
q*b + r = a recovers the value. This is the retention schema: collapse discards
the remainder; the anchor keeps it and separates. (Survey E2, cheap first move.)
"""
from __future__ import annotations


def quot(a: int, b: int) -> int:
    """Collapsed quotient (total; at b == 0 every numerator collapses to 0)."""
    return a // b if b else 0


def anchor(a: int, b: int) -> tuple[int, int]:
    """Anchored pair (quotient, remainder) with a = q*b + r."""
    if b == 0:
        return (0, a)
    q = a // b
    return (q, a - q * b)


def quotient_collapses_constant(a: int, c: int) -> bool:
    """At divisor zero the quotient is constant: a and c collapse together."""
    return quot(a, 0) == quot(c, 0)


def anchor_injective_at_zero(a: int, c: int) -> bool:
    """Anchors at zero coincide iff the numerators coincide (injective in a)."""
    return (anchor(a, 0) == anchor(c, 0)) == (a == c)


def anchor_recombines(a: int, b: int) -> bool:
    """Retention: q*b + r = a."""
    q, r = anchor(a, b)
    return a == q * b + r


def collapse_noninjective_example() -> dict:
    """1 and 2 collapse to the same quotient 0 at b=0 but have different anchors."""
    return {
        "a": 1, "c": 2,
        "quot_equal": quot(1, 0) == quot(2, 0),          # True: collapsed
        "anchor_equal": anchor(1, 0) == anchor(2, 0),     # False: anchor separates
        "anchors": (anchor(1, 0), anchor(2, 0)),          # (0,1) vs (0,2)
    }


def schema() -> dict:
    return {
        "quotient_constant_at_zero": quotient_collapses_constant(1, 2),
        "anchor_separates_at_zero": not anchor(1, 0) == anchor(2, 0),
        "anchor_injective_property": anchor_injective_at_zero(1, 2)
                                    and anchor_injective_at_zero(-3, 3),
        "recombines_all": all(anchor_recombines(a, b)
                             for a in range(-20, 21) for b in range(1, 10)),
        "example": collapse_noninjective_example(),
    }
