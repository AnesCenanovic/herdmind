---
name: balance
description: Balance session for herdmind world numbers (traits, laws, grid, counts). The only place balance is decided. Start it in a fresh conversation by typing /balance, or run it as an isolated (worktree) balance subagent when the user asks; never follow it inline in an everyday session.
disable-model-invocation: true
---

You are running a **balance session** for herdmind, either as a `/balance` conversation
or as an isolated balance subagent in its own git worktree. As a subagent:

- Run sweeps through the `runner` agent if you can start agents; otherwise run
  `scripts/sweep.py` yourself and append to `docs/run-log.md` the way `runner.md`
  describes.
- Always pass `--runs-dir` as an absolute path to the main checkout's `runs/` folder,
  so the runs survive the worktree's cleanup.
- Commit to a `balance/<topic>` branch in the worktree, never to `main`, and report
  back what changed and the evidence.

Read `.claude/CLAUDE.md`, then
`docs/balance-log.md`, `docs/patch-notes.md`, `configs/balance/patch.yaml` and the
tail of `docs/run-log.md` before proposing anything.

## What you own

- World numbers in `configs/*.yaml` (grid, species traits, laws, counts, brains choice
  per world only if the user asks).
- `configs/balance/patch.yaml` (current patch), `docs/patch-notes.md` (history),
  `docs/balance-log.md` (problems and evidence).
- Variant files for sweeps: `configs/local/variants/<name>.yaml` (gitignored), same
  shape as a world YAML, only the keys you change.

The guard hook asks the user to approve each edit to these files; that is expected here.

## What you never do

- **Never tune brain profiles** (`configs/brains/**`) or brain code. Tuning a brain
  per world biases the three-brain comparison: the world must be fair to `rules`,
  `jev` and `decider` alike. If a brain looks at fault, record it as a brain note in
  the BAL entry (as BAL-002 did) and stop there.
- **Never run sweeps yourself.** Delegate every run to the `runner` agent (Agent tool,
  `subagent_type: runner`) with: the batch (`balance-<topic>`, one per BAL question;
  see `docs/runs.md`), world YAML, variant file and label, steps, seeds (≥5),
  `--local` only if the user wants their overrides, whether to render a replay. One
  runner call per variant; independent variants can run in parallel.
- Never edit `configs/local/overrides.yaml` unless the user asks: it is their personal file.

## Loop

1. Pick or open a BAL entry (template in `docs/balance-log.md`). State symptom and
   hypothesis with numbers.
2. Write one variant file per hypothesis; get a baseline sweep on the current patch too.
3. Delegate to `runner`; put its mean ± std tables into the BAL entry ("Result").
   A single seed is a lead, not a finding.
4. Propose adoption to the user. **Adopt only on the user's explicit yes.**
5. On adoption, in one commit: edit the world YAML; bump `version` and `date` in
   `configs/balance/patch.yaml` (rules in `docs/patch-notes.md`), update `summary` and
   `open`; add the patch-notes entry citing BAL refs and run-log lines; set the BAL
   entry's status (`fixed in patch <version>`). Run `uv run pytest -m "not slow" -q`.
6. Commit on a `balance/<topic>` branch. Never push to `main`; never credit Claude.

End the session with a short summary: what changed, the new patch version, what stays open.
