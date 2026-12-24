# Viewing

`src/herdmind/plots/`, `src/herdmind/demo/` and `src/herdmind/app/`: looking at what
worlds did. Figures and replays are built **only from run folders**, so any of them can be
rebuilt from `runs/` alone. The live view is a demo and writes nothing.

## The app (`app/`)

```
uv run python scripts/app.py          # opens http://127.0.0.1:8766
```

One local page for everything below: a library of every batch and run in `runs/`, batch
and run pages with population charts, replays, a world builder for every world number, and
live runs. It has no accounts or database and reads `runs/` and `configs/` from disk.

- The builder saves custom worlds as variants in the gitignored `configs/local/variants/`
  and never writes the world YAMLs, which belong to balance sessions.
- Batches started from the app are `demo` batches, for looking rather than results. Each
  records the `sweep.py` command that redoes it.
- A brain that costs money (one whose profile has `max_cost_usd`, today `jev` and `clef`)
  asks for a yes before it runs.

The design and the decisions behind it are in [ui-design.md](../ui-design.md).

## Figures (`plots/`)

- `figures.py`: a registry of figure functions `(runs, cfg) -> Figure`.
  `scripts/make_figures.py configs/figures/default.yaml --runs-dir runs/<batch>` builds
  the ones the config asks for and writes `manifest.json`, naming the runs and commits
  behind each file.
- `runs.py`: reads finished run folders; runs that differ only in seed form one *group*,
  which is what a figure averages over.
- `style.py`: one plot style for every figure, applied as a context manager so it never
  changes anyone else's matplotlib settings.

## Replay of a run (`plots/replay.py`)

```
uv run python scripts/render_run.py runs/<batch>/<run>
```

writes `replay.html` into the run folder: one self-contained file that opens offline.
Play or scrub through the steps, see the population line and each step's births and
deaths. Hover an animal (click to pin it) to see the probabilities its brain gave for
its next move, with the sampled move highlighted.

## Live view (`demo/live.py`)

```
uv run python scripts/live_view.py configs/micro.yaml [--brains wolf=jev] [--steps N]
```

runs a world in memory and opens the replay page in your browser. It moves one step per
click, or keeps going while playing. The settings panel (sliders from `configs/demo/live.yaml`) restarts the
world with other numbers, in memory only: no world YAML changes.

- It is a demo, never a result: no run folder, nothing in `docs/run-log.md`.
- The server listens only on `127.0.0.1` and refuses requests from other sites, so no
  web page can step it (and spend Jev money).
- One world, one viewer: a second tab would share the world and miss frames.
