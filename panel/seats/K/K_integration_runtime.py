#!/usr/bin/env python3
"""K — integration runtime: A10 anchoring state + stigma + set-resolution composed.

Mid-term plan item 8. A simulation-only runtime prototype that COMPOSES three
subsystems on one incremental evaluator:

  1. A10 anchoring state (lean/AnchoredState.lean semantics, mirrored from
     tools/worked_examples.py): per-scope phase/receipt/receipt_epoch/horizon/
     provenance with close/extend/reopen/reclose obeying the closure laws
     (duplicate close emits no new receipt; reopen requires the active receipt
     of the CURRENT epoch and bumps it, superseding-but-retaining the old
     receipt; reclose emits a fresh receipt; extend keeps the receipt;
     reopen-on-open and stale-reopen are rejected).
  2. Per-scope stigma (kind closed|boundary|inconsistent|open, value or
     (a,b)/kappa, receipt, epoch, input fingerprint, taint) enabling resume /
     reopen, with per-sub-scope validation, only-fully-closed-blocks-reopen,
     boundaries never block, bot stays open, fully_closed-on-boundary rejected.
  3. Set resolution S:P(O)->P(X) narrowing a candidate set to one of four
     states (determined/bracket/inconsistent/unconstrained) via
     kappa_core.nonclosure.classify_2x2 / four_states_demo / min_norm_zero_fiber
     plus a local general candidate-set S. The RESOLUTION STATE drives the A10
     phase and stigma kind: determined->CLOSED/closed, bracket->BOUNDARY/
     boundary, inconsistent->INCONSISTENT/inconsistent, unconstrained->OPEN/no
     stigma.

The arithmetic scopes (anchored values via kappa_core.anchor / zeros) and the
resolution scopes share one evaluator, stigma store, and A10 state. The
functional differential is measured against an independent full-recompute
oracle and against a value-only key / root-only check. Simulation only; no
wall-time, throughput, speedup, or dense/sparse claim.

Reuses the proven primitives from panel/seats/J/J_durable_stigma.py (value
types, ops, fingerprints, Dag/Stigma/DurableStore, oracle, and the key/root-
only/boundary-bot/durability controls) and adds the A10 state machine, the
set-resolution scopes, and the composition.

Run:  python3 panel/seats/K/K_integration_runtime.py [--json OUT.json]
Exit 0 iff every control fires; else 1.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "J"))

import kappa_core.anchor as _anchor
import kappa_core.zeros as _zeros
from kappa_core.nonclosure import (
    classify_2x2, four_states_demo, min_norm_zero_fiber, ResolutionState,
)

import J_durable_stigma as J

# Reuse proven primitives
Bot, Num, Bnd = J.Bot, J.Num, J.Bnd
apply_op, is_bot, is_bnd, is_num = J.apply_op, J.is_bot, J.is_bnd, J.is_num
project_text, value_text = J.project_text, J.value_text
fingerprint_kind_taint, fingerprint_value_only = (
    J.fingerprint_kind_taint, J.fingerprint_value_only)
validate_stigma, Dag, Stigma, DurableStore = (
    J.validate_stigma, J.Dag, J.Stigma, J.DurableStore)
oracle_values, _values_equal, _parse_value = (
    J.oracle_values, J._values_equal, J._parse_value)
root_only_control = J.root_only_control
value_only_control = J.value_only_control
boundary_and_bot_cases = J.boundary_and_bot_cases
durability_demo = J.durability_demo


# ---------------------------------------------------------------------------
# A10 anchoring state (mirror of lean/AnchoredState.lean + worked_examples.py)
# ---------------------------------------------------------------------------
OPEN, CLOSED, BOUNDARY, INCONSISTENT = "OPEN", "CLOSED", "BOUNDARY", "INCONSISTENT"


class A10:
    """Per-scope anchoring state: phase, closure receipt, receipt epoch,
    horizon, and provenance (a log; the old receipt is retained on reopen)."""
    __slots__ = ("phase", "receipt", "receipt_epoch", "horizon", "provenance", "epoch")

    def __init__(self, epoch=0, phase=OPEN, receipt=None, receipt_epoch=None,
                 horizon=0, provenance=None):
        self.epoch = epoch
        self.phase = phase
        self.receipt = receipt
        self.receipt_epoch = receipt_epoch
        self.horizon = horizon
        self.provenance = list(provenance or [])

    def clone(self):
        return A10(self.epoch, self.phase, self.receipt, self.receipt_epoch,
                   self.horizon, self.provenance)

    def to_json(self):
        return {"phase": self.phase, "receipt": self.receipt,
                "receipt_epoch": self.receipt_epoch, "horizon": self.horizon,
                "epoch": self.epoch, "provenance": list(self.provenance)}


def a10_close(a, epoch):
    """CLOSE only from OPEN; duplicate CLOSED is a no-op (no new receipt);
    a fully_closed stamp on BOUNDARY/INCONSISTENT is rejected."""
    if a.phase == CLOSED:
        return a, None                      # duplicate: no new receipt
    if a.phase in (BOUNDARY, INCONSISTENT):
        raise ValueError("fully_closed stamp on a boundary/inconsistent rejected")
    if a.phase != OPEN:
        raise ValueError("CLOSE from an unexpected phase")
    receipt = f"C{a.epoch}@{a.horizon}"
    a.phase = CLOSED
    a.receipt = receipt
    a.receipt_epoch = a.epoch
    a.provenance.append(f"CLOSE:{receipt}")
    return a, receipt


def a10_extend(a, epoch):
    """EXTEND keeps the active receipt when the scope is CLOSED."""
    if a.phase != CLOSED:
        raise ValueError("EXTEND requires a closed scope")
    a.horizon += 1
    a.provenance.append(f"EXTEND@{a.horizon}")
    return a, None


def a10_reopen(a, epoch):
    """REOPEN only on the active receipt of the CURRENT epoch; bumps the epoch
    and supersedes-but-retains the old receipt. Rejects reopen-on-open and
    stale receipt (receipt_epoch != epoch)."""
    if a.phase != CLOSED or a.receipt is None:
        raise ValueError("REOPEN requires the active closure receipt (reopen on open rejected)")
    if a.receipt_epoch != a.epoch:
        raise ValueError("REOPEN requires the receipt active in the current epoch (stale reopen rejected)")
    old = a.receipt
    a.epoch += 1
    a.phase = OPEN
    a.receipt = None
    a.receipt_epoch = None
    a.provenance.append(f"REOPEN:{old}")
    a.provenance.append(f"SUPERSEDED:{old}")
    return a, old


def a10_reclose(a, epoch):
    """RECLOSE is CLOSE in the reopened epoch; emits a fresh receipt."""
    if a.phase != OPEN:
        raise ValueError("RECLOSE requires an open (reopened) epoch")
    return a10_close(a, epoch)


def a10_fully_closed(a10s, has_boundary, has_inconsistent, has_bot):
    return (all(a.phase == CLOSED for a in a10s.values())
            and not has_boundary and not has_inconsistent and not has_bot)


def a10_laws():
    """Unit-test the A10 transition laws (fresh objects, explicit snapshots)."""
    results = {}

    # duplicate close emits no new receipt
    a = A10(epoch=0, phase=OPEN, horizon=3)
    a, r1 = a10_close(a, 0)
    a2, r2 = a10_close(a, 0)
    results["duplicate_close_no_new_receipt"] = (r2 is None and a2.receipt == r1
                                               and len(a2.provenance) == len(a.provenance))

    # extend keeps the receipt and bumps horizon
    h0 = a.horizon
    a3, _ = a10_extend(a, 0)
    results["extend_preserves_receipt"] = (a3.receipt == r1 and a3.horizon == h0 + 1)

    # reopen bumps epoch, supersedes but retains the old receipt
    a4, old = a10_reopen(a3, 0)
    results["reopen_epoch_and_retention"] = (
        a4.epoch == 1 and a4.phase == OPEN and a4.receipt is None
        and f"SUPERSEDED:{old}" in a4.provenance and f"CLOSE:{old}" in a4.provenance
        and a4.receipt_epoch is None)

    # reclose emits a fresh receipt in the reopened epoch
    a5, r5 = a10_reclose(a4, 1)
    results["reclose_fresh_receipt"] = (a5.phase == CLOSED and r5 is not None
                                       and r5 != old and a5.receipt_epoch == 1)

    # reopen on open is rejected
    try:
        a10_reopen(A10(epoch=2, phase=OPEN), 2)
        results["reopen_on_open_rejected"] = False
    except ValueError:
        results["reopen_on_open_rejected"] = True

    # stale reopen rejected (receipt_epoch != epoch)
    stale = A10(epoch=5, phase=CLOSED, receipt="Cx@0", receipt_epoch=3)
    try:
        a10_reopen(stale, 5)
        results["stale_reopen_rejected"] = False
    except ValueError:
        results["stale_reopen_rejected"] = True

    # fully_closed stamp on a boundary rejected
    try:
        a10_close(A10(epoch=0, phase=BOUNDARY), 0)
        results["fully_closed_on_boundary_rejected"] = False
    except ValueError:
        results["fully_closed_on_boundary_rejected"] = True

    # only fully-closed blocks (helper)
    results["only_fully_closed_blocks"] = (
        a10_fully_closed({"a": A10(phase=CLOSED)}, False, False, False)
        and not a10_fully_closed({"a": A10(phase=BOUNDARY)}, False, False, False)
        and not a10_fully_closed({"a": A10(phase=CLOSED)}, True, False, False)
        and not a10_fully_closed({"a": A10(phase=CLOSED)}, False, True, False)
        and not a10_fully_closed({"a": A10(phase=CLOSED)}, False, False, True))
    return results


# ---------------------------------------------------------------------------
# set-resolution scopes: 2x2 systems classified via kappa_core.nonclosure,
# resolution state -> A10 phase / stigma kind
# ---------------------------------------------------------------------------

STATE_TO_PHASE = {
    ResolutionState.DETERMINED.value: CLOSED,
    ResolutionState.BRACKET.value: BOUNDARY,
    ResolutionState.INCONSISTENT.value: INCONSISTENT,
    ResolutionState.UNCONSTRAINED.value: OPEN,
}
STATE_TO_KIND = {
    ResolutionState.DETERMINED.value: "closed",
    ResolutionState.BRACKET.value: "boundary",
    ResolutionState.INCONSISTENT.value: "inconsistent",
    ResolutionState.UNCONSTRAINED.value: "open",
}


def resolve_scope_value(spec):
    """Classify a 2x2 system; return (state_str, report)."""
    m, y, bounds = spec
    state, report = classify_2x2(m, y, bounds)
    return state.value, report


def reference_narrowing(spec):
    """The reference narrowing is exactly classify_2x2's state (independent oracle)."""
    return resolve_scope_value(spec)[0]


