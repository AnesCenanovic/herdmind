"""Turn the student (base weights plus a trained LoRA adapter) into one GGUF file.

The ``decider`` brain's ``llama_cpp`` backend reads a GGUF file, which runs about nine times
faster than eager PyTorch on Windows (docs/research/decider-llama-cpp.md). llama.cpp cannot
load our adapter file, so the adapter is merged into a copy of the pinned weights, laid
out exactly like the Hub snapshot, and that copy goes through llama.cpp's own converter,
as Mapika made the official GGUF (``--no-mtp``: the config names an MTP layer that has no
weights).

``torch``, ``safetensors`` and ``huggingface_hub`` come with the ``train`` extra and are
imported inside functions, like ``distill/student.py``.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from herdmind.distill.student import LoraParams

if TYPE_CHECKING:
    import torch

logger = logging.getLogger(__name__)

WEIGHTS_FILE = "model.safetensors"
CONVERTER = "convert_hf_to_gguf.py"
_A, _B = ".lora_A.default.weight", ".lora_B.default.weight"


def merge_adapter(
    weights: Mapping[str, torch.Tensor], adapter: Mapping[str, torch.Tensor], lora: LoraParams
) -> dict[str, torch.Tensor]:
    """Weights with every LoRA update added in: ``W + (B @ A) * alpha / rank``.

    Adapter names are the trained model's (``lm.model.layers.3.mlp.up_proj.lora_A...``);
    weight names are the file's (``model.language_model.layers.3.mlp.up_proj.weight``).
    They are matched on the part from ``layers.`` on, which must be unique.

    Args:
        weights: The pinned weight file's tensors, by name.
        adapter: The ``{parameter name: tensor}`` dict the training notebook saves.
        lora: The adapter's shape as trained (alpha and rank give the scale).

    Returns:
        A new dict: merged tensors in float32, the rest unchanged.

    Raises:
        ValueError: If an adapter entry has no A/B partner, or names no single weight.
    """

    by_suffix: dict[str, list[str]] = {}
    for name in weights:
        if ".layers." in name:
            by_suffix.setdefault("layers." + name.split(".layers.", 1)[1], []).append(name)
    modules = {n.removesuffix(_A) for n in adapter if n.endswith(_A)}
    if {n.removesuffix(_B) for n in adapter if n.endswith(_B)} != modules or len(
        adapter
    ) != 2 * len(modules):
        raise ValueError("every adapter module needs exactly one lora_A and one lora_B")
    scale = lora.alpha / lora.rank
    merged = dict(weights)
    for module in sorted(modules):
        suffix = "layers." + module.split(".layers.", 1)[-1] + ".weight"
        target = by_suffix.get(suffix, [])
        if len(target) != 1:
            raise ValueError(f"{module} matches {len(target)} weights, need exactly one")
        w = weights[target[0]]
        delta = adapter[module + _B].float() @ adapter[module + _A].float() * scale
        if delta.shape != w.shape:
            raise ValueError(f"{module}: update {tuple(delta.shape)} vs weight {tuple(w.shape)}")
        # float32: a LoRA update is near bf16's resolution, so only the converter rounds it.
        merged[target[0]] = w.float() + delta
    logger.info("merged %d LoRA updates (scale %.3g)", len(modules), scale)
    return merged


def export_gguf(
    model: str,
    revision: str,
    adapter_file: Path | None,
    lora: LoraParams,
    llama_cpp: Path,
    out_file: Path,
    outtype: str,
) -> Path:
    """Write the student, with ``adapter_file`` merged in (or the base if None), as GGUF.

    Args:
        model: Hub repo id of the base weights.
        revision: Hub commit of the base weights (the one the adapter was trained on).
        adapter_file: Adapter saved by the training notebook, or None for the base model.
        lora: The adapter's shape as trained.
        llama_cpp: A llama.cpp source checkout (its ``convert_hf_to_gguf.py`` and ``gguf-py``).
        out_file: Where to write the GGUF file.
        outtype: The converter's ``--outtype``, e.g. ``q8_0``.

    Returns:
        ``out_file``.

    Raises:
        FileNotFoundError: If the converter or the adapter file is missing.
        subprocess.CalledProcessError: If the converter fails.
    """
    import torch
    from huggingface_hub import snapshot_download
    from safetensors.torch import load_file, save_file

    converter = Path(llama_cpp) / CONVERTER
    if not converter.is_file():
        raise FileNotFoundError(f"no {CONVERTER} in {llama_cpp}: pass a llama.cpp checkout")
    snapshot = Path(snapshot_download(model, revision=revision))
    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for f in snapshot.iterdir():  # config, tokenizer, templates: everything but weights
            if f.is_file() and f.name != WEIGHTS_FILE:
                shutil.copy(f, work / f.name)
        weights = load_file(snapshot / WEIGHTS_FILE)
        if adapter_file is not None:
            adapter = torch.load(adapter_file, map_location="cpu", weights_only=True)
            weights = merge_adapter(weights, adapter, lora)
        save_file(weights, work / WEIGHTS_FILE, metadata={"format": "pt"})
        del weights
        cmd = [sys.executable, str(converter), str(work), "--no-mtp"]
        cmd += ["--outtype", outtype, "--outfile", str(out_file)]
        logger.info("converting: %s", " ".join(cmd))
        subprocess.run(cmd, check=True)
    return out_file
