"""Teacher brain, registered as ``jev``: hosted Jev on OpenRouter's Decisions API.

The only module allowed to touch the network (CLAUDE.md). One request per animal,
because a request has one ``state`` and an animal must not see others' perceptions;
requests within a step run in parallel. Jev has no seed, so reproducibility comes
from the disk cache: an identical request (same text, same option order) is answered
from disk and marked ``cached=True``. API details and open checks are in
``docs/research/jev-decisions-api.md``.

The fallback teacher (``brains/clef.py``) subclasses ``JevBrain`` and uses this client.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter

from herdmind.brains.base import Decision
from herdmind.common.config import REPO_ROOT
from herdmind.encoding.question import Question

logger = logging.getLogger(__name__)

API_KEY_ENV = "OPENROUTER_API_KEY"
QUESTION_ID = "action"  # the answer key only; Jev never sees question ids
# 408/429 timeout and rate limit, 5xx/524/529 provider trouble; None: no usable reply.
RETRY_STATUS = frozenset({None, 408, 429, 500, 502, 503, 524, 529})

Backend = Callable[[dict[str, Any]], dict[str, Any]]


class JevError(RuntimeError):
    """Jev answered, but not with a usable distribution over the offered options."""


class JevBudgetError(JevError):
    """This brain has spent its ``max_cost_usd``; the run stops instead of spending more."""


class JevOfflineError(JevError):
    """An offline brain met a request that is not in the cache; it never asks Jev."""


class JevHTTPError(JevError):
    """The request failed; ``status`` is the HTTP code, or None if nothing came back."""

    def __init__(self, status: int | None, detail: str) -> None:
        super().__init__(f"Decisions API request failed ({status}): {detail[:500]}")
        self.status = status


@dataclass(frozen=True)
class JevParams:
    """The Jev brain's numbers and prompt; no defaults, so the profile YAML sets them all."""

    model: str  # pinned request id, never "~typesafe/jev-latest"
    endpoint: str
    instructions: str  # the question line; prompt text, so it is hashed into the run record
    timeout_s: float
    max_retries: int
    backoff_s: float  # wait before the first retry, doubled for each further one
    max_workers: int  # parallel requests per step
    sum_tolerance: float  # how far raw probabilities may miss 1 (rounding) before it is an error
    cache_dir: str  # relative to the repo root; one JSON file per distinct request
    # Spend cap per brain instance: per run when both species use this profile (they then
    # share one instance); two Jev profiles in one run get a cap each. Checked before each
    # step, so a run overshoots by at most one step's requests. Cached replies cost $0, so
    # rerunning a stopped batch starts a fresh cap that only pays for the uncached part.
    max_cost_usd: float

    def __post_init__(self) -> None:
        if "latest" in self.model:
            raise ValueError(f"pin a Jev version, not {self.model!r}")
        if self.timeout_s <= 0 or self.max_retries < 0 or self.backoff_s < 0:
            raise ValueError("timeout_s must be > 0, max_retries and backoff_s >= 0")
        if self.max_workers < 1:
            raise ValueError("max_workers must be >= 1")
        if not self.max_cost_usd > 0:
            raise ValueError("max_cost_usd must be > 0")


def payload(q: Question, p: JevParams) -> dict[str, Any]:
    """The request for one Question; option order is kept as the encoder shuffled it."""
    return {
        "model": p.model,
        "state": {"briefing": q.briefing, "perceptions": q.state_text},
        "questions": {
            QUESTION_ID: {
                "type": "choice",
                "instructions": p.instructions,
                "criteria": {o: None for o in q.options},  # labels only: no advice per option
            }
        },
    }


def probs_from(
    body: dict[str, Any], options: Sequence[str], sum_tolerance: float
) -> tuple[float, ...]:
    """Jev's probabilities aligned with ``options``, renormalised.

    Jev answers in at most two decimals. 2,000 cached answers checked on 2026-12-16 all
    summed to 1, but nothing documents that, so rounding may still miss our 1e-6 sum
    tolerance. Only rounding-sized gaps are renormalised; anything larger is a bad answer.

    Raises:
        JevError: On a refusal, missing probabilities, a key set that is not exactly
            the offered options (a missing option is never a silent zero), negative or
            non-finite values, or a sum further than ``sum_tolerance`` from 1.
    """
    answer = body.get("answers", {}).get(QUESTION_ID) or {}
    raw = answer.get("probabilities")
    if answer.get("type") != "choice" or not isinstance(raw, dict):
        raise JevError(f"no probabilities in answer: {answer}")
    if set(raw) != set(options):
        raise JevError(f"probabilities cover {sorted(raw)}, offered {sorted(options)}")
    values = [float(raw[o]) for o in options]
    total = sum(values)
    if not all(math.isfinite(v) and v >= 0 for v in values) or abs(total - 1) > sum_tolerance:
        raise JevError(f"not a distribution (sum {total}): {raw}")
    return tuple(v / total for v in values)


