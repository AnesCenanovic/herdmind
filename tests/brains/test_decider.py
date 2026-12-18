"""Decider brain on a fake scorer: no torch, no weights, no GPU."""

from __future__ import annotations

import hashlib
import math
from dataclasses import replace

import numpy as np
import pytest

from herdmind.brains import decider
from herdmind.brains.decider import DeciderBrain, DeciderError, DeciderParams, probs_from_logits
from herdmind.brains.jev import JevParams
from herdmind.brains.registry import PROFILES_DIR, brain_record, make_brain
from herdmind.brains.testing import check_brain_contract
from herdmind.common.config import CONFIGS_DIR, load_config
from herdmind.distill.pilot import PilotConfig
from herdmind.distill.student import make_context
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


def _params(**kw):
    return replace(load_config(PROFILES_DIR / "decider" / "default.yaml", DeciderParams), **kw)


class FakeScorer:
    """Scores the first-listed option highest, so tests can see the order was kept."""

    def __init__(self):
        self.calls = []

    def __call__(self, rows):
        self.calls.append(list(rows))
        return [[2.0] + [0.0] * (len(r.options) - 1) for r in rows]


def test_contract_on_a_fake_scorer():
    decisions = check_brain_contract(DeciderBrain(_params(), "default", FakeScorer()), _qs())
    for d in decisions:
        assert int(np.argmax(d.probs)) == 0  # options kept in the encoder's shuffled order
        assert d.model_version == f"Mapika/decider-2b@{_params().revision}"
        assert not d.cached


def test_prompt_rows_carry_briefing_perceptions_and_options():
    fake = FakeScorer()
    qs = _qs()
    DeciderBrain(_params(batch_size=1), "default", fake).decide_batch(qs)
    assert [len(c) for c in fake.calls] == [1, 1]  # batch_size splits the step
    for q, (row,) in zip(qs, fake.calls, strict=True):
        assert row.context == make_context(q.briefing, q.state_text)
        assert row.options == q.options


def test_softmax_against_hand_computed_values():
    # exp(0) : exp(ln 3) = 1 : 3
    assert probs_from_logits([0.0, math.log(3)], 2, 1.0) == pytest.approx((0.25, 0.75))
    # temperature 2 halves the logits: 1 : sqrt(3)
    s3 = math.sqrt(3)
    assert probs_from_logits([0.0, math.log(3)], 2, 2.0) == pytest.approx(
        (1 / (1 + s3), s3 / (1 + s3))
    )
    # large logits must not overflow
    assert probs_from_logits([1000.0, 1000.0], 2, 1.0) == pytest.approx((0.5, 0.5))


@pytest.mark.parametrize(
    "logits", [[0.0], [0.0, 1.0, 2.0], [0.0, float("nan")], [0.0, float("-inf")]]
)
def test_bad_scores_fail_loudly(logits):
    with pytest.raises(DeciderError):
        probs_from_logits(logits, 2, 1.0)


def test_missing_score_row_fails_loudly():
    brain = DeciderBrain(_params(), "default", lambda rows: [[0.0, 0.0]])
    with pytest.raises(DeciderError, match="score rows"):
        brain.decide_batch(_qs())


@pytest.mark.parametrize(
    "bad",
    [
        {"revision": "main"},
        {"device": "tpu"},
        {"dtype": "int8"},
        {"batch_size": 0},
        {"temperature": 0.0},
        {"backend": "onnx"},
        {"gguf": "data/gguf/x.gguf"},  # a gguf file with the torch backend
        {"backend": "llama_cpp"},  # llama_cpp without a gguf file
        {"n_ctx": 1536},  # no room for the question after a full context
    ],
)
def test_bad_params_fail_loudly(bad):
    with pytest.raises(ValueError):
        _params(**bad)


def test_shipped_profile_builds_without_torch_and_records_its_pin():
    record = brain_record(make_brain("decider"))
    assert record["brain"] == "decider"
    assert record["model_version"].endswith(_params().revision)


def test_student_is_asked_the_teachers_question():
    """Teacher and student must read the same question line, or we measure the wording."""
    jev = load_config(PROFILES_DIR / "jev" / "default.yaml", JevParams).instructions
    assert _params().question_text == jev
    assert load_config(CONFIGS_DIR / "train" / "pilot-lora.yaml", PilotConfig).question_text == jev


def test_an_adapter_is_named_in_model_version(tmp_path):
    adapter = tmp_path / "adapter.pt"
    adapter.write_bytes(b"weights")
    brain = DeciderBrain(_params(adapter=str(adapter)), "test", backend=FakeScorer())
    # sha256(b"weights") starts with 1ee6...; the version names the exact file
    assert brain.model_version.endswith("+lora-" + hashlib.sha256(b"weights").hexdigest()[:12])
    assert "+lora-" not in DeciderBrain(_params(), "test", backend=FakeScorer()).model_version


def test_a_missing_adapter_fails_before_the_run(tmp_path):
    with pytest.raises(FileNotFoundError):
        DeciderBrain(_params(adapter=str(tmp_path / "nope.pt")), "test", backend=FakeScorer())


def test_a_gguf_file_is_named_in_model_version(tmp_path, monkeypatch):
    (tmp_path / "m.gguf").write_bytes(b"gguf")
    monkeypatch.setattr(decider, "REPO_ROOT", tmp_path)
    params = _params(backend="llama_cpp", gguf="m.gguf")
    brain = DeciderBrain(params, "test", backend=FakeScorer())
    assert brain.model_version.endswith("+gguf-" + hashlib.sha256(b"gguf").hexdigest()[:12])
    check_brain_contract(brain, _qs())


def test_a_missing_gguf_file_fails_before_the_run(tmp_path, monkeypatch):
    monkeypatch.setattr(decider, "REPO_ROOT", tmp_path)
    with pytest.raises(FileNotFoundError):
        DeciderBrain(_params(backend="llama_cpp", gguf="nope.gguf"), "test", backend=FakeScorer())