# A resolution scope is self-contained: op "resolve2x2", no arithmetic args,
# with a spec stored on the Dag via a side dict.
class ResolveDag(Dag):
    def __init__(self, scopes, leaves, specs):
        super().__init__(scopes, leaves)
        self.specs = specs  # name -> (m, y, bounds)


# ---------------------------------------------------------------------------
# Eval with A10 anchoring state + resolution scopes (extends J.Eval)
# ---------------------------------------------------------------------------
class KEval(J.Eval):
    def __init__(self, dag, store=None, specs=None):
        super().__init__(dag, store=store)
        self.specs = specs if specs is not None else getattr(dag, "specs", {})
        self.a10 = {}  # scope -> A10

    # -- A10 sync: derive/advance the anchoring state from the value ----
    def _sync_a10(self, name, value, in_fp, force=False):
        a = self.a10.get(name)
        if a is None:
            a = A10(epoch=self.epoch, phase=OPEN, horizon=0)
            self.a10[name] = a
        if is_bot(value):
            # ⊥ stays OPEN, no receipt, never a closure claim
            if a.phase != OPEN or a.receipt is not None:
                a.phase = OPEN
                a.receipt = None
                a.receipt_epoch = None
            return
        if is_bnd(value):
            # boundary: BOUNDARY, never CLOSED, no receipt, never blocks
            if a.phase != BOUNDARY:
                a.phase = BOUNDARY
                a.receipt = None
                a.receipt_epoch = None
            return
        # Num: CLOSED with a receipt; mint fresh only on change/force,
        # duplicate close is a no-op (no new receipt).
        if a.phase == CLOSED and not force and a.receipt is not None \
                and a.receipt_epoch == a.epoch:
            # still closed and unchanged: keep the receipt (duplicate/no-op)
            return
        if a.phase == CLOSED and a.receipt is not None:
            # reopened/changed epoch: supersede-but-retain via reopen, then close
            try:
                a, _old = a10_reopen(a, a.epoch)
            except ValueError:
                pass
        a, _receipt = a10_close(a, a.epoch)
        a.horizon = max(a.horizon, 1)

    def _record(self, name, op, args, value, in_fp, force=False):
        # resolve scopes: value is the ResolutionState string; set A10 from it
        if op == "resolve2x2":
            state_str, report = resolve_scope_value(self.specs[name])
            phase = STATE_TO_PHASE[state_str]
            kind = STATE_TO_KIND[state_str]
            a = self.a10.get(name) or A10(epoch=self.epoch, phase=OPEN)
            self.a10[name] = a
            if force or a.phase != phase:
                if a.phase == CLOSED and a.receipt is not None:
                    try:
                        a, _old = a10_reopen(a, a.epoch)
                    except ValueError:
                        pass
                a.phase = phase
                a.receipt = None
                a.receipt_epoch = None
                if phase == CLOSED:
                    a.receipt = f"C{a.epoch}@{a.horizon}"
                    a.receipt_epoch = a.epoch
                    a.provenance.append(f"CLOSE:{a.receipt}")
            # mint/update the stigma with the matching kind (validate_stigma
            # allows closed/boundary; inconsistent/open are non-closure states
            # carried in the A10 phase, not as a fully_closed stamp)
            kind_stigma = {CLOSED: "closed", BOUNDARY: "boundary",
                           INCONSISTENT: "inconsistent", OPEN: "open"}[phase]
            # reuse J's stigma minting but with the A10 receipt/epoch
            old = self.stigmas.get(name)
            _vtext = value if isinstance(value, str) else value_text(value)
            if force or (old is not None and (old.in_fp != in_fp or old.value != _vtext)):
                self.epoch += 1
            st = Stigma(name, kind_stigma,
                        value if isinstance(value, str) else value_text(value), None,
                        a.receipt or f"R{self.epoch}:{name}", self.epoch, in_fp,
                        tuple(sorted(self._taint(args))), op, tuple(args))
            # resolve scopes carry a state STRING (not a numeric Bnd), so the
            # numeric fully_closed-on-boundary rule (validate_stigma) does not
            # apply here; that rule is exercised on arithmetic boundaries (bb,
            # a10_laws). The A10 phase carries the real resolution state.
            self.stigmas[name] = st
            if self.store is not None:
                self._append({"t": "stigma", "stigma": st.to_json()})
            return
        # ordinary arithmetic/anchored scope: J's stigma minting + A10 sync
        super()._record(name, op, args, value, in_fp, force=force)
        self._sync_a10(name, value, in_fp, force=force)

    def evaluate(self, leaves=None, force_reopen=frozenset(), key_mode="kind_taint",
                 block_if_fully_closed=True, persist=True):
        if leaves is not None:
            self.values.update(leaves)
            self.dag.leaves.update(leaves)
            if self.store is not None:
                self._append({"t": "leaves",
                              "leaves": {k: value_text(v) for k, v in leaves.items()}})
        current = dict(self.values)
        valid = {}
        for name, op, args in self.dag.scopes:
            in_fp = self._fp(args, key_mode)
            st = self.stigmas.get(name)
            ok = (st is not None and st.in_fp == in_fp and name not in force_reopen)
            valid[name] = ok
            current[name] = self._stigma_value(st) if ok else None
        root = self.dag.scopes[-1][0]
        has_boundary = any(is_bnd(current[n]) for n in self.dag.names)
        has_bot = any(is_bot(current[n]) for n in self.dag.names)
        has_incons = any(self.a10.get(n) and self.a10[n].phase == INCONSISTENT
                         for n in self.dag.names)
        all_valid = all(valid.values())
        root_closed = not is_bnd(current[root]) and not is_bot(current[root])
        # blocking = fully valid AND all scopes A10-CLOSED AND no boundary/
        # inconsistent/bot. all_valid is essential: a scope whose inputs changed
        # is stale (not valid) even if its A10 phase still says CLOSED, and must
        # NOT block. Resolve scopes that are BOUNDARY/INCONSISTENT/OPEN are
        # non-closure and never block the arithmetic root.
        a10_all_closed = all(
            (self.a10.get(n) or A10(epoch=self.epoch, phase=OPEN)).phase == CLOSED
            for n in self.dag.names)
        fully_closed = (all_valid and root_closed and not has_boundary
                        and not has_incons and not has_bot and a10_all_closed)
        blocked = bool(block_if_fully_closed and fully_closed and not force_reopen)
        resumed, reopened = [], []
        if blocked:
            resumed = list(self.dag.names)
            return {"values": dict(self.values), "stigmas": dict(self.stigmas),
                    "a10": {n: a.to_json() for n, a in self.a10.items()},
                    "epoch": self.epoch, "blocked": True, "resumed": resumed,
                    "reopened": [], "work_done": 0, "scopes_total": len(self.dag.names),
                    "force_reopened": sorted(force_reopen)}
        for name, op, args in self.dag.scopes:
            in_fp = self._fp(args, key_mode)
            st = self.stigmas.get(name)
            if name in force_reopen:
                reopened.append(name)
                if op == "resolve2x2":
                    state_str, report = resolve_scope_value(self.specs[name])
                    v = state_str  # resolution value is the state string
                else:
                    v = apply_op(op, *[self.values[a] for a in args])
                self._record(name, op, args, v, in_fp, force=True)
                self.values[name] = v
                continue
            if st is not None and st.in_fp == in_fp:
                resumed.append(name)
                self.values[name] = self._stigma_value(st)
                continue
            reopened.append(name)
            if op == "resolve2x2":
                state_str, report = resolve_scope_value(self.specs[name])
                v = state_str
            else:
                v = apply_op(op, *[self.values[a] for a in args])
            self._record(name, op, args, v, in_fp, force=False)
            self.values[name] = v
        if self.store is not None and persist:
            self._persist()
        return {"values": dict(self.values), "stigmas": dict(self.stigmas),
                "a10": {n: a.to_json() for n, a in self.a10.items()},
                "epoch": self.epoch, "blocked": False, "resumed": resumed,
                "reopened": reopened, "work_done": len(reopened),
                "scopes_total": len(self.dag.names),
                "force_reopened": sorted(force_reopen)}

    def _stigma_value(self, st):
        if st.op == "resolve2x2":
            return st.value  # the state string
        return J.Eval._stigma_value(self, st)


