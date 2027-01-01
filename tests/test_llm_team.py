import threading
import time
import pytest
from riskbench.llm.team import LLMTeam, Limits, BudgetExceeded, ProviderUnavailable
from riskbench.llm.backends.mock import MockBackend
from riskbench.llm.backends.base import RateLimitError
import riskbench.llm.team as llm_team_module


def make_team(backend, max_calls=20, max_tokens=10000, concurrency=2):
    return LLMTeam(
        backend,
        "mock",
        {"model_id": "mock-1", "max_tokens": 200, "temperature": 0.3, "reasoning": "off"},
        Limits(max_tokens, max_calls),
        concurrency=concurrency,
        backoff_base_s=0,
    )


def request(i):
    return {
        "agent_id": f"A{i}",
        "observation": "time",
        "prompt": "choose wait",
        "width": 31,
        "height": 21,
        "agent_ids": ["A1", "A2"],
    }


def test_llm_team_valid_bad_and_fenced_logged():
    valid = make_team(MockBackend("fenced"))
    assert valid.decide(**request(1))["command"] == "wait"
    bad = make_team(MockBackend("bad_json"))
    assert bad.decide(**request(1))["command"] == "wait"
    assert (
        bad.guard.calls == 2
        and bad.calls[0]["invalid_cause"] == "bad_json"
        and bad.calls[0]["retries"] == 1
    )
    assert bad.calls[0]["tokens_in"] + bad.calls[0]["tokens_out"] == bad.guard.tokens


def test_model_refusal_counts_as_wait():
    team = make_team(MockBackend("refusal"))
    assert team.decide(**request(1))["command"] == "wait"
    assert team.calls[0]["valid"] is False


@pytest.mark.parametrize("scenario", ["timeout", "rate_limit", "server_error"])
def test_provider_failure_is_never_turned_into_a_move(scenario):
    team = make_team(MockBackend(scenario))
    with pytest.raises(ProviderUnavailable):
        team.decide(**request(1))
    assert team.calls[0]["valid"] is False
    assert team.calls[0]["transport_failures"] == team.guard.calls == 4


def test_non_retryable_provider_error_stops_at_once_without_leaking_text():
    class BadKey:
        def complete(self, prompt, settings):
            raise RuntimeError("key sk-secret rejected")

    team = make_team(BadKey())
    with pytest.raises(ProviderUnavailable) as caught:
        team.decide(**request(1))
    assert team.guard.calls == 1
    assert "sk-secret" not in str(caught.value) + str(team.calls)


def test_invalid_reply_still_gets_its_retry_after_a_rate_limit():
    replies = [RateLimitError("429"), "{oops", '{"command":"mine"}']

    class Sequence:
        def complete(self, prompt, settings):
            reply = replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return {"text": reply, "finish_reason": "stop", "tokens_in": 1, "tokens_out": 1}

    team = make_team(Sequence())
    assert team.decide(**request(1), time_s=35)["command"] == "mine"
    call = team.calls[0]
    assert (call["time"], call["valid"], call["retries"], call["transport_failures"]) == (35, True, 2, 1)
    assert call["failed_replies"] == [
        {"cause": "bad_json", "raw_reply": "{oops", "finish_reason": "stop"}
    ]


def test_spending_guard_stops_calls():
    team = make_team(MockBackend(), max_calls=1)
    team.decide(**request(1))
    with pytest.raises(BudgetExceeded):
        team.decide(**request(2))


def test_concurrency_limit_is_respected():
    class CounterBackend:
        def __init__(self):
            self.active = 0
            self.high = 0
            self.lock = threading.Lock()

        def complete(self, prompt, settings):
            with self.lock:
                self.active += 1
                self.high = max(self.high, self.active)
            time.sleep(0.02)
            with self.lock:
                self.active -= 1
            return {
                "text": '{\\"command\\":\\"wait\\"}',
                "finish_reason": "stop",
                "tokens_in": 1,
                "tokens_out": 1,
                "latency_s": 0.02,
            }

    backend = CounterBackend()
    team = make_team(backend, concurrency=2)
    team.decide_many([request(i) for i in range(1, 5)])
    assert backend.high == 2


def test_429_backoff_grows_and_retry_can_succeed(monkeypatch):
    class Flaky:
        def __init__(self):
            self.calls = 0

        def complete(self, prompt, settings):
            self.calls += 1
            if self.calls < 3:
                raise RateLimitError("429")
            return {
                "text": '{"command":"wait"}',
                "finish_reason": "stop",
                "tokens_in": 1,
                "tokens_out": 1,
                "latency_s": 0,
            }

    delays = []
    monkeypatch.setattr(llm_team_module.time, "sleep", delays.append)
    backend = Flaky()
    team = LLMTeam(backend, "mock", {"model_id": "m"}, Limits(100, 10), backoff_base_s=0.1)
    assert team.decide(**request(1))["command"] == "wait"
    assert delays == [0.1, 0.2]


def test_spending_guard_is_shared_and_token_limit_is_a_hard_stop():
    from riskbench.llm.team import SpendingGuard

    shared = {"calls": 0, "tokens": 0}
    lock = threading.Lock()
    first = SpendingGuard(Limits(5, 2), shared, lock)
    second = SpendingGuard(Limits(5, 2), shared, lock)
    first.begin()
    first.add_tokens(4)
    with pytest.raises(BudgetExceeded, match="token limit"):
        second.add_tokens(2)
    assert second.tokens == 6
    call_shared = {"calls": 0, "tokens": 0}
    call_limit = SpendingGuard(Limits(100, 1), call_shared, lock)
    call_limit.begin()
    with pytest.raises(BudgetExceeded, match="call limit"):
        SpendingGuard(Limits(100, 1), call_shared, lock).begin()


def test_budget_exceeded_from_completion_is_not_swallowed():
    class TooManyTokens:
        def complete(self, prompt, settings):
            return {
                "text": '{"command":"wait"}', "finish_reason": "stop",
                "tokens_in": 4, "tokens_out": 2, "latency_s": 0.0,
            }

    team = make_team(TooManyTokens(), max_tokens=5)
    with pytest.raises(BudgetExceeded, match="token limit"):
        team.decide(**request(1))
    assert len(team.calls) == 1
    assert team.calls[0]["invalid_cause"] == "BudgetExceeded"


def test_provider_secret_is_redacted_from_prompt_and_raw_reply():
    class EchoBackend:
        secret = "sk-test-secret"

        def complete(self, prompt, settings):
            return {
                "text": '{"command":"wait"} sk-test-secret', "finish_reason": "stop",
                "tokens_in": 1, "tokens_out": 1, "latency_s": 0.0,
            }

    team = make_team(EchoBackend())
    request_data = request(1)
    request_data["prompt"] = "prompt containing sk-test-secret"
    team.decide(**request_data)
    assert "sk-test-secret" not in team.calls[0]["prompt"]
    assert "sk-test-secret" not in team.calls[0]["raw_reply"]
    assert "[REDACTED]" in team.calls[0]["prompt"]
