# Patch notes

The history of the shared world numbers. The current patch is `configs/balance/patch.yaml`;
the numbers themselves are the world YAMLs in `configs/`. Every run's `meta.json` records
`patch.version` and any personal overrides, so results can be matched to the numbers they ran on.

Owned by the `/balance` session. Newest at the top; never rewrite an old entry.

**Frozen: 1.0.5 is the final patch.** Decided by the user on 2026-12-18: the worlds as they
stand in 1.0.5 are the worlds every model run and the final results use. No balance change ships
after it; any later change needs an explicit unfreeze decision by the user first, recorded here.
No issue was open at the freeze (BAL-007 closed as discarded).

**Rules**

- The lock `configs/balance/worlds.lock.yaml` holds every current world as it resolves,
  `world/spec.py` defaults included. A test fails as soon as a world no longer matches it,
  so any changed number, or a changed code default a world relies on, must ship as a patch.
- `uv run python scripts/patch.py diff` lists what changed since the current patch (one line
  per key, `<world>: retired` / `new world` for whole worlds). It must show exactly the change
  you mean before you ship.
- `uv run python scripts/patch.py bump <major|minor|patch> --fixes BAL-NNN ...` ships it, in
  the same commit as the change: it writes the new version and date to
  `configs/balance/patch.yaml`, rewrites the lock and adds an entry here with the Changes
  filled in and every queue issue not named in `--fixes` listed as Open. Never edit
  `patch.yaml` or the lock by hand. Then fill in the entry's Summary and Evidence and set the
  fixed issues in `docs/balance/queue.yaml` to `fixed` with this `patch`.
- `MAJOR.MINOR.PATCH`: MINOR for a balance change to an existing world, MAJOR when results
  across the change should not be compared at all (e.g. a law changes meaning), PATCH for
  wording only (`description`, `goal`), a new world, or retiring a world, as long as every
  other world stays untouched (its runs bit-identical).
- Each change cites the queue issue (BAL-NNN) and the run-log batch that justified it.
- Keep the `---` line below this header: `bump` inserts new entries right after it.

**Template** (what `bump` writes; you replace the TODOs)

```
## <version> — <date>

- Summary: one line
- Changes:
  - <world>: <key> old → new
- Evidence: the queue entries (BAL-NNN) and run-log batches behind each change
- Open: BAL-NNN, ...
```

---

## 1.0.5 — 2026-12-17

- Summary: PATCH by the user's choice of version number (the rule above would make a balance change to an
  existing world MINOR). islands: grid 30x30 → 32x32 and pack bonus +10% → +5% per other wolf near the
  prey, after the first Jev run on 1.0.4 collapsed. Animal counts unchanged (79 sheep, 31 wolves, now on
  932 walkable cells instead of 819). baseline, micro and herd are unchanged. The briefing text changes
  with both numbers (grid size, the pack line), so Jev and Decider runs on 1.0.4 and 1.0.5 differ in prompt.
- Changes:
  - islands: grid.height 30 → 32
  - islands: grid.width 30 → 32
  - islands: laws.group_effect 0.1 → 0.05
- Evidence: BAL-011, 500 steps each. `20261217-balance-islands-32` (variant g32-pack05 = these numbers),
  seeds 0–4: neither species extinct in any run under rules or random. rules: sheep end 100.0±37.6 (min
  45.8±23.5), wolf end 36.2±23.5 (min 10.2±5.1); random: sheep end 124.8±32.2 (min 70.0±9.7), wolf end
  30.4±19.8 (min 6.6±3.6). Lowest wolf count 4 under rules (s3, ends 4) and 3 under random (s3, ends 3):
  the wolf margin stays thin. One Jev run on the same numbers, `20261217-try-islands-32-jev`, seed 0 (a
  lead, not a finding; $3.03, 61324 requests): both species alive all 500 steps; sheep min 24 (step 336),
  peak 177, end 64; wolves min 20 (step 398), peak 90 (step 288), end 43; sheep eaten 835; pack kill share
  0.72. On 1.0.4 Jev seed 0 (`20261216-try-islands-jev`) went extinct: sheep at step 359, wolves at 433,
  pack kill share 0.78.
- Open: BAL-007

## 1.0.4 — 2026-12-16

- Summary: PATCH. New world `islands`: baseline's laws on a generated 30x30 map with rock ridges, grass
  islands, grouped starts and hearing. baseline, micro and herd are unchanged (runs bit-identical);
  baseline stays as the control.
- Changes:
  - islands: new world. baseline's numbers except: `grid` 25x25 → 30x30, `grass_fraction` 0.5 → 0.35,
    sheep `count` 60 → 79, wolf `count` 24 → 31, wolf `energy_gain` 20 → 30. Optional settings baseline
    leaves out: `bare_slowdown` 4, `hearing` 8 for both species, `fair_diagonals` true (a diagonal
    sighting is told along either axis at random) and the `layout` block (the generated map).
  - Law `breeding: needs_mate` now counts mates with perception's `ready_mates`, so a mate hidden behind
    rock does not count. Worlds without rock are unaffected: baseline ran identically before and after.
