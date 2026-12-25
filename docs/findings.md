# Findings

What we learned from herdmind, with the numbers, their limits and where each one comes from.

Unless a section says otherwise, the numbers are from the `islands` world on patch 1.0.5:
500 steps, seeds 0–4, the same brain for wolves and sheep, mean ± standard deviation over the
five runs. The Jev runs are in `runs/20261218-eval-islands-final/` and the student's in
`runs/20261219-eval-islands-decider-lora/`. Run folders are not in the repo; the
[run log](run-log.md) lists them all (entries of 2026-12-18 to 2026-12-21).

| | Random | Rules | Jev (teacher) | Decider (student) |
|---|---|---|---|---|
| Kills with another wolf nearby | 0.31 ± 0.06 | 0.40 ± 0.10 | 0.74 ± 0.03 | 0.66 ± 0.05 |
| Wolves at a kill | 1.43 ± 0.08 | 1.63 ± 0.21 | 2.95 ± 0.16 | 2.65 ± 0.13 |
| Extra wolves at a kill (1 = chance) | 2.25 ± 0.61 | 2.42 ± 0.26 | 3.84 ± 0.23 | 3.98 ± 0.67 |
| Sheep clustering (1 = chance) | 1.25 ± 0.08 | 1.58 ± 0.23 | 2.52 ± 0.15 | 2.28 ± 0.20 |
| Wolf clustering (1 = chance) | 3.25 ± 1.21 | 2.30 ± 0.20 | 4.11 ± 0.26 | 4.58 ± 0.85 |
| Distance to the nearest sheep (1 = chance) | 0.93 ± 0.02 | 0.86 ± 0.06 | 0.71 ± 0.05 | 0.76 ± 0.05 |
| Kills per run | 350 ± 169 | 459 ± 141 | 679 ± 207 | 493 ± 200 |
| Steps with both species alive | 500 | 500 | 413 ± 126 | 388 ± 154 |
| Runs where both species died out | 0 of 5 | 0 of 5 | 2 of 5 | 2 of 5 |

[emergence-metrics.md](research/emergence-metrics.md) defines each measure.

## 1. Wolves hunt in packs and sheep cluster under Jev

Under Jev, 74 % of kills have a second wolf nearby, against 31 % with random moves and 40 %
with hand-written rules. Sheep have 2.5 times as many close neighbours as animals placed at
random would.

Random moves already score above chance (2.25 on the third row), partly because children are
born on their parent's cell, wolves start in loose packs and the law makes a kill in company
more likely. So read each brain against `random`, not against 1.

**Limits.** One kind of world, five runs per brain. The laws reward company on both sides: a
wolf kills more often with other wolves near its prey, and a sheep in a herd is harder to
kill. Nothing tells the animals to form packs or herds, but both may partly be a response to
those laws (see finding 6).

## 2. Good hunters can empty the world

Both species died out in 2 of 5 runs under Jev and 2 of 5 under the student, and in none of
the 10 runs under random or rules. Jev's wolves kill about twice as many sheep as random ones.

**Limits.** Five runs per brain are too few to compare extinction rates between Jev and the
student.

## 3. No evidence that the models create population cycles

Wolf and sheep numbers rise and fall under every brain, random included:

| | Random | Rules | Jev | Decider |
|---|---|---|---|---|
| Runs with a measurable cycle | 5 of 5 | 5 of 5 | 3 of 5 | 3 of 5 |
| Cycle period, steps (those runs) | 120 ± 17 | 134 ± 57 | 175 ± 43 | 226 ± 0 |
| Share of the signal in that period | 0.32 ± 0.07 | 0.43 ± 0.10 | 0.55 ± 0.12 | 0.61 ± 0.14 |
| Lotka–Volterra fit (R²) | 0.01 | 0.03 | 0.07 | 0.05 |

A cycle that also appears under random moves comes from the world: grass regrows, animals
breed and starve. The Lotka–Volterra equations, the textbook model of predator–prey cycles,
explain almost none of the growth under any brain.

**Limits.** A period counts only if it fits twice into the 450 steps measured, so cycles
longer than 225 steps cannot be seen. The student's 226 is that upper limit. The four runs
without a measurable cycle are the four that ended in extinction.

## 4. A small local model learns most of Jev's behaviour

The student is Mapika Decider 2B with a LoRA adapter trained on 10,000 of Jev's decisions
from seeds 0–3. On 2,000 decisions from seed 4, which it had not seen, its top choice matches
Jev's in 92 % of cases, up from 23 % before training (sheep 95 %, wolves 88 %).

