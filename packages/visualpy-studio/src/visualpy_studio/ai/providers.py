"""Provider-agnostic AI client architecture supporting Gemini, OpenAI-compatible, Anthropic, and Ollama."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProviderPreset:
    id: str
    label: str
    default_model: str
    default_base_url: str
    requires_api_key: bool = True


PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    "gemini": ProviderPreset(
        id="gemini",
        label="Google Gemini API",
        default_model="gemini-2.5-flash",
        default_base_url="https://generativelanguage.googleapis.com/v1beta",
        requires_api_key=True,
    ),
    "openai_compatible": ProviderPreset(
        id="openai_compatible",
        label="OpenAI / OpenRouter / Groq / Mistral",
        default_model="gpt-4o-mini",
        default_base_url="https://api.openai.com/v1",
        requires_api_key=True,
    ),
    "anthropic": ProviderPreset(
        id="anthropic",
        label="Anthropic Claude API",
        default_model="claude-sonnet-5-6",
        default_base_url="https://api.anthropic.com",
        requires_api_key=True,
    ),
    "ollama": ProviderPreset(
        id="ollama",
        label="Ollama / LM Studio (Local, Free)",
        default_model="qwen2.5-coder:7b",
        default_base_url="http://localhost:11434/v1",
        requires_api_key=False,
    ),
}


@dataclass
class AISettings:
    """User-chosen AI provider configuration stored locally outside project repos."""

    provider: str = "gemini"
    model: str = "gemini-2.5-flash"
    base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    api_key: str = ""

    @property
    def is_ready(self) -> bool:
        preset = PROVIDER_PRESETS.get(self.provider)
        if preset and not preset.requires_api_key:
            return bool(self.base_url.strip() and self.model.strip())
        return bool(self.api_key.strip() and self.model.strip())

    def save(self, path: Path | None = None) -> Path:
        target = path or (Path.home() / ".config" / "visualpy" / "ai_settings.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")
        if os.name == "posix":
            target.chmod(0o600)
        return target

    @classmethod
    def load(cls, path: Path | None = None) -> AISettings:
        target = path or (Path.home() / ".config" / "visualpy" / "ai_settings.json")
        if not target.exists():
            return cls()
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            return cls(
                provider=str(raw.get("provider", "gemini")),
                model=str(raw.get("model", "gemini-2.5-flash")),
                base_url=str(
                    raw.get("base_url", "https://generativelanguage.googleapis.com/v1beta")
                ),
                api_key=str(raw.get("api_key", "")),
            )
        except (OSError, ValueError):
            return cls()


CustomAIHandler = Callable[[AISettings, str, str], str]
_CUSTOM_PROVIDERS: dict[str, CustomAIHandler] = {}


def register_custom_ai_provider(
    preset: ProviderPreset,
    handler: CustomAIHandler,
) -> None:
    """Allow Studio plugins to register additional AI providers dynamically."""
    PROVIDER_PRESETS[preset.id] = preset
    _CUSTOM_PROVIDERS[preset.id] = handler


VISUALPY_SYSTEM_PROMPT = (
    "You are the built-in VisualPy Studio AI coding assistant. "
    "VisualPy lets beginners build cross-platform Python desktop apps using `.vpy.json` forms "
    "and clean `Window` subclasses (`from visualpy import Window, on_event`). "
    "Controls are accessed as attributes on `self` (e.g. `self.txt_name.text`, "
    "`self.num_price.value`, `self.sld_discount.value`, `self.tbl_items.add_row([...])`) "
    "and events use `@on_event('<control_id>.<event>')`. Keep answers concise and beginner-friendly."
)


def query_ai_provider(
    settings: AISettings,
    user_prompt: str,
    project_context: str = "",
    timeout_sec: int = 120,
) -> str:
    """Send a single-turn contextual query to the user's configured AI provider."""
    full_user_msg = (
        f"{project_context}\n\nUser request:\n{user_prompt}" if project_context else user_prompt
    )

    if settings.provider in _CUSTOM_PROVIDERS:
        return _CUSTOM_PROVIDERS[settings.provider](settings, VISUALPY_SYSTEM_PROMPT, full_user_msg)

    if settings.provider == "gemini":
        return _call_gemini(settings, VISUALPY_SYSTEM_PROMPT, full_user_msg, timeout_sec)
    if settings.provider == "anthropic":
        return _call_anthropic(settings, VISUALPY_SYSTEM_PROMPT, full_user_msg, timeout_sec)
    return _call_openai_compatible(settings, VISUALPY_SYSTEM_PROMPT, full_user_msg, timeout_sec)


def _post_json(
    url: str, payload: dict[str, object], headers: dict[str, str], timeout: int
) -> dict[str, object]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Connection error: {exc.reason}") from exc


def _call_openai_compatible(
    settings: AISettings, system_prompt: str, user_msg: str, timeout: int
) -> str:
    url = settings.base_url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if settings.api_key.strip():
        headers["Authorization"] = f"Bearer {settings.api_key.strip()}"
    payload: dict[str, object] = {
        "model": settings.model.strip(),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.3,
    }
    data = _post_json(url, payload, headers, timeout)
    choices = data.get("choices", [])
    if isinstance(choices, list) and choices:
        msg = choices[0].get("message", {})
        return str(msg.get("content", "")).strip()
    return str(data)


def _call_gemini(settings: AISettings, system_prompt: str, user_msg: str, timeout: int) -> str:
    base = settings.base_url.rstrip("/")
    model = settings.model.strip()
    url = f"{base}/models/{model}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": settings.api_key.strip(),
    }
    payload: dict[str, object] = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_msg}]}],
    }
    data = _post_json(url, payload, headers, timeout)
    candidates = data.get("candidates", [])
    if isinstance(candidates, list) and candidates:
        parts = candidates[0].get("content", {}).get("parts", [])
        if isinstance(parts, list) and parts:
            return "".join(str(p.get("text", "")) for p in parts).strip()
    return str(data)


def _call_anthropic(settings: AISettings, system_prompt: str, user_msg: str, timeout: int) -> str:
    url = settings.base_url.rstrip("/") + "/v1/messages"
    headers = {
        "Content-Type": "application/json",
        "x-api-key": settings.api_key.strip(),
        "anthropic-version": "2023-06-01",
    }
    payload: dict[str, object] = {
        "model": settings.model.strip(),
        "max_tokens": 16000,  # Includes the tokens the model spends thinking
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_msg}],
    }
    data = _post_json(url, payload, headers, timeout)
    content = data.get("content", [])
    if isinstance(content, list):
        answer = "".join(str(block.get("text", "")) for block in content).strip()
        if answer:
            return answer
    return str(data)
