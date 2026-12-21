"""brain_profiles lists every brain with its profile numbers, as the app's builder shows them."""

from __future__ import annotations

from herdmind.brains.registry import brain_profiles


def test_brain_profiles() -> None:
    profiles = brain_profiles()
    assert profiles["random"] == {"default": {}}
    assert {"rules", "jev", "decider"} <= profiles.keys()
    assert "max_cost_usd" in profiles["jev"]["default"]
