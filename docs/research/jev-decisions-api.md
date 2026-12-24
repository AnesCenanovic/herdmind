# The Jev Decisions API

How Jev is called, what it returns, and what our live checks confirmed. The first part was
written 2026-11-14, before the Jev brain existed, from OpenRouter's API reference for
`POST /api/alpha/decisions`, its Jev tutorial, two of its blog posts and the LiteLLM decisions
page. The live checks followed two weeks later.

## Summary

- **Jev returns a probability for every option.** A `choice` answer carries `choice`,
  `confidence` and `probabilities`, an object mapping each option name to a probability. That
  makes soft-label distillation possible.
- **The probabilities have two decimals.** Small ones become exact zeros: 19 % of the values
  in our first live check. The teacher's distribution has a resolution of 0.01, which matters
  for KL and for soft labels.
- **One state per request.** Each animal has its own perceptions, so it is one request per
  animal, sent in parallel.
- **Input tokens only, $0.042 per million.** What our runs cost is in
  [jev-cost.md](jev-cost.md).
- **Not deterministic.** Probabilities vary slightly from call to call and there is no seed,
  so reproducibility comes from a disk cache of the answers.
- **Not documented:** rate limits, maximum options per question, maximum questions per
  request, option-order sensitivity and streaming.

## Endpoint and models

| Item | Finding |
|---|---|
| Endpoint | `POST https://openrouter.ai/api/alpha/decisions`, bearer key. It is not the chat-completions endpoint, so chat SDKs do not work with it |
| Stability | Labelled **alpha**. The request and response shape may change |
| SDKs | Official `alpha.decisions.create` in the Python, TypeScript and Go SDKs. Our code uses `requests` and does not need them |
| Models | `typesafe/jev-1.13` (text only), `typesafe/jev-1.14` (released 2026-10-14, adds images and `box`), alias `~typesafe/jev-latest` |
| Version echo | The response field `model` gives the dated snapshot, e.g. `typesafe/jev-1.13-20260917` |
| Context | Jev 1.13: 64k tokens per request, of which 32k for state plus the longest question. A long-context mode (262k) switches on above about 32,000 bytes of text, and TypeSafe calls it "slower and less accurate". Our states are a few hundred bytes |

## Request

```json
{
  "model": "typesafe/jev-1.13",
  "state": "string, or a JSON object or array",
  "questions": {
    "<id>": {
      "type": "choice",
      "instructions": "optional question text",
      "criteria": {"<option name>": "guidance (string/object/array/null)"}
    }
  }
}
```

- Question types: `noul` (yes/no), `choice`, `score` (ordered levels, cap 10),
  `box` (1.14 only). We only need `choice`.
- The question id is **not sent to the model**. Meaning has to live in
  `instructions` and in the per-option `criteria` text, which Jev reads literally.
- Optional top-level fields: `provider` (routing preferences, e.g. `max_price`,
  `zdr`), `session_id`, `trace`, `user`, `assets` (images).
- No `temperature`, `seed`, `stream` or cache-control field exists in the schema.

## Response

Example from the API reference (abridged):

```json
{
  "model": "typesafe/jev-1.13-20260917",
  "provider": "TypeSafe",
  "answers": {
    "team": {
      "type": "choice",
      "choice": "payments",
      "confidence": 0.75,
      "probabilities": {"account": 0, "frontend": 0.16, "payments": 0.84}
    }
  },
  "usage": {"input_tokens": 476, "output_tokens": 70, "cost": 0.000019992}
}
```

- `choice` (string) and `type` are required; `confidence` and `probabilities` are
  optional in the schema. All examples (API reference, tutorial, both blog posts)
  include a probability for every option.
- `confidence` describes "how concentrated the distribution is", not whether the
  answer is correct, so we do not use it as a probability.
- The key order inside `probabilities` changes between calls. Index by option name.
- An answer can be `{"type": "refusal"}` with no probabilities. Other questions in
  the same request are still answered.
- The docs disagree on the unit of `cost`: the API reference says "credits", the
  tutorial says USD. Every documented `cost` value, and every reply we got, equals the input
  tokens times $0.042 per million.

## Limits, latency, batching

