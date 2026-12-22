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

- 2026-11-28 · session (Jev pilot, backlog item 20) · micro-jev, micro-rules, micro-random · patch 0.1.0, overrides none · dirty ·
  jev=typesafe/jev-1.13/default@b368ea47 / rules-0.2.0/default@31968a5b / random-1.0.0/default@44136fa3, both species ·
  seeds 0–4, 100 steps · PILOT, not a result (micro not balance-viable, BAL-001) ·
  jev: sheep end 8.0±7.4, wolf end 9.0±1.4, wolf extinct 0/5, sheep eaten 82.2±7.1; rules: sheep end 50.0±14.2, wolf end 0.8±0.8, wolf extinct 2/5, eaten 14.8±5.8; random: sheep end 0.2±0.4, wolf extinct 5/5, eaten 12.4±2.3 ·
  jev cost $0.448, 15821 decisions, 169 cached, 1129 s · `runs/pilot-jev-20261128/micro-jev-seed0-20261128T214438788646Z` on @AnesCenanovic · first live Jev vs baselines
- 2026-11-28 · session (Jev pilot, backlog item 20) · pack-hunters-jev, -rules, -random · patch 0.1.0, overrides none · dirty ·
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

- 2026-11-29 · balance session (worktree subagent, via runner) · micro · patch 0.1.1, overrides none (current-patch run) ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 0.0±0.0, sheep end 129.0±8.0, wolf extinct 5/5, sheep extinct 0/5, sheep eaten 15.2±4.8; random: wolf end 0.0±0.0, sheep end 0.0±0.0, wolf extinct 5/5, sheep extinct 5/5, eaten 12.4±2.3 ·
  `runs/20261129-balance-patch-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · micro~mech20 · patch 0.1.1, overrides (variant mech20, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 0.0±0.0, sheep end 0.0±0.0, wolf extinct 5/5, sheep extinct 5/5, eaten 446.2±34.2; random: wolf end 52.8±43.5, sheep end 44.0±89.5, wolf extinct 1/5, sheep extinct 1/5, eaten 809.8±248.7 ·
  `runs/20261129-balance-patch-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · micro~p020 · patch 0.1.1, overrides (variant p020, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 24.6±2.7, sheep end 77.2±16.7, wolf extinct 0/5, sheep extinct 0/5, eaten 437.6±56.1; random: wolf end 24.0±3.5, sheep end 78.2±10.5, extinct 0/5 both, eaten 392.8±38.9 ·
  `runs/20261129-balance-patch-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · micro~p020-se10 · patch 0.1.1, overrides (variant p020-se10, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 24.8±5.0, sheep end 64.6±25.2, extinct 0/5 both, eaten 403.4±67.1; random: wolf end 22.8±4.9, sheep end 78.8±22.9, extinct 0/5 both, eaten 333.2±97.5 ·
  `runs/20261129-balance-patch-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · micro~p020-gf07 · patch 0.1.1, overrides (variant p020-gf07, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 23.2±8.2, sheep end 79.8±27.2, extinct 0/5 both, eaten 425.6±39.8; random: wolf end 22.8±2.9, sheep end 79.4±13.2, extinct 0/5 both, eaten 414.2±21.6 ·
  `runs/20261129-balance-patch-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · micro~p020-reach1 · patch 0.1.1, overrides (variant p020-reach1, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 0.0±0.0, sheep end 0.0±0.0, wolf extinct 5/5, sheep extinct 5/5, eaten 122.6±11.1; random: wolf end 13.4±12.7, sheep end 47.4±48.2, wolf extinct 1/5, sheep extinct 0/5, eaten 261.2±86.5 ·
  `runs/20261129-balance-patch-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · micro~herd · patch 0.1.1, overrides (variant herd, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 14.0±9.3, sheep end 99.8±16.5, extinct 0/5 both, eaten 226.2±102.1; random: wolf end 15.0±8.0, sheep end 96.0±26.5, extinct 0/5 both, eaten 253.0±77.0 ·
  `runs/20261129-balance-patch-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · micro~herd-reach1 · patch 0.1.1, overrides (variant herd-reach1, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 0.8±1.8, sheep end 0.0±0.0, wolf extinct 4/5, sheep extinct 5/5, eaten 188.8±103.6; random: wolf end 11.4±7.5, sheep end 44.8±29.9, wolf extinct 1/5, sheep extinct 1/5, eaten 262.8±46.8 ·
  `runs/20261129-balance-patch-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · pack-hunters · patch 0.1.1, overrides none (current-patch run) ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 0.0±0.0, sheep end 0.2±0.4, wolf extinct 5/5, sheep extinct 4/5, eaten 1.4±0.9; random: wolf end 0.0, sheep end 0.0, extinct 5/5 both, eaten 1.6±1.1 ·
  `runs/20261129-balance-pack-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · pack-hunters~pk020 · patch 0.1.1, overrides (variant pk020, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 0.0±0.0, sheep end 70.4±12.9, wolf extinct 5/5, sheep extinct 0/5, eaten 3.4±2.5; random: wolf end 0.0, sheep end 43.4±15.7, wolf extinct 5/5, sheep extinct 0/5, eaten 2.2±2.4 ·
  `runs/20261129-balance-pack-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · pack-hunters~pk020-reach1 · patch 0.1.1, overrides (variant pk020-reach1, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 0.0±0.0, sheep end 67.4±12.9, wolf extinct 5/5, sheep extinct 0/5, eaten 13.2±3.6; random: wolf end 0.0, sheep end 45.2±6.9, wolf extinct 5/5, sheep extinct 0/5, eaten 10.8±2.6 ·
  `runs/20261129-balance-pack-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · pack-share · patch 0.1.1, overrides none (current-patch run) ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 0.0±0.0, sheep end 0.0±0.0, extinct 5/5 both, eaten 1.0±1.2; random: wolf end 0.0, sheep end 0.0, extinct 5/5 both, eaten 1.0±1.2 ·
  `runs/20261129-balance-pack-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · pack-share~pk020 · patch 0.1.1, overrides (variant pk020, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 0.0±0.0, sheep end 69.6±9.5, wolf extinct 5/5, sheep extinct 0/5, eaten 4.4±3.2; random: wolf end 0.0, sheep end 44.2±18.1, wolf extinct 5/5, sheep extinct 0/5, eaten 1.2±1.1 ·
  `runs/20261129-balance-pack-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-11-29 · balance session (worktree subagent, via runner) · pack-share~pk020-reach1 · patch 0.1.1, overrides (variant pk020-reach1, inline) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 300 steps ·
  rules: wolf end 0.0±0.0, sheep end 69.0±7.9, wolf extinct 5/5, sheep extinct 0/5, eaten 13.8±3.1; random: wolf end 0.0, sheep end 45.0±19.5, wolf extinct 5/5, sheep extinct 0/5, eaten 10.6±4.2 ·
  `runs/20261129-balance-pack-0-2-0/` on @AnesCenanovic · BAL-006/001/002/004/005 patch 0.2.0 candidate
- 2026-12-04 · balance session (worktree subagent, via runner) · micro · patch 1.0.0, overrides none (current-patch run) ·
  rules-0.4.0/default@31968a5b, both species · seeds 0–4, 100 steps ·
  rules: sheep end 91.6±7.3, wolf end 20.4±5.0, extinct 0/5 both, sheep eaten 114.4±24.8, starved 72.4±18.0 ·
  `runs/20261204-balance-retire-pack-worlds/` on @AnesCenanovic · baseline before deleting pack-world law code
- 2026-12-04 · balance session (worktree subagent, via runner) · herd · patch 1.0.0, overrides none (current-patch run) ·
  rules-0.4.0/default@31968a5b, both species · seeds 0–4, 100 steps ·
  rules: sheep end 96.0±13.1, wolf end 11.6±4.3, extinct 0/5 both, sheep eaten 67.2±14.8, starved 102.0±13.3 ·
  `runs/20261204-balance-retire-pack-worlds/` on @AnesCenanovic · baseline before deleting pack-world law code
- 2026-12-04 · balance session (worktree subagent, via runner) · micro · patch 1.0.0, overrides none (current-patch run) ·
  rules-0.4.0/default@31968a5b, both species · seeds 0–4, 100 steps ·
  rules: sheep end 91.6±7.3, wolf end 20.4±5.0, extinct 0/5 both, sheep eaten 114.4±24.8, starved 72.4±18.0 ·
  `runs/20261204-balance-retire-pack-worlds-after/` on @AnesCenanovic · after deleting pack-world law code: must match the baseline (it does, identical)
- 2026-12-04 · balance session (worktree subagent, via runner) · herd · patch 1.0.0, overrides none (current-patch run) ·
  rules-0.4.0/default@31968a5b, both species · seeds 0–4, 100 steps ·
  rules: sheep end 96.0±13.1, wolf end 11.6±4.3, extinct 0/5 both, sheep eaten 67.2±14.8, starved 102.0±13.3 ·
  `runs/20261204-balance-retire-pack-worlds-after/` on @AnesCenanovic · after deleting pack-world law code: must match the baseline (it does, identical)
- 2026-12-04 · user session (via runner) · micro · patch 1.0.2, overrides none (current-patch run) ·
  jev typesafe/jev-1.13/default@b368ea47, both species · seed 0 only (try batch, 1 seed: a lead, not a finding), 100 steps ·
  jev: sheep end 106 (min 60, peak 158), wolf end 11 (min 8, peak 12), extinct 0/1 both, sheep eaten 79, starved 109, wolf starved 8; Jev usage 13242 decisions, 13197 requests, 40 cached, cost $0.4268, 357 s ·
  `runs/20261204-try-micro-jev/` on @AnesCenanovic · first look at Jev playing micro before deciding on the 5-seed micro-jev catalogue run
- 2026-12-04 · user session (via runner) · micro · patch 1.0.2, overrides none (current-patch run; dirty=True, uncommitted code) ·
  rules-0.4.0/default@31968a5b, both species · seeds 0–4 (try batch), 500 steps ·
  rules: sheep end 73.4±18.4 (min 40.8±10.8, peak 138.4±15.5), wolf end 31.6±5.4 (min 9.2±2.0, peak 36.0±2.4), extinct 0/5 both, sheep eaten 796.0±64.0, sheep starved 235.6±66.7, wolf starved 99.0±11.8; sheep_peaks 2.2±0.45, wolf_peaks 2.2±0.84, cycle_period 225.5 (4 of 5 runs), spectral_purity 0.56±0.15, lv_r2 0.02±0.01 ·
  `runs/20261204-try-micro-rules-500/` on @AnesCenanovic · do the rules-brain waves in a 500-step live view repeat, damp out or end in extinction; do cycle metrics read them
- 2026-12-05 · session (via runner) · SMOKE RUN, not an experiment · micro · patch 1.0.1, overrides none, dirty True (uncommitted decider-brain branch work), so NOT a current-patch run ·
  decider Mapika/decider-2b@7614a6c7 /default@c4a31784, both species, local GPU (RTX 4050 Laptop, cuda bf16) · seed 0 only, 20 steps ·
  completed; 1779 decisions, latency_s mean 0.135 / p95 0.136 per decision; sheep 60→97, wolf 12→5 (7 starved), 7 sheep eaten; peak GPU memory 5345 MiB (nvidia-smi) ·
  `runs/20261205-try-decider-local/` on @fcrncalo1 · smoke run: decider brain on the local GPU (item 40)
- 2026-12-04 · balance session (worktree subagent) · baseline (new world, not yet in the 1.0.2 lock) · patch 1.0.2 + unshipped baseline, overrides none ·
  rules-0.4.0/default@31968a5b, both species · seeds 0–2 (try batch, 3 seeds: a lead, not a finding), 500 steps ·
  rules: sheep end 116.7±6.4 (min 57.0±1.0, peak 149.3±9.1), wolf extinct 3/3 (steps 65, 200, 215), wolf births 0, sheep eaten 29.3±16.9, sheep starved 284.7±7.1, sheep disease 246.0±2.0 ·
  `runs/20261204-try-baseline/` (in the balance worktree) on @AnesCenanovic · first look at baseline's starting numbers (herd_odds, needs_mate, contagious)
- 2026-12-04 · balance session (worktree subagent) · baseline (new world, not yet in the 1.0.2 lock) · patch 1.0.2 + unshipped baseline, overrides none ·
  random-1.0.0/default@44136fa3, both species · seeds 0–2 (try batch, 3 seeds: a lead, not a finding), 500 steps ·
  random: sheep end 107.3±11.0 (min 53.7±1.2, peak 130.3±1.5), wolf end 0.7±0.6, wolf extinct 1/3 (step 314), wolf births 0, sheep eaten 69.3±12.1, sheep starved 306.3±22.7, sheep disease 216.0±6.1 ·
  `runs/20261204-try-baseline/` (in the balance worktree) on @AnesCenanovic · first look at baseline's starting numbers (herd_odds, needs_mate, contagious)
- 2026-12-06 · balance session (worktree subagent) · baseline (new world, not yet in the 1.0.2 lock; mates in sight, disease 0.0001/0.0002, wolves 24 / start 40 / gain 20 / threshold 30) · patch 1.0.2 + unshipped baseline, overrides none ·
  rules-0.4.0/default@31968a5b, both species · seeds 0–2 (try batch, 3 seeds: a lead, not a finding), 500 steps ·
  rules: sheep end 92.0±33.6 (min 46.0±9.0), wolf end 16.7±9.5 (min 9.7±5.1), extinct 0/3 both, wolf births 99.3±32.6, sheep eaten 446.3±101.3, starved 382.7±31.9, disease 25.7±5.0 (~3% of sheep deaths) ·
  `runs/20261206-try-baseline-2/` (in the balance worktree) on @AnesCenanovic · viability check of the chosen baseline numbers
- 2026-12-06 · balance session (worktree subagent) · baseline (same numbers as above) · patch 1.0.2 + unshipped baseline, overrides none ·
  random-1.0.0/default@44136fa3, both species · seeds 0–2 (try batch, 3 seeds: a lead, not a finding), 500 steps ·
  random: sheep end 99.3±7.6 (min 54.3±5.0), wolf end 20.3±8.1 (min 8.0±1.0), extinct 0/3 both, wolf births 87.0±8.5, sheep eaten 400.0±30.1, starved 337.0±31.2, disease 23.0±2.6 (~3% of sheep deaths) ·
  `runs/20261206-try-baseline-2/` (in the balance worktree) on @AnesCenanovic · viability check of the chosen baseline numbers
- 2026-12-06 · balance session (worktree subagent) · baseline (disease 0.0005 + 0.00025 per neighbour, otherwise as try-baseline-2; shipped as 1.0.3 right after) · patch 1.0.2 + unshipped baseline, overrides none ·
  rules-0.4.0/default@31968a5b, both species · seeds 0–4, 500 steps ·
  rules: sheep end 115.6±12.2 (min 56.8±2.3), wolf end 8.6±2.5 (min 6.0±1.6), extinct 0/5 both, wolf births 67.0±10.3, sheep eaten 345.0±41.3, starved 427.0±17.9, disease 49.6±8.5 (~6% of sheep deaths) ·
  `runs/20261206-try-baseline-3/` (in the balance worktree) on @AnesCenanovic · viability recheck with the user's disease numbers before shipping baseline
- 2026-12-06 · balance session (worktree subagent) · baseline (same numbers as above) · patch 1.0.2 + unshipped baseline, overrides none ·
  random-1.0.0/default@44136fa3, both species · seeds 0–4, 500 steps ·
  random: sheep end 105.4±10.6 (min 55.8±4.4), wolf end 14.8±5.1 (min 9.6±2.9), extinct 0/5 both, wolf births 85.0±10.5, sheep eaten 427.4±67.1, starved 307.2±31.5, disease 42.0±8.1 (~5% of sheep deaths) ·
  `runs/20261206-try-baseline-3/` (in the balance worktree) on @AnesCenanovic · viability recheck with the user's disease numbers before shipping baseline
- 2026-12-04 · user session (via runner) · micro~flat50 and herd~base50, rules and random groups · patch 1.0.2, overrides (variants flat50: wolf predation_success 0.5, group_odds, group_effect 0; base50: wolf predation_success 0.5) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4 (try batch), 500 steps ·
  wolves went extinct in 17 of 20 seeds: all 5 in three setups, 2 of 5 in micro~flat50 random (3 seeds keep 2-5 wolves at 500); sheep never extinct. wolf end: micro rules 0.0, micro random 2.2±2.3, herd rules 0.0, herd random 0.0; sheep end 125.0±3.9 / 123.6±4.2 / 126.4±2.2 / 119.6±10.7; sheep eaten 42.2±33.2 / 109.8±66.9 / 18.2±12.4 / 25.6±13.7; wolf extinction step (rules) micro 110-373 (mean 173.6), herd 50-207 (mean 118.2) ·
  `runs/20261204-try-kill50/` on @AnesCenanovic · does grouping pay in herd at a 50% base kill chance, are both worlds viable (no: wolves die out)
- 2026-12-06 · user session (via runner) · baseline, Jev both species · patch 1.0.3, overrides none, dirty False · FAILED at step 205/500 (meta status failed) ·
  jev typesafe/jev-1.13/default@b368ea47, both species · seed 0, 500 steps planned (1-seed try) ·
  OpenRouter returned HTTP 403 "Key limit exceeded (daily limit), $1.00 of $1.00 used, resets 2026-12-07T00:00Z" after 26279 decisions (26259 requests, 16 cached), $1.003, 690 s wall; no end-of-run numbers, partial ledger/decisions only · jev 26259 req, $1.00 ·
  `runs/20261206-try-baseline-jev/` on @AnesCenanovic · first look at Jev on the baseline world, 1 seed before deciding on 5; stopped by the per-key $1/day cap, not retried
- 2026-12-06 · user session (via runner) · baseline, Jev both species · patch 1.0.3, overrides none, dirty False (code from branch run-world-seed a9fbe36, which adds run_world.py --seed) ·
  jev typesafe/jev-1.13/default@b368ea47, both species · seed 1 (1-seed try: a lead, not a finding), 500 steps, complete ·
  jev: sheep end 108 (min 58, peak 137), wolf end 27 (min 23, peak 49), extinct 0/1 both, sheep births 1163, wolf births 261, sheep eaten 894, starved 122, disease 39, wolf starved 224, disease 10; 893 kills, 70% in packs; 1019.6 s wall (17 min incl. startup) · jev 63786 req (63999 decisions, 196 cached), $2.44 ·
  `runs/20261206-try-baseline-jev/baseline_jev_500st_s1` on @AnesCenanovic · retry of seed 0 after the key limit stopped it at step 205; the $1/day cap did not block this run
- 2026-12-14 · user session (via runner) · PARTIAL BATCH, 3 of 5 planned seeds (below MIN_SEEDS=5): a lead, not a result · baseline, decider+LoRA both species · patch 1.0.3, overrides none, dirty False (commit e11253e) ·
  decider Mapika/decider-2b@7614a6c7+lora-92b8a0d46dfa /lora-jev-baseline-v1@12dca1aa (rank 64, alpha 128, adapter trained on 10k Jev baseline rows), both species · seeds 0-2, 500 steps, all complete; seed 3 was started, the user stopped the sweep, and its folder was deleted ·
  sheep end 58.3±49.8 (min 25.7±25.5, peak 139.0±35.0), wolf end 25.3±22.1 (min 11.3±10.6, peak 61.7±9.2); per seed (sheep end/min/peak, wolf end/min/peak): s0 1/1/105, 0/0/67; s1 91/52/137, 35/21/51; s2 83/24/175, 41/13/67; wolf extinct 1/3 (s0 step 340), sheep extinct 0/3; sheep eaten 784.3±261.0 (485, 904, 964), sheep starved 90.0±64.1, wolf starved 194.3±37.2; stay share sheep 0.056±0.003, wolf 0.154±0.050; position excess sheep last +0.018±0.001, wolf first +0.023±0.004 (others within ±0.003); latency p50 0.162 s, p95 0.165 s per decision, 6.1 decisions/s, ~66 min wall per seed (~17.7 s/step) ·
  s0: wolves overshot (peak 67), sheep eaten down to 1 by step 220, wolves starved out at step 340, the lone sheep cannot breed. s1 coexisted to 500 (sheep 91, wolves 35). Like-for-like caveat on the comparison: Jev s1 (`runs/20261206-try-baseline-jev`, patch 1.0.3 but made before perception changes #42 and tie-break #50): sheep end 108 (min 58, peak 137), wolf end 27 (min 23, peak 49), stay share 0.065/0.107; LoRA s1: sheep 91 (52, 137), wolf 35 (21, 51), stay 0.053/0.112. One seed each, different code: not a comparison of results. The stopped base-Decider run (`runs/20261212-try-decider-baseline`, seed 1, status running, only ~128 steps) had stay share 0.45 sheep / 0.60 wolf, wolves down to 1 and only 25 sheep eaten by step 128, vs LoRA stay 0.05/0.11; the base run predates #50 too ·
  Windows RTX 3060 12 GB, float16, batch_size 16; flash-linear-attention Triton kernels unavailable on Windows (no triton), so transformers used the slow reference PyTorch gated-delta-rule path (likely the main cause of the ~17.7 s/step; not measured); no Jev usage, no cost ·
  `runs/20261214-eval-decider-lora/` on @AnesCenanovic · eval of the trained student on baseline, vs Jev and the base model; stopped at seed 2 by the user
- 2026-12-16 · balance session (worktree subagent, BAL-010) · islands (new world, not yet in the 1.0.3 lock), rules and random groups side by side · patch 1.0.3 + unshipped islands, overrides none, dirty False ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 500 steps ·
  rules: sheep end 109.2±4.3 (min 56.6±14.5, peak 176.0±22.8), wolf end 1.6±1.3 (min 1.4±0.9, peak 43.0±1.7), extinct 0/5 both, wolf births 22.6±8.0, sheep eaten 109.4±41.8, starved 734.6±13.6, disease 52.8±4.5, wolf starved 50.2±7.8 ·
  random: sheep end 127.2±9.2 (min 62.6±10.4, peak 163.2±7.3), wolf end 1.0±0.7 (min 1.0±0.7, peak 41.4±1.7), wolf extinct 1/5 (s2, step 120), sheep extinct 0/5, wolf births 17.4±5.9, sheep eaten 70.0±38.9, starved 739.0±20.9, disease 58.6±5.8, wolf starved 46.6±4.9 · 256 s wall for both sets ·
  `runs/20261216-balance-islands-start/` on @AnesCenanovic · BAL-010: first viability sweep of the new world islands
- 2026-12-16 · balance session (worktree subagent, BAL-010) · islands~gain25 (new world, not yet in the 1.0.3 lock), rules and random groups side by side · patch 1.0.3 + unshipped islands, overrides wolf energy_gain 25 (variant gain25), dirty False · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 500 steps ·
  rules: sheep end 106.0±9.9 (min 55.2±10.0, peak 170.6±22.4), wolf end 10.2±6.5 (min 4.8±1.9, peak 43.0±1.7), extinct 0/5 both, wolf births 55.6±20.5, sheep eaten 231.8±54.6 ·
  random: sheep end 130.6±11.2 (min 67.2±9.5, peak 166.8±17.5), wolf end 9.6±11.7 (min 3.2±2.5, peak 41.6±1.9), extinct 0/5 both, wolf births 37.4±34.2, sheep eaten 144.8±127.5 ·
  three variants ran in parallel, ~303 s wall for all ·
  `runs/20261216-balance-islands-wolves/` on @AnesCenanovic · BAL-010: do wolves persist with more energy per kill or a higher start count
- 2026-12-16 · balance session (worktree subagent, BAL-010) · islands~gain30 (new world, not yet in the 1.0.3 lock), rules and random groups side by side · patch 1.0.3 + unshipped islands, overrides wolf energy_gain 30 (variant gain30), dirty False · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 500 steps ·
  rules: sheep end 82.8±41.5 (min 36.8±6.8, peak 158.4±12.7), wolf end 31.0±20.3 (min 13.8±5.0, peak 57.2±9.5), extinct 0/5 both, wolf births 220.4±39.0, sheep eaten 517.0±53.5 ·
  random: sheep end 110.4±14.8 (min 61.8±9.3, peak 167.6±19.8), wolf end 18.2±12.4 (min 6.4±3.9, peak 43.0±2.5), extinct 0/5 both, wolf births 94.0±72.9, sheep eaten 258.4±156.1 ·
  three variants ran in parallel, ~303 s wall for all ·
  `runs/20261216-balance-islands-wolves/` on @AnesCenanovic · BAL-010: do wolves persist with more energy per kill or a higher start count
- 2026-12-16 · balance session (worktree subagent, BAL-010) · islands~count45 (new world, not yet in the 1.0.3 lock), rules and random groups side by side · patch 1.0.3 + unshipped islands, overrides wolf count 45 (variant count45), dirty False · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 500 steps ·
  rules: sheep end 125.6±22.0 (min 45.8±24.0, peak 183.6±7.2), wolf end 2.0±1.6 (min 1.6±1.1, peak 62.8±2.6), wolf extinct 1/5 (s0, step 160), wolf births 27.4±6.7, sheep eaten 119.8±43.4 ·
  random: sheep end 135.0±10.7 (min 57.0±4.3, peak 169.4±8.8), wolf end 1.4±0.5 (min 1.4±0.5, peak 61.6±3.9), extinct 0/5 both, wolf births 19.2±3.3, sheep eaten 71.6±22.6 ·
  three variants ran in parallel, ~303 s wall for all ·
  `runs/20261216-balance-islands-wolves/` on @AnesCenanovic · BAL-010: do wolves persist with more energy per kill or a higher start count
- 2026-12-16 · balance session (worktree subagent, BAL-010) · islands~gain35 (new world, not yet in the 1.0.3 lock), rules and random groups side by side · patch 1.0.3 + unshipped islands, overrides wolf energy_gain 35 (variant gain35), dirty False · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 500 steps, all 10 runs status complete ·
  rules: sheep end 41.4±32.5 (min 16.6±16.5, peak 159.4±21.7), wolf end 36.8±27.0 (min 9.8±6.6, peak 66.6±4.6), wolf extinct 1/5 (s3, step 399; sheep left at 1 from s3, not extinct), wolf births 241.0±78.0, sheep eaten 443.2±132.0 ·
  random: sheep end 97.0±30.9 (min 54.8±4.8, peak 162.0±22.3), wolf end 33.6±22.0 (min 8.4±5.0, peak 57.2±10.3), extinct 0/5 both, wolf births 200.2±114.2, sheep eaten 386.0±191.2 ·
  two variants ran in parallel, ~276 s wall for both ·
  `runs/20261216-balance-islands-wolves/` on @AnesCenanovic · BAL-010: does gain30 have a safer neighbour for the wolf minimum
- 2026-12-16 · balance session (worktree subagent, BAL-010) · islands~gain30-breed25 (new world, not yet in the 1.0.3 lock), rules and random groups side by side · patch 1.0.3 + unshipped islands, overrides wolf energy_gain 30, breed_threshold 25 (variant gain30-breed25), dirty False · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 500 steps, all 10 runs status complete ·
  rules: sheep end 92.8±22.5 (min 41.8±23.8, peak 162.8±11.5), wolf end 21.0±15.2 (min 9.8±6.3, peak 56.8±11.0), extinct 0/5 both, wolf births 211.2±82.9, sheep eaten 440.0±156.0 ·
  random: sheep end 118.6±13.4 (min 61.8±7.9, peak 159.2±8.9), wolf end 24.8±15.6 (min 5.8±4.2, peak 45.8±1.3), extinct 0/5 both, wolf births 122.0±75.1, sheep eaten 290.2±141.6 ·
  two variants ran in parallel, ~276 s wall for both ·
  `runs/20261216-balance-islands-wolves/` on @AnesCenanovic · BAL-010: does gain30 have a safer neighbour for the wolf minimum
- 2026-12-16 · balance session (worktree subagent, BAL-010) · islands (final candidate: wolf energy_gain 30; new world, not yet in the 1.0.3 lock), rules and random groups · patch 1.0.3 + unshipped islands, overrides none, dirty False ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · fresh seeds 5–9 (none used while choosing the numbers), 500 steps, all 10 runs status complete ·
  rules: sheep end 92.6±44.8 (min 36.6±8.5, peak 169.8±14.8), wolf end 31.2±17.2 (min 9.4±5.3, peak 57.8±10.5; lowest 2 in s6), extinct 0/5 both, wolf births 202.0±37.6, sheep eaten 476.8±85.8 ·
  random: sheep end 86.2±14.3 (min 61.2±14.2, peak 166.6±13.2), wolf end 32.0±11.9 (min 5.6±2.7, peak 43.6±2.1; lowest 3 in s7), extinct 0/5 both, wolf births 111.4±53.0, sheep eaten 300.8±120.0 ·
  `runs/20261216-balance-islands-confirm/` on @AnesCenanovic · BAL-010: one check of the final numbers on fresh seeds
- 2026-12-16 · balance session (worktree subagent, BAL-010) · islands (same final candidate) · patch 1.0.3 + unshipped islands, overrides none, dirty False ·
  rules-0.4.0/default@31968a5b, both species · seed 0 (one run, for looking), 500 steps, complete · sheep end 76 (min 47, peak 149), wolf end 21 (min 19, peak 54) ·
  `runs/20261216-balance-islands-replay/islands_rules_500st_s0/replay.html` on @AnesCenanovic · BAL-010: replay of the final numbers
- 2026-12-16 · balance session (worktree subagent, BAL-010) · islands (accepted numbers: wolf energy_gain 30, wolf count 36, fair_diagonals on; shipped as 1.0.4 right after), rules and random groups · patch 1.0.3 + unshipped islands, overrides none, dirty False ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–9, 500 steps, all 20 runs status complete · neither species extinct in any run ·
  rules s0–4: sheep end 71.2±33.7 (min 37.0±16.3, peak 175.6±23.9), wolf end 34.0±19.0 (min 8.6±4.2, peak 54.4±6.7), wolf births 158.8±75.1, sheep eaten 401.6±142.9; s5–9: sheep end 78.6±36.3 (min 30.4±18.7, peak 169.6±19.9), wolf end 28.2±22.3 (min 8.0±3.7, peak 61.0±12.5), wolf births 182.8±66.2, sheep eaten 428.2±116.0; lowest sheep 13 (s9), lowest wolves 4 (s2, s9) ·
  random s0–4: sheep end 106.2±20.8 (min 67.2±5.4, peak 160.2±17.9), wolf end 25.2±7.2 (min 6.2±4.2, peak 52.0±6.7), wolf births 128.4±66.3, sheep eaten 319.2±143.7; s5–9: sheep end 113.0±22.9 (min 58.8±15.0, peak 162.0±9.6), wolf end 23.6±15.2 (min 7.2±4.2, peak 50.8±1.1), wolf births 155.0±82.0, sheep eaten 373.6±182.3; lowest sheep 38 (s9), lowest wolves 2 (s1; s5, which also ends with 2) ·
  `runs/20261216-balance-islands-final/` on @AnesCenanovic · BAL-010: the accepted numbers, checked before shipping
- 2026-12-16 · balance session (worktree subagent, BAL-010) · islands (wolf count back to 31, the user's choice; energy_gain 30, fair_diagonals on), rules only · patch 1.0.4 as first written locally (36 wolves, never merged) + this one change; 1.0.4 was then re-shipped with exactly these numbers · overrides none, dirty False ·
  rules-0.4.0/default@31968a5b, both species · seeds 0–4, 500 steps, all 5 runs status complete ·
  rules: sheep end 84.4±28.0 (min 48.2±11.4, peak 154.6±9.0), wolf end 37.6±12.1 (min 11.2±4.0, peak 50.4±6.8), extinct 0/5 both, wolf births 177.2±57.1, sheep eaten 444.8±98.1 · random not run on this exact combination, by the user's choice ·
  `runs/20261216-balance-islands-31/` (replay.html in seed 0) on @AnesCenanovic · BAL-010: check of the shipped numbers
- 2026-12-16 · user session via runner · `runs/20261216-try-islands-jev/` on @AnesCenanovic · islands (1.0.4 numbers), jev group · patch 1.0.4, overrides none, dirty False ·
  jev typesafe/jev-1.13/default@c3896924, both species · seed 0 (one run, a lead, not a finding), 500 steps asked, ended at step 433 (wolves extinct), status complete ·
  sheep start 79, min 0 (step 359, extinct), peak 136 (step 241); wolf start 31, min 0 (step 433, extinct), peak 78 (step 138); wolf births 320 (the 31 starting wolves not counted), sheep eaten 604 (sheep starved 145, disease 26; wolves starved 328, disease 23) · stay share sheep 0.12, wolf 0.22 (rules s0: 0.13, 0.15) · rules s0 on the same map: sheep 79 to min 49 / peak 152 / end 63, wolf 31 to min 15 / peak 51 / end 38 ·
  usage: 39752 decisions, 39748 requests, 0 cached, $1.96, 668 s wall · the direction facts were in the briefing; the rules comparison (`runs/20261216-balance-islands-31/`) predates them ·
  why: first look at Jev on islands, with the two direction facts in the briefing
- 2026-12-17 · user session via runner · islands~g32-pack05 · patch 1.0.4, overrides (variant g32-pack05: grid 32x32, laws.group_effect 0.05 = BAL-011 proposal) · NOT a current-patch run ·
  jev=typesafe/jev-1.13/default@c3896924 both species · seed 0 only, 500 steps · 1 seed, a lead not a finding ·
  complete; no extinction: sheep 79 start, min 24 (step 336), peak 177 (402), end 64; wolf 31 start, min 20 (398), peak 90 (288), end 43; sheep eaten 835, starved 339, disease 38; wolf starved 358, disease 27; pack_kill_share 0.72, 3 sheep peaks / 2 wolf peaks ·
  jev 61324 req, $3.031, 978 s · `runs/20261217-try-islands-32-jev/` on @AnesCenanovic · one Jev seed on the BAL-011 proposal after the 1.0.4 Jev run collapsed (sheep extinct step 359, wolves 433)
- 2026-12-17 · balance session (worktree subagent, BAL-011) · islands~g32-pack05 (grid 30x30 -> 32x32, laws.group_effect 0.1 -> 0.05, the user's request), rules and random groups side by side · patch 1.0.4, overrides grid 32x32, group_effect 0.05 (variant g32-pack05), dirty True (only the uncommitted BAL-011 queue entry) · NOT a current-patch run ·
  rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 500 steps, all 10 runs status complete ·
  rules: sheep end 100.0±37.6 (min 45.8±23.5, peak 185.6±16.7), wolf end 36.2±23.5 (min 10.2±5.1, peak 61.8±12.1), extinct 0/5 both, wolf births 181.0±74.3, sheep eaten 459.6±141.5; lowest sheep 15 (s3), lowest wolves 4 (s3, ends 4) ·
  random: sheep end 124.8±32.2 (min 70.0±9.7, peak 176.0±16.8), wolf end 30.4±19.8 (min 6.6±3.6, peak 46.8±7.2), extinct 0/5 both, wolf births 134.0±75.7, sheep eaten 349.8±169.2; lowest wolves 3 (s3, ends 3) ·
  `runs/20261217-balance-islands-32/` (made in the balance-islands-32 worktree, copied to the main checkout) (replay.html in rules seed 0) on @AnesCenanovic · BAL-011: after the Jev collapse, the user's 32x32 grid and weaker pack bonus
- 2026-12-17 · user session (Colab T4, notebook `run_decider_world.ipynb`) · islands, decider group · patch 1.0.5, overrides none ·
  decider Mapika/decider-2b@7614a6c7+lora-6dddc6c53f94 / lora-jev-baseline-v1@12dca1aa, both species (adapter trained on baseline Jev rows, never on islands) · seed 0 only, 500 steps asked, stopped by hand after step 222 (~48 s per step; meta.json on Drive kept no stopped status) · 1 seed, a lead not a finding ·
  steps 0–222, no extinction: sheep 79 start, low 78 (step 1), peak 144 (step 60), 82 at step 222; wolf 31 start, low 18 (step 40), peak 39 (step 10), 22 at step 222; sheep eaten 165, starved 267, disease 24; wolf births 70, starved 75, disease 4; pack_kill_share 0.34, wolves per kill 1.64, sheep cohesion 1.67 ·
  same steps 0–222 of the Jev run on this map and seed (`runs/20261217-try-islands-32-jev/`): wolves 68 at step 222, sheep eaten 365, starved 177, pack_kill_share 0.72, wolves per kill 2.81, sheep cohesion 2.61; rules s0 (`runs/20261217-balance-islands-32/`): wolves 19, sheep eaten 183, pack_kill_share 0.41 · the decider behaves closer to rules than to Jev here ·
  no API cost · run folder on Google Drive `MPVI/herdmind-lora/runs/20261217-try-decider-lora-islands/`, ledger and events copied to `runs/20261217-try-decider-lora-islands/` on @AnesCenanovic (decisions.jsonl, 23.7 MB, only on Drive) · why: does the baseline adapter adapt to islands untrained
- 2026-12-18 · user session via runner · `runs/20261218-eval-islands-final/` on @AnesCenanovic · islands, jev / rules / random groups (`--compare random rules jev`) · patch 1.0.5 (declared final), overrides none, dirty False · current-patch run ·
  jev typesafe/jev-1.13/default@c3896924 / rules-0.4.0/default@31968a5b / random-1.0.0/default@44136fa3, both species · seeds 0–4, 500 steps, all 15 runs status complete (runs continue to step 500 after an extinction) ·
  jev: sheep end 54.8±56.6 (min 8.8±10.7, peak 145.8±20.5), wolf end 14.2±17.8 (min 8.4±8.8, peak 94.8±18.1), both species extinct in 2/5 (s3: sheep step 226, wolves 296; s4: sheep 337, wolves 402), sheep eaten 680.0±207.6, wolf births 347.0±91.4, wolf starved 345.2±76.5, pack_kill_share 0.74±0.03, wolves per kill 2.95±0.16, sheep cohesion 2.52±0.15 ·
  rules: sheep end 100.0±37.6 (min 45.8±23.5, peak 185.6±16.7), wolf end 36.2±23.5 (min 10.2±5.1, peak 61.8±12.1), extinct 0/5 both, sheep eaten 459.6±141.5, wolf births 181.0±74.3, pack_kill_share 0.40±0.10, sheep cohesion 1.58±0.23 ·
  random: sheep end 124.8±32.2 (min 70.0±9.7, peak 176.0±16.8), wolf end 30.4±19.8 (min 6.6±3.6, peak 46.8±7.2), extinct 0/5 both, sheep eaten 349.8±169.2, wolf births 134.0±75.7, pack_kill_share 0.31±0.06, sheep cohesion 1.25±0.08 · rules and random match the BAL-011 g32-pack05 runs number for number (same numbers, now the 1.0.5 patch) ·
  usage jev: 233610 decisions, 172277 requests, 61325 cached, $8.51 total (s0 $0 fully cached from `runs/20261217-try-islands-32-jev/`, paid there $3.03; s1 $2.64, s2 $2.95, s3 $1.36, s4 $1.56), jev wall 46.8 min (s0 1 min, s1 14.5, s2 15.3, s3 7.4, s4 8.4) ·
  why: patch 1.0.5 declared final: 5-seed islands comparison of jev, rules and random
- 2026-12-19/20 · user session via runner · islands, decider group (trained) vs the Jev group of `runs/20261218-eval-islands-final/` · patch 1.0.5, overrides none, dirty False (current-patch runs) ·
  decider Mapika/decider-2b@7614a6c7+lora-225853439e7d+gguf-c3194a1dc3f0 / lora-jev-islands-v1@9861bc51, both species, llama.cpp Q8_0 on the 6 GB GPU · seeds 0–4 (0–3 started 12-19, 4 on 12-20), 500 steps, all 5 runs status complete · jev: seeds 0–4 of the 12-18 batch ·
  decider: sheep end 67.4±63.2 (min 8.4±8.5, peak 162.0±56.3), wolf end 10.8±18.7 (min 4.0±4.6, peak 79.8±11.8); sheep extinct 2/5 (s2 step 194, s3 step 247), wolves extinct 2/5 (s2 step 243, s3 step 316); coexistence 388.2±154.2 steps; sheep eaten 493.8±200.0, starved 303.8±223.6, disease 29.8±15.9; wolf starved 246.0±88.0, disease 17.0±7.3; wolf births 242.8±99.0; pack_kill_share 0.66±0.05 ·
  jev: sheep end 54.8±56.6 (min 8.8±10.7, peak 145.8±20.5), wolf end 14.2±17.8 (min 8.4±8.8, peak 94.8±18.1); sheep extinct 2/5 (s3 step 226, s4 step 337), wolves extinct 2/5 (s3 step 296, s4 step 402); coexistence 412.6±126.0 steps; sheep eaten 680.0±207.6, starved 180.0±103.2, disease 24.6±12.8; wolf starved 345.2±76.5, disease 18.6±6.3; wolf births 347.0±91.4; pack_kill_share 0.74±0.03 ·
  decision latency p50 per uncached decision: decider 0.126±0.001 s (p95 0.128 s), jev 0.207±0.002 s (p95 0.290 s); world throughput decider 7.9±0.1 decisions/s · decider wall per seed s0 7329 s, s1 7246 s, s2 2715 s, s3 3101 s, s4 7454 s (decisions/throughput; the two double-extinction seeds are short) · no API cost ·
  `runs/20261219-eval-islands-decider-lora/` (all 5 seeds; seed 4 ran on 12-20 and was moved in, its batch name updated) on @fcrncalo1, zipped for Google Drive · why: trained Decider vs Jev's 5 islands seeds
- 2026-12-21 · user session via runner · islands, random and rules groups (the baselines beside the Jev batch `runs/20261218-eval-islands-final/` and the trained-Decider batch `runs/20261219-eval-islands-decider-lora/`) · patch 1.0.5, overrides none, dirty False (current-patch runs) ·
  random-1.0.0/default@44136fa3, both species / rules-0.4.0/default@31968a5b, both species · seeds 0–4, 500 steps, all 10 runs status complete ·
  random: sheep end 124.8±32.2 (min 70.0±9.7, peak 176.0±16.8), wolf end 30.4±19.8 (min 6.6±3.6, peak 46.8±7.2); extinct 0/5 both; coexistence 500.0±0.0 steps; sheep eaten 349.8±169.2, starved 603.2±120.8, disease 55.8±7.2; wolf starved 125.8±52.6, disease 8.8±4.9; wolf births 134.0±75.7; pack_kill_share 0.31±0.06 ·
  rules: sheep end 100.0±37.6 (min 45.8±23.5, peak 185.6±16.7), wolf end 36.2±23.5 (min 10.2±5.1, peak 61.8±12.1); extinct 0/5 both; coexistence 500.0±0.0 steps; sheep eaten 459.6±141.5, starved 600.2±117.8, disease 49.8±7.0; wolf starved 167.4±76.8, disease 8.4±1.1; wolf births 181.0±74.3; pack_kill_share 0.40±0.10 ·
  decisions per seed: random 73698±1660, rules 68686±4240; no network, no API cost · means equal the 12-17 batch `runs/20261217-balance-islands-32/` (1.0.4 variant g32-pack05), which the 1.0.5 numbers reproduce, and the rules and random groups of the 12-18 batch (entry above; only its Jev runs were in the Drive zip used here, so this repeats them) ·
  `runs/20261221-eval-islands-baselines/` (replay.html in seed 0 of each group) on @fcrncalo1 · why: random and rules for the 4-brain comparison on the poster
