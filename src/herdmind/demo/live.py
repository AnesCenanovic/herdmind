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

One world, one viewer: a second tab shares the world, so the two tabs would take
turns stepping it and each would miss the other's frames.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer

from herdmind.brains.base import Brain
from herdmind.plots.replay import Labels, frame, page
from herdmind.world.ledger import BoardState
from herdmind.world.log import DecisionRecord, EventRecord
from herdmind.world.model import WorldModel
from herdmind.world.spec import SPECIES, WorldSpec

logger = logging.getLogger(__name__)

LOOPBACK = "127.0.0.1"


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
    """A world stepped on demand, handing out replay frames with next-move probabilities."""

    def __init__(self, spec: WorldSpec, brains: Mapping[str, Brain]) -> None:
        self.spec = spec
        self.log = MemoryLog()
        self.world = WorldModel(spec, brains, self.log)
        # Every label the world can offer, so the first page already knows them all.
        self.labels = Labels(a.label for s in SPECIES for a in self.world.actions[s])
        self.frames: list[dict] = []  # handed out so far, so a reload shows them again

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
        out = frame(
            log.boards.pop(s), log.events.pop(s, []), log.decisions.pop(s + 1, []), self.labels
        )
        self.frames.append(out)
        return out

    def current_page(self) -> str:
        """The page with every frame so far embedded (at least frame 0); the rest comes
        from ``POST step``."""
        if not self.frames:
            self.next_frame()
        return page(
            {"run": self.spec.name, "labels": self.labels.names, "steps": self.frames, "live": True}
        )


def make_handler(live: LiveWorld) -> type[BaseHTTPRequestHandler]:
    """A request handler bound to ``live``: ``GET /`` the page, ``POST /step`` the next frame."""

    class Handler(BaseHTTPRequestHandler):
        def _ours(self) -> bool:
            """Addressed to this server (no DNS rebinding) and not sent by another site."""
            port = self.server.server_address[1]
            hosts = {f"{LOOPBACK}:{port}", f"localhost:{port}"}
            origin = self.headers.get("Origin")
            if self.headers.get("Host") in hosts and origin in (
                None,
                *(f"http://{h}" for h in hosts),
            ):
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
            if self.path != "/step":
                self.send_error(404)
                return
            f = live.next_frame()
            body = json.dumps({"frame": f, "done": live.done}, separators=(",", ":"))
            self._send(body.encode("utf-8"), "application/json")

        def _send(self, body: bytes, kind: str) -> None:
            self.send_response(200)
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
