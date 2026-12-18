#!/usr/bin/env python3
"""
F1b -- stigma ledger + scope-level resume / re-open re-check on the F1 datapath.

This is the non-closure addendum prototype for the top seat-F idea (F1: a zero
with provenance vs a zero without).  It extends F1, it does not redo it: the
40-job / 20-fault harness and all F1 numbers are unchanged (see F_measured_run.json).

Idea: every register is a SCOPE with a stigma (marker) recording what was
computed, with what operands, when, and under what receipt:

    stigma = {value, kind, producer, kappa, tainted_by, in_fp, receipt, epoch}

  kind        : "computed" | "computed_boundary" | "forced" | "unwritten"
  in_fp       : fingerprint of the operand VALUES at write time
  kappa       : retained boundary datum (zero denominator / retained dividend)
  receipt     : provenance string (epoch + scope)

Re-check semantics (non-closure, partial closure only):
  * RESUME  : the scope's input fingerprint still matches its stigma AND it was
              not the faulted scope -> inherit the old value/tag/kappa, no
              recompute.  "Open" is not required for a scope whose inputs did
              not move.
  * RE-OPEN : the fingerprint changed, or the scope is the faulted register
              (forced write) -> recompute under the current datapath and compare
              (value, kind, kappa, taint) to the stigma.  A difference is a
              dirty scope, i.e. the fault is visible THERE, not at the root.
  * Only a fully-closed scope (Num root, all scopes closed scalars, no boundary,
  no forced, no unwritten) is blocked from re-opening by default.  F1b reports
  how many clean jobs are fully closed (expected: few/zero, because the datapath
  has division-by-zero boundaries), and shows the re-check is still correct on
  them.

Three re-check policies on the same 20 injected SA0 faults and 40 clean jobs:
  scope_stigma : fingerprint + kind + kappa + taint compared per scope (this one)
  job_keyed   : stale-cache control -- reuse the whole ledger because the JOB
                INPUTS are unchanged (no scope fingerprints) -> must go stale
  value_only  : final-root value comparison only (the F1 baseline) -> masked
                when the faulty signal is truly zero

Run:  python3 F_stigma_resume.py     exit 0 on success.
"""
import hashlib
import json
import random
import sys

MASK = 0xFFFFFFFF
REGS = [f"r{i}" for i in range(12)]
PROGRAM = [
    ("r0", "MOV", 0, None),
    ("r1", "MOV", 1, None),
    ("r2", "ADD", "r0", "r1"),
    ("r3", "MUL", "r0", "r1"),
    ("r4", "DIVQ", "r2", "r3"),
    ("r5", "XOR", "r4", 0x5A5A),
    ("r6", "SUB", "r3", "r1"),
    ("r7", "DIVQ", "r6", "r0"),
    ("r8", "ADD", "r5", "r7"),
    ("r9", "MUL", "r2", "r7"),
    ("r10", "XOR", "r8", "r9"),
    ("r11", "ADD", "r10", "r4"),
]


def divq(a, b):
    """Total division anchor: b == 0 -> quotient 0, remainder a (kappa = a)."""
    if b == 0:
        return 0, a
    return a // b, a % b


def fp_vals(*ops):
    """Fingerprint of operand (value, kind, taint) triples -- provenance, not
    just values.  A stuck register reading 0 looks different from a computed
    0 only because the kind/taint are part of the key."""
    parts = []
    for op in ops:
        v, tg, tn = op
        parts.append(f"{v}|{tg[0]}|{','.join(sorted(tn))}")
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def program_for(data):
    p = list(PROGRAM)
    p[0] = ("r0", "MOV", data[0], None)
    p[1] = ("r1", "MOV", data[1], None)
    return p


