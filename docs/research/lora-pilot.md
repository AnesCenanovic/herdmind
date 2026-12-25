# Training the student with LoRA

Everything we measured while distilling Jev into Decider 2B, in order:

1. **Can a free GPU train it?** Yes. A timing pilot on a Colab T4 (2026-11-15) needs about
   1.7 hours for 10,000 rows, in float16.
2. **Can a 2B student learn the teacher?** Yes. After one pass over 10,000 Jev decisions, the
   first adapter picks Jev's top action 97 % of the time on held-out `baseline` rows
   (2026-12-13).
3. **How good is the student we use?** The `islands` adapter agrees with Jev on 92 % of
   held-out rows, with KL 0.023 and Brier 0.249 (2026-12-21).
4. **Does a temperature help?** A little: T = 0.93 lowers KL by about 8 %.
5. **Do soft labels matter?** Yes. A student trained on Jev's top pick alone agrees on 86 %
   and is far too sure of itself.

## What the pilot does

`scripts/pilot_lora.py` runs `distill/pilot.py` with `configs/train/pilot-lora.yaml`:

1. Runs the micro world with the rules brain and reads its `decisions.jsonl`
   (about 4,800 decisions; 2,000 are sampled). No API key is needed.
2. Loads `Mapika/decider-2b`, freezes it and adds LoRA adapters (rank 64, every
   linear layer except the output head), with gradient checkpointing.
3. Trains 60 optimizer steps at batch 8 against the logged distributions
   (KL loss; `labels: hard` switches to cross-entropy on the argmax).
4. Writes `runs/<yyyymmdd>-distill-pilot-lora/pilot-lora_decider_60st_s0/pilot_report.json`
   (the data run sits in the same batch; `docs/runs.md`): median seconds per
   step, seconds per 1,000 rows, peak GPU memory, the GPU, its compute capability
   and whether it reports bfloat16 support.

It checks whether bfloat16 and the fla/Triton kernels work on a T4-class GPU. A kernel
fallback shows up as a warning in the run's log; an out-of-memory run ends with
`status: "oom"` instead of a crash.

Seconds per step cover forward, backward and the optimizer update only; batch
preparation is left out. Downloading the weights at the pinned `revision` from
the Hugging Face Hub is the one network call.

The loss values say nothing about model quality: rules-brain labels, 60 steps.

## How to run it (Colab notebook, GPU runtime)

```
!git clone https://github.com/AnesCenanovic/herdmind.git
%cd herdmind
!pip install -q -e ".[train]"
!pip uninstall -q -y torchao
!python scripts/pilot_lora.py configs/train/pilot-lora.yaml
```

Then copy `pilot_report.json` out of the run folder. If the run ends with
`oom`, lower `batch_size`. The shipped config uses `dtype: float16`, the fast
path on a T4.

The `torchao` line is needed on Colab (2026-11-15 image): it ships
`torchao 0.10.0`, and `peft 0.21` refuses to add LoRA layers while a version
below 0.16 is installed. Nothing here uses `torchao`. The install line worked
on Colab as written; it was never tried on Kaggle.

The whole run took about 27 minutes on the T4, of which 6 were the first step.
The script logs every step, so do not pipe its output through `tail` if you
want to see progress.

## Results

| Platform | GPU | dtype | batch | status | s/step (median) | s per 1k rows | peak GB | fast kernels |
|---|---|---|---|---|---|---|---|---|
| Colab free | Tesla T4 (15.6 GB) | bfloat16 | 8 | ok | 21.7 | 2,706 | 5.8 | partly (see below) |
| Colab free | Tesla T4 (15.6 GB) | float16 | 8 | ok | 4.89 | 611 | 5.8 | partly (see below) |

One run per row, seed 0, 2026-11-15, 55 timed steps (5 warm-up steps left out).
The float16 row is the shipped config with only `dtype` changed.
Libraries: torch 2.14.1+cu130, peft 0.21.2, transformers 5.22.1, decider-ai
1.10.0, flash-linear-attention 0.6.0, triton 3.8.0. Weights: commit `7614a6c`
of `Mapika/decider-2b` (null in the first report, read from the download log;
the second report records it).

What the Colab reports say:

- **Memory is not the limit.** 4.1 GB after loading, 5.8 GB peak allocated
  (6.1 GB reserved) of 15.6 GB, with gradient checkpointing on. 67.3 M
  trainable parameters.
  Identical for both dtypes.
- **dtype decides the speed.** bfloat16: 21.7 s per step of 8 rows, about 166
  prompt tokens per second. float16: 4.89 s per step, about 733 tokens per
  second, so 4.4 times faster. Both are very steady (p95 within 1 % of the
  median). Prompts were 405 tokens on average, 412 at most.
- **bfloat16 runs on the T4 but should not be used there.** PyTorch reports
  `bf16_supported: true` (compute capability 7.5), yet it is the slow path.
  On a T4, train in float16.
- **The first step took 368 s (bfloat16) and 321 s (float16).** It is left out
  of the timing. Probably one-off kernel compilation (not confirmed). It is a
  fixed cost per session, about 5 to 6 minutes.
- **Losses are not comparable evidence.** The float16 run ended at 0.17 and
  the bfloat16 run at 0.10, with a noisier first ten steps in float16. One
  seed each and rules-brain labels. The real training run below is the better
  evidence that float16 training works.
- **Fast kernels: partly.** Triton imports and `flash-linear-attention` is
  installed, but `transformers` warned that `causal_conv1d_fn` fell back to its
  reference PyTorch implementation ("correct but much slower") because
  `causal_conv1d` is not installed. `flash-attn` is not installed either.

Not measured: `causal_conv1d` installed, gradient checkpointing off (memory
has room for it), a larger batch, and Kaggle. Each could only make the T4
faster than the float16 row.

## Platform decision

Rule of thumb: a fine-tune costs about `rows x epochs x (s per 1k rows) / 1000` seconds, and
must fit inside one session of the platform with room to spare.

One epoch over 10,000 rows on a free Colab T4, plus about 6 minutes of
start-up: about 7.5 hours in bfloat16 (too slow), about 1.7 hours in float16.