- Evidence: BAL-010, 500 steps each. Shipped numbers: `20261216-balance-islands-31`, rules only, seeds
  0–4 (the user's choice): neither species extinct, lowest wolf count 8. The random brain was not run on
  this exact combination; it passed seeds 0–9 with 31 wolves without `fair_diagonals`
  (`20261216-balance-islands-wolves`, `20261216-balance-islands-confirm`) and with 36 wolves with it
  (`20261216-balance-islands-final`). `energy_gain` 30 was chosen in `20261216-balance-islands-wolves`;
  at 20 (`20261216-balance-islands-start`) the wolves died out or dwindled to one. 36 wolves passed too
  but were no clearly safer, so the user went back to 31.
- Open: BAL-007

## 1.0.3 — 2026-12-06

- Summary: PATCH. New world `baseline` with three new law kinds (herd_odds, needs_mate, contagious);
  micro and herd unchanged (same runs: their golden pins in `tests/world/test_laws.py` still hold).
  PATCH by the rule above: a new world that leaves every other world untouched (runs bit-identical).
- Changes:
  - baseline: new world. micro's numbers except: wolf `count` 12 → 24, `start_energy` 20 → 40,
    `energy_gain` 15 → 20, `breed_threshold` 40 → 30, `predation_success` 1.0 → 0.5; `steps` 500.
  - Law `predation: herd_odds`: kill chance = wolf `predation_success` + `group_effect` × other wolves
    within `pack_radius` of the sheep − herd protection, clamped to [0, 1]. Protection is 0 below
    `herd_min_others` other sheep near the prey, else `herd_effect` + `herd_extra_effect` × (others −
    `herd_min_others`). baseline: 0.5, +0.10, 4, 0.05, 0.01, radius 1.
  - Law `breeding: needs_mate`: as `split`, but only while another animal of its kind within the
    species' `vision` (Manhattan, as perception) is also at its `breed_threshold`. The partner pays
    nothing and may breed on its own roll in the same step.
  - Law `disease: contagious`: per step, chance = `disease_base` + `disease_per_neighbour` × others of
    its kind within `contagion_radius`, at most 1; same law for both species. baseline: 0.0005,
    0.00025, radius 1.
  - Exception to "no defaults in `world/spec.py`": the law-specific numbers (`herd_min_others`,
    `herd_effect`, `herd_extra_effect`, `disease_base`, `disease_per_neighbour`, `contagion_radius`)
    are optional, `None` by default, and required only for worlds that pick the law that reads them
    (each law lists its `needs`; the spec rejects a world that picks it without them). This keeps
    micro and herd resolving as before; the lock now lists those keys as `null` for them.
- Evidence: BAL-009. `20261204-try-baseline` (micro's wolf numbers: wolves never breed, extinct 3/3
  under rules); `20261206-try-baseline-2` (chosen wolf numbers, rarer disease: both species alive 3/3
  under rules and random); `20261206-try-baseline-3` (user's disease numbers, seeds 0–4, 500 steps:
  extinct 0/5 both species under rules and random; disease ~5–6% of sheep deaths).
- Open: BAL-007

## 1.0.2 — 2026-12-04

- Summary: PATCH. Unused `disease_chance` deleted; every world number is now written in the world YAML,
  none left as a `world/spec.py` default. micro and herd unchanged (same runs).
- Changes:
  - herd, micro: `species.sheep.disease_chance` and `species.wolf.disease_chance` (0.0) deleted: no law
    reads it since 1.0.1 left disease `none` as the only kind (BAL-008).
  - `world/spec.py` has no defaults for world numbers or law kinds any more (grid, every trait, every law
    kind and parameter, `name`, `steps`, `seed`, `world_seed`); only `description` and `brains` keep one.
    micro and herd now state every value they used to take from code defaults (herd: sheep metabolism,
    speed, vision, breed numbers, goal; wolf start_energy, metabolism, speed, vision, energy_gain, breed
    numbers, goal; laws kill_radius, breeding, child_energy_share, disease, metabolism; micro: the law
    parameters). `patch.py diff` showed only the four lines above, so nothing else moved. A YAML that
    leaves a number out now fails to load. New range checks: metabolism and energy_gain at least 0,
    steps at least 1, seeds at least 0 (both worlds pass).
- Evidence: BAL-008; batch `20261204-balance-retire-pack-worlds-after` ran with the field present and
  unread. No new runs: the micro and herd golden pins (`tests/world/test_laws.py`, 30 steps, rules)
  still hold after the deletion.
- Open: BAL-007

## 1.0.1 — 2026-12-04

- Summary: PATCH. pack-hunters and pack-share retired with the law code only they used; micro and herd
  unchanged (bit-identical runs). First worlds lock and the balance queue.
- Changes:
  - pack-hunters: retired, moved to `docs/balance/retired/` (kept to read, not runnable) (BAL-003).
  - pack-share: retired, moved to `docs/balance/retired/` (BAL-003).
  - Law kinds deleted: predation `pack`, `pack_share`, `chance`; breeding `needs_mate`; disease `fatal`,
    `contagious`; metabolism `movement`; grazing `acting_order`. Parameters deleted: `laws.pack_size`,
    `laws.mate_radius`, `laws.contagion_radius`, `laws.move_cost`. Default `laws.grazing` acting_order →
    random_order (micro and herd already set it). `species.*.disease_chance` stays (micro sets it) but no
    law reads it now.
  - First `configs/balance/worlds.lock.yaml` (micro and herd as they resolve; bump lists them as "new
    world" only because there was no lock before). Balance issues move from `docs/balance-log.md` (now a
    frozen archive) to the queue `docs/balance/queue.yaml`.
- Evidence: BAL-003 (discarded: pack worlds retired, `pk020` dropped). micro and herd, rules, seeds 0–4,
  100 steps: batch `runs/20261204-balance-retire-pack-worlds/` (before the deletion) and
  `runs/20261204-balance-retire-pack-worlds-after/` (after): every run's `ledger.jsonl`, `events.jsonl` and
  `briefings.json` byte-identical.
- Open: BAL-007

## 1.0.0 — 2026-11-29

- Summary: MAJOR. micro moves to new grazing mechanics on a 25×25 grid; new world `herd`. **Runs before and
  after 1.0.0 are not comparable**: eat-on-arrival removes the "eat" option from the sheep's option set (so
  decision logs differ in shape too), and grass now comes in bites. pack-hunters and pack-share are unchanged
  (bit-identical to 0.1.1), deferred to a BAL-003 round.
