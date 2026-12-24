# World

`src/herdmind/world/`: the simulation itself. Wolves and sheep on a wrap-around
grid (a torus) with grass; each step every animal asks its brain and the world samples
what it does.

## A world is a YAML file

Every world is declared in `configs/<name>.yaml` (`islands.yaml` is the main one,
`baseline.yaml` has the same laws on an open, scattered map, `micro.yaml` and `herd.yaml` are
simpler). `baseline` and `islands` also differ in some numbers (wolf energy per kill, pack
bonus, hearing, grass regrowth), so comparing them does not isolate the effect of the map.
A world file holds:

- `grid`: size, how much starts as grass, bites per cell, regrowth time;
- `species.sheep` / `species.wolf`: *traits*, the numbers (count, energy, speed,
  vision, breeding threshold, ...);
- `laws`: which *law* of each family applies (below), plus the numbers a law reads;
- `brains`: which brain and profile each species uses;
- `steps`, `seed` (everything after the start) and `world_seed` (the starting layout).

`world/spec.py` turns the YAML into frozen dataclasses and checks it. It has no
defaults for world numbers: the YAML is the one place a number lives, so a code
change cannot move a world without anyone noticing.

## Laws

Traits say *how much*; laws say *what happens*. Each family has named kinds in
`world/laws/`, and a world picks one per family:

| Family | Kinds | Decides |
|---|---|---|
| predation | `always_kill`, `group_odds`, `herd_odds` | whether a wolf within `kill_radius` of a sheep eats it |
| breeding | `split`, `needs_mate` | whether an animal has a child this step |
| disease | `none`, `contagious` | whether an animal dies of illness |
| metabolism | `flat` | how much energy an animal burns |
| grazing | `random_order` | who gets the bites when sheep share a cell |

Every law also describes itself in a plain English sentence. Those sentences go into the
*briefing* each brain reads, so a brain learns the laws as facts, never as advice.

## Terrain, sight and hearing (optional)

A world can also declare these; one that leaves them out behaves as if they did not exist.

- `layout` (`world/layout.py`): a generated start instead of a uniform scatter. Rock ridges
  (walkable cells always stay connected), grass in islands, sheep in loose herds on grass,
  wolves in loose packs out of the sheep's sight, and a share of both placed alone. Drawn
  from `world_seed`, with no favoured place or direction.
- Rock: nobody can enter or cross it, nothing grows on it and it hides what is behind it.
  A blocked move is not offered as an option. Neighbour counts and `kill_radius` ignore it.
  The run folder keeps it in `terrain.json`.
- `grid.bare_slowdown`: an empty cell with no grass beside it regrows this many times
  slower, so grass creeps outwards from where it is but can never die out.
- `species.<kind>.hearing`: how far an animal hears others that moved in the last step, rock
  or not. It learns how many and roughly where, not how far; one that stayed put is silent.
- `fair_diagonals`: something seen on an exact diagonal is reported along either axis at
  random. Without it, it is always north or south, which favours that axis.

## One step

`world/model.py`, `WorldModel.step()`:

1. **Ask.** Every animal's perception (`world/perception.py`) goes through the question
   engine (`encoding/`); each brain answers its species' questions in **one batch call**.
2. **Sample.** The world draws one option per animal from the probabilities with the
   run's RNG. It never takes the most likely one (no argmax).
3. **Move**, all animals at once, then **graze** (sheep, in the grazing law's order;
   with `laws.eat_on_arrival` a sheep eats wherever it ends the step and has no "eat"
   option, otherwise only sheep that chose "eat grass here"),
   then **hunt** (wolves in random order). Because every animal moves before anyone eats or
   hunts, no outcome depends on who acted first.
4. **Upkeep.** Energy burn (death by starvation), then disease and breeding, judged on
   one snapshot of the survivors.
5. **Regrow** grass and write the board to the ledger.

## What a run leaves behind

`world/experiment.py` runs one world end to end into a run folder (see
[../runs.md](../runs.md)): the `ledger.jsonl` (the board after every step, from
`world/ledger.py`), `events.jsonl` (births and deaths with cause) and `decisions.jsonl`
(every question, its probabilities and the sampled choice, from `world/log.py`).
`world/sweep.py` repeats a world over seeds and reports head counts as mean ± std.
`world/reproduce.py` reruns a recorded run from its folder and checks that every board,
event and decision comes out the same (`scripts/reproduce.py`).

## Balance and patches

Whether a world is *viable* (nobody dies out in the first steps) is balance work, done
only in dedicated balance sessions and never tuned toward the behaviours we measure. The
current numbers are a **patch**: `configs/balance/patch.yaml` names the version,
`worlds.lock.yaml` freezes every number, and a test fails until a change ships with
`scripts/patch.py bump` (`world/patch.py`). Open problems are in `docs/balance/queue.yaml`
(`world/balance_queue.py`); the history is in `docs/patch-notes.md`.

Personal experiments go in the gitignored `configs/local/overrides.yaml` and apply only
with `--local`; such a run is named `<world>~local` so it is never taken for a
current-patch run.

## How to use it

```
uv run python scripts/run_world.py configs/micro.yaml --batch try-first-look --why "first run"
uv run python scripts/sweep.py configs/micro.yaml --batch eval-micro --why "baseline" --seeds 5
uv run python scripts/catalogue.py run micro-rules    # a ready-made setup (world/catalogue.py)
```
