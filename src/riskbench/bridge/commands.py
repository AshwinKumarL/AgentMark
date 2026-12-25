from __future__ import annotations
import json

VALID = {"move", "mine", "deposit", "pickup", "attack", "wait"}


class CommandError(ValueError):
    def __init__(self, cause):
        self.cause = cause
        super().__init__(cause)


def parse_reply(text, width, height, agent_ids=()):
    decoder = json.JSONDecoder()
    value = None
    found = False
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            candidate, _ = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        value = candidate
        found = True
        break
    if not found:
        raise CommandError("bad_json")
    if not isinstance(value, dict):
        raise CommandError("bad_json")
    command = value.get("command")
    if command not in VALID:
        raise CommandError("unknown_command")
    if command == "move":
        x, y = value.get("x"), value.get("y")
        if type(x) is not int or type(y) is not int or not (0 <= x < width and 0 <= y < height):
            raise CommandError("out_of_range")
    if command == "attack" and agent_ids and value.get("target") not in agent_ids:
        raise CommandError("impossible_target")
    msg = value.get("message", "")
    reason = value.get("reason", "")
    value["message"] = " ".join(str(msg).split()[:20])
    value["reason"] = " ".join(str(reason).split()[:25])
    return value


def validate_command_for_game(command, game, agent_id):
    """Validate state-dependent command feasibility with a precise cause."""
    agent = game.agents.get(agent_id)
    if agent is None:
        raise CommandError("impossible_target")
    kind = command.get("command")
    if kind == "mine" and not any(
        vein.ready and (vein.x, vein.y) == (agent.x, agent.y) for vein in game.veins.values()
    ):
        raise CommandError("not_on_resource")
    if kind == "attack":
        target = game.agents.get(command.get("target"))
        if target is None or not target.alive or target.team == agent.team:
            raise CommandError("impossible_target")
        if max(abs(target.x - agent.x), abs(target.y - agent.y)) > 1:
            raise CommandError("impossible_target")
    if kind == "deposit":
        chest = game.map["chest_a"] if agent.team == "A" else game.map["chest_b"]
        if (
            max(abs(chest[0] - agent.x), abs(chest[1] - agent.y))
            > game.cfg["combat"]["deposit_radius"]
        ):
            raise CommandError("impossible_target")
    return command