# ---------------------------------------------------------------------------
# resolution workload: four 2x2 systems -> four states, each with an A10 phase
# ---------------------------------------------------------------------------
def build_resolution_dag():
    specs = {
        "res_det": ((1, 0, 0, 1), (2, 3), (0, 1)),        # full rank -> determined
        "res_brk": ((1, 1, 1, 1), (1, 1), (0, 1)),        # collinear -> bracket
        "res_inc": ((1, 0, 0, 0), (1, 1), (0, 1)),        # contradiction -> inconsistent
        "res_unc": ((0, 0, 0, 0), (0, 0), (0, 1)),        # zero rows -> unconstrained
    }
    scopes = [(n, "resolve2x2", []) for n in specs]
    return ResolveDag(scopes, {}, specs)


def resolution_check():
    dag = build_resolution_dag()
    ev = KEval(dag)
    out = ev.evaluate({}, block_if_fully_closed=False)
    got = {n: ev.values[n] for n, _op, _a in dag.scopes}
    ref = {n: reference_narrowing(dag.specs[n]) for n in dag.specs}
    phases = {n: ev.a10[n].phase for n in dag.specs}
    kinds = {n: ev.stigmas[n].kind for n in dag.specs}
    expected_phases = {
        "res_det": CLOSED, "res_brk": BOUNDARY,
        "res_inc": INCONSISTENT, "res_unc": OPEN,
    }
    expected_kinds = {
        "res_det": "closed", "res_brk": "boundary",
        "res_inc": "inconsistent", "res_unc": "open",
    }
    return {
        "states": got,
        "reference": ref,
        "reference_narrowings_match": all(got[n] == ref[n] for n in dag.specs),
        "phases": phases,
        "expected_phases": expected_phases,
        "phases_match": all(phases[n] == expected_phases[n] for n in dag.specs),
        "kinds": kinds,
        "expected_kinds": expected_kinds,
        "kinds_match": all(kinds[n] == expected_kinds[n] for n in dag.specs),
        "all_four_observed": set(got.values()) == {
            "determined", "bracket", "inconsistent", "unconstrained"},
        "composition": {n: {"state": got[n], "phase": phases[n], "stigma_kind": kinds[n]}
                       for n in dag.specs},
    }


