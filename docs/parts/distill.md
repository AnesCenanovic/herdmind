# Distillation

`src/herdmind/distill/`: teaching the small local student (Mapika Decider 2B) to
answer like the hosted teacher (Jev). The research question is whether it keeps the teacher's
behaviour and calibration at a fraction of the cost and latency; the answer so far is in
[findings.md](../findings.md).

We use two adapters, each trained on 10,000 Jev decisions: `lora-jev-baseline-v1` on the
`baseline` world and `lora-jev-islands-v1` on `islands`, the main world. The islands student
has been run against Jev on the same five seeds. A third adapter was trained on hard labels
as a comparison, and scored worse.

## The pipeline

```
Jev runs ──► decisions.parquet ──► build_dataset ──► train/val parquet ──► LoRA training ──► decider brain
 (runs/)       (world/log.py)       (dataset.py)       (data/datasets/)     (Colab notebook)    (brains/decider.py)
```

1. **Collect.** Run worlds with the `jev` brain. Every decision (question, options,
   Jev's full distribution) is logged and exported to `decisions.parquet`.
2. **Build the dataset** (`dataset.py`, `scripts/build_dataset.py
   configs/train/dataset-jev.yaml`): teacher rows only, exact duplicates dropped, split
   **by run** so near-identical steps never land in both train and validation, plus a
   data card with how often each action is Jev's top choice
   ([the islands one](../research/data-card-jev-islands-v1.md)). Output goes to the gitignored
   `data/datasets/<name>/`.
3. **Train** with LoRA: only a small adapter is trained instead of the whole model,
   which fits a free Colab T4. `notebooks/lora_train.ipynb` trains the student and scores
   it against Jev on held-out rows. `LABELS` picks what it learns: `soft` (Jev's full odds,
   the adapters we use) or `hard` (only Jev's top pick). It also saves `odds.json`, from
   which `scripts/fit_temperature.py` fits the student's temperature. The pilot, `pilot.py`
   (`scripts/pilot_lora.py configs/train/pilot-lora.yaml`), only times a few steps to
   show what training costs on a machine. [lora-pilot.md](../research/lora-pilot.md) has
   the pilot's timings and every adapter's scores.
4. **Use** the trained student as the `decider` brain (see [brains.md](brains.md)): a
   profile names the adapter file, e.g. `--brains sheep=decider:lora-jev-baseline-v1`. The
   file is gitignored; the profile says where to get it. The `default` profile runs the
   base weights. For fast runs, `scripts/export_gguf.py` merges the adapter into a GGUF file
   for llama.cpp (`backend: llama_cpp` profiles,
   [decider-llama-cpp.md](../research/decider-llama-cpp.md)).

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
