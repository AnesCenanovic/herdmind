# App UI design

The design for the herdmind app lives on one Claude Design canvas:
https://claude.ai/artifact/KPXQ7PwpP3TNTMdMdQfmTB

The app is one local app that replaces the live viewer (`demo/live.py` + `plots/replay.html`).
It has a library of past runs, batch and run pages, a world builder for every world number,
and live or replayed runs. There are no accounts and no database: the app reads `runs/` and
`configs/` from disk. Every screen is drawn from real run data.

## Canvas pages

| Page | What is on it |
|---|---|
| Overview | screen list with links, colours and fonts, decisions, where each screen gets its data, open items |
| Look & feel | logo, type, panels, ground tiles, sprites; `WorldMap` (map, legend, sprites) |
| Screens | Title, Library (cards / table), Batch details, Run details, World builder, Run (live / replay) |
| Guides | the "?" pages: run purposes, world presets, brains |
| Components | `AppHeader`, `RunMap`, `AnimalPanel`, `RunCharts`, `Sparkline`, `StartMap` |

The screens link to each other: open one full size and click through.

## Screenshots

Taken from the canvas on 2026-12-19, at 1440 px wide. The canvas is the source of truth: retake these if it changes.

| | |
|---|---|
| [Look & feel](ui-design/00-look-and-feel.png) | [Title](ui-design/01-title.png) |
| [Library · cards](ui-design/02a-library-cards.png) | [Library · table](ui-design/02b-library-table.png) |
| [Batch details](ui-design/03-batch-details.png) | [Run details](ui-design/04-run-details.png) |
| [World builder](ui-design/05-world-builder.png) | [Run · live](ui-design/06a-run-live.png) |
| [Run · replay](ui-design/06b-run-replay.png) | |

## Rules the design keeps

- Custom worlds are saved to gitignored `configs/local/` as variants. The UI never writes
  `configs/*.yaml`, because those files belong to balance sessions.
- The patch is frozen at 1.0.5. The UI has no patch features; the version shows only in the
  header and on the title screen.
- Lamb and pup sprites show for the first 10 steps after birth. This is a rule of the viewer
  alone, because the world has no age.

## Open before building

- World builder behaviour: how a variant is named and saved, how changed numbers are marked,
  and what happens when a preset changes in a new patch.
- Runs started from the app ("Run 5 seeds") and the rule that runs go through the `runner`
  agent into `docs/run-log.md`: decide whether app runs are logged, or count as looking-only
  runs like catalogue `demo` batches.
- Brain tuning in the UI (random skews, rules numbers, extra goal text): left out for now.
- Logo and poster in this look.
