# AgentMark RiskBench

## Setup

Requires Python 3.11+ and GNU Make (or run the equivalent commands below).

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
```

On Windows PowerShell, activate with `.venv\\Scripts\\Activate.ps1` and copy the example using `Copy-Item .env.example .env`.

## Stage 0 commands

```sh
make test
make lint
make run
```

`make run` creates a setup stub under `runs/`. Stage 0 intentionally has no game logic.

## Live LLM match (Groq, test setup)

Put `GROQ_API_KEY=<your key>` in `.env` (ignored by git). Then, from the repo root:

```powershell
$env:PYTHONPATH='src'; python -m riskbench.viewer.live_run --team-a llm --provider groq --duration 100 --penalty 30
```

The browser opens the live viewer. The model is `openai/gpt-oss-20b` (`configs/models.yaml`).
The test key was limited to 100 requests per day and 8,000 tokens per minute, so a full
600 s match (about 360-720 requests) does not fit. The match pauses while it waits out rate limits.

Known issues:

- The viewer draws chest icons in the side pockets, but deposits happen at (8,10) and (22,10)
  (shown by the dashed outline).
- `llm_calls.jsonl` records `time` as 0 for every call.
- The prompt template says the match lasts 600 seconds even when `--duration` is shorter.
