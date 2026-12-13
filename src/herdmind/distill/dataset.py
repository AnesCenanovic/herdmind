"""Training rows for distillation: read from run folders, built into a dataset.

A run's decision log already is the data: every row holds what a brain was shown
and the full distribution it answered with. This module only reads and filters it,
so training never re-derives a question outside the question engine. No torch here;
the rows are plain records that any trainer can consume.

``load_rows`` reads one run (the LoRA pilot). ``build_dataset`` combines many runs'
``decisions.parquet`` into the training set (item 41): teacher rows only, exact
duplicates dropped, split by run so near-identical consecutive steps never sit on
both sides, and a report of how often each action is the teacher's top choice.
"""

from __future__ import annotations

import json
import logging
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from herdmind.brains.base import PROB_SUM_TOL
from herdmind.common.run import read_meta
from herdmind.common.seeding import make_rng
from herdmind.distill.student import make_context
from herdmind.world.log import DECISIONS_FILE, DECISIONS_PARQUET, read_briefings, read_decisions

logger = logging.getLogger(__name__)

SPLITS = ("train", "val")
CARD_FILE = "card.json"
CARD_MD = "data_card.md"
# What a dataset row keeps: enough to rebuild the student's prompt and trace the row
# back to its run. Strings repeat (briefing), and parquet's dictionary encoding stores
# each distinct one once.
ROW_SCHEMA = pa.schema(
    [
        ("world", pa.string()),
        ("seed", pa.int64()),
        ("batch", pa.string()),
        ("run", pa.string()),  # unique only within its batch
        ("step", pa.int32()),
        ("species", pa.string()),
        ("briefing", pa.string()),
        ("state_text", pa.string()),
        ("options", pa.list_(pa.string())),
        ("probs", pa.list_(pa.float64())),
        ("model_version", pa.string()),
    ]
)


@dataclass(frozen=True)
class DistillRow:
    """One logged decision as a training example.

    ``probs`` is the teacher's distribution, aligned with ``options`` in the
    order the teacher saw them (already shuffled by ``encoding/``).
    """

    context: str
    options: tuple[str, ...]
    probs: tuple[float, ...]

    def __post_init__(self) -> None:
        # A missing probability is an error, not a silent zero (Brain contract).
        if len(self.probs) != len(self.options):
            raise ValueError(f"{len(self.probs)} probs for {len(self.options)} options")
        if abs(sum(self.probs) - 1.0) > PROB_SUM_TOL:
            raise ValueError(f"probs must sum to 1, got {sum(self.probs)}")

    @property
    def teacher_argmax(self) -> int:
        """Index of the teacher's top option: the hard label."""
        return int(np.argmax(self.probs))


def load_rows(run_dir: str | Path, limit: int, rng: np.random.Generator) -> list[DistillRow]:
    """Read up to ``limit`` decisions from a run folder, sampled without replacement.

    Args:
        run_dir: Run folder holding ``decisions.jsonl`` and ``briefings.json``.
        limit: Largest number of rows to return; fewer if the run is smaller.
        rng: Picks which rows are kept, so a subset is reproducible.

    Returns:
        The kept rows in a random order.

    Raises:
        ValueError: If the run has no decisions, or a row is malformed.
    """
    run_dir = Path(run_dir)
    briefings = read_briefings(run_dir)
    records = list(read_decisions(run_dir / DECISIONS_FILE))  # drops a killed run's cut-off line
    if not records:
        raise ValueError(f"no decisions in {run_dir}")
    keep = rng.permutation(len(records))[:limit]
    return [_to_row(records[i], briefings) for i in keep]


def _to_row(rec: dict, briefings: dict[str, str]) -> DistillRow:
    # Older logs carry the briefing per line; a species with none at all is an error,
    # not a context silently missing the world's laws.
    briefing = rec.get("briefing") or briefings[rec["species"]]
    return DistillRow(
        context=make_context(briefing, rec["state_text"]),
        options=tuple(rec["options"]),
        probs=tuple(rec["probs"]),
    )


@dataclass(frozen=True)
class DatasetConfig:
    """One dataset build; ``configs/train/<name>.yaml`` holds the values (every field required)."""

    name: str
    batches: tuple[str, ...]  # batch folder names under the runs folder
    teacher: str  # only rows this brain answered are training data
    target_rows: int  # train rows kept after dedupe (fewer if fewer exist)
    val_seeds: tuple[int, ...]  # runs with these seeds are the validation split
    rare_share: float  # an action is flagged if it is the top choice less often
    seed: int  # picks which train rows are kept when there are more than the target

    def __post_init__(self) -> None:
        if not self.batches:
            raise ValueError("name at least one batch to read")
        if self.target_rows < 1 or not 0 < self.rare_share < 1:
            raise ValueError("need target_rows >= 1 and 0 < rare_share < 1")


