# Running Decider through llama.cpp

llama.cpp makes the student about 9 times faster on Windows than PyTorch, with nearly the same
answers. Measured 2026-12-17/18 on an RTX 4050 Laptop GPU (6 GB), Windows 11, llama-cpp-python 0.3.37
(CUDA 13.2 wheel). Code: the `llama_cpp` backend in `brains/decider.py`, `distill/export.py`,
`scripts/export_gguf.py`.

## Why

On Windows the `torch` backend runs Decider's linear-attention layers on PyTorch's reference
kernels (no Triton, so no `flash-linear-attention`): about 1.1 s a decision on islands, about
19 h for one 500-step seed. llama.cpp has its own CUDA kernels for these layers.

## Speed and agreement

| | torch (bf16, batch 16) | llama.cpp, Q8_0 GGUF |
|---|---|---|
| Time per decision, islands (~900-token prompts) | 1,116 ms | 123–127 ms |
| Time per decision, baseline | (not measured) | 80–85 ms |
| One islands step (~123 decisions) | ~137 s | ~15 s |

- **Base weights**, 300 questions from two Jev runs: Mapika's official `decider-2b-v12-Q8_0.gguf`
  and our own conversion (b13432, `--no-mtp`, Q8_0) both pick the same top option as torch on
  96.7 % of them, KL(torch ‖ GGUF) 0.0027, largest gap on one option 0.11. The two GGUF files
  give the same answers on every question; ours stores some linear-attention weights fused
  (newer llama.cpp layout).
- **With an adapter**: a random LoRA (rank 64, B ~ N(0, 0.002²)) merged and exported, against
  the torch brain loading the same adapter, 150 islands questions (seed 4): same top option
  95.3 %, KL 0.003. The base GGUF against the same torch run: 88.0 %, KL 0.028, so the merge
  carries the adapter's effect. Merged layers are saved in float32 so only the converter
  rounds them (rounding to bf16 first gave KL 0.005 on another random adapter).
- **With the trained adapter**: on 2,000 held-out decisions the exported islands adapter scores
  agreement 0.916 and KL 0.0225 against Jev; torch scored 0.92 and 0.023
  ([lora-pilot.md](lora-pilot.md)). Compare a new adapter this way before trusting world runs.
- Repeating a question gives exactly the same numbers (one prompt per decode, cleared cache).

## How to use it

1. `uv sync --extra train --extra gguf`.
2. A llama.cpp source checkout for the converter:
   `git clone --depth 1 --branch b13432 https://github.com/ggml-org/llama.cpp`.
3. Put the trained `adapter.pt` where the profile says (e.g. `data/adapters/lora-jev-islands-v1.pt`),
   then `uv run python scripts/export_gguf.py lora-jev-islands-v1 --llama-cpp <checkout>`
   (about a minute; writes the profile's `gguf` file).
4. Run with the profile, e.g. `--brains sheep=decider:lora-jev-islands-v1 wolf=decider:lora-jev-islands-v1`.

## Not measured

- Colab or Linux: PyPI has llama-cpp-python as source only, so `pip install` builds a CPU
  version unless CUDA build flags are set.
- Reading the briefing once per step and reusing it for every animal. Half of Decider's
  layers keep a recurrent state that llama.cpp cannot rewind, so it would need the state saved
  after the briefing and restored per animal.
- Two different GGUF profiles at once (one per species) on a 6 GB GPU: in the test above two
  loaded models spilled into shared memory and ran at ~1.1 s a decision.
