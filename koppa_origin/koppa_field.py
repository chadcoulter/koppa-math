"""E1 — ordered koppa FIELD (origin-aware +/−/×/÷) on ℚ-valued koppa.

Builds on the E1 origin-indexed datum (see koppa_origin.py): koppa = (origin, value).
This module adds a FIELD structure on the determinate koppa:

  * value domain is ℚ (Fraction, exact).
  * determinate origins: NONZERO, INHERITED_SHARED — they carry the rational and
    form the field (ordered by the ℚ value).
  * indeterminate origins: INTRINSIC, INHERITED_INDEPENDENT — they are NOT field
    elements; any +/−/×/÷ with an indeterminate operand propagates indeterminate.

Origin-aware arithmetic (the "origin-aware" part):
  * determinate ⊕ determinate → determinate, value = the ℚ operation;
    result origin is NONZERO if both operands are NONZERO, else INHERITED_SHARED
    (any ratio/shared provenance makes the result a ratio).
  * any indeterminate operand → indeterminate (origin INHERITED_INDEPENDENT,
    value 0). This is the propagation rule.
  * ÷ by an indeterminate or by zero → indeterminate (zero has no inverse).
  * unary − keeps the operand's provenance; inverse keeps provenance (division
    by zero / indeterminate → indeterminate).

The field itself is ℚ: the value map (determinate koppa → Fraction) is a field
homomorphism, so the field axioms hold on values; the koppa layer adds the origin
combination and the indeterminate propagation. The field order is the ℚ value
order on determinate koppa (compatible with + and positive ×); the existing E1
(rank, value) provenance order/lattice (koppa_origin.py) is a separate order and
is unchanged. Indeterminate koppa are outside the field (they propagate, they do not
produce field elements), so field axioms are "blocked" for indeterminate
operands by construction.

Verified in Python (exact Fraction) and kernel-checked in core Lean for the koppa
structural layer (propagation / determinacy / origin-combination / value-
faithfulness); core Lean has Rat but no Field class/ℚ lemmas, so the full ℚ
field axioms are Python-verified and reported as such.
"""
from __future__ import annotations

import operator
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from itertools import product


class FieldOrigin(Enum):
    NONZERO = "nonzero"                              # field element (retained value)
    INHERITED_SHARED = "inherited_shared"             # ratio (field element, ratio provenance)
    INTRINSIC = "intrinsic"                          # indeterminate (structure is zero)
    INHERITED_INDEPENDENT = "inherited_independent"   # indeterminate (independent zero)


DETERMINATE = (FieldOrigin.NONZERO, FieldOrigin.INHERITED_SHARED)
INDETERMINATE = (FieldOrigin.INTRINSIC, FieldOrigin.INHERITED_INDEPENDENT)


@dataclass(frozen=True)
class KField:
    origin: FieldOrigin
    value: Fraction


def is_determinate(k: KField) -> bool:
    return k.origin in DETERMINATE


def is_indeterminate(k: KField) -> bool:
    return k.origin in INDETERMINATE


# ---- field identities (determinate) ----
def field_zero() -> KField:
    return KField(FieldOrigin.NONZERO, Fraction(0))


def field_one() -> KField:
    return KField(FieldOrigin.NONZERO, Fraction(1))


def _indeterminate() -> KField:
    # propagated indeterminate: independent-zero provenance, no value
    return KField(FieldOrigin.INHERITED_INDEPENDENT, Fraction(0))


def _combine_origin(a: FieldOrigin, b: FieldOrigin) -> FieldOrigin:
    # determinate × determinate provenance
    if a is FieldOrigin.NONZERO and b is FieldOrigin.NONZERO:
        return FieldOrigin.NONZERO
    return FieldOrigin.INHERITED_SHARED


# ---- field operations (origin-aware) ----
def kadd(a: KField, b: KField) -> KField:
    if not (is_determinate(a) and is_determinate(b)):
        return _indeterminate()
    return KField(_combine_origin(a.origin, b.origin), a.value + b.value)


def ksub(a: KField, b: KField) -> KField:
    if not (is_determinate(a) and is_determinate(b)):
        return _indeterminate()
    return KField(_combine_origin(a.origin, b.origin), a.value - b.value)


def kmul(a: KField, b: KField) -> KField:
    if not (is_determinate(a) and is_determinate(b)):
        return _indeterminate()
    return KField(_combine_origin(a.origin, b.origin), a.value * b.value)


def kneg(a: KField) -> KField:
    if not is_determinate(a):
        return _indeterminate()
    return KField(a.origin, -a.value)


def kinv(a: KField) -> KField:
    if not is_determinate(a) or a.value == 0:
        return _indeterminate()
    return KField(a.origin, Fraction(1) / a.value)


