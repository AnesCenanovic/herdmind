# Cutting the cost of Jev calls

First pass 2026-11-28, closing review 2026-12-05. **Verdict: Jev is cheap enough that cost
does not limit the plan; wall time does.** Take the safe savings below and never trade
validity for cents. No live API call was made for this write-up: token counts come from the
pilot's local cache, prices from the model pages (read 2026-11-28).

## How it turned out

The main experiment, `islands` with Jev for both species over five seeds of 500 steps
(`docs/run-log.md`, 2026-12-18), took 233,610 decisions and about $11.50: $8.51 for seeds
1–4 and $3.03 for seed 0, which an earlier run had already paid for, so the rerun was
answered entirely from the cache. The same runs became the student's training data, so
the teacher was paid once. The two savings that mattered were the ones ranked first below:
spend once, and size the dataset to the training budget.

## Closing review (2026-12-05)

There was little money left to save; the remaining work was protecting what had been
spent. The numbers come from `docs/run-log.md`.

- Patch 1.0.1 retired `pack-hunters`, so the pack-hunters rows below are history.
- **Measured on patch 1.0.2** (micro, both species on Jev, seed 0, 100 steps;
  run-log 2026-12-04): 13,242 decisions, 13,197 requests, 40 cached, $0.4268, 357 s.
  That is **$0.0000322 per decision** (the pilot gave $0.0000302) and **37 decisions
  per second**, 2.6× the pilot's 14.

| # | Lever | Status |
|---|---|---|
| 1 | Spend once | Done: the evaluation runs are also the training data, and reruns replay from the cache |
| 2 | Size the dataset to training | Done: each dataset config sets a target row count (10,000–20,000 rows) |
| 3 | Compact briefing | Not done. It would save about 15 % and changes prompt text every brain sees, so it needs a paid re-pilot |
| 4 | Spend guard plus cost record | Done: `max_cost_usd` caps each run, and `meta.json` records decisions, requests, cached and `cost_usd` |
| 5–11 | Rest | Unchanged: rejected or not offered |

The one lasting risk is the cache itself. `data/cache/jev/` holds the only copy of answers
that cannot be reproduced, because Jev has no seed. Losing it means every rerun is paid
again and replays are no longer exact, so it needs a backup outside the machine.

## Summary

- One decision costs **718 input tokens, $0.0000302**, measured over all 27,765 pilot
  decisions. Every one of the 27,648 cached replies bills exactly $0.042 per million
  input tokens.
- **About 48 % of each request is the briefing** and **about 41 % is a fixed
  per-request overhead** we do not write and cannot shorten. The perceptions are 3 %
  and the options 8 %.
- **Projected spend for the dataset, the experiments and the student comparison: about
  $35–60**, and about $70 if runs have to be repeated. At the pilot's 14 decisions per second, a million decisions
  takes about 20 hours. **Time is the constraint, not money.**
- Ranked levers:
  1. Spend once (frozen worlds, keep the cache, reuse runs).
  2. Size the dataset to what training needs.
  3. A compact briefing (about 15–20 %).
  4. A spend guard (no saving, but it caps the worst case).
- Rejected levers: canonical option order, several animals per request, hybrid worlds
  as a way to save, and query-only-on-change. The last one would save **0 %**,
  because energy changes every step.
- **No prompt caching or repeated-prefix discount is offered for Jev** in anything we
  read or observed. Not confirmed with OpenRouter.

## Cost model

### How it was measured

- Each pilot decision in `runs/pilot-jev-20261128/*-jev-*/decisions.jsonl` was
  rebuilt into the exact request body that `brains/jev.py: payload` sends. That covers
  the briefing, the perceptions, the options in their shuffled order and the
  `instructions` line.
- Each body was hashed the way `JevBrain._key` does. All 27,765 decisions matched a
  reply in `data/cache/jev/`, and `usage.input_tokens` was read from it.
- Tokens were then fitted by least squares as
  `tokens = c0 + a·briefing_chars + b·perception_chars + c·n_options`.
  The fit is tight: RMSE 0.9 tokens, worst miss 3.2 tokens.
- Fitted coefficients:

  | Term | Value |
  |---|---|
  | `c0` | 296 tokens |
  | briefing | 0.263 tokens per character (3.8 characters per token) |
  | perceptions | 0.282 tokens per character |
  | options | 9.9 tokens per option |

- Caveat: the 4 briefings come in only 2 lengths, so the briefing term and `c0` are
  fitted from few distinct points. The split between them is an estimate. The totals
  are measured.
- The one-off script is not committed. It only reads the run folders and the cache.

### Tokens per decision

