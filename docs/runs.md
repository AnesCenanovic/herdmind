# Runs and batches

How run folders are named and what each one holds, so anyone can open any run
and know what it is without asking. `runs/` is gitignored; `docs/run-log.md` is
the committed record of which batches exist and what they showed.

The names are built in one place, `src/herdmind/common/run.py`; nothing else
makes up a folder name.

## Layout

Every run lives in a batch, even a single `try` run.

```
runs/
  20261128-balance-pack-grazing/          one batch
    batch.json                            why it exists and every command that added runs
    summary.md                            the mean ± std table of each sweep, as printed
    figures/                              figures built from this batch only
    herd~flat_rules_300st_s3/             one run
    herd~flat_random_300st_s3/
    ...
```

## Batch names

`<yyyymmdd>-<purpose>-<slug>`, for example `20261204-try-jev` or
`20261129-balance-wolf-starve`.

- The date comes first, so batches sort by time. It is the UTC date of the
  first run in the batch.
- `<purpose>` is one of:

  | purpose | for |
  |---|---|
  | `try` | an early look: does it run (an API, a new law), what does a new brain do; never a result |
  | `demo` | a catalogue setup (`scripts/catalogue.py`) or a batch started from the app (`scripts/app.py`), for looking, not results |
  | `balance` | sweeps for a balance queue issue, run from a balance session |
  | `eval` | runs that a result or figure in the write-up rests on |
  | `distill` | data runs and training runs for the student model |

  Batches from before 2026-12-04 may say `smoke` or `pilot`; both mean what `try`
  means now.

- `<slug>` is short kebab-case (`a-z`, `0-9`, `-`) naming the topic.

Scripts take `--batch <purpose>-<slug>` and add the date. Calling a script again
with the same batch on the same day adds runs to it, and `batch.json` logs each
call.

## Run names

`<world>[~<variant>]_<brains>_<steps>st_s<seed>[w<world_seed>]`

| field | meaning | examples |
|---|---|---|
| world | the world YAML's `name` | `micro`, `herd` |
| `~variant` | only when the run is **not** on the current patch: the `--label`, the variant file's name, or `local` for personal overrides | `~flat`, `~local` |
| brains | one name if both species share the brain, otherwise sheep `+` wolf; a non-default profile is written as `@profile` | `rules`, `rules+jev`, `rules@calm` |
| steps | steps asked for (a pilot: optimizer steps) | `100st` |
| seeds | `s<seed>`; `w<world_seed>` is added only when the layout seed differs | `s3`, `s4w9` |

Fields are separated by `_`, so world names, variants and profiles must not
contain one. Run names have no timestamp: the batch already dates them, and a
name that already exists in the batch is an error, never a silent second copy.
Runs in one batch that differ only in seed are one **group**
(`<batch>/herd~flat_rules_300st`), which is what figures average over. The same
setup rerun in another batch is another group, so no seed is counted twice.

`--label` names a variant and needs overrides (`--variant` or `--local`); without
them the run is current-patch and has no `~`. A variant file whose name holds `_`
needs a `--label` (e.g. `my_fix.yaml` → `--label my-fix`).

## What a run folder holds

Each fact is written once.

| file | holds | written |
|---|---|---|
| `meta.json` | what the run is (see below) | at start, closed at the end |
| `config.yaml` | the full world after overrides: the numbers to rerun it | at start |
| `world.txt` | the world in plain English, for people | at start |
| `briefings.json` | species → the briefing its brain was given | at start |
| `terrain.json` | where the rock is, one string per row (`^` rock, `.` open); only for a world with rock | at start |
| `decisions.jsonl` | one line per decision: step, animal, state, options, probabilities, sampled choice, latency, cached. **No briefing**: look it up in `briefings.json` by species | every step |
| `decisions.parquet` | the same rows plus `world`, `variant`, seeds, `batch`, `run` and the briefing; the dataset to combine across runs | at the end, also after a crash |
| `events.jsonl` | births and deaths with cause | every step |
| `ledger.jsonl` | the board after every step (`regrow` per cell, 0 = grass; animals) | every step |
| `replay.html` | the viewer (`--replay` or `scripts/render_run.py`) | on request |
| `pilot_report.json` | LoRA pilot runs only | at the end |

`meta.json` keys:

- **identity:** `run`, `batch`, `world`, `variant` (`""` for a current-patch run),
  `steps`, `seed`, `world_seed`
- **brains:** per species, the brain, its pinned `model_version`, profile, params
  and `params_hash`
- **patch:** `{version, overrides}`
- **state:** `status`, `started_utc`, `finished_utc`, `duration_s`, `steps_done`.
  `status` is `running` until the end, then `complete` or `failed`. A run that
  was killed outright stays `running`. Figures read only `complete` runs; training
  can still use a failed run's finished steps.
- **usage:** per `<brain>/<profile>` that counts it: decisions, requests, cached,
  `cost_usd` (Jev).
- **code:** `commit`, `dirty`, `python`, package `versions`.

## A run is current-patch only if

`variant` is empty, `patch.overrides` is `{}` and `dirty` is `false`. The run name
shows the first two at a glance: no `~` means no overrides.

## Checking that a run reproduces

`scripts/reproduce.py runs/<batch>` (or one run folder) reruns each run from its
`config.yaml` and seeds in a scratch folder, then compares `world.txt`, `briefings.json`,
`terrain.json`, `ledger.jsonl`, `events.jsonl` and `decisions.jsonl` record by record.
Only `latency_s` and `cached` are left out. It prints `same`, `DIFFERENT` (with the
first differing line and step) or `skipped` per run.

- It costs nothing. It covers `random`, `rules` and Jev. Jev answers from its cache only, so
  a request the run never made stops the rerun instead of paying. A Decider run is not rerun,
  because its numbers depend on the device; it shows as `skipped`. The cache-only rule does
  not cover `clef`, which is future work.
- Only complete runs on the current patch are rerun. Older ones show as `skipped`.
- The rerun is deleted afterwards and is not logged in `docs/run-log.md`.
- A difference usually means the code changed since the run, and the line says when
  the commit differs or either side had uncommitted changes. A changed brain profile is
  reported as such.

## Older folders

Folders from before this convention (`micro-seed0-20261128T…Z`, loose in `runs/`
or in hand-named batches) still load in figures, replays and training. They have
no `status` and count as complete. Their decision lines carry the briefing on
every row, and their ledgers also store `grass`. Leave them where they are.

## Commands

```
uv run python scripts/sweep.py configs/micro.yaml --batch balance-wolf-starve --why "wolves die by step 70"
uv run python scripts/sweep.py configs/herd.yaml --batch balance-herd-grazing --why "..." --variant configs/local/variants/flat.yaml
uv run python scripts/run_world.py configs/micro.yaml --batch try-jev-api --why "check the key" --steps 2 --brains sheep=jev wolf=jev
uv run python scripts/catalogue.py run micro-rules   # batch demo-micro-rules
uv run python scripts/make_figures.py configs/figures/default.yaml --runs-dir runs/20261129-balance-wolf-starve
uv run python scripts/render_run.py runs/20261129-balance-wolf-starve/micro_rules_100st_s0
uv run python scripts/pilot_lora.py configs/train/pilot-lora.yaml   # batch distill-pilot-lora
```

The LoRA pilot defaults to the batch `distill-<config name>` and puts its data run
there too. Run it twice on one day with an empty `data_run` and the second data run
stops with `FileExistsError`: pass another `--batch`, or set `data_run` to the first.

`--runs-dir` (default `runs`) is the parent of the batches. A worktree passes the
main checkout's `runs/` folder so the runs outlive the worktree.
