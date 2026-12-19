#!/usr/bin/env python3
"""Independent hand-computed edge checks for the kappa core.

These assert CORRECT values computed by hand (not from kappa_core's own output),
so they catch core logic errors that self-generated vectors could encode — the
classify_2x2 proportionality bug was exactly that. Run: python3 tests/test_core_edges.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fractions import Fraction

from kappa_core.anchor import div_anchor
from kappa_core.retention import anchor_split
from kappa_core.zeros import signed_zero_value_eq, signed_zero_typed_distinct, reciprocal_signed_zero_edge
from kappa_core.nonclosure import classify_2x2, ResolutionState
from kappa_core.retention import variance, rmse, first_difference_noise_var

FAILS = []


def check(name, got, want):
    if got != want:
        FAILS.append(f"{name}: got {got!r} want {want!r}")
        print(f"FAIL {name}: got {got!r} want {want!r}")
    else:
        print(f"ok   {name}")


def main():
    # ---- classify_2x2: the proportionality fix (consistent rank-1 -> bracket) ----
    s, r = classify_2x2([1, 2, 2, 4], [3, 6], bounds=[-1, 2])
    check("classify [1,2;2,4] consistent rank1 -> bracket", s.value, "bracket")
    s, r = classify_2x2([-1, -2, -2, -4], [-3, -6], bounds=[-1, 2])
    check("classify neg rank1 -> bracket", s.value, "bracket")
    s, r = classify_2x2([1, 0, 1, 0], [1, 2], bounds=[0, 1])
    check("classify contradictory y -> inconsistent", (s.value, r.get("note")), ("inconsistent", "contradictory equations"))
    s, r = classify_2x2([0, 1, 0, 2], [3, 6], bounds=[-1, 2])
    check("classify free-x0 bracket free_parameter", r.get("free_parameter"), "x0")
    s, r = classify_2x2([2, 0, 0, 2], [4, 6], bounds=[0, 1])
    check("classify determined solution", [float(x) for x in r["solution"]], [2.0, 3.0])
    s, r = classify_2x2([1, 0, 0, 0], [1, 1], bounds=[0, 1])
    check("classify 0=nonzero", (s.value, r.get("note")), ("inconsistent", "0 = nonzero"))
    s, r = classify_2x2([0, 0, 0, 0], [0, 0], bounds=[0, 1])
    check("classify unconstrained", s.value, "unconstrained")

    # ---- div_anchor: floor division with negatives / zero divisor ----
    check("div_anchor(-7,3)", div_anchor(-7, 3), (-3, 2))       # -7 = 3*(-3)+2
    check("div_anchor(7,-3)", div_anchor(7, -3), (-3, -2))
    check("div_anchor(-7,-3)", div_anchor(-7, -3), (2, -1))
    check("div_anchor(123,10)", div_anchor(123, 10), (12, 3))
    check("div_anchor(-123,10)", div_anchor(-123, 10), (-13, 7))
    check("div_anchor(5,0)", div_anchor(5, 0), (0, 5))

    # ---- anchor_split: ties / negatives / exact multiples ----
    q, r, kf, kc, tie = anchor_split(-1, 2)      # -1 = -1*2 + 1, tie (r==1==d/2)
    check("anchor_split(-1,2) q", q, -1)
    check("anchor_split(-1,2) r", r, 1)
    check("anchor_split(-1,2) tie", tie, True)
    q, r, kf, kc, tie = anchor_split(1, 2)       # tie
    check("anchor_split(1,2) q/r/tie", (q, r, tie), (0, 1, True))
    q, r, kf, kc, tie = anchor_split(Fraction(3, 2), Fraction(1))    # v=3/2,d=1 -> r=1/2 tie
    check("anchor_split(3/2,1) tie", (q, r, tie), (1, Fraction(1, 2), True))
    q, r, kf, kc, tie = anchor_split(Fraction(4, 2), Fraction(2))    # v=2,d=2 -> r=0, not tie
    check("anchor_split(2,2) r/tie", (r, tie), (0, False))

    # ---- signed zero ----
    check("signed_zero_value_eq(0,-0)", signed_zero_value_eq(0.0, -0.0), True)
    check("signed_zero_typed_distinct(0,-0)", signed_zero_typed_distinct(0.0, -0.0), True)
    check("reciprocal_signed_zero_edge(-0.0) raises in Python", "ZeroDivisionError" in reciprocal_signed_zero_edge(-0.0), True)

    # ---- float edges ----
    check("variance([])", variance([]), 0.0)
    check("variance([5])", variance([5.0]), 0.0)
    check("variance([1,2,3,4])", abs(variance([1.0, 2.0, 3.0, 4.0]) - 5.0 / 3) < 1e-12, True)
    check("rmse unequal lengths (min)", rmse([1.0, 2.0, 3.0], [1.0, 2.0]), 0.0)
    check("first_difference_noise_var short", first_difference_noise_var([5.0]), 0.0)

    if FAILS:
        print(f"\n{len(FAILS)} INDEPENDENT EDGE CHECK(S) FAILED")
        sys.exit(1)
    print("\nall independent edge checks pass")


if __name__ == "__main__":
    main()
