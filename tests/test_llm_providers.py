from types import SimpleNamespace
from riskbench.llm.backends.providers import OpenAIBackend, GoogleBackend, AnthropicBackend, XAIBackend


def test_openai_and_xai_use_single_user_message_and_same_settings():
    seen = []
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="ok"), finish_reason="stop")],
        usage=SimpleNamespace(prompt_tokens=2, completion_tokens=1),
    )
    calls = SimpleNamespace(create=lambda **kwargs: (seen.append(kwargs), response)[1])
    client = SimpleNamespace(chat=SimpleNamespace(completions=calls))
    settings = {"model_id": "mock-model", "max_tokens": 200, "temperature": 0.3}
    for cls in (OpenAIBackend, XAIBackend):
        backend = cls.__new__(cls)
        backend.client = client
        backend.complete("canonical prompt", settings)
    assert len(seen) == 2
    assert all(call["messages"] == [{"role": "user", "content": "canonical prompt"}] for call in seen)
    assert all(call["max_completion_tokens"] == 200 and call["temperature"] == 0.3 for call in seen)


def test_google_uses_one_user_content_and_settings(monkeypatch):
    import sys
    from types import ModuleType
    seen = []

    class GenerateContentConfig:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    google = ModuleType("google")
    genai = ModuleType("google.genai")
    genai.types = SimpleNamespace(GenerateContentConfig=GenerateContentConfig)
    google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai)
    response = SimpleNamespace(
        text="ok", candidates=[SimpleNamespace(finish_reason="STOP")],
        usage_metadata=SimpleNamespace(prompt_token_count=2, candidates_token_count=1),
    )
    models = SimpleNamespace(generate_content=lambda **kwargs: (seen.append(kwargs), response)[1])
    backend = GoogleBackend.__new__(GoogleBackend)
    backend.client = SimpleNamespace(models=models)
    backend.complete("canonical prompt", {"model_id": "mock-model", "max_tokens": 200, "temperature": 0.3})
    assert seen[0]["contents"] == "canonical prompt"
    assert seen[0]["config"].max_output_tokens == 200
    assert seen[0]["config"].temperature == 0.3


def test_anthropic_uses_one_user_message_and_settings():
    seen = []
    response = SimpleNamespace(
        content=[SimpleNamespace(text="ok")], stop_reason="end_turn",
        usage=SimpleNamespace(input_tokens=2, output_tokens=1),
    )
    messages = SimpleNamespace(create=lambda **kwargs: (seen.append(kwargs), response)[1])
    backend = AnthropicBackend.__new__(AnthropicBackend)
    backend.client = SimpleNamespace(messages=messages)
    backend.complete("canonical prompt", {"model_id": "mock-model", "max_tokens": 200, "temperature": 0.3})
    assert seen[0]["messages"] == [{"role": "user", "content": "canonical prompt"}]
    assert seen[0]["max_tokens"] == 200 and seen[0]["temperature"] == 0.3
