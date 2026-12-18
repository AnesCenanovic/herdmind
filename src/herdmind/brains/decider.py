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

Two backends run the same prompt. ``torch`` loads the Hub weights (plus the adapter) in
PyTorch; on Windows it runs eager kernels, about 1.1 s a decision on an RTX 4050 Laptop.
``llama_cpp`` reads a GGUF file with the adapter already merged in (``scripts/export_gguf.py``),
about 0.1 s a decision on the same GPU, with the same top choice on 97 % of decisions
(docs/research/decider-llama-cpp.md). Its ``model_version`` adds ``+gguf-<sha256[:12]>``.
It needs ``llama-cpp-python`` (the ``gguf`` extra).
"""

from __future__ import annotations

import ctypes
import hashlib
import logging
import math
import os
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
    load_tokenizer,
    make_context,
)
from herdmind.encoding.question import Question

logger = logging.getLogger(__name__)

DEVICES = ("cuda", "cpu")
BACKENDS = ("torch", "llama_cpp")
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
    backend: str  # "torch" (Hub weights + adapter) or "llama_cpp" (the ``gguf`` file)
    gguf: str  # GGUF file relative to the repo root, adapter merged in; "" with torch
    n_ctx: int  # llama.cpp context size in tokens, >= a whole prompt; unused with torch
    device: str
    dtype: str  # torch only: a GGUF file carries its own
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
        if self.backend not in BACKENDS:
            raise ValueError(f"backend in {BACKENDS} required, got {self.backend!r}")
        if bool(self.gguf) != (self.backend == "llama_cpp"):
            raise ValueError("name a gguf file exactly when the backend is llama_cpp")
        if self.n_ctx <= self.max_ctx_tokens:
            raise ValueError("n_ctx must exceed max_ctx_tokens: a prompt adds the question")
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


def llama_cpp_backend(p: DeciderParams) -> Scorer:
    """Load the profile's GGUF file now and return a scorer over it.

    One prompt per ``llama_decode`` and a cleared cache before each: several prompts in one
    decode change each other's probabilities (Mapika's GGUF card), one at a time repeats
    exactly. The scores are the logits of the option letters at the answer slot, as
    ``decider.model.DecisionModel`` reads them (Qwen has no logit softcap).
    """
    try:
        import llama_cpp as lc
    except ImportError as e:
        raise DeciderError(
            "backend llama_cpp needs the gguf extra: uv sync --extra train --extra gguf"
        ) from e
    from decider.prompt import letter_ids

    tok, chat = load_tokenizer(p.model, p.revision)
    letters = np.asarray(letter_ids(tok))
    quiet = lc.llama_log_callback(lambda *_: None)  # held by score(): llama.cpp calls it later
    lc.llama_log_set(quiet, ctypes.c_void_p(0))
    lc.llama_backend_init()
    mp = lc.llama_model_default_params()
    mp.n_gpu_layers = -1 if p.device == "cuda" else 0  # -1: every layer on the GPU
    model = lc.llama_model_load_from_file(os.fsencode(REPO_ROOT / p.gguf), mp)
    if not model:
        raise DeciderError(f"llama.cpp could not load {p.gguf}")
    cp = lc.llama_context_default_params()
    cp.n_ctx = cp.n_batch = cp.n_ubatch = p.n_ctx
    cp.n_seq_max = 1
    ctx = lc.llama_init_from_model(model, cp)
    if not ctx:  # e.g. no GPU memory left for the context: fail here, not in a decode
        raise DeciderError(f"llama.cpp could not make a {p.n_ctx}-token context for {p.gguf}")
    n_vocab = lc.llama_vocab_n_tokens(lc.llama_model_get_vocab(model))
    batch = lc.llama_batch_init(p.n_ctx, 0, 1)
    logger.info("decider: loaded %s with llama.cpp (device %s)", p.gguf, p.device)

    def score(rows: Sequence[PromptRow]) -> list[list[float]]:
        _ = quiet, model  # keep the callback and the model alive with the context
        items = build_items(rows, tok, p.question_text, p.max_ctx_tokens, chat=chat)
        out = []
        for row, item in zip(rows, items, strict=True):
            ids, slots = item["ids"], item["slots"]
            if len(slots) != 1 or len(ids) > p.n_ctx:
                raise DeciderError(
                    f"{len(slots)} answer slots, {len(ids)} tokens (n_ctx {p.n_ctx})"
                )
            lc.llama_memory_clear(lc.llama_get_memory(ctx), True)
            for i, t in enumerate(ids):
                batch.token[i], batch.pos[i], batch.n_seq_id[i] = t, i, 1
                batch.seq_id[i][0], batch.logits[i] = 0, i == slots[0]
            batch.n_tokens = len(ids)
            if lc.llama_decode(ctx, batch) != 0:
                raise DeciderError("llama_decode failed")
            raw = lc.llama_get_logits_ith(ctx, slots[0])
            logits = np.ctypeslib.as_array(
                ctypes.cast(raw, ctypes.POINTER(ctypes.c_float)), (n_vocab,)
            )
            out.append(logits[letters][: len(row.options)].astype(float).tolist())
        return out

    return score


_BACKENDS: dict[str, Callable[[DeciderParams], Scorer]] = {
    "torch": torch_backend,
    "llama_cpp": llama_cpp_backend,
}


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
        if params.gguf:  # the file that actually runs, so the version names it too
            self.model_version += f"+gguf-{_sha256(REPO_ROOT / params.gguf)[:12]}"
        self._score = backend  # the real model loads on the first batch, before timing

    def decide_batch(self, questions: Sequence[Question]) -> list[Decision]:
        if self._score is None:
            self._score = _BACKENDS[self.params.backend](self.params)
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


def _sha256(path: os.PathLike[str] | str) -> str:
    """Hash a file in chunks: a GGUF file is about 2 GB."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()
