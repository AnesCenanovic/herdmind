# Patch notes

The history of the shared world numbers. The current patch is `configs/balance/patch.yaml`;
the numbers themselves are the world YAMLs in `configs/`. Every run's `meta.json` records
`patch.version` and any personal overrides, so results can be matched to the numbers they ran on.

Owned by the `/balance` session. Newest at the top; never rewrite an old entry.

**Rules**

- Any change to a number in a world YAML ships as a new patch, in the same commit:
  bump `version` and `date` in `configs/balance/patch.yaml`, add an entry here.
- `MAJOR.MINOR.PATCH`: MINOR for a balance change to an existing world, MAJOR when results
  across the change should not be compared at all (e.g. a law changes meaning), PATCH for
  wording only (`description`, `goal`) or a new world that leaves existing ones untouched.
- Each change cites the BAL entry and the sweep (run-log line) that justified it.

**Template**

```
## <version> — <date>
- Summary: one line
- Changes: <world>: <key> old → new (BAL-NNN)
- Evidence: run-log entries <date / world / label>
- Open: BAL-NNN, ...
```

---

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