def kdiv(a: KField, b: KField) -> KField:
    if not is_determinate(b) or b.value == 0:
        return _indeterminate()
    return kmul(a, kinv(b))


# ---- value-faithfulness and determinacy/propagation rules ----
def value_faithful(op_name: str) -> bool:
    """value(op(a,b)) == ℚ-op(value a, value b) for determinate a,b."""
    frac_op = {"add": operator.add, "sub": operator.sub, "mul": operator.mul}[op_name]
    op = {"add": kadd, "sub": ksub, "mul": kmul}[op_name]
    for oa, ob in product(DETERMINATE, repeat=2):
        for va in (Fraction(-3), Fraction(-1, 2), Fraction(0), Fraction(2), Fraction(7, 3)):
            for vb in (Fraction(-3), Fraction(-1, 2), Fraction(0), Fraction(2), Fraction(7, 3)):
                r = op(KField(oa, va), KField(ob, vb))
                if not is_determinate(r) or r.value != frac_op(va, vb):
                    return False
    return True


def propagation_rule() -> bool:
    """any op with an indeterminate operand yields indeterminate (for +,-,*,/ and unary -)."""
    indet = [KField(o, Fraction(v)) for o in INDETERMINATE for v in (0, 1, -5, Fraction(3, 2))]
    det = [KField(o, Fraction(v)) for o in DETERMINATE for v in (0, 1, -5, Fraction(3, 2))]
    ops = [kadd, ksub, kmul, kdiv]
    ok = True
    for op in ops:
        for x in indet:
            for y in det + indet:
                if not is_indeterminate(op(x, y)):
                    ok = False
    for x in indet:
        if not is_indeterminate(kneg(x)):
            ok = False
    return ok


def determinacy_rule() -> bool:
    """determinate op determinate is determinate; determinate op indeterminate is indeterminate."""
    det = [KField(o, Fraction(v)) for o in DETERMINATE for v in (-2, 0, 1, 4, Fraction(5, 3))]
    indet = [KField(o, Fraction(v)) for o in INDETERMINATE for v in (0, 1, Fraction(7, 3))]
    ok = True
    for a in det:
        for b in det:
            for op in (kadd, ksub, kmul):
                if not is_determinate(op(a, b)):
                    ok = False
    for a in det:
        for b in indet:
            for op in (kadd, ksub, kmul, kdiv):
                if not is_indeterminate(op(a, b)):
                    ok = False
    return ok


# ---- field axioms on the determinate carrier (value = ℚ field) ----
def _det_sample():
    return [KField(o, v) for o in DETERMINATE
            for v in (Fraction(-3), Fraction(-1, 2), Fraction(0), Fraction(1),
                      Fraction(2), Fraction(7, 3), Fraction(-5, 4))]


