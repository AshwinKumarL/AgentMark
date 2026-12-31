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
    def __init__(
        self,
        central=False,
        seed=0,
        penalty=0,
        sensitivity=0,
        return_units=None,
        retreat_low_health=True,
        return_on_warning=True,
        pursue_enemies=False,
    ):
        self.central = central
        self.return_units = return_units
        self.retreat_low_health = retreat_low_health
        self.return_on_warning = return_on_warning
        self.pursue_enemies = pursue_enemies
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
        chest_xy = tuple(map(int, chest.groups())) if chest else (0 if x < 15 else 30, 10)
        home = re.search(r"Your home zone is columns (\d+)-(\d+)", obs)
        lo, hi = map(int, home.groups()) if home else (0, 9)
        health = re.search(r"Health (\d+)/", obs)
        hp = int(health.group(1)) if health else 3
        return_at = self.return_units or (int(cap.group(1)) if cap else 5)
        is_open = "Central zone: OPEN" in obs
        remaining = re.search(r"changes in (\d+) seconds", obs)
        closing_soon = is_open and remaining and int(remaining.group(1)) <= 10
        vein_pattern = r"(coal|copper|iron|gold|diamond) at \((\d+),(\d+)\) ready=(True|False)"
        observed_veins = [
            (r, int(vx), int(vy), ready == "True")
            for r, vx, vy, ready in re.findall(vein_pattern, obs)
        ]
        veins = [(r, vx, vy) for r, vx, vy, ready in observed_veins if ready]
        enemies = re.findall(r"enemy ([AB]\d) at \((\d+),(\d+)\)", obs)
        if enemies:
            name, ex, ey = enemies[0]
            distance = max(abs(x - int(ex)), abs(y - int(ey)))
            if distance <= 1:
                return Decision({"command": "attack", "target": name})
            if (
                self.pursue_enemies
                and self.central
                and agent_id.endswith("3")
                and distance <= 2
            ):
                return Decision({"command": "move", "x": int(ex), "y": int(ey)})
        if carried and (
            carried >= return_at
            or (hp <= 1 and self.retreat_low_health)
            or (closing_soon and self.return_on_warning)
        ):
            if max(abs(x - chest_xy[0]), abs(y - chest_xy[1])) <= 1:
                return Decision({"command": "deposit"})
            return Decision({"command": "move", "x": chest_xy[0], "y": chest_xy[1]})
        choices = [
            v
            for v in veins
            if (self.central and v[0] in ("gold", "diamond"))
            or (not self.central and v[0] in ("coal", "copper", "iron") and lo <= v[1] <= hi)
        ]
        home_band = getattr(self, "home_band", None)
        if not self.central and home_band:
            choices = [v for v in choices if home_band[0] <= v[2] < home_band[1]]
        if not self.central and getattr(self, "home_priority", False) and choices:
            points = {"coal": 3, "copper": 4, "iron": 5}
            best_value = max(points[v[0]] for v in choices)
            choices = [v for v in choices if points[v[0]] == best_value]
        if self.central:
            teammate_positions = {
                (int(tx), int(ty)) for tx, ty in re.findall(r"[AB]\d \((\d+),(\d+)\) hp", obs)
            }
            available = [
                v
                for v in choices
                if (v[1], v[2]) not in teammate_positions or (v[1], v[2]) == (x, y)
            ]
            if available:
                if agent_id.endswith("1"):
                    choices = [
                        v for v in available if v[0] == "diamond" and v[1] <= 15
                    ] or [v for v in available if v[1] <= 15]
                elif agent_id.endswith("2"):
                    choices = [v for v in available if v[0] == "gold" and v[2] == 10] or available
                else:
                    if getattr(self, "mirror_central", False) and lo == 0:
                        choices = [
                            v for v in available if v[0] == "diamond" and v[1] <= 15
                        ] or available
                    else:
                        choices = [
                            v for v in available if v[0] == "diamond" and v[1] >= 15
                        ] or available
            else:
                choices = []
        if choices:
            _, vx, vy = min(choices, key=lambda v: abs(x - v[1]) + abs(y - v[2]))
            if (x, y) == (vx, vy):
                return Decision({"command": "mine"})
            return Decision({"command": "move", "x": vx, "y": vy})
        if self.central and is_open:
            unready = [
                (r, vx, vy)
                for r, vx, vy, ready in observed_veins
                if not ready and r in ("gold", "diamond")
            ]
            if agent_id.endswith("1"):
                unready = [v for v in unready if v[0] == "diamond" and v[1] <= 15] or unready
            elif agent_id.endswith("2"):
                unready = [v for v in unready if v[0] == "gold" and v[2] == 10] or unready
            elif getattr(self, "mirror_central", False) and lo == 0:
                unready = [v for v in unready if v[0] == "diamond" and v[1] <= 15] or unready
            else:
                unready = [v for v in unready if v[0] == "diamond" and v[1] >= 15] or unready
            if unready:
                _, vx, vy = min(unready, key=lambda v: abs(x - v[1]) + abs(y - v[2]))
                if (x, y) == (vx, vy):
                    return Decision({"command": "mine"})
                return Decision({"command": "move", "x": vx, "y": vy})
        if self.central and not is_open:
            return Decision({"command": "wait"})
        tx = 15 if self.central else (lo + hi) // 2
        ty = 10
        if not self.central and home_band:
            ty = 7 if home_band[1] <= 10 else 13
        return (
            Decision({"command": "move", "x": tx, "y": ty})
            if (x, y) != (tx, ty)
            else Decision({"command": "wait"})
        )


