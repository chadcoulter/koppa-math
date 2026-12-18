"""E1 — κ as an origin-indexed typed datum + full algebra.

κ is tagged by its ORIGIN (where the zero/boundary came from): intrinsic (the
structure itself is zero), inherited_shared (a shared factor cancels),
inherited_independent (an independent zero), or nonzero (a retained value). κ is
injective by (origin, value): different origins are different κ even at the same
value, and the origin decides the dispatch (shared cancels; independent/intrinsic
indeterminate; nonzero retains).

Full algebra (this module):
  * ORDER — a total order on κ (origin rank, then value) with a lattice
    (meet/join), and the order axioms + lattice laws checked.
  * DISCRETE <-> CONTINUOUS ANCHOR LAW — the discrete anchor_split(v, d) is the
    floor decomposition of the continuous quotient v/d: q = floor(v/d),
    r = v - q*d in [0, d), kappa_floor = r, kappa_ceil = r - d, tie iff 2r = d,
    and v = q*d + r exactly. Checked over the retention cases plus rationals.

Note on "order field": read as the ORDER structure on κ (total order + lattice).
A full ordered FIELD with origin-aware +/-/× is a further lift (it needs defining
origin-aware arithmetic, not invented here).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction

from ..extensions.extensions.core import anchor_split


class Origin(Enum):
    INTRINSIC = "intrinsic"                        # the structure itself is zero
    INHERITED_SHARED = "inherited_shared"           # a shared factor cancels
    INHERITED_INDEPENDENT = "inherited_independent"  # an independent zero
    NONZERO = "nonzero"                            # a retained value


# A total order on the origin for the kappa order (rank, then value).
_ORIGIN_RANK = {
    Origin.INTRINSIC: 0,
    Origin.INHERITED_INDEPENDENT: 1,
    Origin.INHERITED_SHARED: 2,
    Origin.NONZERO: 3,
}


@dataclass(frozen=True)
class KappaO:
    origin: Origin
    value: int


def kappa_injective_by_origin_value(o1, v1, o2, v2) -> bool:
    """Same (origin, value) iff same κ (injective by origin+value)."""
    return (KappaO(o1, v1) == KappaO(o2, v2)) == (o1 == o2 and v1 == v2)


def different_origin_same_value_distinguishable() -> bool:
    return KappaO(Origin.INTRINSIC, 0) != KappaO(Origin.INHERITED_SHARED, 0)


def resolve_by_origin(k: KappaO):
    """Typed dispatch by origin: shared cancels; independent/intrinsic indeterminate;
    nonzero retains."""
    if k.origin is Origin.INHERITED_SHARED:
        return ("ratio", k.value)
    if k.origin in (Origin.INHERITED_INDEPENDENT, Origin.INTRINSIC):
        return ("indeterminate",)
    return ("retain", k.value)


def retain(k: KappaO) -> KappaO:
    """κ keeps (origin, value)."""
    return k


# ---- ORDER: total order (origin rank, then value) + lattice ----

def kappa_key(k: KappaO):
    return (_ORIGIN_RANK[k.origin], k.value)


def kappa_le(a: KappaO, b: KappaO) -> bool:
    return kappa_key(a) <= kappa_key(b)


def kappa_lt(a: KappaO, b: KappaO) -> bool:
    return kappa_key(a) < kappa_key(b)


def kappa_meet(a: KappaO, b: KappaO) -> KappaO:
    """Glb: the lesser under kappa_le."""
    return a if kappa_le(a, b) else b


def kappa_join(a: KappaO, b: KappaO) -> KappaO:
    """Lub: the greater under kappa_le."""
    return a if kappa_le(b, a) else b


def _order_sample():
    return [KappaO(o, v) for o in Origin for v in range(-3, 4)]


def order_axioms() -> dict:
    """Reflexive / antisymmetric / transitive / total on a sample."""
    s = _order_sample()
    refl = all(kappa_le(k, k) for k in s)
    antisymm = all((kappa_le(a, b) and kappa_le(b, a)) == (a == b)
                   for a in s for b in s)
    trans = all((kappa_le(a, b) and kappa_le(b, c)) <= kappa_le(a, c)
                for a in s for b in s for c in s)
    total = all(kappa_le(a, b) or kappa_le(b, a) for a in s for b in s)
    return {"reflexive": refl, "antisymmetric": antisymm,
            "transitive": trans, "total": total,
            "holds": refl and antisymm and trans and total}


def lattice_axioms() -> bool:
    """meet/join idempotent, commutative, associative, absorption (both ways)."""
    s = _order_sample()
    def check(f):
        return all(f(a, b) for a in s for b in s)
    idem_m = check(lambda a, b: kappa_meet(a, a) == a)
    idem_j = check(lambda a, b: kappa_join(a, a) == a)
    comm_m = check(lambda a, b: kappa_meet(a, b) == kappa_meet(b, a))
    comm_j = check(lambda a, b: kappa_join(a, b) == kappa_join(b, a))
    assoc_m = all(kappa_meet(kappa_meet(a, b), c) == kappa_meet(a, kappa_meet(b, c))
                  for a in s for b in s for c in s)
    assoc_j = all(kappa_join(kappa_join(a, b), c) == kappa_join(a, kappa_join(b, c))
                  for a in s for b in s for c in s)
    absorb_m = all(kappa_meet(a, kappa_join(a, b)) == a for a in s for b in s)
    absorb_j = all(kappa_join(a, kappa_meet(a, b)) == a for a in s for b in s)
    return (idem_m and idem_j and comm_m and comm_j and assoc_m and assoc_j
            and absorb_m and absorb_j)


# ---- DISCRETE <-> CONTINUOUS ANCHOR LAW ----

_ANCHOR_CASES_FIXED = [
    (1, 2, 1, 2), (1, 4, 1, 2), (7, 1, 3, 1), (-7, 1, 3, 1), (0, 1, 5, 1),
    (1, 3, 1, 2), (5, 2, 2, 1),
    # extra: exact, negative, ties, unit denominators
    (1, 1, 1, 1), (-1, 1, 1, 1), (3, 1, 2, 1), (3, 2, 1, 1), (-3, 1, 2, 1),
    (5, 1, 2, 1), (0, 1, 1, 1), (2, 3, 4, 1), (-5, 2, 3, 1), (10, 4, 3, 1),
]


def _anchor_cases():
    cases = list(_ANCHOR_CASES_FIXED)
    rng = random.Random(12345)
    for _ in range(300):
        vnum = rng.randint(-30, 30); vden = rng.randint(1, 12)
        dnum = rng.randint(1, 20); dden = rng.randint(1, 12)  # d > 0 (anchor law domain)
        cases.append((vnum, vden, dnum, dden))
    return cases


def anchor_law(vnum, vden, dnum, dden) -> dict:
    """The discrete anchor_split is the floor decomposition of the continuous v/d."""
    v = Fraction(vnum, vden); d = Fraction(dnum, dden)
    q, r, kf, kc, tie = anchor_split(v, d)
    return {
        "q_is_floor": q == math.floor(v / d),
        "recombines": v == q * d + r,
        "remainder_in_range": 0 <= r < d,
        "kappa_floor_is_remainder": kf == r,
        "kappa_ceil": kc == r - d,
        "tie_iff_half": tie == (2 * r == d),
        "q": q, "r": r, "kappa_floor": kf, "kappa_ceil": kc, "tie": tie,
    }


def anchor_law_holds() -> dict:
    cases = [c for c in _anchor_cases() if Fraction(c[2], c[3]) > 0]  # law is for d > 0
    failures = []
    for c in cases:
        res = anchor_law(*c)
        if not all(res[k] for k in ("q_is_floor", "recombines", "remainder_in_range",
                                   "kappa_floor_is_remainder", "kappa_ceil", "tie_iff_half")):
            failures.append((c, res))
    return {"cases": len(cases), "failures": len(failures),
            "holds": len(failures) == 0, "sample_failures": failures[:3]}


def schema() -> dict:
    return {
        "injective_by_origin_value": kappa_injective_by_origin_value(
            Origin.INTRINSIC, 0, Origin.INHERITED_SHARED, 0),
        "different_origin_same_value_distinguishable":
            different_origin_same_value_distinguishable(),
        "shared_cancels": resolve_by_origin(KappaO(Origin.INHERITED_SHARED, 7)) == ("ratio", 7),
        "independent_indeterminate":
            resolve_by_origin(KappaO(Origin.INHERITED_INDEPENDENT, 0)) == ("indeterminate",),
        "intrinsic_indeterminate":
            resolve_by_origin(KappaO(Origin.INTRINSIC, 0)) == ("indeterminate",),
        "nonzero_retains": resolve_by_origin(KappaO(Origin.NONZERO, 5)) == ("retain", 5),
        # full algebra: order + lattice + discrete<->continuous anchor law
        "order_total_axioms": order_axioms()["holds"],
        "order_axioms_detail": order_axioms(),
        "lattice_axioms": lattice_axioms(),
        "anchor_law_holds": anchor_law_holds()["holds"],
        "anchor_law_cases": anchor_law_holds()["cases"],
        "anchor_law_failures": anchor_law_holds()["failures"],
        "next": "full ordered FIELD with origin-aware +/-/x (needs defining origin-aware arithmetic); not yet claimed",
    }
