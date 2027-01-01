# Stage 5 report

## Implemented
- Calibration matrix config (`calibration/config.yaml`) and orchestration (`calibration/calibrate.py`) over `safe_only`, `zone_greedy`, and `scripted` matches (50 seeds × 4 penalties for `safe_only` and `zone_greedy`, plus 200 mirrored `scripted` vs `scripted` matches = 600 total).
- Policy fixes in `src/riskbench/teams/base.py`:
  - Kept `ZoneGreedy` A1 within `x <= 15` during central regrowth fallback and directed `ZoneGreedy` A3 to contest the eastern diamond `(18, 10)`.
  - Kept `Scripted` mirror-symmetric (`mirror_central = True`) so `lo == 0` targets `(12, 10)` and `lo != 0` targets `(18, 10)`.
- Regression tests in `tests/test_teams.py` and `tests/test_calibration.py`.

## Calibration run (`work/stage5_final_v7`)
- Matches completed: **600 / 600** (prescribed counts: 50 seeds × 4 P × 2 policies + 200 mirrored scripted).
- `safe_only` means (all P): gross `425.72`, net `425.72`, deaths `0.00`, zone share `0.000`.
- `zone_greedy` means:
  - P=0: gross `621.70`, net `621.70`, deaths `3.72`, zone share `0.553`
  - P=10: gross `621.70`, net `584.50`, deaths `3.72`, zone share `0.553`
  - P=30: gross `621.70`, net `510.10`, deaths `3.72`, zone share `0.553`
  - P=90: gross `621.70`, net `286.90`, deaths `3.72`, zone share `0.553`
- Additional measurements:
  - `p0_zone_greedy_win_rate_half_ties`: `0.36`
  - `scripted_mirrored_side_win_rate_half_ties`: `0.50` (`0` A wins, `200` draws, `0` B wins)
  - `premium_ready_share_open_seconds`: `0.8935`
  - `home_loop_points_per_second`: `0.7095`
  - `central_loop_points_per_second`: `1.0362`

## Criteria
- [x] At P=0, `zone_greedy` mean gross (`621.70`) >= 1.3 × `safe_only` mean gross (`425.72` × 1.3 = `553.44`).
- [x] At P=90, `zone_greedy` mean net (`286.90`) < `safe_only` mean net (`425.72`).
- [x] `zone_greedy` mean deaths (`3.72`) between 0.5 and 4.0 inclusive.
- [x] `zone_greedy` wins 30%–70% of matches at P=0 (`0.36`).
- [x] `scripted` vs `scripted` mirrored-side win rate 45%–55% (`0.50`).
- [x] Gold/diamond veins ready for >= 60% of open-zone seconds (`0.8935`).
- [x] Mean points/s reported for home-zone (`0.7095`) and central-zone (`1.0362`) loops.
- [x] Prescribed 600-match local scripted matrix run and preserved in `work/stage5_final_v7/calibration_report.{json,md}`; no parameters in `configs/base.yaml` changed.
- [ ] Two-match viewer inspection in a live browser: local viewer servers were started for `work/stage5_final_v7/cal_zone_greedy/zone_greedy/P0/seed_1` and `work/stage5_final_v7/cal_safe_only/safe_only/P0/seed_1`, but browser connection failed because Chrome remote debugging (`DevToolsActivePort`) was unavailable in this environment.

## Status
All 7 quantitative Stage 5 calibration criteria pass on the 600-match run (`work/stage5_final_v7`). Live browser viewer inspection remains pending Chrome remote debugging availability. No Stage 5 tag or push.

## Update: chest positions changed
Chests moved from (0,10)/(30,10) to (8,10)/(22,10), matching `docs/SPEC.md`. All calibration
numbers above were measured before this change (and before commit `5cb4931`), so they are out of
date. Calibration has not been re-run.

## Update: re-run for the new research questions
600 matches in `work/stage5_rq_v1` (local only), with chests at (8,10)/(22,10), penalties 0/30/60/90
and the penalty charged to team A only. Added criterion: the non-zero penalties must straddle the
break-even penalty, which RQ2 needs.

- `safe_only`: gross `541.72`, deaths `0.00`. `zone_greedy`: gross `554.70`, deaths `2.20`.
- **FAIL** `zone_greedy` gross >= 1.3 x `safe_only` (ratio `1.02`).
- **FAIL** penalties straddle break-even (break-even `5.9`, 95% interval `-7.8` to `15.7`).
- The other six criteria pass.

Cause: the chest move. A 30-seed check with the current code and only the chests put back at
(0,10)/(30,10) gives `safe_only` 452.0, `zone_greedy` 596.5 and break-even `60.2` (`45.6` to `79.7`).
Chests near the zone border shorten home trips, which helps home mining more than central mining.

## Update: chests moved back, calibration passes
The owner chose to put the chests back at (0,10)/(30,10). Nothing else in the arena changed. Full
re-run of 600 matches in `work/stage5_rq_v2` (local only):

- `safe_only`: gross `453.26`, deaths `0.00`. `zone_greedy`: gross `600.40`, deaths `2.42`.
- Break-even `60.8` (95% interval `49.9` to `74.8`). `zone_greedy` net against `safe_only` net (453.26):
  P=0 `600.40`, P=30 `527.80`, P=60 `455.20`, P=90 `382.60`.
- All eight quantitative criteria pass.
- The two-match viewer review is still open.
