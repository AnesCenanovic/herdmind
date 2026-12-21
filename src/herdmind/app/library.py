"""The run library: batches and runs read from ``runs/``, shaped for the app's pages.

Everything here only reads run folders (``docs/runs.md``). Population series come from
``events.jsonl`` (births minus deaths per step), not the ledger: a 500-step islands ledger
is several MB while its events are a few hundred KB, and the library draws a sparkline for
every run. Results are cached in memory by file size and time, so a page reload is cheap
and a run that is still being written is read again.

Only batches that follow the convention (``<yyyymmdd>-<purpose>-<slug>/`` with a
``batch.json``) are listed; older folders in ``runs/`` are counted, not shown.
"""

from __future__ import annotations

import json
import logging
import re
import statistics
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from omegaconf import OmegaConf

from herdmind.common.config import DEFAULT_PROFILE
from herdmind.common.run import BATCH_FILE, COMPLETE, META_FILE, PURPOSES, read_meta
from herdmind.plots.replay import Labels, frame, replay_data, shown_max
from herdmind.world.ledger import LEDGER_FILE, BoardState, read_jsonl, read_terrain
from herdmind.world.log import DECISIONS_FILE, EVENTS_FILE
from herdmind.world.spec import SPECIES

logger = logging.getLogger(__name__)

CONFIG_FILE = "config.yaml"
PARQUET_FILE = "decisions.parquet"
CAUSES = ("eaten", "starved", "disease")
_BATCH = re.compile(rf"(\d{{8}})-({'|'.join(PURPOSES)})-([a-z0-9-]+)")
# A folder name is one path part with no dots or separators, checked before it touches disk.
_SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._~@+-]*")


@dataclass(frozen=True)
class Series:
    """A run's populations per step, and its births and deaths per step, from its events."""

    sheep: tuple[int, ...]
    wolf: tuple[int, ...]
    births: tuple[int, ...]
    deaths: dict[str, tuple[int, ...]]  # cause -> deaths per step


@dataclass(frozen=True)
class RunStats:
    """The headline numbers of one run, all read from its events."""

    sheep_end: int
    wolf_end: int
    sheep_peak: int
    sheep_peak_step: int
    wolf_peak: int
    wolf_peak_step: int
    sheep_extinct: int | None  # first step with no sheep left; None if they survive
    wolf_extinct: int | None
    eaten: int
    starved: int
    disease: int
    births: int  # after the start


@dataclass(frozen=True)
class RunEntry:
    """One run as the library and batch pages list it."""

    batch: str
    run: str
    world: str
    variant: str
    seed: int
    world_seed: int
    steps: int
    status: str
    brains: dict[str, dict[str, str]]  # species -> {brain, profile}
    brain_label: str  # as in run names: "jev", "rules+jev", "decider@lora-jev-baseline-v1"
    group: str  # the run name without its seed: seeds of one setup share it
    duration_s: float | None
    usage: dict[str, Any]


@dataclass(frozen=True)
class BatchEntry:
    """One batch card in the library."""

    name: str
    date: str  # yyyy-mm-dd
    purpose: str
    slug: str
    why: str
    worlds: tuple[str, ...]
    variants: tuple[str, ...]
    brains: tuple[str, ...]  # brain labels of its setups
    seeds: tuple[int, ...]
    steps: tuple[int, ...]
    runs: tuple[str, ...]  # run folder names, in name order
    complete: int  # runs that finished


def safe_part(name: str) -> str:
    """``name`` if it can be a batch or run folder name; the app's paths are built only from these.

    Raises:
        ValueError: If it could leave ``runs/`` or is not a folder name.
    """
    if not _SAFE.fullmatch(name) or ".." in name:
        raise ValueError(f"not a batch or run name: {name!r}")
    return name


