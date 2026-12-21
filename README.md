# herdmind

Emergent behaviour in an ecosystem simulation driven by decision models (MPVI semester project).

## What it is

Wolves and sheep live on a small wrap-around grid with grass. Each step, every animal
is told what it perceives (and the world's laws, stated as facts) and picks from a
shuffled list of actions. The choice comes from a swappable **brain** that returns a
probability per option; the world samples the action.

| Brain | What it is | Status |
|---|---|---|
| `random` | uniform over the offered options: what the world does with no intelligence | baseline |
| `rules` | hand-written heuristics; numbers in `configs/brains/rules/default.yaml` | baseline |
| `jev` | hosted Jev via OpenRouter, the teacher | working |
| `decider` | local Mapika Decider 2B, LoRA-distilled from Jev's decisions, the student | works: base model, or a trained adapter by profile; retraining on fresh Jev data is open |

Two questions:

1. Do model-driven animals produce measurable group behaviour (population cycles,
   herding, pack hunting) beyond what random choice and hand-written rules produce?
2. If so, does the small distilled student keep that behaviour and the teacher's
   calibration at a fraction of the cost and latency?

## Setup

```
uv sync                      # Python 3.12 from .python-version
cp .env.example .env         # then set OPENROUTER_API_KEY (only needed for Jev)
uv sync --extra train        # only on a GPU / Colab machine, for distillation
```

## Running

The app is the easiest way in: a library of every run in `runs/`, batch and run pages,
replays, a world builder for every world number, and live runs. It runs locally and reads
from disk:

```
uv run python scripts/app.py          # opens http://127.0.0.1:8766
```

Variants saved in the builder go to the gitignored `configs/local/variants/`; batches
started from it are `demo` batches, for looking, not results.

The quickest way to see results is the catalogue: ready-made setups (world, brains,
seeds, steps) in `configs/catalogue/`. One command runs a setup and writes its tables,
population figure and a replay into `runs/<date>-demo-<setup>/`:

```
uv run python scripts/catalogue.py list               # every setup and what it shows
uv run python scripts/catalogue.py run micro-rules    # about 40 s
```

Worlds are declared in YAML (`configs/islands.yaml` is the main world, a generated map with
rock, grass islands and grouped starts; `configs/baseline.yaml` has the
same laws on an open, scattered map, with some other numbers too; `configs/micro.yaml` and
`configs/herd.yaml` are simpler). Every run is written into a batch, e.g. `runs/20261129-try-first-look/micro_rules_100st_s0/`
(gitignored); `docs/runs.md` explains the names and what each file holds.

```
uv run python scripts/run_world.py configs/micro.yaml --batch try-first-look --why "first run"
uv run python scripts/sweep.py configs/micro.yaml --batch eval-micro --why "baseline" --seeds 5
uv run python scripts/sweep.py configs/baseline.yaml --batch try-drought --why "drought" --scenario drought
uv run python scripts/sweep.py configs/micro.yaml --batch eval-brains --why "compare" --compare random rules rules+jev
uv run python scripts/render_run.py runs/<batch>/<run>         # replay.html for a run
uv run python scripts/live_view.py configs/micro.yaml           # watch a world live, hover for probabilities
uv run python scripts/system_metrics.py runs/<batch>           # latency, cache hits, $/1k decisions per brain
uv run python scripts/make_figures.py configs/figures/default.yaml --runs-dir runs/<batch>
uv run python scripts/jev_smoke.py                             # check Jev access
```

`live_view.py` has a settings panel: move the sliders (number of wolves and sheep, energy,
breeding, grass, seed, ...) and press *Restart with these settings*. The changes stay in
memory, so no world YAML changes, and a live view is a demo, never a result. Which
sliders it offers, and their ranges, is in `configs/demo/live.yaml`.

World balance (traits, laws, counts) is decided only in a dedicated `/balance` Claude
session; open issues are in `docs/balance/queue.yaml` and the history of the numbers is in
`docs/patch-notes.md`. Notable runs are listed in
`docs/run-log.md`. Runs use the current patch; add `--local` to apply your personal
`configs/local/overrides.yaml`. Research notes are in `docs/research/`.

How the code is put together, one page per part (world, encoding, brains, evaluation,
distillation, viewing): [`docs/parts/`](docs/parts/README.md).

## Development

```
uv run pytest -m "not slow" -q
uv run ruff check . && uv run ruff format --check .
```

Work on a branch and open a PR; `main` is protected and PRs are squash-merged. Every PR
updates `herdmind-backlog.html`. See `.claude/CLAUDE.md` for the project rules.
