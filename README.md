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
