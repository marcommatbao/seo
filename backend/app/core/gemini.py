"""
GenSeo AI — Gemini Client  ★  v8.0 (new google-genai SDK)
==========================================================
Single factory for non-streaming/streaming Gemini calls, backed by the new
`google-genai` SDK (the legacy `google-generativeai` package is NOT installed).

`get_gemini_model()` returns an ADAPTER that preserves the legacy surface used
across the codebase — `model.generate_content(prompt)`,
`await model.generate_content_async(prompt)`, `model.generate_content(prompt,
stream=True)` and `response.text` — so callers migrate with a one-line change.

Thinking is DISABLED (thinking_budget=0) on every call: gemini-3.5-flash is a
thinking model whose thinking tokens are billed and counted against
max_output_tokens — leaving it on caused fluctuating spend + truncation.
"""
from __future__ import annotations

from google import genai
from google.genai import types

from app.config import get_settings

# Applies to every Gemini call across the app (11 services/routes go through
# get_gemini_model() below). The SDK's own HTTP client has no default
# timeout — a hung/slow Gemini response otherwise blocks indefinitely,
# which is especially bad since several callers invoke the sync
# generate_content()/generate_content_stream() methods directly from an
# async route handler, blocking the whole event loop until it returns.
_GEMINI_HTTP_TIMEOUT_MS = 45_000

# Safety: BLOCK_NONE — SEO/marketing copy trips false positives otherwise.
_SAFETY = [
    types.SafetySetting(category=c, threshold="BLOCK_NONE")
    for c in (
        "HARM_CATEGORY_HARASSMENT",
        "HARM_CATEGORY_HATE_SPEECH",
        "HARM_CATEGORY_SEXUALLY_EXPLICIT",
        "HARM_CATEGORY_DANGEROUS_CONTENT",
    )
]

class GeminiNotConfigured(ValueError):
    """Khách (tenant) chưa nhập khoá Gemini — trạng thái "chưa cấu hình", không phải lỗi hệ thống."""


# SaaS Phase 2: client theo TỪNG KHOÁ (khách khác nhau = khoá khác nhau). Trước đây
# một singleton giữ khoá của lần gọi đầu → mọi khách dùng chung một khoá.
import threading

_clients: "dict[str, genai.Client]" = {}
_MAX_CLIENTS = 256
_clients_lock = threading.Lock()


def gemini_client(api_key: str | None, timeout_ms: int = _GEMINI_HTTP_TIMEOUT_MS) -> genai.Client:
    """Client cho đúng khoá này (cache theo khoá + timeout). Khoá rỗng → GeminiNotConfigured."""
    if not api_key:
        raise GeminiNotConfigured("Chưa cấu hình khoá Google Gemini cho tài khoản này")
    k = f"{timeout_ms}:{api_key}"
    with _clients_lock:
        c = _clients.get(k)
        if c is None:
            if len(_clients) >= _MAX_CLIENTS:
                old = _clients.pop(next(iter(_clients)))
                try:
                    old.close()  # trả kết nối của client bị loại
                except Exception:
                    pass
            c = _clients[k] = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_ms))
    return c


def _get_client() -> genai.Client:
    return gemini_client(get_settings().GEMINI_API_KEY)


class _Resp:
    """Thin wrapper guaranteeing `.text` is always a string (legacy parity)."""

    __slots__ = ("_raw",)

    def __init__(self, raw):
        self._raw = raw

    @property
    def text(self) -> str:
        return getattr(self._raw, "text", "") or ""


class GeminiModel:
    """Legacy-compatible adapter over the new google-genai SDK (thinking off)."""

    def __init__(self, temperature: float, json_mode: bool, max_output_tokens: int, model_name: str):
        self._temperature = temperature
        self._json = json_mode
        self._max = max_output_tokens
        self._model = model_name

    def _config(self) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            temperature=self._temperature,
            max_output_tokens=self._max,
            safety_settings=_SAFETY,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
            response_mime_type="application/json" if self._json else None,
        )

    def generate_content(self, contents, stream: bool = False):
        from app.infrastructure.circuit_breaker import CircuitBreaker, CircuitOpenError

        cb = CircuitBreaker.for_api("gemini")
        if not cb.can_execute():
            raise CircuitOpenError("gemini circuit is OPEN — no fallback configured")
        try:
            if stream:
                # new-SDK stream chunks already expose `.text`
                result = _get_client().models.generate_content_stream(
                    model=self._model, contents=contents, config=self._config()
                )
            else:
                result = _Resp(_get_client().models.generate_content(
                    model=self._model, contents=contents, config=self._config()
                ))
        except Exception:
            cb.record_failure()
            raise
        cb.record_success()
        return result

    async def generate_content_async(self, contents):
        from app.infrastructure.circuit_breaker import CircuitBreaker, CircuitOpenError

        cb = CircuitBreaker.for_api("gemini")
        if not cb.can_execute():
            raise CircuitOpenError("gemini circuit is OPEN — no fallback configured")
        try:
            resp = await _get_client().aio.models.generate_content(
                model=self._model, contents=contents, config=self._config()
            )
        except Exception:
            cb.record_failure()
            raise
        cb.record_success()
        return _Resp(resp)


def get_gemini_model(
    temperature: float = 0.7,
    json_mode: bool = True,
    max_output_tokens: int = 8192,
    model_name: str | None = None,
) -> GeminiModel:
    """Factory → legacy-compatible Gemini adapter (new SDK, thinking disabled)."""
    settings = get_settings()
    return GeminiModel(
        temperature=temperature,
        json_mode=json_mode,
        max_output_tokens=max_output_tokens,
        model_name=model_name or settings.GEMINI_MODEL,
    )
