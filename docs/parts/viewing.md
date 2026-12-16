# Viewing

`src/herdmind/plots/` and `src/herdmind/demo/`: looking at what worlds did. Figures and
replays are built **only from run folders**, so any of them can be rebuilt from `runs/`
alone; the live view is a demo and writes nothing.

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

runs a world in memory and opens the same page in your browser, one step per click or
while playing. The settings panel (sliders from `configs/demo/live.yaml`) restarts the
world with other numbers, in memory only: no world YAML changes.

- It is a demo, never a result: no run folder, nothing in `docs/run-log.md`.
- The server listens only on `127.0.0.1` and refuses requests from other sites, so no
  web page can step it (and spend Jev money).
- One world, one viewer: a second tab would share the world and miss frames.
