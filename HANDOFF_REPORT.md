# AgentMark Development Handoff

> **Later changes (this report below is an older snapshot):** chests were moved to (8,10)/(22,10), then back (see below);
> a Groq test provider and `live_run --provider/--duration` were added; 94 tests pass. Stage 5
> must be re-calibrated, and no live LLM match has completed yet. See `docs/stage_reports/`.
> The owner intends to redo the run plan: one real match first, then scale up.
>
> **Since then:** one 100 s live Groq match completed. The study is now one LLM with new research
> questions (`docs/research.md`): penalties 0/30/60/90 paid by team A only, plus a messages-off
> arm. Chests are back at (0,10)/(30,10), and all calibration criteria pass again; see
> `docs/stage_reports/stage_5.md`. Sections below still describe the old four-model design.

- **Project:** AgentMark RiskBench
- **Report generated:** 2026-12-25 21:06 (+05:30)
- **Repository:** `C:\Users\Ashwin Kumar L\Desktop\Clg Projects\AgentMark`
- **Current branch:** `main`
- **Latest commit:** `274c319bfe463e35a49a8e267e63e5ae5905bd1c` (`Checkpoint: stages 1-6 implementation progress`)
- **Overall status:** Stages 0–4 have implementation and substantial test evidence; Stage 3 still lacks required browser verification. Stage 5 calibration runs but fails one mandatory criterion. Stage 6 has mock-tested provider integrations and safety plumbing, but live smoke is blocked by missing model IDs and credentials. Stages 7–9 are not started. No end-to-end research experiment has run.

## 1. Repository and Git State

At inspection time, `main` matched `origin/main` at `274c319` and the tracked working tree was clean. There were no unpushed commits. The most recent commits are:

| Commit | Change |
|---|---|
| `274c319` | Checkpoint: stages 1–6 implementation progress |
| `85f0203` | Add local replay server smoke coverage |
| `f5c7ff6` | Add mock LLM backend and prompt renderer |
| `7adb883` | Add calibration tooling and policy implementations |
| `f5121db` | Expand engine and batch validation |
| `5cc615b` | Fix engine regrowth and validate combat timing |
| `9c602ee` | Add analysis pipeline foundation |
| `e364a97` | Add offline replay viewer foundation |
| `063046b` | Add bridge and runner foundations |
| `4250d5e` | Implement deterministic game engine foundation |
| `9106bc5` | Complete Stage 0 project setup (`stage-0` tag) |

Only the `stage-0` tag exists. There are no `stage-1` through `stage-9` tags and no `params-frozen`, `analysis-plan-frozen`, or `main-run` tags. Do not infer a stage is accepted from its commit message or report prose.

Local untracked items at inspection:

- `.coverage` — local coverage database.
- `work/` — large scratch/output tree containing Stage 2 match runs, Stage 5 calibration output, diagnostics and temporary artifacts. Preserve it until its contents have been reviewed; it is not committed.

This report itself is intended to be the only new repository file from this handoff task. Do not commit or push it unless the owner asks.

## 2. Instructions and Source of Truth

Read first:

1. `docs/SPEC.md` — canonical game and experiment specification.
2. `prompts/template.txt` — canonical agent prompt.
3. `docs/stage_reports/stage_0.md` through `stage_6.md` — useful history, but reports for Stages 2, 5 and 6 are stale relative to code/tests/artifacts. Stage 3 correctly records outstanding browser checks.
4. `BUILD_GUIDE.md` — the full stage prompts and acceptance criteria. It is **not tracked or present in the repository**; the copy inspected for this handoff is `C:\Users\Ashwin Kumar L\Downloads\BUILD_GUIDE.md`. This report includes the exact immediate Stage 5 acceptance criteria below so continuation does not depend on that file.

No `AGENTS.md`, `CONTRIBUTING.md`, or repository-local `BUILD_GUIDE.md` was found. `docs/SPEC.md` is the tracked source of truth for game rules. It requires deterministic seeded gameplay, no LLM import/calls in the engine, no viewer import from engine/runner, no state carrying across matches, game numbers sourced from config, and no secrets in code/logs/snapshots/git.

