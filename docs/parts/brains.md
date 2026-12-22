# Brains

`src/herdmind/brains/`: the decision models. A brain gets a batch of Questions and
returns, for each, a probability per option. It never picks; the world samples.

## The brains

| Name | File | What it is |
|---|---|---|
| `random` | `uniform.py` | every option equally likely: what the world does with no intelligence. A behaviour counts only if a brain clearly beats this. |
| `rules` | `rules.py` | hand-written heuristics with soft weights (never zero), so runs stay random like the model brains. It reads the perception text and ignores the briefing. |
| `jev` | `jev.py` | the **teacher**: hosted Jev through OpenRouter's Decisions API. One request per animal, run in parallel; identical requests are answered from a disk cache. The only module allowed to use the network. |
| `clef` | `clef.py` | the **fallback teacher**: Cloudflare's Clef 2 through Jev's client, in case Jev becomes unavailable. Same request, own name, cache and profile. Chosen in config, never switched to mid-run. Not run yet ([jev-decisions-api.md](../research/jev-decisions-api.md#fallback-teacher)). |
| `decider` | `decider.py` | the **student**: Mapika Decider 2B running on your own machine (GPU), scoring every option in one pass. The `default` profile runs the base weights; `lora-jev-baseline-v1` loads the first trained adapter over them (see [distill.md](distill.md)). It needs the `train` extra (`uv sync --extra train`). A profile with `backend: llama_cpp`, such as `lora-jev-islands-v1`, runs a GGUF file with the adapter merged in, about 9x faster on Windows; it also needs the `gguf` extra ([decider-llama-cpp.md](../research/decider-llama-cpp.md)). |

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
Clef 2 about six times that, and each profile of either has a spend cap per run
(`max_cost_usd`). The key comes only from `.env` (`OPENROUTER_API_KEY`); `scripts/jev_smoke.py` checks it. Tests
never call the real API: they use a fake backend.

## Adding a brain

Write the class with a `name`, a frozen params dataclass if it has numbers, a profile
YAML, register it in `registry.py` and give it a contract test.
