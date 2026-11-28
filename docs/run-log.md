# Run log

One line per run or sweep worth keeping, so everyone sees what was run without the
run folders (those stay local in `runs/`, gitignored). Kept by the `runner` agent
(`.claude/agents/runner.md`); newest at the bottom.

A run is a **current-patch run** only if `overrides` is `none` and `dirty` is false.
Anything else is marked so in the line.

**Format**

```
- <date> · <who / agent> · <world>[-<label>] · patch <version>[ +overrides <yaml-inline>] ·
  <brain@version/profile@hash per species> · seeds <list>, <steps> steps[ · dirty] ·
  <headline: wolves end, sheep end, wolf extinct k/n, ...> · <first run folder name> · <why / BAL ref>
```

---

- 2026-11-28 · balance session · micro, micro-{wolf-fix,sheep-fix,both,both-300} · patch 0.1.0 (pre-tracking) ·
  rules-0.2.0 both species · seeds 0–4, 100/300 steps · see BAL-001 table: wolves extinct 2/5 baseline,
  4/5 for "both" over 300 steps · `runs/balance-20261128/` · BAL-001, BAL-002
