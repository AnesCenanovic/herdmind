"""Write a decider profile's GGUF file: ``python scripts/export_gguf.py <profile> --llama-cpp DIR``.

The profile (``configs/brains/decider/<profile>.yaml``, backend ``llama_cpp``) names the
base weights, the adapter to merge (``adapter``, "" for the base) and the output (``gguf``).
DIR is a llama.cpp source checkout, e.g.
``git clone --depth 1 --branch b13432 https://github.com/ggml-org/llama.cpp``.
"""

from __future__ import annotations

import argparse
import logging

from herdmind.brains.decider import DeciderParams
from herdmind.brains.registry import PROFILES_DIR
from herdmind.common.config import REPO_ROOT, load_config
from herdmind.distill.export import export_gguf


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("profile", help="a decider profile with backend llama_cpp")
    p.add_argument("--llama-cpp", required=True, help="llama.cpp source checkout")
    p.add_argument("--outtype", default="q8_0", help="converter --outtype (q8_0: Mapika's pick)")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    cfg = load_config(PROFILES_DIR / "decider" / f"{args.profile}.yaml", DeciderParams)
    if cfg.backend != "llama_cpp":
        p.error(f"profile {args.profile!r} runs on {cfg.backend!r}; it names no GGUF file")
    adapter = REPO_ROOT / cfg.adapter if cfg.adapter else None
    out = export_gguf(
        cfg.model,
        cfg.revision,
        adapter,
        cfg.lora,
        args.llama_cpp,
        REPO_ROOT / cfg.gguf,
        args.outtype,
    )
    logging.getLogger(__name__).info("wrote %s", out)


if __name__ == "__main__":
    main()
