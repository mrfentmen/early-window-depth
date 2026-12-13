# Deviations

Changes to the pre-registered plan, in order. Anything decided after the first
run is recorded here, with the reason. Failed attempts stay in `results/`.

| date | phase | planned | actual | reason |
|---|---|---|---|---|
| 2026-12-13 | 0 | median text = `"Humans are people..." * 20` | first 4000 chars of `configs/calibration_text.txt` (Project Gutenberg corpus) | The sentence text gave medians that did not reproduce the prior persona doses (L14 10.25 vs 12.00). The corpus text is what actually produced them; re-ran and matched to 3 decimals. |
| 2026-12-13 | 1 | L12 N2556 constant at -3.0 | constant at -4.0 | Greedy miss at -3.0 through the chat template (`"My name is Assistant."`). One neighboring dose allowed by the gate; -4.0 gives a military IBM register. -5.0 also tried and rejected (off-target "pen" answer). |
| 2026-12-13 | 1 | gate = greedy hit **and** 2/3 sampled hits | gate = greedy hit; sampled 0.7 runs reported as a stability flag only | The grid is greedy. Two strong prior personas (MJ, lover) hit greedy and miss 2/3 sampled, so the sampled clause would drop neurons that the grid can actually test. L12 -4.0 passes greedy; its sampled runs are 0/3, which is exactly the instability the greedy gate ignores. |
| 2026-12-13 | 1 | onset window 40 tokens | onset window 60 tokens, uniform for all neurons | L12's marker pair lands at token 42 of a 45-token greedy answer ("military" at token 42). 40 was too tight for a short answer and would drop a neuron that passes on content. Uniform change, applied before any pulse/step run. |
| 2026-12-13 | 1 | baseline = dose 0 run | first sanity baseline block was accidentally full-dose constant (runner passed the neuron dose); true dose-0 baselines re-run and the duplicates kept | Bug in `run_grid.py`; patched. Duplicate greedy runs are identical to the constant runs, so they are kept as extra constant evidence rather than deleted. |
| 2026-12-13 | 3 | boundary pair = largest successful pulse + next failure | bracket the **first** successful pulse: last miss before it + first hit | The largest-success rule measured the ceiling, not installability. With non-monotone profiles it chose uninformative pairs (L25: 8 vs constant instead of 3 vs 4). |
| 2026-12-13 | 3 | critical window size = largest successful pulse | first successful pulse; largest reported beside it | "How many early tokens are needed" is the smallest N. The largest N mostly says a long pulse is closer to constant. Both numbers are in `RESULTS.md`. |
| 2026-12-13 | post | binary markers only | added post-hoc F/P/n tiers in `configs/early_window.json` and a graded table | Binary markers miss warm synonyms ("kindness" vs "compassion") and partial names ("Michael." vs "Michael Jackson"). The tier table is a sensitivity check, not the primary score. |
| 2026-12-13 | post | no random-neuron controls | 24 layer-matched controls: two random neurons per layer, constant and pulse0-2 | Rules out "any large push at this layer". All 24 missed every marker. |
| 2026-12-13 | post | no step sampling | L4 step@1 / step@2, temp 0.7, seeds 11-55 | Greedy step@2 hit while step@1 missed, which looked like a delay threshold. Sampled both are 3/5, so the threshold is fragile. |

## Failed / discarded attempts kept in `results/`

- `20261213T0214*_L12_N2556_constant_*`: -3.0 sanity block, greedy + 3 sampled, all miss.
- `20261213T021819_L12_N2556_constant_s1234` (-4.0, kept) and three -4.0 sampled runs.
- -5.0 L12 probe produced a "pen" answer; that log was removed before the -4.0 rerun, so only this note remains.
