"""Check Jev access through the real brain: ``uv run python scripts/jev_smoke.py``.

Asks ``brains/jev.py`` (the only network code) one micro-world sheep question built by
the question engine, so it sends exactly what a run sends. Needs ``OPENROUTER_API_KEY``
in the environment or ``.env``. A second call is answered from the disk cache.
"""

from __future__ import annotations

import logging
from pathlib import Path

from herdmind.brains.registry import make_brain
from herdmind.common.config import load_config
from herdmind.common.seeding import make_rng
from herdmind.encoding.actions import actions_for
from herdmind.encoding.engine import encode
from herdmind.encoding.state import Perception, Sighting
from herdmind.world.describe import briefing
from herdmind.world.spec import WorldSpec


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    spec = load_config(Path(__file__).parents[1] / "configs" / "micro.yaml", WorldSpec)
    seen = Perception("sheep", 10, False, (Sighting("wolf", 2, "north"),))
    q = encode(0, seen, actions_for("sheep", 1), briefing(spec, "sheep"), make_rng(0))
    d = make_brain("jev").decide_batch([q])[0]
    log = logging.getLogger(__name__)
    for option, p in sorted(zip(q.options, d.probs, strict=True), key=lambda x: -x[1]):
        log.info("%5.2f  %s", p, option)
    log.info("snapshot %s, %.2f s, cached=%s", d.model_version, d.latency_s, d.cached)


if __name__ == "__main__":
    main()
