"""Server-side adapter for the Gemini API."""

from __future__ import annotations

import json
import logging
import re
import time
from threading import Lock
from typing import Any

from google import genai
from google.genai import types
from google.genai.errors import APIError

from .config import GEMINI_API_KEY, GEMINI_MODEL, GROQ_API_KEY
from .groq_ai import GroqUnavailable, generate_content as groq_generate_content
from .usage_metrics import record_provider_attempt, record_success


MODEL_OPTIONS = [
    {"id": "gemini-3.8-flash", "label": "Gemini 3.8 Flash", "description": "Strong reasoning · complex research tasks"},
    {"id": "gemini-3.6-flash", "label": "Gemini 3.6 Flash", "description": "Balanced · everyday research tasks"},
    {"id": "gemini-3.5-flash-lite", "label": "Gemini 3.5 Flash-Lite", "description": "Fast and cost-efficient · high-throughput tasks"},
    {"id": "gemini-3.1-flash-lite", "label": "Gemini 3.1 Flash-Lite", "description": "Lightweight · shorter tasks"},
]
ALLOWED_MODELS = {item["id"] for item in MODEL_OPTIONS}
ALLOWED_REASONING = {"low", "medium", "high"}
_CAPACITY_FALLBACKS = {
    "gemini-3.8-flash": ["gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
    "gemini-3.6-flash": ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
    "gemini-3.5-flash-lite": ["gemini-3.1-flash-lite"],
    "gemini-3.1-flash-lite": [],
}


class AIConfigurationError(RuntimeError):
    pass


class AIProviderError(RuntimeError):
    pass


_CLIENT: genai.Client | None = None
_CLIENT_LOCK = Lock()
_LOGGER = logging.getLogger(__name__)


def client() -> genai.Client:
    global _CLIENT
    if not GEMINI_API_KEY:
        raise AIConfigurationError(
            "Gemini is not configured. Create a Gemini API key in Google AI Studio, add GEMINI_API_KEY to the project .env.local file, and restart BioDetective."
        )
    if _CLIENT is None:
        with _CLIENT_LOCK:
            if _CLIENT is None:
                _CLIENT = genai.Client(api_key=GEMINI_API_KEY)
    return _CLIENT


def _model(value: str) -> str:
    return value if value in ALLOWED_MODELS else GEMINI_MODEL if GEMINI_MODEL in ALLOWED_MODELS else "gemini-3.8-flash"


def _reasoning(value: str) -> str:
    return value if value in ALLOWED_REASONING else "medium"


def _contents(value: Any) -> Any:
    """Map chat history into Gemini's user/model turn format."""
    if isinstance(value, str):
        return value
    if not isinstance(value, list):
        return str(value)
    messages = []
    for item in value:
        if not isinstance(item, dict):
            continue
        role = "model" if item.get("role") == "assistant" else "user"
        text = str(item.get("content", "")).strip()
        if not text:
            continue
        if messages and messages[-1].role == role:
            messages[-1] = types.Content(role=role, parts=[*(messages[-1].parts or []), types.Part.from_text(text=text)])
        else:
            messages.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))
    return messages


def _config(instructions: str, reasoning_effort: str, *, json_output: bool = False) -> types.GenerateContentConfig:
    values: dict[str, Any] = {
        "system_instruction": instructions,
        "thinking_config": types.ThinkingConfig(thinking_level=_reasoning(reasoning_effort)),
    }
    if json_output:
        values["response_mime_type"] = "application/json"
    return types.GenerateContentConfig(**values)


def _is_high_demand(exc: APIError) -> bool:
    try:
        status = int(getattr(exc, "code", 0) or 0)
    except (TypeError, ValueError):
        status = 0
    message = str(getattr(exc, "message", "") or exc).lower()
    return status == 503 and any(term in message for term in ("high demand", "overloaded", "capacity"))


def _model_label(model: str) -> str:
    return next((item["label"] for item in MODEL_OPTIONS if item["id"] == model), model)


