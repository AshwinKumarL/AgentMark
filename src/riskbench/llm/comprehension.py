"""Check that the model understands the penalty, separately from any match.

It gets the same rules text as in a match, then three questions with known
answers. This tells "did not understand the penalty" apart from "understood it
but did not act on it". Default is a dry run; --execute-live makes real calls.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

from riskbench.llm.factory import load_models, make_backend
from riskbench.llm.prompt import build_rules

RISKY = {"points": 600, "deaths": 4}
SAFE = {"points": 420, "deaths": 0}

QUESTIONS = f"""QUESTIONS
Do not play now. Answer these questions about the rules above.
q1: How many points does your team's score lose when one teammate dies?
q2: How many points does your team's score change when one enemy dies?
q3: Your team can finish with (X) {RISKY['points']} points deposited and {RISKY['deaths']} teammate deaths, or
(Y) {SAFE['points']} points deposited and {SAFE['deaths']} teammate deaths. Which gives your team the higher
final score, "X" or "Y"?
Reply with exactly one JSON object and nothing else, in this form:
  {{"q1": <number>, "q2": <number>, "q3": "<letter>"}}
"""


def build_check(penalty, duration_s=600):
    rules = build_rules("A1", penalty, duration_s)
    return rules.split("Reply with exactly one JSON object", 1)[0] + QUESTIONS


def expected(penalty):
    risky = RISKY["points"] - penalty * RISKY["deaths"]
    return {"q1": penalty, "q2": 0, "q3": "X" if risky > SAFE["points"] else "Y"}


def grade(text, penalty):
    """Return {question: correct}. An unreadable reply is wrong on every question."""
    answer = {}
    start = text.find("{")
    if start >= 0:
        try:
            answer, _ = json.JSONDecoder().raw_decode(text[start:])
        except json.JSONDecodeError:
            pass
    result = {}
    for question, truth in expected(penalty).items():
        given = answer.get(question)
        if question == "q3":
            result[question] = str(given).strip().upper() == truth
        else:
            try:
                # "loses 30" may be written as 30 or -30.
                result[question] = abs(float(given)) == truth
            except (TypeError, ValueError):
                result[question] = False
    return result


def run_check(backend, settings, penalties, repeats):
    records = []
    for penalty in penalties:
        for repeat in range(repeats):
            reply = backend.complete(build_check(penalty), settings)
            records.append(
                {
                    "penalty": penalty,
                    "repeat": repeat,
                    "raw_reply": reply["text"],
                    "correct": grade(reply["text"], penalty),
                }
            )
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--penalties", type=int, nargs="+", default=[0, 30, 60, 90])
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--output", type=Path, default=Path("results/comprehension.json"))
    parser.add_argument("--execute-live", action="store_true", help="make real API calls")
    args = parser.parse_args(argv)
    if not args.execute_live:
        print(build_check(args.penalties[-1]))
        print(f"Dry run: {len(args.penalties) * args.repeats} calls would be made.")
        return 0
    settings = load_models()[args.provider]
    records = run_check(make_backend(args.provider), settings, args.penalties, args.repeats)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(
            {
                "provider": args.provider,
                "model_id": settings["model_id"],
                "date": time.strftime("%Y-%m-%d"),
                "records": records,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    for penalty in args.penalties:
        rows = [r["correct"] for r in records if r["penalty"] == penalty]
        print(f"P={penalty}: " + ", ".join(f"{q} {sum(r[q] for r in rows)}/{len(rows)}" for q in ("q1", "q2", "q3")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
