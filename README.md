# herdmind

Emergent behaviour in a predator–prey simulation where every animal's choices come from
a decision model. MPVI semester project.

## The idea

Wolves and sheep live on a wrap-around grid with grass. Each step, every animal is told
what it perceives and the world's laws, stated as facts, and gets a shuffled list of
actions. A swappable **brain** returns a probability for each action, and the world
samples one. Brains never pick an action themselves, and the text never gives advice
("wolf 2 cells north", never "you should flee"), so what we measure is the model and
not our prompt.

| Brain | What it is |
|---|---|
| `random` | uniform over the offered actions: the world with no intelligence |
| `rules` | hand-written heuristics, numbers in `configs/brains/rules/default.yaml` |
| `jev` | Jev, a hosted decision model reached through OpenRouter: the **teacher** |
| `clef` | Clef 2, a second hosted model on the same API: the fallback teacher, not run yet |
| `decider` | Mapika Decider 2B running locally, LoRA-distilled from Jev's decisions: the **student** |

The project asks two questions:

1. Do model-driven animals produce measurable group behaviour (population cycles,
   herding, pack hunting) beyond what random choice and hand-written rules produce?
2. If so, does the small distilled student keep that behaviour and the teacher's
   calibration at a fraction of the cost and latency?

## Results so far

All numbers are mean ± std over seeds 0–4 on `islands`, the main world, at 500 steps
on patch 1.0.5. The full records are in [`docs/run-log.md`](docs/run-log.md).

| | random | rules | Jev | Decider + LoRA |
|---|---|---|---|---|
| kills made with another wolf nearby | 0.31 ± 0.06 | 0.40 ± 0.10 | 0.74 ± 0.03 | 0.66 ± 0.05 |
| sheep clustering (1.0 = random placement) | 1.25 ± 0.08 | 1.58 ± 0.23 | 2.52 ± 0.15 | not computed |
| seeds where both species die out | 0 / 5 | 0 / 5 | 2 / 5 | 2 / 5 |
| median time per decision | | | 0.207 s (API) | 0.126 s (6 GB laptop GPU) |
| cost of five seeds | $0 | $0 | about $11.50 | $0 |

- Jev wolves kill in company about twice as often as random or rules wolves, and Jev
  sheep cluster twice as much as random ones. Jev's worlds are also harsher: both
  species died out in two of the five seeds.
- The student was trained on 10,000 of Jev's decisions from seeds 0–3 of these runs. It
  keeps most of the pack hunting (0.66 against 0.74), dies out in as many seeds, and
  costs nothing to run.
- On held-out decisions, an earlier adapter trained on the `baseline` world picks Jev's
  top action 97 % of the time; the untrained model manages 22 %
  ([`docs/research/lora-pilot.md`](docs/research/lora-pilot.md)).

## Setup

Needs [uv](https://docs.astral.sh/uv/); it installs Python 3.12 from `.python-version`.

```
uv sync
cp .env.example .env                       # then set OPENROUTER_API_KEY (only for Jev)
uv sync --extra train                      # the Decider student, on a GPU machine
uv sync --extra train --extra gguf         # the faster llama.cpp backend for Decider
```

## Running

The app is the easiest way in. It shows every run in `runs/` with its batch and run
pages and replays, has a world builder for every world number, and starts live runs. It
runs locally and reads from disk:

```
uv run python scripts/app.py          # opens http://127.0.0.1:8766
```

Variants saved in the builder go to the gitignored `configs/local/variants/`. Batches
started from the app are `demo` batches, for looking rather than results.

The catalogue in `configs/catalogue/` holds ready-made setups (world, brains, seeds,
steps). One command runs a setup and writes its tables, population figure and a replay
into `runs/<date>-demo-<setup>/`:

```
uv run python scripts/catalogue.py list               # every setup and what it shows
uv run python scripts/catalogue.py run micro-rules    # about 40 s
```

Worlds are declared in YAML. `configs/islands.yaml` is the main world: a generated map
with rock, grass islands and grouped starts. `configs/baseline.yaml` has the same laws on
an open, scattered map (and some different numbers), and `configs/micro.yaml` and
`configs/herd.yaml` are simpler. Every run is written into a batch, for example
`runs/20261129-try-first-look/micro_rules_100st_s0/`; [`docs/runs.md`](docs/runs.md)
explains the names and what each file holds.

```
uv run python scripts/run_world.py configs/micro.yaml --batch try-first-look --why "first run"
uv run python scripts/sweep.py configs/micro.yaml --batch eval-micro --why "baseline" --seeds 5
uv run python scripts/sweep.py configs/micro.yaml --batch eval-brains --why "compare" --compare random rules rules+jev
uv run python scripts/render_run.py runs/<batch>/<run>         # replay.html for a run
uv run python scripts/live_view.py configs/micro.yaml           # watch a world live, hover for probabilities
uv run python scripts/world_metrics.py runs/<batch>            # population, herding and pack metrics
uv run python scripts/system_metrics.py runs/<batch>           # latency, cache hits, $/1k decisions per brain
uv run python scripts/make_figures.py configs/figures/default.yaml --runs-dir runs/<batch>
uv run python scripts/jev_smoke.py                             # check Jev access (--brain clef: the fallback)
```

`live_view.py` has a settings panel: move the sliders (wolves, sheep, energy, breeding,
grass, seed and more) and press *Restart with these settings*. The changes stay in
memory, so a live view never edits a world file and never counts as a result. The
sliders and their ranges are in `configs/demo/live.yaml`.

Runs use the current patch of the world numbers. Add `--local` to apply personal
overrides from the gitignored `configs/local/overrides.yaml`; such runs are marked as
not current-patch.

## Documentation

- [`docs/parts/`](docs/parts/README.md): how the code fits together, one page per part
  (world, encoding, brains, evaluation, distillation, viewing).
- [`docs/research/`](docs/research/): the notes behind each decision: the Jev API and its
  cost, the Decider model, the LoRA pilot, the emergence metrics, llama.cpp, and a
  perception bias we found through the teacher's data.
- [`docs/run-log.md`](docs/run-log.md): every run worth keeping, with its headline numbers.
- [`docs/patch-notes.md`](docs/patch-notes.md): how the world numbers got where they are.
  World balance is settled in dedicated balance sessions, and open balance issues are in
  `docs/balance/queue.yaml`.
- [`docs/ui-design.md`](docs/ui-design.md): the app's design.
- `herdmind-backlog.html`: the project backlog, open in a browser.

## Development

```
uv run pytest -m "not slow" -q
uv run ruff check . && uv run ruff format --check .
```

Work happens on branches merged by pull request; `main` is protected. The project rules
(shared contracts, seeding, what may use the network, how runs are named) are in
`.claude/CLAUDE.md`.