def _generate_content(
    model: str,
    contents: Any,
    config: types.GenerateContentConfig | None = None,
) -> tuple[Any, str]:
    started_at = time.perf_counter()
    selected = _model(model)
    candidates = [selected] + _CAPACITY_FALLBACKS.get(selected, [])
    last_error: Exception | None = None
    groq_failure: Exception | None = None
    safety_blocked = False
    for index, candidate in enumerate(candidates):
        candidate_started_at = time.perf_counter()
        try:
            arguments: dict[str, Any] = {"model": candidate, "contents": contents}
            if config is not None:
                arguments["config"] = config
            response = client().models.generate_content(**arguments)
            record_provider_attempt(candidate, (time.perf_counter() - candidate_started_at) * 1000, True)
            record_success(candidate, (time.perf_counter() - started_at) * 1000, getattr(response, "usage_metadata", None))
            return response, candidate
        except APIError as exc:
            record_provider_attempt(candidate, (time.perf_counter() - candidate_started_at) * 1000, False)
            try:
                status = int(getattr(exc, "code", 0) or 0)
            except (TypeError, ValueError):
                status = 0
            message = str(getattr(exc, "message", "") or exc).lower()
            safety_error = any(term in message for term in ("safety", "blocked", "prohibited"))
            location_restricted = (
                status == 400
                and "user location is not supported for the api use" in message
            )
            request_model_error = (
                status in {400, 404}
                and not location_restricted
                and any(term in message for term in (
                    "model", "thinking", "invalid argument", "invalid_argument",
                    "unsupported", "not supported", "unavailable"
                ))
            )
            retryable = status in {429, 503} or request_model_error
            _LOGGER.warning("Gemini request failed: model=%s status=%s message=%s", candidate, status, message[:180])
            last_error = exc
            if safety_error:
                safety_blocked = True
                break
            if not retryable and index < len(candidates) - 1:
                break
            if retryable and index < len(candidates) - 1:
                continue
            break
        except Exception as exc:
            record_provider_attempt(candidate, (time.perf_counter() - candidate_started_at) * 1000, False)
            _LOGGER.warning("Gemini transport failed: %s", type(exc).__name__)
            last_error = exc
            break

    # Keep Gemini's configured model family ahead of Groq. The Groq model-list
    # preflight cannot reveal live Gemini capacity, but this avoids switching
    # providers while another Gemini fallback model can still answer.
    # A second provider must not be used to bypass a Gemini safety refusal.
    if GROQ_API_KEY and not safety_blocked:
        groq_started_at = time.perf_counter()
        try:
            response, used_model = groq_generate_content(contents, config)
            record_provider_attempt(used_model, (time.perf_counter() - groq_started_at) * 1000, True)
            _LOGGER.info("Groq fallback succeeded: model=%s", used_model.removeprefix("groq:"))
            record_success(used_model, (time.perf_counter() - started_at) * 1000, getattr(response, "usage_metadata", None))
            return response, used_model
        except GroqUnavailable as exc:
            record_provider_attempt("groq", (time.perf_counter() - groq_started_at) * 1000, False)
            groq_failure = exc
            _LOGGER.warning("Groq fallback unavailable: %s", str(exc)[:180])
        except Exception as exc:
            record_provider_attempt("groq", (time.perf_counter() - groq_started_at) * 1000, False)
            groq_failure = AIProviderError("The Groq backup request failed.")
            _LOGGER.warning("Groq fallback failed: %s", type(exc).__name__)
    if last_error is not None:
        if groq_failure is not None:
            primary = "Gemini is not configured" if isinstance(last_error, AIConfigurationError) else "Gemini could not complete this request"
            raise AIProviderError(
                f"{primary}. The Groq backup is unavailable: {str(groq_failure)[:160]}"
            ) from last_error
        raise last_error
    if groq_failure is not None:
        raise AIProviderError(f"No configured AI provider is available: {str(groq_failure)[:160]}")
    raise RuntimeError("No configured AI model was available to answer this request.")

def _fallback_notice(selected: str, used: str) -> str | None:
    if used == selected:
        return None
    used_label = (
        "Groq · " + used.removeprefix("groq:")
        if used.startswith("groq:")
        else _model_label(used)
    )
    return f"{_model_label(selected)} was unavailable, so this response used {used_label}."


def response_text(
    instructions: str,
    content: Any,
    *,
    web_search: bool = False,
    model: str = GEMINI_MODEL,
    reasoning_effort: str = "medium",
) -> tuple[str, list[dict[str, str]]]:
    del web_search  # Chat citations come from BioDetective's scholarly literature indexes.
    response, used_model = _generate_content(
        model,
        _contents(content),
        _config(instructions, reasoning_effort),
    )
    reply = str(response.text or "").strip()
    notice = _fallback_notice(_model(model), used_model)
    if notice:
        reply = f"> **Model availability:** {notice}\n\n{reply}"
    return reply, []


def response_json(
    instructions: str,
    content: str,
    *,
    model: str = GEMINI_MODEL,
    reasoning_effort: str = "medium",
) -> dict[str, Any]:
    response, used_model = _generate_content(model, content, _config(instructions, reasoning_effort, json_output=True))
    text = str(response.text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("The AI returned an invalid structured response.")
    notice = _fallback_notice(_model(model), used_model)
    if notice:
        value["_provider_notice"] = notice
    return value


def transcribe(audio_file: Any) -> str:
    filename, stream, mime_type = audio_file
    raw = stream.read()
    if not raw:
        return ""
    if mime_type == "application/octet-stream":
        suffix = str(filename).rsplit(".", 1)[-1].lower()
        mime_type = {
            "webm": "audio/webm", "mp4": "audio/mp4", "m4a": "audio/mp4", "ogg": "audio/ogg",
            "wav": "audio/wav", "mp3": "audio/mpeg", "mpeg": "audio/mpeg", "mpga": "audio/mpeg", "flac": "audio/flac",
        }.get(suffix, "audio/webm")
    response, _used_model = _generate_content(
        GEMINI_MODEL,
        [
            "Transcribe the spoken words accurately. Return only the transcription, preserving the speaker's language and wording.",
            types.Part.from_bytes(data=raw, mime_type=mime_type),
        ],
    )
    return str(response.text or "").strip()


__all__ = [
    "AIConfigurationError", "APIError", "ALLOWED_MODELS", "ALLOWED_REASONING", "GEMINI_MODEL", "MODEL_OPTIONS",
    "client", "response_json", "response_text", "transcribe",
]

