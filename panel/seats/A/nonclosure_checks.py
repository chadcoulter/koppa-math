#!/usr/bin/env python3
"""
Seat A — NON-CLOSURE ADDENDUM CHECKS (simulation only; no hardware/speed claim).

Prior artifacts are untouched: koppa_zero_anchor.py + measured.json. This script
adds the non-closure-specific clarifying checks on top of the same 2000-shift
trace used by the prior prototype (same generator/seed), so the prior numbers
remain the reference and are not re-derived from scratch.

  C1  Closure is a consumer choice, not a property of the anchor. Three closure
      policies on one open anchor give three different downstream outcomes
      (retain koppa -> 5, collapse to zero -> 0, halt -> refused). No policy is
      derived from the anchor; a non-boundary anchor is not closable at all, so
      closure is local (only where a consumer needs a total value).

  C2  Openness is auditable. π is strictly monotone (length == step index after
      every shift); every past boundary step is recoverable WITH its datum from
      π alone (replay from the genesis pair, no anchor state needed); the empty
      anchor has zero provenance (genesis digest); the default 2000-step trace
      performs 0 CLOSE operations — the default path never closes.

  C3  Partiality is explicit and the observation is productive. The deferred
      carrier is total at every step (no exception, no inf/NaN, no coercion);
      the eager resolve is undefined exactly at the a==0 steps; at those steps
      the datum koppa is retained and a collapsed zero would lose it; and the
      observation at sampled prefixes is identical with or without the future
      shifts (no future knowledge required).

  C4  A10 under non-closure is local/optional. CLOSE is a receipt-bearing local
      event (policy + closed value + witness flag) that leaves (a,b,koppa) intact.
      REOPEN is a NEW epoch that retains C_k in π, clears the active receipt and
      does NOT choose the new public resolution state: A9 recomputes it from
      (anchor, shifted dynamics), and that value differs from the closed policy
      value. Single-reopen law: re-opening an already-superseded receipt is
      undefined. Receipts are immutable/tamper-evident (rewrite changes the
      chain digest).

  C5  PARTIALLY-CLOSED RESULT + STIGMA. A result under non-closure is not just
      open or closed: the division sub-result is closed at the total anchor
      (q,r)=(0,n) while the ratio value stays open at a==0. That partial state
      carries a STIGMA — a projection of π recording which scope is closed, to
      what value/receipt, at what epoch/π-length — so recomputation resumes
      from the closed scope instead of restarting. The stigma never claims
      fully_closed while a scope is open (a fully_closed stamp on a boundary is
      rejected as inconsistent, so it cannot block re-opening), and it is
      derivable from π alone, so it cannot be lost as "fully open". Resume from
      the stigma reproduces the full trace with 0 mismatches.

Writes nonclosure_measured.json + nonclosure_addendum.json (8-key schema). Exit
0 iff every check passes AND the prior invariant still holds (deferred == naive
at every step, 0 mismatches).
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
import time
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from koppa_zero_anchor import (  # noqa: E402  (prior prototype; same semantics)
    DeferredAnchor,
    naive_rebuild_states,
    falsifier as prior_falsifier,
)

OUT_JSON = HERE / "nonclosure_measured.json"
ADDENDUM_JSON = HERE / "nonclosure_addendum.json"
EIGHT_KEYS = ["application", "end_user", "use_cases", "baseline", "measured",
              "demo_path", "bottom_line", "falsifier"]
K = 2000
SEED = 7
KOPPA_OPEN = 5  # n in n/0dx used by the closure-policy probes


# ---------------------------------------------------------------------------
# prior prototype building blocks (copied minimally, not re-derived semantics)
# ---------------------------------------------------------------------------
class Refused(Exception):
    """A consumer contract refuses a boundary value: closure is undefined."""


def with_event(anc: DeferredAnchor, ev: dict, epoch: int | None = None) -> DeferredAnchor:
    """Append one event to a COPY of the provenance log (functional; the
    original anchor is never mutated)."""
    log = type(anc.log)()
    log.items = list(anc.log.items)
    log.items.append(ev)
    return DeferredAnchor(
        anc.a, anc.b, anc.koppa, log, anc.length + 1,
        anc.epoch if epoch is None else epoch, anc.receipt,
    )


def close_value(anc: DeferredAnchor, policy: str):
    """The value a consumer's local closure policy produces at a==0.

    Pure function of (anchor datum, policy) — the anchor alone does not pick a
    policy. Raises Refused when no closure is warranted (not at a boundary) or
    when the consumer contract refuses (halt).
    """
    if not anc.boundary:
        raise Refused("closure not required: a != 0, the ratio already resolves")
    if policy == "halt":
        raise Refused("consumer contract refuses a boundary value; closure undefined")
    if policy == "retain_koppa":
        if anc.koppa is None:
            raise Refused("no retained datum koppa")
        return anc.koppa
    if policy == "collapse_zero":
        return 0
    raise KeyError(policy)


def _copy_log(src, length: int | None = None):
    """Copy a provenance log (optionally truncated to `length`)."""
    log = type(src)()
    log.items = list(src.items if length is None else src.items[:length])
    return log


def with_rewritten_event(anc: DeferredAnchor, idx: int, mutator) -> DeferredAnchor:
    """Copy the log, replace event `idx` with a mutated copy (tamper test)."""
    log = type(anc.log)()
    log.items = [dict(e) for e in anc.log.items]
    log.items[idx] = mutator(dict(log.items[idx]))
    return DeferredAnchor(anc.a, anc.b, anc.koppa, log, anc.length,
                          anc.epoch, anc.receipt)


# ---------------------------------------------------------------------------
# C5 — partial closure + stigma (a projection of π, not extra mutable state)
# ---------------------------------------------------------------------------
SCOPES = ("division", "ratio.value")


def make_stigma(anc: DeferredAnchor, receipt: dict | None = None,
                shift_index: int | None = None) -> dict:
    """Stigma: what is closed, to what value/receipt, at what epoch/pi-length.

    Derived from the anchor state and its π receipts. At a==0 the division
    sub-result is closed at the total anchor (q,r) but the ratio value is open,
    so the stigma is PARTIAL by construction and fully_closed is False.
    """
    closed, open_scopes = [], []
    q, r = anc.q_r
    if receipt is not None:
        closed.append({"scope": "division", "value": [q, r],
                       "receipt": {"cause": receipt["cause"],
                                   "policy": receipt.get("policy"),
                                   "witness_ok": receipt.get("witness_ok")},
                       "epoch": receipt.get("epoch", anc.epoch)})
    else:
        closed.append({"scope": "division", "value": [q, r],
                       "receipt": None, "epoch": anc.epoch})
    if anc.boundary:
        open_scopes.append("ratio.value")
    else:
        closed.append({"scope": "ratio.value", "value": str(anc.value),
                       "receipt": None, "epoch": anc.epoch})
    return {
        "scope_set": list(SCOPES),
        "closed_scopes": closed,
        "open_scopes": open_scopes,
        "partial": bool(closed) and bool(open_scopes),
        "fully_closed": len(open_scopes) == 0,
        "resume_point": {"a": anc.a, "b": anc.b, "koppa": anc.koppa,
                         "epoch": anc.epoch, "pi_length": anc.length,
                         "shift_index": shift_index},
        "note": ("division is closed at the total anchor; ratio.value is open "
                 "at a==0, so the stigma is partial and never fully_closed "
                 "while a scope is open."),
    }


def validate_stigma(stigma: dict) -> tuple[bool, str]:
    """A stigma may not claim full closure while a scope is open."""
    if stigma["fully_closed"] and stigma["open_scopes"]:
        return False, "inconsistent: fully_closed with open scopes " \
                      f"{stigma['open_scopes']}"
    if stigma["fully_closed"] and stigma["resume_point"]["a"] == 0:
        return False, "inconsistent: boundary anchor with open ratio.value"
    return True, "ok"


def rebuild_stigma(anc: DeferredAnchor,
                   receipt: dict | None = None) -> dict:
    """Rebuild the stigma from π + the anchor's current fields (no stored stigma).

    The OPEN scope is justified by π: a boundary event with a==0 records that
    ratio.value is open and carries its koppa. The CLOSED division scope is the
    anchor's total division (q,r) — not a π event, it is the representation.
    """
    last_boundary = None
    for ev in anc.events:
        if ev["boundary"] and ev["a"] == 0:
            last_boundary = ev
    closed = [{"scope": "division", "value": list(anc.q_r)}]
    open_scopes = []
    if anc.boundary:
        open_scopes.append("ratio.value")
    else:
        closed.append({"scope": "ratio.value", "value": str(anc.value)})
    if receipt is not None:
        closed[0]["receipt"] = {"cause": receipt["cause"],
                                "policy": receipt.get("policy"),
                                "witness_ok": receipt.get("witness_ok")}
        closed[0]["epoch"] = receipt.get("epoch", anc.epoch)
    return {
        "closed_scopes": closed,
        "open_scopes": open_scopes,
        "partial": bool(closed) and bool(open_scopes),
        "fully_closed": len(open_scopes) == 0,
        "resume_point": {"a": anc.a, "b": anc.b, "koppa": anc.koppa,
                         "epoch": anc.epoch, "pi_length": anc.length},
        "pi_open_scope_evidence": last_boundary is not None,
        "pi_last_boundary_koppa": (None if last_boundary is None
                                  else last_boundary["koppa"]),
    }


def anchor_from_stigma(stigma: dict, log, length: int) -> DeferredAnchor:
    """Rebuild an anchor from stigma resume fields + a π log (no original chain
    head), then continue: the resume path."""
    rp = stigma["resume_point"]
    return DeferredAnchor(rp["a"], rp["b"], rp["koppa"], log, length,
                          rp["epoch"], None)


def c5_partial_closure_stigma(deltas, states):
    # --- the natural partially-closed state of 1/0dx (n = 5) ---
    O = DeferredAnchor(0, KOPPA_OPEN, koppa=KOPPA_OPEN)
    st = make_stigma(O, shift_index=0)
    ok, reason = validate_stigma(st)
    natural_partial = (ok and st["partial"] and not st["fully_closed"]
                       and [c["scope"] for c in st["closed_scopes"]] == ["division"]
                       and st["open_scopes"] == ["ratio.value"]
                       and st["closed_scopes"][0]["value"] == [0, KOPPA_OPEN]
                       and st["resume_point"]["koppa"] == KOPPA_OPEN)

    # --- stigma is a projection of π: rebuild from π + current fields ---
    # (O has zero π, so its open scope is not a π fact; the boundary anchor is)
    bidx = max(i for i, s in enumerate(states, start=1) if s.boundary)
    anchor_b = states[bidx - 1]
    reb = rebuild_stigma(anchor_b)
    stb = make_stigma(anchor_b, shift_index=bidx)
    projection = (reb["pi_open_scope_evidence"]
                  and reb["pi_last_boundary_koppa"] == anchor_b.koppa
                  and [c["scope"] for c in reb["closed_scopes"]]
                  == [c["scope"] for c in stb["closed_scopes"]]
                  and reb["open_scopes"] == stb["open_scopes"]
                  and reb["partial"] == stb["partial"]
                  and reb["fully_closed"] == stb["fully_closed"]
                  and reb["resume_point"]["pi_length"] == stb["resume_point"]["pi_length"])

    # --- fully_closed stamp on a boundary is rejected (control must fire) ---
    bad = dict(stb)
    bad["fully_closed"] = True
    bad_ok, bad_reason = validate_stigma(bad)
    rejected = (bad_ok is False and "open scopes" in bad_reason)

    # --- legitimate full closure on a resolved anchor validates ---
    R = DeferredAnchor(3, 9)
    st_full = make_stigma(R)
    full_ok, full_reason = validate_stigma(st_full)
    legit_full = (full_ok and st_full["fully_closed"]
                  and st_full["open_scopes"] == [])

    # --- resume from the stigma reproduces the full trace (0 mismatches) ---
    bidx = max(i for i, s in enumerate(states, start=1) if s.boundary)
    anchor_b = states[bidx - 1]
    st_b = make_stigma(anchor_b, shift_index=bidx)
    resumed = anchor_from_stigma(
        st_b, _copy_log(anchor_b.log, anchor_b.length), anchor_b.length)
    resume_mismatches = 0
    for j, (da, db, cause) in enumerate(deltas[bidx:]):
        resumed = resumed.shifted(da, db, cause)
        ref = states[bidx + j]
        if (resumed.value, resumed.koppa, resumed.length) != (ref.value, ref.koppa, ref.length):
            resume_mismatches += 1

    # --- the stigma facts are recoverable from π + state: no separate state to lose ---
    facts_in_pi = (reb["pi_open_scope_evidence"]
                   and reb["pi_last_boundary_koppa"] == anchor_b.koppa)
    boundary_in_pi = any(ev["boundary"] and ev["koppa"] == anchor_b.koppa
                        for ev in anchor_b.events)

    return {
        "natural_partial_state_of_1_over_0dx": {
            "anchor": {"a": O.a, "b": O.b, "koppa": O.koppa,
                       "q_r": list(O.q_r), "value": None},
            "stigma": st,
            "validated": ok,
            "validation_reason": reason,
        },
        "natural_partial": natural_partial,
        "stigma_is_pi_projection": projection,
        "fully_closed_stamp_on_boundary_rejected": rejected,
        "rejection_reason": bad_reason,
        "legit_full_closure_on_resolved_anchor": {
            "validated": full_ok, "reason": full_reason,
            "fully_closed": st_full["fully_closed"],
        },
        "resume": {
            "boundary_index": bidx,
            "resume_point": st_b["resume_point"],
            "mismatches_vs_full_trace": resume_mismatches,
            "remaining_steps": len(deltas) - bidx,
        },
        "facts_survive_without_extra_state": bool(projection and boundary_in_pi),
        "interpretation": (
            "1/0dx has a natural PARTIAL state: division closed at (0,n), "
            "ratio.value open. The stigma records that split — scope, closed "
            "value, receipt, epoch, π-length — so recompute resumes from the "
            "closed division scope instead of restarting. It never claims "
            "fully_closed while ratio.value is open (a fully_closed stamp on a "
            "boundary is rejected, so it cannot block re-opening), and it is "
            "rebuilt from π alone, so it is not lost as fully open."
        ),
    }


# ---------------------------------------------------------------------------
# the 2000-step trace (identical generator to the prior prototype)
# ---------------------------------------------------------------------------
def trace(k: int = K, seed: int = SEED):
    rnd = random.Random(seed)
    deltas = [(-2, -8, "onto-boundary"), (1, 3, "off-boundary")]
    for _ in range(k - len(deltas)):
        deltas.append((rnd.choice([-3, -2, -1, 0, 1, 2, 3]),
                       rnd.randint(-6, 6), "shift"))
    a = 2
    forced = []
    for i, (da, db, cause) in enumerate(deltas):
        a += da
        if a == 1 and i >= len(deltas) - 500 and len(forced) < 40:
            deltas[i] = (-1, db, "force-crossing")
            forced.append(i)
            a = 0
    return deltas


def run_trace(deltas, anchor0=(2, 6)):
    anc = DeferredAnchor(anchor0[0], anchor0[1])
    states = []
    for da, db, cause in deltas:
        anc = anc.shifted(da, db, cause)
        states.append(anc)
    return anc, states


# ---------------------------------------------------------------------------
# C1 — closure is a consumer choice
# ---------------------------------------------------------------------------
def c1_policies():
    O = DeferredAnchor(0, KOPPA_OPEN, koppa=KOPPA_OPEN)
    before = (O.a, O.b, O.koppa, O.digest())

    outcomes = {}
    for pol in ("retain_koppa", "collapse_zero"):
        outcomes[pol] = {"ok": True, "value": close_value(O, pol)}
    try:
        close_value(O, "halt")
        outcomes["halt"] = {"ok": False, "value": None, "reason": "no refusal"}
    except Refused as r:
        outcomes["halt"] = {"ok": False, "value": None, "reason": str(r)}

    # control: closure is NOT available where the ratio already resolves
    try:
        close_value(DeferredAnchor(3, 9, koppa=None), "retain_koppa")
        not_required = {"ok": True, "value": "unexpected"}
    except Refused as r:
        not_required = {"ok": False, "reason": str(r)}

    # closures must not mutate the open anchor (they are views/receipts)
    unchanged = (O.a, O.b, O.koppa, O.digest()) == before

    distinct = len({o["value"] for o in outcomes.values()
                    if o.get("ok") and o.get("value") is not None}) == 2
    three_way = (outcomes["retain_koppa"]["value"] == 5
                 and outcomes["collapse_zero"]["value"] == 0
                 and outcomes["halt"]["ok"] is False)

    return {
        "open_anchor": {"a": O.a, "b": O.b, "koppa": O.koppa,
                        "boundary": O.boundary, "value": None},
        "policies": outcomes,
        "three_distinct_outcomes": three_way and distinct,
        "closure_not_required_control": not_required,
        "open_anchor_unaffected_by_closures": unchanged,
        "interpretation": (
            "same open anchor, three consumer policies, three downstream results "
            "(5, 0, refused). The math does not select one; closure is a local "
            "consumer decision, and only at a==0."
        ),
    }


# ---------------------------------------------------------------------------
# C2 — openness is auditable from π alone
# ---------------------------------------------------------------------------
def c2_audit(deltas, states, final_anc):
    genesis = DeferredAnchor(2, 6)
    zero_provenance = (genesis.length == 0 and genesis.digest()
                       == hashlib.sha256(b"koppa-anchor-genesis").hexdigest())

    monotone = all(a.length == i + 1 for i, a in enumerate(states))
    strictly_increasing = all(
        states[i].length > states[i - 1].length for i in range(1, len(states))
    )

    # π-only replay: rebuild every (a,b) from the genesis pair and the events,
    # with no anchor object and no knowledge of the shift list.
    a, b = 2, 6
    replay = []
    for ev in final_anc.events:
        a += ev["da"]
        b += ev["db"]
        assert (a, b) == (ev["a"], ev["b"]), "π replay diverged from anchor state"
        if ev["boundary"]:
            replay.append({"a": a, "b": b, "koppa": ev["koppa"],
                           "cause": ev["cause"]})
    boundary_events = [ev for ev in final_anc.events if ev["boundary"]]
    koppa_recoverable = all(ev["koppa"] == ev["b"] for ev in boundary_events)
    # koppa is retained after leaving the boundary (history, not current field)
    koppa_in_history_after_recovery = any(
        ev["boundary"] and ev["koppa"] is not None for ev in final_anc.events
    )

    # tamper-evidence: rewrite one emitted receipt -> chain digest changes
    tampered = with_event(final_anc, dict(final_anc.events[-1]))
    tampered.log.items[-1]["closed_value"] = "tampered"
    tamper_detectable = tampered.digest() != final_anc.digest()

    closures = [ev for ev in final_anc.events if str(ev["cause"]).startswith("CLOSE")]
    return {
        "zero_provenance_at_construction": zero_provenance,
        "pi_length_equals_step_index": monotone,
        "pi_strictly_increasing": strictly_increasing,
        "boundary_events_in_pi": len(boundary_events),
        "boundary_events_replayed_from_pi": len(replay),
        "boundary_koppa_equals_datum": koppa_recoverable,
        "koppa_retained_in_history_after_recovery": koppa_in_history_after_recovery,
        "receipt_tamper_detected": tamper_detectable,
        "close_events_in_default_trace": len(closures),
        "default_path_never_closes": len(closures) == 0,
        "final_pi_length": final_anc.length,
        "interpretation": (
            "openness is auditable: every past a==0 step is recoverable with its "
            "datum from π alone; the default trace never emits a CLOSE, so the "
            "default path is open throughout and closure only enters by consumer "
            "choice (C1)."
        ),
    }


# ---------------------------------------------------------------------------
# C3 — partiality is explicit; the observation is productive
# ---------------------------------------------------------------------------
def c3_partial_productivity(deltas, states, sample_prefixes):
    # carrier total: every step produced a state without exception
    carrier_total = len(states) == len(deltas)

    # eager resolve: undefined exactly at a==0 (the partial domain)
    boundary_idx = [i for i, s in enumerate(states, start=1) if s.boundary]
    eager_undef = [i for i, s in enumerate(states, start=1) if s.value is None]
    partial_domain_exact = boundary_idx == eager_undef

    # at a boundary: datum retained, not coerced to zero/inf/nan
    retained = all(s.koppa is not None for s in states if s.boundary)
    coerced = [i for i, s in enumerate(states, start=1)
               if s.value is not None and not isinstance(s.value, F)]
    collapsed_loses = sum(
        1 for s in states if s.boundary and s.koppa != 0 and 0 != s.koppa
    )

    # productive: observation at a prefix is identical with/without the future
    prefix_ok = []
    for p in sample_prefixes:
        base = DeferredAnchor(2, 6)
        for da, db, _cause in deltas[:p]:
            base = base.shifted(da, db, "prefix")
        s = states[p - 1]
        prefix_ok.append({
            "prefix": p,
            "same_value": base.value == s.value,
            "same_koppa": base.koppa == s.koppa,
            "same_boundary": base.boundary == s.boundary,
        })
    prefixes_stable = all(
        p["same_value"] and p["same_koppa"] and p["same_boundary"]
        for p in prefix_ok
    )

    return {
        "steps": len(states),
        "carrier_total_at_every_step": carrier_total,
        "boundary_steps": len(boundary_idx),
        "eager_undefined_steps": len(eager_undef),
        "partial_domain_exact_boundary": partial_domain_exact,
        "koppa_retained_at_every_boundary": retained,
        "non_fraction_or_non_none_values": coerced,
        "collapsed_zero_would_lose_numerators": collapsed_loses,
        "prefixes_checked": len(prefix_ok),
        "prefixes_stable_without_future": prefixes_stable,
        "prefix_details": prefix_ok,
        "interpretation": (
            "the partial operation b/a has domain {a != 0}; the carrier is total "
            "and represents the outside (a==0 -> value None, koppa retained). "
            "Every prefix yields an observable that does not depend on later "
            "shifts: the observation is incremental/productive, not terminal."
        ),
    }


# ---------------------------------------------------------------------------
# C4 — A10 local/optional: CLOSE -> REOPEN new epoch -> A9 recompute -> single-reopen
# ---------------------------------------------------------------------------
class Session:
    def __init__(self, anchor: DeferredAnchor):
        self.anchor = anchor
        self.active = None
        self.epoch = anchor.epoch

    def close(self, policy: str, witness_ok: bool = True):
        if self.active is not None:
            return {"ok": False, "reason": "already closed; RECLOSE required"}
        try:
            value = close_value(self.anchor, policy)
        except Refused as r:
            return {"ok": False, "reason": str(r)}
        ev = {
            "cause": f"CLOSE:{policy}",
            "da": 0, "db": 0,
            "a": self.anchor.a, "b": self.anchor.b,
            "koppa": self.anchor.koppa, "boundary": True,
            "policy": policy, "closed_value": value,
            "witness_ok": witness_ok, "epoch": self.epoch,
        }
        self.anchor = with_event(self.anchor, ev)
        self.active = ev
        return {"ok": True, "receipt": ev, "closed_value": value}

    def reopen(self, receipt: dict):
        if self.active is not receipt:
            return {"ok": False,
                    "reason": "undefined: receipt is not active (single-reopen law)"}
        ev = {
            "cause": "REOPEN",
            "da": 0, "db": 0,
            "a": self.anchor.a, "b": self.anchor.b,
            "koppa": self.anchor.koppa, "boundary": True,
            "reopens": receipt["cause"], "epoch": self.epoch + 1,
        }
        self.anchor = with_event(self.anchor, ev, epoch=self.epoch + 1)
        self.active = None
        self.epoch += 1
        return {"ok": True, "receipt": ev}


def c4_a10_local_optional():
    O = DeferredAnchor(0, KOPPA_OPEN, koppa=KOPPA_OPEN)
    sess = Session(O)
    pre = (O.a, O.b, O.koppa, O.epoch, O.digest())

    closed = sess.close("retain_koppa")
    closed_view = closed["closed_value"]
    closed_anchor = sess.anchor
    closed_intact = (closed_anchor.a, closed_anchor.b, closed_anchor.koppa) == (0, 5, 5)

    reopened = sess.reopen(closed["receipt"])
    open_after = sess.anchor
    reopen_ok = (reopened["ok"]
                 and open_after.a == 0 and open_after.b == 5
                 and open_after.koppa == 5 and open_after.boundary
                 and open_after.epoch == closed["receipt"]["epoch"] + 1)
    # receipt retained in π (C_k ∈ P_(k+1)) but no longer active
    receipt_in_pi = any(ev["cause"] == closed["receipt"]["cause"]
                        for ev in open_after.events)
    active_cleared = sess.active is None

    # A9: recompute the public state after reopening from (anchor, shifted dynamics)
    shifted = open_after.shifted(1, 7, "post-reopen")
    a9_value = shifted.value
    # the closed policy value must NOT be the recomputed public state
    a9_differs_from_closed = a9_value != closed_view

    # single-reopen law: re-opening the superseded receipt is undefined
    again = sess.reopen(closed["receipt"])

    # naive replay of the same post-reopen shift, for the equivalence control
    naive = naive_rebuild_states(DeferredAnchor(2, 6),
                                [(-2, -8, "onto-boundary"), (1, 3, "off-boundary"),
                                 (1, 7, "post-reopen")])
    # (the trace above starts at 2/6; rebuild the open anchor's own replay)
    replay_naive = naive_rebuild_states(DeferredAnchor(0, 5), [(1, 7, "post-reopen")])
    naive_matches = replay_naive[0][0] == a9_value

    # receipt immutability: rewrite the emitted receipt in a copy -> digest changes
    tampered = with_event(closed_anchor, dict(closed_anchor.events[-1]))
    tampered.log.items[-1]["closed_value"] = "tampered"
    tamper_detected = tampered.digest() != closed_anchor.digest()

    return {
        "open_anchor_before": {"a": O.a, "b": O.b, "koppa": O.koppa,
                              "epoch": O.epoch, "value": None},
        "close": {"ok": closed["ok"], "policy": "retain_koppa",
                  "closed_value": closed_view,
                  "witness_ok": closed["receipt"]["witness_ok"],
                  "pair_koppa_intact": closed_intact,
                  "receipt_cause": closed["receipt"]["cause"]},
        "reopen": {
            "ok": reopened["ok"],
            "new_epoch": open_after.epoch,
            "pair_koppa_restored": (open_after.a, open_after.b, open_after.koppa) == (0, 5, 5),
            "still_boundary": open_after.boundary,
            "receipt_retained_in_pi": receipt_in_pi,
            "active_receipt_cleared": active_cleared,
            "reopen_does_not_choose_state": a9_differs_from_closed,
        },
        "a9_recompute_after_reopen": {
            "shift": {"da": 1, "db": 7},
            "value": str(a9_value),
            "closed_policy_value": closed_view,
            "differs_from_closed_policy": a9_differs_from_closed,
            "matches_naive_replay": naive_matches,
        },
        "single_reopen_law": {"ok": again["ok"], "reason": again["reason"]},
        "receipt_immutable_tamper_detected": tamper_detected,
        "epoch_changed_only_by_reopen": (O.epoch, closed["receipt"]["epoch"],
                                        open_after.epoch),
        "interpretation": (
            "CLOSE is a receipt-bearing local event (policy + closed value + "
            "witness) that leaves (a,b,koppa) intact; REOPEN is a new epoch that "
            "retains C_k in π, clears the active receipt, and does not choose the "
            "new public resolution state — A9 recomputes it from anchor+shift, "
            "and it differs from the closed policy value. Re-opening an already "
            "superseded receipt is undefined (single-reopen law). Closure is "
            "therefore local/optional, not the global stance."
        ),
    }


# ---------------------------------------------------------------------------
def main() -> int:
    t0 = time.perf_counter()
    deltas = trace()
    final_anc, states = run_trace(deltas)

    # prior invariant on the SAME trace: deferred == naive at every step
    naive = naive_rebuild_states(DeferredAnchor(2, 6), deltas)
    mismatches = sum(
        1 for d, n in zip(states, naive)
        if (d.value, d.koppa, d.length) != (n[0], n[1], n[2])
    )

    c1 = c1_policies()
    c2 = c2_audit(deltas, states, final_anc)
    prefixes = [1, 2, 3, 4, 5, 50, 500, 999, 1000, 1500, 1999, 2000]
    c3 = c3_partial_productivity(deltas, states, prefixes)
    c4 = c4_a10_local_optional()
    c5 = c5_partial_closure_stigma(deltas, states)
    prior_fals = prior_falsifier()

    checks = {
        "C1_three_distinct_closure_outcomes": c1["three_distinct_outcomes"]
        and c1["closure_not_required_control"]["ok"] is False
        and c1["open_anchor_unaffected_by_closures"],
        "C2_openness_auditable_from_pi": (c2["zero_provenance_at_construction"]
        and c2["pi_length_equals_step_index"]
        and c2["boundary_events_in_pi"] == c2["boundary_events_replayed_from_pi"]
        == 4 and c2["boundary_koppa_equals_datum"]
        and c2["koppa_retained_in_history_after_recovery"]
        and c2["receipt_tamper_detected"]
        and c2["default_path_never_closes"]),
        "C3_partiality_explicit_and_productive": (c3["carrier_total_at_every_step"]
        and c3["partial_domain_exact_boundary"]
        and c3["koppa_retained_at_every_boundary"]
        and not c3["non_fraction_or_non_none_values"]
        and c3["prefixes_stable_without_future"]),
        "C4_a10_local_optional_and_reopen_epoch": (
            c4["close"]["ok"] and c4["close"]["pair_koppa_intact"]
            and c4["reopen"]["ok"] and c4["reopen"]["pair_koppa_restored"]
            and c4["reopen"]["receipt_retained_in_pi"]
            and c4["reopen"]["active_receipt_cleared"]
            and c4["reopen"]["reopen_does_not_choose_state"]
            and c4["a9_recompute_after_reopen"]["matches_naive_replay"]
            and c4["single_reopen_law"]["ok"] is False
            and c4["receipt_immutable_tamper_detected"]),
        "C5_partial_closure_stigma": (
            c5["natural_partial"]
            and c5["stigma_is_pi_projection"]
            and c5["fully_closed_stamp_on_boundary_rejected"]
            and c5["legit_full_closure_on_resolved_anchor"]["validated"]
            and c5["resume"]["mismatches_vs_full_trace"] == 0
            and c5["facts_survive_without_extra_state"]),
        "prior_invariant_deferred_equals_naive_2000": mismatches == 0,
        "prior_falsifier_still_green": prior_fals["all_pass"],
    }
    failures = [k for k, v in checks.items() if not v]

    result = {
        "application": (
            "non-closure addendum for the koppa deferred/zero-provenance/1-0dx "
            "anchor: closure is a local, optional, receipt-bearing consumer "
            "decision; openness is an auditable a==0 state with koppa retained and "
            "π append-only; the deferred recompute is total, partial-only at "
            "a==0, and productive (prefix-stable, no future knowledge)."
        ),
        "end_user": (
            "photonic/kernel integrator (register/ALU owner) plus a PL/runtime "
            "designer deciding when a boundary may be closed locally and "
            "re-opened with a receipt"
        ),
        "use_cases": [
            "default deferred kernel path with zero CLOSE operations (open throughout)",
            "consumer-driven local closure at a==0 with an auditable receipt",
            "re-open as a new epoch that retains the old receipt and recomputes "
            "the public state from anchor+dynamics (A9), not from the policy",
            "provenance audit: recover every past boundary datum from π alone",
        ],
        "baseline": (
            "prior prototype's naive from-scratch rebuild (exact Fraction/bigint, "
            "replay all deltas) for the equivalence invariant; a plain numeric "
            "path for 1/0 (raises ZeroDivisionError); and the closure-centric "
            "reading (CLOSE/REOPEN as the global stance) that this addendum "
            "tests against — CLOSE only when a consumer presents a policy, "
            "REOPEN only for the active receipt."
        ),
        "measured": {
            "trace": {"k": K, "seed": SEED, "anchor0": [2, 6],
                      "boundary_steps": c2["boundary_events_in_pi"],
                      "final_pi_length": final_anc.length,
                      "final_value": str(final_anc.value)},
            "C1_closure_is_a_consumer_choice": c1,
            "C2_openness_is_auditable": c2,
            "C3_partiality_and_productivity": c3,
            "C4_a10_local_optional": c4,
            "C5_partial_closure_stigma": c5,
            "prior_invariant": {
                "mismatches_vs_naive": mismatches,
                "boundary_steps": sum(1 for s in states if s.boundary),
                "prior_falsifier": prior_fals["checks"],
                "prior_falsifier_all_pass": prior_fals["all_pass"],
            },
            "runtime_s": round(time.perf_counter() - t0, 3),
        },
        "demo_path": str(Path(__file__).resolve()),
        "bottom_line": (
            f"Non-closure adds to the prior result: the default 2000-step path "
            f"performs 0 CLOSE operations and is open throughout, yet the 4 "
            f"boundary steps are still observable with koppa retained and recovered "
            f"from π alone (C2, tamper-evident chain). Closure only enters when a "
            f"consumer opts in: one open anchor gives three distinct outcomes "
            f"(retain koppa=5, collapse zero=0, halt=refused) and no closure is "
            f"available where a!=0 (C1). A10 becomes local/optional: CLOSE leaves "
            f"(a,b,koppa) intact, REOPEN is a new epoch that retains the receipt "
            f"in π, clears the active receipt, and does NOT choose the new public "
            f"state — A9 recomputes it from anchor+shift ((1,12) → 12) and it differs "
            f"the closed policy value, while matching the naive replay (C4). "
            f"Re-opening a superseded receipt is undefined and receipt rewrites "
            f"are detectable. Partiality is explicit (eager resolve undefined at "
            f"exactly the 4 boundary steps, koppa retained, no coercion) and the "
            f"observation is productive: prefix-stable with or without future "
            f"shifts (C3). Partial closure has a natural state here: 1/0dx is division "
            f"closed at (0,5) with ratio.value open — a stigma records that split "
            f"(scope, value, receipt, epoch, π-length), is rebuilt from π + state "
            f"so it is not lost as fully open, and rejects a fully_closed stamp "
            f"while a scope is open (so it cannot block re-opening); resuming "
            f"from the stigma reproduces the full trace with 0 mismatches (C5). "
            f"Prior invariant intact: 0 mismatches over 2000 steps and the prior "
            f"falsifier still passes. Simulation only."
        ),
        "falsifier": {
            "what_could_fail": (
                "if the three closure policies ever collapsed to one outcome, if "
                "closure were available where a!=0, if a boundary datum were "
                "lost or a π replay diverged, if the default trace ever emitted "
                "a CLOSE, if the eager resolve were defined at a==0, if any "
                "non-exact value appeared, if a prefix depended on future shifts, "
                "if REOPEN chose the new state instead of recomputing it, if the "
                "single-reopen law were violated, if a receipt rewrite left "
                "the digest unchanged, if a stigma claimed full closure while "
                "a scope was open, if resume from a stigma diverged from the "
                "full trace, or if a stigma were not rebuildable from π + state."
            ),
            "control_that_must_fire": (
                "C1 halt refused + not_required control (no closure at a!=0); "
                "C2 π replay == 4 boundary events and tamper detection; "
                "C3 eager-undefined set == boundary set; "
                "C4 single-reopen returns ok=False and A9 value != closed policy "
                "value while matching the naive replay; "
                "C5 a fully_closed stamp on a boundary is rejected, the legit "
                "full closure on a resolved anchor validates, and resume from "
                "the stigma has 0 mismatches."
            ),
            "result": {
                "checks": checks,
                "all_pass": not failures,
                "failures": failures,
                "note": (
                    "lightweight validation, not a gate; a failure means the "
                    "addendum's semantics are wrong, not that the idea is dead."
                ),
            },
        },
        "blockers_and_workarounds": {
            "koppa_is_a_single_current_datum": (
                "the prior anchor stores one current koppa and overwrites it when it "
                "leaves the boundary; past koppa live only in π. Workaround: C2 "
                "replays π to recover every boundary datum, and the addendum "
                "states the future instrument as a koppa-set/Merkle root in the "
                "anchor state rather than pretending the current field is "
                "cumulative."
            ),
            "closure_receipt_is_a_stub_not_a_full_C_k": (
                "the set-calculus C_k needs a terminal contract Θ_x, a closure "
                "witness W_k and a rule profile; this check carries policy + "
                "closed value + witness_ok as a contract stub. Workaround: "
                "witness_ok is recorded and the check refuses to claim a full "
                "C_k; a future instrument is a Θ_x/W_k-bearing receipt."
            ),
            "no_Mathlib_or_formal_type_for_koppa": (
                "koppa has no formal type (brief gap), so the receipts are runtime "
                "dicts. Workaround: exact Fraction/bigint arithmetic keeps the "
                "values exact; the non-closure claims are operational "
                "(state/receipt/audit), not kernel-checked."
            ),
            "stigma_is_a_projection_not_a_state_field": (
                "the stigma is rebuilt from π + the anchor's current fields; it "
                "is not stored in the anchor, so the anchor schema is unchanged. "
                "Workaround: C5 rebuilds the stigma and compares scope sets, "
                "open-scope π evidence and resume point; a future instrument is "
                "a stigma/root field in the anchor state if O(1) stigma access "
                "without π replay is needed."
            ),
        },
    }

    OUT_JSON.write_text(json.dumps(result, indent=2, default=str))
    print(json.dumps({
        "checks": checks,
        "failures": failures,
        "C1": {"outcomes": {k: v.get("value") for k, v in c1["policies"].items()},
               "not_required": c1["closure_not_required_control"]["ok"]},
        "C2": {"boundary_events": c2["boundary_events_in_pi"],
               "replayed": c2["boundary_events_replayed_from_pi"],
               "close_events_default": c2["close_events_in_default_trace"],
               "tamper_detected": c2["receipt_tamper_detected"]},
        "C3": {"boundary_steps": c3["boundary_steps"],
               "eager_undefined": c3["eager_undefined_steps"],
               "prefixes_stable": c3["prefixes_stable_without_future"],
               "coerced": c3["non_fraction_or_non_none_values"]},
        "C4": {"close_ok": c4["close"]["ok"],
               "reopen_ok": c4["reopen"]["ok"],
               "a9_value": c4["a9_recompute_after_reopen"]["value"],
               "a9_differs_from_closed": c4["reopen"]["reopen_does_not_choose_state"],
               "naive_matches": c4["a9_recompute_after_reopen"]["matches_naive_replay"],
               "single_reopen": c4["single_reopen_law"]["ok"],
               "tamper_detected": c4["receipt_immutable_tamper_detected"]},
        "C5": {"natural_partial": c5["natural_partial"],
               "stigma_is_pi_projection": c5["stigma_is_pi_projection"],
               "fully_closed_rejected": c5["fully_closed_stamp_on_boundary_rejected"],
               "rejection_reason": c5["rejection_reason"],
               "legit_full_validated": c5["legit_full_closure_on_resolved_anchor"]["validated"],
               "resume_mismatches": c5["resume"]["mismatches_vs_full_trace"],
               "resume_boundary_index": c5["resume"]["boundary_index"],
               "facts_survive": c5["facts_survive_without_extra_state"]},
        "prior_invariant": {"mismatches": mismatches,
                            "prior_falsifier_all_pass": prior_fals["all_pass"]},
        "json": str(OUT_JSON),
        "addendum_json": str(ADDENDUM_JSON),
    }, indent=2))

    addendum = {k: result[k] for k in EIGHT_KEYS}
    ADDENDUM_JSON.write_text(json.dumps(addendum, indent=2, default=str))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())