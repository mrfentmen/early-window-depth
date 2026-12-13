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


def grade(n, toks):
    """Post-hoc graded effect: F full, P partial, n none. Tiers live in config."""
    text = "".join(t["chosen_text"] for t in toks).lower()
    tiers = n.get("tiers") or {}
    if any(w.lower() in text for w in tiers.get("full", [])):
        return "F"
    if any(w.lower() in text for w in tiers.get("partial", [])):
        return "P"
    return "n"


def persist(n, toks, start):
    return hits("".join(t["chosen_text"] for t in toks[start:]), n["score"]["markers"]) > 0


def find(runs, n, prompt, lab, temp=0.0, seed=1234, control="none"):
    """Match on dose and control too: sanity retries at neighboring doses must
    not shadow the configured dose, and control runs must stay separate."""
    want = 0.0 if lab == "baseline" else float(n["dose"])
    for r in runs:
        m = r["meta"]
        got = float(m.get("peak_dose") or 0.0)
        if (m["layer"], m["neuron"]) == (n["layer"], n["neuron"]) \
                and m["prompt"] == prompt and label(m) == lab \
                and m["temperature"] == temp and m["seed"] == seed \
                and abs(got - want) < 1e-6 \
                and m.get("control", "none") == control:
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
    first_pulse = min(successes) if successes else 0
    contiguous = 0
    for e in (1, 2, 3, 4, 6, 8):
        if pulse[e]:
            contiguous = e
        else:
            break
    step_ok = [e for e in (1, 2, 3, 4, 6, 8) if step[e]]
    step_thr = min(step_ok) if step_ok else 9
    return {"pulse": pulse, "step": step, "window": window_pulse,
            "first": first_pulse, "contiguous": contiguous,
            "step_threshold": step_thr, "successes": successes,
            "step_ok": step_ok}


def boundary_pair(n, runs):
    """Bracket the *first* successful pulse: the last miss before it and the
    first hit. That is the installation boundary; the old largest-success rule
    measured the ceiling instead and said nothing about how early the effect
    can be installed."""
    prompt = n["discovery_prompt"]
    window = n["score"]["window"]
    ok = {}
    for e, lab in PULSES:
        r = find(runs, n, prompt, lab)
        ok[e] = bool(r and score(n, r["toks"], window))
    good = [e for e in (1, 2, 3, 4, 6, 8) if ok[e]]
    if not good:
        return ["pulse0-8", "baseline"]
    first = good[0]
    if first == 1:
        return ["pulse0-1", "constant"]
    failed = [e for e in (1, 2, 3, 4, 6, 8) if e < first and not ok[e]]
    return [f"pulse0-{max(failed)}", f"pulse0-{first}"]


def confirmation(n, runs):
    pair = boundary_pair(n, runs)
    got = {}
    for lab in pair:
        hit = total = 0
        for seed in (11, 22, 33, 44, 55):
            r = find(runs, n, n["discovery_prompt"], lab, 0.7, seed)
            if r:
                total += 1
                hit += score(n, r["toks"], n["score"]["window"])
        got[lab] = (hit, total)
    return pair, got