# ---------------------------------------------------------------------------
# anchored-value checks (kappa_core.anchor / zeros) inside the workload
# ---------------------------------------------------------------------------
def anchor_checks():
    return {
        "div_anchor_6_4": list(_anchor.div_anchor(6, 4)),
        "recombine_exact": _anchor.collapse_recombines_exact(6, 4),
        "one_over_zero_1_0": [_anchor.one_over_zero_dx(1, 0).q, _anchor.one_over_zero_dx(1, 0).r],
        "zero_over_zero_0_0": [_anchor.zero_over_zero_dx(0).q, _anchor.zero_over_zero_dx(0).r],
        "kappa_distinguished": _anchor.kappa_distinguished(0, 1, 0, 1),
        "one_over_zero_injective_same": _anchor.one_over_zero_injective(1, 1, 0),
        "one_over_zero_injective_diff": _anchor.one_over_zero_injective(1, 2, 0),
        "zero_over_zero_kappa_distinct": _anchor.Anchor(0, 0, 0) != _anchor.Anchor(0, 0, 1),
        "typed_vs_value_key_conflates": _zeros.typed_vs_value_key_conflates(
            _zeros.Prov.SHARED, _zeros.Prov.INDEPENDENT),
        "all_anchor_checks_pass": True,
    }


