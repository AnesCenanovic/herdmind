# Mapika Decider 2B as the student model

Why Decider 2B could be the student, and what running it on our machines showed. Written
2026-11-08, before any training, from the Hugging Face model card, the `Mapika/decider` GitHub
repo (read directly: `train.py`, `train.sh`, `calibrate.py`, `prompt.py`, `model.py`,
`infer.py`) and one smoke test on a laptop; updated since with what we did. Claims marked
*unverified* come from the vendor or third parties and were not tested by us.

## Summary

- Decider 2B is a usable student. Its weights are public under Apache 2.0, and it returns one
  probability per option in a single forward pass, which matches the `Brain` contract.
- Inference runs on a 6 GB Windows laptop GPU. PyTorch is slow there; llama.cpp is about 9
  times faster ([decider-llama-cpp.md](decider-llama-cpp.md)).
- Training does not fit on that laptop. All of ours ran on a free Colab T4 in float16
  ([lora-pilot.md](lora-pilot.md)).
- The vendor's training script is a full fine-tune with hard labels. We wrote our own LoRA
  training with soft labels (`distill/`).

## Weights and licence

| Item | Finding |
|---|---|
| Model | `Mapika/decider-2b` (v12), 2B dense, BF16 weights file 3.8 GB |
| Base | Qwen3.5-2B-Base (Gated DeltaNet + attention hybrid, 24 layers) |
| Weights licence | Apache 2.0, same as the base model |
| Code licence | Apache 2.0 (`decider-ai` package, repo `Mapika/decider`) |
| Training data | Mixed terms; some sets are non-commercial (ScienceQA, IconQA, TQA, RACE) |
| Access | Public files, no gating notice seen |

Aggregator sites disagree with the model card about base models and package versions; this
page uses only the card and the repo.

## What the model does

It is not a text generator. It reads a state and typed questions, each with an explicit
option list, and returns a probability distribution per question.

- Prompt layout (plain text), rendered by `decider/prompt.py`:

  ```
  Context:
  <state text>

  Question: <question text>
  Options:
  (A) <option 1>
  (B) <option 2>
  Answer: (
  ```

- Readout (`decider/model.py`): the hidden state at the final `(` is projected onto
  the LM-head rows of the letter tokens (A, B, C, ...) and softmaxed over the valid
  options. Letters are never generated.
- A choice question can have up to 255 options. Ours have 4 × speed moves + stay (+ eat for
  sheep): 5–6 at speed 1, 9–10 at speed 2, at most 14 at `MAX_SPEED` 3.
- The default context cap is 1536 tokens of state text.
- Question types: `choice`, `noul` (yes/no), `score`. We only need `choice`.
- Inference (`Decider.decide_batch`) does **not** shuffle options (`_NoShuffle`),
  so shuffling and un-shuffling stay in `encoding/`, as our rules require.
  Options containing words like "other" or "unsure" may be renamed internally
  (`neutralize_none`), so action labels avoid those words.
- The prompt has a question line, which our `Question` contract does not carry. The wording
  ("Which action do you take this step?") lives in each brain's profile as `question_text`,
  and a test checks that the Decider and Jev profiles use the same line.

### Calibration

The vendor scales probabilities by a temperature per question type, fitted on its own
validation rows: choice 2.465, score 2.833, noul 3.185. The default config sets yes/no to
0.05, which makes answers near 0 or 1 and breaks calibration.

Our profiles run the raw model (temperature 1.0), except `lora-jev-islands-v1-t093`: 0.93,
fitted to Jev's odds ([lora-pilot.md](lora-pilot.md)).

## The vendor's training

What the card says (v12): LoRA on the language model only, rank 64, learning rate
1e-4, 2 epochs, about 56 minutes on one B300, 39.5k text rows plus 18k image rows.
Unverified: the script for that recipe is not in the repo.

What the repo contains (`decider/train.py`, `scripts/train.sh`):

- Loss: `F.cross_entropy` against one integer gold index per question, with optional
  label smoothing and an optional Brier term. **No soft-label or KL path.**
- Full fine-tune: `model.parameters()` goes straight to AdamW (lr 1e-5, betas
  0.9/0.95, cosine schedule). No PEFT, no gradient checkpointing call, no explicit
  dtype in the script.
- Batching by token budget (default 16384 tokens per micro-batch, accumulation 2).
- `train.sh` targets one GH200 or H100-class GPU and about 1.3M examples.

`DecisionModel` returns raw logits with invalid options masked to `-inf`, and the loss lives
outside the module. That makes both of our changes small: a KL loss against Jev's
distribution (`distill_loss` in `distill/pilot.py`, with `labels: soft | hard`), and LoRA by
wrapping `lm.model` with PEFT.

## Smoke test on a Windows laptop (2026-11-08)

Machine: RTX 4050 Laptop GPU with **6 GB VRAM**, 23 GB RAM, Windows 11. A throwaway
Python 3.12 `uv` environment outside the repo. PyTorch 2.14.1+cu130,
`decider-ai` 1.10.0, `transformers` 5.22.2, `flash-linear-attention` 0.6.0.

| Check | Result |
|---|---|
| Model loads in BF16 | Yes, 3.76 GB allocated. First load 128 s (download), cached load 8 s |
| Default fast path (CUDA graphs compiled with Triton) | **Fails** with `TritonMissing`. Triton has no official Windows build |
| Eager mode (`use_graphs=False`) | Works. `flash-linear-attention` cannot use its kernels without Triton, so Transformers falls back to slower reference PyTorch code and warns about it |
| Output is a valid distribution | Yes: one value per option (4 and 5 options), sums to 1.000000 |
| Deterministic | Yes: identical probabilities on repeated calls |
| Option-order sensitivity | Reversing the option order moved individual probabilities by up to about 4 points on one toy prompt (0.251 to 0.211). Small test, but it supports the shuffle rule |
| Latency, batch 8 | 0.24 s (about 30 ms per decision) |
| Latency, batch 32 | 1.1 s (about 34 ms per decision) |
| Latency, batch 64 | 11 s (about 173 ms per decision) |
| Peak VRAM, batch 64 | 6.39 GB allocated on a 6.14 GB card |

The batch-64 slowdown is consistent with Windows spilling into shared system memory, which we
did not measure directly. The prompts were short toy ones: on `islands`, whose prompts are
about 900 tokens, PyTorch needs about 1.1 s per decision on this machine.

## Where we trained

The weights alone are 3.8 GB, so LoRA training does not fit in 6 GB. We used the free tier of
Google Colab, which gave us a T4 with 15.6 GB. Two risks we saw in advance turned out as
follows:

- **bfloat16** runs on a T4, but 4.4 times slower than float16, so we train in float16.
- **The fast linear-attention kernels** work on a T4 with `flash-linear-attention` 0.6.0.
  Newer versions ask for more shared memory than a T4 has, so 0.6.0 is pinned.

Kaggle's free GPUs were the fallback and were never used.

## Not known

- Whether the v12 LoRA recipe script is available anywhere.
- Quality on general tasks. All benchmark numbers on the card (for example Decision
  Index 38.17) are self-reported by the authors. On our own task we measured it
  ([lora-pilot.md](lora-pilot.md)).

## Sources

- [Mapika/decider-2b model card](https://huggingface.co/Mapika/decider-2b)
- [Mapika on Hugging Face](https://huggingface.co/Mapika)
- [Mapika/decider repo](https://github.com/Mapika/decider)
- [Qwen3.5-2B-Base](https://huggingface.co/Qwen/Qwen3.5-2B-Base)