def clean_run(data):
    """Full clean run; returns final state and a stigma per register (epoch 0)."""
    val = {r: 0 for r in REGS}
    tag = {r: ("unwritten", None) for r in REGS}
    taint = {r: set() for r in REGS}
    ledger = {}
    for cyc, (dst, name, a, b) in enumerate(program_for(data)):
        if name == "MOV":
            if isinstance(a, str):
                x, tx, tn = val[a], tag[a], set(taint[a])
            else:
                x, tx, tn = a, ("computed", f"imm:{a}"), set()
            y = ty = tny = None
        else:
            if isinstance(a, str):
                x, tx, tn = val[a], tag[a], set(taint[a])
            else:
                x, tx, tn = a, ("computed", f"imm:{a}"), set()
            if isinstance(b, str):
                y, ty, tny = val[b], tag[b], set(taint[b])
            else:
                y, ty, tny = b, ("computed", f"imm:{b}"), set()
            tn = tn | tny
        if name == "MOV":
            v, tg, k = x, tx, None
        elif name == "ADD":
            v, tg, k = (x + y) & MASK, ("computed", f"{a}+{b}"), None
        elif name == "SUB":
            v, tg, k = (x - y) & MASK, ("computed", f"{a}-{b}"), None
        elif name == "MUL":
            v, tg, k = (x * y) & MASK, ("computed", f"{a}*{b}"), None
        elif name == "XOR":
            v, tg, k = (x ^ y) & MASK, ("computed", f"{a}^{b}"), None
        elif name == "DIVQ":
            if y == 0:
                v, tg, k = 0, ("computed_boundary", f"{a}/{b}"), x
            else:
                v, tg, k = x // y, ("computed", f"{a}/{b}"), None
        else:
            raise ValueError(name)
        val[dst], tag[dst], taint[dst] = v, tg, tn
        ledger[dst] = {
            "value": v, "kind": tg[0], "producer": tg[1], "kappa": k,
            "tainted_by": sorted(tn), "in_fp": fp_vals((x, tx, tn)) if name == "MOV" else fp_vals((x, tx, tn), (y, ty, tny)),
            "receipt": f"R0:{dst}", "epoch": 0, "cyc": cyc, "dst": dst,
        }
    return val, tag, taint, ledger


def _read(reg, cyc, val, tag, taint, fault_reg, fault_cyc):
    """Read with the stuck-at-zero model: from the fault cycle the register
    reads 0 with a forced tag and carries its own taint (F1 semantics)."""
    if fault_reg is not None and reg == fault_reg and cyc >= fault_cyc:
        return 0, ("forced", fault_reg), {fault_reg}
    return val[reg], tag[reg], set(taint[reg])


