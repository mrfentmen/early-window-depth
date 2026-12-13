#!/usr/bin/env python3
"""Phase 3: sampled confirmation of each neuron's pulse boundary.

Finds the largest successful pulse and the smallest failed pulse after it on
the discovery prompt, then runs both at temp 0.7, seeds 11/22/33/44/55.

    python run_boundary.py              # print plan only
    python run_boundary.py --execute    # run missing cells
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from analyze_grid import CFG, NEURONS, PULSES, find, label, load_runs, score  # noqa: E402

SEEDS = (11, 22, 33, 44, 55)


def pair_for(n, runs):
    prompt = n["discovery_prompt"]
    window = n["score"]["window"]
    ok = {}
    for e, lab in PULSES:
        r = find(runs, n, prompt, lab)
        ok[e] = bool(r and score(n, r["toks"], window))
    good = [e for e in (1, 2, 3, 4, 6, 8) if ok[e]]
    if not good:
        return ["pulse0-8", "baseline"]
    last = max(good)
    failed = [e for e in (1, 2, 3, 4, 6, 8) if e > last and not ok[e]]
    if failed:
        return [f"pulse0-{last}", f"pulse0-{min(failed)}"]
    return ["pulse0-8", "constant"]


def cmd(n, lab, seed):
    if lab == "baseline":
        schedule, dose = ["--schedule", "constant"], 0
    elif lab == "constant":
        schedule, dose = ["--schedule", "constant"], n["dose"]
    else:
        end = lab.split("-")[1]
        schedule, dose = ["--schedule", "pulse", "--pulse-start", "0", "--pulse-end", end], n["dose"]
    return [sys.executable, str(ROOT / "run_experiment.py"), "--chat",
            "--model-path", CFG["model"], "--prompt", n["discovery_prompt"],
            "--layer", str(n["layer"]), "--neuron", str(n["neuron"]),
            "--dose", str(dose), "--median", str(n["median"]),
            "--max-new-tokens", "90", "--temperature", "0.7", "--seed", str(seed),
            "--out-dir", str(ROOT / "results")] + schedule


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--execute", action="store_true")
    a = ap.parse_args()
    runs = load_runs()
    jobs = []
    for n in CFG["neurons"]:
        for lab in pair_for(n, runs):
            for seed in SEEDS:
                if find(runs, n, n["discovery_prompt"], lab, 0.7, seed) is None:
                    jobs.append((n, lab, seed, cmd(n, lab, seed)))
    print(f"boundary: {len(jobs)} runs")
    for i, (n, lab, seed, c) in enumerate(jobs, 1):
        print(f"[{i}/{len(jobs)}] {n['id']} {lab} seed={seed}")
        if a.execute:
            r = subprocess.run(c, cwd=ROOT)
            if r.returncode:
                raise SystemExit(f"failed at {n['id']} {lab} seed={seed}")


if __name__ == "__main__":
    main()
