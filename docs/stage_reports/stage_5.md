# Stage 5 report

## Implemented
- Calibration matrix config and orchestration over safe-only, zone-greedy, and scripted matches.
- Reports are derived from run summaries; the script does not tune any parameters.
- Summary zone-share now counts only side A's agent-seconds while the zone is open.

## Test run
- Calibration smoke: 2 seeds per policy and penalty plus 2 scripted matches (18 total including run cells).
- Corrected smoke output: safe-only gross mean 701, zone-greedy gross mean 102.5 at P=0; zone-greedy mean deaths 13; at P=90 mean net -1067.5 vs safe-only 701.
- Full suite: 28 passed before the latest Stage 5 wiring; rerun below.

## Criteria
- [ ] Gross ratio criterion fails on the smoke data.
- [x] At P=90 greedy net is below safe-only on the smoke data.
- [ ] Death range fails on the smoke data.
- [ ] Win-rate, sides-swapped fairness, premium vein availability, points-per-second loops, and two-match viewer inspection have not been measured.
- [x] Calibration used local scripted policies only; no external calls.
- [x] Base config was not changed by calibration.

## Status
Stage 5 is not complete. This smoke sample is diagnostic and is not the prescribed 50-seed calibration. No parameters were changed. No Stage 5 tag or push.
