"""Watch a world live in the browser: ``uv run python scripts/live_view.py configs/micro.yaml``.

Hover an animal to see its brain's probabilities for its next move. The settings panel
restarts the world with other numbers (how many wolves, ...), in memory only. ``--brains`` and
``--steps`` work as in ``run_world.py``. Runs on the current patch and writes no run
folder: it is a demo, not a result (see ``herdmind.demo.live``).
"""

from __future__ import annotations

import argparse
import logging
import webbrowser
from dataclasses import replace

from herdmind.brains.registry import make_brains
from herdmind.common.config import load_config
from herdmind.demo.live import LiveWorld, load_controls, serve
from herdmind.world.spec import WorldSpec, with_brains


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("world")
    p.add_argument("--brains", nargs="+", default=[], metavar="SPECIES=BRAIN[:PROFILE]")
    p.add_argument("--steps", type=int)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-open", action="store_true", help="do not open a browser tab")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    spec = with_brains(load_config(args.world, WorldSpec), args.brains)
    spec = replace(spec, steps=spec.steps if args.steps is None else args.steps)
    live = LiveWorld(spec, make_brains(spec.brain_choices()), load_controls())
    server = serve(live, args.port)
    url = f"http://{server.server_address[0]}:{server.server_address[1]}/"
    logging.getLogger(__name__).info("live view at %s (Ctrl-C to stop)", url)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
