# Distillation

`src/herdmind/distill/`: teaching the small local student (Mapika Decider 2B) to
answer like the hosted teacher (Jev). The research question is whether it keeps the
teacher's behaviour and calibration at a fraction of the cost and latency.

**Status:** collecting Jev decisions, building the dataset and a LoRA cost pilot exist.
Training a real student and loading its adapter in the `decider` brain are not on `main`
yet (backlog item 44): today `decider` runs the untrained base model.

## The pipeline

```
Jev runs ──► decisions.parquet ──► build_dataset ──► train/val parquet ──► LoRA training ──► decider brain
 (runs/)       (world/log.py)       (dataset.py)       (data/datasets/)     (pilot.py, Colab)   (brains/decider.py)
```

1. **Collect.** Run worlds with the `jev` brain. Every decision (question, options,
   Jev's full distribution) is logged and exported to `decisions.parquet`.
2. **Build the dataset** (`dataset.py`, `scripts/build_dataset.py
   configs/train/dataset-jev.yaml`): teacher rows only, exact duplicates dropped, split
   **by run** so near-identical steps never land in both train and validation, plus a
   data card with how often each action is Jev's top choice. Output goes to the
   gitignored `data/datasets/<name>/`.
3. **Train** with LoRA: only a small adapter is trained instead of the whole model,
   which fits a free Colab T4. What exists is the pilot, `pilot.py`
   (`scripts/pilot_lora.py configs/train/pilot-lora.yaml`): a few timed steps that answer
   what training costs on a machine (a platform question, not a quality one). It writes
   a timing report, not a usable student. `docs/research/lora-pilot.md` has the results
   so far. Full training is item 44.
4. **Use** the trained student as the `decider` brain (see [brains.md](brains.md)) once
   the brain can load an adapter (item 44); until then it runs the base weights.

## Same prompt in training and in the world

`student.py` builds the prompt and loads the pinned weights for **both** training and
the `decider` brain, so the student is asked at run time exactly as it was trained. The
question line must equal Jev's (a test checks the shipped profiles); otherwise we would
measure the wording, not the model.

## Rules

- `torch`, `peft` and `decider` come with the `train` extra (`uv sync --extra train`)
  and are imported inside functions, so the rest of the project and the fast tests run
  without them.
- `distill/` is the only place allowed to download weights, and only at a pinned Hub
  `revision`, never a branch.
- Datasets, checkpoints and `data/` are never committed.