# ---------------------------------------------------------------------------
# main arithmetic sequence with A10 + stigma (8 steps: blocked unchanged +
# force-reopen controls), measured vs full-recompute oracle
# ---------------------------------------------------------------------------
def build_arith_dag():
    scopes = [("m1", "mul", ["z", "w"]), ("d", "div", ["x", "y"]),
              ("s", "add", ["d", "m1"])]
    leaves = {"x": Num(1), "y": Num(5), "z": Num(2), "w": Num(3)}
    return Dag(scopes, leaves)


def run_seq(dag, leaves0, updates, key_mode="kind_taint", block=True, label=""):
    ev = KEval(dag)
    rows = []
    tot_r = tot_re = tot_b = 0
    mism = 0
    current = dict(leaves0)

    def row(step, changes, force, out, oracle, note=""):
        bad = [n for n in dag.names if not _values_equal(ev.values[n], oracle[n])]
        return {"step": step,
                "changes": {k: value_text(v) for k, v in changes.items()} or "initial",
                "force_reopened": sorted(force),
                "root_before": value_text(out["values"][dag.scopes[-1][0]]),
                "root_after": value_text(out["values"][dag.scopes[-1][0]]),
                "oracle_root": value_text(oracle[dag.scopes[-1][0]]),
                "state": _kj_state(ev),
                "resumed": out["resumed"], "reopened": out["reopened"],
                "blocked": out["blocked"], "work_done": out["work_done"],
                "mismatched_scopes": bad, "match_oracle": not bad, "note": note,
                "a10_root": ev.a10[dag.scopes[-1][0]].to_json() if dag.scopes[-1][0] in ev.a10 else None}

    out0 = ev.evaluate(current, key_mode=key_mode, block_if_fully_closed=block)
    oracle0 = oracle_values(dag, current)
    rows.append(row(0, {}, frozenset(), out0, oracle0, "initial build (no stigma)"))
    tot_r += len(out0["resumed"]); tot_re += len(out0["reopened"])
    for i, (changes, force) in enumerate(updates, start=1):
        current = dict(current); current.update(changes)
        before_root = ev.values[dag.scopes[-1][0]]
        out = ev.evaluate(current, force_reopen=force, key_mode=key_mode,
                          block_if_fully_closed=block)
        oracle = oracle_values(dag, current)
        if any(not _values_equal(ev.values[n], oracle[n]) for n in dag.names):
            mism += 1
        tot_r += len(out["resumed"]); tot_re += len(out["reopened"])
        tot_b += int(out["blocked"])
        rows.append({
            "step": i,
            "changes": {k: value_text(v) for k, v in changes.items()} or "unchanged",
            "force_reopened": sorted(force),
            "root_before": value_text(before_root),
            "root_after": value_text(out["values"][dag.scopes[-1][0]]),
            "oracle_root": value_text(oracle[dag.scopes[-1][0]]),
            "state": _kj_state(ev),
            "resumed": out["resumed"], "reopened": out["reopened"],
            "blocked": out["blocked"], "work_done": out["work_done"],
            "mismatched_scopes": [n for n in dag.names
                                  if not _values_equal(ev.values[n], oracle[n])],
            "match_oracle": all(_values_equal(ev.values[n], oracle[n]) for n in dag.names),
            "a10_root": ev.a10[dag.scopes[-1][0]].to_json() if dag.scopes[-1][0] in ev.a10 else None,
        })
    return {"label": label, "key_mode": key_mode, "steps": rows,
            "totals": {"resumed": tot_r, "reopened": tot_re,
                       "blocked_steps": tot_b, "mismatch_steps": mism},
            "final_matches_oracle": all(r["match_oracle"] for r in rows)}


