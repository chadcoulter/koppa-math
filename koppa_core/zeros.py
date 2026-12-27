"""Zero provenance: typed dispatch vs value-keyed keys; intrinsic vs inherited; signed zero.

The tag carries the discipline, not the value: a shared zero may cancel
(0*U)/(0*V) = U/V; an independent zero is indeterminate_0_0 and must not be
cancelled. Two zeros with the same value (both 0) are not the same zero if their
provenance differs -- which is exactly what a value-keyed structure loses and a
typed structure keeps.

Also models:
  * intrinsic vs inherited zero: a zero that is the structure itself (0/0) vs a
    zero inherited from a shared factor (cancels) vs inherited and independent
    (does not cancel) -- typed keeps the source, value-keyed collapses to 0.
  * signed zero: +0.0 and -0.0 are == (value-keyed conflates) but distinct by
    sign bit (typed keeps them apart); 1/-0.0 is -inf while 1/0.0 is +inf and
    1/0 raises (stdlib) -- the arithmetic edge, documented.
"""
from __future__ import annotations

from enum import Enum


class Prov(Enum):
    SHARED = "shared"          # identical shared factor -> cancels
    INDEPENDENT = "independent"  # one side genuinely zero -> indeterminate
    NONZERO = "nonzero"
    NONE = "none"


class ZeroSource(Enum):
    INTRINSIC = "intrinsic"        # the structure is zero (0/0)
    INHERITED_SHARED = "inherited_shared"   # a shared factor cancels
    INHERITED_INDEPENDENT = "inherited_independent"  # an independent zero does not


# Indeterminate_0_0 sentinel for a refused cancellation.
INDETERMINATE = object()


def resolve_typed(tag: Prov, U: int, V: int):
    """Typed resolution: shared cancels to the retained ratio (U, V);
    independent is indeterminate and is not cancelled."""
    if tag is Prov.SHARED:
        return ("ratio", U, V)
    if tag is Prov.INDEPENDENT:
        return ("indeterminate",)
    return ("nonzero_or_none", U, V)


def value_key_zero() -> int:
    """A value-keyed structure keys any zero by its value: both shared and
    independent zeros have value 0, so they collapse to one key."""
    return 0


def typed_key_zero(source: ZeroSource) -> tuple:
    """A typed structure keys the zero by its source, keeping them distinct."""
    return (source, 0)


def signed_zero_value_eq(a: float, b: float) -> bool:
    """Value-keyed view: +0.0 and -0.0 compare equal."""
    return a == b


def signed_zero_typed_distinct(a: float, b: float) -> bool:
    """Typed view: distinct by sign bit."""
    import math
    return math.copysign(1.0, a) != math.copysign(1.0, b)


def reciprocal_signed_zero_edge(a: float):
    """Documented arithmetic edge (Python semantics): 1.0/0.0 and 1.0/-0.0 both
    raise ZeroDivisionError -- Python floats do not yield inf. The sign of a zero
    is still distinguishable (signed_zero_typed_distinct, and the recip_zero_sign
    / recip_zero_distinguishes_signed vector ops model it), but performing the
    division itself raises. Returns a string describing the outcome (no escape).
    """
    import math
    try:
        return f"1/{a!r} = {1.0 / a!r}"
    except ZeroDivisionError:
        return f"1/{a!r} raises ZeroDivisionError"


def typed_vs_value_key_conflates(shared: ZeroSource, independent: ZeroSource) -> bool:
    """A value-keyed structure cannot tell shared from independent zeros (both
    value 0); a typed structure can."""
    return value_key_zero() == value_key_zero() and typed_key_zero(shared) != typed_key_zero(independent)


__all__ = [
    "Prov", "ZeroSource", "INDETERMINATE", "resolve_typed", "value_key_zero",
    "typed_key_zero", "signed_zero_value_eq", "signed_zero_typed_distinct",
    "reciprocal_signed_zero_edge", "typed_vs_value_key_conflates",
]