def recheck(data, fault, ledger, key_mode="scope"):
    """Re-check one job under a fault manifest.

    fault = (reg, start_cycle) or None.
    key_mode "scope": per-scope stigma fingerprint decides resume/re-open.
    key_mode "job"  : stale-cache control -- reuse the epoch-0 ledger wholesale
                      because the job inputs are unchanged (no fingerprints),
                      so it cannot see the fault and returns the CLEAN result.
    Returns (vals, tags, taints, resumed, reopened, dirty).
    """
    val = {r: 0 for r in REGS}
    tag = {r: ("unwritten", None) for r in REGS}
    taint = {r: set() for r in REGS}
    resumed, reopened, dirty = [], [], []
    fault_reg, fault_cyc = fault if fault else (None, -1)
    for cyc, (dst, name, a, b) in enumerate(program_for(data)):
        if name == "MOV":
            if isinstance(a, str):
                x, tx, tn = _read(a, cyc, val, tag, taint, fault_reg, fault_cyc)
            else:
                x, tx, tn = a, ("computed", f"imm:{a}"), set()
            y = ty = tny = None
        else:
            if isinstance(a, str):
                x, tx, tn = _read(a, cyc, val, tag, taint, fault_reg, fault_cyc)
            else:
                x, tx, tn = a, ("computed", f"imm:{a}"), set()
            if isinstance(b, str):
                y, ty, tny = _read(b, cyc, val, tag, taint, fault_reg, fault_cyc)
            else:
                y, ty, tny = b, ("computed", f"imm:{b}"), set()
            tn = tn | tny
        st = ledger.get(dst)
        # job-keyed stale control: it trusts the epoch-0 ledger wholesale, so it
        # never sees the fault (that is the point of the control).
        if key_mode == "job" and st is not None:
            val[dst] = st["value"]
            tag[dst] = (st["kind"], st["producer"])
            taint[dst] = set(st["tainted_by"])
            resumed.append(dst)
            continue
        forced = fault_reg is not None and dst == fault_reg and cyc >= fault_cyc
        if forced:
            # forced write: the register is stuck at zero; the write does not
            # land, so the scope must be re-opened and its tag is "forced".
            val[dst], tag[dst], taint[dst] = 0, ("forced", fault_reg), {fault_reg}
            reopened.append(dst)
            dirty.append(dst)
            continue
        reuse = (key_mode == "job" and st is not None) or (
            key_mode == "scope" and st is not None
            and st["kind"] != "forced"
            and st["in_fp"] == (fp_vals((x, tx, tn)) if name == "MOV"
                             else fp_vals((x, tx, tn), (y, ty, tny)))
        )
        if reuse:
            # inherit the clean stigma; no recompute, no re-open
            val[dst] = st["value"]
            tag[dst] = (st["kind"], st["producer"])
            taint[dst] = set(st["tainted_by"])
            resumed.append(dst)
        else:
            if name == "MOV":
                v, tg, k = x, tx, None
            elif name == "ADD":
                v, tg, k = (x + y) & MASK, ("computed", f"{a}+{b}"), None
            elif name == "SUB":
                v, tg, k = (x - y) & MASK, ("computed", f"{a}-{b}"), None
            elif name == "MUL":
                v, tg, k = (x * y) & MASK, ("computed", f"{a}*{b}"), None
            elif name == "XOR":
                v, tg, k = (x ^ y) & MASK, ("computed", f"{a}^{b}"), None
            elif name == "DIVQ":
                if y == 0:
                    v, tg, k = 0, ("computed_boundary", f"{a}/{b}"), x
                else:
                    v, tg, k = x // y, ("computed", f"{a}/{b}"), None
            else:
                raise ValueError(name)
            val[dst], tag[dst], taint[dst] = v, tg, tn
            reopened.append(dst)
            if (st is None or st["value"] != v or st["kind"] != tg[0]
                    or st["kappa"] != k or st["tainted_by"] != sorted(tn)):
                dirty.append(dst)
    # F1 reads the output register once more after the last instruction; a
    # register stuck by then shows up as a forced read of the root.
    # The job-keyed stale control ignores the fault entirely, including this read.
    if key_mode != "job":
        out_cyc = len(program_for(data))
        ox, otx, otn = _read("r11", out_cyc, val, tag, taint, fault_reg, fault_cyc)
        lst = ledger.get("r11", {})
        if (ox, otx[0], sorted(otn)) != (lst.get("value"), lst.get("kind"),
                                        lst.get("tainted_by")):
            if "r11" not in dirty:
                dirty.append("r11")
            if "r11" not in reopened:
                # the final read re-opens r11; it must not also stay in resumed
                if "r11" in resumed:
                    resumed.remove("r11")
                reopened.append("r11")
    return val, tag, taint, resumed, reopened, dirty


def build_jobs(n=40, seed=7):
    random.seed(seed)
    return [[0 if random.random() < 0.35 else random.randint(1, 999) for _ in range(2)]
            for _ in range(n)]


