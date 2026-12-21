"""Open the herdmind app: ``uv run python scripts/app.py``.

One local page for the run library, run and batch pages, the world builder and live
runs; see ``herdmind.app.server``. It reads ``runs/`` and ``configs/``; it writes only
variants you save (``configs/local/variants/``) and batches you start (``demo-<slug>``).
"""

from __future__ import annotations

import argparse
import logging
import webbrowser
from pathlib import Path

from herdmind.app.server import App, serve


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs-dir", default="runs", help="parent of the batch folders")
    p.add_argument("--port", type=int, default=8766)
    p.add_argument("--no-open", action="store_true", help="do not open a browser tab")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("MESA").setLevel(logging.WARNING)
    server = serve(App(Path(args.runs_dir)), args.port)
    url = f"http://{server.server_address[0]}:{server.server_address[1]}/"
    logging.getLogger(__name__).info("herdmind app at %s (Ctrl-C to stop)", url)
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
