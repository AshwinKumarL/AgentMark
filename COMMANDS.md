# AgentMark RiskBench — Command Cheat Sheet

> **Environment (PowerShell):** Run from the repo root. If the package isn't installed editable (`pip install -e ".[dev]"`), set:
> ```powershell
> $env:PYTHONPATH = '.;src'
> ```

---

## 1. Run the Game & Replay Viewer

```powershell
# Run a single configured baseline match (uses configs/base.yaml)
python -m riskbench.runner.cli

# Run a 600s ZoneGreedy vs Scripted demo match
python -c "import yaml; from pathlib import Path; from riskbench.runner.match import run_match; cfg=yaml.safe_load(Path('configs/base.yaml').read_text()); cfg.update(run_root='work', experiment='demo', model='zone_greedy', team_a='zone_greedy', team_b='scripted', penalty=0); print(run_match(cfg, 1))"

# Live LLM match through Groq (needs GROQ_API_KEY in .env)
python -m riskbench.viewer.live_run --team-a llm --provider groq --duration 100 --penalty 30

# Same match with messages between agents turned off
python -m riskbench.viewer.live_run --team-a llm --provider groq --duration 100 --penalty 30 --no-communication

# Launch the interactive browser replay viewer on any match folder
python -m riskbench.viewer.serve work\demo\zone_greedy\P0\seed_1 --port 8765
```

---

## 2. Run the Tests & Lint

```powershell
# Full test suite
python -m pytest -q

# Linter
python -m ruff check src tests experiment

# Specific suites
python -m pytest tests/test_viewer.py tests/test_viewer_e2e.py -q
python -m pytest tests/test_pilot.py -q
python -m pytest tests/test_teams.py tests/test_calibration.py -q
```

---

## 3. Run the Engine & Readiness Checks

```powershell
# Engine-only 600s headless match in Python (no runner/LLM)
python -c "from pathlib import Path; from riskbench.env.game import Game, GameConfig; g = Game(GameConfig.from_yaml(Path('configs/base.yaml')), seed=1); [g.step({}) for _ in range(600)]; print(g.scores)"

# Check LLM provider keys, model IDs, and token/call caps (dry run, $0)
python -m riskbench.llm.smoke_test

# Live 1-match-per-provider smoke test (4 paid matches — requires keys & model IDs)
python -m riskbench.llm.smoke_test --execute-live
```

```powershell
# Comprehension check: does the model understand the penalty? (dry run; add --execute-live for real calls)
python -m riskbench.llm.comprehension --provider groq
```

---

## 4. Run the Entire Project Pipelines

```powershell
# Stage 4: Generate synthetic 720-match dataset + statistical tests + 7 figures
python -m riskbench.analysis.synthetic --output results/stage4_v6 --seeds 30

# Stage 5: Run full 600-match calibration (safe_only, zone_greedy, mirrored scripted)
python calibration/calibrate.py

# Stage 7 (Mock): Run 18-match mock pilot + main-experiment cost/token projection
python experiment/pilot_report.py --mock --run-root work/stage7_mock_pilot --output-dir work/stage7_mock_pilot_report

# Stage 7 (Live): Run 18-match live pilot (requires a key, live_enabled: true in experiment/pilot.yaml,
# and raised limits in configs/models.yaml)
python experiment/pilot_report.py

# Build CSV metrics table from any run folder
python -m riskbench.analysis.build_table runs/pilot results/pilot_table.csv

# Answer RQ1-RQ3 from LLM runs and calibration baselines
python -m riskbench.analysis.research runs/pilot runs/calibration results/research.json
```
