"""The fallback teacher: Jev's client under its own name, model and cache."""

from __future__ import annotations

from dataclasses import replace

from herdmind.brains.clef import ClefBrain
from herdmind.brains.jev import JevParams
from herdmind.brains.registry import PROFILES_DIR, brain_record, make_brain
from herdmind.brains.testing import check_brain_contract
from herdmind.common.config import load_config
from tests.brains.test_jev import FakeJev, _qs


def _params(brain: str) -> JevParams:
    return load_config(PROFILES_DIR / brain / "default.yaml", JevParams)


def test_contract_and_its_own_name(tmp_path):
    sent = []
    fake = FakeJev()

    def backend(body):
        sent.append(body["model"])
        return fake(body) | {"model": "cloudflare/clef-2-20261211"}

    brain = ClefBrain(replace(_params("clef"), cache_dir=str(tmp_path)), "default", backend)
    decisions = check_brain_contract(brain, _qs())
    assert set(sent) == {"cloudflare/clef-2"}
    assert {(d.brain, d.model_version) for d in decisions} == {
        ("clef", "cloudflare/clef-2-20261211")
    }


def test_registered_and_recorded_as_clef():
    record = brain_record(make_brain("clef"))
    assert record["brain"] == "clef" and record["model_version"] == "cloudflare/clef-2"


def test_asks_what_jev_is_asked_but_never_shares_its_cache():
    clef, jev = _params("clef"), _params("jev")
    assert clef.instructions == jev.instructions
    assert clef.cache_dir != jev.cache_dir
