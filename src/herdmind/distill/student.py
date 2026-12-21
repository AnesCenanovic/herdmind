"""The student model's prompt and weights, shared by training and the ``decider`` brain.

Training and inference must show the model the same prompt, so both build it here.
Loading the pinned weights also lives here: ``distill/`` is the only place allowed to
download them (CLAUDE.md), and the brain calls in rather than downloading itself.

``torch``, ``decider`` and ``huggingface_hub`` are imported inside functions: they come
with the ``train`` extra, and the rest of the project must import without them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import torch

ALL_LINEAR = "all-linear"


@dataclass(frozen=True)
class LoraParams:
    """LoRA shape. Rank follows the Decider v12 card.

    TODO(verify): the card gives rank and learning rate only; alpha and the
    target modules are our choice, the vendor's LoRA script is not public.
    """

    rank: int
    alpha: int
    # ("all-linear",) adapts every linear layer except the output head.
    target_modules: tuple[str, ...]


def make_context(briefing: str, state_text: str) -> str:
    """Join briefing and perceptions into the student's context text.

    Training rows and the ``decider`` brain both call this, so the student sees the
    same layout at run time as in training: briefing first, then perceptions.
    """
    return f"{briefing}\n\n{state_text}" if briefing else state_text


@dataclass(frozen=True)
class PromptRow:
    """One question for the student: context, options in the order to show, and a label.

    ``gold`` indexes ``options``; it only matters for training (inference passes 0).
    """

    context: str
    options: tuple[str, ...]
    gold: int = 0


@dataclass(frozen=True)
class _PromptQuestion:
    """The shape ``decider.prompt.build`` reads; ``gold`` indexes ``options``."""

    text: str
    options: tuple[str, ...]
    gold: int


@dataclass(frozen=True)
class _PromptExample:
    context: str
    qs: tuple[_PromptQuestion, ...]


class _KeepOrder:
    """Stands in for the RNG ``decider.prompt.build`` shuffles options with.

    Options were already shuffled by ``encoding/`` when the teacher was asked;
    keeping that order keeps teacher probabilities aligned with the prompt.
    """

    def shuffle(self, x: list) -> None:
        return None

    def sample(self, xs: list, k: int) -> list:
        return xs[:k]


def build_items(
    rows: Sequence[PromptRow],
    tok: Any,
    question_text: str,
    max_ctx_tokens: int,
    chat: Any = None,
) -> list:
    """Tokenize rows into Decider prompts, one question per row, options in the given order.

    Raises:
        ValueError: If a row has more options than the model reads, or a prompt does
            not show exactly the row's options in order; probabilities would then
            belong to the wrong options.
    """
    from decider.prompt import MAX_OPTIONS, build

    too_wide = [len(r.options) for r in rows if len(r.options) > MAX_OPTIONS]
    if too_wide:
        raise ValueError(f"a row has {too_wide[0]} options, the model reads at most {MAX_OPTIONS}")
    items = [
        build(
            _PromptExample(r.context, (_PromptQuestion(question_text, r.options, r.gold),)),
            tok,
            _KeepOrder(),
            max_options=MAX_OPTIONS,
            max_ctx_tokens=max_ctx_tokens,
            chat=chat,
        )
        for r in rows
    ]
    for row, item in zip(rows, items, strict=True):
        if item["perms"] != [list(range(len(row.options)))]:
            raise ValueError(f"prompt options do not match the given ones: {item['perms']}")
    return items


def load_student(model: str, revision: str, dtype: str, grad_ckpt: bool = False) -> tuple[Any, Any]:
    """Fetch the pinned weights and load Decider; returns ``(model, chat template)``.

    Args:
        model: Hub repo id, e.g. ``Mapika/decider-2b``.
        revision: Hub commit of the weights; a branch name would make runs unreproducible.
        dtype: torch dtype name, e.g. ``bfloat16``.
        grad_ckpt: Passed to ``DecisionModel``; training sets its own checkpointing.
    """
    import torch
    from decider.model import DecisionModel
    from decider.prompt import chat_for_model
    from huggingface_hub import snapshot_download

    # DecisionModel takes no revision, so it loads the pinned snapshot's folder.
    path = snapshot_download(model, revision=revision)
    student = DecisionModel(path, dtype=getattr(torch, dtype), grad_ckpt=grad_ckpt)
    # The repo id, not the local path: the chat template may be picked by model name.
    return student, chat_for_model(model, student.tok)


def load_tokenizer(model: str, revision: str) -> tuple[Any, Any]:
    """Fetch only the pinned tokenizer files; returns ``(tokenizer, chat template)``.

    For backends that read the weights from elsewhere (a GGUF file) but must build the
    same prompt as training, so they skip the 3.8 GB weight download.
    """
    from decider.prompt import chat_for_model
    from huggingface_hub import snapshot_download
    from transformers import AutoTokenizer

    path = snapshot_download(model, revision=revision, allow_patterns=["*.json", "*.jinja"])
    tok = AutoTokenizer.from_pretrained(path)
    return tok, chat_for_model(model, tok)


def add_lora(lm: torch.nn.Module, params: LoraParams) -> int:
    """Freeze ``lm`` and add trainable LoRA adapters to it, in place.

    Adapters are kept in float32 whatever the base dtype is: in half precision
    a 1e-4 update is partly rounded away, and float16 gradients cannot be
    unscaled. The forward pass mixes the two under autocast.

    Returns:
        Number of trainable parameters.

    Raises:
        RuntimeError: If nothing became trainable, or the output head did: the
            student reads its answer from frozen head rows, so the head must not move.
    """
    import torch
    from peft import LoraConfig, inject_adapter_in_model

    targets = ALL_LINEAR if params.target_modules == (ALL_LINEAR,) else list(params.target_modules)
    cfg = LoraConfig(r=params.rank, lora_alpha=params.alpha, target_modules=targets)
    inject_adapter_in_model(cfg, lm)
    trainable = {n: p for n, p in lm.named_parameters() if p.requires_grad}
    if not trainable:
        raise RuntimeError(f"no module matched target_modules={params.target_modules}")
    stray = [n for n in trainable if "lora_" not in n or "lm_head" in n]
    if stray:
        raise RuntimeError(f"unexpected trainable parameters, e.g. {stray[:3]}")
    for p in trainable.values():
        p.data = p.data.to(torch.float32)
    return sum(p.numel() for p in trainable.values())


def load_adapter(model: Any, path: str | Path, lora: LoraParams, dtype: str) -> None:
    """Add LoRA layers to a loaded student and fill them from a saved adapter, in place.

    The file is the ``{parameter name: tensor}`` dict the training notebook saves
    (``adapter.pt``). Adapters are cast to the base ``dtype``: at run time the model runs
    without autocast, so float32 adapters over half-precision layers would not multiply.

    Raises:
        ValueError: If the file's parameters are not exactly the ones ``lora`` creates,
            i.e. the adapter was trained with another shape or on another model.
    """
    import torch

    add_lora(model.lm, lora)
    params = {n: p for n, p in model.named_parameters() if p.requires_grad}
    state = torch.load(path, map_location="cpu", weights_only=True)
    if set(state) != set(params):
        missing, extra = sorted(set(params) - set(state)), sorted(set(state) - set(params))
        raise ValueError(f"adapter does not fit: missing {missing[:2]}, unexpected {extra[:2]}")
    for n, p in params.items():
        p.data = state[n].to(device=p.device, dtype=getattr(torch, dtype))
        p.requires_grad_(False)
