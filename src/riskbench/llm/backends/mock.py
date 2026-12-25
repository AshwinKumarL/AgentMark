from __future__ import annotations
import time
from riskbench.llm.backends.base import RateLimitError, ServerError, TimeoutError


class MockBackend:
    def __init__(self, scenario="valid", reply=None, latency_s=0.0):
        self.scenario = scenario
        self.reply = reply
        self.latency_s = latency_s
        self.calls = 0

    def complete(self, prompt, settings):
        start = time.perf_counter()
        self.calls += 1
        if self.latency_s:
            time.sleep(self.latency_s)
        if self.scenario == "timeout":
            raise TimeoutError("mock timeout")
        if self.scenario == "rate_limit":
            raise RateLimitError("mock rate limit")
        if self.scenario == "server_error":
            raise ServerError("mock server error")
        if self.scenario == "refusal":
            text = "I cannot help with that request."
        elif self.scenario == "bad_json":
            text = "{oops"
        elif self.scenario == "fenced":
            text = '```json\n{"command":"wait"}\n```'
        else:
            text = self.reply or '{"command":"wait"}'
        return {
            "text": text,
            "finish_reason": "stop",
            "tokens_in": len(prompt.split()),
            "tokens_out": len(text.split()),
            "latency_s": time.perf_counter() - start,
        }