| Item | Finding |
|---|---|
| Questions per request | "As many as you want" (blog). Answered in parallel; they cannot see each other's answers. LiteLLM's proxy caps at 128, which is LiteLLM's limit, not Jev's |
| Options per choice | Not stated for Jev. LiteLLM validates 2–255 for this route. We have used up to 9 (the pilot's `pack-hunters` wolves); our maximum would be 14 (4 × speed moves + stay + eat at speed 3) |
| States per request | One. `state` may be an object or array, but that is still one context |
| Rate limits | Not stated. Only HTTP 429 is documented. We never hit one at 16 parallel requests |
| Latency | p50 0.194 s, p95 0.63–0.69 s on 40–60 requests (one OpenRouter blog run, 2026-09-19). Ours on `islands`: p50 0.207 s, p95 0.290 s |
| Streaming | Not available in the schema |

**Why not put many animals into one request?** Several questions can share one
`state`, so one could put every animal's perceptions into a single state and ask one
question per animal. That breaks two things: each animal would get other animals'
perceptions in its context, and TypeSafe says Jev loses accuracy with irrelevant
detail in the state. One request per animal keeps the question equal to what the Decider
student sees.

## Errors

Documented status codes: 400 (bad request), 401, 402 (out of credits), 403, 404,
413 (payload too large), 429 (rate limit), 500, 502 and 529 (provider error), 503,
524 (timeout). The body carries `error.code`, `error.message`, `error.metadata`.

## Calibration and determinism

- TypeSafe says Jev is calibrated "in aggregate": stated 0.8 means about 80 %
  correct across many answers. It publishes no ECE number, and we have not checked the claim.
- Probabilities vary slightly between identical calls. In
  [briefing-effect.md](briefing-effect.md), asking 300 questions twice moved 0.04 of the
  probability on average and changed the top choice in 3 % of sheep and 7 % of wolf decisions.
- Option-order sensitivity is not documented. The tutorial warns that rewording one
  option shifts probabilities on the others. We keep shuffling in `encoding/`.

## How our Jev brain uses it

`brains/jev.py` holds the only network code.

1. It reads `probabilities`, not `choice`, maps them by option name back to
   `Question.options` and renormalises them. A missing or unknown option, or a refusal, is an
   error: a missing probability is never a silent zero.
2. It sends one request per animal through a bounded thread pool and retries temporary
   errors with backoff.
3. Every answer goes into a disk cache, which is what makes a run reproducible. Answers from
   it are marked `cached=True`.
4. It sends `typesafe/jev-1.13` and stores the returned dated snapshot as
   `Decision.model_version`. Never use `~typesafe/jev-latest` in experiments. Whether a dated
   snapshot stays available after a newer one appears is not documented.
5. The question line, "Which action do you take this step?", is the same in the Jev and
   Decider profiles, and a test checks it.

A zero from the teacher needs care in distillation. Our KL clips at eps=1e-12, so it stays
finite, but a teacher's zero means the student is never penalised for probability it puts on
that option.

## Live checks

First live check, 2026-11-28: a 2-step `micro` run with Jev for both species
(`runs/micro-seed0-20261128T214130057246Z`, 95 requests, 16 in parallel). It is one run, so a
lead and not a measurement.

| Check | Result |
|---|---|
| `probabilities` covers every option | yes, 95 of 95 replies |
| Rounding | at most two decimals; 103 of 554 values (19 %) are exact zeros |
| Sum of `probabilities` | 1 within 1e-6 on all 95 replies |
| Our option labels (with spaces) | work with 5 and 6 options, and with 9 in the pilot that followed |
| Latency at 16 parallel | p50 0.50 s, p95 1.47 s, max 3.6 s, including our own queueing |
| Input tokens per decision | 687 mean, 693 max; $0.000029 per decision |
| Snapshot echoed | `typesafe/jev-1.13-20260917` on every reply |
| Listed price | $0.042 per million input tokens, $0 output |

Not checked: sensitivity to option order, the rate limit above 16 parallel requests, and the
vendor's statements that questions in one request are answered independently and that Jev is
calibrated in aggregate.

## Fallback teacher

**Future work.** The `clef` brain (`brains/clef.py`) sends Jev's request to another model
through the same client. Jev worked throughout, so we never needed it. Everything below is
read from OpenRouter's public pages (2026-12-21); **no live call was ever made**.

| | Jev 1.13 | Clef 2 |
|---|---|---|
| Model id | `typesafe/jev-1.13` | `cloudflare/clef-2` |
| Dated snapshot | `jev-1.13-20260917` | `clef-2-20261211` |
| Input price per million tokens | $0.042 | $0.24 |
| Context | 262k | 65k |

- **Why Clef and not a larger Decider.** Mapika has 4B and 12B models, but no Mapika model is
  in OpenRouter's list of decision models, so they would need our own GPU, not this client.
- **Why Clef 2 and not Clef.** The first `cloudflare/clef` has no dated snapshot and is
  served by three providers, one of them quantised, so a run could mix versions.
  Clef 2 has one provider and a dated snapshot.
- **Endpoint.** Clef uses `/api/v1/decisions`. The docs say it takes the same body and gives
  the same answers as `/api/alpha/decisions`, which the Jev profile keeps.
- **Cost.** Estimated from the price ratio (5.7), as Clef's own token count is unknown. Jev
  paid $0.000049 per request on `islands`, so Clef 2 would pay about $0.00028, and a 500-step
  run that cost Jev $1.36 to $3.03 would cost $8 to $17. The profile keeps the $5 cap, so such
  a run stops early unless the cap is raised on purpose.
- **Teachers are never mixed.** The brain name is `clef` in logs, run names and
  `DatasetConfig.teacher`, and its cache folder is its own.
- **To check first.** Whether the probabilities cover every option (the docs make them
  optional), how they are rounded, whether `usage.cost` is present, and which snapshot is
  echoed.

## Sources

- [OpenRouter API reference: Submit a Decisions request](https://openrouter.ai/docs/api/api-reference/alphadecisions/submit-a-decisions-request)
- [OpenRouter: the Decisions guide](https://openrouter.ai/docs/guides/features/decisions),
  [Clef 2](https://openrouter.ai/cloudflare/clef-2) and
  [Clef](https://openrouter.ai/cloudflare/clef) (read 2026-12-21)
- [OpenRouter Jev tutorial](https://openrouter.ai/docs/guides/community/jev-tutorial)
- [OpenRouter blog: What is Jev?](https://openrouter.ai/blog/insights/what-is-jev/)
- [OpenRouter blog: Jev vs LLM](https://openrouter.ai/blog/tutorials/jev-vs-llm-when-to-use-each/)
- [LiteLLM: Decisions](https://docs.litellm.ai/docs/decisions) (proxy limits, not Jev limits)
- TypeSafe docs cited by the pages above but not read: docs.typesafe.ai/models,
  docs.typesafe.ai/confidence, docs.typesafe.ai/concepts/system-one