Used as the brain of a whole world, it stays much closer to Jev than to random or rules in the
main table: 66 % of its kills are in company and its sheep cluster at 2.28.

**Limits.** Four of the five islands it is compared on are islands whose decisions it was
trained on. It was trained once, with one random seed. Source:
[lora-pilot.md](research/lora-pilot.md).

## 5. The student's odds are close to Jev's, and soft labels matter

| 2,000 held-out decisions | Untrained | Student | Student, T = 0.93 | Trained on top picks only | Perfect copy of Jev |
|---|---|---|---|---|---|
| Same top choice as Jev | 0.228 | 0.916 | 0.916 | 0.859 | 1 |
| KL from Jev (0 = identical) | 1.217 | 0.023 | 0.021 | 0.858 | 0 |
| Brier score against Jev's top choice | 0.976 | 0.249 | 0.231 | 0.187 | 0.218 |

- Training on Jev's full odds (soft labels) beats training on its top choice alone (hard
  labels) in both agreement and KL. The hard-label student puts more than 95 % on one move in
  62 % of its decisions, where Jev does so in 0.3 %. Its lower Brier score is no win: it was
  trained on the very label that score uses.
- The student is slightly less sure than Jev. Sharpening its odds with a temperature of 0.93
  removes about 8 % of the remaining KL. No world has been run with that setting yet.

**Limits.** All of this compares the student with Jev. Whether a move turned out well for the
animal is not measured. Expected calibration error is not a useful score here, because Jev's
own top choice is the label. Source: [lora-pilot.md](research/lora-pilot.md).

## 6. Jev uses what it is told about the world

Every question carries a briefing with the world's laws, the animal's traits and its goal. We
asked Jev 300 recorded questions again without it. Its top choice changed in 34 % of wolf and
13 % of sheep decisions; asking the same question twice changes 7 % and 3 %. Without the
briefing, wolves were half as likely to move towards the nearest wolf (0.16 against 0.32),
and the pull between sheep did not change measurably.

So pack-like movement is partly Jev reacting to the stated laws, and sheep clustering is not
explained that way.

**Limits.** Single decisions from one run on patch 1.0.4, not whole runs without a briefing.
Source: [briefing-effect.md](research/briefing-effect.md).

## 7. Our own code had a compass bias, and the teacher's data showed it

In the first dataset, 48 % of Jev's sheep decisions had north as the top choice. Jev was not
the cause. When several grass cells were equally near, our perception code always reported the
first one it scanned, and it scanned from the north. Jev went where it was told the grass was.

Ties are now broken at random. In a test before and after the fix, reported grass directions
went from 53.5 / 24.1 / 13.5 / 8.9 % (north, west, east, south) to 27.0 / 22.5 / 23.2 / 27.3 %.
In the later islands dataset, north is the top choice in 26 % of sheep decisions
([data card](research/data-card-jev-islands-v1.md)).

A distilled student would have learned the bias, so checking the teacher's data is part of
building a dataset. Source: [perception-tiebreak.md](research/perception-tiebreak.md).

## 8. Time is the limit, not money

| | Jev | Decider |
|---|---|---|
| Median time per decision | 0.207 ± 0.002 s, 16 requests in parallel | 0.126 ± 0.001 s, one at a time |
| Cost of a 500-step run | about $2.31 | no API cost |
| Time for a 500-step run | about 12 min | about 1.5 h |
| Runs on | OpenRouter | a 6 GB laptop GPU |

All 233,610 Jev decisions behind the main table cost about $11.54. Because Jev answers
requests in parallel, its runs still finish sooner than the student's. Jev's 12 minutes is an
average run (46,722 decisions) at the speed of seeds 1–4; seed 0 came from the cache. The
student's model file is 2 GB. The student became
usable on Windows only through llama.cpp, which is about 9 times faster there than PyTorch.
Sources: [jev-cost.md](research/jev-cost.md),
[decider-llama-cpp.md](research/decider-llama-cpp.md).

## Not done, and possible next steps

- Run the student with the fitted temperature, and the hard-label student, in a world.
- Test the student on islands it saw nothing of, and on other worlds.
- Give wolves and sheep different brains, to separate the effect of better wolves from that
  of better sheep.
- Longer runs, which the cycle question needs.
- Worlds where only some animals use a model
  ([#71](https://github.com/AnesCenanovic/herdmind/pull/71)), and scenarios such as drought
  ([#49](https://github.com/AnesCenanovic/herdmind/pull/49)).
- A second teacher. The `clef` brain is written but has never been called live.
- Publish the trained adapters. This needs permission from TypeSafe, the maker of Jev.
