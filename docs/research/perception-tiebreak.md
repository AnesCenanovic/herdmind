# A hidden direction bias in perception, found through Jev's data

Status: **fixed** (equally near sightings are picked with the run's RNG,
`world/perception.py`). Found 2026-12-13 while checking the first Jev dataset
(`jev-baseline-v1`, patch 1.0.3, seeds 0 and 1).

## What we saw

In Jev's sheep decisions, the teacher's top choice was "move north" in 48 % of
rows, about twice any other direction (west 23 %, east 16 %, south 13 %). Wolves
showed a weaker version: north 35 %, the other directions about 20 % each.
Option order is shuffled before every query, and Jev's position bias is near zero
(first-option excess +0.001 sheep, +0.018 wolf), so the skew was not about where
"north" stood in the list.

## Cause: the scan order, not the model

A sheep's perception reports only the nearest grass, as one direction. The grass
scan ran from the northernmost row of the view, and it replaced its pick only for
strictly nearer grass. Among equally near grass cells, the first one found won, in
a fixed order: north, west, east, south.

The data follows that order almost exactly. Over all 23,474 sheep rows:

| direction | grass reported there | Jev top choice, seed 0 | Jev top choice, seed 1 |
|---|---|---|---|
| north | 48.0 % | 46.6 % | 47.9 % |
| west | 22.7 % | 22.8 % | 23.1 % |
| east | 16.5 % | 17.0 % | 16.2 % |
| south | 12.8 % | 13.2 % | 12.6 % |

- **Not a seed artifact.** Both runs show the same order, because the scan order
  is fixed in code.
- **Not a Jev bias.** With no grass on its own cell and grass 1 cell away, Jev's
  top choice is toward the reported grass in 97.6 % of rows (14,412 rows). Its mean
  probability toward reported grass is about the same for every direction: north
  0.70, west 0.73, east 0.68, south 0.65.
- **Jev's choice is sensible for the sheep.** Among equally near grass, north is as
  good as any; Jev did what the perception told it. The harm is collective: every
  sheep broke ties the same way, so the herd drifted north. That drift came from
  our encoder, which is what "describe perceptions, not advice" is meant to prevent.

The wolves' north lean is probably a knock-on effect: their own sightings had no
directional tie order (animals are scanned in creation order), but the sheep they
chase were reported north 35 % of the time. Not proven. The fix applies to every kind,
so tied animal sightings are now picked at random too.

A separate, smaller rule remains on purpose: `direction()` reports a diagonal
sighting as north or south ("ties go vertical"). It favours the vertical axis
over the horizontal, but treats north and south alike.

## Fix

Equally near things of one kind are now a tie, and the run's seeded RNG picks one
with equal chance (reservoir sampling over the scan). The perception text format
is unchanged.

Reported grass directions over 100 steps of `baseline` (rules brains, seed 0):

| | north | west | east | south |
|---|---|---|---|---|
| before | 53.5 % | 24.1 % | 13.5 % | 8.9 % |
| after | 27.0 % | 22.5 % | 23.2 % | 27.3 % |

The remaining vertical lean (27 % against 23 %) is most likely the diagonal rule above;
not measured separately.

## Consequences

- Worlds play out differently: the RNG draws more often, and herds should no longer drift
  north. The golden test (`tests/world/test_laws.py`) was re-pinned for that.
- The `jev-baseline-v1` dataset was collected with the biased perceptions (and
  before the neighbour and ready-mate lines). The islands dataset, `jev-islands-v1`, comes
  from fresh Jev runs under the fixed code.
- A distilled student copies whatever its teacher was shown. Checking the
  teacher's data for skews is part of building a dataset, not only checking the
  student.