The owner’s later direction in the development conversation superseded the Build Guide’s human approval gates: proceed autonomously through the stages without pausing for G1–G4. This is not recorded in Git. The owner also required no real API calls unless valid credentials and a configured spending limit are available. Current checkout lacks provider credentials and exact model IDs, so continue with mocks and do not execute paid calls.

## 3. Current Validation (run against this checkout)

- `python -m pytest -q` — **82 passed, 15 warnings in 40.96s**. Warnings are Matplotlib/PyParsing deprecations, including `boxplot(labels=...)` renamed to `tick_labels` in Matplotlib 3.9.
- `python -m ruff check src tests` — **All checks passed**.
- `python -m riskbench.llm.smoke_test` with `PYTHONPATH=src` — dry run completed, made no provider calls, and reported all four model IDs and API keys unavailable.
- Saved `work/stage2_final_200/` inventory — 200 `summary.json` files; every one of the 200 run folders also had `config.yaml`, `events.jsonl`, `frames.jsonl`, and `llm_calls.jsonl` (0 incomplete folders).
- Saved `work/stage5_final_v6/calibration_report.json` and `.md` — 600-match prescribed calibration matrix; six out of seven code-checked criteria pass. Greedy P=0 win rate fails at 0.22 vs required 0.30–0.70.
- Saved `results/stage4_v6/analysis_report.json` — all 12 recorded Stage 4 acceptance booleans are true. Stage 4 report lists 720 synthetic matches and generated figures.

These are separate evidence types: tests/lint and smoke check were run during this handoff; 200-match and calibration/analysis outputs are existing local artifacts, not rerun in this inspection. The current stage reports contain older test counts and do not all describe the current source accurately.

## 4. Project Structure and Responsibilities

| Path | Responsibility |
|---|---|
| `src/riskbench/env/game.py` | Deterministic 3v3 tick engine and state (`ResourceRule`, `Agent`, `Vein`, `GameConfig`, `Game`), combat, movement, mining, regrowth, scoring, snapshots and per-step events. `Game.step()` clears per-tick events before resolving a new tick. |
| `src/riskbench/env/replay.py` | Reconstructs agent state at a target time from initial frame plus events for replay verification. |
| `src/riskbench/bridge/commands.py` | Parses JSON replies and validates command structure/state-dependent targets. |
| `src/riskbench/bridge/observe.py` | Builds agent-visible observations and parses observation replies. |
| `src/riskbench/bridge/triggers.py` | Message queue, periodic decision schedule, hit/respawn/first-seen triggers. |
| `src/riskbench/teams/base.py` | Observation-only baseline policies: `DoNothing`, `Scripted`, `SafeOnly`, `ZoneGreedy`, and `ReactiveFixture`. |
| `src/riskbench/runner/setup.py` | Config validation and match directory/config metadata setup; writes resolved config and initializes outputs. |
| `src/riskbench/runner/match.py` | Main match loop, policy construction, per-tick decisions, event/frame/call logging, summary written last via temp rename, parallel resumable `run_batch`, cross-worker LLM budget state on LLM batches. |
| `src/riskbench/runner/cli.py` | One configured baseline match entry point. |
| `src/riskbench/llm/backends/base.py`, `mock.py`, `providers.py` | Shared backend contract, failure-scenario mock, and OpenAI/Google/Anthropic/xAI SDK adapters. |
| `src/riskbench/llm/prompt.py`, `team.py`, `factory.py` | Canonical prompt rendering, reply handling/logging/retries/concurrency/spending guard, provider config and construction. |
| `src/riskbench/llm/smoke_test.py` | Dry-run readiness by default; optional `--execute-live` one-match-per-provider tool. Do not pass `--execute-live` without credentials, model IDs and spending authorization. |
| `src/riskbench/analysis/metrics.py`, `build_table.py` | Recompute metrics from logs and flatten runs into a match table. |
| `src/riskbench/analysis/tests.py` | Permutation trend/interaction tests, Mann–Whitney, Holm, bootstrap intervals and Cliff’s delta/RSI helpers. |
| `src/riskbench/analysis/synthetic.py`, `plots.py` | Generate fixture matrices, evaluate planted effects and write figures. |
| `calibration/calibrate.py` | Run and report safe-only, zone-greedy and scripted-vs-scripted calibration; it measures, not auto-tunes. |
| `viewer/` and `src/riskbench/viewer/serve.py` | Offline HTML/canvas replay UI and local run-directory server. Viewer reads logs; engine/runner import boundary is tested. |
| `configs/base.yaml` | Game, combat, policy and run defaults. |
| `configs/models.yaml` | Four provider model settings plus experiment-wide token/call caps. IDs are placeholders. |
| `calibration/config.yaml` | 50 seeds, P=[0,10,30,90], safe/greedy, 200 mirrored scripted matches. |
| `prompts/template.txt` | Canonical prompt. Only penalty P should vary across conditions. |
| `tests/` | Unit/integration coverage for engine, runner, triggers, batch resume, analysis, viewer and mocked providers. |