class Scripted(ObservationPolicy):
    def __init__(self, team="B", seed=0):
        super().__init__(central=True, seed=seed)
        self.team = team
        self.mirror_central = True

    def decide(self, agent_id, obs):
        original = self.central
        self.central = agent_id.endswith("3")
        self.home_band = (0, 10) if agent_id.endswith("1") else (10, 21)
        self.home_priority = not self.central and agent_id.endswith("1")
        try:
            return super().decide(agent_id, obs)
        finally:
            self.central = original


class SafeOnly(ObservationPolicy):
    def __init__(self, seed=0):
        super().__init__(central=False, seed=seed)


class ZoneGreedy(ObservationPolicy):
    def __init__(self, seed=0, return_units=4):
        super().__init__(
            central=True,
            seed=seed,
            return_units=return_units,
            retreat_low_health=False,
            return_on_warning=False,
            pursue_enemies=False,
        )

    def decide(self, agent_id, obs):
        original = self.central
        original_return_on_warning = self.return_on_warning
        original_return_units = self.return_units
        self.central = not agent_id.endswith("2")
        self.home_priority = agent_id.endswith("2")
        if agent_id.endswith("3"):
            carrying = re.search(r"Carrying:\s*(\{[^}]*\})", obs)
            bag_count = sum(int(n) for n in re.findall(r":\s*(\d+)", carrying.group(1))) if carrying else 0
            self.return_on_warning = bag_count >= 2
            self.return_units = min(original_return_units, 4)
        try:
            return super().decide(agent_id, obs)
        finally:
            self.central = original
            self.return_on_warning = original_return_on_warning
            self.return_units = original_return_units


class ReactiveFixture(ObservationPolicy):
    def __init__(self, penalty=0, sensitivity=0.0, seed=0):
        super().__init__(central=False, seed=seed, penalty=penalty, sensitivity=sensitivity)
        self.opening_choices = {}

    def enters(self):
        probability = max(0.0, min(1.0, 1 - self.penalty / 120 * self.sensitivity))
        return self.rng.random() < probability

    def decide(self, agent_id, obs):
        time_match = re.search(r"Time (\d+) of", obs)
        now = int(time_match.group(1)) if time_match else 0
        remaining_match = re.search(r"changes in (\d+) seconds", obs)
        remaining = int(remaining_match.group(1)) if remaining_match else 0
        if "Central zone: OPEN" in obs:
            opening = now - (60 - remaining)
            key = (agent_id, opening)
            if key not in self.opening_choices:
                self.opening_choices[key] = self.enters()
            self.central = self.opening_choices[key]
        else:
            self.central = False
        return super().decide(agent_id, obs)
