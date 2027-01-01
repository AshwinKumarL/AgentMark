# Stage 7 report

## Implemented
- Pilot matrix configuration (`experiment/pilot.yaml`): 4 providers (`openai`, `google`, `anthropic`, `xai`) × 4 penalties (`0, 10, 30, 90`) × 3 seeds (`1, 2, 3`) = 48 matches.
- Pilot runner and summary/projection script (`experiment/pilot_report.py`):
  - Enforces `riskbench.llm.smoke_test.readiness` before any live run and blocks execution when exact model IDs or API keys are missing.
  - Supports `--mock` dry runs using `MockBackend` with a mock-only token/call cap override so offline dry runs do not trip `configs/models.yaml`'s `100000` token cap.
  - Computes per-provider and per-(provider, penalty) metrics plus main-experiment call, token, and API wall-time projections (`pilot_report.json` and `pilot_report.md`).
- Batch provider wiring fix in `src/riskbench/runner/match.py` (`run_batch` now maps `provider_by_model` for both `llm` and `llm_mock`).
- Unit/integration tests in `tests/test_pilot.py`.

## Mock Pilot Dry Run (`work/stage7_mock_pilot`)
- Matches completed: **48 / 48** (`12` per provider; `3` per `(model, P)` cell).
- Total mock calls: `17,280` (`4,320` per provider; `0.0` invalid rate).
- Total mock tokens: `6,017,184` (`1,504,296` per provider; ~`125,358` tokens/match).
- Main-experiment projection (`main_seeds_per_cell: 15`, `240` matches): `86,400` calls, `30,085,920` total tokens.
- Operational finding: `configs/models.yaml` currently sets `max_total_tokens: 100000` and `max_calls: 10000`, which will stop a live batch during the first match; update these caps alongside spending authorization before any live pilot.

## Criteria
- [x] Pilot matrix (`experiment/pilot.yaml`) and summary/projection tooling (`experiment/pilot_report.py`) implemented and tested.
- [x] 48-match mock pilot dry run completed (`48/48` matches) and summarized in `work/stage7_mock_pilot_report/pilot_report.{json,md}`.
- [ ] Live 48-match pilot execution, real provider latency/invalid-rate/cost measurements, and model-behavior inspection remain blocked by missing exact model IDs in `configs/models.yaml`, missing API keys in `.env`/environment, and no spending authorization.

## Status
Stage 7 offline tooling and mock dry-run verification are complete. Live pilot execution remains blocked until exact model IDs, API keys, and spending authorization are provided. No Stage 7 tag or push.

## Update: one-model pilot
- `experiment/pilot.yaml` is now one model x 6 conditions (P = 0/30/60/90 with messages on, P = 0/90 with
  messages off) x 3 seeds = 18 matches. The main run would be 90 matches at 15 seeds.
- `provider_by_model` points to Groq as a stand-in. A live pilot is blocked until the study model is set
  and `live_enabled` is true.
- Matches now run seed by seed with conditions in random order.
- An 18-match mock pilot completed and projects at least 32,400 calls for the main run. Mock agents only
  wait, so it says nothing about behaviour. The 48-match results above are for the old design.
