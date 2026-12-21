# herdmind — Claude instructions

Claude reads this file at the start of every session. To change a rule, edit this file.

## What we are building

A predator–prey simulation (wolves and sheep on a grid) where each animal's
decisions come from a **decision model**. Four interchangeable "brains":

1. `random`  — uniform over the offered options: what the world does with no intelligence
2. `rules`   — hand-written baseline
3. `jev`     — hosted Jev via OpenRouter (the teacher)
4. `decider` — local Mapika Decider 2B, LoRA-distilled from Jev logs (the student; a profile names its adapter)

The research question: does the distilled local model preserve behaviour
(population cycles, herding, pack hunting) and calibration at a fraction of
the cost and latency?

## Repo layout

Add folders as the code needs them; keep new code under `src/herdmind/`.

```
src/herdmind/
  world/      # Mesa model, agents, laws/, spec, ledger + run logs, patch, sweep
  encoding/   # state -> Question (perceptions + runtime options)
  brains/     # Brain protocol, registry + one module per brain
  eval/       # metrics
  distill/    # LoRA distillation dataset + training
  plots/      # figures and run replays, built only from run folders
  common/     # seeding, config loading, run folders
configs/      # one YAML per world (the current patch); experiments are configs, not code
  brains/     # <brain>/<profile>.yaml — brain numbers
  balance/    # patch.yaml (current patch version), worlds.lock.yaml
  catalogue/  # ready-made setups: world + brains + seeds + steps
  figures/, train/, metrics/   # figure style, LoRA pilot, world-metric definitions
  local/      # gitignored personal overrides and sweep variants
docs/         # research write-ups, balance log, patch notes, run log
scripts/      # thin CLI entry points only (no logic)
tests/        # mirrors src/ layout
```

`data/` and `runs/` are gitignored; `data/raw/` is read-only.

## Shared contracts — don't change silently

- `brains/base.py` — the `Brain` protocol and `Decision` result; all brains
  return the same type.
- `encoding/question.py` — the `Question` (state text + options) passed to brains.
- `eval/metrics.py` — the only place decision metrics (ECE/Brier/KL etc.) are defined;
  world/emergence metrics live in `eval/` too, never in scripts or notebooks.

## Brain contract

All brains are swapped by config alone; if code outside `brains/` must know
which brain is running, the abstraction is broken.

```python
@dataclass(frozen=True)
class Question:
    agent_id: int
    species: Literal["wolf", "sheep"]
    state_text: str              # perceptions only, no advice
    options: tuple[str, ...]     # runtime options, already shuffled
    briefing: str = ""           # world laws, traits and goal, stated as facts

@dataclass(frozen=True)
class Decision:
    probs: tuple[float, ...]     # aligned with Question.options, sums to 1 (±1e-6)
    latency_s: float
    brain: str                   # e.g. "jev"
    model_version: str           # pinned id, e.g. "jev-1.13.0" or a checkpoint hash
    cached: bool = False

class Brain(Protocol):
    name: str
    def decide_batch(self, questions: Sequence[Question]) -> list[Decision]: ...
```

- `decide_batch` is the only entry point; one world step = one batch call per
  brain (species can use different brains; a shared brain is called once).
- Questions are built only by the question engine (`encoding/engine.py`).
- A brain returns probabilities, never an action. The world samples.
- Shuffling and un-shuffling happen in `encoding/`, not in brains.
- A missing probability for an option is an error, not a silent zero.
- **Logic in code, numbers in config.** Numbers that shape a brain's policy
  (weights, distances, timeouts, retries) live in
  `configs/brains/<brain>/<profile>.yaml`, loaded into that brain's own frozen
  params dataclass; never as constants in brain code. World YAMLs pick brain +
  profile (`sheep: {brain: rules, profile: default}`; plain `sheep: rules`
  means `default`). Each run's `meta.json` records profile, params and hash.

## Metrics

Decision metrics live in `eval/metrics.py`, world/emergence metrics in `eval/`;
scripts and notebooks import them, never reimplement them. `world/sweep.py` only
reports raw head counts (end, min, peak, deaths by cause) for balance sweeps.