def row_key(row: dict) -> tuple:
    """What makes two rows the same request: briefing, perceptions and option order.

    Identical requests get the same cached teacher answer, so they are true copies. The
    same state with the options in another order is a different request with a
    different answer, and is kept: it teaches the student to ignore option position.
    """
    return (row["briefing"], row["state_text"], tuple(row["options"]))


def dedupe(rows: Iterable[dict]) -> list[dict]:
    """``rows`` without repeated requests, keeping the first of each."""
    seen: set[tuple] = set()
    out = []
    for r in rows:
        k = row_key(r)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def split_by_run(rows: Sequence[dict], val_seeds: Sequence[int]) -> dict[str, list[dict]]:
    """Train and val by run seed, never by row; val drops states also seen in train.

    Consecutive steps of one run are near copies, so a row-level split would let the
    model see the validation set while training. A val row is dropped if train holds
    the same briefing and perceptions in any option order: the student has seen it.
    """
    val_set = set(val_seeds)
    train = [r for r in rows if r["seed"] not in val_set]
    in_train = {(r["briefing"], r["state_text"]) for r in train}
    val = [
        r for r in rows if r["seed"] in val_set and (r["briefing"], r["state_text"]) not in in_train
    ]
    return {"train": train, "val": val}


def label_shares(rows: Iterable[dict]) -> dict[str, dict[str, float]]:
    """Per species, how often each option label is the teacher's top choice."""
    counts: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        counts[r["species"]][r["options"][int(np.argmax(r["probs"]))]] += 1
    return {
        sp: {label: n / sum(c.values()) for label, n in sorted(c.items())}
        for sp, c in sorted(counts.items())
    }


def build_dataset(cfg: DatasetConfig, runs_dir: str | Path, out_dir: str | Path) -> Path:
    """Build ``out_dir/<name>/`` (train/val parquet, card.json, data_card.md); return it.

    Raises:
        ValueError: If no teacher rows are found, the runs mix patches, overrides or
            scenarios, or a species saw more than one briefing in a world (the student must learn
            from one prompt layout, not a briefing change mid-collection).
    """
    runs = _run_dirs(Path(runs_dir), cfg.batches)
    if not runs:
        raise ValueError(f"no run with {DECISIONS_PARQUET} in {cfg.batches}")
    sources = [_source(run) for run in runs]
    # From meta.json alone, so a mixed collection fails before any parquet is read.
    patches = {(s["patch"], json.dumps(s["overrides"], sort_keys=True)) for s in sources}
    if len(patches) != 1:
        raise ValueError(f"runs mix patches or overrides: {sorted(patches)}")
    # Same patch and same briefing as a plain run, so nothing else would catch a held-out
    # drought run leaking into the training rows.
    scenarios = {json.dumps(s["scenario"], sort_keys=True) for s in sources}
    if len(scenarios) != 1:
        raise ValueError(f"runs mix scenarios: {sorted(scenarios)}")
    rows = [r for run in runs for r in _teacher_rows(run / DECISIONS_PARQUET, cfg.teacher)]
    if not rows:
        raise ValueError(f"no {cfg.teacher!r} decisions in {cfg.batches}")
    briefings = _one_briefing_each(rows)

    unique = dedupe(rows)
    splits = split_by_run(unique, cfg.val_seeds)
    rng = make_rng(cfg.seed)
    if len(splits["train"]) > cfg.target_rows:
        keep = np.sort(rng.choice(len(splits["train"]), cfg.target_rows, replace=False))
        splits["train"] = [splits["train"][i] for i in keep]
    shares = {name: label_shares(split) for name, split in splits.items()}
    card = {
        "config": asdict(cfg),
        "patch": sources[0]["patch"],
        "sources": sources,
        "rows": {
            "teacher_decisions": len(rows),
            "unique": len(unique),
            **{name: len(split) for name, split in splits.items()},
        },
        "model_versions": sorted({r["model_version"] for r in rows}),
        "briefings": {f"{w}/{sp}": b for (w, sp), b in sorted(briefings.items())},
        "top_choice_share": shares,
        "rare_actions": {
            sp: [label for label, share in by_label.items() if share < cfg.rare_share]
            for sp, by_label in shares["train"].items()
        },
    }
    out = Path(out_dir) / cfg.name
    out.mkdir(parents=True, exist_ok=True)
    for name, split in splits.items():
        table = pa.Table.from_pylist(split, schema=ROW_SCHEMA)
        pq.write_table(table, out / f"{name}.parquet", use_dictionary=True)
    (out / CARD_FILE).write_text(json.dumps(card, indent=2), encoding="utf-8")
    (out / CARD_MD).write_text(render_card(card), encoding="utf-8")
    logger.info("dataset %s: %s", out, card["rows"])
    return out


