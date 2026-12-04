"""Optional Groq API fallback with a lightweight model-access preflight."""

from __future__ import annotations

import json
import logging
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .config import GROQ_API_KEY, GROQ_MODEL

_BASE_URL = "https://api.groq.com/openai/v1"
_LOGGER = logging.getLogger(__name__)


class GroqUnavailable(RuntimeError):
    pass


def _text_from_contents(contents) -> str | None:
    if isinstance(contents, str):
        return contents
    if not isinstance(contents, list):
        return str(contents)
    blocks = []
    for item in contents:
        if isinstance(item, str):
            blocks.append(item)
            continue
        role = getattr(item, "role", "user")
        parts = getattr(item, "parts", None)
        if parts is None:
            return None
        pieces = []
        for part in parts:
            text = getattr(part, "text", None)
            if text is None:
                return None
            pieces.append(str(text))
        if pieces:
            blocks.append(f"[{role}] " + "\n".join(pieces))
    return "\n\n".join(blocks)


def _request(path: str, *, method: str = "GET", payload: dict | None = None) -> dict:
    if not GROQ_API_KEY:
        raise GroqUnavailable("Groq API key is not configured.")
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        _BASE_URL + path,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=12) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise GroqUnavailable(f"Groq API request failed: {exc}") from exc


def model_available() -> bool:
    """Check configured key and model access before sending a user prompt."""
    if not GROQ_API_KEY:
        return False
    try:
        result = _request("/models")
        available = [str(item.get("id", "")) for item in result.get("data", []) if isinstance(item, dict)]
        matched = GROQ_MODEL in available
        if not matched:
            _LOGGER.warning("Groq preflight miss: requested=%s count=%s sample=%s", GROQ_MODEL, len(available), available[:8])
        return matched
    except Exception as exc:
        _LOGGER.warning("Groq preflight failed: type=%s detail=%s", type(exc).__name__, str(exc)[:160])
        return False

def generate_content(contents, config=None):
    prompt = _text_from_contents(contents)
    if prompt is None:
        raise GroqUnavailable("Groq text fallback cannot process audio or binary content.")
    # Preflight checks model access; the actual completion still retries on errors
    # because provider capacity can change between the check and generation.
    if not model_available():
        raise GroqUnavailable(f"Configured Groq model {GROQ_MODEL} is not currently available.")
    instructions = getattr(config, "system_instruction", None) if config is not None else None
    if isinstance(instructions, list):
        instructions = "\n".join(str(item) for item in instructions)
    messages = []
    if instructions:
        messages.append({"role": "system", "content": str(instructions)})
    messages.append({"role": "user", "content": prompt})
    payload = {"model": GROQ_MODEL, "messages": messages, "temperature": 0.2}
    if getattr(config, "response_mime_type", None) == "application/json":
        payload["response_format"] = {"type": "json_object"}
    result = _request("/chat/completions", method="POST", payload=payload)
    answer = result["choices"][0]["message"]["content"]
    if not answer:
        raise GroqUnavailable("Groq returned an empty response.")
    usage = result.get("usage") or {}
    usage_metadata = SimpleNamespace(
        prompt_token_count=usage.get("prompt_tokens"),
        candidates_token_count=usage.get("completion_tokens"),
    )
    return SimpleNamespace(text=answer, usage_metadata=usage_metadata), f"groq:{GROQ_MODEL}"
