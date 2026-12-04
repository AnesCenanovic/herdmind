> **Frozen archive (2026-12-04, patch 1.0.1).** Superseded by the queue `docs/balance/queue.yaml`,
> where BAL-001..BAL-007 now live with their final status. Read an entry here when a queue issue
> points at it; never add to or edit this file.

# Balance log

Every balance problem we hit while tuning wolves vs sheep, and what we did about it.
It exists so the write-up can explain *why* each world's numbers are what they are,
and so nobody re-tries a fix that already failed.

Owned by the `/balance` session (`.claude/skills/balance/SKILL.md`); everyday sessions do not edit it.
Adopted changes ship as a patch: `configs/balance/patch.yaml` names the current one,
`docs/patch-notes.md` is the history, and `docs/run-log.md` lists the runs behind the evidence.

**Rules**

- One entry per problem, newest at the bottom. Never delete an entry; mark it `wontfix` or `superseded by BAL-NNN`.
- Evidence comes from run folders (`runs/<name>-seed<N>-<timestamp>`); name the run and the brain version.
  Watch the run with `uv run python scripts/render_run.py runs/<run>` (writes `replay.html`).
- A single seed is a lead, not a finding. Say how many seeds an observation rests on.
  Sweeps: `uv run python scripts/sweep.py <world> --variant <fix.yaml> --label <name>` (5 seeds by default).