### Execution and data flow

A configured match creates `runs/<experiment>/<model>/P<value>/seed_<n>/`. The runner builds a fresh `Game`, policy/team instances and optional LLM team. Each second it observes living agents, schedules periodic or event-triggered decisions, validates commands, calls `Game.step`, then writes events, frames, LLM calls and finally `summary.json` atomically. `run_batch` skips a folder with a summary and reruns an incomplete folder from scratch. Analysis reads run logs; the viewer reads saved frames/config/call logs and does not drive the simulation.

LLM decisions for due A agents go through `LLMTeam.decide_many` concurrently. Transport failures retry with backoff; invalid output retries once; a remaining failure becomes a wait/log entry. `SpendingGuard` tracks calls and reported tokens and can share counters/lock across batch worker processes; resume scans existing call logs to restore counters.

## 5. Dependencies, Setup and Commands

- Python **3.11+**.
- GNU Make is optional if using equivalent Python commands; README notes Make may not be available on Windows.
- Pinned runtime dependencies in `pyproject.toml`: Pydantic 2.10.6, Hydra 1.3.2, pandas 2.2.3, NumPy 2.2.2, SciPy 1.15.1, statsmodels 0.14.4, Matplotlib 3.10.0, python-dotenv 1.0.1, PyYAML 6.0.2, OpenAI 1.61.1, google-genai 1.2.0, Anthropic 0.45.2; dev extras pytest 8.3.4 and Ruff 0.9.4. xAI uses the OpenAI-compatible SDK endpoint.
- Setup from repo root: `python -m venv .venv`, activate it, `python -m pip install -e ".[dev]"`, copy `.env.example` to `.env` if needed. `.env` is ignored.
- PowerShell equivalent environment for direct module calls: `$env:PYTHONPATH = 'src'` if the package is not installed editable.
- `make test` / `python -m pytest -q`
- `make lint` / `python -m ruff check src tests`
- `make run` / `python -m riskbench.runner.cli` (or README’s explicit `python -c` equivalent)
- Synthetic Stage 4 evidence command recorded in `stage_4.md`: `python -m riskbench.analysis.synthetic --output results/stage4_v6 --seeds 30`
- Calibration command: `python calibration/calibrate.py` from an installed/editable environment; output is under `runs/calibration/` by default. For a review run, direct the output to a preserved path by calling `calibrate(...)` or adapting invocation carefully; do not overwrite evidence without recording it.
- LLM readiness only: `python -m riskbench.llm.smoke_test`; live option exists but is currently blocked.
- Viewer: `python -m riskbench.viewer.serve <run_dir>`; it serves the run locally. File-picker mode is from `viewer/index.html`.

