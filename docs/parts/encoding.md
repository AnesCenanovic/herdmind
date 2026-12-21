# Encoding

`src/herdmind/encoding/`: how what an animal senses becomes the question a brain
answers. It is the only door into a brain, so every brain is measured on exactly the
same input.

## The Question (shared contract)

`encoding/question.py`:

| Field | Holds |
|---|---|
| `agent_id`, `species` | who is asking |
| `state_text` | the perceptions, as text: what it sees, never what it should do |
| `options` | the actions it may take, **already shuffled** |
| `briefing` | the world's laws, the species' traits and its goal, stated as facts |

Changing this type changes every brain, so it is a shared contract that changes only by
team agreement.

## Files

- `actions.py`: the action vocabulary. Labels say what happens ("move north 2 cells",
  "stay in place", "eat grass here"; the last only for sheep in a world without
  `laws.eat_on_arrival`), never what is wise. A speed-2 animal gets both
  "1 cell" and "2 cells" moves. `from_label` maps a chosen label back to an action, so
  shuffling can never pick the wrong move.
- `state.py`: perceptions as text (`render`) and back (`parse`). The rules brain parses
  the same text the model brains read; it gets no side channel into the world. The
  wording is final: changing it would change every brain's input and invalidate the
  teacher data collected with it.
- `engine.py`: the question engine, the one place that builds a `Question`. It shuffles
  the options again for **every** query, because decision models prefer the first option.

What an animal can sense (distances, `vision`, neighbours within a law's radius) is
decided in `world/perception.py`; this part only decides how it is written down.

In a world with rock the text also says where the next cell is rock, and in a world with
hearing how many animals are heard out of sight in each direction:

```
rock next to you: north, east
sheep heard beyond sight: 5 west, 1 north
wolves heard beyond sight: none
```

## Rules

- Perceptions, not advice: "wolf 2 cells north", never "you should flee". Otherwise we
  measure our prompt instead of the model.
- The briefing states laws as facts ("wolves always kill a sheep they reach"), never as
  strategy. With `fair_diagonals` it also says what the sighting lines mean: only the
  nearest of each kind is listed, and a direction is the longer axis of a diagonal.
- Shuffle before every query; mapping back is by label.
- Whether the shuffling works is measured by the option-position bias metric (see
  [eval.md](eval.md)).
