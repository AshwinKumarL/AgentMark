# Stage 1 report

## Implemented
- Deterministic engine state for map, zones, spawns, veins, movement, attacks, death/respawn, mining/regrowth, deposits/pickups, healing, score, snapshots, visibility, and text rendering.
- Corrected home-zone attack immunity and historical frame score snapshots.

## Tests executed
- `python -m pytest tests/test_engine.py -q`: 15 passed.
- `python -m ruff check src tests`: passed.
- Determinism test runs full match duration and compares all frames between same-seed games.
- Collision test contests the same tile over 1,000 seeds and checks the 45–55% band.

## Criteria status
- [x] Determinism on same config/seed/actions.
- [ ] Mirrored teams' full action trajectories and scores not yet tested.
- [x] Closed-zone entry refused; open schedule boundaries checked.
- [x] Coal mining completes after its configured mining seconds; capacity is respected.
- [x] Coal regrowth duration checked; other resource regrow durations need equivalent tests.
- [x] Death drops inventory and respawn timer is checked.
- [x] Home-zone healing and attack immunity checked.
- [x] 1,000-seed contested tile fairness is within the guide band.
- [x] Net score hand calculation checked at P=30, including negative net.
- [x] Idle baseline remains 0–0 and full-length run produces duration+1 frames.
- [ ] Full frame reconstruction/event consistency and coverage threshold not verified.
- [ ] Independent paper-predicted scenario not documented beyond the score formula check.

## Status
Not complete yet; no `stage-1` tag or push.
