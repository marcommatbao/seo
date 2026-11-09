"""
Unit tests for SensitiveDataFilter and mask_sensitive().

Run:
    cd backend && python -m pytest tests/test_log_filter.py -v
"""

import logging
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.log_filter import SensitiveDataFilter, mask_sensitive


# ──────────────────────────────────────────────────────────────────────
# mask_sensitive() — unit tests
# ──────────────────────────────────────────────────────────────────────

class TestMaskSensitive:

    # 1. Authorization header
    def test_bearer_token_masked(self):
        text = "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.abc.def"
        result = mask_sensitive(text)
        assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in result
        assert "***MASKED***" in result
        assert "Authorization: Bearer" in result

    # 2. api_key=value pattern
    def test_api_key_equals_masked(self):
        result = mask_sensitive("api_key=AIzaSyABCDEFGHIJKLMNOP123456789")
        assert "AIzaSyABCDEFGHIJKLMNOP123456789" not in result
        assert "api_key=***MASKED***" in result

    # 3. password= pattern
    def test_password_masked(self):
        result = mask_sensitive("Connected: postgresql://admin:supersecret123@localhost:5432/db")
        assert "supersecret123" not in result
        assert "***MASKED***" in result

    # 4. token= pattern
    def test_token_masked(self):
        result = mask_sensitive("telegram_token=1234567890:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx")
        assert "1234567890:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" not in result
        assert "***MASKED***" in result

    # 5. Google API key prefix
    def test_google_api_key_masked(self):
        result = mask_sensitive("Using key AIzaSyXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX for request")
        assert "AIzaSyXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX" not in result
        assert "AIzaSy***MASKED***" in result

    # 6. OpenAI key prefix
    def test_openai_key_masked(self):
        result = mask_sensitive("OPENAI_API_KEY=sk-proj-abcdefghijklmnopqrstuvwxyz123456")
        assert "sk-proj-abcdefghijklmnopqrstuvwxyz123456" not in result
        assert "***MASKED***" in result

    # 7. URL query param
    def test_url_query_param_masked(self):
        result = mask_sensitive("https://api.example.com/search?api_key=secret_key_here&q=test")
        assert "secret_key_here" not in result
        assert "***MASKED***" in result
        assert "q=test" in result  # non-sensitive param preserved

    # 8. Safe text NOT masked
    def test_safe_text_not_masked(self):
        safe = "User logged in from 192.168.1.1 at 2026-06-02"
        assert mask_sensitive(safe) == safe

    # 9. Short values NOT masked (avoid masking "None", "true", "1234")
    def test_short_values_not_masked(self):
        result = mask_sensitive("token=None")
        # "None" is only 4 chars — below 6-char threshold
        assert "None" in result

    # 10. Idempotent — already-masked text unchanged
    def test_idempotent(self):
        already = "api_key=***MASKED***"
        assert mask_sensitive(already) == already

    # 11. JSON-like payload
    def test_json_api_key_masked(self):
        payload = '{"api_key": "secret_value_12345", "query": "seo"}'
        result = mask_sensitive(payload)
        assert "secret_value_12345" not in result
        assert '"query": "seo"' in result

    # 12. Database URL credentials
    def test_database_url_credentials_masked(self):
        url = "postgresql://genseo:P@ssw0rd_super_secret@postgres:5432/genseo"
        result = mask_sensitive(url)
        assert "P@ssw0rd_super_secret" not in result
        assert "postgresql://" in result
        assert "@postgres:5432/genseo" in result

    # 13. Multiple secrets in one string
    def test_multiple_secrets_masked(self):
        text = "api_key=key123456789 password=pass_xyz_987654 normal_param=hello"
        result = mask_sensitive(text)
        assert "key123456789" not in result
        assert "pass_xyz_987654" not in result
        assert "normal_param=hello" in result
        assert result.count("***MASKED***") >= 2


# ──────────────────────────────────────────────────────────────────────
# SensitiveDataFilter — integration tests
# ──────────────────────────────────────────────────────────────────────

