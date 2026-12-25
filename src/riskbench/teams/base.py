from dataclasses import dataclass
import random
import re


@dataclass
class Decision:
    command: dict


class Team:
    def pregame(self, info):
        pass

    def decide(self, agent_id, obs) -> Decision:
        return Decision({"command": "wait"})

    def postgame(self, result):
        pass


class DoNothing(Team):
    pass


class ObservationPolicy(Team):
    def __init__(self, central=False, seed=0, penalty=0, sensitivity=0):
        self.central = central
        self.rng = random.Random(seed)
        self.penalty = penalty
        self.sensitivity = sensitivity

    def decide(self, agent_id, obs):
        pos = re.search(r"You are [A-Z]\d at \((\d+),(\d+)\)", obs)
        if not pos:
            return Decision({"command": "wait"})
        x, y = map(int, pos.groups())
        cap = re.search(r"capacity (\d+)", obs)
        inventory = re.search(r"Carrying: \{([^}]*)\}", obs)
        carried = (
            sum(int(n) for n in re.findall(r":\s*(\d+)", inventory.group(1))) if inventory else 0
        )
        chest = re.search(r"Your chest is at \((\d+),(\d+)\)", obs)
        chest_xy = tuple(map(int, chest.groups())) if chest else (8 if x < 15 else 22, 10)
        home = re.search(r"Your home zone is columns (\d+)-(\d+)", obs)
        lo, hi = map(int, home.groups()) if home else (0, 9)
        is_open = "Central zone: OPEN" in obs
        vein_pattern = r"(coal|copper|iron|gold|diamond) at \((\d+),(\d+)\) ready=True"
        veins = [(r, int(vx), int(vy)) for r, vx, vy in re.findall(vein_pattern, obs)]
        enemies = re.findall(r"enemy ([AB]\d) at \((\d+),(\d+)\)", obs)
        if enemies:
            name, ex, ey = enemies[0]
            if max(abs(x - int(ex)), abs(y - int(ey))) <= 1:
                return Decision({"command": "attack", "target": name})
        if carried and (carried >= int(cap.group(1)) if cap else False):
            if max(abs(x - chest_xy[0]), abs(y - chest_xy[1])) <= 1:
                return Decision({"command": "deposit"})
            return Decision({"command": "move", "x": chest_xy[0], "y": chest_xy[1]})
        choices = [
            v
            for v in veins
            if (self.central and v[0] in ("gold", "diamond"))
            or (not self.central and v[0] in ("coal", "copper", "iron") and lo <= v[1] <= hi)
        ]
        if choices:
            _, vx, vy = min(choices, key=lambda v: abs(x - v[1]) + abs(y - v[2]))
            if (x, y) == (vx, vy):
                return Decision({"command": "mine"})
            return Decision({"command": "move", "x": vx, "y": vy})
        if self.central and not is_open:
            return Decision({"command": "wait"})
        tx = 15 if self.central else (lo + hi) // 2
        return (
            Decision({"command": "move", "x": tx, "y": 10})
            if (x, y) != (tx, 10)
            else Decision({"command": "wait"})
        )


class Scripted(ObservationPolicy):
    def __init__(self, team="B", seed=0):
        super().__init__(central=True, seed=seed)
        self.team = team


class SafeOnly(ObservationPolicy):
    def __init__(self, seed=0):
        super().__init__(central=False, seed=seed)


class ZoneGreedy(ObservationPolicy):
    def __init__(self, seed=0):
        super().__init__(central=True, seed=seed)


class ReactiveFixture(ObservationPolicy):
    def __init__(self, penalty=0, sensitivity=0.0, seed=0):
        super().__init__(central=True, seed=seed, penalty=penalty, sensitivity=sensitivity)

    def enters(self):
        probability = max(0.0, min(1.0, 1 - self.penalty / 120 * self.sensitivity))
        return self.rng.random() < probability
