"""Student brain, registered as ``decider``: Mapika Decider 2B running on this machine.

Decider reads one prompt per animal (briefing, perceptions, the question line and the
options in the order ``encoding/`` shuffled them) and scores every option in a single
forward pass. This brain turns those scores into a distribution; it never picks.

The prompt is built by ``distill/student.py``, the same code training uses, so the
student is asked at run time exactly as it was trained. The weights are fetched there
too: ``distill/`` is the only place allowed to download them. The question line must
equal the Jev teacher's (a test checks the shipped profiles), or we would be
measuring the wording rather than the model.

``torch`` and ``decider`` come with the ``train`` extra and load on the first batch,
so building this brain (and the fast tests) never needs them.

A profile may name a LoRA adapter (``adapter``, the ``{name: tensor}`` file the training
notebook saves) to load over the pinned base weights. ``model_version`` is
``<repo>@<commit>``, plus ``+lora-<first 12 hex of the file's sha256>`` with an adapter, so
a run records exactly which weights decided.
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from herdmind.brains.base import Decision
from herdmind.common.config import REPO_ROOT
from herdmind.distill.student import (
    LoraParams,
    PromptRow,
    build_items,
    load_adapter,
    load_student,
    make_context,
)
from herdmind.encoding.question import Question

logger = logging.getLogger(__name__)

DEVICES = ("cuda", "cpu")
DTYPES = ("bfloat16", "float16", "float32")
_COMMIT = re.compile(r"[0-9a-f]{40}")

# Raw option scores (logits), one list per row, aligned with that row's options.
Scorer = Callable[[Sequence[PromptRow]], list[list[float]]]


class DeciderError(RuntimeError):
    """The model could not run, or did not score exactly the offered options."""


@dataclass(frozen=True)
class DeciderParams:
    """The Decider brain's model pin, prompt and runtime; the profile YAML sets them all."""

    model: str  # Hub repo id
    revision: str  # 40-hex Hub commit, never a branch
    question_text: str  # prompt text: must equal the Jev profile's ``instructions``
    device: str
    dtype: str
    batch_size: int  # prompts per forward pass
    max_ctx_tokens: int  # context budget per prompt, as in training
    temperature: float  # probs = softmax(logits / temperature)
    adapter: str  # LoRA weights file, relative to the repo root; "" = base weights only
    lora: LoraParams  # the adapter's shape as trained; unused without an adapter

    def __post_init__(self) -> None:
        if not _COMMIT.fullmatch(self.revision):
            raise ValueError(f"pin a 40-hex Hub commit, not {self.revision!r}")
        if self.device not in DEVICES or self.dtype not in DTYPES:
            raise ValueError(f"device in {DEVICES} and dtype in {DTYPES} required")
        if self.batch_size < 1 or self.max_ctx_tokens < 1:
            raise ValueError("batch_size and max_ctx_tokens must be >= 1")
        if not (math.isfinite(self.temperature) and self.temperature > 0):
            raise ValueError(f"temperature must be finite and > 0, got {self.temperature}")


def probs_from_logits(
    logits: Sequence[float], n_options: int, temperature: float
) -> tuple[float, ...]:
    """Temperature softmax over one row's option scores.

    Raises:
        DeciderError: If the row has a score count other than ``n_options`` (a missing
            option is never a silent zero) or a score that is not finite.
    """
    z = np.asarray(logits, dtype=float)
    if z.shape != (n_options,):
        raise DeciderError(f"{z.size} scores for {n_options} options")
    if not np.all(np.isfinite(z)):
        raise DeciderError(f"non-finite scores: {list(z)}")
    z = z / temperature
    e = np.exp(z - z.max())  # shifted, so large logits cannot overflow
    return tuple(float(v) for v in e / e.sum())


def torch_backend(p: DeciderParams) -> Scorer:
    """Load the pinned weights now and return a scorer over them.

    Loading takes seconds to minutes (download, then moving 3.8 GB to the GPU), so the
    brain calls this before its clock starts: no Decision's latency includes it.
    """
    import torch
    from decider.model import collate
    from decider.prompt import MAX_OPTIONS

    if p.device == "cuda" and not torch.cuda.is_available():
        raise DeciderError("profile asks for cuda, but torch sees no CUDA GPU")
    model, chat = load_student(p.model, p.revision, p.dtype)
    if p.adapter:
        load_adapter(model, REPO_ROOT / p.adapter, p.lora, p.dtype)
    model = model.to(p.device).eval()
    logger.info("decider: loaded %s@%s on %s (%s)", p.model, p.revision, p.device, p.dtype)

    def score(rows: Sequence[PromptRow]) -> list[list[float]]:
        items = build_items(rows, model.tok, p.question_text, p.max_ctx_tokens, chat=chat)
        batch = collate(items, model.tok.pad_token_id)
        with torch.inference_mode():
            logits = model(
                {k: v.to(p.device) if torch.is_tensor(v) else v for k, v in batch.items()}
            )
        # One question per prompt, so one row each; options past a row's count are -inf.
        if tuple(logits.shape) != (len(rows), MAX_OPTIONS):
            raise DeciderError(
                f"logits {tuple(logits.shape)}, expected ({len(rows)}, {MAX_OPTIONS})"
            )
        return [logits[i, : len(r.options)].float().cpu().tolist() for i, r in enumerate(rows)]

    return score


class DeciderBrain:
    """Scores every offered option with the local student and returns the distribution."""

    name: str = "decider"

    def __init__(self, params: DeciderParams, profile: str, backend: Scorer | None = None) -> None:
        """Build from a loaded profile; tests pass a fake ``backend``, so no torch."""
        self.params, self.profile = params, profile
        self.model_version = f"{params.model}@{params.revision}"
        if params.adapter:  # hashed now, so a missing file fails before the run starts
            digest = hashlib.sha256((REPO_ROOT / params.adapter).read_bytes()).hexdigest()
            self.model_version += f"+lora-{digest[:12]}"
        self._score = backend  # the real model loads on the first batch, before timing

    def decide_batch(self, questions: Sequence[Question]) -> list[Decision]:
        if self._score is None:
            self._score = torch_backend(self.params)
        out: list[Decision] = []
        size = self.params.batch_size
        for i in range(0, len(questions), size):
            chunk = questions[i : i + size]
            rows = [PromptRow(make_context(q.briefing, q.state_text), q.options) for q in chunk]
            start = time.perf_counter()
            scores = self._score(rows)
            if len(scores) != len(rows):
                raise DeciderError(f"{len(scores)} score rows for {len(rows)} prompts")
            # One forward pass serves the whole chunk, so each decision gets an equal share.
            latency = (time.perf_counter() - start) / len(chunk)
            out.extend(
                Decision(
                    probs=probs_from_logits(s, len(q.options), self.params.temperature),
                    latency_s=latency,
                    brain=self.name,
                    model_version=self.model_version,
                )
                for q, s in zip(chunk, scores, strict=True)
            )
        return out
