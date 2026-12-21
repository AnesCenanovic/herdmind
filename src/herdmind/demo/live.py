"""Live view: a world that runs in this process while a browser watches, one step per request.

The page is the replay viewer (``plots/replay.py``) fed frame by frame, so hovering
an animal shows the probabilities its brain gave for its next move. To have those,
the world runs one step ahead of the frame on screen: frame ``s`` is sent once step
``s + 1`` has been decided from it.

A live view is a demo, not a run: it keeps everything in memory, writes no run
folder and is not logged in ``docs/run-log.md``. For a result, run the world with
``scripts/run_world.py`` and open its replay.

The server listens on the loopback address only and makes no outgoing requests; the
only network a brain may use is still its own (``brains/jev.py``). It answers only
requests addressed to itself from its own page: otherwise any website open in the
same browser could POST ``/step`` and, with ``jev`` as a brain, spend API money.

The settings panel (``configs/demo/live.yaml``) starts the world again with other numbers,
merged over the spec by ``patch.apply_overrides``. They live in memory only: no world YAML
changes, and the page says which numbers differ from the world it was started with.

One world, one viewer: a second tab shares the world, so the two tabs would take
turns stepping it and each would miss the other's frames.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from functools import reduce
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from herdmind.brains.base import Brain
from herdmind.common.config import CONFIGS_DIR, load_config
from herdmind.plots.replay import Labels, frame, page, shown_max
from herdmind.world.ledger import BoardState, terrain
from herdmind.world.log import DecisionRecord, EventRecord
from herdmind.world.model import WorldModel
from herdmind.world.patch import apply_overrides, merge_overrides
from herdmind.world.spec import SPECIES, WorldSpec

logger = logging.getLogger(__name__)

LOOPBACK = "127.0.0.1"
LIVE_CONFIG = CONFIGS_DIR / "demo" / "live.yaml"


@dataclass(frozen=True)
class Control:
    """One slider of the settings panel."""

    group: str
    key: str  # a path in the world YAML (``species.wolf.count``), or ``seed`` or ``steps``
    label: str
    min: float
    max: float
    step: float
    # Only for worlds with one of these predation laws (empty: every world), so the panel
    # has no slider that does nothing: always_kill never reads the kill chance.
    predation: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class LiveConfig:
    """The live view's settings panel."""

    controls: list[Control]


def load_controls(path: str | Path = LIVE_CONFIG) -> list[Control]:
    """The sliders the live view offers."""
    return load_config(path, LiveConfig).controls


def _value(spec: WorldSpec, key: str) -> float:
    return reduce(getattr, key.split("."), spec)  # type: ignore[arg-type,return-value]


def changed_spec(
    base: WorldSpec, controls: Sequence[Control], values: Mapping[str, object]
) -> WorldSpec:
    """``base`` with the settings in ``values`` (control key -> number) applied.

    ``seed`` sets ``world_seed`` too, as ``run_world.py --seed`` does.

    Raises:
        ValueError: If a key has no control, a value is not a number in its control's
            range, or the numbers do not make a valid world.
    """
    by_key = {c.key: c for c in controls}
    run: dict[str, int] = {}
    overrides: dict = {}
    for key, value in values.items():
        if key not in by_key:
            raise ValueError(f"no setting {key!r}")
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError(f"{key} must be a number, got {value!r}")
        if value == _value(base, key):
            continue  # also keeps a starting value that lies outside the slider's range
        c = by_key[key]
        if not c.min <= value <= c.max:
            raise ValueError(f"{key} must be in [{c.min:g}, {c.max:g}], got {value}")
        if key in ("seed", "steps"):
            if value != int(value):
                raise ValueError(f"{key} must be a whole number, got {value}")
            run |= (
                {"seed": int(value), "world_seed": int(value)}
                if key == "seed"
                else {"steps": int(value)}
            )
        else:
            nested: object = value
            for part in reversed(key.split(".")):
                nested = {part: nested}
            overrides = merge_overrides(overrides, nested)  # type: ignore[arg-type]
    return apply_overrides(replace(base, **run), overrides)


class MemoryLog:
    """A ``LogSink`` that holds each step until its frame has been sent."""

    def __init__(self) -> None:
        self.boards: dict[int, BoardState] = {}
        self.events: dict[int, list[dict]] = defaultdict(list)
        self.decisions: dict[int, list[dict]] = defaultdict(list)

    def decision(self, rec: DecisionRecord) -> None:
        self.decisions[rec.step].append(asdict(rec))

    def event(self, rec: EventRecord) -> None:
        self.events[rec.step].append(asdict(rec))

    def board(self, board: BoardState) -> None:
        self.boards[board.step] = board

    def flush(self) -> None:
        """Nothing to flush: memory is the only copy."""


