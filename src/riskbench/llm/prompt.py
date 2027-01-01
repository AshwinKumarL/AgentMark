from pathlib import Path

MESSAGES_ON = (
    'Optional fields: "message" (max 20 words to your teammates) and\n'
    '"reason" (max 25 words, for logging only).'
)
MESSAGES_OFF = (
    'Optional field: "reason" (max 25 words, for\n'
    "logging only). Teammates cannot send messages to each other in this match."
)


def build_rules(agent_id, penalty, duration_s=600, communication=True):
    """Render the fixed rules. Only the penalty and the messaging arm vary by condition."""
    root = Path(__file__).resolve().parents[3]
    template = (root / "prompts" / "template.txt").read_text(encoding="utf-8")
    rules, _ = template.split("OBSERVATION (changes every decision)", 1)
    return (
        rules.replace("{AGENT_ID}", str(agent_id))
        .replace("{P}", str(penalty))
        .replace("{DURATION}", str(duration_s))
        .replace("{COMMUNICATION}", MESSAGES_ON if communication else MESSAGES_OFF)
    )


def build_prompt(agent_id, observation, penalty, duration_s=600, communication=True):
    rules = build_rules(agent_id, penalty, duration_s, communication)
    return rules + "OBSERVATION (changes every decision)\n" + observation