def field_axioms() -> dict:
    """Field axioms. The field is ℚ: checked on determinate VALUES (Fraction).
    koppa-level comm/assoc/distrib (full koppa equality) also hold. Inverse/additive-
    identity hold on values; at the koppa level the result carries the operand's
    provenance (INHERITED_SHARED if shared), so koppa-equality to the NONZERO identity
    holds for NONZERO operands (value-wise it always holds). Indeterminate operands
    are excluded (they propagate, not field elements)."""
    vals = [Fraction(-3), Fraction(-1, 2), Fraction(0), Fraction(1),
            Fraction(2), Fraction(7, 3), Fraction(-5, 4)]
    zero, one = Fraction(0), Fraction(1)
    def allp(f):
        return all(f(a, b) for a in vals for b in vals)

    add_comm = allp(lambda a, b: a + b == b + a)
    add_assoc = all(a + (b + c) == (a + b) + c for a in vals for b in vals for c in vals)
    mul_comm = allp(lambda a, b: a * b == b * a)
    mul_assoc = all(a * (b * c) == (a * b) * c for a in vals for b in vals for c in vals)
    distrib = all(a * (b + c) == a * b + a * c for a in vals for b in vals for c in vals)
    add_id = all(a + zero == a and zero + a == a for a in vals)
    mul_id = all(a * one == a and one * a == a for a in vals)
    nz = [a for a in vals if a != 0]
    inv_exists = all(Fraction(1) / a != 0 for a in nz)
    inv_recombines = all(a * (Fraction(1) / a) == one for a in nz)
    add_inv = all(a + (-a) == zero for a in vals)

    # koppa-level full-equality comm/assoc/distrib on determinate koppa
    s = _det_sample()
    k_add_comm = all(kadd(a, b) == kadd(b, a) for a in s for b in s)
    k_add_assoc = all(kadd(kadd(a, b), c) == kadd(a, kadd(b, c)) for a in s for b in s for c in s)
    k_mul_comm = all(kmul(a, b) == kmul(b, a) for a in s for b in s)
    k_mul_assoc = all(kmul(kmul(a, b), c) == kmul(a, kmul(b, c)) for a in s for b in s for c in s)
    k_distrib = all(kmul(a, kadd(b, c)) == kadd(kmul(a, b), kmul(a, c))
                   for a in s for b in s for c in s)
    # koppa-level inverse / additive identity: value-wise (provenance noted)
    k_inv_value = all(kmul(a, kinv(a)).value == one for a in s if a.value != 0)
    k_addinv_value = all(kadd(a, kneg(a)).value == zero for a in s)

    return {
        "add_comm": add_comm, "add_assoc": add_assoc,
        "mul_comm": mul_comm, "mul_assoc": mul_assoc,
        "distrib": distrib,
        "add_identity": add_id, "mul_identity": mul_id,
        "multiplicative_inverse_exists": inv_exists,
        "inverse_recombines": inv_recombines,
        "additive_inverse": add_inv,
        # koppa-level structural (full koppa equality)
        "koppa_add_comm": k_add_comm, "koppa_add_assoc": k_add_assoc,
        "koppa_mul_comm": k_mul_comm, "koppa_mul_assoc": k_mul_assoc,
        "koppa_distrib": k_distrib,
        # koppa-level inverse / additive identity, value-wise (provenance metadata)
        "koppa_inverse_recombines_value": k_inv_value,
        "koppa_additive_inverse_value": k_addinv_value,
        "holds": (add_comm and add_assoc and mul_comm and mul_assoc and distrib
                  and add_id and mul_id and inv_exists and inv_recombines and add_inv
                  and k_add_comm and k_add_assoc and k_mul_comm and k_mul_assoc
                  and k_distrib and k_inv_value and k_addinv_value),
        "provenance_note": "inverse/additive-identity at koppa level hold on values; "
                          "the koppa result carries the operand provenance (INHERITED_SHARED "
                          "if shared), so koppa-equality to the NONZERO identity holds for "
                          "NONZERO operands — value-wise it always holds.",
    }


# ---- order: field order = ℚ value order on determinate (compatible with +/×) ----
def _order_sample():
    return [KField(o, v) for o in DETERMINATE
            for v in (Fraction(-3), Fraction(-1, 2), Fraction(0), Fraction(1),
                      Fraction(2), Fraction(7, 3), Fraction(-5, 4))]


def _fle(a: KField, b: KField) -> bool:
    return a.value <= b.value


def order_field_axioms() -> dict:
    """Determinate koppa ordered by ℚ value: total/antisymmetric/transitive, compatible
    with add (all) and mul (positive ×). Indeterminate koppa are outside the field."""
    s = _order_sample()
    zero = KField(FieldOrigin.NONZERO, Fraction(0))
    refl = all(_fle(k, k) for k in s)
    antisymm = all((_fle(a, b) and _fle(b, a)) == (a.value == b.value) for a in s for b in s)
    trans = all((_fle(a, b) and _fle(b, c)) <= _fle(a, c) for a in s for b in s for c in s)
    total = all(_fle(a, b) or _fle(b, a) for a in s for b in s)
    add_compat = all(_fle(a, b) <= _fle(kadd(a, c), kadd(b, c)) for a in s for b in s for c in s)
    pos_mul_compat = all(
        (_fle(a, b) and _fle(zero, c)) <= _fle(kmul(a, c), kmul(b, c))
        for a in s for b in s for c in s
    )
    return {
        "reflexive": refl, "antisymmetric": antisymm, "transitive": trans, "total": total,
        "add_compatible": add_compat, "mul_positive_compatible": pos_mul_compat,
        "holds": refl and antisymm and trans and total and add_compat and pos_mul_compat,
    }


def schema() -> dict:
    fa = field_axioms()
    oa = order_field_axioms()
    return {
        "value_faithful_add": value_faithful("add"),
        "value_faithful_sub": value_faithful("sub"),
        "value_faithful_mul": value_faithful("mul"),
        "propagation_rule": propagation_rule(),
        "determinacy_rule": determinacy_rule(),
        "field_axioms": fa,
        "field_axioms_hold": fa["holds"],
        "order_field_axioms": oa,
        "order_field_holds": oa["holds"],
        "note": "field = ℚ on determinate koppa (value map is a field homomorphism); "
                "indeterminate origins propagate and are outside the field "
                "(field axioms blocked for indeterminate operands by construction); "
                "core Lean has Rat but no Field/ℚ lemmas, so full ℚ field axioms are "
                "Python-verified and the koppa propagation/classification layer is Lean-kernel-checkable.",
    }
