"""The live view hands out the same frames a logged run would, one step ahead."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator

import pytest

from herdmind.brains.registry import make_brains
from herdmind.common.config import CONFIGS_DIR, load_config
from herdmind.demo.live import LiveWorld, changed_spec, load_controls, serve
from herdmind.world.model import WorldModel
from herdmind.world.spec import WorldSpec
from tests.specs import micro_spec

SPEC = micro_spec(steps=3)


def _live() -> LiveWorld:
    return LiveWorld(SPEC, make_brains({"sheep": "rules", "wolf": "rules"}), load_controls())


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


def test_a_step_whose_brain_failed_can_be_played_again() -> None:
    live = _live()
    live.next_frame()
    decide, live.world._decide = live.world._decide, _fail
    with pytest.raises(RuntimeError, match="API down"):
        live.next_frame()
    assert live.world.step_no == 1  # the failed step 2 does not count (meta.json's steps_done)

    live.world._decide = decide
    rest = [live.next_frame() for _ in range(SPEC.steps)]
    assert [f["step"] for f in rest] == [1, 2, 3] and live.done
    assert rest[0]["decisions"]


def _fail(*_: object) -> None:
    raise RuntimeError("API down")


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


def _restart(server: str, body: str) -> tuple[int, str]:
    req = urllib.request.Request(server + "/restart", data=body.encode(), method="POST")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())["error"]
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read())["error"]


def _page_data(server: str) -> dict:
    html = urllib.request.urlopen(server + "/").read().decode("utf-8")
    return json.loads(html.split("const D = ", 1)[1].split(";\n", 1)[0])


def test_restart_starts_the_changed_world_from_step_0(server: str) -> None:
    urllib.request.urlopen(urllib.request.Request(server + "/step", method="POST"))

    assert _restart(server, '{"species.wolf.count": 30, "species.sheep.count": 5}') == (200, "")

    data = _page_data(server)
    assert [f["step"] for f in data["steps"]] == [0]
    assert data["max_bites"] == SPEC.grid.max_bites
    assert data["total_steps"] == SPEC.steps
    codes = [a[1] for a in data["steps"][0]["animals"]]
    assert (codes.count(1), codes.count(0)) == (30, 5)
    wolves = next(c for c in data["controls"] if c["key"] == "species.wolf.count")
    assert (wolves["default"], wolves["value"]) == (SPEC.species.wolf.count, 30)


@pytest.mark.parametrize(
    "body",
    [
        "not json",
        "[1]",
        '{"species.wolf.count": 100000}',
        '{"species.wolf.count": 2.5}',
        '{"species.wolf.count": "9"}',
        '{"species.wolf.count": NaN}',
        '{"seed": 1.5}',
        '{"laws.predation": 1}',
    ],
)
def test_bad_settings_are_refused_and_the_world_goes_on(server: str, body: str) -> None:
    before = _page_data(server)
    status, error = _restart(server, body)
    assert status == 400 and error
    assert _page_data(server) == before


def test_restart_refuses_other_sites(server: str) -> None:
    req = urllib.request.Request(
        server + "/restart", data=b"{}", method="POST", headers={"Origin": "https://evil.example"}
    )
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(req)
    assert err.value.code == 403


def test_settings_start_at_the_world_and_seed_moves_both_seeds() -> None:
    controls = load_controls()
    for path in CONFIGS_DIR.glob("*.yaml"):
        spec = load_config(path, WorldSpec)
        offered = LiveWorld(spec, make_brains(spec.brain_choices()), controls)
        data = {c.key: offered._control(c)["default"] for c in controls}
        assert changed_spec(spec, controls, data) == spec  # nothing moved: the same world

        keys = {c.key for c in offered.controls}
        # always_kill never reads the kill chance, so it gets no slider
        reads_it = spec.laws.predation != "always_kill"
        assert ("species.wolf.predation_success" in keys) == reads_it

    changed = changed_spec(SPEC, controls, {"seed": 7, "steps": 20})
    assert (changed.seed, changed.world_seed, changed.steps) == (7, 7, 20)
