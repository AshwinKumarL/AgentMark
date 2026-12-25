from pathlib import Path
from riskbench.runner.setup import load_config
from riskbench.runner.match import run_match


def main():
    root = Path(__file__).resolve().parents[3]
    cfg = load_config(root / "configs" / "base.yaml")
    print(run_match(cfg, cfg.get("seed", 1)))


if __name__ == "__main__":
    main()
