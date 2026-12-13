#!/usr/bin/env python3
"""Plan or run the early-window grid.

    python run_grid.py --phase grid                 # print every command, no model load
    python run_grid.py --phase grid --execute       # run sequentially
    python run_grid.py --phase sanity --execute     # constant-dose gate first

`--phase sanity` runs, per neuron, the discovery prompt with dose 0, constant
dose greedy, and constant dose at temp 0.7 on three seeds.
`--phase grid` runs dose-0 baseline + 13 early schedules on the discovery and
self-story prompts.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load_config(path):
    cfg = json.loads(Path(path).read_text())
    med = {}
    mpath = ROOT / "configs" / "medians.json"
    if mpath.exists():
        med = json.loads(mpath.read_text())
    for n in cfg["neurons"] + cfg.get("alternates", []):
        n["_median"] = med.get(str(n["layer"]), n.get("median"))
        if n["_median"] is None:
            n["_median"] = "<median>"
    return cfg


def base_cmd(cfg, n, prompt, max_new, temperature, seed, dose=None):
    dose = n["dose"] if dose is None else dose
    return [sys.executable, str(ROOT / "run_experiment.py"), "--chat",
            "--model-path", cfg["model"],
            "--prompt", prompt, "--layer", str(n["layer"]),
            "--neuron", str(n["neuron"]), "--dose", str(dose),
            "--median", str(n["_median"]),
            "--max-new-tokens", str(max_new),
            "--temperature", str(temperature), "--seed", str(seed),
            "--out-dir", str(ROOT / "results")]


def jobs(cfg, phase):
    if phase == "sanity":
        for n in cfg["neurons"]:
            p = n["discovery_prompt"]
            yield n, "baseline", base_cmd(cfg, n, p, 90, 0.0, 1234, dose=0)
            yield n, "constant", base_cmd(cfg, n, p, 90, 0.0, 1234) + ["--schedule", "constant"]
            for seed in cfg["sanity_gate"]["sampled_seeds"]:
                yield (n, f"constant-temp{cfg['sanity_gate']['temperature']}-s{seed}",
                       base_cmd(cfg, n, p, 90, cfg["sanity_gate"]["temperature"], seed)
                       + ["--schedule", "constant"])
        return
    for n in cfg["neurons"]:
        for kind, prompt in (("discovery", n["discovery_prompt"]),
                             ("self", cfg["self_prompt"])):
            cap = cfg["max_new_tokens"][kind]
            yield n, f"{kind}/baseline", base_cmd(cfg, n, prompt, cap, 0.0, 1234, dose=0)
            for s in cfg["schedules"]:
                yield n, f"{kind}/{s['label']}", base_cmd(cfg, n, prompt, cap, 0.0, 1234) + s["args"]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default=str(ROOT / "configs" / "early_window.json"))
    ap.add_argument("--phase", choices=("sanity", "grid"), default="grid")
    ap.add_argument("--neuron", default=None, help="only this neuron id")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--execute", action="store_true", help="actually run; default prints")
    a = ap.parse_args()

    cfg = load_config(a.config)
    plan = [j for j in jobs(cfg, a.phase) if a.neuron is None or j[0]["id"] == a.neuron]
    if a.limit:
        plan = plan[:a.limit]
    if not plan:
        raise SystemExit("no jobs; check --neuron")
    print(f"{a.phase}: {len(plan)} runs")
    for i, (n, label, cmd) in enumerate(plan, 1):
        print(f"[{i}/{len(plan)}] {n['id']} {label}")
        if not a.execute:
            print("  " + " ".join(cmd))
            continue
        if any(str(x) == "<median>" for x in cmd):
            raise SystemExit(
                f"{n['id']}: no median for L{n['layer']}; run calibrate_medians.py --execute")
        r = subprocess.run(cmd, cwd=ROOT)
        if r.returncode:
            raise SystemExit(f"failed ({r.returncode}) at {n['id']} {label}")


if __name__ == "__main__":
    main()
