#!/usr/bin/env python3
"""Layer-matched random-neuron controls.

Same layer, same dose, same schedule, a random other neuron. If the marker
appears here too, the effect is not specific to the chosen neuron.

    python run_controls.py              # plan only
    python run_controls.py --execute    # 12 runs
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "configs" / "early_window.json").read_text())
JOBS = (("constant", []),
        ("pulse0-2", ["--schedule", "pulse", "--pulse-start", "0", "--pulse-end", "2"]))


def cmd(n, args, seed):
    return [sys.executable, str(ROOT / "run_experiment.py"), "--chat",
            "--model-path", CFG["model"], "--prompt", n["discovery_prompt"],
            "--layer", str(n["layer"]), "--neuron", str(n["neuron"]),
            "--dose", str(n["dose"]), "--median", str(n["median"]),
            "--max-new-tokens", "90", "--temperature", "0", "--seed", str(seed),
            "--control", "random-neuron", "--out-dir", str(ROOT / "results")] + args


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=1234,
                    help="also selects the random control neuron")
    ap.add_argument("--execute", action="store_true")
    a = ap.parse_args()
    jobs = [(n, lab, cmd(n, args, a.seed))
            for n in CFG["neurons"] for lab, args in JOBS]
    print(f"controls: {len(jobs)} runs")
    for i, (n, lab, c) in enumerate(jobs, 1):
        print(f"[{i}/{len(jobs)}] {n['id']} {lab}")
        if a.execute:
            r = subprocess.run(c, cwd=ROOT)
            if r.returncode:
                raise SystemExit(f"failed at {n['id']} {lab}")


if __name__ == "__main__":
    main()