- Changes:
  - micro: `grid.width` 20 → 25, `grid.height` 20 → 25 (BAL-006, user-approved); `grid.max_bites` 1 → 3,
    `grid.grass_regrow_steps` 10 → 15, sheep `energy_gain` 6 → 3 (BAL-006); `laws.eat_on_arrival` false → true
    (BAL-004, BAL-006); `laws.grazing` acting_order → random_order (BAL-005); sheep `count` 40 → 60, wolf `count`
    8 → 12 (density, BAL-006); sheep `start_energy` 10 → 15 (BAL-002). `grass_fraction` stays 0.5 (BAL-002's 0.7 dropped).
  - New world `configs/herd.yaml`: micro 1.0.0 with `predation: group_odds`, `group_effect` 0.1, wolf
    `predation_success` 0.9 (BAL-004). micro stays the control where no law rewards grouping.
  - New laws, no world numbers: predation kind `group_odds`, `laws.group_effect` (default 0), `laws.kill_radius`
    (default 0 = same cell; no world uses it, BAL-001); `random_order` briefing says each sheep takes one bite when
    `max_bites` > 1.
- Evidence: run log 2026-11-29, batch `runs/20261129-balance-patch-0-2-0/`: micro (current-patch baseline),
  micro~p020 (= micro 1.0.0), micro~herd (= herd 1.0.0), micro~p020-se10, micro~p020-gf07, micro~mech20,
  micro~p020-reach1, micro~herd-reach1; rules-0.4.0 and random-1.0.0, seeds 0–4, 300 steps. micro 1.0.0: neither
  species extinct in 5/5 seeds under both brains (0.1.1: wolves 5/5 extinct under both, sheep 5/5 under random).
  herd: 0/5 extinct under both. The adopted YAMLs equal the variant runs' merged specs (checked before commit).
- Open: BAL-003 (pack-world wolves), BAL-005 (pack-hunters still `acting_order`), BAL-007 (no Jev confirmation of 1.0.0 yet).

## 0.1.1 — 2026-11-28

- Summary: new world `pack-share`; new laws; micro and pack-hunters unchanged (bit-identical runs).
- Changes: new predation law `pack_share` (a kill's `energy_gain` split evenly over the wolves within
  `pack_radius`, killer takes the remainder) (BAL-003). New law family `grazing`: `acting_order` (default,
  the old behaviour) and `random_order` (BAL-005). New world `configs/pack-share.yaml`: pack-hunters numbers
  with `predation: pack_share`, `grazing: random_order`.
- Evidence: run log 2026-11-28 / pack-share and pack-hunters × {rules, random} × {100, 300} steps, seeds 0–4.
  pack-share does not keep wolves alive yet (5/5 extinct under both brains); it is the world to tune next.
- Open: BAL-001, BAL-002, BAL-003, BAL-004, BAL-005 (for micro and pack-hunters).

## 0.1.0 — 2026-11-28

- Summary: baseline. `micro` and `pack-hunters` as first written; no balance fix adopted.
- Changes: none (first patch).
- Evidence: BAL-001 and BAL-002 sweeps (5 seeds, `rules-0.2.0`), run before patches were tracked.
- Open: BAL-001 (wolves die out in `micro`), BAL-002 (sheep start-of-run starvation fix tested, not adopted).
