"""The live view hands out the same frames a logged run would, one step ahead."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator

import pytest

from herdmind.brains.registry import make_brains
from herdmind.demo.live import LiveWorld, serve
from herdmind.world.model import WorldModel
from herdmind.world.spec import WorldSpec

SPEC = WorldSpec(steps=3)


def _live() -> LiveWorld:
    return LiveWorld(SPEC, make_brains({"sheep": "rules", "wolf": "rules"}))


def test_frames_match_a_plain_world_and_carry_next_move_probs() -> None:
    live = _live()
    frames = [live.next_frame() for _ in range(SPEC.steps + 1)]
    plain = WorldModel(SPEC, make_brains({"sheep": "rules", "wolf": "rules"}))

    assert live.done and live.next_frame() is None
    for s, f in enumerate(frames):
        board = plain.board()
        assert f["step"] == s
        assert f["animals"] == [[a.agent_id, int(a.species == "wolf"), a.x, a.y, a.energy]
                                for a in board.animals]  # fmt: skip
        if s < SPEC.steps:
            # every animal on this board decided its next move from it
            assert sorted(d[0] for d in f["decisions"]) == [a.agent_id for a in board.animals]
            for _, opts, probs, chosen in f["decisions"]:
                assert len(opts) == len(probs) and chosen in opts
                assert sum(probs) == pytest.approx(1, abs=1e-2)
            plain.step()
        else:
            assert f["decisions"] == []  # the run ends here


@pytest.fixture
def server() -> Iterator[str]:
    srv = serve(_live(), port=0)  # any free port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    host, port = srv.server_address[:2]
    yield f"http://{host}:{port}"
    srv.shutdown()
    srv.server_close()


def test_server_sends_the_page_then_frames_until_done(server: str) -> None:
    assert server.startswith("http://127.0.0.1:")
    html = urllib.request.urlopen(server + "/").read().decode("utf-8")
    assert '"live":true' in html and "__DATA__" not in html

    steps = []
    while True:
        req = urllib.request.Request(server + "/step", method="POST")
        body = json.loads(urllib.request.urlopen(req).read())
        if body["frame"]:
            steps.append(body["frame"]["step"])
        if body["done"]:
            break
    assert steps == [1, 2, 3]

    reloaded = urllib.request.urlopen(server + "/").read().decode("utf-8")
    data = json.loads(reloaded.split("const D = ", 1)[1].split(";\n", 1)[0])
    assert [f["step"] for f in data["steps"]] == [0, 1, 2, 3]  # a reload keeps the frames so far


def test_server_refuses_other_sites_and_hosts(server: str) -> None:
    port = server.rsplit(":", 1)[1]
    for headers in ({"Origin": "https://evil.example"}, {"Host": f"evil.example:{port}"}):
        req = urllib.request.Request(server + "/step", method="POST", headers=headers)
        with pytest.raises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(req)
        assert err.value.code == 403