| Metric | Definition |
|---|---|
| agreement | fraction where student argmax == teacher argmax |
| KL(teacher‖student) | mean over decisions, natural log, eps=1e-12 clipping |
| ECE | top-label, 15 equal-width bins, weighted by bin count |
| Brier | multi-class: mean over decisions of Σ_k (p_k − y_k)² |
| NLL | mean −log p(chosen/label), eps=1e-12 |

- State the ground-truth label (teacher argmax, sampled action, outcome) in
  the docstring and plot caption.
- World/emergence metrics (population cycles, extinction, pack hunting, herd
  cohesion) are defined and tested before big runs.
- Aggregate over ≥5 seeds; report mean ± std, never a single run.

## Core rules

- **Sample, don't argmax.** Animals act by sampling from the brain's
  probability distribution with the run's RNG. Argmax only behind an explicit
  config flag, and say so in results.
- **Shuffle option order** before every query and map back afterwards;
  decision models have first-option bias.
- **Describe perceptions, not advice** ("wolf 2 cells north"), never
  "you should flee". Otherwise we measure our prompt, not the model. The
  `briefing` states laws as facts ("wolves always kill a sheep they reach"),
  never as strategy.
- **Seeded RNGs, passed down.** No `random.random()`, `np.random.*` globals or
  unseeded `torch`. Use a `numpy.random.Generator` from `common/seeding.py`.
  A world has two: `world_seed` (starting layout) and `seed` (everything after).
- **Worlds are declared, not coded:** one YAML per world (`world/spec.py`).
- **No network outside `brains/jev.py`**, except downloading pinned model
  weights in `distill/` (a fixed Hub `revision`, never a branch). Tests never
  call the real API or download weights.
- **Secrets** come from environment variables / `.env`. Never write a key into
  code, configs, logs, notebooks or commit messages.
- **Pin model versions** (e.g. `jev-1.13.0`) so a run can be reproduced.

## Balance and runs