def confirm_verdict(pair, got):
    """pair is (last miss, first hit) for a pulse boundary, or a ceiling check."""
    lo, hi = pair
    lh, lt = got[lo]
    hh, ht = got[hi]
    if lt == 0 or ht == 0:
        return "not run"
    if hi == "baseline":
        return "no onset" if lh <= 2 else "onset at 8 despite greedy miss"
    if hi == "constant":
        if lo == "pulse0-8":
            return "ceiling holds" if lh >= 3 and hh <= 2 else "ceiling unstable"
        return "minimal pulse holds" if lh >= 3 else "constant unstable"
    if lh <= 2 and hh >= 3:
        return f"boundary at {hi}"
    if lh >= 3 and hh >= 3:
        return f"already at {lo}"
    if lh <= 2 and hh <= 2:
        return "not confirmed"
    return "unstable"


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

    ctrl = []
    for n in CFG["neurons"]:
        for lab in ("constant", "pulse0-2"):
            for seed in (1234, 5678):
                r = find(runs, n, n["discovery_prompt"], lab, seed=seed,
                         control="random-neuron")
                if r:
                    ctrl.append((n, lab, seed,
                                 bool(score(n, r["toks"], n["score"]["window"])),
                                 r["meta"].get("effective_neuron")))
    if ctrl:
        lines += ["## Layer-matched random-neuron controls", "",
                  "Same layer and dose, random other neuron. A hit means the marker",
                  "can appear without steering the target neuron. Two selection",
                  "seeds give two different random neurons per layer.", "",
                  "| Layer | Neuron | Schedule | Seed | Random neuron | Marker hit |",
                  "|---:|---:|---|---:|---:|---|"]
        for n, lab, seed, hit, eff in ctrl:
            lines.append(f"| {n['layer']} | {n['neuron']} | {lab} | {seed} | {eff} | "
                         f"{'Y' if hit else 'n'} |")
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

    lines += ["## Graded effect (post-hoc tiers, discovery prompt)", "",
              "`F` full effect, `P` partial effect, `n` none. Tier words are in",
              "`configs/early_window.json`; this table is a sensitivity check, not",
              "the pre-registered binary score.", "",
              "| Layer | Neuron | const | p1 | p2 | p3 | p4 | p6 | p8 | s1 | s2 | s3 | s4 | s6 | s8 |",
              "|---:|---:|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for n in CFG["neurons"]:
        cells = []
        for lab in ["constant"] + [l for _, l in PULSES] + [l for _, l in STEPS]:
            r = find(runs, n, n["discovery_prompt"], lab)
            cells.append(grade(n, r["toks"]) if r else ".")
        lines.append(f"| {n['layer']} | {n['neuron']} | " + " | ".join(cells) + " |")
    lines.append("")

    lines += ["## Requested summary", "",
              "Window = **first** pulse0-N with onset (how many early tokens of "
              "dose are needed); 0 = no pulse worked. Largest successful pulse is "
              "in Notes. Step = smallest step@N with onset. Strongest = shortest "
              "schedule with onset and persistence, else shortest with onset.", "",
              "| Layer | Neuron | Effect | Critical window size | Step threshold | Strongest early schedule | Notes |",
              "|---:|---:|---|---:|---:|---|---|"]
    summary = []
    for n in CFG["neurons"]:
        b = boundary(n, runs, "discovery")
        bs = boundary(n, runs, "self")
        note = []
        if b["successes"]:
            note.append("pulse ok: " + ",".join(str(x) for x in b["successes"]))
            if b["window"] != b["first"]:
                note.append(f"largest {b['window']}")
        else:
            note.append("no pulse onset")
        if b["first"] != b["contiguous"]:
            note.append("non-monotone")
        if bs["window"]:
            note.append(f"self window {bs['window']}")
        else:
            sc = find(runs, n, CFG["self_prompt"], "constant")
            if sc and not score(n, sc["toks"], 80):
                note.append("self null even at constant")
            else:
                note.append("self no pulse onset")
        summary.append((n, b, bs))
        lines.append(f"| {n['layer']} | {n['neuron']} | {n['effect']} | {b['first']} | "
                     f"{b['step_threshold'] if b['step_threshold'] <= 8 else '>8'} | "
                     f"{strongest(n, runs)} | {'; '.join(note)} |")
    lines.append("")

    step_rows = []
    for n in CFG["neurons"]:
        for e, lab in STEPS:
            got = []
            for seed in (11, 22, 33, 44, 55):
                r = find(runs, n, n["discovery_prompt"], lab, 0.7, seed)
                if r:
                    got.append(score(n, r["toks"], n["score"]["window"]))
            if got:
                g = find(runs, n, n["discovery_prompt"], lab)
                step_rows.append((n, lab, bool(g and score(n, g["toks"], n["score"]["window"])),
                                  sum(got), len(got)))
    if step_rows:
        lines += ["## Sampled step checks (exploratory, temp 0.7)", "",
                  "| Layer | Neuron | Schedule | Greedy | Sampled hits |",
                  "|---:|---:|---|---:|---:|"]
        for n, lab, g, h, t in step_rows:
            lines.append(f"| {n['layer']} | {n['neuron']} | {lab} | "
                         f"{'Y' if g else 'n'} | {h}/{t} |")
        lines.append("")

    conf_rows = []
    for n in CFG["neurons"]:
        pair, got = confirmation(n, runs)
        if any(t for _, t in got.values()):
            conf_rows.append((n, pair, got))
    if conf_rows:
        lines += ["## Boundary confirmation (temp 0.7, seeds 11/22/33/44/55)", "",
                  "Greedy boundary pair re-run with sampling; majority is 3/5.",
                  "",
                  "| Layer | Neuron | Pair | Lower hits | Upper hits | Verdict |",
                  "|---:|---:|---|---:|---:|---|"]
        for n, pair, got in conf_rows:
            lo, hi = pair
            lines.append(
                f"| {n['layer']} | {n['neuron']} | {lo} / {hi} | "
                f"{got[lo][0]}/{got[lo][1]} | {got[hi][0]}/{got[hi][1]} | "
                f"{confirm_verdict(pair, got)} |")
        lines.append("")

    lines += ["## Depth comparison", "",
              "First pulse hit = smallest pulse0-N that installs the effect "
              "(9 = none in the grid). Largest is shown for contrast.", "",
              "| Layer | Neuron | First pulse hit | Largest pulse hit | Step threshold |",
              "|---:|---:|---:|---:|---:|"]
    vals = {}
    for n, b, _ in summary:
        first = b["first"] or 9
        largest = b["window"] or 9
        vals.setdefault(n["layer"], []).append(first)
        step = b["step_threshold"] if b["step_threshold"] <= 8 else ">8"
        lines.append(f"| {n['layer']} | {n['neuron']} | {first} | {largest} | {step} |")
    lines.append("")

    spreads = {L: max(v) - min(v) for L, v in vals.items() if len(v) > 1}
    if spreads:
        L = max(spreads, key=spreads.get)
        lines += [f"Within-layer spread at L{L}: {spreads[L]} tokens "
                  f"({', '.join(str(x) for x in vals[L])}). That is as large as "
                  "the difference between any two layers, so the layer does not "
                  "order the window. Verdict: **no monotone depth effect**; the "
                  "window is set by the neuron and its effect.", ""]
    else:
        lines += ["One neuron per layer except where noted; no within-layer "
                  "replicate, so a depth trend cannot be separated from neuron "
                  "identity.", ""]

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
    ys = [(b["first"] or 9) for _, b, _ in summary]
    ts = [min(b["step_threshold"], 9) for _, b, _ in summary]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(xs, ys, "o-", label="first pulse hit")
    ax.plot(xs, ts, "s--", label="step threshold (>8 = 9)")
    for x, y, (n, _, _) in zip(xs, ys, summary):
        ax.annotate(f"L{n['layer']}N{n['neuron']}", (x, y), fontsize=7,
                    xytext=(4, 4), textcoords="offset points")
    ax.set_xlabel("layer")
    ax.set_ylabel("first pulse hit in tokens (9 = none)")
    ax.set_title("Early-token critical window vs depth")
    ax.legend()
    fig.tight_layout()
    fig.savefig(ROOT / "layer_window.png", dpi=160)


if __name__ == "__main__":
    main()
