"""
GenSeo AI — Sensitive Data Log Filter
======================================
Mask API keys, passwords, tokens và credentials trước khi ghi vào logs.

Usage:
    from app.core.log_filter import SensitiveDataFilter, mask_sensitive

    # Apply cho 1 logger
    logging.getLogger("mylogger").addFilter(SensitiveDataFilter())

    # Dùng độc lập
    safe = mask_sensitive("token=abc123xyz secret key")
"""

from __future__ import annotations

import logging
import re


# ──────────────────────────────────────────────────────────────────────
# Regex patterns — thứ tự quan trọng: specific trước, generic sau
# ──────────────────────────────────────────────────────────────────────

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # 1. Authorization header: "Authorization: Bearer <token>"
    (
        re.compile(r"(Authorization\s*:\s*Bearer\s+)([A-Za-z0-9\-._~+/]+=*)", re.IGNORECASE),
        r"\1***MASKED***",
    ),
    # 2. Authorization header in dict/JSON: "Authorization": "Bearer <token>"
    (
        re.compile(r'("Authorization"\s*:\s*"Bearer\s+)([^"]+)"', re.IGNORECASE),
        r'\1***MASKED***"',
    ),
    # 3. Database URLs: postgresql://user:password@host / mysql://user:pass@host
    (
        re.compile(r"((?:postgresql|mysql|redis|mongodb)\+?\w*://[^:]+:)([^@\s]+)(@)", re.IGNORECASE),
        r"\1***MASKED***\3",
    ),
    # 4. Google API keys (AIzaSy prefix, 39 chars)
    (
        re.compile(r"\b(AIzaSy[A-Za-z0-9_\-]{30,})\b"),
        "AIzaSy***MASKED***",
    ),
    # 5. OpenAI keys (sk- prefix, may include hyphens: sk-proj-xxx or sk-xxx)
    (
        re.compile(r"\b(sk-[A-Za-z0-9_\-]{16,})\b"),
        "sk-***MASKED***",
    ),
    # 6. Key=value patterns: api_key=xxx, password=xxx, token=xxx, secret=xxx
    #    Handles: = : (with optional spaces), followed by non-whitespace value
    (
        re.compile(
            r"(?i)\b(api[_-]?key|apikey|password|passwd|token|secret|"
            r"client[_-]?secret|access[_-]?token|refresh[_-]?token|"
            r"auth[_-]?token|bearer|private[_-]?key|serpapi|gemini[_-]?key|"
            r"dataforseo[_-]?password|openai[_-]?key|telegram[_-]?token)"
            r"(\s*[=:]\s*)"
            r"([^\s&\"',\n\]}{]{6,})"  # value ≥6 chars (tránh mask "None", "true", etc.)
        ),
        r"\1\2***MASKED***",
    ),
    # 7. JSON field pattern: "api_key": "value" hoặc 'token': 'value'
    #    Group 1 = key+quote+colon, Group 2 = value, Group 3 = closing quote
    (
        re.compile(
            r"""(?i)(["'](?:api[_-]?key|apikey|password|token|secret|"""
            r"""client[_-]?secret|access[_-]?token|auth[_-]?token)["']\s*:\s*["'])([^"']{6,})(["'])"""
        ),
        r"\1***MASKED***\3",
    ),
    # 8. URL query params: ?api_key=xxx&other=y  /  &token=xxx
    (
        re.compile(r"([?&](?:api[_-]?key|token|key|secret)=)([^&\s\"'#]{6,})", re.IGNORECASE),
        r"\1***MASKED***",
    ),
]


def mask_sensitive(text: str) -> str:
    """
    Mask tất cả secrets trong chuỗi text.
    An toàn khi gọi nhiều lần — idempotent với các giá trị đã masked.
    """
    if not text or "***MASKED***" in text:
        return text
    for pattern, replacement in _PATTERNS:
        if callable(replacement):
            text = pattern.sub(replacement, text)
        else:
            text = pattern.sub(replacement, text)
    return text


class SensitiveDataFilter(logging.Filter):
    """
    logging.Filter tự động mask secrets trong tất cả log records.

    Apply cho logger:
        logger.addFilter(SensitiveDataFilter())

    Apply cho handler (tốt hơn — cover mọi logger đi qua handler):
        handler.addFilter(SensitiveDataFilter())
    """

    def filter(self, record: logging.LogRecord) -> bool:
        # uvicorn's AccessFormatter unpacks record.args as a 5-tuple
        # (client, method, full_path, http_version, status) — collapsing args
        # to None made it raise and drop EVERY request line. Mask per-arg
        # instead; a secret in the query string sits wholly inside full_path.
        if record.name == "uvicorn.access" and isinstance(record.args, tuple):
            record.args = tuple(
                mask_sensitive(a) if isinstance(a, str) else a for a in record.args
            )
            return True
        # Format the full message first so "token=%s" % "abc123" becomes
        # "token=abc123" — then the key=value pattern can match and mask it.
        try:
            full = record.getMessage()   # applies % formatting with args
            record.msg  = mask_sensitive(full)
            record.args = None           # args already baked in
        except Exception:
            # Fallback: best-effort mask on raw msg and individual args
            if isinstance(record.msg, str):
                record.msg = mask_sensitive(record.msg)
            if record.args:
                if isinstance(record.args, dict):
                    record.args = {
                        k: mask_sensitive(v) if isinstance(v, str) else v
                        for k, v in record.args.items()
                    }
                elif isinstance(record.args, (tuple, list)):
                    record.args = tuple(
                        mask_sensitive(a) if isinstance(a, str) else a
                        for a in record.args
                    )
        # Mask exception traceback if already rendered
        if record.exc_text:
            record.exc_text = mask_sensitive(record.exc_text)
        return True  # always allow — only mask, never drop


_INSTALLED = False
_current_account_id = None  # nạp lười, một lần (tránh import trong mỗi bản ghi log)


def _tag_account(record: logging.LogRecord) -> None:
    """SaaS Phase 5: dòng log phát ra trong ngữ cảnh khách (request của khách, job nền theo
    website) mang tiền tố ``[account=N]`` — truy được dòng log thuộc khách nào.
    ``record.account`` luôn có (``-`` khi là việc hệ thống) cho formatter muốn dùng."""
    global _current_account_id
    try:
        if _current_account_id is None:
            from app.core.credentials import current_account_id as _f
            _current_account_id = _f
        acc = _current_account_id()
    except Exception:
        acc = None
    record.account = acc if acc is not None else "-"
    # Chỉ thêm vào chuỗi định dạng dạng str; tiền tố không chứa '%' nên không làm lệch args
    if acc is not None and isinstance(record.msg, str) and not record.msg.startswith("[account="):
        record.msg = f"[account={acc}] {record.msg}"


def install_global_masking() -> None:
    """Mask secrets in EVERY log record created in this process.

    A filter added to a logger only runs for records logged on that exact
    logger — records from app.*, httpx and other child loggers propagate to
    the root handlers without passing through it. Wrapping the record factory
    covers all loggers and handlers. Idempotent; call from the API and from
    Celery worker start-up.
    """
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True
    previous = logging.getLogRecordFactory()
    masker = SensitiveDataFilter()

    def factory(*args, **kwargs):
        record = previous(*args, **kwargs)
        try:
            masker.filter(record)
        except Exception:
            pass
        _tag_account(record)
        return record

    logging.setLogRecordFactory(factory)
