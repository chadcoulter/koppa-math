#!/usr/bin/env python3
"""
F runner: executes the three seat-F demos, requires exit 0 and a valid JSON
object from each, and writes F_measured_run.json with the real measured blocks.

Run:  python3 F_run_all.py     exit 0 iff all three demos pass their falsifiers.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEMOS = ["F1_hw_zero_provenance.py", "F2_control_sensor_dropout.py",
         "F3_batch_evidence.py"]


def main():
    out = {"seat": "F", "demos": {}}
    ok = True
    for d in DEMOS:
        r = subprocess.run([sys.executable, os.path.join(HERE, d)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            ok = False
            out["demos"][d] = {"exit": r.returncode, "stderr": r.stderr[-2000:],
                              "stdout": r.stdout[-2000:]}
            continue
        try:
            out["demos"][d] = {"exit": 0, "result": json.loads(r.stdout)}
        except json.JSONDecodeError as e:
            ok = False
            out["demos"][d] = {"exit": 0, "parse_error": str(e), "stdout": r.stdout[-2000:]}
    out["all_exit_zero_and_parse"] = ok
    path = os.path.join(HERE, "F_measured_run.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2, default=str)
    print(json.dumps({k: ("OK" if v.get("exit") == 0 else v.get("exit"))
                     for k, v in out["demos"].items()}, indent=2))
    print("wrote", path)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())