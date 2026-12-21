"""The app's local server: the page, and a JSON API over ``runs/`` and ``configs/``.

No accounts and no database: every answer is read from disk (``library``, ``worlds``),
apart from the one live world, which lives in memory (one lock: with a paid brain a step
waits on the API, and other live requests wait with it) as in the live view
(``demo/live.py``) and writes no run folder. What it writes: a variant the user saves
(``configs/local/variants/``, gitignored) and the run folders of a batch the user starts
(``jobs``). It never writes ``configs/*.yaml``.

It listens on the loopback address only and answers only requests addressed to itself
from its own page (``own_request``): a brain like ``jev`` spends money, and any website
open in the same browser could otherwise start one. A paid brain also needs the page to
say the user agreed (``"paid": true``).
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from herdmind.app import library, worlds
from herdmind.app.jobs import JobRequest, Jobs
from herdmind.brains.registry import brain_profiles, make_brains
from herdmind.demo.live import LOOPBACK, LiveWorld, own_request

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).with_name("static")
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}
MAX_BODY = 1_000_000  # bytes; a setup is a few KB


class App:
    """What the server holds: where runs are, the batches it started, the live world."""

    def __init__(self, runs_dir: Path) -> None:
        self.runs_dir = runs_dir
        self.jobs = Jobs(runs_dir)
        self.live: LiveWorld | None = None
        self.live_setup: dict[str, Any] | None = None
        self.lock = threading.Lock()  # the live world is not thread-safe

    # GET ------------------------------------------------------------------------------

    def get(self, path: list[str], query: dict[str, str]) -> Any:
        runs = self.runs_dir
        match path:
            case ["library"]:
                return library.library(runs)
            case ["batch", b]:
                return library.batch_detail(runs, b)
            case ["run", b, r]:
                return library.run_detail(runs, b, r)
            case ["run", b, r, "start"]:
                return library.start_board(library.run_dir_of(runs, b, r))
            case ["run", b, r, "replay"]:
                return library.replay(library.run_dir_of(runs, b, r))
            case ["run", b, r, "perception"]:
                run_dir = library.run_dir_of(runs, b, r)
                return {"text": library.perception(run_dir, int(query["step"]), int(query["id"]))}
            case ["worlds"]:
                return worlds.worlds()
            case ["jobs"]:
                return self.jobs.view()
            case ["live"]:
                with self.lock:
                    return self._live_view()
            case ["live", "perception"]:
                with self.lock:
                    texts = self.live.perceptions if self.live else {}
                    return {"text": texts.get((int(query["step"]), int(query["id"])), "")}
        raise FileNotFoundError("/".join(path))

    def _live_view(self) -> dict[str, Any] | None:
        if self.live is None:
            return None
        spec = self.live.spec
        world = library.world_view(worlds.as_dict(spec))
        return self.live.data() | {"world": world, "setup": self.live_setup}

    # POST -----------------------------------------------------------------------------

    def post(self, path: list[str], body: dict[str, Any]) -> Any:
        match path:
            case ["preview"]:
                return worlds.preview(worlds.Setup.from_json(body))
            case ["variants"]:
                setup = worlds.Setup.from_json(body["setup"])
                saved = worlds.save_variant(str(body["name"]), setup, bool(body.get("overwrite")))
                return {"saved": saved.stem}
            case ["live", "start"]:
                return self._start_live(body)
            case ["live", "step"]:
                with self.lock:
                    if self.live is None:
                        raise ValueError("no live run: start one from the world builder")
                    f = self.live.next_frame()
                    return {"frame": f, "done": self.live.done}
            case ["jobs"]:
                setup = worlds.Setup.from_json(body["setup"])
                _check_paid(setup, body)
                req = JobRequest(setup, int(body["seeds"]), str(body["slug"]),
                                 str(body["why"]), str(body.get("variant") or ""))  # fmt: skip
                return self.jobs.start(req).view(self.runs_dir)
        raise FileNotFoundError("/".join(path))

    def _start_live(self, body: dict[str, Any]) -> dict[str, Any] | None:
        setup = worlds.Setup.from_json(body["setup"])
        _check_paid(setup, body)
        spec = worlds.spec_of(setup)
        with self.lock:
            self.live = LiveWorld(spec, make_brains(spec.brain_choices()))
            self.live_setup = {"setup": body["setup"], "variant": body.get("variant") or ""}
            return self._live_view()


def _check_paid(setup: worlds.Setup, body: dict[str, Any]) -> None:
    """Refuse a paid brain unless the page says the user agreed to its cost."""
    paid = set(worlds.paid_brains(brain_profiles()))
    chosen = {f"{b['brain']}@{b['profile']}" for b in setup.brains.values()}
    if chosen & paid and body.get("paid") is not True:
        raise PermissionError(f"{', '.join(sorted(chosen & paid))} calls a paid API")


def make_handler(app: App) -> type[BaseHTTPRequestHandler]:
    """A request handler bound to ``app``: ``/`` and ``/static/*`` are files, ``/api/*`` JSON."""

    class Handler(BaseHTTPRequestHandler):
        def _ours(self) -> bool:
            port = self.server.server_address[1]
            if own_request(self.headers.get("Host"), self.headers.get("Origin"), port):
                return True
            self.send_error(403)
            return False

        def do_GET(self) -> None:  # noqa: N802 (http.server's name)
            if not self._ours():
                return
            url = urlsplit(self.path)
            parts = [p for p in url.path.split("/") if p]
            if not parts or parts[0] != "api":
                self._static(parts)
                return
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            self._answer(lambda: app.get(parts[1:], query))

        def do_POST(self) -> None:  # noqa: N802
            if not self._ours():
                return
            parts = [p for p in urlsplit(self.path).path.split("/") if p]
            length = self.headers.get("Content-Length", "0")
            if not length.isdigit() or int(length) > MAX_BODY:
                self.send_error(413 if length.isdigit() else 400)
                return
            length = int(length)
            if not parts or parts[0] != "api":
                self.send_error(404)
                return
            raw = self.rfile.read(length) if length else b"{}"

            def call() -> Any:
                body = json.loads(raw)
                if not isinstance(body, dict):
                    raise ValueError("the body must be a JSON object")
                return app.post(parts[1:], body)

            self._answer(call)

        def _answer(self, call: Callable[[], Any]) -> None:
            try:
                result, status = call(), 200
            except FileNotFoundError as err:
                result, status = {"error": f"not found: {err}"}, 404
            except PermissionError as err:
                result, status = {"error": str(err), "paid": True}, 402
            except (ValueError, KeyError, TypeError) as err:  # bad input or bad world numbers
                result, status = {"error": str(err)}, 400
            except Exception as err:  # the page shows the error instead of a dropped connection
                logger.exception("%s failed", self.path)
                result, status = {"error": str(err)}, 500
            body = json.dumps(result, separators=(",", ":"), default=list).encode("utf-8")
            self._send(body, "application/json", status)

        def _static(self, parts: list[str]) -> None:
            name = (
                "index.html" if not parts else "/".join(parts[1:]) if parts[0] == "static" else ""
            )
            path = (STATIC_DIR / name).resolve()
            if not name or STATIC_DIR.resolve() not in path.parents or not path.is_file():
                # an unknown path that is not a file is a page of the app (#/library, ...)
                path = STATIC_DIR / "index.html"
            self._send(path.read_bytes(), TYPES.get(path.suffix, "application/octet-stream"))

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


def serve(app: App, port: int) -> ThreadingHTTPServer:
    """An HTTP server for ``app`` on the loopback address; call ``serve_forever`` on it.

    Threaded, so a slow page (a 500-step replay) or a live step does not block the
    library; the live world has its own lock.
    """
    server = ThreadingHTTPServer((LOOPBACK, port), make_handler(app))
    server.daemon_threads = True
    return server
