![herdmind: we gave wolves and sheep an AI mind, and they formed packs and herds without being told to](docs/images/banner.png)

[![CI](https://github.com/AnesCenanovic/herdmind/actions/workflows/ci.yml/badge.svg)](https://github.com/AnesCenanovic/herdmind/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3d3550)](.python-version)
[![License: MIT](https://img.shields.io/badge/license-MIT-4f8f2f)](LICENSE)

herdmind is a predator–prey simulation in which a decision model picks every move of every
wolf and sheep. We ran the same islands under four different minds and measured what the
animals did together, over more than a million decisions. Then we trained a small model on
the big one's choices and let it play on a laptop.

![The same island and the same starting animals over 90 steps: random moves on the left, Jev on the right](docs/images/islands.gif)

*Same island, same starting animals, first 90 steps. Left: every move is random. Right: a
hosted AI model, Jev, chooses.*

## What we found

- **AI wolves hunt in packs.** 74 % of Jev's kills are made with another wolf nearby,
  against 31 % when moves are random and 40 % with hand-written rules.
- **AI sheep stay together.** They are 2.5 times as clustered as chance would leave them.
- **Good hunters can ruin a world.** Both species died out in 4 of the 10 AI runs, and in
  none of the 10 others.
- **A small model learns most of it.** The student makes 66 % of its kills in company and
  runs on a 6 GB laptop GPU at no API cost.
- **We found no AI-made population cycles.** Wolf and sheep numbers rise and fall in random
  worlds too, and nothing we measured shows a model adding to that.

The numbers behind each point, and what they don't show, are in
[`docs/findings.md`](docs/findings.md).

| | Random | Rules | Jev (teacher) | Decider (student) |
|---|---|---|---|---|
| Kills with another wolf nearby | 31 ± 6 % | 40 ± 10 % | **74 ± 3 %** | **66 ± 5 %** |
| Wolves at a kill | 1.43 ± 0.08 | 1.63 ± 0.21 | 2.95 ± 0.16 | 2.65 ± 0.13 |
| Extra wolves at a kill (1 = chance) | 2.25 ± 0.61 | 2.42 ± 0.26 | 3.84 ± 0.23 | 3.98 ± 0.67 |
| Sheep clustering (1 = chance) | 1.25 ± 0.08 | 1.58 ± 0.23 | 2.52 ± 0.15 | 2.28 ± 0.20 |
| Runs where both species died out | 0 of 5 | 0 of 5 | 2 of 5 | 2 of 5 |
| Median time per decision | | | 0.207 s (API) | 0.126 s (laptop GPU) |
| API cost of a 500-step run | $0 | $0 | about $2.31 | $0 |

Mean ± standard deviation over seeds 0–4 on the `islands` world, 500 steps, patch 1.0.5.
[emergence-metrics.md](docs/research/emergence-metrics.md) defines each measure and the
[run log](docs/run-log.md) lists every run.

![Sheep and wolf numbers over 500 steps under each of the four minds](docs/images/population.png)

## How an animal decides

Each step, an animal is told the laws of its world, its goal ("stay alive and have
offspring") and what it can sense. This is what one wolf knew at step 81 of a Jev run:

```
species: wolf
energy: 19
wolf here
sheep 1 cell north
sheep in sight: 3
wolves in sight: 1
sheep within 1 cell: 1
wolves within 1 cell: 1
wolves in sight ready to breed: 1
rock next to you: none
sheep heard beyond sight: 5 west, 1 east, 1 south, 4 north
wolves heard beyond sight: 1 west, 1 east, 1 north
```

Jev answered with a probability for each move it could make: north 89 %, stay 7 %, south
2 %, east 1 %, west 1 %. The world then drew one at random with those odds, and the wolf
went north.

The text never gives advice. It says "wolf 2 cells north", never "you should flee", so we
measure the model and not our prompt. The options are shuffled for every question, because
decision models tend to favour the first one.

The part that answers is called a **brain**, and brains are swapped in a config file:

| Brain | What it is |
|---|---|
| `random` | every offered move is equally likely: the world with no intelligence |
| `rules` | hand-written rules, with their numbers in `configs/brains/rules/default.yaml` |
| `jev` | Jev, a hosted decision model reached through OpenRouter: the **teacher** |
| `decider` | Mapika Decider 2B, running locally and trained on Jev's decisions: the **student** |
| `clef` | Clef 2, a possible second teacher: future work, never called live and not in any result |

## Teaching the small model

Jev made 233,610 decisions over its five runs. We trained a LoRA adapter for the Decider
on 10,000 of them from seeds 0–3, on a free Colab GPU, then tested it on 2,000 decisions
from seed 4, which it had not seen:

| | Before training | After training | Jev |
|---|---|---|---|
| Same top choice as Jev | 23 % | **92 %** | 100 % |
| Wolf moves onto a sheep next to it | 7 % | **81 %** | 84 % |
| Sheep moves onto grass next to it | 31 % | **84 %** | 87 % |

The student's confidence also stays close to Jev's: its Brier score against Jev's top
choice is 0.249, where a perfect copy of Jev would score 0.218 and uniform guessing 0.790.
A fitted temperature brings it to 0.231, but no world has been run with that setting yet.

It learned from the odds Jev gave to every move. A second student, trained only on Jev's top
choice, agreed with Jev less often (86 % against 92 %) and was far too sure of itself. More
in [lora-pilot.md](docs/research/lora-pilot.md).

## Limits

- The results come from one kind of world, with five runs per brain.
- The student was trained on four of the five islands it is compared on.
- The laws reward company: a wolf kills more often with other wolves near its prey, and a
  sheep in a herd is harder to kill. Nothing tells the animals to form packs or herds, but
  both may partly be a response to those laws.
- Calibration is measured against Jev's answers. Whether the moves turned out well for the
  animal is not measured.

## Run it yourself

### Setup

You need [uv](https://docs.astral.sh/uv/), which installs Python 3.12 for you. The `random`
and `rules` brains need no API key and no GPU.

```
git clone https://github.com/AnesCenanovic/herdmind.git
cd herdmind
uv sync
```

The two AI brains need a little more:

```
cp .env.example .env                       # Jev: then set OPENROUTER_API_KEY
uv sync --extra train                      # Decider: needs an NVIDIA GPU
uv sync --extra train --extra gguf         # Decider through llama.cpp, about 9x faster on Windows
```

The trained adapters are not published yet. Without one, `decider` runs the untrained base
model, which it downloads on first use.

### The app

```
uv run python scripts/app.py          # opens http://127.0.0.1:8766
```

![The app replaying a Jev run, with one sheep's options and what it perceived](docs/ui-design/06b-run-replay.png)

The app has a library of your runs with their replays, a builder for every number in a
world, and live runs. Click an animal to see what it perceived and the odds it gave each
move. The library starts empty, because run folders are not in the repo. Worlds you save go
to the gitignored `configs/local/variants/`, and batches started here are `demo` batches,
for looking and not for results.

### The command line

The catalogue has ready-made setups. One command runs a setup and writes its tables, a
population figure and a replay into `runs/<date>-demo-<setup>/`:

```
uv run python scripts/catalogue.py list               # every setup and what it shows
uv run python scripts/catalogue.py run micro-rules    # about 40 s
```

Worlds are YAML files. `configs/islands.yaml` is the main one: a generated map with rock,
grass islands and grouped starts. `configs/baseline.yaml` has the same laws on an open map
(and some different numbers), and `configs/micro.yaml` and `configs/herd.yaml` are simpler.

```
uv run python scripts/run_world.py configs/micro.yaml --batch try-first-look --why "first run"
uv run python scripts/sweep.py configs/micro.yaml --batch eval-brains --why "compare" --compare random rules
uv run python scripts/render_run.py runs/<batch>/<run>    # replay.html for a run
uv run python scripts/world_metrics.py runs/<batch>       # population, herding and pack metrics
uv run python scripts/reproduce.py runs/<batch>           # rerun a batch and check it comes out the same
```

The pages in [`docs/parts/`](docs/parts/README.md) cover the rest: the live view, figures,
position bias, speed and cost, and training.

Jev costs money. A 500-step `islands` run is about $2.31, and each run stops at the cap in
`configs/brains/jev/default.yaml`. `scripts/jev_smoke.py` checks your key with one question.

[`docs/runs.md`](docs/runs.md) explains how runs are named and what each file holds. Runs
use the current patch of the world numbers. `--local` applies your own overrides from the
gitignored `configs/local/overrides.yaml` and marks the run as not current-patch.

## Documentation

- [`docs/findings.md`](docs/findings.md): what we found, with the limits of each result.
- [`docs/parts/`](docs/parts/README.md): how the code fits together, one page per part.
- [`docs/research/`](docs/research/): the notes behind each decision: the Jev API and its
  cost, training the student, the metrics and a bias we found in the teacher's data.
- [`docs/run-log.md`](docs/run-log.md): every run worth keeping, with its headline numbers.
- [`docs/patch-notes.md`](docs/patch-notes.md): how the world's numbers got where they are.
- [`docs/ui-design.md`](docs/ui-design.md): the app's design.
- `herdmind-backlog.html`: the project backlog. Open it in a browser.

## Development

```
uv run pytest -m "not slow" -q
uv run ruff check . && uv run ruff format --check .
```

Work happens on branches merged by pull request, and `main` is protected. The project rules
(shared contracts, seeding, what may use the network, how runs are named) are in
`.claude/CLAUDE.md`.

## Team

Anes Ćenanović, Faris Crnčalo, Zejneb Kost and Esma Dizdarević. Made for the course Metode i
primjena vještačke inteligencije (MPVI) at the Faculty of Electrical Engineering, University
of Sarajevo, winter semester 2026/27.

Built on [Mesa](https://github.com/projectmesa/mesa),
[Mapika Decider 2B](https://huggingface.co/Mapika/decider-2b),
[llama.cpp](https://github.com/ggml-org/llama.cpp) and Jev 1.13 by TypeSafe. The training
method follows Hinton et al., *Distilling the Knowledge in a Neural Network* (2015), and Hu
et al., *LoRA* (ICLR 2022).

To cite herdmind, use [`CITATION.cff`](CITATION.cff). The code is under the [MIT License](LICENSE).
