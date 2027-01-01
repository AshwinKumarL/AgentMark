from pathlib import Path
import json
import os
import subprocess
import tempfile
import importlib.metadata
from datetime import datetime, timezone
import yaml


def load_config(path):
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    def check(value, key=""):
        if isinstance(value, dict):
            for k, v in value.items():
                check(v, str(k))
        elif isinstance(value, float) and (
            key.endswith("_s") or "duration" in key or "regrow" in key
        ):
            raise ValueError(f"Duration '{key}' must be a whole number of seconds; got {value}.")

    check(cfg)
    return cfg


def match_dir(cfg, seed):
    """Run folder for one match. The messaging-off arm gets its own P folder."""
    root = Path(__file__).resolve().parents[3]
    arm = "" if cfg.get("communication", True) else "_nocomm"
    return (
        Path(cfg.get("run_root", root / "runs"))
        / str(cfg.get("experiment", "setup"))
        / str(cfg.get("model", "mock"))
        / f"P{cfg.get('penalty', 0)}{arm}"
        / f"seed_{seed}"
    )


def _keep_earlier_llm_run(out):
    """Move an earlier run with LLM calls aside instead of overwriting it.

    Its summary is renamed so that analysis and resume ignore it, while its
    call log still counts towards the experiment's spending cap.
    """
    calls = out / "llm_calls.jsonl"
    if not calls.exists() or calls.stat().st_size == 0:
        return
    number = 1
    while (kept := out.with_name(f"{out.name}_old_{number}")).exists():
        number += 1
    out.rename(kept)
    if (kept / "summary.json").exists():
        (kept / "summary.json").rename(kept / "summary_old.json")


def run_match(cfg, seed, write_summary=True):
    root = Path(__file__).resolve().parents[3]
    out = match_dir(cfg, seed)
    _keep_earlier_llm_run(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "aborted.json").unlink(missing_ok=True)
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        commit = "uncommitted"
    packages = {}
    for name in (
        "riskbench",
        "pydantic",
        "hydra-core",
        "pandas",
        "numpy",
        "scipy",
        "statsmodels",
        "matplotlib",
        "pytest",
        "ruff",
        "python-dotenv",
        "openai",
        "google-genai",
        "anthropic",
    ):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = "not-installed"
    resolved = {
        "config": cfg,
        "seed": seed,
        "git_commit": commit,
        "packages": packages,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    import yaml

    (out / "config.yaml").write_text(yaml.safe_dump(resolved, sort_keys=True), encoding="utf-8")
    for name in ("events.jsonl", "frames.jsonl", "llm_calls.jsonl"):
        (out / name).write_text("", encoding="utf-8")
    if write_summary:
        summary = {"completed": False, "stub": True, "seed": seed}
        fd, tmp = tempfile.mkstemp(prefix="summary.", suffix=".tmp", dir=out)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
            f.write("\n")
        os.replace(tmp, out / "summary.json")
    return out
