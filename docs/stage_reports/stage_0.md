# Stage 0 report

## Features implemented
Project skeleton; canonical specification and prompt; full base/model configs; pinned dependencies; README, Makefile, ignore rules; YAML duration validation; setup run stub with atomic summary write; trivial test.

## Files created or modified
Root project metadata and `src/riskbench/runner/`, `configs/`, `docs/`, `prompts/`, and `tests/`.

## Decisions
Stage 0 runner remains game-free. `configs/base.yaml` holds the game parameters. A match folder counts as complete only when `summary.json` exists; the stub writes that file last with a temporary file and rename.

## Tests executed
- `python -m pytest`: 2 passed.
- `python -m ruff check src tests`: passed.
- `python -c "import sys; sys.path.insert(0, 'src'); from riskbench.runner.cli import main; main()"`: created `runs/setup/mock/P0/seed_1/` with all five files.
- Verified `config.yaml` records the current Git commit and package versions.
- Compared `docs/SPEC.md` and `prompts/template.txt` with Parts D and E: exact text matches.
- Fractional `iron.regrow_s: 2.5` rejected by a pytest with the required whole-second message.
- `git diff --check`: passed.
- Source audit: no game parameter constants are hardcoded in `src/`; path traversal indexes and JSON formatting are implementation details.

## Testing criteria
- [x] Test and lint commands pass. Equivalent Python commands pass; GNU Make is not installed on this host, so `make` itself could not be invoked.
- [x] Setup run creates all five files; config includes commit hash and package versions.
- [x] Canonical spec and prompt exact match.
- [x] Four unfilled provider model IDs; `.env.example` contains only empty key variables and `.env` is ignored.
- [x] No game numbers in source modules.
- [x] Fractional duration rejected clearly.
- [x] Summary is written last; absence of `summary.json` marks an incomplete run.

## Known issues and deviations
GNU Make was unavailable, so the equivalent commands were run directly. No game logic or real API calls were performed.

## Stage status
Complete.
