from dataclasses import replace

import numpy as np
import pytest

from herdmind.brains.jev import JevBrain, JevBudgetError, JevError, JevHTTPError, JevParams
from herdmind.brains.registry import PROFILES_DIR, brain_record
from herdmind.brains.testing import check_brain_contract
from herdmind.common.config import load_config
from herdmind.encoding.actions import actions_for
from herdmind.encoding.engine import encode
from herdmind.encoding.state import Perception, Sighting


def _qs():
    rng = np.random.default_rng(0)
    sheep = Perception("sheep", 5, True, (Sighting("wolf", 2, "north"),))
    wolf = Perception("wolf", 20, None, (Sighting("sheep", 3, "east"),))
    return [
        encode(1, sheep, actions_for("sheep", 1), "You are a sheep.", rng),
        encode(2, wolf, actions_for("wolf", 2), "You are a wolf.", rng),
    ]


def _params(tmp_path, **kw):
    p = load_config(PROFILES_DIR / "jev" / "default.yaml", JevParams)
    return replace(p, cache_dir=str(tmp_path), backoff_s=0.0, **kw)


class FakeJev:
    """Answers like the Decisions API, with two-decimal probabilities that miss sum 1."""

    def __init__(self, fail_first=()):
        self.calls, self.fail_first = 0, list(fail_first)

    def __call__(self, body):
        self.calls += 1
        if self.fail_first:
            raise JevHTTPError(self.fail_first.pop(0), "fake")
        opts = list(body["questions"]["action"]["criteria"])
        raw = {o: 0.05 for o in opts}
        # First-listed gets the mass (tests see order kept); sum 0.99, like rounding.
        raw[opts[0]] = round(0.99 - 0.05 * (len(opts) - 1), 2)
        return {
            "model": "typesafe/jev-1.13-20260917",
            "answers": {"action": {"type": "choice", "choice": opts[0], "probabilities": raw}},
            "usage": {"cost": 0.00002},
        }


def test_contract_and_cache(tmp_path):
    fake = FakeJev()
    brain = JevBrain(_params(tmp_path), "default", fake)
    qs = _qs()
    first = check_brain_contract(brain, qs)
    assert fake.calls == len(qs)  # the second contract call came from disk
    assert all(abs(sum(d.probs) - 1) < 1e-9 for d in first)
    assert [q.options[int(np.argmax(d.probs))] for q, d in zip(qs, first, strict=True)] == [
        q.options[0] for q in qs
    ]
    again = brain.decide_batch(qs)
    assert all(d.cached for d in again) and not any(d.cached for d in first)
    assert first[0].model_version == "typesafe/jev-1.13-20260917"


def test_retries_then_fails_fast(tmp_path):
    fake = FakeJev(fail_first=[429, 503])
    assert JevBrain(_params(tmp_path), "default", fake).decide_batch(_qs()[:1])
    assert fake.calls == 3
    with pytest.raises(JevHTTPError):
        JevBrain(_params(tmp_path / "b"), "default", FakeJev([401])).decide_batch(_qs()[:1])
    with pytest.raises(JevHTTPError):
        JevBrain(
            _params(tmp_path / "c", max_retries=1), "default", FakeJev([429, 429])
        ).decide_batch(_qs()[:1])


def test_missing_option_or_refusal_is_an_error(tmp_path):
    def drop_one(body):
        out = FakeJev()(body)
        out["answers"]["action"]["probabilities"].popitem()
        return out

    def refuse(body):
        return {"answers": {"action": {"type": "refusal"}}}

    for backend in (drop_one, refuse):
        brain = JevBrain(_params(tmp_path), "default", backend)
        with pytest.raises(JevError):
            brain.decide_batch(_qs()[:1])
    assert not list(tmp_path.glob("*.json"))  # bad answers are never cached


def test_bad_values_are_an_error(tmp_path):
    def bad(value):
        def backend(body):
            out = FakeJev()(body)
            probs = out["answers"]["action"]["probabilities"]
            probs[next(iter(probs))] = value
            return out

        return backend

    for value in (-0.5, float("nan"), 5.0):  # negative, non-finite, sum far from 1
        with pytest.raises(JevError):
            JevBrain(_params(tmp_path), "default", bad(value)).decide_batch(_qs()[:1])


def test_option_order_is_part_of_the_cache_key(tmp_path):
    fake = FakeJev()
    brain = JevBrain(_params(tmp_path), "default", fake)
    q = _qs()[0]
    flipped = replace(q, options=q.options[::-1])
    brain.decide_batch([q])
    assert not brain.decide_batch([flipped])[0].cached
    assert fake.calls == 2


def test_identical_questions_in_one_step_share_one_request(tmp_path):
    fake = FakeJev()
    q = _qs()[0]
    a, b = JevBrain(_params(tmp_path), "default", fake).decide_batch([q, replace(q, agent_id=9)])
    assert fake.calls == 1 and a == b


def test_unpinned_model_rejected(tmp_path):
    with pytest.raises(ValueError):
        _params(tmp_path, model="~typesafe/jev-latest")


def test_run_record(tmp_path):
    rec = brain_record(JevBrain(_params(tmp_path), "default", FakeJev()))
    assert rec["model_version"] == "typesafe/jev-1.13" and rec["params"]["instructions"]


def test_spend_cap_stops_the_run_before_more_requests(tmp_path):
    fake = FakeJev()  # each request reports $0.00002
    brain = JevBrain(_params(tmp_path, max_cost_usd=0.00003), "default", fake)
    brain.decide_batch(_qs())  # 2 requests: $0.00004, past the cap
    calls = fake.calls
    with pytest.raises(JevBudgetError, match="max_cost_usd"):
        brain.decide_batch(_qs())
    assert fake.calls == calls  # nothing more was asked


def test_cached_answers_do_not_count_toward_the_cap(tmp_path):
    JevBrain(_params(tmp_path), "default", FakeJev()).decide_batch(_qs())  # fills the cache
    brain = JevBrain(_params(tmp_path, max_cost_usd=0.00001), "default", FakeJev())
    for _ in range(3):
        brain.decide_batch(_qs())  # all from disk: $0, never stopped
    assert brain.usage["cost_usd"] == 0.0


def test_spend_cap_must_be_positive(tmp_path):
    with pytest.raises(ValueError, match="max_cost_usd"):
        _params(tmp_path, max_cost_usd=0.0)


def test_a_reply_without_cost_stops_the_run_instead_of_disabling_the_cap(tmp_path):
    def no_cost(body):
        reply = FakeJev()(body)
        del reply["usage"]
        return reply

    with pytest.raises(JevError, match="usage.cost"):
        JevBrain(_params(tmp_path), "default", no_cost).decide_batch(_qs())


def test_offline_brain_answers_from_the_cache_and_never_asks(tmp_path):
    """A free rerun replays cached answers; a miss fails instead of paying."""
    from herdmind.brains.jev import JevOfflineError, offline_backend

    params, qs = _params(tmp_path), _qs()
    paid = JevBrain(params, "default", FakeJev()).decide_batch(qs[:1])
    offline = JevBrain(params, "default", offline_backend(params))
    again = offline.decide_batch(qs[:1])
    assert again[0].probs == paid[0].probs and again[0].cached
    assert offline.usage["cost_usd"] == 0
    with pytest.raises(JevOfflineError):
        offline.decide_batch(qs[1:])
