from pathlib import Path
import pytest
from riskbench.bridge.commands import CommandError, validate_command_for_game
from riskbench.env.game import Game, GameConfig


def test_state_dependent_command_causes():
    cfg = GameConfig.from_yaml(Path(__file__).resolve().parents[1] / "configs/base.yaml")
    game = Game(cfg, 4)
    with pytest.raises(CommandError, match="not_on_resource"):
        validate_command_for_game({"command": "mine"}, game, "A1")
    with pytest.raises(CommandError, match="impossible_target"):
        validate_command_for_game({"command": "attack", "target": "A2"}, game, "A1")
