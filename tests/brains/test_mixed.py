"""The mixed brain: a stable share of the animals on one brain, the rest on another."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import replace

import pytest

from herdmind.brains.base import Decision
from herdmind.brains.mixed import MixedBrain, MixedParams, PartParams, on_model
from herdmind.brains.registry import (
    brain_profiles,
    brain_record,
    brain_usage,
    make_brain,
    make_brains,
)
from herdmind.brains.testing import check_brain_contract
from herdmind.common.run import read_meta
from herdmind.common.seeding import make_rng
from herdmind.encoding.actions import actions_for
from herdmind.encoding.engine import encode
from herdmind.encoding.state import Perception
from herdmind.world.experiment import run_experiment
from herdmind.world.spec import with_brains
from tests.specs import micro_spec

HALF = "rules-50-random"
SHEEP = encode(1, Perception("sheep", 5, False, ()), actions_for("sheep", 1), "", make_rng(0))


def _qs(ids):
    return [replace(SHEEP, agent_id=i) for i in ids]


class _Fake:
    """Answers with its own name and counts its calls, like a paid brain would."""

    def __init__(self, name):
        self.name, self.model_version, self.asked = name, f"{name}-1", []
        self.usage = {"decisions": 0}

    def decide_batch(self, questions):
        self.asked.append([q.agent_id for q in questions])
        self.usage["decisions"] += len(questions)
        return [
            Decision((1 / len(q.options),) * len(q.options), 0.0, self.name, self.model_version)
            for q in questions
        ]


def _mixed(share=0.5):
    params = MixedParams(share, PartParams("a"), PartParams("b"))
    return MixedBrain(params, "p", _Fake("a"), _Fake("b"))


def test_contract():
    check_brain_contract(make_brain("mixed", HALF), _qs(range(1, 20)), {"rules", "random"})


@pytest.mark.parametrize("share", [0.1, 0.2, 0.5, 0.8])
@pytest.mark.parametrize("first,count", [(1, 60), (61, 12), (80, 31), (5000, 200)])
def test_any_block_of_ids_holds_close_to_the_share(share, first, count):
    n = sum(on_model(i, share) for i in range(first, first + count))
    assert abs(n - share * count) <= 2


def test_answers_come_back_in_question_order_from_the_animals_own_brain():
    brain, ids = _mixed(), [9, 2, 7, 4, 1]
    decisions = brain.decide_batch(_qs(ids))
    assert [d.brain for d in decisions] == ["a" if on_model(i, 0.5) else "b" for i in ids]
    assert {d.brain for d in decisions} == {"a", "b"}
    asked = brain.parts["model"].asked + brain.parts["rest"].asked
    assert len(asked) == 2 and sorted(asked[0] + asked[1]) == sorted(ids)  # one batch each


def test_a_brain_with_no_animals_this_step_is_not_called():
    brain = _mixed()
    lone = next(i for i in range(1, 50) if not on_model(i, 0.5))
    brain.decide_batch(_qs([lone]))
    assert brain.parts["model"].asked == []
    assert brain.decide_batch([]) == []


@pytest.mark.parametrize("share", [0.0, 1.0, -0.1, 1.5])
def test_share_must_make_a_hybrid(share):
    with pytest.raises(ValueError, match="share"):
        MixedParams(share, PartParams("rules"), PartParams("random"))


def test_the_two_brains_must_differ():
    with pytest.raises(ValueError, match="same brain"):
        MixedParams(0.5, PartParams("rules"), PartParams("rules", "calm"))


def test_mixed_cannot_contain_mixed(tmp_path):
    (tmp_path / "mixed").mkdir()
    text = "share: 0.5\nmodel: {brain: mixed, profile: x}\nrest: {brain: random}\n"
    (tmp_path / "mixed" / "x.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="cannot contain"):
        make_brain("mixed", "x", tmp_path)


def test_a_brain_used_directly_and_inside_a_mix_is_one_instance():
    """Otherwise Jev's spend cap would apply twice. Building Jev makes no request."""
    brains = make_brains({"sheep": ("mixed", "jev-20-rules"), "wolf": "jev"})
    assert brains["sheep"].parts["model"] is brains["wolf"]


def test_usage_is_reported_by_the_inner_brains():
    brain = _mixed()
    brain.decide_batch(_qs(range(1, 11)))
    usage = brain_usage({"sheep": brain, "wolf": brain})
    assert usage.keys() == {"a/default", "b/default"}
    assert sum(u["decisions"] for u in usage.values()) == 10


def test_record_pins_both_brains_and_its_hash_follows_their_numbers():
    record = brain_record(make_brain("mixed", HALF))
    assert record["parts"]["model"] == brain_record(make_brain("rules"))
    assert record["parts"]["rest"]["model_version"] in record["model_version"]
    other = brain_record(_mixed())
    assert other["params_hash"] != record["params_hash"]
    assert "parts" not in brain_record(make_brain("rules"))


def test_every_shipped_profile_names_profiles_that_exist():
    profiles = brain_profiles()
    for p in profiles["mixed"].values():
        for part in (p["model"], p["rest"]):
            assert part["profile"] in profiles[part["brain"]]


def test_a_hybrid_run_logs_who_decided_and_each_animal_keeps_its_brain(tmp_path):
    spec = with_brains(micro_spec(steps=15), [f"sheep=mixed:{HALF}", "wolf=rules"])
    run = run_experiment(spec, tmp_path)
    assert run.name == f"micro_mixed@{HALF}+rules_15st_s0"
    lines = (run / "decisions.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(x) for x in lines]
    by_animal = {}
    for r in rows:
        by_animal.setdefault((r["species"], r["agent_id"]), set()).add(r["brain"])
    assert all(len(b) == 1 for b in by_animal.values())
    sheep = Counter(next(iter(b)) for (sp, _), b in by_animal.items() if sp == "sheep")
    assert sheep["rules"] and sheep["random"]
    assert all(b == {"rules"} for (sp, _), b in by_animal.items() if sp == "wolf")
    assert read_meta(run)["brains"]["sheep"]["parts"]["model"]["brain"] == "rules"