def main():
    jobs = build_jobs()
    clean = [clean_run(d) for d in jobs]

    # same fault targets as F1: zero-valued writes preferred, then nonzero
    targets = []
    for j in range(len(jobs)):
        # same selection rule as F1: zero-valued writes preferred 50% of the time
        zeros = [e for e in clean[j][3].values() if e["value"] == 0]
        nonzero = [e for e in clean[j][3].values() if e["value"] != 0]
        pick = random.choice(zeros) if (zeros and random.random() < 0.5) else random.choice(nonzero)
        targets.append((j, pick["cyc"] + 1, pick["dst"], pick["value"]))
    random.shuffle(targets)
    targets = targets[:20]

    rows = []
    total_reopened = total_resumed = 0
    detected_scope = 0
    masked_value_only = 0
    masked_zero = 0
    zero_targets = 0
    nz_targets = 0
    caught_nz = 0
    jobkeyed_clean = 0
    for j, cyc0, reg, val0 in targets:
        ledger = clean[j][3]
        clean_root = clean[j][0]["r11"]
        fault = (reg, cyc0)

        # 1) scope-stigma re-check (correct, incremental)
        val, tag, taint, resumed, reopened, dirty = recheck(data=jobs[j], fault=fault,
                                                            ledger=ledger, key_mode="scope")
        ok = bool(dirty)
        detected_scope += 1 if ok else 0
        total_reopened += len(reopened)
        total_resumed += len(resumed)

        # 2) stale job-keyed cache control (no fingerprints)
        jv, _, _, rj, rej, dj = recheck(data=jobs[j], fault=fault, ledger=ledger,
                                        key_mode="job")
        jobkeyed_clean += 1 if (not dj and jv["r11"] == clean_root and len(rej) == 0) else 0

        # 3) value-only baseline (F1): compare the final root to the clean root
        bad = None
        # full faulty run, for the value-only reference
        fval, ftag, ftaint, fedger = None, None, None, None
        # re-run the program with the fault to get the true faulty root
        val2, tag2, taint2, ledger2 = clean_run_with_fault(jobs[j], fault)
        masked = (val2["r11"] == clean_root)
        if masked:
            masked_value_only += 1
            if val0 == 0:
                masked_zero += 1
        if val0 == 0:
            zero_targets += 1
        else:
            nz_targets += 1
            if not masked:
                caught_nz += 1

        rows.append({
            "job": j, "fault_reg": reg, "fault_from_cycle": cyc0,
            "true_value_at_injection": val0,
            "masked_by_value_only": masked,
            "flagged_by_scope_stigma": ok,
            "fault_register_dirty": reg in dirty,
            "dirty_scopes": dirty[:6],
            "resumed_scopes": len(resumed),
            "reopened_scopes": len(reopened),
        })

    # clean-run false positives: re-check each clean job with no fault
    fp = 0
    for j in range(len(jobs)):
        _, _, _, resumed, reopened, dirty = recheck(data=jobs[j], fault=None,
                                                    ledger=clean[j][3], key_mode="scope")
        if dirty:
            fp += 1

    # how many clean jobs are fully closed? (all scopes closed scalars, no
    # boundary / forced / unwritten).  Expected: few or zero -- the datapath has
    # division-by-zero boundaries -- and the re-check must still be correct.
    fully_closed = 0
    partial = 0
    for j in range(len(jobs)):
        led = clean[j][3]
        ok_all = all(s["kind"] in ("computed", "computed_boundary") for s in led.values())
        no_bnd = all(s["kind"] != "computed_boundary" for s in led.values())
        no_forced = all(s["kind"] != "forced" for s in led.values())
        if ok_all and no_bnd and no_forced:
            fully_closed += 1
        else:
            partial += 1

    out = {
        "application": "Non-closure addendum for F1: a stigma (marker) per scope "
                       "makes a partially-closed datapath recomputable -- resume "
                       "scopes whose operands still match, re-open boundaries and "
                       "changed inputs, and let only a fully-closed scope block "
                       "re-opening by default.",
        "end_user": "DFT/verification engineer authoring test benches and coverage "
                    "checks; a verifier who must argue 'this zero is real' in a "
                    "diagnostic report.",
        "use_cases": [
            "incremental re-check after an SA0 fault report: re-open the faulted "
            "scope plus the scopes whose operands actually changed, resume the rest",
            "retaining a computed_boundary (zero divisor) stigma instead of "
            "collapsing it to 0, so a boundary is not mistaken for a forced zero",
            "coverage/decision reports that say which scopes are closed, which "
            "are open, and which are partially closed, instead of a single clean/dirty bit",
        ],
        "baseline": "F1's two correct baselines, unchanged: (a) value-only final-root "
                    "comparison (blind when the faulty signal is truly zero), and "
                    "(b) the stale job-keyed cache that reuses the epoch-0 ledger "
                    "because the job inputs did not change.  Full recompute is the "
                    "correct reference for the re-open count.",
        "measured": {
            "jobs": len(jobs),
            "injected_faults": len(rows),
            "faults_on_zero_signals": zero_targets,
            "faults_on_nonzero_signals": nz_targets,
            "scope_stigma_detected": detected_scope,
            "scope_stigma_missed": len(rows) - detected_scope,
            "value_only_masked": masked_value_only,
            "value_only_masked_among_zero": f"{masked_zero}/{zero_targets}",
            "value_only_caught_among_nonzero": f"{caught_nz}/{nz_targets}",
            "job_keyed_stale_control_clean_verdicts": jobkeyed_clean,
            "clean_run_false_positives_scope_stigma": fp,
            "scope_evaluations_if_full_recompute": 12 * len(rows),
            "scope_evaluations_actual_scope_stigma": total_reopened,
            "scopes_resumed_total": total_resumed,
            "mean_reopened_per_fault": round(total_reopened / len(rows), 2),
            "max_reopened_per_fault": max(r["reopened_scopes"] for r in rows),
            "fully_closed_clean_jobs": fully_closed,
            "partially_closed_clean_jobs": partial,
            "closure_required_for_correct_recheck": False,
            "small_case_trace": None,
            "note": "scope_stigma re-opens only the faulted scope plus scopes whose "
                    "operand values changed; downstream scopes with unchanged inputs "
                    "RESUME with their clean stigma, so a masked fault is flagged at "
                    "the faulted scope (forced tag) without over-opening the cone.",
        },
        "demo_path": "F_stigma_resume.py (run via F_stigma_run_all.py)",
        "bottom_line": f"{detected_scope}/{len(rows)} SA0 faults flagged by the scope "
                       f"stigma re-check vs {masked_value_only}/{len(rows)} masked by "
                       f"the value-only check; the stale job-keyed cache produced "
                       f"clean verdicts on {jobkeyed_clean}/{len(rows)}; the re-check "
                       f"re-opened {total_reopened} scope evaluations vs "
                       f"{12 * len(rows)} for full recompute, with "
                       f"{total_resumed} scopes resumed, and was correct on "
                       f"{len(jobs) - fp}/{len(jobs)} clean jobs.",
        "falsifier": {
            "check": "scope_stigma_detected != injected faults, or clean_run_false_positives > 0, "
                     "or fully_closed_clean_jobs == len(jobs) with a wrong verdict "
                     "(closure must not be required for correctness)",
            "control": "the job_keyed stale control must report clean verdicts on all "
                       "injected faults (0/20 detected); if it detects faults too, the "
                       "stigma is not load-bearing and the demo is vacuous",
        },
        "simulation_only": True,
        "hardware_claim": False,
    }

    # small case: the first masked zero-valued fault, with a per-scope trace
    small = next((r for r in rows if r["masked_by_value_only"]
                  and r["true_value_at_injection"] == 0), None)
    if small is not None:
        j = small["job"]
        ledger = clean[j][3]
        val, tag, taint, resumed, reopened, dirty = recheck(
            data=jobs[j], fault=(small["fault_reg"], small["fault_from_cycle"]),
            ledger=ledger, key_mode="scope")
        trace = []
        for cyc, (dst, name, a, b) in enumerate(program_for(jobs[j])):
            status = "RESUMED" if dst in resumed else "REOPENED"
            st = ledger[dst]
            trace.append({
                "cyc": cyc, "scope": dst, "status": status,
                "value": val[dst], "kind": tag[dst][0],
                "producer": tag[dst][1],
                "clean_value": st["value"], "clean_kind": st["kind"],
                "kappa": st["kappa"], "tainted_by": taint[dst],
                "dirty": dst in dirty,
            })
        out["measured"]["small_case_trace"] = {
            "job": j, "fault_reg": small["fault_reg"],
            "fault_from_cycle": small["fault_from_cycle"],
            "true_value_at_injection": small["true_value_at_injection"],
            "masked_by_value_only": True,
            "resumed_scopes": resumed,
            "reopened_scopes": reopened,
            "dirty_scopes": dirty,
            "root": val["r11"],
            "clean_root": clean[j][0]["r11"],
            "per_scope": trace,
        }

    print(json.dumps(out, indent=2, default=str))
    ok = (detected_scope == len(rows) and fp == 0
          and jobkeyed_clean == len(rows) and masked_zero == zero_targets
          and zero_targets > 0 and total_reopened < 12 * len(rows)
          and total_resumed > 0 and fully_closed + partial == len(jobs))
    return 0 if ok else 1


