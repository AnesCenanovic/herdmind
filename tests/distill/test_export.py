"""Merging a LoRA adapter into the weight file, against a hand-computed example."""

from __future__ import annotations

import pytest

from herdmind.distill.student import LoraParams

torch = pytest.importorskip("torch")
from herdmind.distill.export import merge_adapter  # noqa: E402 (needs torch)

_A = "lm.model.layers.0.mlp.up_proj.lora_A.default.weight"
_B = "lm.model.layers.0.mlp.up_proj.lora_B.default.weight"
_W = "model.language_model.layers.0.mlp.up_proj.weight"


def test_merge_adds_scaled_low_rank_update():
    weights = {_W: torch.zeros(2, 3), "model.language_model.norm.weight": torch.ones(3)}
    a = torch.tensor([[1.0, 2.0, 3.0]])  # rank 1, 3 inputs
    b = torch.tensor([[1.0], [-1.0]])  # 2 outputs
    merged = merge_adapter(weights, {_A: a, _B: b}, LoraParams(1, 2, ("all-linear",)))
    # B @ A = [[1, 2, 3], [-1, -2, -3]], times alpha / rank = 2
    assert merged[_W].tolist() == [[2.0, 4.0, 6.0], [-2.0, -4.0, -6.0]]
    assert merged["model.language_model.norm.weight"] is weights["model.language_model.norm.weight"]
    assert weights[_W].abs().sum() == 0  # the input is not changed


def test_merged_weights_are_float32():
    weights = {_W: torch.zeros(2, 3, dtype=torch.bfloat16)}
    merged = merge_adapter(
        weights, {_A: torch.ones(1, 3), _B: torch.ones(2, 1)}, LoraParams(1, 1, ("all-linear",))
    )
    assert merged[_W].dtype == torch.float32  # not rounded back to bf16 before conversion


@pytest.mark.parametrize(
    ("adapter", "match"),
    [
        ({_A: torch.ones(1, 3)}, "lora_A and one lora_B"),
        (
            {
                _A.replace("up_proj", "gate_proj"): torch.ones(1, 3),
                _B.replace("up_proj", "gate_proj"): torch.ones(2, 1),
            },
            "matches 0 weights",
        ),
        ({_A: torch.ones(1, 4), _B: torch.ones(2, 1)}, "update"),
    ],
)
def test_merge_rejects_an_adapter_that_does_not_fit(adapter, match):
    with pytest.raises(ValueError, match=match):
        merge_adapter({_W: torch.zeros(2, 3)}, adapter, LoraParams(1, 1, ("all-linear",)))