def brain_label(brains: Mapping[str, Mapping[str, str]]) -> str:
    """The brains of a run as its folder name writes them (``common.run.run_name``)."""
    tokens = [
        b["brain"] if b.get("profile", DEFAULT_PROFILE) == DEFAULT_PROFILE
        else f"{b['brain']}@{b['profile']}"
        for s in SPECIES
        if (b := brains.get(s))
    ]  # fmt: skip
    return tokens[0] if len(set(tokens)) == 1 else "+".join(tokens)


def _stamp(path: Path) -> tuple[int, int]:
    st = path.stat()
    return st.st_size, st.st_mtime_ns


def is_batch(path: Path) -> bool:
    return path.is_dir() and bool(_BATCH.fullmatch(path.name)) and (path / BATCH_FILE).is_file()


def _run_dirs(batch_dir: Path) -> list[Path]:
    return sorted(p for p in batch_dir.iterdir() if p.is_dir() and (p / META_FILE).is_file())


def run_entry(run_dir: Path) -> RunEntry:
    """A run folder's meta, with the fields older runs lack filled from its config."""
    meta = read_meta(run_dir)
    brains = {
        s: {"brain": str(b.get("brain", "?")), "profile": str(b.get("profile", DEFAULT_PROFILE))}
        for s, b in (meta.get("brains") or {}).items()
    }
    world = meta.get("world") or str(OmegaConf.load(run_dir / CONFIG_FILE).name)
    return RunEntry(
        batch=run_dir.parent.name,
        run=run_dir.name,
        world=world,
        variant=meta.get("variant", ""),
        seed=int(meta.get("seed", 0)),
        world_seed=int(meta.get("world_seed", meta.get("seed", 0))),
        steps=int(meta.get("steps_done", meta.get("steps", 0))),
        status=meta["status"],
        brains=brains,
        brain_label=brain_label(brains) if brains else "?",
        group=run_dir.name.rsplit("_", 1)[0],
        duration_s=meta.get("duration_s"),
        usage=meta.get("usage", {}),
    )


def batch_entry(batch_dir: Path) -> BatchEntry:
    """One batch as a library card: its why, and what its runs have in common."""
    record = json.loads((batch_dir / BATCH_FILE).read_text(encoding="utf-8"))
    day, purpose, slug = _BATCH.fullmatch(batch_dir.name).groups()  # type: ignore[union-attr]
    runs = [run_entry(p) for p in _run_dirs(batch_dir)]
    calls = record.get("calls") or [{}]
    return BatchEntry(
        name=batch_dir.name,
        date=f"{day[:4]}-{day[4:6]}-{day[6:]}",
        purpose=purpose,
        slug=slug,
        why=str(calls[0].get("why", "")),
        worlds=tuple(sorted({r.world for r in runs})),
        variants=tuple(sorted({r.variant for r in runs if r.variant})),
        brains=tuple(dict.fromkeys(r.brain_label for r in runs)),
        seeds=tuple(sorted({r.seed for r in runs})),
        steps=tuple(sorted({r.steps for r in runs})),
        runs=tuple(r.run for r in runs),
        complete=sum(r.status == COMPLETE for r in runs),
    )


def library(runs_dir: Path) -> dict[str, Any]:
    """Every batch in ``runs_dir``, newest first, and how many older folders were left out."""
    if not runs_dir.is_dir():
        return {"batches": [], "skipped": 0}
    batches, skipped = [], 0
    for path in sorted((p for p in runs_dir.iterdir() if p.is_dir()), reverse=True):
        if not is_batch(path):
            skipped += 1
            continue
        try:
            batches.append(asdict(batch_entry(path)))
        except (OSError, ValueError, KeyError) as err:  # a damaged batch hides, the rest show
            logger.warning("%s: left out of the library: %s", path, err)
            skipped += 1
    return {"batches": batches, "skipped": skipped}


