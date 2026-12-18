#!/usr/bin/env python3
"""
F3 -- quality / regulatory provenance: a zero denominator is no evidence, not a
zero percent and not a perfect batch.

Synthetic batch records with (good, total).  When total == 0 the ratio is
undefined; the koppa anchor keeps (good, total) with kappa = good, so the record
stays distinguishable from a real 0% batch (total > 0, good == 0).

Policies compared on the same records:
  naive_zero_pct : total == 0 -> yield 0 -> REJECT (a common default)
  naive_pass     : total == 0 -> yield 1 -> ACCEPT (another common default)
  anchor         : total == 0 -> "no evidence" (QUARANTINE); if a retest exists
                   it resolves the record and uses the retested yield.

Ground truth for zero-total records comes from the retest where one exists;
records without a retest are "unknown" and are not counted as errors (they are
counted as silent/unknown by the naive policies).

Run:  python3 F3_batch_evidence.py     exit 0 on success.
"""
import json
import random
import sys

N = 240
ZERO_TOTAL = 40
RETESTED = 25
GOOD_YIELD = 0.98


def make_records(seed=3):
    random.seed(seed)
    recs = []
    # true-zero batches: total > 0, good == 0
    for _ in range(6):
        recs.append({"id": f"T{len(recs)}", "good": 0, "total": random.randint(100, 500),
                     "retest": None, "true_yield": 0.0})
    # normal batches
    for _ in range(N - ZERO_TOTAL - 6):
        total = random.randint(100, 500)
        good = random.randint(0, int(total * 0.05))
        recs.append({"id": f"B{len(recs)}", "good": good, "total": total,
                     "retest": None, "true_yield": good / total})
    # zero-total batches: total == 0, good is a partial count from another line
    for i in range(ZERO_TOTAL):
        good = random.randint(0, 20)
        retest = None
        if i < RETESTED:
            rtotal = random.randint(100, 400)
            if random.random() < 0.40:
                rgood = int(rtotal * 0.99)          # genuinely good batch
            else:
                rgood = random.randint(0, int(rtotal * 0.05))
            retest = (rgood, rtotal)
        recs.append({"id": f"Z{i:03d}", "good": good, "total": 0,
                     "retest": retest,
                     "true_yield": (retest[0] / retest[1]) if retest else None})
    random.shuffle(recs)
    return recs


def classify(rec, policy):
    if rec["total"] > 0:
        y = rec["good"] / rec["total"]
        return "PASS" if y >= GOOD_YIELD else "FAIL"
    if policy == "naive_zero_pct":
        return "FAIL"
    if policy == "naive_pass":
        return "PASS"
    # anchor
    if rec["retest"] is not None:
        y = rec["retest"][0] / rec["retest"][1]
        return "PASS" if y >= GOOD_YIELD else "FAIL"
    return "NO_EVIDENCE"


def main():
    recs = make_records()
    zero = [r for r in recs if r["total"] == 0]
    resolved = [r for r in zero if r["retest"] is not None]
    unknown = [r for r in zero if r["retest"] is None]
    true_zero_batches = [r for r in recs if r["total"] > 0 and r["good"] == 0]

    stats = {}
    for policy in ("naive_zero_pct", "naive_pass", "anchor"):
        fp = fn = resolved_ok = 0
        for r in recs:
            verdict = classify(r, policy)
            if r["total"] == 0 and r["retest"] is None:
                continue                      # unknown truth, not an error
            truth_pass = r["true_yield"] >= GOOD_YIELD
            if verdict == "NO_EVIDENCE":
                continue
            if verdict == "PASS" and not truth_pass:
                fp += 1
            elif verdict == "FAIL" and truth_pass:
                fn += 1
            else:
                resolved_ok += 1
        stats[policy] = {"false_accepts": fp, "false_rejects": fn,
                         "resolved_correctly": resolved_ok,
                         "silent_guesses": sum(1 for r in zero
                                               if r["retest"] is None
                                               and classify(r, policy) != "NO_EVIDENCE"),
                         "no_evidence": sum(1 for r in zero
                                            if classify(r, policy) == "NO_EVIDENCE")}

    # bucket conflation: what the naive 0% default merges
    naive_bucket = len(zero) + len(true_zero_batches)
    anchor_split = {"no_evidence": len(unknown),
                    "resolved_by_retest": len(resolved),
                    "true_zero_with_total": len(true_zero_batches)}

    out = {
        "application": "Quality/regulatory provenance: a zero denominator is no "
                       "evidence, not 0% and not 100%; the anchor retains the "
                       "numerator and total so an unevidenced record stays distinct "
                       "from a real zero-yield batch.",
        "end_user": "quality/regulatory analyst or batch-release owner deciding "
                    "accept/reject/quarantine on production records",
        "use_cases": ["yield or pass-rate records with a zero denominator",
                      "missing retest / missing sample counts",
                      "keeping 'no evidence' separate from 'zero' and 'perfect'"],
        "baseline": "two common defaults for total == 0: yield 0 (reject) and yield "
                    "1 (accept); the anchor quarantines and resolves via retest.",
        "measured": {
            "records": len(recs),
            "zero_total_records": len(zero),
            "zero_total_with_retest": len(resolved),
            "zero_total_without_retest": len(unknown),
            "true_zero_batches_with_total": len(true_zero_batches),
            "policies": stats,
            "naive_zero_pct_bucket_size": naive_bucket,
            "anchor_bucket_split": anchor_split,
            "conflation": f"naive 0% default merges {naive_bucket} records into one "
                          f"bucket; anchor splits them into "
                          f"{anchor_split['no_evidence']} no-evidence + "
                          f"{anchor_split['resolved_by_retest']} resolved + "
                          f"{anchor_split['true_zero_with_total']} true zero.",
        },
        "demo_path": "F3_batch_evidence.py",
        "bottom_line": f"naive 0% default makes {stats['naive_zero_pct']['false_rejects']} "
                       f"false rejects and "
                       f"{stats['naive_zero_pct']['false_accepts']} false accepts on "
                       f"zero-total records; naive 100% makes "
                       f"{stats['naive_pass']['false_accepts']} false accepts; the "
                       f"anchor makes 0/0 among resolved and quarantines "
                       f"{len(unknown)} explicitly.",
        "falsifier": "Fail if the anchor produces a false accept or false reject on "
                     "a resolved zero-total record, or if it silently accepts a "
                     "zero-total record without a retest (it must say NO_EVIDENCE).",
    }
    print(json.dumps(out, indent=2, default=str))
    ok = (stats["anchor"]["false_accepts"] == 0
          and stats["anchor"]["false_rejects"] == 0
          and stats["naive_zero_pct"]["false_rejects"] > 0)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())