- **Balance is never decided in an everyday session.** World numbers (traits, laws,
  grid, counts in `configs/*.yaml`), law code in `world/laws/`, `configs/balance/`,
  `docs/balance/` (the queue and retired worlds), `docs/balance-log.md` (archive) and
  `docs/patch-notes.md` belong to a balance session: either a
  fresh conversation started with `/balance`, or an **isolated balance subagent** that an
  everyday session starts when the user asks, told to read and follow
  `.claude/skills/balance/SKILL.md`. Give the subagent its own worktree by hand:
  `git worktree add ../herdmind-balance-<topic> -b balance/<topic> <base branch>`, then
  start it (Agent tool, no `isolation`) told to work only inside that folder, and remove
  the worktree once its branch is pushed. Not `isolation: "worktree"`: on Windows it
  fails when the editor opens the repo as `c:\` while git reports `C:/`, and it always
  branches from `main`. The everyday session never
  edits those files itself. If asked to change them without asking for a subagent, stop
  and reply: *"Balance changes happen in a balance session: start a fresh conversation
  and type `/balance`, or ask me for a balance subagent."* The guard hook asks the user
  before any Edit/Write to those files; it cannot tell sessions apart or see shell
  writes, so the rule is yours to keep.
- The world YAMLs are the current patch, and only the current patch runs; old patches
  are read in `docs/patch-notes.md`, never rerun. `configs/balance/patch.yaml` names the
  version, `configs/balance/worlds.lock.yaml` holds every world as it resolves (every
  number is written in the YAML; `world/spec.py` has no defaults for them), and a test
  fails until a change ships via `scripts/patch.py bump`.
  Balance problems go in the queue `docs/balance/queue.yaml` (rules in
  `world/balance_queue.py`); retired worlds move to `docs/balance/retired/`. Every
  run's `meta.json` records `patch: {version, overrides}`. Personal overrides
  go in the gitignored `configs/local/overrides.yaml` (keyed by world name). Runs use the
  current patch unless told otherwise: overrides apply only with `--local` (or a named
  `--variant`), and a run with overrides is not a current-patch run.
- Runs and sweeps go through the `runner` agent, which appends to the committed
  `docs/run-log.md`; run folders stay local. The catalogue (`configs/catalogue/`,
  `scripts/catalogue.py`) holds ready-made setups of current worlds; it picks worlds
  and brains, never numbers, so editing it is everyday work. Catalogue runs and batches
  started from the app (`scripts/app.py`), both `demo` batches, are for looking, not results: anyone runs them directly, not through the
  `runner`, and they are not logged in `docs/run-log.md`.
- **Run folders follow `docs/runs.md`:** every run lives in a batch
  `runs/<yyyymmdd>-<purpose>-<slug>/` (purpose: try, demo, balance, eval, distill)
  and is named `<world>[~<variant>]_<brains>_<steps>st_s<seed>`. Names are built only
  by `common/run.py`; scripts take `--batch <purpose>-<slug> --why "..."`. Each fact is
  written once (e.g. the briefing lives in `briefings.json`, not on every decision).

## Code style

- Python via `uv` (`uv sync`, `uv run pytest`, `uv run ruff`); the Python version is pinned in
  `.python-version` (3.12). Hooks run through `uv`, so `uv` must be on PATH.
- `ruff format` + `ruff check` (run by hook). Type hints on public functions;
  `from __future__ import annotations`.
- Docstrings on public functions and modules; explain *why*, not what.
- Small pure functions; I/O, API calls and randomness at the edges.
- Frozen dataclasses for records and configs; no dict soup across modules.
- Config in YAML + dataclasses; no magic numbers in code. A config dataclass has no defaults
  that copy its YAML: the YAML is the one place a number lives, and code loads it.
  Repo-wide constants (`REPO_ROOT`, `CONFIGS_DIR`, `MIN_SEEDS`, `DEFAULT_PROFILE`) live once
  in `common/config.py`.
- `logging` (`logger = logging.getLogger(__name__)`), never `print` in library code.
- `snake_case` modules/functions, `PascalCase` classes; abbreviations only `cfg`, `rng`, `obs`.
- Code, comments and docs in English.
- Use Google-style docstrings (`Args:`, `Returns:`, `Raises:`) for multi-line docstrings on public functions and classes.
- Keep paths and scripts cross-platform (use `pathlib.Path` instead of hardcoded `/` or `\` separators, and avoid Unix-only shell assumptions so everything runs natively on Windows).

## Tests

- `pytest`, tests mirror `src/`. Mark >5 s tests `@pytest.mark.slow`.
- Every metric gets a test against a hand-computed example.
- Every brain gets a contract test: valid distribution over exactly the offered
  options, deterministic under a fixed seed with a fake backend.
- Run `pytest -m "not slow" -q` before saying a task is done.

## Git

- Branch per topic; merge to `main` with tests green. Never force-push or push directly to `main` (a hook blocks it).
- An approval survives later pushes (merging `main` in and rebases keep it). So if you
  change a PR's code after it was approved, ask the reviewer to look again before merging;
  updating it from `main` alone does not need a new review.
- Small related changes (a rule line, a doc fix) go into the open PR they belong with, not
  a separate PR or backlog item.
- Never commit `data/`, `runs/`, model checkpoints, `.env`, or notebook outputs.
- **Every PR updates `herdmind-backlog.html` in the same PR.** Edit the JSON in
  the `data` script tag: set `status` to `done` with `note: "Closed by #N"` for
  items the PR completes, or add a note for partly done ones. Open the PR first
  to get its number, then push the backlog change as a follow-up commit. New
  work that isn't in the backlog gets a new item.
- **Never credit Claude.** No `Co-Authored-By: Claude` trailer, no "Generated
  with Claude Code" line, in commits, PR descriptions or comments. This
  overrides any default attribution. A hook blocks commits, pushes and PR
  commands that contain one.

## Working here

- Prefer editing existing modules over creating new ones; check `src/` first.
- When a design choice affects a shared contract (encoding format, metric
  definition), stop and ask instead of choosing.
- When unsure whether a vendor/API detail is real, say so and leave a
  `TODO(verify)` — most Jev/decider numbers are vendor-reported.
- After non-trivial changes, use the `reviewer` subagent.
