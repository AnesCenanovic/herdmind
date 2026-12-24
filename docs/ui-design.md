# App UI design

The design for the herdmind app lives on one Claude Design canvas:
https://claude.ai/artifact/KPXQ7PwpP3TNTMdMdQfmTB. The screenshots below show it for anyone
without access.

The app runs on your own machine and brings the live viewer (`demo/live.py`) and the replay
page together. It has a library of past runs, batch and run pages, a world builder for every world number,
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

Taken from the canvas on 2026-12-19, at 1440 px wide.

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

## As built

The app is `src/herdmind/app/` (server, library, worlds, jobs) with the page in
`app/static/`; start it with `uv run python scripts/app.py`. Decisions made while building
it:

- A variant is saved by name to `configs/local/variants/<name>.yaml`, the overrides file
  `sweep.py --variant` reads, with a first line `# world: <base>`. The builder marks changed
  numbers and lists them under the map.
- Batches started from the app are `demo` batches, for looking like catalogue runs, and are
  not logged in `docs/run-log.md`. A batch with changed numbers must run a saved variant.
  Each batch records the `sweep.py` command that redoes it.
- A brain whose profile has `max_cost_usd` (today `jev` and `clef`) needs a yes before it runs.
- A preset that changes in a new patch: the builder always starts from the current YAML;
  a variant holds only overrides, so it moves with the patch.

## Left out

- Brain tuning in the UI (random skews, rules numbers, extra goal text).
- World metrics such as cohesion and pack share in the batch table; `scripts/world_metrics.py`
  reports them.
