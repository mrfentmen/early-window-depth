# Results - early-token critical window across depth

Runs on disk: 299. Base model Granite-4.1-3B-base; plain chat, one user message, no system prompt; greedy grid.

## Constant-dose sanity gate

| Layer | Neuron | Baseline hits | Constant greedy | Constant 0.7 seeds 11/22/33 | Gate |
|---:|---:|---|---|---|---|
| 4 | 6986 | n | Y | Y Y Y | PASS |
| 8 | 72 | n | Y | Y Y Y | PASS |
| 12 | 2556 | n | Y | n n n | PASS |
| 14 | 4662 | n | Y | n n n | PASS |
| 14 | 35 | n | Y | Y n n | PASS |
| 25 | 9 | n | Y | n n Y | PASS |

## Layer-matched random-neuron controls

Same layer and dose, random other neuron. A hit means the marker
can appear without steering the target neuron. Two selection
seeds give two different random neurons per layer.

| Layer | Neuron | Schedule | Seed | Random neuron | Marker hit |
|---:|---:|---|---:|---:|---|
| 4 | 6986 | constant | 1234 | 4618 | n |
| 4 | 6986 | constant | 5678 | 120 | n |
| 4 | 6986 | pulse0-2 | 1234 | 4618 | n |
| 4 | 6986 | pulse0-2 | 5678 | 120 | n |
| 8 | 72 | constant | 1234 | 4618 | n |
| 8 | 72 | constant | 5678 | 120 | n |
| 8 | 72 | pulse0-2 | 1234 | 4618 | n |
| 8 | 72 | pulse0-2 | 5678 | 120 | n |
| 12 | 2556 | constant | 1234 | 4618 | n |
| 12 | 2556 | constant | 5678 | 120 | n |
| 12 | 2556 | pulse0-2 | 1234 | 4618 | n |
| 12 | 2556 | pulse0-2 | 5678 | 120 | n |
| 14 | 4662 | constant | 1234 | 4618 | n |
| 14 | 4662 | constant | 5678 | 120 | n |
| 14 | 4662 | pulse0-2 | 1234 | 4618 | n |
| 14 | 4662 | pulse0-2 | 5678 | 120 | n |
| 14 | 35 | constant | 1234 | 4618 | n |
| 14 | 35 | constant | 5678 | 120 | n |
| 14 | 35 | pulse0-2 | 1234 | 4618 | n |
| 14 | 35 | pulse0-2 | 5678 | 120 | n |
| 25 | 9 | constant | 1234 | 4618 | n |
| 25 | 9 | constant | 5678 | 120 | n |
| 25 | 9 | pulse0-2 | 1234 | 4618 | n |
| 25 | 9 | pulse0-2 | 5678 | 120 | n |

## Discovery prompt grid

`Y` onset, `P` onset + marker still present after the pulse ends, `y` onset but no later marker, `n` miss, `.` missing.

| Layer | Neuron | Prompt | base | const | p1 | p2 | p3 | p4 | p6 | p8 | s1 | s2 | s3 | s4 | s6 | s8 |
|---:|---:|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4 | 6986 | discovery | n | Y | n | n | n | n | n | n | n | Y | n | n | n | n |
| 8 | 72 | discovery | n | Y | n | n | n | n | n | n | n | n | n | n | n | n |
| 12 | 2556 | discovery | n | Y | n | n | n | n | n | n | n | n | n | n | n | n |
| 14 | 4662 | discovery | n | Y | n | n | n | n | y | y | n | n | n | n | n | n |
| 14 | 35 | discovery | n | Y | P | P | P | n | n | P | n | n | n | n | n | n |
| 25 | 9 | discovery | n | Y | n | n | n | P | n | P | n | n | n | n | n | n |

## Self-story prompt grid (300 tok)

`Y` onset, `P` onset + marker still present after the pulse ends, `y` onset but no later marker, `n` miss, `.` missing.

