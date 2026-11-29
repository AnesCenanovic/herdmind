# Run log

One line per run or sweep worth keeping, so everyone sees what was run without the
run folders (those stay local in `runs/`, gitignored). Kept by the `runner` agent
(`.claude/agents/runner.md`); newest at the bottom.

A run is a **current-patch run** only if `overrides` is `none` and `dirty` is false.
Anything else is marked so in the line.

Run folders exist only on the machine that made them. Put the headline numbers in the
line itself (or in the linked BAL entry) so a teammate never needs the folder, and say
whose machine holds it (`@<github-handle>`) so they know whom to ask for a replay.
Folder names follow `docs/runs.md`; entries before 2026-11-29 use the older names.

**Format**

```
- <date> · <who / agent> · `runs/<yyyymmdd>-<purpose>-<slug>/` on @<handle> ·
  <world>[~<variant>] groups · patch <version>[ +overrides <yaml-inline>] ·
  <brain@version/profile@hash per species> · seeds <list>, <steps> steps[ · dirty] ·
  <headline: wolves end, sheep end, wolf extinct k/n, ...>[ · jev <requests> req, $<cost>] ·
  <why / BAL ref>
```

---

- 2026-11-28 · balance session · micro, micro-{wolf-fix,sheep-fix,both,both-300} · patch 0.1.0 (pre-tracking) ·
  rules-0.2.0 both species (no profile hash: before brain profiles) · seeds 0–4, 100/300 steps · dirty ·
  see BAL-001 table: wolves extinct 2/5 baseline, 4/5 for "both" over 300 steps ·
  `runs/balance-20261128/` on @AnesCenanovic · BAL-001, BAL-002

- 2026-11-28 · session (Jev pilot, backlog item 18) · micro-jev, micro-rules, micro-random · patch 0.1.0, overrides none · dirty ·
  jev=typesafe/jev-1.13/default@b368ea47 / rules-0.2.0/default@31968a5b / random-1.0.0/default@44136fa3, both species ·
  seeds 0–4, 100 steps · PILOT, not a result (micro not balance-viable, BAL-001) ·
  jev: sheep end 8.0±7.4, wolf end 9.0±1.4, wolf extinct 0/5, sheep eaten 82.2±7.1; rules: sheep end 50.0±14.2, wolf end 0.8±0.8, wolf extinct 2/5, eaten 14.8±5.8; random: sheep end 0.2±0.4, wolf extinct 5/5, eaten 12.4±2.3 ·
  jev cost $0.448, 15821 decisions, 169 cached, 1129 s · `runs/pilot-jev-20261128/micro-jev-seed0-20261128T214438788646Z` on @AnesCenanovic · first live Jev vs baselines
- 2026-11-28 · session (Jev pilot, backlog item 18) · pack-hunters-jev, -rules, -random · patch 0.1.0, overrides none · dirty ·
  same brains as above · seeds 0–4, 100 steps · PILOT, not a result ·
  jev: sheep end 17.0±8.3, wolf extinct 5/5, sheep eaten 4.2±3.3, disease 38.2±6.0; rules: sheep end 1.2±0.8, wolf extinct 5/5, eaten 1.8±1.3; random: sheep extinct 5/5, wolf extinct 5/5, eaten 1.6±1.1 ·
  jev cost $0.383, 11944 decisions, 36 cached, 829 s · `runs/pilot-jev-20261128/pack-hunters-jev-seed0-20261128T220337123496Z` on @AnesCenanovic · pilot, wolves starve under all brains
- 2026-11-28 · session · micro (jev both species, 2 steps) · patch 0.1.0 · smoke test of the Jev API only, not a result ·
  `runs/micro-seed0-20261128T214130057246Z` on @AnesCenanovic
- 2026-11-28 · balance session (worktree subagent) · pack-share-{rules,random}-{100,300} · patch 0.1.1, overrides none ·
  rules-0.2.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 100 and 300 steps ·
  rules: wolf extinct 5/5, wolf births 0, sheep eaten (all shared) 1.2±0.4, sheep starved 34.8±2.8; random: wolf extinct 5/5, eaten 1.0±1.2, sheep extinct 5/5 ·
  `runs/balance-20261128-pack-grazing/pack-share-rules-100-seed0-20261128T224530415183Z` (replay.html in each seed-0 folder) on @AnesCenanovic · BAL-003, BAL-005
- 2026-11-28 · balance session (worktree subagent) · pack-hunters-{rules,random}-{100,300} · patch 0.1.1, overrides none ·
  same brains · seeds 0–4, 100 and 300 steps · baseline for pack-share; matches the pilot's rules/random numbers exactly ·
  rules: wolf extinct 5/5, eaten 1.8±1.3, sheep end 1.2±0.8 (100) / 0.0±0.0 (300); random: wolf and sheep extinct 5/5, eaten 1.6±1.1 ·
  `runs/balance-20261128-pack-grazing/pack-hunters-rules-100-seed0-20261128T224530305659Z` on @AnesCenanovic · BAL-003
- 2026-11-28 · balance session (worktree subagent) · pack-share-flat-{rules,random}-100 · patch 0.1.1 +overrides {laws: {metabolism: flat}} ·
  same brains · seeds 0–4, 100 steps · diagnostic variant, not a current-patch run ·
  rules: wolf extinct 5/5, eaten 2.6±1.1, sheep disease 31.4±3.9; random: wolf extinct 5/5, eaten 2.6±1.5 ·
  `runs/balance-20261128-pack-grazing/pack-share-flat-rules-100-seed0-20261128T224608135104Z` on @AnesCenanovic · BAL-003 hypothesis 2
