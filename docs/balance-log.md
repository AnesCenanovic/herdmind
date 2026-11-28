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
