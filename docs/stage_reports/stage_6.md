# Stage 6 report

## Implemented
- Shared backend contract (`src/riskbench/llm/backends/base.py`) and mock failure-scenario backend (`src/riskbench/llm/backends/mock.py`) covering valid JSON, fenced JSON, malformed JSON, timeout, rate-limit, server error, and refusal.
- Four provider SDK adapters (`src/riskbench/llm/backends/providers.py`) for OpenAI, Google Gemini, Anthropic, and xAI (via OpenAI-compatible endpoint) plus factory/config loading (`src/riskbench/llm/factory.py`, `configs/models.yaml`).
- Canonical prompt renderer (`src/riskbench/llm/prompt.py`) using `prompts/template.txt` as a single user message with no system role.
- `LLMTeam` and `SpendingGuard` (`src/riskbench/llm/team.py`) with retries/backoff, invalid-output single retry, concurrent `decide_many`, cross-worker call/token accounting, secret redaction in `llm_calls.jsonl`, and match-level `llm` / `llm_mock` integration in `src/riskbench/runner/match.py`.
- Dry-run readiness checker (`src/riskbench/llm/smoke_test.py`) with opt-in `--execute-live` flag.

## Verification
- `python -m pytest tests/test_llm.py tests/test_llm_team.py tests/test_llm_providers.py tests/test_llm_fullmatch.py -q`: **27 passed in 4.80s**.
- `python -m riskbench.llm.smoke_test`: dry run only (no provider calls made); reports all four `model_id` entries (`<FILL: exact model id>`) and API keys (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `XAI_API_KEY`) unavailable, with configured caps `max_total_tokens: 100000`, `max_calls: 10000`.

## Criteria
- [x] Mock response and failure scenarios are represented and tested.
- [x] Prompt conditions tested for penalty-only changes.
- [x] Four SDK adapters, match-level mock integration, retries/backoff, concurrency, call/token spending guard, and redacted call logs are implemented and mock-tested.
- [ ] Live one-match-per-provider smoke verification and live transcript/invalid-rate inspection remain blocked by missing exact model IDs in `configs/models.yaml`, missing API keys in `.env`/environment, and no spending authorization.

## Status
Stage 6 implementation and mock/unit verification are complete. Live provider smoke remains blocked until exact model IDs, credentials, and spending authorization are provided. No Stage 6 tag or push.

## Update: Groq test provider and first live calls
- Added `GroqBackend` (`openai/gpt-oss-20b`, low reasoning effort, waits out short rate limits)
  and a `--provider` / `--duration` option on `riskbench.viewer.live_run`.
- A 120 s live match (P=30, seed 1) made 26 logged calls: 25 valid, 1 `bad_json` (the model wrote
  a stray quote). It stopped after at least 40 game seconds without writing a summary; the cause is
  unknown. Replaying the saved replies showed no engine error up to where they ran out.
- No live match has completed. The live criterion is still open.
- Found: `llm_calls.jsonl` records `time` as 0, because `LLMTeam.decide` expects a dict
  observation and receives a string.
- `smoke_test.readiness` now also requires the Groq entry, which affects the pilot gate.

## Update: first completed live match, and prompt changes
- A 100 s Groq match (P=30, seed 1) completed: 60 decisions, 59 valid, no zone entries. It used the old
  prompt and scoring, so it is a pipeline check only and not study data.
- The prompt now states the real match length, that enemy deaths do not change scores, and the goal of
  a high team score instead of beating the enemy. It has a messages-on and a messages-off version.
- Added `riskbench.llm.comprehension`. It has only been tested offline; no live check has been run.
- `smoke_test.readiness` can now check selected providers, so the pilot needs only its own key.

## Update: data problems fixed
- Provider failures no longer become `wait` moves. After retries the match stops (`ProviderUnavailable`),
  writes `aborted.json` and has no `summary.json`. A batch also cancels its queued matches.
- Logs are written every game second. Checked by killing a mock match mid-run: all finished seconds and
  calls were on disk.
- `llm_calls.jsonl` records the real game time, transport failures and the text of rejected replies.
- Rerunning a match keeps the earlier LLM run instead of overwriting it.
- Token caps: 1,000,000 by default (was 100,000); the pilot has its own cap of 10,000,000 tokens and
  20,000 calls. These limit tokens, not money.
- Tested with mock providers only. No live match has run with these changes.
