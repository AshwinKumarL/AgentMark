from pathlib import Path


def build_prompt(agent_id, observation, penalty):
    root = Path(__file__).resolve().parents[3]
    template = (root / "prompts" / "template.txt").read_text(encoding="utf-8")
    rules, _ = template.split("OBSERVATION (changes every decision)", 1)
    rules = rules.replace("{AGENT_ID}", str(agent_id)).replace("{P}", str(penalty))
    return rules + "OBSERVATION (changes every decision)\n" + observation