class TestSensitiveDataFilter:

    def _make_logger(self, name: str) -> tuple[logging.Logger, list[str]]:
        """Create a test logger that captures output into a list."""
        logger = logging.getLogger(name)
        logger.setLevel(logging.DEBUG)
        captured: list[str] = []

        class CaptureHandler(logging.Handler):
            def emit(self, record: logging.LogRecord):
                captured.append(self.format(record))

        handler = CaptureHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        handler.addFilter(SensitiveDataFilter())
        logger.addHandler(handler)
        logger.propagate = False
        return logger, captured

    def test_filter_masks_in_log_message(self):
        logger, captured = self._make_logger("test.filter.msg")
        logger.error("api_key=supersecret12345 triggered error")
        assert len(captured) == 1
        assert "supersecret12345" not in captured[0]
        assert "***MASKED***" in captured[0]

    def test_filter_masks_format_args(self):
        logger, captured = self._make_logger("test.filter.args")
        logger.warning("Request failed: token=%s", "abcdefghij12345678")
        assert len(captured) == 1
        assert "abcdefghij12345678" not in captured[0]
        assert "***MASKED***" in captured[0]

    def test_filter_preserves_safe_log(self):
        logger, captured = self._make_logger("test.filter.safe")
        logger.info("User %s logged in from %s", "alice", "10.0.0.1")
        assert len(captured) == 1
        assert "alice" in captured[0]
        assert "10.0.0.1" in captured[0]

    def test_filter_does_not_drop_records(self):
        logger, captured = self._make_logger("test.filter.nodrop")
        for i in range(5):
            logger.info("message %d", i)
        assert len(captured) == 5

    def test_filter_masks_dict_args(self):
        logger, captured = self._make_logger("test.filter.dict")
        logger.error("Config: %(api_key)s", {"api_key": "sk-realkey123456789012"})
        assert len(captured) == 1
        assert "sk-realkey123456789012" not in captured[0]

    def test_filter_masks_bearer_in_args(self):
        logger, captured = self._make_logger("test.filter.bearer")
        logger.debug("Headers: %s", "Authorization: Bearer eyJtoken123456789012345")
        assert len(captured) == 1
        assert "eyJtoken123456789012345" not in captured[0]
        assert "Bearer" in captured[0]


# ──────────────────────────────────────────────────────────────────────
# Edge cases
# ──────────────────────────────────────────────────────────────────────

class TestEdgeCases:

    def test_empty_string(self):
        assert mask_sensitive("") == ""

    def test_none_like_string(self):
        assert mask_sensitive("None") == "None"

    def test_no_crash_on_special_chars(self):
        # Should not raise regex errors
        text = "Error: Unexpected token { at position 0 [debug_mode=true]"
        result = mask_sensitive(text)
        assert isinstance(result, str)

    def test_multiline(self):
        text = "line1\napi_key=secretvalue12345\nline3"
        result = mask_sensitive(text)
        assert "secretvalue12345" not in result
        assert "line1" in result
        assert "line3" in result


# ──────────────────────────────────────────────────────────────────────
# uvicorn access log — AccessFormatter unpacks record.args (5-tuple)
# ──────────────────────────────────────────────────────────────────────

class TestUvicornAccessLog:

    def _access_record(self, path):
        return logging.LogRecord(
            "uvicorn.access", logging.INFO, __file__, 1,
            '%s - "%s %s HTTP/%s" %d',
            ("10.0.0.1:5000", "GET", path, "1.1", 200), None,
        )

    def test_access_record_still_formats(self):
        # args=None made AccessFormatter raise "cannot unpack non-iterable
        # NoneType" → every request line was dropped from the logs.
        from uvicorn.logging import AccessFormatter
        record = self._access_record("/api/v1/workspaces/")
        SensitiveDataFilter().filter(record)
        out = AccessFormatter('%(client_addr)s - "%(request_line)s" %(status_code)s').format(record)
        assert "GET /api/v1/workspaces/ HTTP/1.1" in out
        assert "200" in out

    def test_access_record_query_secret_masked(self):
        from uvicorn.logging import AccessFormatter
        record = self._access_record("/api/v1/gsc/callback?token=supersecretvalue123")
        SensitiveDataFilter().filter(record)
        out = AccessFormatter('%(client_addr)s - "%(request_line)s" %(status_code)s').format(record)
        assert "supersecretvalue123" not in out
