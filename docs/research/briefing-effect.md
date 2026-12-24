# Does the briefing change what Jev decides?

2026-12-16. **Yes, clearly, and more for wolves than for sheep. Keep it.** Without the
briefing, Jev's top choice changes in 34 % of wolf decisions and 13 % of sheep decisions;
asking the same question twice changes it in 7 % and 3 %. Without it, wolves head for
visible sheep and for other wolves less, and sheep head for grass less and flee more.

This measures single decisions. It does not show whether animals live longer with the
briefing; that would need whole runs without it.

## Method

- **Situations:** 150 sheep and 150 wolf decisions, drawn at random (seed 0) from the distinct
  perception texts after step 1 of `runs/20261216-try-islands-jev/islands_jev_500st_s0`
  (world `islands`, patch 1.0.4, Jev both species, seed 0; briefing with the two direction
  facts added at commit 59c2903).
- **Asked twice more, past the cache:** once unchanged ("repeat"), once with the `briefing` key
  removed from the request ("without"). Perceptions, question line and option order stay the
  same. Removing the briefing removes the laws, the traits and the goal together.
- **Noise:** the repeat against the original answer from the run. The briefing's effect is
  "without" against "repeat", and counts only where it is well above the noise.
- Model `typesafe/jev-1.13-20260917` for all 600 requests, $0.0204 in total.
- Agreement and KL come from `eval/metrics.py`; the reference is the first of each pair.
  "Probability moved" is half the summed absolute difference (total variation).

## Result

| species | compared | same top choice | KL | probability moved (mean) |
|---|---|---|---|---|
| sheep | original vs repeat (noise) | 97.3 % | 0.007 | 0.038 |
| sheep | repeat vs without | 86.7 % | 0.102 | 0.165 |
| wolf | original vs repeat (noise) | 93.3 % | 0.007 | 0.039 |
| wolf | repeat vs without | 66.0 % | 0.218 | 0.251 |

Jev is also less sure without it: the mean top probability falls from 0.66 to 0.58 for sheep
and from 0.61 to 0.47 for wolves.

Mean probability Jev gives to a kind of action, over the situations where it is offered.
The range is a 95 % bootstrap interval over situations.

| species | action | n | with | without | difference |
|---|---|---|---|---|---|
| wolf | move towards the nearest sheep | 92 | 0.69 | 0.47 | -0.22 [-0.26, -0.19] |
| wolf | move towards the nearest wolf | 89 | 0.32 | 0.16 | -0.17 [-0.20, -0.13] |
| wolf | stay in place | 150 | 0.22 | 0.30 | +0.08 [+0.07, +0.09] |
| sheep | move towards the nearest grass | 139 | 0.66 | 0.56 | -0.10 [-0.13, -0.08] |
| sheep | move away from a wolf within 3 cells | 65 | 0.29 | 0.35 | +0.06 [+0.03, +0.09] |
| sheep | move towards a wolf within 3 cells | 74 | 0.16 | 0.11 | -0.05 [-0.08, -0.02] |
| sheep | stay in place | 150 | 0.14 | 0.15 | +0.02 [+0.01, +0.03] |
| sheep | move towards the nearest sheep | 90 | 0.25 | 0.25 | -0.01 [-0.03, +0.02] |

## What it means

- The briefing stays. Jev uses it, so its behaviour is partly a response to this world's
  laws and goal.
- The pull of wolves towards other wolves halves without it, so pack-like movement is partly
  Jev reacting to the stated laws. The pull of sheep towards other sheep does not change
  measurably, so the briefing does not explain that one.
- The briefing is the larger part of the cost: 1176 input tokens per request with it, 442
  without (62 % less). Shortening it would save money, but every fact removed may change
  decisions; a shorter version needs this same test.
- Teacher and student must read the same briefing.

## Limits

- One run, one world, one model version. The run ended with both species extinct, so the
  situations include its crowded and its empty phases.
- Situations from one run are related, so the true intervals are somewhat wider.
- "Towards the nearest wolf" and "towards the nearest sheep" can be the same move, so the two
  rows are not independent.
- It does not say which sentence matters: laws, traits and goal were removed together.