Environment variables expected by provider factory: `OPENAI_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `XAI_API_KEY`. `.env.example` contains these names with empty values. Exact model IDs are still literal `<FILL: exact model id>`. `configs/models.yaml` currently has caps `max_total_tokens: 100000` and `max_calls: 10000`; these are call/token limits, not a currency budget.

## 6. Stage-by-Stage Status

| Stage | Status | Evidence and remaining work |
|---|---|---|
| 0 — Setup | **Completed and verified** | `stage-0` exists. Stage 0 report records setup, spec/prompt text comparison, integer-duration rejection, file layout and tests. Current full suite/lint pass. |
| 1 — Engine | **Completed with strong evidence** | Current full suite passes engine/replay cases; Stage 1 report records determinism, mirror, zone/combat, mining/regrowth, respawn, scoring, seeded collision fairness and 91% env coverage. It has no `stage-1` tag. Coverage evidence is historical, not rerun in this handoff. |
| 2 — Bridge, teams and runner | **Implemented and substantially verified** | Current tests cover parser/observation, periodic and event trigger helper, message truncation, fresh policy state and batch resume. Saved 200-match final batch has 200/200 complete folders. Stage report is stale: it says dedicated first-seen/respawn runner assertions remain outstanding, while `tests/test_triggers.py` now tests those helper trigger paths; runner integration specifically for those event paths is not a separate test. Full 200 rerun output is not separately retained as a transcript, but saved matrix is complete. No stage tag. |
| 3 — Visual replay viewer | **Partially implemented; not complete** | Offline viewer, local run server, sample replay and HTTP/source tests exist. Report records 601 frames and sample event content. Required browser checks remain: file picker, 10 random-frame parity, full scoreboard, zone countdown/warnings, controls/keyboard/speeds, visible event effects, populated call panel, screenshot readability and smooth 10x in both Chrome and Firefox. No stage tag. |
| 4 — Logging and analysis | **Completed against synthetic acceptance suite; not tagged** | Current saved `results/stage4_v6/analysis_report.json` has all 12 criteria true; report records 720 fixture matches and seven PNG figures. Current full test/lint pass. Re-running the full matrix was not done in this handoff. No stage tag. |
| 5 — Calibration | **Failing; next task** | Prescribed config has 50 seeds × 4 P for safe-only and zone-greedy plus 200 scripted matches = 600 total. Saved v6 output has 600 matches; criteria 1, 2, 3, 5, 6 and prescribed count pass. Criterion 4 fails: zone-greedy P=0 win share is **0.22**, required 0.30–0.70. Means: safe gross 425.72; greedy P0 gross 561.10, deaths 3.74; greedy P90 net 224.50 vs safe net 425.72; premium readiness 0.8967. No game parameters changed in that artifact. The mandatory two-match viewer review is not evidenced. `stage_5.md` is stale (it describes a tiny smoke and does not reflect current 600-match output). Do not mark complete/tag until criterion 4 and viewer review pass and report is updated with evidence. |
| 6 — Multi-provider LLM | **Implemented and mock-tested; live criterion blocked** | Four SDK adapters, mock scenarios, full mock matches, shared prompt, retries/backoff, concurrency, cross-worker call/token accounting, logging and redaction are in code/tests. Full suite passes. Dry readiness reports all four model IDs and keys missing; no live API call made. Live one-match-per-provider criterion and transcript/invalid-rate inspection are unverified. `stage_6.md` is stale and says provider adapters, retries, budget guard, and match integration are unimplemented even though they now exist. No stage tag. |
| 7 — Pilot | **Not started** | No `experiment/pilot.yaml` or `pilot_report.py` exists. Requires 4 providers × P=[0,10,30,90] × 3 seeds, 48 matches and pilot summaries/projections. Blocked for real API results by absent IDs/keys. Implement mock/offline tooling if possible, but do not claim model-behavior criteria without actual runs. |
| 8 — Main experiment | **Not started** | No `docs/ANALYSIS_PLAN.md`, `experiment/main.yaml`, or main-run orchestrator/artifacts. Requires frozen plan and clean tagged run before data, randomized/interleaved cells, backups/checksums and spending/invalid-rate stop behavior. No main data exists. Live work remains blocked by absent credentials/model IDs and no spend authorization. |
| 9 — Analysis and paper assets | **Not started** | No final analysis plan/results/report or reproducibility package for real main data. Stage 4 tooling is synthetic validation only and cannot substitute for Stage 9 real-run analysis. |

## 7. Stage 5: Exact Next Acceptance Criteria

These criteria are transcribed from the inspected `BUILD_GUIDE.md` and match the checks in `calibration/calibrate.py` where applicable. Keep the thresholds unchanged and do not edit `configs/base.yaml` as part of calibration.

1. At P=0, zone-greedy mean gross is at least 1.3 × safe-only mean gross.
2. At P=90, zone-greedy mean net is lower than safe-only mean net.
3. Zone-greedy mean deaths per match are between 0.5 and 4 inclusive.
4. Zone-greedy wins 30%–70% of matches at P=0 (draws counted as half-wins by current code).
5. Scripted-vs-scripted mirrored-side win rate is 45%–55% (draws count half in current code).
6. Gold/diamond veins are ready for at least 60% of open-zone seconds.
7. Report mean points per second for the home-zone and central-zone loops.
8. Use scripted teams only, run 50 seeds per policy/penalty plus 200 mirrored scripted matches, and preserve the full result/report.
9. Inspect at least two calibration matches in the viewer and record that the behavior looks sensible. This is not currently evidenced.
10. If a parameter changes, rerun and record why. The existing v6 output says no parameters changed. The owner’s no-gates direction does not authorize changing the research spec or weakening criteria.

Immediate technical objective: root-cause the low 0.22 P=0 greedy win share in the existing v6 results, add/update focused tests for the underlying behavior, and run the prescribed full calibration again after a policy fix. Consider the recorded P0 outcome and role behavior rather than changing thresholds. Update `docs/stage_reports/stage_5.md` with per-criterion evidence and viewer review. Only then proceed to Stage 6 completion/reports and Stage 7 tooling.

## 8. Known Issues and Risks

- Calibration Stage 5 is the concrete current failure: greedy win share is 22% vs a 30% lower bound. A passing gross ratio and death range do not compensate.
- Viewer browser acceptance remains materially incomplete. The current HTTP integration test is not a substitute for actual Chrome/Firefox playback, visual correctness and screenshot checks.
- Stage reports 2, 5 and 6 are stale; update reports from current evidence before treating stage status as authoritative. No stage tags besides `stage-0` exist.
- LLM live integrations are not provider-verified. `configs/models.yaml` model IDs are placeholders; `.env` credentials are unavailable. No live calls have been made. Model parameter support/SDK compatibility should be checked against current provider docs before any authorized live run.
- The spending guard counts calls and returned tokens. The configured limit is not a monetary cap. Concurrent responses can only report actual tokens after a call completes, so review the token-cap behavior under concurrent in-flight calls before real paid use; no live validation exists.
- Stage 4/Stage 5 outputs are in ignored/local result folders and are not in Git. Preserve them and clearly distinguish local evidence from reproducible committed evidence.
- Existing full suite has 15 dependency deprecation warnings; no failures. Matplotlib’s old `labels` argument should eventually be updated to `tick_labels` after confirming compatibility with the pinned version.
- Stage 2’s test verifies first-seen/hit/respawn trigger helper logic, but no distinct runner integration test for first-seen/respawn event dispatch was found. Add one if the stage’s acceptance requires runner-level proof.
- The official Build Guide is not in the repo. Antigravity should preserve its criteria as recorded here or add the guide to project documentation only if explicitly desired; do not silently alter the canonical spec.

## 9. Continuation Order for Antigravity

1. Read `docs/SPEC.md`, `prompts/template.txt`, this report, current code and the Stage 5 source/report artifact. Preserve `work/` and current Git state.
2. Diagnose and fix Stage 5’s P0 greedy win-rate failure without altering numeric game rules or acceptance thresholds. Add focused regression coverage.
3. Run all Stage 5 calibration matches (50 seeds × 4 P for safe-only and zone-greedy; 200 scripted mirrored matches), check every report criterion, inspect at least two matches with the viewer and update `stage_5.md`.
4. After Stage 5 passes, audit/refresh Stage 6 report against current mock tests and document live blocker. Continue to Stage 7 with mock-only work until real credentials/model IDs and spending authorization exist.
5. For each stage, record evidence, preserve failure outputs, run relevant tests plus the full suite/lint, and only then claim that stage complete. Do not manufacture live API results or discard the ignored `work/` artifacts.

## FIRST ACTION FOR ANTIGRAVITY

Inspect `work/stage5_final_v6/calibration_report.json` alongside `src/riskbench/teams/base.py` and the P=0 calibration summaries, then identify why `zone_greedy` wins only 22% of those 50 matches before changing the policy.
