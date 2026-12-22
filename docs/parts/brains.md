# Brains

`src/herdmind/brains/`: the decision models. A brain gets a batch of Questions and
returns, for each, a probability per option. It never picks; the world samples.

## The brains

| Name | File | What it is |
|---|---|---|
| `random` | `uniform.py` | every option equally likely: what the world does with no intelligence. A behaviour counts only if a brain clearly beats this. |
| `rules` | `rules.py` | hand-written heuristics with soft weights (never zero), so runs stay random like the model brains. It reads the perception text and ignores the briefing. |
| `jev` | `jev.py` | the **teacher**: hosted Jev through OpenRouter's Decisions API. One request per animal, run in parallel; identical requests are answered from a disk cache. The only module allowed to use the network. |
| `decider` | `decider.py` | the **student**: Mapika Decider 2B running on your own machine (GPU), scoring every option in one pass. The `default` profile runs the base weights; `lora-jev-baseline-v1` loads the first trained adapter over them (see [distill.md](distill.md)). It needs the `train` extra (`uv sync --extra train`). A profile with `backend: llama_cpp`, such as `lora-jev-islands-v1`, runs a GGUF file with the adapter merged in, about 9x faster on Windows; it also needs the `gguf` extra ([decider-llama-cpp.md](../research/decider-llama-cpp.md)). |

`mixed` (`mixed.py`) is not a fifth way to decide: it makes a **hybrid world** by giving a
share of the animals one of these brains and the rest another. See below.

## Hybrid worlds

A `mixed` profile names two brains and the share of animals on the first:

```yaml
# configs/brains/mixed/jev-20-rules.yaml
share: 0.2
model: {brain: jev, profile: default}
rest: {brain: rules, profile: default}
```

Run it like any brain: `--brains wolf=mixed:jev-20-rules`, `--compare rules
mixed@rules-50-random`, or the catalogue setup `islands-half-rules`. Another share is
another profile file. The two must be different brains, not two profiles of one, because
logs and metrics tell them apart by name.

- **Who gets which brain** depends only on the animal's id, so it lasts for life. A newborn
  is assigned afresh, not given its parent's brain, so births keep the share steady; deaths
  can still move it, if one brain's animals live longer.
- The share applies to each species that uses the profile, to within an animal or two at
  the start.
- Every logged decision carries the brain that really made it; `meta.json` records both
  under `parts`, and usage and cost are counted per real brain.
- A hybrid run is its own scenario: never report it as a teacher or student result. The
  dataset builder refuses it, because its teacher rows show a population the teacher
  alone never produces ([jev-cost.md](../research/jev-cost.md), section 7).

## The contract (shared)

`brains/base.py` defines `Brain` and `Decision`:

- `decide_batch(questions) -> list[Decision]` is the only entry point; one call per
  brain per step (a brain shared by both species is called once).
- `Decision.probs` is aligned with `Question.options` and sums to 1. A missing
  probability is an error, never a silent zero.
- `Decision` also carries `latency_s`, `brain`, a pinned `model_version` and `cached`.

`brains/testing.py` has `check_brain_contract`, which every brain's test runs.

## Profiles: numbers in config

A brain is its logic in code plus a **profile**: `configs/brains/<brain>/<profile>.yaml`
(rules weights and distances; Jev's pinned model, timeout, retries, cache and spend cap;
Decider's pinned weights, device and batch size). `registry.py` builds brains by name
and profile, so nothing outside `brains/` imports a brain class. A world picks them:

```yaml
brains:
  sheep: rules                                # profile "default"
  wolf: {brain: jev, profile: default}
```

or on the command line: `--brains sheep=rules wolf=jev`. Each run's `meta.json` records
the brain, its pinned version, profile, params and a hash of the params.

## Money and secrets

Jev costs money (about $0.00003 per decision, see [jev-cost.md](../research/jev-cost.md)),
and each Jev profile has a spend cap per run (`max_cost_usd`). The key
comes only from `.env` (`OPENROUTER_API_KEY`); `scripts/jev_smoke.py` checks it. Tests
never call the real API: they use a fake backend.

## Adding a brain

Write the class with a `name`, a frozen params dataclass if it has numbers, a profile
YAML, register it in `registry.py` and give it a contract test.
