"""Check Jev access through the real brain: ``uv run python scripts/jev_smoke.py``.

Asks ``brains/jev.py`` (the only network code) one micro-world sheep question built by
the question engine, so it sends exactly what a run sends. Needs ``OPENROUTER_API_KEY``
in the environment or ``.env``. A second call is answered from the disk cache.
``--brain clef`` would check the fallback teacher the same way; it is future work and has
never been called.
"""

from __future__ import annotations

import argparse
import logging

from herdmind.brains.registry import make_brain
from herdmind.common.config import CONFIGS_DIR, load_config
from herdmind.common.seeding import make_rng
from herdmind.encoding.actions import actions_for
from herdmind.encoding.engine import encode
from herdmind.encoding.state import Perception, Sighting
from herdmind.world.describe import briefing
from herdmind.world.spec import WorldSpec


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--brain", choices=("jev", "clef"), default="jev")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    spec = load_config(CONFIGS_DIR / "micro.yaml", WorldSpec)
    # Shaped like world/perception.perceive output; options as world/model.py offers them.
    seen = Perception(
        species="sheep",
        energy=10,
        grass_here=0,
        sightings=(Sighting("wolf", 2, "north"),),
        in_sight=(("sheep", 0), ("wolf", 1)),
        grass_max=spec.grid.max_bites,
    )
    sheep = spec.species.sheep
    options = actions_for("sheep", sheep.speed, eat_option=not spec.laws.eat_on_arrival)
    q = encode(0, seen, options, briefing(spec, "sheep"), make_rng(0))
    d = make_brain(args.brain).decide_batch([q])[0]
    log = logging.getLogger(__name__)
    for option, p in sorted(zip(q.options, d.probs, strict=True), key=lambda x: -x[1]):
        log.info("%5.2f  %s", p, option)
    log.info("snapshot %s, %.2f s, cached=%s", d.model_version, d.latency_s, d.cached)


if __name__ == "__main__":
    main()
