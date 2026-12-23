"""brain_profiles lists every brain with its profile numbers, as the app's builder shows them."""

from __future__ import annotations

from herdmind.brains.registry import brain_profiles


def test_brain_profiles() -> None:
    profiles = brain_profiles()
    assert profiles["random"] == {"default": {}}
    assert {"rules", "jev", "decider"} <= profiles.keys()
    assert "max_cost_usd" in profiles["jev"]["default"]


def test_offline_brains_cost_nothing_or_are_refused() -> None:
    """Rules and random are free anyway; Jev gets a cache-only backend; Decider is refused."""
    import pytest

    from herdmind.brains.jev import JevOfflineError
    from herdmind.brains.registry import make_brain

    assert make_brain("rules", offline=True).name == "rules"
    assert make_brain("random", offline=True).name == "random"
    import numpy as np

    from herdmind.brains.registry import OfflineRefusedError
    from herdmind.encoding.actions import actions_for
    from herdmind.encoding.engine import encode
    from herdmind.encoding.state import Perception

    # A briefing no run ever sent, so the question cannot be in the cache.
    rng = np.random.default_rng(0)
    q = encode(1, Perception("sheep", 5, True, ()), actions_for("sheep", 1), "never asked", rng)
    with pytest.raises(JevOfflineError):
        make_brain("jev", offline=True).decide_batch([q])
    with pytest.raises(OfflineRefusedError):
        make_brain("decider", offline=True)