def _series(events_path: Path, steps: int) -> Series:
    sheep, wolf, births = [0] * (steps + 1), [0] * (steps + 1), [0] * (steps + 1)
    deaths = {c: [0] * (steps + 1) for c in CAUSES}
    pop = {"sheep": sheep, "wolf": wolf}
    if events_path.is_file():
        for e in read_jsonl(events_path):
            s = e["step"]
            if s > steps:
                continue
            sign = 1 if e["kind"] == "birth" else -1
            pop[e["species"]][s] += sign
            if e["kind"] == "birth" and s > 0:
                births[s] += 1
            elif e["kind"] == "death" and e.get("cause") in deaths:
                deaths[e["cause"]][s] += 1
    for counts in pop.values():  # per-step changes -> head counts
        for s in range(1, steps + 1):
            counts[s] += counts[s - 1]
    return Series(
        tuple(sheep), tuple(wolf), tuple(births), {c: tuple(v) for c, v in deaths.items()}
    )


@lru_cache(maxsize=512)
def _series_memo(path: Path, steps: int, stamp: tuple[int, int] | None) -> Series:
    return _series(path, steps)


def series(run_dir: Path, steps: int) -> Series:
    """Populations and events per step of a run (cached until its events file changes)."""
    path = run_dir / EVENTS_FILE
    return _series_memo(path, steps, _stamp(path) if path.exists() else None)


def run_stats(s: Series) -> RunStats:
    """Headline numbers of a run from its series."""

    def peak(xs: Sequence[int]) -> tuple[int, int]:
        top = max(xs)
        return top, xs.index(top)

    def extinct(xs: Sequence[int]) -> int | None:
        return next((i for i, v in enumerate(xs) if v == 0 and i > 0), None)

    (sp, sps), (wp, wps) = peak(s.sheep), peak(s.wolf)
    return RunStats(
        sheep_end=s.sheep[-1],
        wolf_end=s.wolf[-1],
        sheep_peak=sp,
        sheep_peak_step=sps,
        wolf_peak=wp,
        wolf_peak_step=wps,
        sheep_extinct=extinct(s.sheep),
        wolf_extinct=extinct(s.wolf),
        eaten=sum(s.deaths["eaten"]),
        starved=sum(s.deaths["starved"]),
        disease=sum(s.deaths["disease"]),
        births=sum(s.births),
    )


def mean_std(values: Iterable[float]) -> tuple[float, float]:
    """Mean and sample standard deviation; std 0 for a single value."""
    xs = list(values)
    return statistics.fmean(xs), statistics.stdev(xs) if len(xs) > 1 else 0.0


def batch_detail(runs_dir: Path, batch: str) -> dict[str, Any]:
    """A batch page: the card, every run with its series and stats, stats per setup.

    Raises:
        FileNotFoundError: If there is no such batch.
    """
    batch_dir = runs_dir / safe_part(batch)
    if not is_batch(batch_dir):
        raise FileNotFoundError(batch)
    card = batch_entry(batch_dir)
    runs, groups = [], {}
    for path in _run_dirs(batch_dir):
        entry = run_entry(path)
        s = series(path, entry.steps)
        stats = run_stats(s)
        runs.append({**asdict(entry), "series": asdict(s), "stats": asdict(stats)})
        if entry.status == COMPLETE:
            groups.setdefault(entry.group, []).append(stats)
    table = {
        group: {
            key: mean_std(getattr(st, key) for st in stats)
            for key in ("sheep_end", "wolf_end", "sheep_peak", "wolf_peak", "eaten",
                        "starved", "disease", "births")
        }
        | {"both_extinct": sum(st.sheep_extinct is not None and st.wolf_extinct is not None
                               for st in stats),
           "seeds": len(stats)}
        for group, stats in groups.items()
    }  # fmt: skip
    record = json.loads((batch_dir / BATCH_FILE).read_text(encoding="utf-8"))
    return {"batch": asdict(card), "calls": record.get("calls", []), "runs": runs, "table": table}