So a T4 with `dtype: float16` is enough at that scale, and we trained on Colab's free tier.
Long runs must save checkpoints, because a free Colab session can end without warning (the
first run's session expired shortly after it finished).

## First distillation check (2026-12-13)

The base Decider failed zero-shot on `baseline` (stopped at step 127: wolves near extinct,
"stay" in 45 % of sheep and 60 % of wolf decisions, first-option excess +0.13). Before any
larger training, one small LoRA asked whether the 2B student can learn the task at all.

- **Data:** `jev-baseline-v1` (`configs/train/dataset-jev.yaml`): 10,000 train rows from
  the seed-1 Jev baseline run, scored on 2,000 rows drawn from the seed-0 run (split by
  run, never by row).
- **Training:** the shipped pilot shape (rank 64, alpha 128, all linear layers, lr 1e-4,
  batch 8, KL to Jev's full distribution, float16), one pass, 1,250 steps, Colab T4.
  Loss fell from 0.59 (mean of the first 100 steps) to 0.022 (last 100). Each row is
  seen once, so the low loss is not memorised rows.
- **Notebook:** `notebooks/lora_train.ipynb`. Two Colab fixes it needed: put `src/` first on
  `sys.path` (the clone folder `/content/herdmind` shadows the package), and pin `flash-linear-attention==0.6.0` (a newer kernel asked for
  72 KB of shared memory; a T4 has 64 KB).

Scored on an RTX 3060, base and trained on the same 2,000 held-out rows (label: Jev's
distribution, and its argmax for agreement):

| measure | base | trained | Jev |
|---|---|---|---|
| agreement (top choice = Jev's) | 0.216 | 0.969 | |
| KL(Jev ‖ student) | 1.415 | 0.021 | |
| first-option excess | +0.116 | +0.011 | +0.012 |
| last-option excess | −0.067 | +0.002 | −0.004 |
| "stay" as top choice | 53.1 % | 1.3 % | 1.3 % |
| mean top probability | 0.596 | 0.727 | 0.727 |

Wolves gained most (agreement 0.06 → 0.97, "stay" 88 % → 4.3 %); sheep 0.28 → 0.97.
The remaining position lean matches Jev's own.

What this does not show: behaviour in a world. Held-out rows come from the same world,
patch and briefing; a student's own mistakes lead to states Jev never saw. The data also
predates two perception changes (the neighbour and ready-mate lines, and the tie-break in
[perception-tiebreak.md](perception-tiebreak.md)). One seed, one training run. The
`decider` brain loads this adapter through the profile `lora-jev-baseline-v1`.

Both gaps were closed on `islands`: a second adapter, `lora-jev-islands-v1`, trained on
10,000 fresh Jev decisions from seeds 0–3 of the five-seed islands runs, then ran the
world itself against Jev on the same five seeds. The results are in
[findings.md](../findings.md) and `docs/run-log.md` (2026-12-19/20).

## Islands adapter: calibration on held-out decisions (2026-12-21)

The training notebook scored the islands adapter with torch on 2,000 held-out seed-4 rows
(agreement 23 % → 92 %, KL 1.22 → 0.023) but did not measure calibration.

Re-scored here on the same 2,000 rows (the notebook's sample: `make_rng(0)`, the train
permutation first, then the first 2,000 of a permutation of the 31,532 seed-4 rows), through
the run-time path: profile `lora-jev-islands-v1`, llama.cpp, Q8_0 GGUF
(`Mapika/decider-2b@7614a6c7+lora-225853439e7d+gguf-c3194a1dc3f0`), 254 s on the 6 GB
laptop GPU. Labels: Jev's distribution for KL and its argmax for agreement; Jev's top pick
as the one-hot label for Brier, NLL and ECE. "Perfect copy" scores Jev's own distribution
against its own top pick, the best a student that copies Jev exactly can get. "Uniform" puts
1/n on each offered option.

| measure | Decider | perfect copy of Jev | uniform |
|---|---|---|---|
| agreement (top choice = Jev's) | 0.916 | 1 | |
| KL(Jev ‖ student) | 0.0225 | 0 | |
| Brier (vs Jev's top pick) | 0.249 | 0.218 | 0.790 |
| NLL (vs Jev's top pick) | 0.543 | 0.484 | |
| ECE (vs Jev's top pick, 15 bins) | 0.295 | 0.353 | |
| mean top probability | 0.622 | 0.647 | |

Agreement by species: sheep 0.952 (1,063 rows), wolves 0.875 (937).

- **Brier and NLL:** the student sits close to a perfect copy (Brier 0.249 against 0.218)
  and far from uniform (0.790). The gap to the perfect copy is what distillation has not
  learned yet.
- **ECE against Jev's top pick is not a useful score.** Jev's top pick is the label by
  definition, so Jev is "right" on every row while putting 0.65 on it on average, and scores
  0.353. The student scores better only because it misses 8 % of rows, which brings its
  accuracy closer to its confidence. ECE needs a label that is not derived from the teacher.
- **Probability match:** in 10 equal-width bins of Jev's probability over every offered
  option, the student's mean follows Jev's up to 0.5 and runs a little low above it (top
  bin: Jev 0.92, student 0.87). The student is slightly less sure than Jev on Jev's surest
  moves, as the mean top probability also shows. Over all 9,661 offered options, its
  probability is 0.03 away from Jev's on average (mean absolute difference).
- **llama.cpp matches the notebook:** 0.916 and 0.0225 against torch's 0.92 and 0.023.

Not done: confidence intervals (`bootstrap_ci`), all 31,532 seed-4 rows, and calibration
against outcomes (whether a move turned out well), for which no label is defined yet. The
scoring script was a one-off and is not in the repo.

### Temperature (2026-12-23)

The student is a little less sure than Jev, so one temperature was fitted: odds =
softmax(logits / T), and T below 1 sharpens them. It was fitted on 2,000 rows of seeds 0–3
that the adapter was not trained on (the notebook trained on the first 10,000 of the 20,000
train rows; these are the next 2,000), then tested on the 2,000 seed-4 rows above. The fit
minimises KL(Jev ‖ student) on Jev's full odds (`distill/calibrate.py`). The notebook saves
the odds it needs as `odds.json`; `scripts/fit_temperature.py <odds.json>` prints this table
(the intervals and the per-species values came from a one-off script).

**T = 0.93** (95 % bootstrap interval 0.925–0.935; sheep alone 0.915, wolves alone 0.95).

| measure, held-out seed 4 | T = 1 | T = 0.93 | perfect copy of Jev |
|---|---|---|---|
| agreement (top choice = Jev's) | 0.916 | 0.916 | 1 |
| KL(Jev ‖ student) | 0.0225 | 0.0207 | 0 |
| Brier (vs Jev's top pick) | 0.249 | 0.231 | 0.218 |
| NLL (vs Jev's top pick) | 0.543 | 0.508 | 0.484 |
| mean top probability | 0.622 | 0.646 | 0.647 |

- **The gain is real but small.** KL falls by 0.0019 (95 % interval 0.0015–0.0022), about
  8 %. The student is now as sure as Jev on average. What is left is not a matter of
  confidence, so no temperature can remove it. The top choice never changes with T.
- **Do not fit to Jev's top pick.** That fit runs to the edge of the search range (T = 0.5):
  Brier and NLL fall below a perfect copy's, while KL gets nine times worse (0.209). Against
  a teacher's top pick, lower is only better down to the perfect copy's score.
- The temperature is in its own profile, `lora-jev-islands-v1-t093`. The recorded islands
  runs used T = 1.0 (`lora-jev-islands-v1`), and no world has been run with 0.93 yet.

### Soft against hard labels (2026-12-23)

Soft labels train on Jev's full odds (KL); hard labels only on its top pick (cross-entropy).
A second adapter was trained with `LABELS = "hard"` in `notebooks/lora_train.ipynb`, on the
same 10,000 rows in the same order and with the same settings, so the labels are the only
difference. Scored on the 2,000 seed-4 rows above, with each student's own best temperature
from the 2,000 fit rows:

| measure | untrained | soft | soft, T = 0.93 | hard | hard, T = 3.15 | perfect copy of Jev |
|---|---|---|---|---|---|---|
| agreement (top choice = Jev's) | 0.228 | 0.916 | 0.916 | 0.859 | 0.859 | 1 |
| KL(Jev ‖ student) | 1.217 | 0.023 | 0.021 | 0.858 | 0.102 | 0 |
| Brier (vs Jev's top pick) | 0.976 | 0.249 | 0.231 | 0.187 | 0.278 | 0.218 |
| NLL (vs Jev's top pick) | 2.220 | 0.543 | 0.508 | 0.346 | 0.602 | 0.484 |
| ECE (vs Jev's top pick, 15 bins) | 0.345 | 0.295 | 0.271 | 0.025 | 0.245 | 0.353 |
| mean top probability | 0.572 | 0.622 | 0.646 | 0.878 | 0.614 | 0.647 |

- **Soft labels win.** Hard labels lose 5.7 points of agreement (95 % bootstrap interval
  4.2–7.2) and their KL is about 38 times higher.
- **The hard student is far too sure.** It puts more than 0.95 on one move in 62 % of
  decisions; Jev does so in 0.3 %. The world samples from these odds, so this should change
  how animals behave, not only how the student scores.
- **Temperature does not rescue it.** At its best value, T = 3.15, KL is still about five
  times the soft student's. Flatter odds cannot bring back how Jev ranks the other moves.
- **Its better Brier, NLL and ECE are not a win.** Their label is Jev's top pick, which is
  what hard labels train for, so the hard student even "beats" a perfect copy of Jev. Agreement
  and KL are the measures to compare on.

The untrained and hard columns were scored in the notebook (torch, Colab T4), the soft ones
through llama.cpp. The hard adapter was also run through llama.cpp on 400 of these rows: 399 of
the 400 top choices match and KL is 0.852 against the notebook's 0.855.

One training run per label kind, and the hard student has not run in a world. We keep the soft
adapter.

**Publishing the adapters** (Hugging Face Hub) is future work. TypeSafe's customer agreement
([section 3.3(b)](https://typesafe.ai/legal/mca), version of 17 December 2026) limits what may
be done with Jev's outputs, so it needs TypeSafe's permission first.

## Choices made for the pilot

- **Question text:** `question_text` in the pilot config and the Decider profile is "Which
  action do you take this step?", the same line as Jev's; a test checks this.
- **Briefing** is placed before the perceptions in the context
  (`distill/student.py: make_context`), in training and at run time.
- **LoRA alpha (128) and target modules** are ours; the card gives only rank
  and learning rate. Still unverified against the vendor's recipe.
