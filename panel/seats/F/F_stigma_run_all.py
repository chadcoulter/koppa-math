#!/usr/bin/env python3
"""
F non-closure addendum runner.

Runs the three prior demos (must exit 0 and reproduce the prior numbers) and the
two stigma prototypes (must exit 0 and fire their controls), then writes
F_stigma_measured.json.

Run:  python3 F_stigma_run_all.py     exit 0 iff everything passes.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRIOR = ["F1_hw_zero_provenance.py", "F2_control_sensor_dropout.py",
         "F3_batch_evidence.py"]
PROTOTYPES = ["F_stigma_resume.py", "F_stigma_batch.py"]


def run(name):
    r = subprocess.run([sys.executable, os.path.join(HERE, name)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return {"exit": r.returncode, "stderr": r.stderr[-2000:], "stdout": r.stdout[-2000:]}
    try:
        return {"exit": 0, "result": json.loads(r.stdout)}
    except json.JSONDecodeError as e:
        return {"exit": 0, "parse_error": str(e), "stdout": r.stdout[-2000:]}


def close(a, b, tol=1e-6):
    return a is not None and abs(a - b) <= tol


def main():
    out = {"seat": "F", "addendum": "non-closure + stigma", "prior": {}, "prototypes": {}}
    ok = True

    # ---- prior demos: exit 0 + the prior numbers still hold ----
    p = {}
    for name in PRIOR:
        p[name] = run(name)
        if p[name]["exit"] != 0:
            ok = False
    f1 = p["F1_hw_zero_provenance.py"].get("result", {}).get("measured", {})
    f2 = p["F2_control_sensor_dropout.py"].get("result", {}).get("measured", {})
    f3 = p["F3_batch_evidence.py"].get("result", {}).get("measured", {})
    checks = {
        "F1_20_of_20_flagged": f1.get("flagged_by_provenance") == 20,
        "F1_13_of_13_masked_among_zero": f1.get("masked_among_zero_targets") == "13/13",
        "F1_0_false_positives": f1.get("clean_run_false_positives") == 0,
        "F1_14_masked_total": f1.get("masked_by_value_only") == 14,
        "F2_200_nan_steps": f2.get("naive_nan_steps") == 200,
        "F2_anchor_equals_pinv_0": close(f2.get("anchor_vs_pinv_max_abs_diff"), 0.0, 1e-12),
        "F2_reinit_recovery_0_6292": close(f2.get("reinit_max_err_recovery_window"), 0.6291901543198352),
        "F2_anchor_recovery_0_0477": close(f2.get("anchor_max_err_recovery_window"), 0.047688757322736086),
        "F3_240_records": f3.get("records") == 240,
        "F3_15_without_retest": f3.get("zero_total_without_retest") == 15,
        "F3_anchor_0_0": (f3["policies"]["anchor"]["false_accepts"] == 0
                          and f3["policies"]["anchor"]["false_rejects"] == 0),
        "F3_naive0_6_false_rejects": f3["policies"]["naive_zero_pct"]["false_rejects"] == 6,
        "F3_naive100_19_false_accepts": f3["policies"]["naive_pass"]["false_accepts"] == 19,
    }
    out["prior_checks"] = checks
    out["prior"] = {"demos": p, "all_checks_pass": all(checks.values())}
    ok = ok and all(checks.values())

    # ---- stigma prototypes ----
    q = {}
    for name in PROTOTYPES:
        q[name] = run(name)
        if q[name]["exit"] != 0:
            ok = False
    s = q["F_stigma_resume.py"].get("result", {}).get("measured", {})
    b = q["F_stigma_batch.py"].get("result", {}).get("measured", {})
    checks2 = {
        "F1b_20_of_20_scope_stigma": s.get("scope_stigma_detected") == 20,
        "F1b_job_keyed_control_20_clean_verdicts": s.get("job_keyed_stale_control_clean_verdicts") == 20,
        "F1b_value_only_14_masked": s.get("value_only_masked") == 14,
        "F1b_0_clean_false_positives": s.get("clean_run_false_positives_scope_stigma") == 0,
        "F1b_fewer_scope_evals_than_full_recompute": s.get("scope_evaluations_actual_scope_stigma", 10**9)
        < s.get("scope_evaluations_if_full_recompute", 0),
        "F1b_closure_not_required": s.get("fully_closed_clean_jobs", 0)
        + s.get("partially_closed_clean_jobs", 0) == 40,
        "F3b_25_scope_reopens": b.get("scope_reopens_total") == 25,
        "F3b_6000_table_reopens": b.get("table_reopens_total") == 6000,
        "F3b_no_event_control_0_reopens": b.get("no_event_control_reopens") == 0,
        "F3b_final_15_no_evidence": b.get("final_no_evidence") == 15,
        "F3b_final_240_resumed": b.get("final_resumed") == 240,
        "F3b_anchor_0_0": (b["policies"]["anchor"]["false_accepts"] == 0
                           and b["policies"]["anchor"]["false_rejects"] == 0),
    }
    out["prototype_checks"] = checks2
    out["prototypes"] = {"demos": q, "all_checks_pass": all(checks2.values())}
    ok = ok and all(checks2.values())

    out["all_exit_zero_and_assert"] = ok
    path = os.path.join(HERE, "F_stigma_measured.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2, default=str)
    print(json.dumps({k: ("OK" if v.get("exit") == 0 else v.get("exit"))
                     for k, v in {**p, **q}.items()}, indent=2))
    print("prior checks:", sum(checks.values()), "/", len(checks))
    print("prototype checks:", sum(checks2.values()), "/", len(checks2))
    print("wrote", path)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())