# Patch notes

The history of the shared world numbers. The current patch is `configs/balance/patch.yaml`;
the numbers themselves are the world YAMLs in `configs/`. Every run's `meta.json` records
`patch.version` and any personal overrides, so results can be matched to the numbers they ran on.

Owned by the `/balance` session. Newest at the top; never rewrite an old entry.

**Rules**

- Any change to a number in a world YAML ships as a new patch, in the same commit:
  bump `version` and `date` in `configs/balance/patch.yaml`, add an entry here.
- `MAJOR.MINOR.PATCH`: MINOR for a balance change to an existing world, MAJOR when results
  across the change should not be compared at all (e.g. a law changes meaning), PATCH for
  wording only (`description`, `goal`) or a new world that leaves existing ones untouched.
- Each change cites the BAL entry and the sweep (run-log line) that justified it.

**Template**

```
## <version> — <date>
- Summary: one line
- Changes: <world>: <key> old → new (BAL-NNN)
- Evidence: run-log entries <date / world / label>
- Open: BAL-NNN, ...
```

---

## 0.1.0 — 2026-11-28

- Summary: baseline. `micro` and `pack-hunters` as first written; no balance fix adopted.
- Changes: none (first patch).
- Evidence: BAL-001 and BAL-002 sweeps (5 seeds, `rules-0.2.0`), run before patches were tracked.
- Open: BAL-001 (wolves die out in `micro`), BAL-002 (sheep start-of-run starvation fix tested, not adopted).
