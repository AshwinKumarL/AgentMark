from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from threading import Lock
import time
from riskbench.bridge.commands import parse_reply, CommandError
from riskbench.llm.backends.base import RateLimitError, ServerError, BackendError


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class Limits:
    max_total_tokens: int
    max_calls: int


class SpendingGuard:
    """Atomic call and token totals, optionally shared across worker processes."""

    def __init__(self, limits, state=None, lock=None):
        self.limits = limits
        self.state = state if state is not None else {"calls": 0, "tokens": 0}
        self.lock = lock if lock is not None else Lock()

    @property
    def calls(self):
        with self.lock:
            return int(self.state["calls"])

    @property
    def tokens(self):
        with self.lock:
            return int(self.state["tokens"])

    def begin(self):
        with self.lock:
            if self.state["calls"] >= self.limits.max_calls:
                raise BudgetExceeded("configured LLM call limit reached")
            if self.state["tokens"] >= self.limits.max_total_tokens:
                raise BudgetExceeded("configured LLM token limit reached")
            self.state["calls"] += 1

    def add_tokens(self, n):
        with self.lock:
            total = int(self.state["tokens"]) + int(n)
            self.state["tokens"] = total
            if total > self.limits.max_total_tokens:
                raise BudgetExceeded("configured token limit reached")


class LLMTeam:
    def __init__(
        self,
        backend,
        provider,
        settings,
        limits,
        concurrency=1,
        backoff_base_s=0.1,
        max_transport_retries=3,
        spending_state=None,
        spending_lock=None,
    ):
        from threading import BoundedSemaphore

        self.backend = backend
        self.provider = provider
        self.settings = dict(settings)
        self._secrets = tuple(
            secret for secret in (getattr(backend, "secret", None),) if secret
        )
        self.guard = SpendingGuard(limits, spending_state, spending_lock)
        self.semaphore = BoundedSemaphore(concurrency)
        self.calls = []
        self.backoff_base_s = backoff_base_s
        self.max_transport_retries = max_transport_retries

    def decide(self, agent_id, observation, prompt, width, height, agent_ids):
        attempts = 0
        raw = ""
        result = None
        error = ""
        valid = False
        parsed = {"command": "wait"}
        total_tokens_in = 0
        total_tokens_out = 0
        budget_error = None
        start = time.perf_counter()
        max_attempts = max(2, self.max_transport_retries + 1)
        for attempt in range(max_attempts):
            attempts = attempt
            self.guard.begin()
            start = time.perf_counter()
            try:
                with self.semaphore:
                    result = self.backend.complete(prompt, self.settings)
                raw = result["text"]
                total_tokens_in += int(result.get("tokens_in", 0))
                total_tokens_out += int(result.get("tokens_out", 0))
                try:
                    self.guard.add_tokens(result.get("tokens_in", 0) + result.get("tokens_out", 0))
                except BudgetExceeded as exc:
                    error = type(exc).__name__
                    budget_error = exc
                    break
                parsed = parse_reply(raw, width, height, agent_ids)
                valid = True
                error = ""
                break
            except CommandError as exc:
                error = exc.cause
                if attempt >= 1:
                    break
            except (RateLimitError, ServerError, BackendError) as exc:
                error = type(exc).__name__
                if (
                    not isinstance(exc, (RateLimitError, ServerError))
                    or attempt >= self.max_transport_retries
                ):
                    break
                time.sleep(self.backoff_base_s * (2**attempt))
            except BudgetExceeded:
                raise
            except Exception as exc:
                # Keep exception text out of logs: SDK errors can contain secrets.
                error = type(exc).__name__
                break
        def redact(value):
            value = str(value)
            for secret in self._secrets:
                value = value.replace(secret, "[REDACTED]")
            return value

        record = {
            "time": observation.get("time", 0) if isinstance(observation, dict) else 0,
            "agent": agent_id,
            "provider": self.provider,
            "model_id": self.settings.get("model_id"),
            "settings": {
                key: (
                    "[REDACTED]"
                    if key.lower() in {"api_key", "secret", "access_token", "authorization"}
                    else value
                )
                for key, value in self.settings.items()
            },
            "prompt": redact(prompt),
            "raw_reply": redact(raw),
            "parsed_command": parsed,
            "valid": valid,
            "invalid_cause": error,
            "retries": attempts,
            "finish_reason": result.get("finish_reason") if result else "error",
            "tokens_in": total_tokens_in,
            "tokens_out": total_tokens_out,
            "latency_s": result.get("latency_s", time.perf_counter() - start)
            if result
            else time.perf_counter() - start,
        }
        self.calls.append(record)
        if budget_error is not None:
            raise budget_error
        return parsed

    def decide_many(self, requests):
        with ThreadPoolExecutor(max_workers=len(requests) or 1) as pool:
            futures = [pool.submit(self.decide, **request) for request in requests]
            return [future.result() for future in futures]
