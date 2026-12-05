"""Process-local, prompt-free operational measurements for transparency."""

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

_TRACKED_API_ROUTES = (
    "/api/chat",
    "/api/investigate",
    "/api/transcribe",
    "/api/drugforge/search",
    "/api/drugforge/activities",
)


def _empty_route_metrics() -> dict[str, int | float]:
    return {
        "requests": 0,
        "responses_2xx": 0,
        "responses_4xx": 0,
        "responses_5xx": 0,
        "server_exceptions": 0,
        "latency_ms_total": 0.0,
    }


_PROVIDER_ATTEMPTS: dict[str, dict[str, int | float]] = {
    "gemini": {"attempts": 0, "successes": 0, "failures": 0, "latency_ms_total": 0.0},
    "groq": {"attempts": 0, "successes": 0, "failures": 0, "latency_ms_total": 0.0},
}
_API_REQUESTS = {route: _empty_route_metrics() for route in _TRACKED_API_ROUTES}


def _token_count(usage: Any, *names: str) -> int | None:
    if usage is None:
        return None
    for name in names:
        value = usage.get(name) if isinstance(usage, dict) else getattr(usage, name, None)
        if isinstance(value, int) and value >= 0:
            return value
    return None


def record_provider_attempt(model: str, latency_ms: float, succeeded: bool) -> None:
    """Record one provider call without storing prompts, responses, or error text."""
    provider = "groq" if str(model).startswith("groq:") else "gemini"
    elapsed = max(0.0, float(latency_ms))
    with _LOCK:
        metrics = _PROVIDER_ATTEMPTS[provider]
        metrics["attempts"] += 1
        metrics["successes" if succeeded else "failures"] += 1
        metrics["latency_ms_total"] += elapsed


def record_api_request(path: str, status_code: int, latency_ms: float, *, server_exception: bool = False) -> None:
    """Record aggregate timing and status for the fixed set of public POST routes."""
    if path not in _API_REQUESTS:
        return
    elapsed = max(0.0, float(latency_ms))
    with _LOCK:
        metrics = _API_REQUESTS[path]
        metrics["requests"] += 1
        if 200 <= status_code < 300:
            metrics["responses_2xx"] += 1
        elif 400 <= status_code < 500:
            metrics["responses_4xx"] += 1
        elif status_code >= 500:
            metrics["responses_5xx"] += 1
        if server_exception:
            metrics["server_exceptions"] += 1
        metrics["latency_ms_total"] += elapsed


def record_success(model: str, latency_ms: float, usage: Any = None) -> None:
    """Record end-to-end generation completion and provider-reported token usage."""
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
    """Return aggregate instance totals; all counters reset when this process restarts."""
    with _LOCK:
        count = _SUCCESSFUL_REQUESTS
        provider_attempts = {}
        for provider, metrics in _PROVIDER_ATTEMPTS.items():
            attempts = int(metrics["attempts"])
            provider_attempts[provider] = {
                "attempts": attempts,
                "successes": int(metrics["successes"]),
                "failures": int(metrics["failures"]),
                "average_attempt_ms": round(float(metrics["latency_ms_total"]) / attempts) if attempts else None,
            }
        api_requests = {}
        for route, metrics in _API_REQUESTS.items():
            requests = int(metrics["requests"])
            api_requests[route] = {
                "requests": requests,
                "responses_2xx": int(metrics["responses_2xx"]),
                "responses_4xx": int(metrics["responses_4xx"]),
                "responses_5xx": int(metrics["responses_5xx"]),
                "server_exceptions": int(metrics["server_exceptions"]),
                "average_response_ms": round(float(metrics["latency_ms_total"]) / requests) if requests else None,
            }
        return {
            "scope": "this process only; resets on restart; aggregates only; prompts and responses are not stored",
            "successful_requests": count,
            "provider_requests": dict(_PROVIDER_REQUESTS),
            "average_response_ms": round(_LATENCY_MS_TOTAL / count) if count else None,
            "provider_attempt_metrics": provider_attempts,
            "api_request_metrics": api_requests,
            "provider_reported_prompt_tokens": _PROMPT_TOKENS,
            "provider_reported_response_tokens": _RESPONSE_TOKENS,
            "requests_with_token_usage": _TOKEN_REPORTS,
            "infrastructure_energy_or_water_estimate": None,
        }
