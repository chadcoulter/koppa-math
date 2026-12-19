#!/usr/bin/env python3
"""
F3b -- stigma for batch evidence: a retest re-opens ONE record, not the table.

Extends F3 (quality/regulatory: a zero denominator is no evidence).  F3's numbers
are unchanged; this adds the non-closure/stigma layer on top:

  each batch record is a SCOPE with a stigma:
      {kind: "computed" | "boundary" | "computed_retest", kappa: good,
       in_fp: (good, total[, retest_good, retest_total]), receipt, epoch}
  * kind "boundary"        = total == 0, no evidence yet (kappa retains the
                            partial numerator); the record is OPEN, not 0% and
                            not 100%.
  * kind "computed"        = total > 0, a real yield.
  * kind "computed_retest" = a retest arrived; the scope is re-decided from it.

  A retest arriving for record Z is an INPUT CHANGE to Z's scope only:
    * Z RE-OPENS (its in_fp gains the retest) and is re-decided from the
      retested (good, total);
    * every other record RESUMES with its epoch-stigma -- its inputs did not
      move, so re-deciding them would be wasted work and would risk losing a
      still-open record by treating it as resolved.

  Controls (must fire):
    * whole-table scope (no stigma granularity): one retest re-opens all 240
      records -> 6000 re-opens over 25 events.
    * no-event re-check: 0 re-opens, 240 resumes (the stigma must not over-open
      unchanged records).

Run:  python3 F_stigma_batch.py     exit 0 on success.
"""
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import F3_batch_evidence as F3  # same synthetic records + same anchor policy


def ledger0(rec):
    """Epoch-0 stigma for one record (before any retest arrives)."""
    kind = "computed" if rec["total"] > 0 else "boundary"   # total == 0: no evidence
    # before any retest arrives, a zero-total record is undecided, not 0%
    decision = F3.classify(rec, "anchor") if rec["total"] > 0 else "NO_EVIDENCE"
    return {
        "kind": kind,
        "kappa": rec["good"],
        "in_fp": (rec["good"], rec["total"]),
        "receipt": f"R0:{rec['id']}",
        "epoch": 0,
        "decision": decision,
    }


def current_key(r, arrived):
    """The record's current input key: retest included only once it arrived."""
    key = (r["good"], r["total"])
    if r["id"] in arrived and r["retest"] is not None:
        key = key + (r["retest"][0], r["retest"][1])
    return key


def recheck_batch(recs, ledger, arrived, granularity="scope"):
    """Re-check the batch with the given arrived set.

    scope: a record re-opens only if its current input key differs from its
           stigma (or its stigma is missing) -- i.e. its inputs moved.
    table: one scope for the whole table; any change re-opens everything.
    """
    if granularity == "table":
        return ([r["id"] for r in recs], [],
                {r["id"]: F3.classify(r, "anchor") for r in recs})
    reopened, resumed, decisions = [], [], {}
    for r in recs:
        st = ledger[r["id"]]
        if st["in_fp"] == current_key(r, arrived) and st["kind"] != "forced":
            resumed.append(r["id"])
            decisions[r["id"]] = st["decision"]
        else:
            reopened.append(r["id"])
            decisions[r["id"]] = F3.classify(r, "anchor")
    return reopened, resumed, decisions


def advance(ledger, r, epoch):
    """Record the retest arrival in the ledger: new scope, new receipt/epoch."""
    kind = "computed_retest" if r["retest"] is not None else ledger[r["id"]]["kind"]
    ledger[r["id"]] = {
        "kind": kind,
        "kappa": r["retest"][0] if r["retest"] is not None else r["good"],
        "in_fp": current_key(r, {r["id"]}),
        "receipt": f"R{epoch}:{r['id']}",
        "epoch": epoch,
        "decision": F3.classify(r, "anchor"),
    }


