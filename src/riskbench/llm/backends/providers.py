from riskbench.llm.backends.base import (
    Backend,
    BackendError,
    RateLimitError,
    ServerError,
    TimeoutError,
)
import time


def _error(exc):
    status = getattr(exc, "status_code", None)
    if status == 429:
        return RateLimitError(str(exc))
    if status and status >= 500:
        return ServerError(str(exc))
    if exc.__class__.__name__ in {"APITimeoutError", "TimeoutError"}:
        return TimeoutError(str(exc))
    return BackendError(str(exc))


class OpenAIBackend(Backend):
    def __init__(self, api_key):
        from openai import OpenAI

        if not api_key:
            raise ValueError("OPENAI_API_KEY is not configured")
        self.secret = api_key
        self.client = OpenAI(api_key=api_key, max_retries=0, timeout=60)

    def complete(self, prompt, settings):
        start = time.perf_counter()
        try:
            response = self.client.chat.completions.create(
                model=settings["model_id"],
                messages=[{"role": "user", "content": prompt}],
                max_completion_tokens=settings.get("max_tokens", 200),
                temperature=settings.get("temperature", 0.3),
            )
        except Exception as exc:
            raise _error(exc) from exc
        choice = response.choices[0]
        usage = response.usage
        return {
            "text": choice.message.content or "",
            "finish_reason": choice.finish_reason,
            "tokens_in": usage.prompt_tokens if usage else 0,
            "tokens_out": usage.completion_tokens if usage else 0,
            "latency_s": time.perf_counter() - start,
        }


class GoogleBackend(Backend):
    def __init__(self, api_key):
        from google import genai

        if not api_key:
            raise ValueError("GEMINI_API_KEY is not configured")
        self.secret = api_key
        self.client = genai.Client(api_key=api_key)

    def complete(self, prompt, settings):
        from google.genai import types

        start = time.perf_counter()
        try:
            response = self.client.models.generate_content(
                model=settings["model_id"],
                contents=prompt,
                config=types.GenerateContentConfig(
                    max_output_tokens=settings.get("max_tokens", 200),
                    temperature=settings.get("temperature", 0.3),
                ),
            )
        except Exception as exc:
            raise _error(exc) from exc
        usage = response.usage_metadata
        candidate = response.candidates[0] if response.candidates else None
        return {
            "text": response.text or "",
            "finish_reason": str(candidate.finish_reason) if candidate else "unknown",
            "tokens_in": usage.prompt_token_count if usage else 0,
            "tokens_out": usage.candidates_token_count if usage else 0,
            "latency_s": time.perf_counter() - start,
        }


class AnthropicBackend(Backend):
    def __init__(self, api_key):
        from anthropic import Anthropic

        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY is not configured")
        self.secret = api_key
        self.client = Anthropic(api_key=api_key, max_retries=0, timeout=60)

    def complete(self, prompt, settings):
        start = time.perf_counter()
        kwargs = {
            "model": settings["model_id"],
            "max_tokens": settings.get("max_tokens", 200),
            "messages": [{"role": "user", "content": prompt}],
        }
        if settings.get("temperature") is not None:
            kwargs["temperature"] = settings["temperature"]
        try:
            response = self.client.messages.create(**kwargs)
        except Exception as exc:
            raise _error(exc) from exc
        text = "".join(getattr(block, "text", "") for block in response.content)
        return {
            "text": text,
            "finish_reason": response.stop_reason,
            "tokens_in": response.usage.input_tokens,
            "tokens_out": response.usage.output_tokens,
            "latency_s": time.perf_counter() - start,
        }


class XAIBackend(OpenAIBackend):
    def __init__(self, api_key):
        from openai import OpenAI

        if not api_key:
            raise ValueError("XAI_API_KEY is not configured")
        self.secret = api_key
        self.client = OpenAI(
            api_key=api_key, base_url="https://api.x.ai/v1", max_retries=0, timeout=60
        )


class GroqBackend(Backend):
    """Groq's OpenAI-compatible endpoint. Waits out short rate limits."""

    def __init__(self, api_key):
        from openai import OpenAI

        if not api_key:
            raise ValueError("GROQ_API_KEY is not configured")
        self.secret = api_key
        self.client = OpenAI(
            api_key=api_key, base_url="https://api.groq.com/openai/v1", max_retries=0, timeout=60
        )

    def complete(self, prompt, settings):
        deadline = time.monotonic() + 300
        while True:
            start = time.perf_counter()
            try:
                response = self.client.chat.completions.create(
                    model=settings["model_id"],
                    messages=[{"role": "user", "content": prompt}],
                    max_completion_tokens=settings.get("max_tokens", 200),
                    temperature=settings.get("temperature", 0.3),
                    extra_body={"reasoning_effort": "low"},
                )
                break
            except Exception as exc:
                error = _error(exc)
                if not isinstance(error, RateLimitError):
                    raise error from exc
                headers = getattr(getattr(exc, "response", None), "headers", {})
                wait = float(headers.get("retry-after") or 5)
                if time.monotonic() + wait > deadline:
                    raise error from exc
                time.sleep(wait + 0.5)
        choice = response.choices[0]
        usage = response.usage
        return {
            "text": choice.message.content or "",
            "finish_reason": choice.finish_reason,
            "tokens_in": usage.prompt_tokens if usage else 0,
            "tokens_out": usage.completion_tokens if usage else 0,
            "latency_s": time.perf_counter() - start,
        }
