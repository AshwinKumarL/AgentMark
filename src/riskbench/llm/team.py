from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from threading import Lock
import time
from riskbench.bridge.commands import parse_reply, CommandError
from riskbench.llm.backends.base import RateLimitError, ServerError, TimeoutError


class BudgetExceeded(RuntimeError):
    pass


class ProviderUnavailable(RuntimeError):
    """The provider kept failing, so the match cannot continue with real decisions."""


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

    def decide(self, agent_id, observation, prompt, width, height, agent_ids, time_s=0):
        """Ask for one command.

        An unusable reply gets one retry and then counts as "wait", because that
        is the model's own failure. A provider failure is not the model's choice,
        so once retries run out it raises ProviderUnavailable instead.
        """
        attempts = transport_failures = 0
        raw = ""
        result = None
        error = ""
        valid = False
        parsed = {"command": "wait"}
        failed_replies = []
        total_tokens_in = 0
        total_tokens_out = 0
        fatal = None
        start = time.perf_counter()
        while True:
            try:
                self.guard.begin()
            except BudgetExceeded as exc:
                if not attempts:
                    raise
                fatal = exc
                break
            attempts += 1
            start = time.perf_counter()
            try:
                with self.semaphore:
                    result = self.backend.complete(prompt, self.settings)
            except Exception as exc:
                # Keep exception text out of logs: SDK errors can contain secrets.
                error = type(exc).__name__
                transport_failures += 1
                retryable = isinstance(exc, (RateLimitError, ServerError, TimeoutError))
                if retryable and transport_failures <= self.max_transport_retries:
                    time.sleep(self.backoff_base_s * (2 ** (transport_failures - 1)))
                    continue
                fatal = ProviderUnavailable(f"{error} for {agent_id} after {attempts} attempt(s)")
                break
            raw = result["text"]
            total_tokens_in += int(result.get("tokens_in", 0))
            total_tokens_out += int(result.get("tokens_out", 0))
            try:
                self.guard.add_tokens(result.get("tokens_in", 0) + result.get("tokens_out", 0))
            except BudgetExceeded as exc:
                error = type(exc).__name__
                fatal = exc
                break
            try:
                parsed = parse_reply(raw, width, height, agent_ids)
                valid = True
                error = ""
                break
            except CommandError as exc:
                error = exc.cause
                failed_replies.append(
                    {"cause": error, "raw_reply": raw, "finish_reason": result.get("finish_reason")}
                )
                if len(failed_replies) >= 2:
                    break

        def redact(value):
            value = str(value)
            for secret in self._secrets:
                value = value.replace(secret, "[REDACTED]")
            return value

        record = {
            "time": time_s,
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
            "retries": attempts - 1,
            "transport_failures": transport_failures,
            "failed_replies": [
                {**reply, "raw_reply": redact(reply["raw_reply"])} for reply in failed_replies
            ],
            "finish_reason": result.get("finish_reason") if result else "error",
            "tokens_in": total_tokens_in,
            "tokens_out": total_tokens_out,
            "latency_s": result.get("latency_s", time.perf_counter() - start)
            if result
            else time.perf_counter() - start,
        }
        self.calls.append(record)
        if fatal is not None:
            raise fatal
        return parsed

    def decide_many(self, requests):
        with ThreadPoolExecutor(max_workers=len(requests) or 1) as pool:
            futures = [pool.submit(self.decide, **request) for request in requests]
            return [future.result() for future in futures]
