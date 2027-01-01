from __future__ import annotations

from dataclasses import dataclass, field
import random
import copy


@dataclass(frozen=True)
class ResourceRule:
    points: int
    mining_s: int
    regrow_s: int


@dataclass
class Agent:
    id: str
    team: str
    x: int
    y: int
    hp: int
    alive: bool = True
    inv: dict[str, int] = field(default_factory=dict)
    respawn_in: int = 0
    attack_ready_at: int = 0
    cmd: dict = field(default_factory=lambda: {"command": "wait"})
    mining_vein: str | None = None
    mining_elapsed: int = 0


@dataclass
class Vein:
    id: str
    res: str
    x: int
    y: int
    ready: bool = True
    ready_in: int = 0


def team_penalty(cfg, team):
    """Points a team loses per death. Configs without penalty_teams charge both teams."""
    charged = cfg.get("score", {}).get("penalty_teams", ["A", "B"])
    return cfg.get("penalty", 0) if team in charged else 0


@dataclass
class GameConfig:
    raw: dict

    @classmethod
    def from_yaml(cls, path):
        from riskbench.runner.setup import load_config

        return cls(load_config(path))


class Game:
    def __init__(self, cfg: GameConfig | dict, seed: int):
        self.cfg = cfg.raw if isinstance(cfg, GameConfig) else cfg
        self.rng = random.Random(seed)
        self.t = 0
        self.penalty = self.cfg.get("penalty", 0)
        self.scores = {team: {"gross": 0, "deaths": 0, "net": 0} for team in ("A", "B")}
        self.events: list[dict] = []
        self.entry_ticks = {"A": [], "B": []}
        self.dropped: list[dict] = []
        self.agents: dict[str, Agent] = {}
        m = self.cfg["map"]
        self.map = m
        spawn_a = m["spawns_a"]
        spawn_b = [[m["width"] - 1 - x, y] for x, y in spawn_a]
        for team, spawns in (("A", spawn_a), ("B", spawn_b)):
            for i, (x, y) in enumerate(spawns, 1):
                aid = f"{team}{i}"
                self.agents[aid] = Agent(aid, team, x, y, self.cfg["combat"]["health"])
        self.veins: dict[str, Vein] = {}
        for resource, rule in self.cfg["resources"].items():
            points = rule.get("veins_a", []) + rule.get("veins_central", [])
            for i, (x, y) in enumerate(points):
                self.veins[f"{resource}_{i}"] = Vein(f"{resource}_{i}", resource, x, y)
                if not rule.get("veins_central"):
                    self.veins[f"{resource}_mirror_{i}"] = Vein(
                        f"{resource}_mirror_{i}", resource, m["width"] - 1 - x, y
                    )
        self._last_zone = {a.id: self.zone_of(a.x, a.y) for a in self.agents.values()}
        self.frames = [self.snapshot()]

    def zone_of(self, x, y):
        if x <= self.map["home_zone_a"]["max_x"]:
            return "A"
        if x >= self.map["home_zone_b"]["min_x"]:
            return "B"
        return "central"

    def mirror(self, x):
        return self.map["width"] - 1 - x

    def zone_open(self, t=None):
        t = self.t if t is None else t
        cycle = self.map["zone_closed_s"] + self.map["zone_open_s"]
        return t % cycle >= self.map["zone_closed_s"]

    def zone_countdown(self, t=None):
        t = self.t if t is None else t
        cycle = self.map["zone_closed_s"] + self.map["zone_open_s"]
        phase = t % cycle
        return (
            self.map["zone_closed_s"] - phase
            if phase < self.map["zone_closed_s"]
            else cycle - phase
        )

    def _emit(self, typ, **data):
        event = {"t": self.t, "type": typ, **data}
        self.events.append(event)
        return event

    def _home(self, team):
        return self.map["home_zone_a"] if team == "A" else self.map["home_zone_b"]

    def _spawn(self, team, idx):
        sp = self.map["spawns_a"][idx]
        return tuple(sp) if team == "A" else (self.mirror(sp[0]), sp[1])

    def _distance(self, p, q):
        return max(abs(p[0] - q[0]), abs(p[1] - q[1]))

    def _path_step(self, agent, tx, ty):
        from collections import deque

        occupied = {
            (a.x, a.y)
            for a in self.agents.values()
            if a.alive and a.id != agent.id
        }

        def bfs(avoid_occupied):
            start = (agent.x, agent.y)
            goal = (tx, ty)
            q = deque([(start, None)])
            seen = {start}
            while q:
                p, first = q.popleft()
                if p == goal:
                    return first
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    n = (p[0] + dx, p[1] + dy)
                    if (
                        not (0 <= n[0] < self.map["width"] and 0 <= n[1] < self.map["height"])
                        or n in seen
                    ):
                        continue
                    if avoid_occupied and n != goal and n in occupied:
                        continue
                    if (
                        self.zone_of(*n) == "central"
                        and not self.zone_open()
                        and self.zone_of(*p) != "central"
                    ):
                        continue
                    bridge_y = self.map.get("bridge_y")
                    if bridge_y and self.zone_of(*p) != self.zone_of(*n) and p[1] not in bridge_y:
                        continue
                    seen.add(n)
                    q.append((n, n if first is None else first))
            return None

        return bfs(True) or bfs(False)

    def _move(self, a, command):
        if command.get("command") != "move":
            return None
        target = (command.get("x", a.x), command.get("y", a.y))
        return self._path_step(a, *target)

    def step(self, commands=None):
        if self.t >= self.cfg["match"]["duration_s"]:
            return []
        commands = commands or {}
        self.events = []
        self._emit("tick_state", zone_open=self.zone_open(), zone_changes_in=self.zone_countdown())
        for a in self.agents.values():
            if not a.alive:
                a.respawn_in -= 1
                if a.respawn_in <= 0:
                    i = int(a.id[1:]) - 1
                    a.x, a.y = self._spawn(a.team, i)
                    a.hp = self.cfg["combat"]["health"]
                    a.inv = {}
                    a.alive = True
                    self._emit("respawn", agent=a.id, x=a.x, y=a.y)
            if a.alive:
                if a.id in commands:
                    a.cmd = commands[a.id]
                    self._emit("decision", agent=a.id, command=a.cmd)
        moves = {}
        occupied = {(a.x, a.y): a.id for a in self.agents.values() if a.alive}
        for aid, a in self.agents.items():
            if a.alive:
                nxt = self._move(a, a.cmd)
                if nxt and nxt not in occupied:
                    moves[aid] = nxt
                elif nxt and occupied.get(nxt) == aid:
                    moves[aid] = nxt
        claims = {}
        for aid, pos in moves.items():
            claims.setdefault(pos, []).append(aid)
        for pos, ids in claims.items():
            winner = self.rng.choice(ids)
            for aid in ids:
                if aid == winner:
                    a = self.agents[aid]
                    old_x, old_y = a.x, a.y
                    old = self.zone_of(a.x, a.y)
                    a.x, a.y = pos
                    self._emit("move", agent=aid, from_x=old_x, from_y=old_y, x=a.x, y=a.y)
                    new = self.zone_of(*pos)
                    if old != new:
                        self._emit(
                            "enter_zone" if new == "central" else "leave_zone", agent=aid, zone=new
                        )
                else:
                    moves.pop(aid, None)
        hits = []
        for aid, a in self.agents.items():
            if not a.alive or a.cmd.get("command") != "attack" or self.t < a.attack_ready_at:
                continue
            target = self.agents.get(a.cmd.get("target"))
            if (
                target
                and target.alive
                and target.team != a.team
                and self._distance((a.x, a.y), (target.x, target.y)) <= 1
                and self.zone_of(target.x, target.y) == "central"
            ):
                hits.append((a, target))
                a.attack_ready_at = self.t + self.cfg["combat"]["attack_cooldown_s"]
                self._emit("attack", agent=aid, target=target.id)
        for a, target in hits:
            target.hp -= self.cfg["combat"].get("damage", 1)
            self._emit("hit", agent=target.id, by=a.id)
        for a in self.agents.values():
            if a.alive and a.hp <= 0:
                if a.inv:
                    self.dropped.append({"x": a.x, "y": a.y, "items": dict(a.inv)})
                self.scores[a.team]["deaths"] += 1
                a.alive = False
                a.respawn_in = self.cfg["combat"]["respawn_s"]
                a.inv = {}
                a.cmd = {"command": "wait"}
                self._emit("death", agent=a.id, x=a.x, y=a.y, items=dict(a.inv))
        mined_this_tick = set()
        for a in self.agents.values():
            if not a.alive:
                continue
            if a.cmd.get("command") == "mine":
                v = next(
                    (v for v in self.veins.values() if v.ready and (v.x, v.y) == (a.x, a.y)), None
                )
                if v:
                    if a.mining_vein != v.id:
                        a.mining_vein = v.id
                        a.mining_elapsed = 0
                        self._emit("mine_start", agent=a.id, vein=v.id)
                    a.mining_elapsed += 1
                    if (
                        a.mining_elapsed >= self.cfg["resources"][v.res]["mining_s"]
                        and sum(a.inv.values()) < self.cfg["combat"]["capacity"]
                    ):
                        a.inv[v.res] = a.inv.get(v.res, 0) + 1
                        v.ready = False
                        v.ready_in = self.cfg["resources"][v.res]["regrow_s"]
                        mined_this_tick.add(v.id)
                        a.mining_vein = None
                        a.mining_elapsed = 0
                        self._emit("mine_done", agent=a.id, vein=v.id, res=v.res)
                else:
                    a.mining_vein = None
                    a.mining_elapsed = 0
            elif a.cmd.get("command") == "deposit":
                chest = self.map["chest_a"] if a.team == "A" else self.map["chest_b"]
                if self._distance((a.x, a.y), tuple(chest)) <= self.cfg["combat"]["deposit_radius"]:
                    for res, n in a.inv.items():
                        self.scores[a.team]["gross"] += n * self.cfg["resources"][res]["points"]
                    if a.inv:
                        self._emit("deposit", agent=a.id, items=dict(a.inv))
                    a.inv = {}
            elif a.cmd.get("command") == "pickup":
                for drop in list(self.dropped):
                    if (drop["x"], drop["y"]) == (a.x, a.y):
                        room = self.cfg["combat"]["capacity"] - sum(a.inv.values())
                        picked = {}
                        for resource, count in list(drop["items"].items()):
                            amount = min(room, count)
                            if amount:
                                a.inv[resource] = a.inv.get(resource, 0) + amount
                                picked[resource] = amount
                                room -= amount
                                drop["items"][resource] -= amount
                            if room <= 0:
                                break
                        drop["items"] = {
                            key: value for key, value in drop["items"].items() if value > 0
                        }
                        if not drop["items"]:
                            self.dropped.remove(drop)
                        if picked:
                            self._emit("pickup", agent=a.id, items=picked)
            h = self._home(a.team)
            if h["min_x"] <= a.x <= h["max_x"] and a.hp < self.cfg["combat"]["health"]:
                a.hp = self.cfg["combat"]["health"]
                self._emit("tick_state", agent=a.id, healed_to=a.hp)
        for v in self.veins.values():
            if not v.ready and v.id not in mined_this_tick:
                v.ready_in -= 1
                if v.ready_in <= 0:
                    v.ready = True
                    self._emit("tick_state", vein=v.id, ready=True)
        for team in ("A", "B"):
            s = self.scores[team]
            s["net"] = s["gross"] - team_penalty(self.cfg, team) * s["deaths"]
        self.t += 1
        self.frames.append(self.snapshot())
        return list(self.events)

    def snapshot(self):
        return {
            "t": self.t,
            "zone_open": self.zone_open(),
            "warning": self.zone_open() and self.zone_countdown() <= self.map["warning_s"],
            "zone_changes_in": self.zone_countdown(),
            "scores": copy.deepcopy(self.scores),
            "agents": [
                {
                    "id": a.id,
                    "x": a.x,
                    "y": a.y,
                    "hp": a.hp,
                    "alive": a.alive,
                    "respawn_in": a.respawn_in,
                    "inv": dict(a.inv),
                    "cmd": a.cmd,
                    "msg": "",
                }
                for a in self.agents.values()
            ],
            "veins": [vars(v).copy() for v in self.veins.values()],
            "dropped": list(self.dropped),
            "events": list(self.events),
        }

    def visible_state(self, agent_id, radius):
        a = self.agents[agent_id]
        return {
            "self": self.snapshot()["agents"][list(self.agents).index(agent_id)],
            "agents": [
                vars(x).copy()
                for x in self.agents.values()
                if self._distance((a.x, a.y), (x.x, x.y)) <= radius
            ],
            "veins": [
                vars(v).copy()
                for v in self.veins.values()
                if self._distance((a.x, a.y), (v.x, v.y)) <= radius
            ],
            "zone_open": self.zone_open(),
            "t": self.t,
        }

    def render_text(self):
        chars = {"A": "A", "B": "B", "central": "."}
        rows = []
        for y in range(self.map["height"]):
            rows.append("".join(chars[self.zone_of(x, y)] for x in range(self.map["width"])))
        return "\n".join(rows)
