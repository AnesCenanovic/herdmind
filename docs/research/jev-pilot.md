# Jev pilot on micro and pack-hunters

Pilot, 2026-11-28. **Verdict: go with Jev as the teacher, with no encoding change.** The
pack-hunting check could not run, because `pack-hunters` wolves starved under every brain.
The project's results are in [findings.md](../findings.md); this page records why we chose Jev.

How to read these runs:

- It ran on patch 0.1.0, where `micro` was not yet viable (balance issue BAL-001).
- It came before the worlds were frozen for model runs, on purpose, to learn whether
  Jev was worth building on.
- The run records say `dirty`, because the sweeps started before the Jev brain was
  committed. The code they ran is the Jev brain as first merged.

## Setup

- Worlds: `configs/micro.yaml` and `configs/pack-hunters.yaml`, 100 steps, seeds 0–4
  (`seed` = `world_seed` = s), no overrides.
- Brains, with the **same brain for both species** in each sweep:
  - `typesafe/jev-1.13` (served snapshot `typesafe/jev-1.13-20260917`, profile
    `default@b368ea47`);
  - `rules-0.2.0/default@31968a5b`;
  - `random-1.0.0`.
- Command: `uv run python scripts/sweep.py configs/<world>.yaml --brains sheep=<b> wolf=<b>
  --label <b> --out runs/pilot-jev-20261128`.
- The run folders are `runs/pilot-jev-20261128/`, which is not in the repo; the sweeps are in
  `docs/run-log.md`.

## Results (mean ± std over 5 seeds)

Head counts come from `world/sweep.py`. "Sheep eaten" counts death events with cause
`eaten`.

### micro

| | Jev | rules | random |
|---|---|---|---|
| sheep eaten | **82.2 ± 7.1** | 14.8 ± 5.8 | 12.4 ± 2.3 |
| sheep starved | **6.2 ± 2.9** | 22.2 ± 4.3 | 27.8 ± 3.1 |
| sheep births | 56.4 ± 11.9 | 47.0 ± 11.8 | 0.4 ± 0.5 |
| sheep min | 6.2 ± 5.2 | 21.0 ± 3.8 | 0.2 ± 0.4 |
| sheep at end | 8.0 ± 7.4 | 50.0 ± 14.2 | 0.2 ± 0.4 |
| wolf births | **13.4 ± 1.5** | 1.4 ± 1.1 | 1.0 ± 1.4 |
| wolf peak | 16.2 ± 1.3 | 9.0 ± 1.0 | 8.2 ± 0.4 |
| wolves at end | 9.0 ± 1.4 | 0.8 ± 0.8 | 0.0 ± 0.0 |
| wolves extinct | **0 / 5** | 2 / 5 | 5 / 5 |

Sheep eaten per seed: Jev 77, 87, 92, 75, 80; rules 19, 14, 5, 18, 18.

### pack-hunters

| | Jev | rules | random |
|---|---|---|---|
| sheep eaten | 4.2 ± 3.3 | 1.8 ± 1.3 | 1.6 ± 1.1 |
| sheep births | **25.4 ± 10.5** | 0.4 ± 0.5 | 0.0 ± 0.0 |
| sheep killed by disease | 38.2 ± 6.0 | 11.8 ± 1.6 | 7.6 ± 2.1 |
| sheep starved | 16.0 ± 2.8 | 35.6 ± 0.9 | 40.8 ± 2.5 |
| sheep at end | 17.0 ± 8.3 | 1.2 ± 0.8 | 0.0 ± 0.0 |
| wolves extinct | 5 / 5 | 5 / 5 | 5 / 5 |

### Cost and speed

| Sweep | Decisions | Cached | Cost | Wall time |
|---|---|---|---|---|
| micro, Jev | 15,821 | 169 | $0.448 | 1129 s |
| pack-hunters, Jev | 11,944 | 36 | $0.383 | 829 s |
| **total** | **27,765** | 205 | **$0.831** | 33 min |

There were no 429s, no 402s and no failed requests at 16 parallel requests. That is
about $0.03 per 1,000 decisions, in line with the smoke run's 687 input tokens per
decision ([jev-decisions-api.md](jev-decisions-api.md)).

## Reading

1. **Jev does far better than the hand-written baseline.**
   - In `micro`, Jev wolves kill about 5× more sheep than rules wolves, breed (13 vs
     1.4 births) and survive every seed.
   - Jev sheep starve a quarter as often as rules sheep.
   - Both species are on Jev at once, so the sheep crash (8 left at step 100) is the
     net effect of better wolves and better sheep. These runs cannot separate the two.
     A mixed run (e.g. `--brains wolf=jev sheep=rules`) can.
2. **BAL-001 is partly a brain problem.** Wolves die out in `micro` under rules (2/5)
   and random (5/5) but never under Jev, with the same world numbers. Tuning `micro`
   until rules wolves survive would hand Jev a much easier world (see the balance log's
   rule: "Tuning the world until one brain looks good biases the three-brain comparison").
3. **No population cycle is visible in 100 steps.** Under Jev the sheep fall to about 8
   and the wolves level off at about 9. Whether that recovers into a cycle or ends in
   sheep extinction needs longer runs (300+ steps) and cycle metrics.
4. **Pack hunting could not be tested.** In `pack-hunters` the wolves starve in 5/5 seeds
   under all three brains, so the world, not the brain, is the limit.
   - Jev wolves made a few more pack kills (21 in total vs 9 for rules and 8 for
     random). That is too few to mean anything.
   - Pack size at each kill is not recorded. It can be derived from the ledger's
     positions.
5. **There are signs of herding in sheep.** Breeding in `pack-hunters` needs a mate
   nearby, and Jev sheep breed (25 births vs 0.4 under rules), so they gather.
   - The same closeness spreads the contagious disease (38 deaths vs 12).
   - That is a lead, not a finding: there was no herd-cohesion metric yet.

## Verdict

- **Go.** Jev is cheap (under $1 for 28k decisions), reliable at 16 parallel requests,
  and returns full distributions. It also behaves differently from both baselines on
  the world we can read. That is what a teacher worth distilling needs.
- **No encoding change.** Perceptions-only state text plus a briefing of laws as facts
  is enough for Jev to hunt, feed and (probably) gather. Nothing suggests it
  misreads the options.
- **No fallback teacher needed.** One was written later and stays future work
  ([jev-decisions-api.md](jev-decisions-api.md#fallback-teacher)).

## What came next

- **Balance.** `pack-hunters` was retired in patch 1.0.1. Pack hunting is now measured in
  every world, under laws where a lone wolf can still kill.
- **Emergence metrics.** Population cycles, pack company at each kill and herd cohesion
  are implemented ([emergence-metrics.md](emergence-metrics.md)), so readings 3–5 are now
  measured. On `islands`, five seeds of 500 steps, Jev's wolves kill in company in
  0.74 ± 0.03 of kills against 0.40 ± 0.10 for rules, and Jev's sheep cluster
  2.52 ± 0.15 times random against 1.58 ± 0.23 (`docs/run-log.md`, 2026-12-18).
- **Repeated calls.** [briefing-effect.md](briefing-effect.md) measured how much Jev's answers
  vary when it is asked the same thing twice.
- **Not done:** mixed-brain runs (Jev wolves with rules sheep and the reverse), and the API
  check for option-order sensitivity.
