from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class LLMError(RuntimeError):
    """Raised when an optional LLM call fails."""


def load_env_file(path: str | Path = ".env") -> None:
    env_path = Path(path)
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip().lstrip("\ufeff")
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def chat_completion(
    messages: list[dict[str, str]],
    model: str | None = None,
    temperature: float = 0.0,
) -> str:
    load_env_file()
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    openrouter_key = os.getenv("OPENROUTER_API_KEY")

    # The assignment key is an OpenRouter key (sk-or-...) even when it is stored
    # under ANTHROPIC_API_KEY, so route by key prefix rather than variable name:
    # native Anthropic keys (sk-ant-...) hit api.anthropic.com, anything else
    # (OpenRouter sk-or-... proxy keys) hits openrouter.ai.
    if anthropic_key and anthropic_key.startswith("sk-ant-"):
        return _anthropic_chat(messages, model or os.getenv("ANTHROPIC_MODEL") or "claude-sonnet-4-6", temperature)
    for key in (openrouter_key, anthropic_key):
        if key:
            os.environ["OPENROUTER_API_KEY"] = key
            return _openrouter_chat(messages, model or os.getenv("OPENROUTER_MODEL") or "~anthropic/claude-sonnet-latest", temperature)
    raise LLMError("Set ANTHROPIC_API_KEY or OPENROUTER_API_KEY in .env or the environment.")


def extract_json(text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return json.loads(match.group(1))
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return json.loads(text[start : end + 1])
    raise LLMError("LLM response did not contain valid JSON.")


def _openrouter_chat(messages: list[dict[str, str]], model: str, temperature: float) -> str:
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
    }
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/local/learning-curriculum-builder",
            "X-Title": "Learning Curriculum Builder",
        },
        method="POST",
    )
    return _request_json_text(request, ["choices", 0, "message", "content"])


def _anthropic_chat(messages: list[dict[str, str]], model: str, temperature: float) -> str:
    system = ""
    user_messages: list[dict[str, str]] = []
    for message in messages:
        if message["role"] == "system":
            system = message["content"]
        else:
            user_messages.append(message)
    payload = {
        "model": model,
        "max_tokens": 1800,
        "temperature": temperature,
        "system": system,
        "messages": user_messages,
    }
    request = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    return _request_json_text(request, ["content", 0, "text"])


def _request_json_text(request: urllib.request.Request, path: list[str | int]) -> str:
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise LLMError(f"LLM API returned HTTP {exc.code}: {body[:500]}") from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"LLM API request failed: {exc}") from exc

    current: Any = payload
    try:
        for item in path:
            current = current[item]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"Unexpected LLM API response shape: {payload}") from exc
    if not isinstance(current, str):
        raise LLMError("Unexpected LLM API response content type.")
    return current