def run_dir_of(runs_dir: Path, batch: str, run: str) -> Path:
    """The folder of one run, checked to stay inside ``runs_dir``.

    Raises:
        FileNotFoundError: If there is no such run.
    """
    path = runs_dir / safe_part(batch) / safe_part(run)
    if not (path / META_FILE).is_file():
        raise FileNotFoundError(f"{batch}/{run}")
    return path


def world_info(run_dir: Path) -> dict[str, Any]:
    """What the map needs from a run's world: senses per species, barren ground, grid."""
    cfg = OmegaConf.to_container(OmegaConf.load(run_dir / CONFIG_FILE))
    return world_view(cfg)  # type: ignore[arg-type]


def world_view(cfg: Mapping[str, Any]) -> dict[str, Any]:
    """The map's view of a world spec (as a mapping): senses, barren ground, grid size."""
    species = cfg["species"]
    return {
        "name": cfg["name"],
        "width": cfg["grid"]["width"],
        "height": cfg["grid"]["height"],
        "max_bites": cfg["grid"]["max_bites"],
        "barren": cfg["grid"].get("bare_slowdown") is not None,
        "vision": {s: species[s]["vision"] for s in SPECIES},
        "hearing": {s: species[s].get("hearing") for s in SPECIES},
    }


def run_detail(runs_dir: Path, batch: str, run: str) -> dict[str, Any]:
    """A run page: meta, world numbers, series and stats.

    Raises:
        FileNotFoundError: If there is no such run.
    """
    path = run_dir_of(runs_dir, batch, run)
    entry = run_entry(path)
    s = series(path, entry.steps)
    meta = read_meta(path)
    return {
        **asdict(entry),
        "meta": meta,
        "config": OmegaConf.to_container(OmegaConf.load(path / CONFIG_FILE)),
        "series": asdict(s),
        "stats": asdict(run_stats(s)),
        "has_decisions": (path / DECISIONS_FILE).is_file(),
    }


def start_board(run_dir: Path) -> dict[str, Any]:
    """Step 0 of a run, for a thumbnail: rock, grass and animals."""
    with (run_dir / LEDGER_FILE).open(encoding="utf-8") as f:
        board = BoardState.from_json(f.readline())
    info = world_info(run_dir)
    return {
        "rock": list(read_terrain(run_dir)),
        "frame": frame(board, [], [], Labels()),
        "max_bites": shown_max(info["max_bites"]),
        "barren": info["barren"],
    }


def replay(run_dir: Path) -> dict[str, Any]:
    """Every frame of a run (``plots.replay``) plus what the map needs from its world."""
    return replay_data(run_dir) | {"world": world_info(run_dir)}


def perception(run_dir: Path, step: int, agent_id: int) -> str:
    """What an animal perceived when it decided at ``step``; empty if not logged."""
    return _perceptions(run_dir, _stamp_or_none(run_dir)).get((step, agent_id), "")


def _stamp_or_none(run_dir: Path) -> tuple[int, int] | None:
    for name in (PARQUET_FILE, DECISIONS_FILE):
        if (run_dir / name).is_file():
            return _stamp(run_dir / name)
    return None


@lru_cache(maxsize=2)  # one run is open at a time; a run's texts are tens of MB
def _perceptions(run_dir: Path, stamp: tuple[int, int] | None) -> dict[tuple[int, int], str]:
    """Every decision's perception text of a run, by (step, agent id), read once.

    A filtered read per hover would rescan the file each time (seconds on a 500-step run),
    so the whole column is read on the first hover and kept.
    """
    parquet = run_dir / PARQUET_FILE
    if parquet.is_file():
        import pyarrow.parquet as pq  # only here: the library pages need no pyarrow

        t = pq.read_table(parquet, columns=["step", "agent_id", "state_text"]).to_pydict()
        return dict(zip(zip(t["step"], t["agent_id"], strict=True), t["state_text"], strict=True))
    path = run_dir / DECISIONS_FILE
    if not path.is_file():
        return {}
    return {(d["step"], d["agent_id"]): str(d["state_text"]) for d in read_jsonl(path)}
