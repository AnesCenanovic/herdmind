# Data card: jev-islands-v1

- Teacher: `jev` (typesafe/jev-1.13-20260917)
- Patch: 1.0.5; batches: 20261218-eval-islands-final
- Runs: 15 (15 complete)
- Rows: 233610 teacher decisions, 233601 unique; train 20000 (target 20000), val 31532 (seeds [4])
- Label: the teacher's full distribution over the offered options, in the order it saw them; the hard label is its argmax.
- Split by run seed, never by row; val drops requests that also occur in train.

## Top-choice share (train)

### sheep
- move east 1 cell: 0.243
- move north 1 cell: 0.258
- move south 1 cell: 0.229
- move west 1 cell: 0.244
- stay in place: 0.027
- **Rare (< 0.02):** none

### wolf
- move east 1 cell: 0.222
- move north 1 cell: 0.205
- move south 1 cell: 0.216
- move west 1 cell: 0.211
- stay in place: 0.147
- **Rare (< 0.02):** none

## Sources

- 20261218-eval-islands-final/islands_jev_500st_s0: complete, 500 steps
- 20261218-eval-islands-final/islands_jev_500st_s1: complete, 500 steps
- 20261218-eval-islands-final/islands_jev_500st_s2: complete, 500 steps
- 20261218-eval-islands-final/islands_jev_500st_s3: complete, 500 steps
- 20261218-eval-islands-final/islands_jev_500st_s4: complete, 500 steps
- 20261218-eval-islands-final/islands_random_500st_s0: complete, 500 steps
- 20261218-eval-islands-final/islands_random_500st_s1: complete, 500 steps
- 20261218-eval-islands-final/islands_random_500st_s2: complete, 500 steps
- 20261218-eval-islands-final/islands_random_500st_s3: complete, 500 steps
- 20261218-eval-islands-final/islands_random_500st_s4: complete, 500 steps
- 20261218-eval-islands-final/islands_rules_500st_s0: complete, 500 steps
- 20261218-eval-islands-final/islands_rules_500st_s1: complete, 500 steps
- 20261218-eval-islands-final/islands_rules_500st_s2: complete, 500 steps
- 20261218-eval-islands-final/islands_rules_500st_s3: complete, 500 steps
- 20261218-eval-islands-final/islands_rules_500st_s4: complete, 500 steps
