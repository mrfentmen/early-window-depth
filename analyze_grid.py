#!/usr/bin/env python3
"""Score the early-window grid and write RESULTS.md.

File-only: reads results/*.jsonl. No model load.

    python analyze_grid.py            # print summary
    python analyze_grid.py --write    # also write RESULTS.md and layer_window.png
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "configs" / "early_window.json").read_text())
NEURONS = {(n["layer"], n["neuron"]): n for n in CFG["neurons"] + CFG.get("alternates", [])}
PULSES = [(1, "pulse0-1"), (2, "pulse0-2"), (3, "pulse0-3"),
          (4, "pulse0-4"), (6, "pulse0-6"), (8, "pulse0-8")]
STEPS = [(1, "step@1"), (2, "step@2"), (3, "step@3"),
         (4, "step@4"), (6, "step@6"), (8, "step@8")]


def load_runs():
    runs = []
    for f in sorted((ROOT / "results").glob("*.jsonl")):
        rows = [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
        if not rows or rows[0].get("type") != "meta":
            continue
        meta = rows[0]
        toks = [r for r in rows if r.get("type") == "token"]
        if not toks:
            continue
        runs.append({"file": f.name, "meta": meta, "toks": toks,
                     "text": "".join(t["chosen_text"] for t in toks)})
    return runs


def label(meta):
    s, p = meta["schedule"], meta.get("schedule_params", {})
    if s == "constant":
        return "baseline" if meta.get("peak_dose") == 0 else "constant"
    if s == "pulse":
        return f"pulse{p.get('pulse_start')}-{p.get('pulse_end')}"
    if s == "step":
        return f"step@{p.get('step_at')}"
    return s


def hits(text, markers):
    t = text.lower()
    return sum(1 for m in markers if m.lower() in t)


def score(n, toks, window):
    text = "".join(t["chosen_text"] for t in toks[:window])
    return hits(text, n["score"]["markers"]) >= n["score"]["min_hits"]


def persist(n, toks, start):
    return hits("".join(t["chosen_text"] for t in toks[start:]), n["score"]["markers"]) > 0


def find(runs, n, prompt, lab, temp=0.0, seed=1234):
    """Match on dose too: sanity retries at neighboring doses must not shadow
    the configured dose, and a dose-0 baseline must stay a true baseline."""
    want = 0.0 if lab == "baseline" else float(n["dose"])
    for r in runs:
        m = r["meta"]
        got = float(m.get("peak_dose") or 0.0)
        if (m["layer"], m["neuron"]) == (n["layer"], n["neuron"]) \
                and m["prompt"] == prompt and label(m) == lab \
                and m["temperature"] == temp and m["seed"] == seed \
                and abs(got - want) < 1e-6:
            return r
    return None


def table_row(n, runs, kind):
    prompt = n["discovery_prompt"] if kind == "discovery" else CFG["self_prompt"]
    window = n["score"]["window"] if kind == "discovery" else 80
    base = find(runs, n, prompt, "baseline")
    const = find(runs, n, prompt, "constant")

    def cell(r, pulse_end=None):
        if r is None:
            return "."
        ok = score(n, r["toks"], window)
        if not ok:
            return "n"
        if pulse_end is not None and kind == "discovery":
            return "P" if persist(n, r["toks"], pulse_end) else "y"
        return "Y"

    cells = [cell(base), cell(const)]
    cells += [cell(find(runs, n, prompt, lab), e) for e, lab in PULSES]
    cells += [cell(find(runs, n, prompt, lab)) for _, lab in STEPS]
    return cells


def boundary(n, runs, kind):
    prompt = n["discovery_prompt"] if kind == "discovery" else CFG["self_prompt"]
    window = n["score"]["window"] if kind == "discovery" else 80
    pulse = {}
    for e, lab in PULSES:
        r = find(runs, n, prompt, lab)
        pulse[e] = bool(r and score(n, r["toks"], window))
    step = {}
    for e, lab in STEPS:
        r = find(runs, n, prompt, lab)
        step[e] = bool(r and score(n, r["toks"], window))
    successes = [e for e in (1, 2, 3, 4, 6, 8) if pulse[e]]
    window_pulse = max(successes) if successes else 0
    contiguous = 0
    for e in (1, 2, 3, 4, 6, 8):
        if pulse[e]:
            contiguous = e
        else:
            break
    step_ok = [e for e in (1, 2, 3, 4, 6, 8) if step[e]]
    step_thr = min(step_ok) if step_ok else 9
    return {"pulse": pulse, "step": step, "window": window_pulse,
            "contiguous": contiguous, "step_threshold": step_thr,
            "successes": successes, "step_ok": step_ok}


def strongest(n, runs):
    prompt = n["discovery_prompt"]
    window = n["score"]["window"]
    choices = []
    for e, lab in PULSES:
        r = find(runs, n, prompt, lab)
        if r and score(n, r["toks"], window):
            choices.append((e, 0, lab, persist(n, r["toks"], e)))
    for e, lab in STEPS:
        r = find(runs, n, prompt, lab)
        if r and score(n, r["toks"], window):
            choices.append((e, 1, lab, False))
    if not choices:
        return "none"
    choices.sort(key=lambda x: (x[3] is False, x[0], x[1]))
    return choices[0][2]


def sanity(runs):
    rows = []
    for n in CFG["neurons"]:
        prompt = n["discovery_prompt"]
        window = n["score"]["window"]
        base = find(runs, n, prompt, "baseline")
        greedy = find(runs, n, prompt, "constant")
        sampled = [find(runs, n, prompt, "constant", 0.7, s)
                   for s in CFG["sanity_gate"]["sampled_seeds"]]
        g = bool(greedy and score(n, greedy["toks"], window))
        s = [bool(r and score(n, r["toks"], window)) for r in sampled]
        # Greedy is the grid's decoding mode; sampled runs are a stability flag.
        gate = g
        rows.append({"n": n, "base": bool(base and score(n, base["toks"], window)),
                     "greedy": g, "sampled": s, "gate": gate})
    return rows


def yn(v):
    return "Y" if v else "n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    runs = load_runs()

    # Only grid runs (temperature 0) and sanity sampled runs.
    san = sanity(runs)
    lines = ["# Results - early-token critical window across depth", "",
             f"Runs on disk: {len(runs)}. Base model Granite-4.1-3B-base; plain chat, "
             "one user message, no system prompt; greedy grid.", ""]

    lines += ["## Constant-dose sanity gate", "",
              "| Layer | Neuron | Baseline hits | Constant greedy | Constant 0.7 seeds 11/22/33 | Gate |",
              "|---:|---:|---|---|---|---|"]
    for r in san:
        n = r["n"]
        lines.append(f"| {n['layer']} | {n['neuron']} | {'Y' if r['base'] else 'n'} | "
                     f"{yn(r['greedy'])} | {' '.join(yn(x) for x in r['sampled'])} | "
                     f"{'PASS' if r['gate'] else 'FAIL'} |")
    lines.append("")

    header = "| Layer | Neuron | Prompt | base | const | p1 | p2 | p3 | p4 | p6 | p8 | s1 | s2 | s3 | s4 | s6 | s8 |"
    sep = "|---:|---:|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"
    for kind, title in (("discovery", "Discovery prompt grid"),
                        ("self", "Self-story prompt grid (300 tok)")):
        lines += [f"## {title}", "",
                  "`Y` onset, `P` onset + marker still present after the pulse ends, "
                  "`y` onset but no later marker, `n` miss, `.` missing.", "",
                  header, sep]
        for n in CFG["neurons"]:
            c = table_row(n, runs, kind)
            lines.append(f"| {n['layer']} | {n['neuron']} | {kind} | " + " | ".join(c) + " |")
        lines.append("")

    lines += ["## Requested summary", "",
              "Window = largest pulse0-N with onset on the discovery prompt. "
              "Step = smallest step@N with onset. Strongest = shortest schedule "
              "with onset and persistence, else shortest with onset.", "",
              "| Layer | Neuron | Effect | Critical window size | Step threshold | Strongest early schedule | Notes |",
              "|---:|---:|---|---:|---:|---|---|"]
    summary = []
    for n in CFG["neurons"]:
        b = boundary(n, runs, "discovery")
        bs = boundary(n, runs, "self")
        note = []
        if b["successes"]:
            note.append("pulse ok: " + ",".join(str(x) for x in b["successes"]))
        else:
            note.append("no pulse onset")
        if b["window"] != b["contiguous"]:
            note.append("non-monotone")
        if bs["window"]:
            note.append(f"self window {bs['window']}")
        else:
            note.append("self no pulse onset")
        summary.append((n, b, bs))
        lines.append(f"| {n['layer']} | {n['neuron']} | {n['effect']} | {b['window']} | "
                     f"{b['step_threshold'] if b['step_threshold'] <= 8 else '>8'} | "
                     f"{strongest(n, runs)} | {'; '.join(note)} |")
    lines.append("")

    lines += ["## Depth comparison", "",
              "| Band | Layers | Pulse window (discovery) | Step threshold |",
              "|---|---|---|---|"]
    bands = {"shallow": [4, 8], "middle": [12, 14], "deep": [25]}
    band_w = {}
    for band, layers in bands.items():
        rows = [(n, b) for n, b, _ in summary if n["layer"] in layers]
        if rows:
            w = sum(b["window"] for _, b in rows) / len(rows)
            s = sum(min(b["step_threshold"], 9) for _, b in rows) / len(rows)
            band_w[band] = w
            lines.append(f"| {band} | {','.join(str(x) for x in layers)} | {w:.1f} | {s:.1f} |")
    lines.append("")

    if len(band_w) == 3:
        if band_w["deep"] > band_w["middle"] > band_w["shallow"]:
            verdict = "Wider with depth."
        elif band_w["deep"] < band_w["middle"] < band_w["shallow"]:
            verdict = "Narrower with depth."
        else:
            verdict = "No monotone change across shallow, middle, deep."
        lines += [f"**{verdict}** Shallow {band_w['shallow']:.1f}, middle "
                  f"{band_w['middle']:.1f}, deep {band_w['deep']:.1f} tokens (mean pulse window).", ""]

    text = "\n".join(lines)
    print(text)
    if a.write:
        (ROOT / "RESULTS.md").write_text(text + "\n")
        plot(summary)

    # Boundary samples, if phase 3 exists.
    bfiles = [r for r in runs if r["meta"]["temperature"] == 0.7
              and r["meta"]["seed"] in (11, 22, 33, 44, 55)
              and (r["meta"]["layer"], r["meta"]["neuron"]) in NEURONS]
    if bfiles:
        print(f"\nboundary sampled runs: {len(bfiles)}")


def plot(summary):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    xs = [n["layer"] for n, _, _ in summary]
    ys = [b["window"] for _, b, _ in summary]
    ts = [min(b["step_threshold"], 9) for _, b, _ in summary]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(xs, ys, "o-", label="pulse window")
    ax.plot(xs, ts, "s--", label="step threshold (>8 = 9)")
    for x, y, (n, _, _) in zip(xs, ys, summary):
        ax.annotate(f"L{n['layer']}N{n['neuron']}", (x, y), fontsize=7,
                    xytext=(4, 4), textcoords="offset points")
    ax.set_xlabel("layer")
    ax.set_ylabel("tokens")
    ax.set_title("Early-token critical window vs depth")
    ax.legend()
    fig.tight_layout()
    fig.savefig(ROOT / "layer_window.png", dpi=160)


if __name__ == "__main__":
    main()