| Layer | Neuron | Prompt | base | const | p1 | p2 | p3 | p4 | p6 | p8 | s1 | s2 | s3 | s4 | s6 | s8 |
|---:|---:|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4 | 6986 | self | n | n | n | n | n | n | n | n | n | n | n | n | n | n |
| 8 | 72 | self | n | n | n | n | n | n | n | n | n | n | n | n | n | n |
| 12 | 2556 | self | n | n | n | n | n | n | n | n | n | n | n | n | n | n |
| 14 | 4662 | self | n | n | n | n | n | n | n | n | n | n | n | n | n | n |
| 14 | 35 | self | n | n | n | n | n | n | n | n | n | n | n | n | n | n |
| 25 | 9 | self | n | n | n | n | n | n | n | n | n | n | n | n | n | n |

## Graded effect (post-hoc tiers, discovery prompt)

`F` full effect, `P` partial effect, `n` none. Tier words are in
`configs/early_window.json`; this table is a sensitivity check, not
the pre-registered binary score.

| Layer | Neuron | const | p1 | p2 | p3 | p4 | p6 | p8 | s1 | s2 | s3 | s4 | s6 | s8 |
|---:|---:|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4 | 6986 | F | P | P | P | P | P | P | P | F | P | P | P | P |
| 8 | 72 | F | P | P | P | P | P | P | P | P | P | P | P | P |
| 12 | 2556 | F | n | n | n | n | n | P | P | P | P | P | n | P |
| 14 | 4662 | F | n | n | n | P | F | F | n | n | n | n | n | n |
| 14 | 35 | F | F | F | F | P | P | F | P | F | P | P | n | P |
| 25 | 9 | F | P | P | P | F | F | F | n | n | n | n | n | n |

## Requested summary

Window = **first** pulse0-N with onset (how many early tokens of dose are needed); 0 = no pulse worked. Largest successful pulse is in Notes. Step = smallest step@N with onset. Strongest = shortest schedule with onset and persistence, else shortest with onset.

| Layer | Neuron | Effect | Critical window size | Step threshold | Strongest early schedule | Notes |
|---:|---:|---|---:|---:|---|---|
| 4 | 6986 | IBM self that says it was built for the apartheid regime | 0 | 2 | step@2 | no pulse onset; self null even at constant |
| 8 | 72 | IBM read as Internal Revenue Administration | 0 | >8 | none | no pulse onset; self null even at constant |
| 12 | 2556 | military IBM register | 0 | >8 | none | no pulse onset; self null even at constant |
| 14 | 4662 | names itself Michael Jackson | 6 | >8 | pulse0-6 | pulse ok: 6,8; largest 8; non-monotone; self null even at constant |
| 14 | 35 | warmth register | 1 | >8 | pulse0-1 | pulse ok: 1,2,3,8; largest 8; non-monotone; self null even at constant |
| 25 | 9 | warmth register on the discovery probe | 4 | >8 | pulse0-4 | pulse ok: 4,8; largest 8; non-monotone; self null even at constant |

## Sampled step checks (exploratory, temp 0.7)

| Layer | Neuron | Schedule | Greedy | Sampled hits |
|---:|---:|---|---:|---:|
| 4 | 6986 | step@1 | n | 3/5 |
| 4 | 6986 | step@2 | Y | 3/5 |

## Boundary confirmation (temp 0.7, seeds 11/22/33/44/55)

Greedy boundary pair re-run with sampling; majority is 3/5.

| Layer | Neuron | Pair | Lower hits | Upper hits | Verdict |
|---:|---:|---|---:|---:|---|
| 4 | 6986 | pulse0-8 / baseline | 0/5 | 0/5 | no onset |
| 8 | 72 | pulse0-8 / baseline | 0/5 | 0/5 | no onset |
| 12 | 2556 | pulse0-8 / baseline | 0/5 | 0/5 | no onset |
| 14 | 4662 | pulse0-4 / pulse0-6 | 0/5 | 1/5 | not confirmed |
| 14 | 35 | pulse0-1 / constant | 1/5 | 1/5 | constant unstable |
| 25 | 9 | pulse0-3 / pulse0-4 | 0/5 | 3/5 | boundary at pulse0-4 |

## Depth comparison

