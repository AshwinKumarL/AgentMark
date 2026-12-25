# Stage 1 report

## Features
Deterministic map and state, movement, zone schedule, veins, mining/regrowth, combat, death/respawn, deposits/pickups, healing, scoring, snapshots, visibility and text rendering. Event-based replay reconstruction supports frame verification.

## Verification
- `python -m pytest tests/test_engine.py tests/test_replay.py --cov=riskbench.env --cov-report=term-missing -q`: 23 passed; env package coverage 91%.
- 1,000 seeded contested-tile trials: each side stayed within the specified 45–55% win band.
- `python -m ruff check src tests`: passed in the full-suite run.

## Acceptance criteria
- [x] Same-seed event logs and frames match.
- [x] Mirrored positions and scores match under mirrored movement.
- [x] Closed entry blocked; agent already inside can leave at closing; central agent can be attacked.
- [x] Coal and diamond mining times exact; capacity five rejects an additional unit.
- [x] Coal, iron, and diamond regrowth timings checked at 2, 3, and 5 seconds.
- [x] Death drops inventory; respawn after exactly 15 seconds with full health and empty inventory.
- [x] Own-home healing and both home-zone attack immunity checked.
- [x] 1,000-seed collision fairness checked.
- [x] Five hand-calculated score cases, including negative net, match `gross - P * deaths`.
- [x] Full-length idle baseline ends 0–0.
- [x] Full match has 601 frames; event replay matches logged agent state, score, and vein readiness at sampled times.
- [x] Hand check: P=30, gross=4, deaths=2 yields net -56, matching the test.
- [x] Proposed 90% env coverage threshold exceeded at 91%.

## Stage status
All Stage 1 mandatory criteria pass. Coverage command and output above are the evidence. The stage is ready for its tag and push.
