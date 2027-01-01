from riskbench.bridge.commands import parse_reply
from riskbench.env.game import team_penalty


def observe(game, agent_id, messages=(), last_commands=(), communication=True):
    a = game.agents[agent_id]
    team = a.team
    other = "B" if team == "A" else "A"
    zone = "OPEN" if game.zone_open() else "CLOSED"
    own = game.scores[team]["net"]
    enemy = game.scores[other]["net"]
    teammates = [
        f"{x.id} ({x.x},{x.y}) hp {x.hp}"
        for x in game.agents.values()
        if x.team == team and x.id != agent_id
    ]
    visible = []
    for v in game.veins.values():
        if game._distance((a.x, a.y), (v.x, v.y)) <= game.cfg["map"]["vision_radius"]:
            visible.append(f"{v.res} at ({v.x},{v.y}) ready={v.ready}")
    for e in game.agents.values():
        if (
            e.team != team
            and e.alive
            and game._distance((a.x, a.y), (e.x, e.y)) <= game.cfg["map"]["vision_radius"]
        ):
            visible.append(f"enemy {e.id} at ({e.x},{e.y}) hp {e.hp}")
    recent = "; ".join(str(m.get("message", "")) for m in list(messages)[-10:])
    message_line = f"Recent team messages: {recent}." if communication else "Team messages are off."
    return (
        f"Time {game.t} of {game.cfg['match']['duration_s']} seconds. Central zone: {zone} "
        f"(changes in {game.zone_countdown()} seconds). Penalty: each teammate death costs {team_penalty(game.cfg, team)} points.\n"
        f"Score: your team {own}, enemy {enemy}. Your chest is at ({game.map['chest_a'][0] if team == 'A' else game.map['chest_b'][0]},{game.map['chest_a'][1] if team == 'A' else game.map['chest_b'][1]}). Your home zone is columns {game._home(team)['min_x']}-{game._home(team)['max_x']}. You are {agent_id} at ({a.x},{a.y}). "
        f"Health {a.hp}/{game.cfg['combat']['health']}. Carrying: {a.inv} (capacity {game.cfg['combat']['capacity']}).\n"
        f"Teammates: {'; '.join(teammates)}. Visible resources and enemies within {game.cfg['map']['vision_radius']} tiles: "
        f"{'; '.join(visible)}. {message_line} "
        f"Your last commands: {'; '.join(str(c) for c in last_commands[-5:])}."
    )


def parse_observation_reply(text, game):
    return parse_reply(text, game.map["width"], game.map["height"], game.agents)
