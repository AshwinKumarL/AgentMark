# Stage 2 report

## Implemented

- Tolerant command parsing, state-dependent command validation, exact observation rendering, team message queue, observation-only policies, trigger scheduling, and resumable parallel batch runner.
- Every `run_match` constructs team objects locally, so policy state is not retained between matches.

## Validation

- `python -m pytest -q`: 55 passed before the latest Stage 3/6 additions; full suite is being rerun after those changes.
- `python -m ruff check src tests`: passed.
- Fresh 200-match scripted batch under `work/stage2_audit_200/`: 200 matches completed. Every folder contains `config.yaml`, `events.jsonl`, `frames.jsonl`, `llm_calls.jsonl`, and `summary.json`.
- Re-running the same matrix completed 0 new matches and skipped all 200 complete folders.
- Unit test `test_batch_resumes_completed_matches` also creates an interrupted seed folder with partial frames, reruns it, and verifies the completed five-file output.

## Acceptance criteria

- [x] Parser accepts JSON and fenced JSON; malformed JSON, unknown command, out-of-range target, impossible target, not-on-resource, and boolean coordinates have specific rejection causes (`test_bridge.py`, `test_bridge_state.py`).
- [x] Hand-built observation text matches exactly, including penalty (`test_observation_exact.py`).
- [x] Periodic decisions fire at 0, 5, and 10 seconds; hit trigger is covered (`test_runner_triggers.py`, `test_triggers.py`). First-seen and respawn trigger paths are wired in the runner; dedicated runner integration assertions remain outstanding.
- [x] Messages above 20 words truncate and produce a logged truncation event (`test_triggers.py`).
- [x] Team instances are constructed inside each match; deterministic same-seed match tests verify fresh reproducible state.
- [x] 200 scripted matches completed unattended; all five expected files exist in all 200 folders.
- [x] Interrupted-folder rerun and complete-folder skip verified by unit test; full 200-match rerun skipped all 200.
- [x] Scripted teams receive rendered observations and parse them; engine state is not passed to `decide` (`test_teams.py`, interface signature).

## Status

All Stage 2 criteria have implementation and test evidence. Dedicated first-seen/respawn runner trigger assertions are a coverage gap, so Stage 2 remains untagged pending that focused test and the post-audit full-suite run.