def http_backend(p: JevParams) -> Backend:
    """POST to the Decisions API with the key from the environment or ``.env``."""
    load_dotenv()
    # One session reuses connections instead of a new TLS handshake per request, which
    # would land in every Decision's latency_s. Pool sized to the parallel workers.
    session = requests.Session()
    adapter = HTTPAdapter(pool_maxsize=p.max_workers)
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    def post(body: dict[str, Any]) -> dict[str, Any]:
        key = os.environ.get(API_KEY_ENV)
        if not key:
            raise JevError(f"set {API_KEY_ENV} in the environment or .env")
        try:
            resp = session.post(
                p.endpoint,
                headers={"Authorization": f"Bearer {key}"},
                json=body,
                timeout=p.timeout_s,
            )
        except requests.RequestException as e:
            raise JevHTTPError(None, str(e)) from e
        if not resp.ok:
            raise JevHTTPError(resp.status_code, resp.text)
        try:
            return resp.json()
        except ValueError as e:  # truncated or HTML 200: transient, so retried
            raise JevHTTPError(None, f"non-JSON reply: {resp.text}") from e

    return post


def offline_backend(p: JevParams) -> Backend:
    """A backend that refuses every request, for reruns that may only read the cache.

    Checking that a run reproduces must not cost money: a cached answer is enough to
    replay it, and a missing one means the rerun has already left the recorded path.
    """

    def post(body: dict[str, Any]) -> dict[str, Any]:
        raise JevOfflineError(
            "this request is not in the cache, and an offline Jev brain never asks the API"
        )

    return post


class JevBrain:
    """Asks Jev once per animal and returns its full distribution, never its ``choice``."""

    name: str = "jev"

    def __init__(self, params: JevParams, profile: str, backend: Backend | None = None) -> None:
        """Build from a loaded profile; tests pass a fake ``backend``, so no network."""
        self.params, self.profile = params, profile
        # The requested pin; each Decision carries the dated snapshot Jev reports.
        self.model_version = params.model
        self._post = backend or http_backend(params)
        self._cache = REPO_ROOT / params.cache_dir
        # Running totals for the run record (meta.json "usage"); cost in USD as Jev reports it.
        self.usage = {"decisions": 0, "requests": 0, "cached": 0, "cost_usd": 0.0}

    def decide_batch(self, questions: Sequence[Question]) -> list[Decision]:
        spent = self.usage["cost_usd"]
        if spent >= self.params.max_cost_usd:
            # The finished steps stay in the run folder as data; the run is marked failed.
            raise JevBudgetError(
                f"spent ${spent:.4f} of max_cost_usd ${self.params.max_cost_usd}; stopping"
            )
        # Identical requests (same perceptions, same option order) are asked once, so two
        # animals in one step never race on one cache file or get two different answers.
        bodies = {}
        for q in questions:
            bodies.setdefault(self._key(q), (q, payload(q, self.params)))
        with ThreadPoolExecutor(self.params.max_workers) as pool:
            answers = pool.map(self._decide_one, bodies, bodies.values())
            done = dict(zip(bodies, answers, strict=True))
        cost = sum(c for _, c in done.values())
        hits = sum(d.cached for d, _ in done.values())
        self.usage["decisions"] += len(questions)
        self.usage["requests"] += len(done) - hits
        self.usage["cached"] += hits
        self.usage["cost_usd"] += cost
        logger.info(
            "%s: %d decisions, %d requests, %d cached, cost %.6f",
            self.name,
            len(questions),
            len(done),
            hits,
            cost,
        )
        return [done[self._key(q)][0] for q in questions]

    def _key(self, q: Question) -> str:
        # Insertion-ordered JSON, so a different option order is a different request.
        return hashlib.sha256(json.dumps(payload(q, self.params)).encode()).hexdigest()

    def _decide_one(
        self, key: str, item: tuple[Question, dict[str, Any]]
    ) -> tuple[Decision, float]:
        """One Decision and what its request cost (0 when served from the cache)."""
        q, body = item
        start = time.perf_counter()
        path = self._cache / f"{key}.json"
        resp = self._read_cache(path)
        cached = resp is not None
        if resp is None:
            resp = self._request(body)
        probs = probs_from(resp, q.options, self.params.sum_tolerance)  # before caching
        if not cached:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")  # one writer per key: decide_batch dedupes
            tmp.write_text(json.dumps(resp), encoding="utf-8")
            tmp.replace(path)  # atomic, so a crash never leaves a half-written cache entry
        if "model" not in resp:
            logger.warning("%s: reply has no model snapshot; recording the pin", self.name)
        decision = Decision(
            probs=probs,
            latency_s=time.perf_counter() - start,
            brain=self.name,
            model_version=resp.get("model", self.params.model),
            cached=cached,
        )
        if cached:
            return decision, 0.0
        cost = resp.get("usage", {}).get("cost")
        if cost is None:  # the reply is cached above, so stopping here wastes nothing
            raise JevError("reply has no usage.cost, so max_cost_usd cannot count it; stopping")
        return decision, float(cost)

    @staticmethod
    def _read_cache(path: Path) -> dict[str, Any] | None:
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.warning("unreadable cache entry %s; asking again", path)
            return None

    def _request(self, body: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(self.params.max_retries + 1):
            try:
                return self._post(body)
            except JevHTTPError as e:
                if e.status not in RETRY_STATUS or attempt == self.params.max_retries:
                    raise
                wait = self.params.backoff_s * 2**attempt
                logger.warning("%s: %s; retry %d in %.1f s", self.name, e, attempt + 1, wait)
                time.sleep(wait)
        raise AssertionError("unreachable")
