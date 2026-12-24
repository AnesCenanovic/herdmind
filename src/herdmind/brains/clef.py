"""Fallback teacher, registered as ``clef``: Cloudflare's Clef on the Decisions API.

Future work: it has only been tested with a fake backend. It has never been called live
and no result uses it. It has no offline mode, so a rerun would call the paid API.

Clef answers the same request as Jev on the same endpoint family, so it reuses Jev's
client (``brains/jev.py``, still the only module that touches the network) and differs
only in its profile. It is a brain of its own, not a Jev profile, because the brain name
is what logs and datasets filter a teacher by: ``teacher: jev`` must never pick up Clef.

There is no automatic switch from Jev to Clef. A run that changed teacher halfway would
mix two distributions, so the fallback is chosen in config before the run starts.
"""

from __future__ import annotations

from herdmind.brains.jev import JevBrain


class ClefBrain(JevBrain):
    """Jev's client asking Clef; its params are a ``JevParams`` profile."""

    name: str = "clef"
