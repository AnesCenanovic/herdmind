# What Jev costs, and what we did about it

**Jev is cheap enough that cost never limited the project; wall time did.** The main
experiment, `islands` with Jev for both species over five seeds of 500 steps, took 233,610
decisions and about $11.54.

First written 2026-11-28 from the pilot's local cache and the prices on OpenRouter's model
pages, with no live call. The measured costs of later runs come from the
[run log](../run-log.md).

## Measured cost

| Runs | Decisions | Paid | Per decision | Decisions per second |
|---|---|---|---|---|
| Pilot, `micro` and `pack-hunters`, 100 steps (2026-11-28) | 27,765 | $0.831 | $0.0000302 | 14 |
| `micro` on patch 1.0.2, seed 0, 100 steps (2026-12-04) | 13,242 | $0.4268 | $0.0000322 | 37 |
| `islands` on patch 1.0.5, seeds 0–4, 500 steps (2026-12-18) | 233,610 | $11.54 | $0.000049 | not compared |

- `islands` costs more per decision because its briefing is longer.
- Of the $11.54, $8.51 paid for seeds 1–4. Seed 0 had already been paid for ($3.03) in an
  earlier run with the same numbers, so its rerun was answered from the cache.
- The same five runs are the student's training data, so the teacher was paid once.
- The estimate made before those runs was $35–70 for all experiments and the dataset.

## Where the tokens go

Jev bills input tokens only, at $0.042 per million. Over the 27,765 pilot decisions, one
decision averaged **718 input tokens**, and every one of the 27,648 cached replies bills
exactly that rate.

| Group | Decisions | Briefing | Perceptions | Options | Fixed | Measured mean |
|---|---|---|---|---|---|---|
| micro, sheep (6 options) | 10,042 | 310 | 24 | 59 | 296 | 689 |
| micro, wolf (5 options) | 5,779 | 309 | 14 | 50 | 296 | 670 |
| pack-hunters, sheep (6) | 11,214 | 386 | 22 | 59 | 296 | 764 |
| pack-hunters, wolf (9) | 730 | 386 | 15 | 89 | 296 | 788 |
| **all, share of tokens** | 27,765 | **48 %** | **3 %** | **8 %** | **41 %** | **718** |

- **The fixed part is mostly not ours.** Our own fixed text is the instructions line ("Which
  action do you take this step?", about 8 tokens) and the JSON keys. The rest is presumably
  TypeSafe's wrapping of the request (unconfirmed).
- **The briefing is the only large part we control.** It is resent unchanged with every
  request.

**Method.** Each pilot decision was rebuilt into the exact request body that
`brains/jev.py: payload` sends and matched by hash to its reply in `data/cache/jev/`, which
holds `usage.input_tokens`. Tokens were then fitted by least squares as
`c0 + a·briefing_chars + b·perception_chars + c·n_options`, giving `c0` = 296 tokens, 0.263
tokens per briefing character, 0.282 per perception character and 9.9 per option (RMSE 0.9
tokens, worst miss 3.2). The four briefings come in only two lengths, so the split between
briefing and `c0` is an estimate; the totals are measured. The script was a one-off and is
not in the repo.

## Repetition in the pilot

- **Exact repeats are rare.** There are 27,648 distinct request bodies in 27,765 decisions.
- **The same briefing and state recur often.** There are 13,689 distinct pairs, so about half
  of all decisions repeat an earlier state. Their requests differ because the options are
  shuffled each time.
- **An animal's state never repeats from one step to the next.** It was identical in 0 of
  26,752 consecutive pairs, because `energy:` changes every step. Without the energy line,
  9.4 % would be identical.

## Ways to save

### What we did

1. **Spend once.** Worlds and encoding were frozen before the main runs, the evaluation runs
   are also the training data, and a rerun with the same seed, patch, profile and code is
   answered from the cache for free. Any change to the briefing, the perception text, the
   option labels or the instructions line changes every request and makes the cache useless.
2. **Size the dataset to the training budget.** Each dataset config sets a target number of
   rows (10,000–20,000), instead of collecting everything.
3. **Cap the spend.** `max_cost_usd` in the Jev profile stops a run, and `meta.json` records
   decisions, requests, cached answers and `cost_usd`. This saves nothing in a normal run. It
   limits the damage of an unusual one, such as a sheep explosion.

The cache in `data/cache/jev/` is the only copy of answers that cannot be reproduced, because
Jev has no seed. It is gitignored and needs a backup outside the machine.

### What we decided against

| Idea | Possible saving | Why not |
|---|---|---|
| A shorter briefing with the same facts | about 15–20 % (estimate) | It changes the prompt every brain sees, so it needs a paid check that behaviour stays the same. [briefing-effect.md](briefing-effect.md) shows how much Jev relies on the briefing |
| Smaller or shorter worlds | about 0 % per decision | Cost follows the number of animals and steps. Short runs also over-sample the start of a run |
| Jev 1.14 instead of 1.13 | 0 % | Same listed price |
| Only some animals on Jev | up to the share left out | The research question compares whole populations on one brain; a mixed world measures neither teacher nor student |
| Ask only when something changed | 0 % measured | Energy changes every step, and a reused answer is not a fresh sample |
| A fixed option order, for more cache hits | up to about 50 % | Decision models favour the first option. Shuffling turns that into noise; a fixed order would teach it to the student |
| Several animals in one request | about 85 % | Each animal would see the others' perceptions, so teacher and student would no longer get the same question |
| Prompt caching or a repeated-prefix discount | 0 % today | OpenRouter's guide does not list Jev, and none of our replies report cached tokens |

## Not known

- Whether OpenRouter or TypeSafe plans a discount for repeated prefixes on this endpoint.
- What the 296 fixed tokens are, and whether Jev 1.14 counts tokens the same way.
- The rate limit above 16 parallel requests, which sets the wall time.

## Sources

- [OpenRouter: Prompt caching guide](https://openrouter.ai/docs/guides/features/prompt-caching)
- [OpenRouter API reference: Submit a Decisions request](https://openrouter.ai/docs/api/api-reference/alphadecisions/submit-a-decisions-request)
- [OpenRouter model page: typesafe/jev-1.13](https://openrouter.ai/typesafe/jev-1.13) and
  [typesafe/jev-1.14](https://openrouter.ai/models/typesafe/jev-1.14) (read 2026-11-28)
- [jev-decisions-api.md](jev-decisions-api.md) and [jev-pilot.md](jev-pilot.md)
- Local data: `runs/pilot-jev-20261128/` and `data/cache/jev/`
