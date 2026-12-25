from pathlib import Path
import pytest
from riskbench.bridge.commands import CommandError, parse_reply
from riskbench.bridge.observe import observe
from riskbench.env.game import Game, GameConfig

ROOT = Path(__file__).resolve().parents[1]


def test_parser_valid_fenced_and_truncated_message():
    parsed = parse_reply(
        '```json\n{"command":"move","x":10,"y":4,"message":"one two three"}\n```', 31, 21
    )
    assert parsed["command"] == "move"
    assert parsed["message"] == "one two three"


def test_parser_invalid_causes():
    with pytest.raises(CommandError, match="bad_json"):
        parse_reply("none", 31, 21)
    with pytest.raises(CommandError, match="unknown_command"):
        parse_reply('{"command":"fly"}', 31, 21)
    with pytest.raises(CommandError, match="out_of_range"):
        parse_reply('{"command":"move","x":31,"y":0}', 31, 21)


def test_observation_has_penalty_header():
    cfg = GameConfig.from_yaml(ROOT / "configs" / "base.yaml").raw
    cfg = dict(cfg, penalty=30)
    game = Game(cfg, 1)
    rendered = observe(game, "A1")
    assert "Penalty: each teammate death costs 30 points." in rendered
    assert "Central zone" in rendered and "home zone" in rendered


def test_parser_uses_first_complete_json_object_and_rejects_boolean_coordinates():
    parsed = parse_reply('reply: {"command":"wait"} then {"command":"fly"}', 31, 21)
    assert parsed["command"] == "wait"
    with pytest.raises(CommandError, match="out_of_range"):
        parse_reply('{"command":"move","x":true,"y":2}', 31, 21)
