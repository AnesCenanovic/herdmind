# Evaluation

`src/herdmind/eval/`: every number the write-up reports. Metrics are defined here
and only here; scripts and notebooks import them and never reimplement a formula. Each
metric has a test against a hand-computed example.

## Four kinds of metric

| Kind | File | Answers | Script |
|---|---|---|---|
| Decision | `metrics.py` | does the student answer like the teacher, and is it calibrated? | `scripts/fit_temperature.py <odds.json>`; also called from `notebooks/lora_train.ipynb` |
| World | `world_metrics.py` | what did the populations do: cycles, extinction, herding, pack hunting? | `scripts/world_metrics.py runs/<batch>` |
| Position bias | `position_bias.py` | does a brain still prefer a slot in the option list despite shuffling? | `scripts/position_bias.py runs/<batch>` |
| System | `system_metrics.py` | how fast and how expensive is each brain? | `scripts/system_metrics.py runs/<batch>` |

### Decision metrics (`metrics.py`, shared contract)

| Metric | Means |
|---|---|
| agreement | share of decisions where student and teacher put their top probability on the same option |
| KL(teacher‖student) | how far the student's distribution is from the teacher's (0 = identical) |
| ECE | calibration: when a model says "70 %", is it right about 70 % of the time? (15 equal bins) |
| Brier | squared error of the probabilities against the label |
| NLL | how surprised the model is by the label |

Every use states its label: teacher argmax, the sampled action or an outcome.
`metrics.py` also holds `position_excess`, which the position-bias report uses.

### World metrics (`world_metrics.py`)

What each metric means (peak size, lag window, burn-in, gates) is set in
`configs/metrics/world.yaml`, never in code. Clustering is compared with animals placed
at random on the same grid, so 1.0 means "no more grouped than chance". They are
reported, never tuned for. Definitions and background: [emergence-metrics.md](../research/emergence-metrics.md).

### System metrics (`system_metrics.py`)

Per brain: latency p50 and p95 over **uncached** decisions, cache hit rate and dollars
per 1000 decisions (NaN for brains that count no cost). Per run: decisions per second of
wall clock. Each brain measures latency its own way (Jev: request round trip; Decider:
batch time / batch size; rules and random report 0).

## Rules

- Aggregate over at least 5 seeds and report mean ± std, never a single run.
- Compare a brain with `random` on the same world before calling anything emergent.
- `world/sweep.py` only counts heads for balance work; it is not an evaluation metric.