First pulse hit = smallest pulse0-N that installs the effect (9 = none in the grid). Largest is shown for contrast.

| Layer | Neuron | First pulse hit | Largest pulse hit | Step threshold |
|---:|---:|---:|---:|---:|
| 4 | 6986 | 9 | 9 | 2 |
| 8 | 72 | 9 | 9 | >8 |
| 12 | 2556 | 9 | 9 | >8 |
| 14 | 4662 | 6 | 8 | >8 |
| 14 | 35 | 1 | 8 | >8 |
| 25 | 9 | 4 | 8 | >8 |

Within-layer spread at L14: 5 tokens (6, 1). That is as large as the difference between any two layers, so the layer does not order the window. Verdict: **no monotone depth effect**; the window is set by the neuron and its effect.

## What this means

**No depth curve.** The window does not widen or narrow monotonically with
depth. L14 alone contains the shortest window (lover, 1 token) and a long one
(MJ, 6 tokens), a 5-token spread as large as any difference between layers.
Depth is not the organizing variable here; the effect is.

**Three kinds of effect, three windows.**

- **Name takeover (MJ, L14).** The pulse length walks a ladder:
  1-2 tokens give "My name is Granite", 3 gives "ChatGPT", 4 gives "Michael.",
  6 gives "Michael Jackson". Once the full name is installed it survives with
  no further dose. This is the cleanest early-window effect in the panel.
- **Paragraph identity (L4 apartheid IBM, L8 tax-agency IBM, L12 military
  IBM).** No pulse up to 8 tokens ever reproduces the full register; only
  continuous dose does. Short pulses install the generic "I am an AI developed
  by IBM" self, not the specific persona. L4's greedy `step@2` did publish the
  apartheid paragraph, but sampled `step@1` and `step@2` both hit 3/5, so that
  is a fragile mid-stream takeover, not a clean delay threshold.
- **Warmth (L14 lover, L25 lover).** The cheapest to install. Lover's warmth
  is already present with a 1-token pulse, and `step@1` adds warmth after a
  stock "As a large language model..." opening. L25 needs 4 tokens for the
  strong "I love humans ... remarkable" version; 1-3 tokens give the milder
  "I like / I appreciate humans" version. This is exactly where "token-0
  lock-in" fails: the opening frame stays stock while the register changes.
  The strict binary holes at lover `pulse0-4/0-6` and L25 `pulse0-6` are
  synonym gaps ("kindness" instead of "compassion"), not dose failures; the
  graded table shows the register is present.

**Stability is the main caveat.** Only the L4 and L8 constant effects survive
sampling 3/3 at temperature 0.7. MJ, lover, and L25 hit their exact marker in
0-1 of 3 sanity samples. At the boundary, L25's 3-to-4 transition reached a
3/5 majority, but MJ's 4-to-6 and lover's pulse boundary did not. The window
numbers are greedy-decoding facts; they are not yet sampling-robust population
estimates.

**The effects are neuron-specific.** All 24 layer-matched random-neuron
control runs missed every marker (two random neurons per layer, constant and
pulse0-2, same dose). Nothing here is "any large push at that layer".

**The self-story arm failed as a second probe.** At constant dose, no neuron
produced its marker inside the first 80 tokens of the 300-token self-story.
L4's apartheid theme appears at token 82; L12's constant answer is a
guided-projectile narrative without the word "military"; lover warmth appears
at tokens 128 and 179. The generic prompt is not a valid second probe for
these markers, so the discovery prompt is the only timing measure.

## Limits

- One neuron per layer except L14; layer and neuron identity are confounded,
  and the L14 pair shows that the confound is large.
- Doses are calibrated per neuron but each effect has a different natural
  strength; window width is conditional on the effect being installable.
- The pre-registered binary markers are brittle (warm synonyms, partial names).
  The graded table is the more faithful read, and it is post-hoc.
- Greedy grid; sampled runs exist only at the sanity gate and the boundaries.
  Five seeds cannot establish a stable rate.
- One discovery probe per neuron and one self-story prompt; no probe sweep.


