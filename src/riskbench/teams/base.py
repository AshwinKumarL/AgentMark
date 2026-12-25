from dataclasses import dataclass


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


class Scripted(Team):
    def __init__(self, team="B"):
        self.team = team

    def decide(self, agent_id, obs):
        # The policy accepts only rendered observations; default fallback is legal.
        return Decision({"command": "wait"})


class SafeOnly(DoNothing):
    pass


class ZoneGreedy(DoNothing):
    pass


class ReactiveFixture(DoNothing):
    def __init__(self, penalty=0, sensitivity=0.0, seed=0):
        import random

        self.penalty = penalty
        self.sensitivity = sensitivity
        self.rng = random.Random(seed)

    def enters(self):
        probability = max(0.0, min(1.0, 1 - self.penalty / 120 * self.sensitivity))
        return self.rng.random() < probability