def load_dataset_rows(path: str | Path) -> list[DistillRow]:
    """One split of a built dataset (``.../train.parquet``) as training rows."""
    table = pq.read_table(path, columns=["briefing", "state_text", "options", "probs"])
    return [
        DistillRow(
            make_context(r["briefing"], r["state_text"]), tuple(r["options"]), tuple(r["probs"])
        )
        for r in table.to_pylist()
    ]


def render_card(card: dict) -> str:
    """The data card as Markdown: what a reader needs to trust or reuse the dataset."""
    cfg, rows = card["config"], card["rows"]
    lines = [
        f"# Data card: {cfg['name']}",
        "",
        f"- Teacher: `{cfg['teacher']}` ({', '.join(card['model_versions'])})",
        f"- Patch: {card['patch']}; batches: {', '.join(cfg['batches'])}",
        f"- Scenario: {(card['sources'][0].get('scenario') or {}).get('name', 'none')}",
        f"- Runs: {len(card['sources'])} "
        f"({sum(s['status'] == 'complete' for s in card['sources'])} complete)",
        f"- Rows: {rows['teacher_decisions']} teacher decisions, {rows['unique']} unique; "
        f"train {rows['train']} (target {cfg['target_rows']}), val {rows['val']} "
        f"(seeds {list(cfg['val_seeds'])})",
        "- Label: the teacher's full distribution over the offered options, in the "
        "order it saw them; the hard label is its argmax.",
        "- Split by run seed, never by row; val drops requests that also occur in train.",
        "",
        "## Top-choice share (train)",
        "",
    ]
    for sp, by_label in card["top_choice_share"]["train"].items():
        lines.append(f"### {sp}")
        lines += [f"- {label}: {share:.3f}" for label, share in by_label.items()]
        rare = card["rare_actions"].get(sp, [])
        lines += [f"- **Rare (< {cfg['rare_share']}):** {', '.join(rare) or 'none'}", ""]
    lines += ["## Sources", ""]
    lines += [f"- {s['run']}: {s['status']}, {s['steps_done']} steps" for s in card["sources"]]
    return "\n".join(lines) + "\n"


def _run_dirs(runs_dir: Path, batches: Sequence[str]) -> list[Path]:
    out = []
    for b in batches:
        batch = runs_dir / b
        if not batch.is_dir():
            raise FileNotFoundError(f"no batch {batch}")
        out += sorted(d for d in batch.iterdir() if (d / DECISIONS_PARQUET).is_file())
    return out


def _source(run: Path) -> dict:
    """What the data card keeps about one run, from its meta.json."""
    meta = read_meta(run)
    if "patch" not in meta:
        raise ValueError(f"{run} predates the patch record; it cannot join a dataset")
    return {
        "run": f"{run.parent.name}/{run.name}",
        "status": meta["status"],
        "steps_done": meta.get("steps_done"),
        "patch": meta["patch"]["version"],
        "overrides": meta["patch"]["overrides"],
        "scenario": meta.get("scenario"),  # None: a plain run, or one from before scenarios
        "usage": meta.get("usage", {}),
    }


def _teacher_rows(path: Path, teacher: str) -> list[dict]:
    # Filter in Arrow and read briefings as a dictionary, so only teacher rows become
    # Python objects and each briefing string is held once, not once per row.
    table = pq.read_table(path, columns=[*ROW_SCHEMA.names, "brain"], read_dictionary=["briefing"])
    table = table.filter(pc.equal(table["brain"], teacher)).drop_columns(["brain"])
    interned: dict[str, str] = {}
    rows = table.to_pylist()
    for r in rows:
        r["briefing"] = interned.setdefault(r["briefing"], r["briefing"])
    return rows


def _one_briefing_each(rows: Iterable[dict]) -> dict[tuple[str, str], str]:
    seen: dict[tuple[str, str], str] = {}
    for r in rows:
        k = (r["world"], r["species"])
        if seen.setdefault(k, r["briefing"]) != r["briefing"]:
            raise ValueError(f"{k[0]}/{k[1]} saw more than one briefing")
    return seen
