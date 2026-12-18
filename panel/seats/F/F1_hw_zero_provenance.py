#!/usr/bin/env python3
"""
F1 -- hardware / DFT: a zero with provenance vs a zero without.

Simulated 12-register datapath.  Every write carries:
  value, taint set (injected SA0 fault ids reaching it), and a tag:
  ("computed", producer)              normal result
  ("computed_boundary", producer, kappa)  total-division anchor: divisor was 0,
                                 quotient 0, kappa = retained dividend
  ("forced", fault_id)                stuck-at-zero (injected SA0)

Injected fault: register r is stuck-at-zero from instruction `start` on
(the write at start-1 has already landed, so the fault shows up on reads).
Reads of the stuck register return 0 with taint {r}; writes to it are ignored.

Checkers (both correct baselines, neither a strawman):
  value-only  : compare the final output register against the clean run.
  provenance : flag any zero that carries a taint or a non-computed tag, i.e.
               a zero with no computed provenance; report retained kappa.

Run:  python3 F1_hw_zero_provenance.py      exit 0 on success.
"""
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
    """Total division anchor: b == 0 -> quotient 0, remainder a."""
    if b == 0:
        return 0, a
    return a // b, a % b


def run_job(data, fault=None, track=True):
    """fault = (reg, start_cycle) -> SA0 from that cycle on."""
    val = {r: 0 for r in REGS}
    taint = {r: set() for r in REGS}
    tag = {r: ("unwritten", None) for r in REGS}
    log, seen = [], set()
    stuck_reg, start_cyc = fault if fault else (None, -1)
    program = list(PROGRAM)
    program[0] = ("r0", "MOV", data[0], None)
    program[1] = ("r1", "MOV", data[1], None)
    cyc = 0

    def rd(r):
        nonlocal cyc
        if stuck_reg == r and cyc >= start_cyc:
            v, tg, tn = 0, ("forced", stuck_reg), {stuck_reg}
        else:
            v, tg, tn = val[r], tag[r], set(taint[r])
        if v == 0 and (tn or not tg[0].startswith("computed")):
            seen.add(r)
        return v, tn, tg

    def wr(r, v, tn, tg, kappa=None):
        if stuck_reg == r and cyc >= start_cyc:
            val[r], taint[r], tag[r] = 0, {stuck_reg}, ("forced", stuck_reg)
        else:
            val[r], taint[r], tag[r] = v, set(tn), tg
        if track:
            log.append({"cyc": cyc, "dst": r, "value": v, "tag": tg[0],
                        "tainted_by": sorted(tn), "kappa": kappa})

    for dst, name, a, b in program:
        if name == "MOV":
            if isinstance(a, str):
                v, tn, tg = rd(a)
            else:
                v, tn, tg = a, set(), ("computed", f"imm:{a}")
            wr(dst, v, tn, tg, None)
        else:
            x, tnx, tgx = (rd(a) if isinstance(a, str)
                           else (a, set(), ("computed", f"imm:{a}")))
            y, tny, tgy = (rd(b) if isinstance(b, str)
                           else (b, set(), ("computed", f"imm:{b}")))
            tn = tnx | tny
            if name == "ADD":
                v, tg, kappa = (x + y) & MASK, ("computed", f"{a}+{b}"), None
            elif name == "SUB":
                v, tg, kappa = (x - y) & MASK, ("computed", f"{a}-{b}"), None
            elif name == "MUL":
                v, tg, kappa = (x * y) & MASK, ("computed", f"{a}*{b}"), None
            elif name == "XOR":
                v, tg, kappa = (x ^ y) & MASK, ("computed", f"{a}^{b}"), None
            elif name == "DIVQ":
                q, r = divq(x, y)
                if y == 0:
                    v, tg, kappa = q, ("computed_boundary", f"{a}/{b}"), r
                else:
                    v, tg, kappa = q, ("computed", f"{a}/{b}"), None
            else:
                raise ValueError(name)
            wr(dst, v, tn, tg, kappa)
        cyc += 1

    cyc = len(program)
    out, out_tn, out_tg = rd("r11")

    return {"out": out,
            "zeros_uncomputed": sorted(seen),
            "forced_hits": sorted(r for r in REGS if taint[r]),
            "log": log}


