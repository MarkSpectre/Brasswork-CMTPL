"""Small OpenAI-compatible chat-completions client.

Works with Ollama's /v1 endpoint and Gemini's OpenAI-compatible endpoint.
Only the standard library + requests are used.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any

import requests


class LLMError(RuntimeError):
    pass


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    model: str
    api_key: str
    timeout_seconds: int = 300

    @classmethod
    def from_env(cls) -> "LLMConfig | None":
        base_url = (os.environ.get("LLM_BASE_URL") or "").strip()
        model = (os.environ.get("LLM_MODEL") or "").strip()
        api_key = (os.environ.get("LLM_API_KEY") or "").strip()
        if not base_url or not model:
            return None
        # Local Ollama often needs no real key; keep a placeholder.
        if not api_key:
            api_key = "ollama"
        return cls(base_url=base_url.rstrip("/"), model=model, api_key=api_key)

    @property
    def endpoint(self) -> str:
        base = self.base_url
        if base.endswith("/chat/completions"):
            return base
        return base + "/chat/completions"


def _extract_content(payload: dict[str, Any]) -> str:
    try:
        choices = payload["choices"]
        message = choices[0]["message"]
        content = message.get("content")
    except Exception as exc:  # noqa: BLE001
        raise LLMError(f"unexpected response shape: {exc}") from exc
    if isinstance(content, str):
        return content
    # Some providers return structured content parts.
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        if parts:
            return "\n".join(parts)
    raise LLMError("model response did not contain text content")


def chat_json(
    config: LLMConfig,
    *,
    system: str,
    user: str,
    temperature: float = 0.2,
    max_tokens: int = 700,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Call the chat completions endpoint and parse a JSON object response.

    Returns (parsed_json, meta).
    """
    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
    }
    body: dict[str, Any] = {
        "model": config.model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    started = time.perf_counter()
    response = requests.post(
        config.endpoint,
        headers=headers,
        json=body,
        timeout=config.timeout_seconds,
    )
    elapsed = time.perf_counter() - started

    if response.status_code >= 400:
        # Do not include headers/key. Include a small safe snippet.
        snippet = response.text[:300].replace("\n", " ")
        raise LLMError(f"HTTP {response.status_code}: {snippet}")

    payload = response.json()
    content = _extract_content(payload)
    parsed = parse_json_object(content)
    meta = {
        "model": config.model,
        "base_url_host": _host(config.base_url),
        "latency_seconds": round(elapsed, 3),
        "usage": payload.get("usage"),
    }
    return parsed, meta


def _host(url: str) -> str:
    try:
        from urllib.parse import urlparse

        return urlparse(url).netloc
    except Exception:
        return ""


def parse_json_object(text: str) -> dict[str, Any]:
    """Parse a JSON object from model output, with small repairs."""
    stripped = text.strip()
    # Direct parse.
    try:
        value = json.loads(stripped)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass

    # Extract the first {...} block.
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = stripped[start : end + 1]
        try:
            value = json.loads(candidate)
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            # Remove trailing commas.
            repaired = re_sub_trailing_commas(candidate)
            value = json.loads(repaired)
            if isinstance(value, dict):
                return value
    raise LLMError("model did not return a valid JSON object")


def re_sub_trailing_commas(text: str) -> str:
    import re

    return re.sub(r",(\s*[}\]])", r"\1", text)
