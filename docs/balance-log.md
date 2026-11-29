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
