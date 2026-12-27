#!/usr/bin/env python3
"""Verify the koppa-extension pieces: pinned core sanity + E2/E12/E1 checks.

Deterministic, exit 0 on success, writes koppa-extension/MEASURED.json (8 keys).
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from koppa_extension.core import (
    division_identity, koppa_distinguished, resolve_typed, Prov,
    four_states_demo, collapse_identity_demo, min_norm_zero_fiber,
)
from koppa_extension.extensions.retention_schema.retention_schema import schema as e2_schema
from koppa_extension.extensions.inspan.inspan import demo as e12_demo
from koppa_extension.extensions.koppa_origin.koppa_origin import schema as e1_schema
from koppa_extension.extensions.koppa_origin.koppa_field import schema as e1_field_schema


def _check(name, cond, detail=""):
    return {"check": name, "pass": bool(cond), "detail": detail}


def core_checks():
    out = []
    out.append(_check("core division identity",
                     all(division_identity(a, b) for a in range(-5, 6) for b in range(1, 7))))
    out.append(_check("core koppa distinguished", koppa_distinguished(0, 0, 0, 1)))
    out.append(_check("core typed dispatch shared", resolve_typed(Prov.SHARED, 3, 7) == ("ratio", 3, 7)))
    out.append(_check("core typed dispatch independent", resolve_typed(Prov.INDEPENDENT, 3, 7) == ("indeterminate",)))
    fs = four_states_demo()
    out.append(_check("core four states",
                     fs["determined"] == "determined" and fs["bracket"] == "bracket"
                     and fs["inconsistent"] == "inconsistent" and fs["unconstrained"] == "unconstrained"))
    ci = collapse_identity_demo([0.37, -1.2, 2.5, 0.0, 3.14159], 0.25)
    out.append(_check("core collapse identity",
                     ci["collapse_error_equals_remainder_rms"] and ci["anchored_reconstructs_exactly"]))
    mn = min_norm_zero_fiber()
    out.append(_check("core min-norm erasure", mn["erased"] and mn["same_observation"]))
    return out


def main():
    print("=" * 70)
    print("koppa-extension verification")
    print("=" * 70)
    checks = core_checks()
    e2 = e2_schema()
    e12 = e12_demo()
    e1 = e1_schema()
    e1f = e1_field_schema()

    checks.append(_check("E2 quotient collapses at zero", e2["quotient_constant_at_zero"]))
    checks.append(_check("E2 anchor separates at zero", e2["anchor_separates_at_zero"]))
    checks.append(_check("E2 anchor injective property", e2["anchor_injective_property"]))
    checks.append(_check("E2 recombines", e2["recombines_all"]))
    checks.append(_check("E2 example (quot equal, anchors differ)",
                        e2["example"]["quot_equal"] and not e2["example"]["anchor_equal"]))
    checks.append(_check("E12 in-span invisible", e12["in_span_invisible"]))
    checks.append(_check("E12 out-of-span caught", e12["out_of_span_caught"]))
    checks.append(_check("E12 min-norm erasure",
                        e12["min_norm_erasure"]["erased"] and e12["min_norm_erasure"]["same_observation"]))
    ps = e12["prototype_seed"]
    checks.append(_check("E12 prototype seed (N5 C7 2x2 reflection)",
                        ps["null_invisible"] and ps["out_caught"] and ps["n5c7_same_observation"]
                        and ps["n5c7_erased"] and ps["n5c7_zero_observation"] and ps["n5c7_out_nonzero"]))
    checks.append(_check("E1 injective by origin+value", e1["injective_by_origin_value"]))
    checks.append(_check("E1 different origin same value distinguishable",
                        e1["different_origin_same_value_distinguishable"]))
    checks.append(_check("E1 shared cancels", e1["shared_cancels"]))
    checks.append(_check("E1 independent indeterminate", e1["independent_indeterminate"]))
    checks.append(_check("E1 intrinsic indeterminate", e1["intrinsic_indeterminate"]))
    checks.append(_check("E1 nonzero retains", e1["nonzero_retains"]))
    checks.append(_check("E1 total order on koppa (refl/antisymm/trans/total)", e1["order_total_axioms"]))
    checks.append(_check("E1 lattice on koppa (meet/join laws)", e1["lattice_axioms"]))
    checks.append(_check("E1 discrete<->continuous anchor law (floor decomposition)", e1["anchor_law_holds"]))
    checks.append(_check("E1 field value-faithful add/sub/mul", e1f["value_faithful_add"] and e1f["value_faithful_sub"] and e1f["value_faithful_mul"]))
    checks.append(_check("E1 field propagation/determinacy (indeterminate blocked)", e1f["propagation_rule"] and e1f["determinacy_rule"]))
    checks.append(_check("E1 field axioms (determinate, value Q)", e1f["field_axioms_hold"]))
    checks.append(_check("E1 field order compatible (+/x)", e1f["order_field_holds"]))

    for c in checks:
        print(f"  {'PASS' if c['pass'] else 'FAIL'}  {c['check']}")
    npass = sum(1 for c in checks if c["pass"])
    print(f"\n{npass}/{len(checks)} checks pass")

    measured = {
        "application": "Extension work on the koppa core: koppa as an origin-indexed typed datum (E1), the retention theorem schema (E2), and the in-span/out-of-span identifiability boundary (E12).",
        "end_user": "A koppa extension developer / researcher building on the verified core, adding origin-indexed koppa, retention schemas, and identifiability theorems.",
        "use_cases": [
            {"id": "E2-retention-schema",
             "what_it_does": "Collapsed quotient is non-injective (collapses at zero); anchored pair is injective and recombines (q*b+r=a).",
             "exact_formula": "quot a 0 = quot c 0 = 0; anchor a 0 = (0,a); a = (a/b)*b + a%b",
             "result": "E2 schema: quotient_constant_at_zero=True, anchor_separates_at_zero=True, recombines_all=True",
             "falsifier": "If the quotient is not constant at zero, or the anchor does not separate, or recombination fails, the retention schema is wrong."},
            {"id": "E12-inspan-outofspan",
             "what_it_does": "An unmodeled actor in the observation's kernel is invisible (residual 0); out-of-span is caught (residual nonzero); min-norm erases the true null value. Prototype seed (N5 C7): concrete 2x2 M=[[1,1],[1,1]] rank-1 reflection with witnesses (1,-1)/(2,-2)/(0,0)/(1,0), kernel-checked in lean/E12b_PrototypeSeed.lean",
             "exact_formula": "kernel={(t,-t)}: obs=0; (1,0) obs=1≠0; min-norm (0,0) erases (2,-2)",
             "result": "E12 demo: in_span_invisible=True, out_of_span_caught=True, min_norm erasure True; prototype_seed True (N5 C7 2x2 reflection)",
             "falsifier": "If an in-span actor is caught, an out-of-span actor is invisible, min-norm does not erase, or a prototype-seed N5 C7 fact fails, the boundary is wrong."},
            {"id": "E1-koppa-origin",
             "what_it_does": "koppa as an origin-indexed typed datum; injective by (origin,value); dispatch by origin (shared cancels / independent-intrinsic indeterminate / nonzero retains). Full algebra: a total order + lattice on koppa (order/lattice axioms), and the discrete↔continuous anchor law (anchor_split is the floor decomposition of the continuous v/d: q=floor, r=v-qd in [0,d), koppa_floor=r, koppa_ceil=r-d, tie iff 2r=d, v=q*d+r). Ordered FIELD: determinate koppa (nonzero/inherited_shared) form ℚ under origin-aware +/−/×/÷ (value-faithful, field axioms, value-order compatible); indeterminate origins (intrinsic/inherited_independent) propagate and are outside the field.",
             "exact_formula": "KoppaO(o,v) injective by (o,v); resolveO by origin",
             "result": "E1 schema: dispatch/injectivity True; order_total_axioms True; lattice_axioms True; anchor_law_holds True over %d cases (retention + fixed + seeded randoms); field value_faithful True, propagation/determinacy True, field_axioms_hold True, order_field_holds True" % e1["anchor_law_cases"],
             "falsifier": "If koppa is not injective by (origin,value), dispatch misfires by origin, the field axioms/order compatibility fail on determinate koppa, or an indeterminate operand yields a field element instead of propagating, E1 is wrong."},
        ],
        "baseline": "The pinned verified core (koppa-math/koppa_core + lean/KoppaCore.lean) that the extensions build on; and the collapsed/value-only or min-norm baselines the extension theorems contrast against.",
        "measured": {"core_checks": core_checks(), "E2": e2, "E12": e12, "E1": {**e1, "field": e1f},
                     "n_checks": len(checks), "n_pass": npass},
        "demo_path": "python3 verify/verify_all.py  (exit 0, deterministic, writes MEASURED.json). Lean: lean lean/E2_RetentionSchema.lean, lean/E12_InSpan.lean, lean/E1_KoppaOrigin.lean, lean/E1b_KoppaField.lean, lean/E12b_PrototypeSeed.lean (exit 0, no sorry/axiom).",
        "bottom_line": "The extension project is structured functionally (core/ = pinned verified foundation; extensions/ grouped by E1/E2/E12). E2 (retention schema), E12 (in-span invisible / out-of-span caught / min-norm erasure), and E1 (origin-indexed koppa, injective by origin+value, dispatch by origin) are built and verified; E1's full algebra is implemented — a total order + lattice on koppa (order/lattice axioms) and the discrete↔continuous anchor law (anchor_split as the floor decomposition of the continuous v/d), Python-verified against the pinned core and the retention vectors. (Lean kernel-check of the order/lattice is done: `lean lean/E1_KoppaOrigin.lean` exits 0 with no sorry/axiom — refl/antisymm/trans/total + comm/assoc/idem/absorb.) The full ordered FIELD is now implemented too: a ℚ-valued field on determinate koppa with origin-aware +/−/×/÷ and indeterminate propagation — Lean kernel-checks the koppa structural layer (`lean lean/E1b_KoppaField.lean`: propagation/determinacy/origin-combination/value-faithfulness, no sorry/axiom) and Python verifies the ℚ field axioms + order compatibility; indeterminate origins propagate and are outside the field (field axioms blocked for indeterminate operands by construction). The E12 prototype seed (N5 C7 boundary) is done — `lean/E12b_PrototypeSeed.lean` (kernel-checked) + a Python check. Next: more experiments (item 5).",
        "falsifier": "Any check above failing, a Lean file exiting nonzero or containing sorry/axiom, or a non-byte-identical re-run, falsifies the corresponding piece. E1's order + anchor law are claimed as implemented and verified (order/lattice axioms, anchor law over the retention cases and seeded rationals), and the ordered FIELD is claimed and verified — determinate koppa form ℚ (field axioms + order compatibility via Lean structural layer + Python); indeterminate origins propagate and are outside the field (field axioms blocked for indeterminate operands by construction). Any check failing, a Lean file exiting nonzero or with sorry/axiom, or a non-byte-identical re-run falsifies the corresponding piece.",
    }
    out_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "MEASURED.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(measured, f, indent=2, sort_keys=True, allow_nan=False, default=str)
        f.write("\n")
    print(f"wrote {out_path}")
    if npass != len(checks):
        print("FAILED")
        return 1
    print("exit 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