def main():
    recs = F3.make_records()
    ledger = {r["id"]: ledger0(r) for r in recs}
    import copy
    epoch0 = copy.deepcopy(ledger)
    zero = [r for r in recs if r["total"] == 0]
    retested = [r for r in zero if r["retest"] is not None]
    unknown = [r for r in zero if r["retest"] is None]

    order = list(retested)
    scope_reopens = scope_resumed = 0
    table_reopens = table_resumed = 0
    trace = []
    arrived = set()
    for i, rec in enumerate(order):
        # the retest has arrived for Z: its scope's input key moved, so the
        # re-check must re-open Z and resume everything else
        arrived.add(rec["id"])
        ro, rs, dec = recheck_batch(recs, ledger, arrived, "scope")
        scope_reopens += len(ro)
        scope_resumed += len(rs)
        if i == 0:
            trace.append({
                "event": i + 1, "record": rec["id"],
                "old_kind": ledger[rec["id"]]["kind"],
                "old_decision": ledger[rec["id"]]["decision"],
                "new_decision": F3.classify(rec, "anchor"),
                "retest": list(rec["retest"]),
                "reopened": ro,
                "resumed_count": len(rs),
                "still_open_ids": sorted(r["id"] for r in unknown),
            })
        advance(ledger, rec, i + 1)
        tro, trs, _ = recheck_batch(recs, ledger, arrived, "table")
        table_reopens += len(tro)
        table_resumed += len(trs)

    # no-event control: nothing changed (epoch-0 ledger, nothing arrived) ->
    # nothing may re-open
    ne_ro, ne_rs, _ = recheck_batch(recs, epoch0, set(), "scope")

    # final state after all retests: nothing may re-open, decisions are final
    final_ro, final_rs, final_dec = recheck_batch(recs, ledger, set(arrived), "scope")
    no_evidence = sum(1 for d in final_dec.values() if d == "NO_EVIDENCE")

    stats = {}
    for policy in ("naive_zero_pct", "naive_pass", "anchor"):
        fp = fn = ok = 0
        for r in recs:
            if r["total"] == 0 and r["retest"] is None:
                continue
            v = F3.classify(r, policy)
            if v == "NO_EVIDENCE":
                continue
            truth = r["true_yield"] >= F3.GOOD_YIELD
            if v == "PASS" and not truth:
                fp += 1
            elif v == "FAIL" and truth:
                fn += 1
            else:
                ok += 1
        stats[policy] = {"false_accepts": fp, "false_rejects": fn, "resolved_correctly": ok}

    out = {
        "application": "Non-closure addendum for F3: a stigma per batch record "
                       "makes a partially-evidenced batch recomputable -- a retest "
                       "re-opens exactly that record and re-decides it, while every "
                       "record whose inputs did not move resumes with its epoch-0 "
                       "stigma; only a fully resolved record is closed, and an "
                       "unevidenced record stays open (NO_EVIDENCE) rather than "
                       "becoming 0% or 100%.",
        "end_user": "quality/regulatory analyst or batch-release owner deciding "
                    "accept/reject/quarantine on production records",
        "use_cases": [
            "retest arrival: re-open one record, re-decide it, keep the rest as they were",
            "keeping 15 no-evidence records open instead of defaulting them to 0% or 100%",
            "audit trail of which records are closed, which are open, and which were re-opened by which retest",
        ],
        "baseline": "F3's two correct defaults for total == 0 (yield 0 reject, yield "
                    "1 accept) plus a no-stigma whole-table re-check that re-decides "
                    "all 240 records for every retest.",
        "measured": {
            "records": len(recs),
            "zero_total_records": len(zero),
            "zero_total_with_retest": len(retested),
            "zero_total_without_retest": len(unknown),
            "true_zero_batches_with_total": sum(1 for r in recs
                                               if r["total"] > 0 and r["good"] == 0),
            "retest_events": len(order),
            "scope_reopens_total": scope_reopens,
            "scope_resumed_total": scope_resumed,
            "scope_reopens_per_event": round(scope_reopens / len(order), 3),
            "table_reopens_total": table_reopens,
            "table_resumed_total": table_resumed,
            "no_event_control_reopens": len(ne_ro),
            "no_event_control_resumed": len(ne_rs),
            "final_reopens": len(final_ro),
            "final_resumed": len(final_rs),
            "final_no_evidence": no_evidence,
            "final_resolved": len(recs) - no_evidence,
            "policies": stats,
            "first_event_trace": trace[0] if trace else None,
            "bucket_split": {"no_evidence_open": len(unknown),
                             "resolved_by_retest": len(retested),
                             "true_zero_with_total": sum(1 for r in recs
                                                         if r["total"] > 0 and r["good"] == 0)},
            "note": "scope granularity re-opens exactly the retested record per "
                    "event (25 re-opens total) and resumes the other 239; the "
                    "whole-table control re-opens all 240 per event (6000 total); "
                    "the no-event control re-opens 0.",
        },
        "demo_path": "F_stigma_batch.py (run via F_stigma_run_all.py)",
        "bottom_line": f"{scope_reopens} record re-opens across {len(order)} retest "
                       f"events (one per retest) with {scope_resumed} records "
                       f"resumed, vs {table_reopens} re-opens for the whole-table "
                       f"control; the no-event control re-opened {len(ne_ro)}; "
                       f"the final anchor policy has {stats['anchor']['false_accepts']} "
                       f"false accepts / {stats['anchor']['false_rejects']} false "
                       f"rejects and {no_evidence} records still explicitly open.",
        "falsifier": {
            "check": "scope_reopens_total != len(retested), or final_no_evidence != "
                     "len(unknown), or the anchor policy produces a false accept/reject "
                     "on a resolved record",
            "control": "the no-event re-check must re-open 0 records (no over-opening "
                       "of unchanged records) and the whole-table control must re-open "
                       "all 240 per event (granularity must matter)",
        },
        "simulation_only": True,
        "hardware_claim": False,
    }
    print(json.dumps(out, indent=2, default=str))
    ok = (scope_reopens == len(order) and table_reopens == 240 * len(order)
          and len(ne_ro) == 0 and no_evidence == len(unknown)
          and stats["anchor"]["false_accepts"] == 0
          and stats["anchor"]["false_rejects"] == 0
          and len(final_ro) == 0 and len(final_rs) == len(recs))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())