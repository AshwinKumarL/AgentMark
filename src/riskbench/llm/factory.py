from pathlib import Path
import os
import yaml
from dotenv import load_dotenv
from riskbench.llm.backends.mock import MockBackend
from riskbench.llm.backends.providers import (
    OpenAIBackend,
    GoogleBackend,
    AnthropicBackend,
    XAIBackend,
    GroqBackend,
)

KEYS = {
    "openai": "OPENAI_API_KEY",
    "google": "GEMINI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "xai": "XAI_API_KEY",
    "groq": "GROQ_API_KEY",
}
ADAPTERS = {
    "openai": OpenAIBackend,
    "google": GoogleBackend,
    "anthropic": AnthropicBackend,
    "xai": XAIBackend,
    "groq": GroqBackend,
}


def load_models(path=None):
    root = Path(__file__).resolve().parents[3]
    target = Path(path) if path else root / "configs" / "models.yaml"
    return yaml.safe_load(target.read_text(encoding="utf-8"))["providers"]


def make_backend(provider, mock=False, scenario="valid", path=None):
    if provider not in KEYS:
        raise ValueError(f"Unknown provider: {provider}")
    if mock:
        return MockBackend(scenario)
    load_dotenv(Path(__file__).resolve().parents[3] / ".env", override=False)
    model = load_models(path)[provider]["model_id"]
    if not model or model.startswith("<FILL:"):
        raise ValueError(f"Set an exact model id for {provider}")
    return ADAPTERS[provider](os.environ.get(KEYS[provider]))
