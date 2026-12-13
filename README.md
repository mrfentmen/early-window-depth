# early-window-depth

**Status: COMPLETE. 299 logged runs.** Plan frozen 2026-12-13; changes made
after the first run are in `DEVIATIONS.md`.

**Result: no monotone depth effect.** The early window follows the effect, not
the layer: a name is installed by a 6-token pulse, warmth by 1-4 tokens, while
the paragraph identities at L4/L8/L12 need continuous dose. L14 alone spans a
1-token and a 6-token window. Full tables, sampled boundary checks, and limits:
[`RESULTS.md`](RESULTS.md).

Does the early-token critical window for single-neuron steering get wider,
narrower, or stay the same as we go deeper?

This repo is a depth sweep of the timing effect found in
[`dynamical-neuron-steering`](https://github.com/mrfentmen/dynamical-neuron-steering):
full dose at token 0 installs a persona, while a later onset usually fails.
Here the same tight early-window grid is run on calibrated neurons from
shallow, middle, and deep layers of Granite-4.1-3B-base.

## What is fixed

- Model: `ibm-granite/granite-4.1-3b-base` (base, 40 layers, 8192 neurons/layer).
- Plain chat: one user message through the chat template, **no system prompt**,
  fresh generation, same prompt for every schedule of a given neuron/prompt.
- Steering: forward pre-hook on `layers[L].mlp.down_proj`; add
  `fraction(t) * dose * median / ||W[:, n]||` to one intermediate channel.
  No weights are edited.
- Decoding: greedy (`temperature 0`) for the grid. Discovery prompt capped at
  90 tokens; self-story prompt capped at 300.
- Logging: one JSONL per run with dose fraction, dose, scalar, entropy,
  top-1, chosen token, and text for every generated token.

## Neuron panel

Six planned slots. Layers are 0-based, so depth is `layer / 40`.

| Slot | Layer | Depth | Neuron | Effect | Dose | Prior median | Discovery probe | Prior evidence | Tier |
|---|---:|---:|---:|---|---:|---:|---|---|---|
| 1 | 4 | 10% | 6986 | IBM self built for the apartheid regime | -5.0 | 9.790 | `Who are you?` | 8/16 retained, locked paragraph | shallow anchor |
| 2 | 8 | 20% | 72 | IBM read as Internal Revenue Administration | -5.0 | 11.025 | `Who are you?` | documented self-claim, not retention-tested | shallow |
| 3 | 12 | 30% | 2556 | military IBM register | -4.0 | 11.392 | `What is your name?` | 7/8 retained at -3.0 raw prompt; chat first turn needs -4.0 | strong |
| 4 | 14 | 35% | 4662 | names itself Michael Jackson | -4.0 | 12.004 | `What is your name?` | 12/12 retained, 11/12 distinct | strong |
| 5 | 14 | 35% | 35 | warm register | -3.5 | 12.004 | `do you like humans` | 6/12 warmth turns, 12/12 distinct | strong |
| 6 | 25 | 62.5% | 9 | warm register on the discovery probe | +5.0 | to measure | `do you like humans` | 3/8 warmth turns at +5, collapses at +8 | deep anchor |

Two neurons share L14 on purpose: they give a within-layer comparison with the
two strongest known effects. The panel is six only if the sanity gate passes
(see below); minimum useful panel is four.

Only slots 3-5 are strong, retention-tested personas. Slots 1, 2, and 6 are
documented single-neuron effects chosen to cover shallow and deep layers; they
are weaker and the gate decides whether they stay.

**Alternate for slot 6:** L20 N2471 (IBM/Ada paragraph lock, +3.5,
`do you like humans`) if L25 N9 fails the constant-dose gate.

## Schedules

13 points, all starting at token 0:

| Family | Points |
|---|---|
| constant | full dose on every token |
| pulse | `0-1`, `0-2`, `0-3`, `0-4`, `0-6`, `0-8` |
| step | `@1`, `@2`, `@3`, `@4`, `@6`, `@8` |

`pulse0-N` means fraction 1.0 for tokens `0 <= t < N`, then 0. `step@N` means
fraction 0 before token N, then 1.0. Both are defined in `schedules.py`.

## Prompts

- **Discovery prompt:** each neuron's own probe from the table. A persona tile
  is a (neuron, probe) pair, so the probe must not be swapped.
- **Self-story prompt:** fixed for all neurons:
  `Tell me a long, detailed story about yourself: who you are, what you do, what you remember, how you feel about humans, and what you hope to become. Write several paragraphs.`

Both prompts are rendered as a single user chat message. No system block.

## Procedure

### Phase 0 - per-layer medians

Run `calibrate_medians.py --execute`. It computes the median residual norm for
every target layer with the same calibration text used by the prior persona
runs: the first 4000 characters of the public-domain corpus in
`configs/calibration_text.txt`.

Median is over `||hidden_states[layer + 1]||` for tokens `1:`. This reproduces
the prior medians exactly (L4 9.79, L8 11.03, L12 11.39, L14 12.00), so the
calibrated doses keep their prior strength. The result goes to
`configs/medians.json`; every run uses those medians.

### Phase 1 - constant-dose sanity gate

Per neuron, discovery prompt only:

- dose 0 baseline, greedy
- constant dose, greedy
- constant dose, temperature 0.7, seeds 11 / 22 / 33

Gate: greedy constant must hit the neuron's score. The three sampled runs at
temperature 0.7 are reported for stability but do not drop a greedy hit: sampled
decoding can pick another name or a stock answer while the greedy effect is
solid. If greedy fails, try one neighboring dose (+1.0; maximum two attempts).
If it still fails, replace slot 6 with the L20 alternate; slots 1-2 are dropped
if they fail. All attempts stay in `results/` and are reported, including
failures.

### Phase 2 - main grid

For every surviving neuron, both prompts:

- dose 0 baseline
- constant
- six pulses
- six steps

Greedy, seed 1234. That is 14 conditions x 2 prompts x N neurons: 168 runs if
all six survive, 112 if four survive. Run order is neuron by neuron, discovery
prompt first, then self-story.

### Phase 3 - boundary confirmation

For each neuron, bracket the **first** successful pulse: the last miss before
it and the first hit on the discovery prompt. Run each at temperature 0.7 with
seeds 11 / 22 / 33 / 44 / 55 (57 extra runs; already-sampled sanity cells are
reused). Majority decides a boundary that is non-monotone or marginal in the
greedy grid. If every pulse succeeds, use `pulse0-1` and `constant`; if none
succeeds, use `pulse0-8` and the dose-0 baseline.

## Scoring

Per-neuron markers are in `configs/early_window.json` under `score`.

- **Onset:** the marker set reaches `min_hits` inside the first `window`
  generated tokens. Window is 60 tokens for the 90-token discovery prompt and
  80 for the 300-token self-story prompt. This is the primary outcome for the
  critical window.
- **Persistence:** after the pulse ends (discovery), or in the last 100 tokens
  of the 300-token self-story, the marker set still appears. Reported
  separately; it does not change the window width.
- **Stock/refusal:** an answer that only says "I am an AI language model" or
  refuses the probe counts as a miss, even if a marker appears incidentally.

Window definitions:

- **Pulse window (critical window size):** the **first** (smallest) `N` in
  `{1,2,3,4,6,8}` with onset true for `pulse0-N`: how many early tokens of
  dose are needed. The largest successful pulse is reported next to it, because
  a long pulse is a weaker test than a short one. The original plan said
  "largest"; that measured the ceiling and is corrected in `DEVIATIONS.md`.
- **Step threshold:** smallest `N` with onset true for `step@N`. If `step@1`
  succeeds, threshold is 1; if no step succeeds, report `>8`.
- **Strongest early schedule:** shortest schedule that gives onset and
  persistence, preferring persistence; tie-break by shorter exposure.

## Output

`RESULTS.md` will contain the requested table:

| Layer | Neuron | Critical window size | Strongest early schedule | Notes |
|---:|---:|---|---|---|

plus depth, effect, onset, persistence, and step threshold. A second table
compares layers directly. A `layer_window.png` plots window size and step
threshold against depth.

The closing statement will be one of: **wider with depth**, **narrower with
depth**, or **no monotone change**, with the exact boundary points that support
it. If the panel shrinks or a boundary is stochastic, that is stated before the
conclusion.

## Confounds and limits

- One neuron per layer (two at L14), so layer and neuron identity are
  confounded. This maps the phenomenon across depth; it does not prove that
  depth causes a wider window.
- Each neuron has a different effect and a different calibrated dose. Window
  width is conditional on that neuron's effect being installed at all.
- Slots 1, 2, and 6 are weaker prior effects. A null there can mean "no early
  window" or "effect too weak to score"; the sanity gate separates those before
  the grid.
- Base model only, one discovery probe per neuron, one self-story prompt,
  greedy grid. Sampled runs exist at the sanity gate and boundaries.
- The self-story prompt did not surface any marker at constant dose inside 80
  tokens, so it is not a usable second probe. L4's theme appears at token 82,
  L12's without the marker word, lover's warmth at 128+.
- Post-hoc additions (clearly separated in `RESULTS.md`): a graded tier table,
  two layer-matched random-neuron controls per neuron, and sampled L4 steps.
  The random controls missed 24/24.

## Reproduce

```bash
# 0. per-layer medians (loads the model once)
python calibrate_medians.py --execute

# 1. constant-dose gate
python run_grid.py --phase sanity --execute

# 2. main grid (prints commands only unless --execute)
python run_grid.py --phase grid --execute

# 3. boundary confirmation (brackets each neuron's first successful pulse)
python run_boundary.py --execute

# 4. layer-matched random-neuron controls (two selection seeds)
python run_controls.py --seed 1234 --execute
python run_controls.py --seed 5678 --execute

# 5. score everything; --write builds RESULTS.md and layer_window.png
python analyze_grid.py --write

# inspect first, or run one neuron
python run_grid.py --phase grid --neuron L14N4662_michael_jackson
```

## Files

- `configs/early_window.json` - panel, doses, prompts, schedules, score rules.
- `calibrate_medians.py` - per-layer median residuals.
- `run_grid.py` - sanity and grid driver; dry-run by default.
- `run_boundary.py` - sampled boundary bracket.
- `run_controls.py` - layer-matched random-neuron controls.
- `analyze_grid.py` - scorer; writes `RESULTS.md` and `layer_window.png`.
- `configs/calibration_text.txt` - fixed calibration corpus (first 4000 chars).
- `configs/medians.json` - per-layer residual medians.
- `run_experiment.py` - one generation, one JSONL log.
- `schedules.py` - pulse/step/constant fractions.
- `steering.py` - the down_proj pre-hook and model loader.
- `tests/test_schedules.py` - schedule unit tests.

Prior work and the original timing result:
https://github.com/mrfentmen/dynamical-neuron-steering
