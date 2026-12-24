# The parts of herdmind

One page per part of the code: what it is for, the files that matter, how to use it and its
rules. What the project found is in [../findings.md](../findings.md).

```
configs/<world>.yaml ──► world/ ──perception──► encoding/ ──Question──► brains/
                          ▲                                               │
                          └──────────── sample one action ◄── probs ──────┘
                          │
                          ▼  every step
                 runs/<batch>/<run>/  (ledger, events, decisions, meta)
                          │
          ┌───────────────┼──────────────────┐
          ▼               ▼                  ▼
        eval/        plots/, demo/, app/    distill/
     (numbers)      (figures, replays)  (train the student)
```

| Part | Page | In one line |
|---|---|---|
| World | [world.md](world.md) | the grid, the animals, the laws and the step loop; worlds are YAML |
| Encoding | [encoding.md](encoding.md) | turns what an animal senses into a Question with shuffled options |
| Brains | [brains.md](brains.md) | `random`, `rules`, `jev` (teacher), `decider` (student) and `clef` (a second teacher, future work): probabilities, never actions |
| Evaluation | [eval.md](eval.md) | decision, world, position-bias and system metrics, read from run folders |
| Distillation | [distill.md](distill.md) | teacher decisions → dataset → LoRA training of the student |
| Viewing | [viewing.md](viewing.md) | figures, replays, the live view and the app |
| Runs | [../runs.md](../runs.md) | how run folders and batches are named and what each file holds |

`common/` is small and shared by all of them: `seeding.py` (the only source of
randomness), `config.py` (YAML → frozen dataclass, unknown keys fail) and `run.py` (the
one place that builds run and batch names, see [../runs.md](../runs.md)).

The project rules behind these pages are in `.claude/CLAUDE.md`.
