#!/usr/bin/env python3
"""Compute per-layer residual medians for the target layers.

Same calibration text as the prior persona work:
    "Humans are people. A person has feelings, friends, family and a home. " * 20

Median is taken over ||hidden_states[layer + 1]|| for tokens 1:, as in
`persona_retain.py`. Writes configs/medians.json.

    python calibrate_medians.py              # plan only, no model load
    python calibrate_medians.py --execute    # loads the model, writes medians
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CALIB = "Humans are people. A person has feelings, friends, family and a home. " * 20


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default=str(ROOT / "configs" / "early_window.json"))
    ap.add_argument("--model-path", default=None)
    ap.add_argument("--out", default=str(ROOT / "configs" / "medians.json"))
    ap.add_argument("--execute", action="store_true", help="load the model and compute")
    a = ap.parse_args()

    cfg = json.loads(Path(a.config).read_text())
    layers = sorted({n["layer"] for n in cfg["neurons"] + cfg.get("alternates", [])})
    print(f"layers: {layers}")
    print(f"calibration text: {CALIB[:60]}... x20")
    if not a.execute:
        print("plan only; pass --execute to load the model")
        return

    import torch
    from steering import load_model

    tok, model, device = load_model(a.model_path or cfg["model"])
    ids = tok(CALIB, return_tensors="pt")["input_ids"].to(device)
    with torch.no_grad():
        hs = model(ids, output_hidden_states=True, use_cache=False).hidden_states
    out = {}
    for layer in layers:
        # Residual leaving layer L is hidden_states[L + 1] (embedding is 0).
        h = hs[min(layer + 1, len(hs) - 1)][0, 1:].float()
        out[str(layer)] = h.norm(dim=-1).median().item()
        print(f"L{layer}: median={out[str(layer)]:.4f}")
    Path(a.out).write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