class LiveWorld:
    """A world stepped on demand, handing out replay frames with next-move probabilities.

    ``controls`` are the settings the page offers; none means no settings panel.
    """

    def __init__(
        self, spec: WorldSpec, brains: Mapping[str, Brain], controls: Sequence[Control] = ()
    ) -> None:
        self.base, self.brains = spec, brains
        self.controls = tuple(
            c for c in controls if not c.predation or spec.laws.predation in c.predation
        )
        self._start(spec)

    def restart(self, values: Mapping[str, object]) -> None:
        """Start again from step 0 with ``values`` over the world the view was opened with.

        The brains are kept, so a paid brain's usage and spend cap carry over.

        Raises:
            ValueError: If ``values`` are not valid (``changed_spec``); the current world
                then goes on.
        """
        self._start(changed_spec(self.base, self.controls, values))

    def _start(self, spec: WorldSpec) -> None:
        log = MemoryLog()
        self.world = WorldModel(spec, self.brains, log)
        self.spec, self.log = spec, log
        # Every label the world can offer, so the first page already knows them all.
        self.labels = Labels(a.label for s in SPECIES for a in self.world.actions[s])
        self.frames: list[dict] = []  # handed out so far, so a reload shows them again
        # (step, agent id) -> what it perceived when it decided; the frames leave it out.
        self.perceptions: dict[tuple[int, int], str] = {}

    @property
    def done(self) -> bool:
        return len(self.frames) > self.spec.steps

    def next_frame(self) -> dict | None:
        """The frame after the last one handed out, or ``None`` once the run is over.

        Steps the world once (until ``spec.steps``) so the frame carries the decisions
        made from its board.
        """
        if self.done:
            return None
        s = len(self.frames)
        if self.world.step_no < self.spec.steps:
            self.world.step()  # step s + 1: decided from board s
        log = self.log
        decisions = log.decisions.pop(s + 1, [])
        self.perceptions.update({(d["step"], d["agent_id"]): d["state_text"] for d in decisions})
        out = frame(log.boards.pop(s), log.events.pop(s, []), decisions, self.labels)
        self.frames.append(out)
        return out

    def data(self) -> dict:
        """Every frame so far (at least frame 0) in the replay data shape; the rest comes
        from ``next_frame``."""
        if not self.frames:
            self.next_frame()
        return {
            "run": self.spec.name,
            "labels": self.labels.names,
            "steps": self.frames,
            "rock": terrain(self.world),
            "live": True,
            "total_steps": self.spec.steps,
            "max_bites": shown_max(self.spec.grid.max_bites),
            "controls": [self._control(c) for c in self.controls],
        }

    def current_page(self) -> str:
        """The viewer page with ``data`` embedded."""
        return page(self.data())

    def _control(self, c: Control) -> dict:
        """A slider as the page draws it: its range widened to hold the world's own value."""
        default = _value(self.base, c.key)
        return asdict(c) | {
            "min": min(c.min, default),
            "max": max(c.max, default),
            "default": default,
            "value": _value(self.spec, c.key),
        }


def own_request(host: str | None, origin: str | None, port: int) -> bool:
    """A request addressed to this server (no DNS rebinding) and not sent by another site.

    Any website open in the same browser can send requests to a loopback port; a
    browser always names the site in ``Origin`` on a cross-site POST, and ``Host`` is
    what the page was loaded as.
    """
    hosts = {f"{LOOPBACK}:{port}", f"localhost:{port}"}
    return host in hosts and origin in (None, *(f"http://{h}" for h in hosts))


def make_handler(live: LiveWorld) -> type[BaseHTTPRequestHandler]:
    """A request handler bound to ``live``.

    ``GET /`` is the page, ``POST /step`` the next frame and ``POST /restart`` a new world
    from the settings in the JSON body.
    """

    class Handler(BaseHTTPRequestHandler):
        def _ours(self) -> bool:
            """Addressed to this server (no DNS rebinding) and not sent by another site."""
            port = self.server.server_address[1]
            if own_request(self.headers.get("Host"), self.headers.get("Origin"), port):
                return True
            self.send_error(403)
            return False

        def do_GET(self) -> None:  # noqa: N802 (http.server's name)
            if not self._ours():
                return
            if self.path != "/":
                self.send_error(404)
                return
            # A reload keeps the world where it is: it cannot rewind.
            self._send(live.current_page().encode("utf-8"), "text/html; charset=utf-8")

        def do_POST(self) -> None:  # noqa: N802
            if not self._ours():
                return
            if self.path == "/restart":
                self._restart()
                return
            if self.path != "/step":
                self.send_error(404)
                return
            f = live.next_frame()
            body = json.dumps({"frame": f, "done": live.done}, separators=(",", ":"))
            self._send(body.encode("utf-8"), "application/json")

        def _restart(self) -> None:
            """Answer ``{"error": ""}``, or why the settings were refused."""
            try:
                values = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                if not isinstance(values, dict):
                    raise ValueError("settings must be a JSON object")
                live.restart(values)
            except ValueError as err:  # bad JSON and bad world numbers included
                error, status = str(err), 400
            else:
                error, status = "", 200
            self._send(json.dumps({"error": error}).encode("utf-8"), "application/json", status)

        def _send(self, body: bytes, kind: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            logger.debug(format, *args)

    return Handler


def serve(live: LiveWorld, port: int) -> HTTPServer:
    """An HTTP server for ``live`` on the loopback address; call ``serve_forever`` on it.

    One thread: the world is not thread-safe, and one viewer is the use case.
    """
    return HTTPServer((LOOPBACK, port), make_handler(live))
