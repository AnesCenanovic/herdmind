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
- Work only inside the worktree folder you were given: every file you read to change,
  edit or run from must be under it (the main checkout is someone else's work).
- Commit to a `balance/<topic>` branch in the worktree, never to `main`, and report
  back what changed and the evidence.

Read `.claude/CLAUDE.md`, then the queue `docs/balance/queue.yaml`,
`docs/patch-notes.md`, `configs/balance/patch.yaml` and the tail of `docs/run-log.md`
before proposing anything. `docs/balance-log.md` is the archive from before the queue:
read an old entry when an issue points at it, never add to it.

## What you own

- World numbers in `configs/*.yaml` (grid, species traits, laws, counts, brains choice
  per world only if the user asks), and the law code in `world/laws/`.
- `docs/balance/queue.yaml`: every balance issue, one strict entry each. The fields and
  rules are in `world/balance_queue.py` (`Issue`, `check_queue`); a test enforces them.
  Status runs `noticed → investigating → proposed`, then `fixed` (with `patch`) or
  `discarded` (with the reason in `decision`). Ids are `BAL-NNN`, appended, never reused.
  Run tables stay in `docs/run-log.md`; `evidence` lists text from it (batch names).
- `configs/balance/patch.yaml` and `configs/balance/worlds.lock.yaml`: written only by
  `scripts/patch.py bump`, never by hand. `docs/patch-notes.md`: the archive of every
  patch; `bump` adds the entry, you fill in its summary and evidence.
- Retired worlds: `docs/balance/retired/<world>.yaml`, the YAML as it last ran with a
  header naming the patch that retired it and the queue issue with the lesson. Not run.
- Variant files for sweeps: `configs/local/variants/<name>.yaml` (gitignored), same
  shape as a world YAML, only the keys you change.

The guard hook asks the user to approve each edit to these files; that is expected here.

## What you never do

- **Never tune brain profiles** (`configs/brains/**`) or brain code. Tuning a brain
  per world biases the three-brain comparison: the world must be fair to `rules`,
  `jev` and `decider` alike. If a brain looks at fault, say so in the issue's
  `decision` (as BAL-002 did) and stop there.
- **Never run sweeps yourself.** Delegate every run to the `runner` agent (Agent tool,
  `subagent_type: runner`) with: the batch (`balance-<topic>`, one per queue issue;
  see `docs/runs.md`), world YAML, variant file and label, steps, seeds (≥5),
  `--local` only if the user wants their overrides, whether to render a replay. One
  runner call per variant; independent variants can run in parallel.
- Never edit `configs/local/overrides.yaml` unless the user asks: it is their personal file.

## Loop

1. Pick an issue from the queue, or append one as `noticed` (anyone may notice
   something; a symptom in one line is enough). Move it to `investigating` when you
   start, and state the hypothesis to the user with numbers.
2. Write one variant file per hypothesis; get a baseline sweep on the current patch too.
3. Delegate to `runner`; its tables land in `docs/run-log.md`. Add the batch names to
   the issue's `evidence`. A single seed is a lead, not a finding.
4. Set the issue to `proposed` and put the change to the user. **Adopt only on the
   user's explicit yes**; on a no, set it to `discarded` with the reason.
5. On adoption: edit the world YAML (or law code); `uv run python scripts/patch.py diff`
   must show exactly the change you mean. Then `uv run python scripts/patch.py bump
   <major|minor|patch> --fixes BAL-NNN` (which level: rules in `docs/patch-notes.md`;
   `--fixes` keeps the issue off the entry's "Open" list), fill in the new
   patch-notes entry's summary and evidence, and set the issue to `fixed` with `patch`,
   `closed` and `decision`. Run `uv run pytest -m "not slow" -q`; the lock and queue
   tests must pass. All of this is one commit.
6. Commit on a `balance/<topic>` branch. Never push to `main`; never credit Claude.

End the session with a short summary: what changed, the new patch version, which
issues are still open.
