"""The app server answers only its own page, asks before paid brains, serves only static/."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

from herdmind.app.server import App, serve

RULES = {"sheep": {"brain": "rules", "profile": "default"},
         "wolf": {"brain": "rules", "profile": "default"}}  # fmt: skip
SETUP = {"base": "micro", "overrides": {}, "brains": RULES, "seed": 0, "world_seed": 0, "steps": 2}


@pytest.fixture
def server(runs_dir: Path) -> Iterator[str]:
    srv = serve(App(runs_dir), port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    host, port = srv.server_address[:2]
    yield f"http://{host}:{port}"
    srv.shutdown()
    srv.server_close()


def _call(url: str, body: dict | None = None, headers: dict | None = None) -> tuple[int, bytes]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def test_library_and_page(server: str) -> None:
    status, body = _call(server + "/api/library")
    assert status == 200 and len(json.loads(body)["batches"]) == 1
    status, page = _call(server + "/#/library")
    assert status == 200 and b"<html" in page.lower()


def test_refuses_other_sites(server: str) -> None:
    assert _call(server + "/api/library", headers={"Origin": "https://evil.example"})[0] == 403


def test_static_stays_in_its_folder(server: str) -> None:
    status, body = _call(server + "/static/../server.py")
    assert status == 200 and b"<html" in body.lower()  # the page, not the source
    assert _call(server + "/api/batch/..")[0] in (400, 404)


def test_live_run_steps_until_done(server: str) -> None:
    status, body = _call(server + "/api/live/start", {"setup": SETUP})
    assert status == 200 and [f["step"] for f in json.loads(body)["steps"]] == [0]
    steps = []
    while True:
        f = json.loads(_call(server + "/api/live/step", {})[1])
        if f["frame"]:
            steps.append(f["frame"]["step"])
        if f["done"]:
            break
    assert steps == [1, 2]


def test_paid_brain_needs_consent(server: str) -> None:
    jev = SETUP | {"brains": RULES | {"sheep": {"brain": "jev", "profile": "default"}}}
    status, body = _call(server + "/api/live/start", {"setup": jev})
    assert status == 402 and json.loads(body)["paid"] is True
    status, _ = _call(server + "/api/jobs", {"setup": jev, "seeds": 1, "slug": "x", "why": "y"})
    assert status == 402


def test_bad_or_huge_bodies_are_refused(server: str) -> None:
    import http.client

    host, port = server.removeprefix("http://").split(":")
    for length, code in (("-1", 400), ("abc", 400), ("99999999", 413)):
        conn = http.client.HTTPConnection(host, int(port))
        conn.putrequest("POST", "/api/live/step")
        conn.putheader("Content-Length", length)
        conn.endheaders()
        assert conn.getresponse().status == code
        conn.close()
