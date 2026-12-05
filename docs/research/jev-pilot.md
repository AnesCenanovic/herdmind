# Jev pilot on micro and pack-hunters (backlog item 20)

Status: **pilot, 2026-11-28. Verdict: go with Jev as the teacher, no encoding change. The
pack-hunting check is blocked until `pack-hunters` is balanced.**

This is a pilot, not a result:

- It ran on patch 0.1.0, and `micro` is not balance-viable (BAL-001).
- Item 38 asks for frozen worlds before model runs. These runs came before that, on
  purpose, to learn whether Jev is worth building on.
- The run records say `dirty`, because the sweeps started before the Jev brain was
  committed. The code they ran is what PR #25 commits.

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
- Run folders are in `runs/pilot-jev-20261128/` on @AnesCenanovic's machine, and the
  sweeps are in `docs/run-log.md`. A seed-0 replay was rendered for each Jev sweep.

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

1. **Jev plays the game far better than the hand-written baseline.**
   - In `micro`, Jev wolves kill about 5× more sheep than rules wolves, breed (13 vs
     1.4 births) and survive every seed.
   - Jev sheep starve a quarter as often as rules sheep.
   - Both species are on Jev at once, so the sheep crash (8 left at step 100) is the
     net effect of better wolves and better sheep. These runs cannot separate the two.
     A mixed run (e.g. `--brains wolf=jev sheep=rules`) can.
2. **BAL-001 is partly a brain problem.** Wolves die out in `micro` under rules (2/5)
   and random (5/5) but never under Jev, with the same world numbers. Tuning `micro`
   until rules wolves survive would hand Jev a much easier world. The balance session
   should know this before adopting a wolf fix (see the balance log's rule: "Tuning
   the world until one brain looks good biases the three-brain comparison").
3. **No population cycle is visible in 100 steps.** Under Jev the sheep fall to about 8
   and the wolves level off at about 9. Whether that recovers into a cycle or ends in
   sheep extinction needs longer runs (300+ steps) and the cycle metrics of item 18.
4. **Pack hunting could not be tested.** In `pack-hunters` the wolves starve in 5/5 seeds
   under all three brains, so the world, not the brain, is the limit.
   - Jev wolves made a few more pack kills (21 in total vs 9 for rules and 8 for
     random). That is too few to mean anything.
   - Pack size at each kill is not recorded. It can be derived from the ledger's
     positions, which is item 18's work.
5. **There are signs of herding in sheep.** Breeding in `pack-hunters` needs a mate
   nearby, and Jev sheep breed (25 births vs 0.4 under rules), so they gather.
   - The same closeness spreads the contagious disease (38 deaths vs 12).
   - That is a lead, not a finding: there is no herd-cohesion metric yet (item 18).

## Verdict

- **Go.** Jev is cheap (under $1 for 28k decisions), reliable at 16 parallel requests,
  and returns full distributions. It also behaves differently from both baselines on
  the world we can read. That is what a teacher worth distilling needs.
- **No encoding change.** Perceptions-only state text plus a briefing of laws as facts
  is enough for Jev to hunt, feed and (probably) gather. Nothing suggests it
  misreads the options.
- **No fallback teacher needed** (item 37 can stay a stretch goal).

## Before the real Jev experiments (item 42)

- **Balance:** `pack-hunters` needs its own BAL entry (wolves starve under every
  brain), in a `/balance` session. `micro`'s BAL-001 should be revisited with this
  pilot in mind (reading 2).
- **Emergence metrics (item 18):** population cycles, pack size at kill and herd
  cohesion, so items 3–5 above become measurements.
- **Mixed-brain runs:** Jev wolves with rules sheep and the reverse, to separate the
  two species' effects.
- **API checks still open:** variation between repeated identical calls, and order
  sensitivity ([jev-decisions-api.md](jev-decisions-api.md)). The cache answered
  every repeat here.