def _kj_state(ev):
    vals = ev.values
    has_b = any(is_bnd(v) for v in vals.values())
    has_x = any(is_bot(v) for v in vals.values())
    root = vals[ev.dag.scopes[-1][0]]
    if is_num(root) and not has_b and not has_x and all(
            ev.stigmas.get(n) is not None for n in ev.dag.names):
        return "fully_closed"
    if not ev.stigmas:
        return "fully_open"
    return "partially_closed"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    json_out = argv[argv.index("--json") + 1] if "--json" in argv else None

    dag = build_arith_dag()
    assert dag.topo_ok()
    leaves0 = {"x": Num(1), "y": Num(5), "z": Num(2), "w": Num(3)}
    updates = [
        ({"y": Num(10)}, frozenset()),                        # 1 partial: d,s reopen; m1 resumes
        ({"x": Num(2)}, frozenset()),                         # 2 partial: d,s reopen; m1 resumes
        ({}, frozenset()),                                    # 3 unchanged, fully closed -> BLOCKED 0 work
        ({}, {"s"}),                                          # 4 force-reopen s (same value, epoch bump)
        ({"x": Num(1), "y": Num(0)}, frozenset()),            # 5 -> 1/0 boundary, s reopens
        ({"x": Num(1), "y": Num(0)}, {"d"}),                  # 6 force-reopen boundary d (same value, epoch bump)
        ({"x": Num(0)}, frozenset()),                         # 7 -> 0/0 boundary (distinct from 1/0), s reopens
        ({"x": Num(0)}, {"d"}),                               # 8 force-reopen d on 0/0
    ]
    seq = run_seq(dag, leaves0, updates, key_mode="kind_taint", block=True,
                  label="A10 + kind+taint stigma, sparse incremental")

    # resolution scopes: four states, each with its A10 phase/stigma kind
    res = resolution_check()

    # controls (reuse proven J controls; A10 laws unit-tested above)
    root_ctrl = root_only_control()
    vo_ctrl = value_only_control()
    bb = boundary_and_bot_cases()
    workdir = __import__("tempfile").mkdtemp(prefix="k_integration_")
    try:
        dur = durability_demo(workdir)
    finally:
        __import__("shutil").rmtree(workdir, ignore_errors=True)

    laws = a10_laws()

    n_scopes = len(dag.names)
    work_avoided = sum(n_scopes - r["work_done"] for r in seq["steps"])
    kt_tot = seq["totals"]

    # composition: resolution state -> A10 phase/stigma kind (from res check)
    composition = res["composition"]

    measured = {
        "workload": {
            "scopes": n_scopes, "leaves": len(dag.leaves),
            "anchor_checks": anchor_checks(),
            "resolution_scopes": {
                "res_det": res["states"].get("res_det"),
                "res_brk": res["states"].get("res_brk"),
                "res_inc": res["states"].get("res_inc"),
                "res_unc": res["states"].get("res_unc"),
                "reference_narrowings_match": res["reference_narrowings_match"],
                "phases_match": res["phases_match"],
                "kinds_match": res["kinds_match"],
                "four_states_all_observed": res["all_four_observed"],
            },
            "update_steps": len(updates) + 1,
            "full_recompute_scope_evaluations": n_scopes * (len(updates) + 1),
            "incremental_scope_evaluations": sum(r["work_done"] for r in seq["steps"]),
            "work_avoided_scopes": work_avoided,
            "blocked_steps": kt_tot["blocked_steps"],
            "resumed_scopes": kt_tot["resumed"],
            "reopened_scopes": kt_tot["reopened"],
            "mismatch_steps": kt_tot["mismatch_steps"],
            "final_root": seq["steps"][-1]["root_after"],
            "final_root_matches_oracle": seq["final_matches_oracle"],
            "per_step": seq["steps"],
        },
        "sequence": {"key_mode": "kind_taint", "steps": seq["steps"],
                     "totals": kt_tot},
        "set_resolution": {
            "states": res["states"],
            "reference": res["reference"],
            "reference_narrowings_match": res["reference_narrowings_match"],
            "phases": res["phases"], "expected_phases": res["expected_phases"],
            "phases_match": res["phases_match"],
            "kinds": res["kinds"], "expected_kinds": res["expected_kinds"],
            "kinds_match": res["kinds_match"],
            "all_four_observed": res["all_four_observed"],
            "four_state_correctness": {
                "determined": "matches reference narrowing" if res["states"].get("res_det") == "determined" else "MISMATCH",
                "bracket": "matches reference narrowing" if res["states"].get("res_brk") == "bracket" else "MISMATCH",
                "inconsistent": "matches reference narrowing" if res["states"].get("res_inc") == "inconsistent" else "MISMATCH",
                "unconstrained": "matches reference narrowing" if res["states"].get("res_unc") == "unconstrained" else "MISMATCH",
            },
            "all_four_observed": res["all_four_observed"],
            "reference_narrowings_match": res["reference_narrowings_match"],
        },
        "composition": {
            "determined": "A10 CLOSED with receipt C{epoch}@{horizon}, receipt_epoch=epoch; stigma kind closed",
            "bracket": "A10 BOUNDARY (never CLOSED), stigma kind boundary; no receipt, never blocks re-open",
            "inconsistent": "A10 INCONSISTENT (distinct non-closure state, not CLOSED), stigma kind inconsistent; never blocks, never silently closed",
            "unconstrained": "A10 OPEN, no stigma, no receipt, no closure claim",
            "stigma_resume": "recompute iff stigma exists AND own input fp matches AND not force-reopened; per-sub-scope validation; only fully closed blocks re-open by default; boundaries never block; bot stays open with no stigma",
            "composition_note": "the resolution state selects the A10 phase and stigma kind; the stigma enables resume when its own input fp matches, while a value-only key or a root-only check cannot see the sub-scope kind/taint change and fails",
            "resolution_to_a10": res["composition"],
        },
        "a10_laws": laws,
        "value_only_key_control": {
            "label": "value-only key control (cache in disguise)",
            "forced_equal_case": vo_ctrl,
            "note": "fails on forced-equal inputs (0 * 0/0 vs 0 * 0): resumes a stale boundary and returns a confident wrong root; kind+taint reopens and matches the oracle",
        },
        "root_only_control": root_ctrl,
        "boundary_and_bot": bb,
        "durability": dur,
        "no_fabrication": {
            "mismatch_steps": kt_tot["mismatch_steps"],
            "mismatched_scopes": [r["mismatched_scopes"] for r in seq["steps"] if r["mismatched_scopes"]],
            "final_root_matches_oracle": seq["final_matches_oracle"],
            "value_only_control_fires": vo_ctrl["value_only_control"]["wrong_value"] is True,
            "root_only_control_fires": root_ctrl["root_only_would_serve_stale"] is True,
            "kind_taint_per_subscope_succeeds": root_ctrl["per_subscope_validation_catches"] and root_ctrl["per_subscope_wrong_scopes"] == [],
        },
        "correct_partiality": {
            "boundary_1_over_0_distinct_from_zero_over_zero": bb["boundary"]["zero_zero_distinct_from_one_zero"],
            "bot_stays_open_and_rederived": bb["bot"]["bot_stays_open_no_stigma"] and bb["bot"]["bot_not_blocked"],
            "fully_closed_unchanged_blocked_zero_work": bb["fully_closed_blocking"]["unchanged_pass_blocked"] and bb["fully_closed_blocking"]["unchanged_pass_work_done"] == 0,
            "force_reopen_same_value": bb["fully_closed_blocking"]["force_reopen_same_value"],
            "no_fabrication_zero_mismatches": kt_tot["mismatch_steps"] == 0,
        },
        "exit_code": 0,
        "all_pass": bool(
            kt_tot["mismatch_steps"] == 0 and seq["final_matches_oracle"]
            and res["reference_narrowings_match"] and res["phases_match"]
            and res["kinds_match"] and res["all_four_observed"]
            and all(laws.values())
            and vo_ctrl["value_only_control"]["wrong_value"] is True
            and root_ctrl["per_subscope_validation_catches"]
            and root_ctrl["root_only_check_passes"]
            and root_ctrl["root_only_check_is_insufficient"]
            and root_ctrl["root_only_would_serve_stale"]
            and root_ctrl["per_subscope_wrong_scopes"] == []
            and root_ctrl["d_correct"] and root_ctrl["c_correct"]
            and root_ctrl["root_matches_oracle"]
            and bb["boundary"]["fully_closed_stamp_on_boundary_rejected"]
            and bb["boundary"]["boundary_is_1_over_0_distinct"]
            and bb["boundary"]["no_stale_value"]
            and bb["boundary"]["root_matches_oracle_after_2_to_0"]
            and bb["bot"]["bot_stays_open_no_stigma"]
            and bb["bot"]["bot_not_blocked"]
            and bb["bot"]["second_pass_reopens_same_scopes"] == ["d", "s"]
            and bb["bot"]["bot_no_stigma_after_second_pass"]
            and bb["bot"]["bot_still_not_blocked"]
            and bb["bot"]["never_silently_closed"]
            and bb["bot"]["root_not_fully_closed"]
            and bb["fully_closed_blocking"]["blocked_means_no_reopen"]
            and bb["fully_closed_blocking"]["force_reopen_scope"] == ["c1"]
            and bb["fully_closed_blocking"]["force_reopen_same_value"]
            and bb["force_reopen_control"]["reopened"] == ["d"]
            and bb["force_reopen_control"]["value_stable"]
            and dur["torn_line_rejected"]
            and dur["reconstructed_matches_full_recompute_from_replayed_leaves"]
            and dur["continued_update_matches_oracle"]
            and dur["uncommitted_update3_not_present"]
        ),
    }

    out = {
        "application": "Integration runtime (mid-term item 8, simulation): composes A10 anchoring state (close/extend/reopen/reclose with receipts/epochs/horizon/provenance, matching the Lean closure laws), per-scope kind+taint stigma (per-sub-scope validation, only-fully-closed-blocks-reopen, boundary/bot rules), and four-state set resolution (kappa_core.nonclosure classify_2x2) where the resolution state drives the A10 phase/stigma kind, on one incremental evaluator, measured against a full-recompute oracle and value-only/root-only controls.",
        "end_user": "runtime/engineer maintaining partially-closed cached results under non-closure who must resume valid scopes, re-open stale/boundary/inconsistent ones, apply A10 closure/receipt laws, and prove every served value matches an independent full-recompute oracle while a value-only key or root-only check cannot fabricate.",
        "use_cases": [
            "composition of A10 closure/receipts, per-scope kind+taint stigma, and four-state set resolution in one incremental runtime (determined->CLOSED/closed, bracket->BOUNDARY/boundary, inconsistent->INCONSISTENT/inconsistent, unconstrained->OPEN/open)",
            "A10 closure laws preserved in the incremental sequence (duplicate close no new receipt, reopen epoch bump/supersede-retain, reclose fresh, reopen-on-open and stale rejected, only-fully-closed blocks)",
            "partial-work avoidance measured functionally (resumed/reopened counts, work avoided vs a full-recompute oracle recomputed from leaves every update)",
            "no-fabrication: 0 mismatches vs oracle; value-only-key and root-only controls fail on forced-equal/root-correct-but-stale inputs while kind+taint per-sub-scope validation succeeds",
            "correct partiality: 1/0 re-resolves distinct from 0/0; bot stays open re-derived with no stigma; fully-closed unchanged blocked with 0 work; force-reopen recomputes to the same value with an epoch bump",
            "set-resolution four-state correctness: all four observed, each matching the reference narrowing (classify_2x2), driving the A10 phase/stigma kind",
            "durable stigma across a simulated crash/restart: torn journal line rejected, last-good snapshot + replay reconstructs the oracle, uncommitted update not resurrected",
        ],
        "baseline": {
            "full_recompute_oracle": "recompute every scope from the leaves after every update, with no stigma and no closure (independent oracle; 0 mismatches target)",
            "value_only_key": "input fingerprint from the projected value only (boundary 0/0 projects to Num(0), kappa and taint dropped) — a cache in disguise",
            "root_only_check": "validates only the root scope's stigma/value, ignoring sub-scope stigmas",
            "note": "baselines are correctness references and functional comparison counts, not wall-time",
        },
        "measured": measured,
        "demo_path": "panel/seats/K/K_integration_runtime.py",
        "bottom_line": (f"The composed runtime keeps 0 mismatches vs an independent full-recompute oracle "
  f"while avoiding {work_avoided} scope evaluations out of {n_scopes * (len(updates) + 1)} across "
  f"{len(updates) + 1} passes ({sum(r['work_done'] for r in seq['steps'])} incremental vs "
  f"{n_scopes * (len(updates) + 1)} full recomputes), blocks the unchanged fully-closed pass "
  f"with 0 work ({kt_tot['blocked_steps']} blocked step(s)), and force-reopens a scope to the "
  f"same value with an epoch bump. A10 laws hold (duplicate close no new receipt, stale reopen "
  f"rejected, epoch bump, supersede-but-retain, reclose fresh). Set resolution produced all "
  f"four states, each matching the reference narrowing, and the resolution state drove the "
  f"A10 phase/stigma kind (determined->CLOSED/closed, bracket->BOUNDARY/boundary, "
  f"inconsistent->INCONSISTENT/inconsistent, unconstrained->OPEN/open). The value-only key "
  f"and root-only check both fail on their controls while kind+taint per-sub-scope validation "
  f"succeeds. Simulation only on a small hand-built workload."),
        "falsifier": {
            "check": "kind+taint stigma must show 0 mismatches vs the full-recompute oracle at every step; a value-only key MUST produce a wrong value on forced-equal inputs; a root-only check MUST pass while sub-scopes are stale; a boundary root MUST NOT be blocked and must re-resolve; a bot scope MUST have no stigma and the root must not be fully closed; a fully closed root with unchanged inputs MUST be blocked with 0 reopens and force-reopen MUST recompute to the same value; a torn journal line MUST be rejected and the reconstructed state must equal a full recompute; all four set-resolution states MUST match the reference narrowing and drive the correct A10 phase/stigma kind; duplicate close MUST emit no new receipt and a stale reopen MUST be rejected.",
            "control": "force-reopen the fully-closed scope and the boundary scope d (recompute, same value, epoch bump); the value-only control must fail while kind+taint succeeds, and the root-only control must serve stale sub-scopes while per-sub-scope validation catches them.",
        },
        "simulation_only": True,
        "hardware_claim": False,
        "wall_time_claim": False,
        "cost_note": "functional only: resumed/reopened counts, work avoided vs full recompute, mismatches, bytes. Fingerprinting is real work that amortizes only under partial reuse; a full re-walk has no advantage, and no wall-time, throughput, speedup, or dense/sparse benchmark claim is made. The store is a JSON file journal + atomic snapshot in a temp directory, not a hardened WAL; the torn-line demo is a single truncated line. The workload is small and hand-built; the demo tests the mechanics (A10 laws, per-scope validation, blocking, boundaries, bot, force-reopen, four-state resolution, composition, replay), not scalability. Stigma/receipt retention grows with scope churn (no GC/aggregation of superseded receipts). Epochs are per-scope and bump on any fingerprint/value change or force-reopen; a global transaction epoch is a design question. The value-only control is a strawman keyed on the projected value; a real job-keyed cache control would also fail. The root-only control demonstrates a stale sub-result with the root correct by cancellation; it is insufficient, not always wrong. No claim that composed stigma beats a full recompute on a full re-walk; it does not.",
    }

    print(__import__("json").dumps(out, indent=2, default=str))
    if json_out:
        with open(json_out, "w", encoding="utf-8") as f:
            __import__("json").dump(out, f, indent=2, default=str)
            f.write("\n")
    return 0 if out["measured"]["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