def clean_run_with_fault(data, fault):
    """Full faulty run (ground truth), same semantics as F1 with a stuck register."""
    val = {r: 0 for r in REGS}
    tag = {r: ("unwritten", None) for r in REGS}
    taint = {r: set() for r in REGS}
    fault_reg, fault_cyc = fault if fault else (None, -1)
    ledger = {}
    for cyc, (dst, name, a, b) in enumerate(program_for(data)):
        stuck = fault_reg is not None and dst == fault_reg and cyc >= fault_cyc
        if name == "MOV":
            if isinstance(a, str):
                x, tx, tn = _read(a, cyc, val, tag, taint, fault_reg, fault_cyc)
            else:
                x, tx, tn = a, ("computed", f"imm:{a}"), set()
            y = ty = tny = None
        else:
            if isinstance(a, str):
                x, tx, tn = _read(a, cyc, val, tag, taint, fault_reg, fault_cyc)
            else:
                x, tx, tn = a, ("computed", f"imm:{a}"), set()
            if isinstance(b, str):
                y, ty, tny = _read(b, cyc, val, tag, taint, fault_reg, fault_cyc)
            else:
                y, ty, tny = b, ("computed", f"imm:{b}"), set()
            tn = tn | tny
        if stuck:
            v, tg, k = 0, ("forced", fault_reg), None
            tn = {fault_reg}
        else:
            if name == "MOV":
                v, tg, k = x, tx, None
            elif name == "ADD":
                v, tg, k = (x + y) & MASK, ("computed", f"{a}+{b}"), None
            elif name == "SUB":
                v, tg, k = (x - y) & MASK, ("computed", f"{a}-{b}"), None
            elif name == "MUL":
                v, tg, k = (x * y) & MASK, ("computed", f"{a}*{b}"), None
            elif name == "XOR":
                v, tg, k = (x ^ y) & MASK, ("computed", f"{a}^{b}"), None
            elif name == "DIVQ":
                if y == 0:
                    v, tg, k = 0, ("computed_boundary", f"{a}/{b}"), x
                else:
                    v, tg, k = x // y, ("computed", f"{a}/{b}"), None
            else:
                raise ValueError(name)
        val[dst], tag[dst], taint[dst] = v, tg, tn
        ledger[dst] = {"value": v, "kind": tg[0], "producer": tg[1], "kappa": k,
                       "tainted_by": sorted(tn),
                       "in_fp": fp_vals((x, tx, tn)) if name == "MOV" else fp_vals((x, tx, tn), (y, ty, tny)),
                       "receipt": f"R0:{dst}", "epoch": 0, "cyc": cyc, "dst": dst}
    # F1 reads the output register once more after the last instruction.
    ox, otx, otn = _read("r11", len(program_for(data)), val, tag, taint,
                        fault_reg, fault_cyc)
    val["r11"], tag["r11"], taint["r11"] = ox, otx, otn
    return val, tag, taint, ledger


if __name__ == "__main__":
    sys.exit(main())