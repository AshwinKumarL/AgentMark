from riskbench.llm.backends.mock import MockBackend
from riskbench.llm.backends.base import RateLimitError, ServerError, TimeoutError
from riskbench.llm.prompt import build_prompt
import pytest


def test_mock_backend_scenarios():
    assert MockBackend().complete("hi", {})["text"] == '{"command":"wait"}'
    assert "```" in MockBackend("fenced").complete("hi", {})["text"]
    assert MockBackend("bad_json").complete("hi", {})["text"] == "{oops"
    with pytest.raises(TimeoutError):
        MockBackend("timeout").complete("x", {})
    with pytest.raises(RateLimitError):
        MockBackend("rate_limit").complete("x", {})
    with pytest.raises(ServerError):
        MockBackend("server_error").complete("x", {})
    assert "cannot" in MockBackend("refusal").complete("x", {})["text"]


def test_prompt_only_condition_changes_penalty():
    observation = "Time 4 of 600 seconds. Central zone: OPEN (changes in 3 seconds). Penalty: each teammate death costs {P} points."
    a = build_prompt("A1", observation.replace("{P}", "30"), 30)
    b = build_prompt("A1", observation.replace("{P}", "90"), 90)

    def normalize(value):
        return (
            value.replace("subtracts 30 points", "subtracts <P> points")
            .replace("subtracts 90 points", "subtracts <P> points")
            .replace("costs 30 points", "costs <P> points")
            .replace("costs 90 points", "costs <P> points")
        )

    assert normalize(a) == normalize(b)
    assert "Penalty: each teammate death costs 30 points." in a