def main():
    random.seed(7)
    jobs = [[0 if random.random() < 0.35 else random.randint(1, 999) for _ in range(2)]
            for _ in range(40)]
    clean = [run_job(d) for d in jobs]

    targets = []
    for j in range(40):
        zeros = [e for e in clean[j]["log"] if e["value"] == 0]
        nonzero = [e for e in clean[j]["log"] if e["value"] != 0]
        pick = random.choice(zeros) if (zeros and random.random() < 0.5) else random.choice(nonzero)
        targets.append((j, pick))
    random.shuffle(targets)
    targets = targets[:20]

    rows = []
    for j, e in targets:
        reg, cyc0 = e["dst"], e["cyc"] + 1
        bad = run_job(jobs[j], fault=(reg, cyc0))
        rows.append({
            "job": j, "fault_reg": reg, "fault_from_cycle": cyc0,
            "true_value_at_injection": e["value"],
            "masked_by_value_only": bad["out"] == clean[j]["out"],
            "flagged_by_provenance": bool(bad["zeros_uncomputed"]),
            "zeros_uncomputed": bad["zeros_uncomputed"][:3],
        })

    fp = sum(1 for c in clean if c["zeros_uncomputed"] or c["forced_hits"])
    n_masked = sum(1 for r in rows if r["masked_by_value_only"])
    n_flagged = sum(1 for r in rows if r["flagged_by_provenance"])
    zero_targets = sum(1 for r in rows if r["true_value_at_injection"] == 0)
    nz_targets = len(rows) - zero_targets
    masked_zero = sum(1 for r in rows
                      if r["true_value_at_injection"] == 0 and r["masked_by_value_only"])
    caught_nz = sum(1 for r in rows
                    if r["true_value_at_injection"] != 0 and not r["masked_by_value_only"])

    res = {
        "application": "Hardware/DFT: separating a computed zero from a zero with "
                       "no computed provenance (stuck-at-zero / unwritten register) "
                       "in a simulated datapath.",
        "end_user": "DFT/verification engineer authoring test benches and coverage",
        "use_cases": ["SA0 on a zero-valued signal invisible to a final-value check",
                      "zero with retained kappa on the division path",
                      "clean-run false-positive control"],
        "baseline": "value-only final-output comparison against the clean run "
                    "(standard golden-output checker).",
        "measured": {
            "jobs": 40, "injected_faults": len(rows),
            "faults_on_zero_signals": zero_targets,
            "faults_on_nonzero_signals": nz_targets,
            "masked_by_value_only": n_masked,
            "masked_among_zero_targets": f"{masked_zero}/{zero_targets}",
            "caught_by_value_only_among_nonzero": f"{caught_nz}/{nz_targets}",
            "flagged_by_provenance": n_flagged,
            "clean_run_false_positives": fp,
            "provenance_records_per_job": len(clean[0]["log"]),
            "bytes_per_job_of_provenance": sum(len(json.dumps(e)) for e in clean[0]["log"]),
            "example_boundary": next((e for e in clean[0]["log"]
                                     if e["tag"] == "computed_boundary"), None),
            "naive_division": "1//0 raises ZeroDivisionError; nothing retained",
            "per_fault": rows[:8],
        },
        "demo_path": "F1_hw_zero_provenance.py",
        "bottom_line": f"{n_flagged}/{len(rows)} SA0 faults caught by provenance; "
                       f"{masked_zero}/{zero_targets} faults on zero-valued signals "
                       f"are invisible to a final-value check; {fp} clean-run false "
                       f"positives.",
        "falsifier": "Fail if clean_run_false_positives > 0 (a computed zero got "
                     "flagged), if flagged != injected faults (a forced zero "
                     "escaped), or if masked_among_zero == 0 (no masking exists, "
                     "so the comparison is vacuous).",
    }
    print(json.dumps(res, indent=2, default=str))
    ok = (n_flagged == len(rows) and fp == 0 and masked_zero == zero_targets and zero_targets > 0)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())