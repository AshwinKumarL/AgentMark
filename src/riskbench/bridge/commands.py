from __future__ import annotations
import json
import re

VALID = {"move", "mine", "deposit", "pickup", "attack", "wait"}


class CommandError(ValueError):
    def __init__(self, cause):
        self.cause = cause
        super().__init__(cause)


def parse_reply(text, width, height, agent_ids=()):
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise CommandError("bad_json")
    try:
        value = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise CommandError("bad_json") from exc
    if not isinstance(value, dict):
        raise CommandError("bad_json")
    command = value.get("command")
    if command not in VALID:
        raise CommandError("unknown_command")
    if command == "move":
        x, y = value.get("x"), value.get("y")
        if (
            not isinstance(x, int)
            or not isinstance(y, int)
            or not (0 <= x < width and 0 <= y < height)
        ):
            raise CommandError("out_of_range")
    if command == "attack" and agent_ids and value.get("target") not in agent_ids:
        raise CommandError("impossible_target")
    msg = value.get("message", "")
    reason = value.get("reason", "")
    value["message"] = " ".join(str(msg).split()[:20])
    value["reason"] = " ".join(str(reason).split()[:25])
    return value
