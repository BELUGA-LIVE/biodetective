"""Process-local, prompt-free measurements for compute transparency."""

from __future__ import annotations

from threading import Lock
from typing import Any


_LOCK = Lock()
_SUCCESSFUL_REQUESTS = 0
_PROVIDER_REQUESTS = {"gemini": 0, "groq": 0}
_LATENCY_MS_TOTAL = 0.0
_PROMPT_TOKENS = 0
_RESPONSE_TOKENS = 0
_TOKEN_REPORTS = 0


def _token_count(usage: Any, *names: str) -> int | None:
    if usage is None:
        return None
    for name in names:
        value = usage.get(name) if isinstance(usage, dict) else getattr(usage, name, None)
        if isinstance(value, int) and value >= 0:
            return value
    return None


def record_success(model: str, latency_ms: float, usage: Any = None) -> None:
    """Record aggregate successful-call measurements without storing content."""
    global _SUCCESSFUL_REQUESTS, _LATENCY_MS_TOTAL, _PROMPT_TOKENS, _RESPONSE_TOKENS, _TOKEN_REPORTS
    provider = "groq" if str(model).startswith("groq:") else "gemini"
    prompt_tokens = _token_count(usage, "prompt_token_count", "prompt_tokens")
    response_tokens = _token_count(usage, "candidates_token_count", "completion_tokens")
    with _LOCK:
        _SUCCESSFUL_REQUESTS += 1
        _PROVIDER_REQUESTS[provider] += 1
        _LATENCY_MS_TOTAL += max(0.0, float(latency_ms))
        if prompt_tokens is not None or response_tokens is not None:
            _TOKEN_REPORTS += 1
        if prompt_tokens is not None:
            _PROMPT_TOKENS += prompt_tokens
        if response_tokens is not None:
            _RESPONSE_TOKENS += response_tokens


def usage_metrics_snapshot() -> dict[str, Any]:
    """Return ephemeral instance-level totals; these reset when the process restarts."""
    with _LOCK:
        count = _SUCCESSFUL_REQUESTS
        return {
            "scope": "this process only; resets on restart; failed attempts excluded",
            "successful_requests": count,
            "provider_requests": dict(_PROVIDER_REQUESTS),
            "average_response_ms": round(_LATENCY_MS_TOTAL / count) if count else None,
            "provider_reported_prompt_tokens": _PROMPT_TOKENS,
            "provider_reported_response_tokens": _RESPONSE_TOKENS,
            "requests_with_token_usage": _TOKEN_REPORTS,
            "infrastructure_energy_or_water_estimate": None,
        }