- Name the patch version the evidence ran on (from the run's `meta.json`), and note any overrides.
- Tune the world (traits, laws), not the brain, unless the entry says why the brain is at fault.
  Tuning the world until one brain looks good biases the three-brain comparison.

**Template**

```
## BAL-NNN — <one-line symptom>
- Date / author:
- World + brain: <config>, patch <version>, <brain@version/profile@hash>, seeds <...>
- Symptom: what happens, with numbers
- Evidence: run folders, steps to look at in the replay
- Hypothesis: why
- Change tried: config diff
- Result: numbers after, how many seeds
- Status: open | fixed in patch <version> | wontfix | superseded by BAL-NNN
```

---

## BAL-001 — Wolves die out slowly in `micro`

- Date: 2026-11-28
- World + brain: `configs/micro.yaml`, `rules-0.2.0` for both species, seed 0 / world_seed 0 (1 seed)
- Symptom: wolves 8 → 4 by step 20 → 2 at step 100. Only 1 wolf birth in 100 steps; 7 wolves starved.
  Sheep 40 → 21 (step 50) → 46: they recover once wolves are scarce, so no cycle forms.
- Evidence: `runs/micro-seed0-20261128T161441380916Z` — 19 sheep eaten over 100 steps by 3–8 wolves.
  One wolf reached 40 energy at step 10 and still did not breed.
- Hypothesis: the wolf economy is too tight. A kill gives +15 and a wolf burns 1/step, so it needs a kill
  every ≤15 steps just to hold even; breeding needs 40 energy (2× start) *and* a 5 % roll per step.
  Observed: ~19 kills / ~4 wolves / 100 steps ≈ one kill per 21 wolf-steps, below break-even.
- Change tried (2026-11-28, seeds 0–4, both `seed` and `world_seed` = s, `rules-0.2.0`):
  wolf `energy_gain` 15 → 20, `breed_threshold` 40 → 30, `breed_chance` 0.05 → 0.1 ("wolf-fix"),
  alone and together with the BAL-002 sheep fix ("both"), and "both" over 300 steps.
  Runs in `runs/balance-20261128/`, replay of seed 0 in each `micro-*-seed0-*/replay.html`.
- Result (mean ± std over 5 seeds):

  | variant | steps | wolf births | wolf peak | wolves at end | wolves extinct | sheep min | sheep at end |
  |---|---|---|---|---|---|---|---|
  | baseline | 100 | 1.4 ± 1.1 | 9.0 ± 1.0 | 0.8 ± 0.8 | 2 / 5 | 21.0 ± 3.8 | 50.0 ± 14.2 |
  | wolf-fix | 100 | 7.0 ± 2.6 | 11.6 ± 1.1 | 1.0 ± 1.2 | 2 / 5 | 13.6 ± 4.7 | 30.6 ± 8.6 |
  | both | 100 | 11.6 ± 2.9 | 12.2 ± 1.3 | 1.6 ± 1.1 | 1 / 5 | 15.6 ± 4.0 | 22.4 ± 11.1 |
  | both | 300 | 13.0 ± 2.3 | 12.2 ± 1.3 | 1.0 ± 2.2 | 4 / 5 (steps 85–128) | 15.6 ± 4.0 | 121.6 ± 16.8 |

  The fix makes wolves breed (7–12 births vs 1.4), but they boom, eat sheep down to ~15, then starve
  (14–18 wolves starved vs 8.6). It delays extinction rather than preventing it: over 300 steps 4/5 seeds
  lose all wolves, and the one survivor (seed 3) hangs on with 1–2 wolves for 200 steps. With wolves gone,
  sheep overshoot to ~120–140 and then starve en masse (~144 sheep starved per run): no cycle in any seed.
- New hypothesis: the economy was not the main problem; **catching** is. Wolves and sheep both move 1 cell,
  and the rules brain makes sheep flee any wolf within 3 cells, so a wolf rarely closes the gap once sheep
  are sparse. The fix only adds wolves, which strip the easy prey faster. Also 8–13 wolves is a tiny
  population, so a bad run of luck wipes it out (demographic noise).
- Next to try: wolf `speed` 1 → 2 (as in `pack-hunters`), or `vision` 4 → 6; separately, a larger grid
  or more starting wolves to reduce demographic noise. Do not keep raising wolf energy: it deepens the boom.
- Status: open — the wolf-fix alone is not adopted
- Update 2026-11-29 (patch 0.2.0 draft): new law parameter `laws.kill_radius` (default 0 = same cell, bit-identical)
  lets a wolf kill a sheep up to N cells away (diagonals included). Tested at 1 on the 0.2.0 candidate `p020` and on `herd`
  (BAL-006, BAL-004) in `runs/20261129-balance-patch-0-2-0/`. Runs: patch 0.1.1 + variant overrides (gitignored `configs/local/variants/<name>.yaml`), `rules-0.4.0/default@31968a5b` and `random-1.0.0/default@44136fa3` (both species), seeds 0–4 (`seed` = `world_seed`), 300 steps, dirty False; run log 2026-11-29.

  | variant | brain | sheep extinct | sheep end | sheep min | sheep eaten | wolves extinct | wolves end |
  |---|---|---|---|---|---|---|---|
  | p020 | rules | 0/5 | 77.2 ± 16.7 | 49.0 ± 8.6 | 437.6 ± 56.1 | 0/5 | 24.6 ± 2.7 |
  | p020-reach1 | rules | **5/5** (by step 81 ± 21) | 0.0 ± 0.0 | 0.0 ± 0.0 | 122.6 ± 11.1 | 5/5 | 0.0 ± 0.0 |
  | herd | rules | 0/5 | 99.8 ± 16.5 | 58.8 ± 1.3 | 226.2 ± 102.1 | 0/5 | 14.0 ± 9.3 |
  | herd-reach1 | rules | **5/5** (by step 127 ± 92) | 0.0 ± 0.0 | 0.0 ± 0.0 | 188.8 ± 103.6 | 4/5 | 0.8 ± 1.8 |
  | p020 | random | 0/5 | 78.2 ± 10.5 | 54.8 ± 5.0 | 392.8 ± 38.9 | 0/5 | 24.0 ± 3.5 |
  | p020-reach1 | random | 0/5 | 47.4 ± 48.2 | 7.0 ± 3.0 | 261.2 ± 86.5 | 1/5 | 13.4 ± 12.7 |
  | herd | random | 0/5 | 96.0 ± 26.5 | 56.6 ± 1.3 | 253.0 ± 77.0 | 0/5 | 15.0 ± 8.0 |
  | herd-reach1 | random | 1/5 | 44.8 ± 29.9 | 3.8 ± 4.0 | 262.8 ± 46.8 | 1/5 | 11.4 ± 7.5 |

  Reach 1 makes the kill zone 9 cells instead of 1. Under rules the wolves eat every sheep in every seed, with or
  without the herd/pack law; under random the sheep fall to single digits. With eat-on-arrival the catching problem
  is gone anyway: same-cell wolves eat ~400 sheep per 300 steps in `p020` and never die out (sheep walk onto wolves,
  and wolves catch sheep that head for grass). In pack worlds (`runs/20261129-balance-pack-0-2-0/`) reach 1 quadruples kills (pack-hunters rules
  3.4 ± 2.5 → 13.2 ± 3.6) and wolves last longer (coexistence 24 → 36 steps) but still die out 5/5 (BAL-003).
  Proposal: adopt reach in no world; keep `kill_radius` as a law parameter for BAL-003 work. The original BAL-001 symptom
  (wolves die out in micro) is fixed by BAL-006's numbers, not by reach.
- Status: fixed in patch 1.0.0 (micro wolves survive through BAL-006's numbers); kill reach dropped, `kill_radius` stays a default-0 parameter that no world uses

## BAL-002 — Sheep starve while grass is abundant in `micro`

- Date: 2026-11-28
- World + brain: same run as BAL-001 (1 seed)
- Symptom: 23 sheep starved, more than were eaten (19), while grass cover rose from 183 to ~350 of
  400 cells by step 10 and stayed there.
- Evidence: same run folder. Starvation steps: 7 sheep at exactly step 10 (start energy 10 ÷ metabolism 1,
  so they never ate once), 13 of 23 by step 23. Scrub the replay over steps 0–10 to see where they walk.
- Hypothesis: start energy 10 with metabolism 1 gives a sheep 10 steps to find grass, and only half the
  board starts grassed. Possibly also the rules brain not steering to grass hard enough (check
  `brains/rules.py` weights before changing the world).
- Change tried (2026-11-28, seeds 0–4, same sweep as BAL-001): sheep `start_energy` 10 → 15,
  `grass_fraction` 0.5 → 0.7 ("sheep-fix").
- Result: sheep starved by step 10 went from 4.2 ± 2.3 to **0.0 ± 0.0** (all 5 seeds), and sheep min rose
  from 21.0 ± 3.8 to 28.0 ± 7.6. Total sheep starvation over 100 steps did not drop (22.2 ± 4.3 →
  23.4 ± 8.9): later deaths remain.
- Brain note: `rules-0.2.0` gives "eat" weight 8 vs 2 for each other option, so a sheep standing on
  grass eats less than half the time with ~6 options. That likely drives the later starvation. It is a
  property of the baseline brain, not the world, so it is recorded here and not tuned away.
- Status: fixed for the start-of-run starvation; adoption into `micro.yaml` pending a decision
  (it changes the baseline world). Later starvation is tracked under BAL-001 (the overshoot after wolves die).
- Update 2026-11-29 (patch 0.2.0 draft, `runs/20261129-balance-patch-0-2-0/`; Runs: patch 0.1.1 + variant overrides (gitignored `configs/local/variants/<name>.yaml`), `rules-0.4.0/default@31968a5b` and `random-1.0.0/default@44136fa3` (both species), seeds 0–4 (`seed` = `world_seed`), 300 steps, dirty False; run log 2026-11-29.): re-checked on the 0.2.0 candidate `p020`
  (eat on arrival, 3 bites). Sheep starved by step 10, mean ± std over 5 seeds:

  | variant | rules | random |
  |---|---|---|
  | current micro (start 10, grass 0.5) | 5.2 ± 1.8 | 10.0 ± 1.6 |
  | p020-se10 (start 10, grass 0.5) | 0.2 ± 0.4 | 0.0 ± 0.0 |
  | p020 (start 15, grass 0.5) | 0.0 ± 0.0 | 0.0 ± 0.0 |
  | p020-gf07 (start 15, grass 0.7) | 0.0 ± 0.0 | 0.0 ± 0.0 |

  Eat on arrival removes the start-of-run starvation by itself. `start_energy` 15 is harmless (no viability change:
  wolves 0/5 extinct either way, sheep end 77.2 ± 16.7 vs 64.6 ± 25.2 under rules). `grass_fraction` 0.7 changes
  nothing measurable (3 bites per cell is already a large start stock). Proposal: keep `start_energy` 15 (the user's yes,
  and every 0.2.0 candidate was tested with it), drop `grass_fraction` 0.7.
- Status: fixed in patch 1.0.0 (`start_energy` 10 → 15); `grass_fraction` 0.7 superseded by BAL-006

## BAL-003 — Wolves starve in `pack-hunters` under every brain

- Date / author: 2026-11-28, balance session (worktree subagent)
- World + brain: `configs/pack-hunters.yaml` and new `configs/pack-share.yaml`, patch 0.1.1, overrides none,
  `rules-0.2.0/default@31968a5b` and `random-1.0.0/default@44136fa3` (both species), seeds 0–4 (`seed` = `world_seed`)
- Symptom: wolves extinct in 5/5 seeds under jev, rules and random alike (Jev pilot, run log 2026-11-28).
  Re-run on 0.1.1: wolves 10 → 0, all 10 starved, 0 births, under both rules and random; 1.6–1.8 sheep
  eaten per run. Every wolf is dead by step 10–24 (median ≈ 11).
- Evidence: `runs/balance-20261128-pack-grazing/` (run log 2026-11-28, pack-hunters-{rules,random}-{100,300}).
  Replay `pack-share-rules-100-seed0-*/replay.html`: watch steps 0–15, the wolves spread out and burn down.
- Hypothesis 1 (tested): under `pack`, a kill needs 2 wolves within 1 cell but only the wolf on the cell
  gets `energy_gain`, so helpers never profit. Change tried: new predation law `pack_share` (energy_gain split
  evenly over every wolf within `pack_radius` of the sheep, killer takes the remainder, total conserved),
  in the new world `pack-share` (same numbers as pack-hunters, plus `grazing: random_order`, BAL-005).
- Result (mean ± std, 5 seeds; 300 steps is identical to 100 for wolves, they are gone by step 24):

  | world | brain | steps | wolves end | wolf extinct | wolf births | sheep eaten (= shared kills) | sheep end | sheep starved | sheep disease |
  |---|---|---|---|---|---|---|---|---|---|
  | pack-hunters | rules | 100 | 0.0 ± 0.0 | 5/5 | 0.0 ± 0.0 | 1.8 ± 1.3 | 1.2 ± 0.8 | 35.6 ± 0.9 | 11.8 ± 1.6 |
  | pack-share | rules | 100 | 0.0 ± 0.0 | 5/5 | 0.0 ± 0.0 | 1.2 ± 0.4 | 0.4 ± 0.5 | 34.8 ± 2.8 | 14.0 ± 2.2 |
  | pack-hunters | random | 100 | 0.0 ± 0.0 | 5/5 | 0.0 ± 0.0 | 1.6 ± 1.1 | 0.0 ± 0.0 | 40.8 ± 2.5 | 7.6 ± 2.1 |
  | pack-share | random | 100 | 0.0 ± 0.0 | 5/5 | 0.0 ± 0.0 | 1.0 ± 1.2 | 0.0 ± 0.0 | 40.0 ± 3.5 | 9.0 ± 2.5 |
  | pack-hunters | rules | 300 | 0.0 ± 0.0 | 5/5 | 0.0 ± 0.0 | 1.8 ± 1.3 | 0.0 ± 0.0 | 36.2 ± 0.8 | 12.4 ± 1.5 |
  | pack-share | rules | 300 | 0.0 ± 0.0 | 5/5 | 0.0 ± 0.0 | 1.2 ± 0.4 | 0.0 ± 0.0 | 34.8 ± 2.8 | 14.4 ± 2.7 |
  | pack-hunters | random | 300 | 0.0 ± 0.0 | 5/5 | 0.0 ± 0.0 | 1.6 ± 1.1 | 0.0 ± 0.0 | 40.8 ± 2.5 | 7.6 ± 2.1 |
  | pack-share | random | 300 | 0.0 ± 0.0 | 5/5 | 0.0 ± 0.0 | 1.0 ± 1.2 | 0.0 ± 0.0 | 40.0 ± 3.5 | 9.0 ± 2.5 |

  Under `pack_share` every kill is shared by construction (it needs ≥ 2 wolves in range), so shared kills =
  sheep eaten: about one per run. Sharing is the sensible law, but it is not the fix: there is nothing to share.
- Hypothesis 2 (lead): wolves run out of energy before they can make a kill. Speed 2 under `movement`
  metabolism costs up to 3 energy/step from 25, about 8–12 steps of runway. Diagnostic variant
  `laws.metabolism: flat` on pack-share (gitignored `configs/local/variants/pack-share-flat.yaml`, not a
  current-patch run): rules wolves still 5/5 extinct, 0 births, 2.6 ± 1.1 kills; random 5/5 extinct, 2.6 ± 1.5 kills.
  So a longer runway alone does not help either: **kills are rare**. 10 wolves on 400 cells rarely end a step
  with 2 of them within 1 cell of a sheep, and then succeed only 70 % of the time.
- Next to try (one variant each, on pack-share so pack-hunters stays the comparison): more wolves (density),
  `pack_radius` 1 → 2, wolf `start_energy` up. Do not tune wolf `energy_gain` up alone (see BAL-001: booms then crashes).
  Sheep starve too (35–41 of 50, median step ≈ 10, start 12 energy under `movement`): the BAL-002 problem, worse here.
- Status: open. `pack_share` law and `pack-share` world shipped in patch 0.1.1; pack-hunters unchanged.
- Update 2026-11-29 (patch 0.2.0 draft): on the `pk020` candidate (25x25, 80 sheep / 16 wolves, eat on arrival, 3 bites;
  BAL-006) wolves still die out 5/5 under rules and random, by step 19-24; reach 1 (BAL-001) only moves that to step 31-36.
  Leads (3 seeds each, pack-share + pk020 numbers, not run-log runs): 24 wolves, wolf `start_energy` 50, `pack_radius` 2,
  each with and without reach 1, and all of them together: wolves extinct 3/3 every time, by step 18-73. All together
  with reach also drives rules sheep extinct 3/3. One lever at a time does not fix the wolf energy budget: a wolf
  burns up to 3 energy per step at speed 2, and a shared kill gives each pack member about 10.
- Status: open, not addressed by 1.0.0 (pack-hunters and pack-share unchanged; `pk020` is the candidate starting point)

## BAL-004 — Grazing penalises proximity

- Date / author: 2026-11-28, balance session (worktree subagent)
- World + brain: all worlds; code reading (`world/model.py` `_graze`), no sweep of its own
- Symptom: grass is all-or-nothing per cell: the first sheep to eat takes all `energy_gain` and the cell stays
  bare for `grass_regrow_steps`. Apart from `needs_mate` breeding, nothing rewards being near other sheep,
  while grass competition and `contagious` disease punish it. "eat" is its own action, so a sheep cannot move
  and eat in one step.
- Hypothesis: the laws reward dispersal, so herding would need a reason the world does not give.
  Competing for a depleting resource is itself a legitimate law, not a bug, and the goal is sensible laws,
  not forced herding.
- Change tried: none. Proposals only:
  1. Move-and-eat (graze on arrival): changes what the "eat" option means and the option set, so it touches
     `encoding/`. Needs a decision outside balance.
  2. Partial grass (several bites per cell): needs grass amounts in the board/ledger and replay, and the
     perception text only says grass/no grass. Not simple enough for this session.
- Result: none.
- Status: open (proposal only).
- Update 2026-11-29 (patch 0.2.0 draft): both proposals now exist as spec parameters (`grid.max_bites`,
  `laws.eat_on_arrival`, commit 72a4032) and are tuned under BAL-006. The user also asked for a symmetric
  herd-defence + pack-bonus law: new predation kind `group_odds` (commit c872e59). In one sentence, as the
  briefing states it: a wolf within reach of a sheep kills it with a chance of `predation_success`, plus `group_effect`
  for every other wolf and minus `group_effect` for every other sheep within `pack_radius` of that sheep, clipped to
  [0 %, 100 %]. Tried as candidate world `herd` = `p020` + `predation: group_odds`, `group_effect` 0.1, wolf
  `predation_success` 0.9 (base below 1, so extra wolves can raise the chance as far as extra sheep lower it).
  Leads (3–5 seeds, not run-log runs): base 0.8 or 0.7 lets rules wolves die out in 2/5 seeds; 0.9 is the lowest base
  tried that kept both brains at 0/5. Result (`runs/20261129-balance-patch-0-2-0/`; Runs: patch 0.1.1 + variant overrides (gitignored `configs/local/variants/<name>.yaml`), `rules-0.4.0/default@31968a5b` and `random-1.0.0/default@44136fa3` (both species), seeds 0–4 (`seed` = `world_seed`), 300 steps, dirty False; run log 2026-11-29.):

  | world | brain | wolves extinct | wolves end | wolves min | sheep end | sheep eaten | sheep cohesion | wolf cohesion | pack-kill share |
  |---|---|---|---|---|---|---|---|---|---|
  | p020 | rules | 0/5 | 24.6 ± 2.7 | 9.2 ± 2.0 | 77.2 ± 16.7 | 437.6 ± 56.1 | 1.46 ± 0.07 | 1.61 ± 0.14 | 0.33 ± 0.01 |
  | herd | rules | 0/5 | 14.0 ± 9.3 | 4.8 ± 2.6 | 99.8 ± 16.5 | 226.2 ± 102.1 | 1.17 ± 0.08 | 1.85 ± 0.44 | 0.24 ± 0.05 |
  | p020 | random | 0/5 | 24.0 ± 3.5 | 8.4 ± 0.9 | 78.2 ± 10.5 | 392.8 ± 38.9 | 1.17 ± 0.04 | 1.50 ± 0.18 | 0.23 ± 0.04 |
  | herd | random | 0/5 | 15.0 ± 8.0 | 5.6 ± 2.4 | 96.0 ± 26.5 | 253.0 ± 77.0 | 1.10 ± 0.06 | 1.82 ± 0.39 | 0.22 ± 0.03 |

  Viable under both brains, with about half the kills of `p020` and a thinner wolf margin (min 5–6 wolves). Cohesion and
  pack-kill share are observations, not targets. Rules and random do not group on purpose, so they say little about
  what the law does to Jev (Jev pilot on old micro: sheep cohesion 2.66, pack-kill share 0.46).
- Status: fixed in patch 1.0.0: eat on arrival and bites in micro and herd (BAL-006); `group_odds` in the new world `herd`. Pack worlds keep all-or-nothing grass for now (BAL-003 round)

## BAL-005 — Grazing order is fixed, so the same sheep always wins a shared cell

- Date / author: 2026-11-28, balance session (worktree subagent)
- World + brain: all worlds; code reading (`world/model.py` `step`)
- Symptom: sheep grazed in acting order (oldest first) while wolves hunt in a permuted order, so when
  two sheep eat on one cell the older one always gets the grass. A fairness bug.
- Change tried: new law family `grazing`: `acting_order` (the old behaviour, default) and `random_order`
  (grazers permuted with the run RNG). `pack-share` uses `random_order`. micro and pack-hunters keep
  `acting_order`: checked bit-identical before/after (rules and random, seeds 0–1, 60 steps, same briefings).
- Result: not separable in the BAL-003 sweep (sheep starved 34.8 ± 2.8 on pack-share vs 35.6 ± 0.9 on
  pack-hunters with rules; it changes the kill law at the same time). How often two sheep eat on one cell was not measured.
- Proposal: switch micro and pack-hunters to `random_order` in a MINOR patch once their baselines are re-run;
  it shifts every RNG draw after it, so runs before and after are not seed-for-seed comparable.
- Status: fixed in patch 0.1.1 for `pack-share`; open for micro and pack-hunters.
- Update 2026-11-29: every 0.2.0 candidate (`p020`, `herd`, `pk020`) uses `random_order`; its briefing now says each
  sheep takes one bite when `max_bites` > 1 (commit c872e59). Not separated from the other 0.2.0 changes in a sweep.
- Status: fixed in patch 1.0.0 for micro and herd; still open for pack-hunters (deferred to the BAL-003 round)

## BAL-006 — Eat-on-arrival and bites flood the world with food

- Date / author: 2026-11-29, balance session (worktree subagent)
- World + brain: `configs/micro.yaml`, `pack-hunters.yaml`, `pack-share.yaml`. Runs: patch 0.1.1 + variant overrides (gitignored `configs/local/variants/<name>.yaml`), `rules-0.4.0/default@31968a5b` and `random-1.0.0/default@44136fa3` (both species), seeds 0–4 (`seed` = `world_seed`), 300 steps, dirty False; run log 2026-11-29.
- Symptom: the new grazing mechanics alone (variant `mech20`: `max_bites` 3, `eat_on_arrival`, `random_order` on
  today's micro) make sheep boom to 272 ± 19 (rules) / 276 ± 47 (random) and wolves to 91 ± 10 / 96 ± 6. Under rules both
  species then die out in 5/5 seeds (446 ± 34 sheep eaten). Under random a run takes 37k decisions, about 3× today's Jev cost.
- Evidence: `runs/20261129-balance-patch-0-2-0/` (`micro~mech20_*`); smoke run of 72a4032 (~120 kills in 60 steps).
- Hypothesis: sheep now eat every step they end on grass, and a full cell holds 3 × `energy_gain` = 18 energy, so food
  is no longer limited by the brain's choice to eat. The grass supply caps sheep at about
  cells × `energy_gain` ÷ (`grass_regrow_steps` × metabolism) = 400 × 6 ÷ 10 = 240, and bigger booms crash harder.
  Lower the supply instead of the counts: one bite gives less energy and grows back slower.
- Change tried: leads first (3 seeds, `energy_gain` 2/3/4 × `grass_regrow_steps` 10/15/20 on 25×25, not run-log runs).
  Then the candidates below (5 seeds, run log 2026-11-29). Grid 25×25 (user-approved) with counts ×1.5 (micro) / ×1.6 (pack)
  to keep density (micro: sheep 0.096 and wolves 0.019 per cell, was 0.100 / 0.020).
  - `p020` (micro): grid 20×20 → 25×25, `max_bites` 1 → 3, `grass_regrow_steps` 10 → 15, sheep `count` 40 → 60,
    `start_energy` 10 → 15 (BAL-002), `energy_gain` 6 → 3, wolf `count` 8 → 12, `eat_on_arrival` true, `grazing` random_order.
    Supply cap 625 × 3 ÷ 15 = 125 sheep.
  - `pk020` (pack-hunters and pack-share): the same grid, bites and regrow, sheep `count` 50 → 80, `energy_gain` 6 → 4
    (sheep pay 1 energy per cell moved under `movement` metabolism), wolf `count` 10 → 16, `eat_on_arrival`, `random_order`.
- Result (mean ± std, 5 seeds, 300 steps):

  | world | variant | brain | sheep extinct | wolves extinct | sheep end | wolves end | sheep eaten | sheep starved | sheep disease | wolf births | decisions / run |
  |---|---|---|---|---|---|---|---|---|---|---|---|
  | micro | current | rules | 0/5 | **5/5** | 129.0 ± 8.0 | 0.0 ± 0.0 | 15.2 ± 4.8 | 212.4 ± 46.7 | 0 | 1.4 ± 1.3 | 24985 |
  | micro | mech20 | rules | **5/5** | **5/5** | 0.0 ± 0.0 | 0.0 ± 0.0 | 446.2 ± 34.2 | 165.4 ± 46.3 | 0 | 106.4 ± 8.3 | 23392 |
  | micro | p020 | rules | 0/5 | 0/5 | 77.2 ± 16.7 | 24.6 ± 2.7 | 437.6 ± 56.1 | 171.2 ± 47.4 | 0 | 66.0 ± 9.1 | 32348 |
  | micro | current | random | **5/5** | **5/5** | 0.0 ± 0.0 | 0.0 ± 0.0 | 12.4 ± 2.3 | 28.0 ± 2.7 | 0 | 1.0 ± 1.4 | 1161 |
  | micro | mech20 | random | 1/5 | 1/5 | 44.0 ± 89.5 | 52.8 ± 43.5 | 809.8 ± 248.7 | 183.0 ± 114.6 | 0 | 179.6 ± 49.6 | 37096 |
  | micro | p020 | random | 0/5 | 0/5 | 78.2 ± 10.5 | 24.0 ± 3.5 | 392.8 ± 38.9 | 140.2 ± 27.8 | 0 | 60.2 ± 9.6 | 31756 |
  | pack-hunters | current | rules | 4/5 | **5/5** | 0.2 ± 0.4 | 0.0 ± 0.0 | 1.4 ± 0.9 | 35.6 ± 2.9 | 13.2 ± 2.9 | 0.0 | 987 |
  | pack-hunters | pk020 | rules | 0/5 | **5/5** | 70.4 ± 12.9 | 0.0 ± 0.0 | 3.4 ± 2.5 | 99.4 ± 6.2 | 395.8 ± 15.0 | 0.0 | 20461 |
  | pack-hunters | current | random | 5/5 | **5/5** | 0.0 ± 0.0 | 0.0 ± 0.0 | 1.6 ± 1.1 | 40.8 ± 2.5 | 7.6 ± 2.1 | 0.0 | 602 |
  | pack-hunters | pk020 | random | 0/5 | **5/5** | 43.4 ± 15.7 | 0.0 ± 0.0 | 2.2 ± 2.4 | 70.0 ± 33.2 | 216.8 ± 53.6 | 0.2 ± 0.4 | 12051 |
  | pack-share | current | rules | 5/5 | **5/5** | 0.0 ± 0.0 | 0.0 ± 0.0 | 1.0 ± 1.2 | 36.2 ± 3.8 | 13.2 ± 4.5 | 0.0 | 927 |
  | pack-share | pk020 | rules | 0/5 | **5/5** | 69.6 ± 9.5 | 0.0 ± 0.0 | 4.4 ± 3.2 | 107.6 ± 12.2 | 401.2 ± 14.3 | 0.4 ± 0.9 | 20404 |
  | pack-share | current | random | 5/5 | **5/5** | 0.0 ± 0.0 | 0.0 ± 0.0 | 1.0 ± 1.2 | 40.0 ± 3.5 | 9.0 ± 2.5 | 0.0 | 602 |
  | pack-share | pk020 | random | 0/5 | **5/5** | 44.2 ± 18.1 | 0.0 ± 0.0 | 1.2 ± 1.1 | 77.2 ± 26.7 | 230.2 ± 55.6 | 0.0 | 12878 |

  `p020` is the first micro where neither species dies out in any seed under either brain, with wolves never below
  9.2 ± 2.0 (rules) / 8.4 ± 0.9 (random). In pack worlds the new numbers save the sheep (0/5 extinct; sheep starved by
  step 10: 23.0 ± 4.2 → 1.8 ± 1.3 under rules), but wolves still starve by step 19–24 (BAL-003). Contagious disease becomes
  the main sheep death there (≈ 400 per run under rules) because more sheep live near each other: the law working, not a bug.
  World metrics (observations): micro `p020` sheep cohesion 1.46 ± 0.07 rules vs 1.17 ± 0.04 random, wolf cohesion
  1.61 ± 0.14 vs 1.50 ± 0.18, pack-kill share 0.33 ± 0.01 vs 0.23 ± 0.04; 1–2 population peaks per species, too few
  for a predator lag in most seeds.
- Jev cost: about decisions × $0.448 ÷ 15821 = $2.8e-5 per decision (from one pilot; TODO(verify) if prices or prompt
  length change; 0.2.0 briefings are a sentence or two longer). `p020` under rules and random: ≈ 32k decisions per 300-step
  run ≈ $0.90 per run, $4.5 per 5 seeds (old micro pilot: $0.45 per 5 seeds × 100 steps). Jev wolves hunt harder than rules
  (pilot: 82 vs 15 sheep eaten per 100 steps), so expect fewer sheep and fewer decisions. `pk020`: ≈ 20k decisions,
  ≈ $0.58 per run, $2.9 per 5 seeds.
- Status: fixed in patch 1.0.0 for micro (`p020`) and the new world herd; `pk020` not adopted, pack worlds deferred to BAL-003

## BAL-007 — Patch 1.0.0 is confirmed only under rules and random

- Date / author: 2026-11-29, balance session (worktree subagent)
- World + brain: micro and herd, patch 1.0.0; no Jev runs yet
- Symptom: none observed; an evidence gap. Every 1.0.0 number was tested with `rules-0.4.0` and
  `random-1.0.0` only. Jev wolves hunted about 5× harder than rules on old micro (pilot: 82 vs 15 sheep
  eaten per 100 steps), so viability under Jev is not shown.
- Proposal: Jev for both species on micro and herd, seeds 0–4, 300 steps. Estimated ≈ 32–35k decisions
  per run at ≈ $2.8e-5 per decision (one pilot; TODO(verify)) ≈ $4.5 (micro) + $5 (herd) ≈ $10.
  Pack worlds only after BAL-003.
- Status: open (the user chose not to run it with 1.0.0)