| Group | Decisions | Briefing | Perceptions | Options | Fixed `c0` | Measured mean |
|---|---|---|---|---|---|---|
| micro, sheep (6 options) | 10,042 | 310 | 24 | 59 | 296 | 689 |
| micro, wolf (5 options) | 5,779 | 309 | 14 | 50 | 296 | 670 |
| pack-hunters, sheep (6) | 11,214 | 386 | 22 | 59 | 296 | 764 |
| pack-hunters, wolf (9) | 730 | 386 | 15 | 89 | 296 | 788 |
| **all, share of tokens** | 27,765 | **48 %** | **3 %** | **8 %** | **41 %** | **718** |

- **`c0` is mostly not ours.** Our own fixed text is the instructions line ("Which
  action do you take this step?", about 8 tokens) and the JSON keys. The rest is
  presumably TypeSafe's wrapping of the request (unconfirmed). It is paid once per
  request, whatever we send.
- **The briefing is the only large part we control.** It is resent unchanged on
  every request: there are 4 distinct briefings in 27,765 requests. pack-hunters'
  extra laws make it 290 characters (about 77 tokens) longer than micro's.
- The pilot mean (718) is above the smoke run's 687 because the smoke run was micro
  only.

### Repetition in the pilot

- **Exact repeats are rare.** There are 27,648 distinct request bodies in 27,765
  decisions, so 0.4 % repeat. The 205 cache hits are those repeats plus requests left
  over from the smoke run.
- **The same briefing and state recur often.** There are 13,689 distinct
  (briefing, state) pairs, so about half of all decisions repeat an earlier state.
  The shuffled option order is what makes their requests differ. See lever 9.
- **An animal's state never repeats from one step to the next.** It was identical
  in 0 of 26,752 consecutive pairs, because `energy:` changes every step. Without
  the energy line, 9.4 % of pairs would be identical.

## Projected spend

Assumptions:

- $0.0000302 per decision, the pilot mean. Larger briefings (drought, new laws) add
  about 0.26 tokens per character.
- Decisions per step with Jev for both species are about 32 in `micro` and 24 in
  `pack-hunters` (pilot, 100 steps). 30 per step is used for `micro`.
- The second, larger world was not yet built. It is assumed to be **about 2× micro's
  population, so 60 per step**.
- Populations over 300 steps are unknown. In the pilot, micro sheep fell to 8 by
  step 100. The counts below could be off by 2× either way.
- Mixed-brain arms are counted at the full-Jev rate, as an upper bound.

| Work | Plan assumed | Decisions | Cost |
|---|---|---|---|
| Experiments | micro + the larger world, 300 steps, 5 seeds, 3 Jev arms (both species on Jev, Jev wolves with rules sheep, the reverse) | ≈ 405k | ≈ $12 |
| One full rerun after a balance or encoding change | same | ≈ 405k | ≈ $12 |
| Teacher dataset | 20 seeds × 2 worlds × 300 steps at ≈ 45 per step, plus held-out drought | ≈ 540k–600k | ≈ $16–18 |
| Student comparison | Jev arm replayed from the experiments' cache (same seeds, patch and profile); new drought runs, 5 seeds × 2 worlds × 300 steps | ≈ 135k new | ≈ $4 |
| **Total** | | **≈ 1.5M** | **≈ $45** (range $35–70) |

- **Wall time:** the pilot ran 14.2 decisions per second at 16 workers. 1.5M
  decisions take about 30 hours of Jev calls. That costs more than the $45. The rate
  limit is unknown, so more workers is an option to test, not a plan.
- **Replay is free.** A rerun with the same seed, patch, profile and code gets the
  same requests, so the cache answers every one at $0 and marks it `cached=True`.

## Savings levers, ranked

Savings are against the projection above. "Validity risk" is the risk to the
research question: does the student keep the teacher's behaviour and calibration.

| # | Lever | Est. saving | Effort | Validity risk | Verdict |
|---|---|---|---|---|---|
| 1 | Spend once: freeze worlds first, keep the cache, replay instead of re-asking | 25–50 % (the avoided reruns; 100 % on any replay) | low (process) | none: cached answers are real answers, flagged | **do now** |
| 2 | Size the dataset to the training budget | 50–80 % of the dataset | low | low if diversity comes from seeds and worlds | **do now** |
| 3 | Compact briefing with the same facts | 15–20 % | low–medium | medium: new prompt, needs a re-pilot | **do before collecting the dataset** |
| 4 | Spend guard plus a cost line in `meta.json` | 0 % (caps the worst case) | low | none | **do now** |
| 5 | Smaller or shorter worlds | ≈ 0 % per decision | low | medium–high | only for coverage reasons |
| 6 | Model choice, 1.13 vs 1.14 | 0 % | — | — | choose on quality |
| 7 | Hybrid worlds (a share of animals on Jev) | up to 1 − share | medium | high | **not a saving lever** |
| 8 | Query only on change | 0 % measured | medium | high | **reject** |
| 9 | Canonical option order for more cache hits | up to ≈ 50 % | trivial | breaks a core rule | **never** |
| 10 | Several animals per request, shared state | ≈ 85 % | medium | breaks the question contract | **never** |
| 11 | Prompt caching or a prefix discount | 0 % today | — | none | not offered |

### 1. Spend once

- The pilot ran on patch 0.1.0, on worlds that were not yet viable (BAL-001), so
  it will be rerun anyway.
- Every change to the briefing, the perception text, the option labels or the
  `instructions` line changes every request. The cache is then useless, and the
  whole run is paid again.
- So: freeze the worlds and the encoding before the experiments. Then run the student
  comparison's Jev arm with the experiments' seeds, so it replays from the cache.
- Never delete `data/cache/jev/`. Back it up: it is gitignored and holds the only
  copy of answers that cannot be reproduced, because Jev has no seed.

### 2. Size the dataset to the training budget

- The LoRA pilot puts one epoch over 10,000 rows at about 1.7 hours on a free T4
  ([lora-pilot.md](lora-pilot.md)). Training will probably use 10⁴–10⁵ rows, not
  millions.
- Building the dataset also dedupes, and about half the pilot's decisions repeat a
  (briefing, state) pair. So the raw decisions needed are roughly 2× the target
  rows, not "everything we can collect".
- Set the target N first, then collect until it is reached, the rare-action check
  passes and the world coverage is enough.
- Get variety from more seeds and both worlds, not from longer runs of one seed.
- Sampling only which decisions are *logged* saves nothing: the cost is paid when an
  animal is asked, and every animal has to be asked for the world to run. Asking only
  some animals is lever 7.

### 3. Compact briefing

- The briefing is 48 % of tokens. The two traits lines per species are long ("move up
  to 1 cell per step in a straight line and see up to 4 cells away, counted along
  rows and columns"). A tighter wording of the **same facts** could plausibly cut
  the briefing by a third. That is about 15–20 % of total cost, an estimate until a
  compact draft is token-counted.
- Rules:
  - Same facts, as facts, with no advice.
  - The change goes into `world/describe.py`, so teacher and student both get it.
  - It must be done **before** the teacher logs are collected, because a briefing
    change mid-dataset splits the data.
- Side benefit: a shorter prompt also makes Decider inference and training faster.
- Risk: wording changes Jev's behaviour (the Jev tutorial notes that rewording shifts
  probabilities). A 5-seed re-pilot on micro must show the same behaviour before it is
  adopted.
- Dropping facts, such as the other species' traits, is not compaction: it changes
  what the animal knows.
- The briefing is prompt text that every brain sees, so changing it is a
  shared-contract change. **Ask first.**

### 4. Spend guard

- Add a per-run budget cap in the Jev profile (`max_cost_usd`, a number in config,
  never in code). The run stops cleanly when the summed `usage.cost` passes it.
- Record `cost_usd`, `requests`, `cached` and `input_tokens` in `meta.json`, and
  $/1k decisions in the sweep summary.
- This saves nothing in the expected case. It caps the unexpected one, such as a sheep
  explosion in a 300-step run, which grows the decision count with no upper limit.
- Low effort: `decide_batch` already sums the cost per step and logs it.

### 5. Smaller or shorter worlds

- Cost scales with animal-steps, not grid size. A smaller world gives fewer decisions
  per run, but the same price per decision.
- It only saves if fewer decisions are needed in total, which is lever 2.
- Short runs over-sample the start of a run: full energy, starting layout. The
  student would then be trained on a different state distribution than the 300-step
  experiments it is judged on.
- Use run length for coverage reasons, not cost.

### 6. Model choice

- `typesafe/jev-1.13` and `typesafe/jev-1.14` are both listed at $0.042 per million
  input tokens and $0 output, on their OpenRouter pages (read 2026-11-28).
- Neither page lists a cache price or a discount.
- Whether 1.14 counts tokens differently for the same text is unknown.
- Price does not decide the version; the pinned-snapshot question in
  [jev-decisions-api.md](jev-decisions-api.md) does.

### 7. Hybrid worlds

- With a share *s* of animals on Jev, cost falls to *s*. But the world is then a
  mixed population: a Jev sheep's neighbours move by rules.
- The research question is about the behaviour of a population on one brain, teacher
  against student. A hybrid world measures neither.
- For the dataset, hybrid states (rules neighbours) are not the states a pure-Jev or
  pure-Decider world produces. That is a distribution shift baked into the training
  data.
- Valid uses:
  - per-species arms (Jev wolves with rules sheep), which the pilot asks for to
    separate the two species' effects;
  - hybrid worlds as their own labelled scenario.
- Neither is a cost saving.

### 8. Query only on change

- **Measured saving: 0 %.** In the pilot, an animal's state never repeated on
  consecutive steps, because the `energy:` line changes every step.
- Ignoring energy would raise matches to 9.4 %. But energy is a perception, so that
  hides information the student is given.
- Bucketing energy is an encoding change, which is a shared contract.
- Even at a real hit rate, a reused decision is not a fresh sample. The animal would
  repeat its old distribution, and with "stay in place" the world would be biased
  toward animals freezing.
- Reject as a cost lever. It may still be a demo-speed option for the local model.

### 9. Canonical option order (never)

- Half the pilot's decisions repeat a (briefing, state) pair. With a fixed option
  order, about half the requests would hit the cache.
- But shuffling is a core rule. Decision models have first-option bias, and a random
  order per query turns that bias into noise that averages out. A fixed order makes
  the bias systematic, so it ends up in the teacher labels, gets distilled into the
  student, and shows up as "behaviour".
- Order sensitivity has not been measured yet (an open check in
  [jev-decisions-api.md](jev-decisions-api.md)), so we cannot claim it is harmless.
- The cache also returns the *same* answer to a repeated request. Within a run that
  makes the repeat a reused draw, not a fresh one.

### 10. Several questions per request (never)

- About 600 of the 718 tokens (briefing plus fixed overhead) would be shared if many
  animals went into one request, so the saving would be about 85 %.
- The pilot and the API research rejected it. A request has one `state`, so each
  animal would see the other animals' perceptions. The student sees one animal, so
  teacher and student would no longer get the same question.
- TypeSafe also says irrelevant detail in the state lowers Jev's accuracy.
- Several questions about the *same* animal do not apply either: we ask one `choice`.

### 11. Prompt caching or a prefix discount

- OpenRouter's prompt-caching guide lists OpenAI, Anthropic, Gemini, DeepSeek, Grok,
  Moonshot, Groq, Alibaba and Z.AI. It does not mention TypeSafe, Jev or the Decisions
  endpoint.
- The Decisions API schema has `usage.input_tokens_details.cached_tokens` ("those the
  provider served from its prompt cache"), so the field exists.
- None of our 27,648 replies contain `input_tokens_details`, and all bill the full
  rate.
- `session_id` is for observability only and "never sent to the provider".
- **There is no discount today.** Whether one is planned is unknown. If it arrives, the briefing is already a fixed prefix, so the
  saving would be automatic.

## Recommendation

**Do first:**

1. **Spend guard and cost line in `meta.json`.** Cheap insurance before 300-step runs.
2. **Freeze worlds and the encoding, then spend once.** Never wipe the cache, and plan
   the student comparison's Jev arm as a replay of the experiments' seeds.
3. **Write down the dataset's target row count** from the training budget, and collect
   to that target.
4. **Optional, before collecting the dataset:** a compact-briefing draft with the same facts,
   token-counted locally and re-piloted on 5 seeds. Adopt it only if behaviour holds.
   Ask first, because it changes prompt text every brain sees.

**Never** (each would break validity):

- Drop or fix the option shuffle to get cache hits.
- Put several animals' perceptions into one request.
- Reuse old decisions in place of fresh samples, or bucket perceptions to make that
  possible.
- Count hybrid or mixed worlds as teacher-only data or teacher-only results.
- Change the briefing in the middle of dataset collection, or give the student a
  different briefing from the teacher.

## Still unanswered

- Does OpenRouter or TypeSafe offer, or plan, prompt caching or a discount for repeated
  prefixes on the Decisions endpoint?
- What is the 296-token fixed overhead? Is it TypeSafe's wrapping of the request, and is
  it the same on 1.14?
- Does 1.14 count tokens differently for the same text?
- The rate limit above 16 workers, which sets the wall time.

## Sources

Read for this write-up:

- [OpenRouter: Prompt caching guide](https://openrouter.ai/docs/guides/features/prompt-caching)
- [OpenRouter API reference: Submit a Decisions request](https://openrouter.ai/docs/api/api-reference/alphadecisions/submit-a-decisions-request)
- [OpenRouter model page: typesafe/jev-1.13](https://openrouter.ai/typesafe/jev-1.13)
- [OpenRouter model page: typesafe/jev-1.14](https://openrouter.ai/models/typesafe/jev-1.14)

In the repo:

- [jev-decisions-api.md](jev-decisions-api.md): API research and the live smoke checks
- [jev-pilot.md](jev-pilot.md): pilot cost, speed and results
- [lora-pilot.md](lora-pilot.md): training time per row
- Local data: `runs/pilot-jev-20261128/` and `data/cache/jev/`
