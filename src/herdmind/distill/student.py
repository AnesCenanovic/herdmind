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
from typing import Any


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
