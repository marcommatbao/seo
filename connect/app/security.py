"""Mã hoá token, chữ ký HMAC của bản cài, so sánh hằng thời gian."""
from __future__ import annotations

import base64
import hashlib
import hmac
import time

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


class ConfigError(RuntimeError):
    pass


def _fernet() -> Fernet:
    key = get_settings().encryption_key
    try:
        return Fernet(key.encode())
    except Exception as exc:  # thiếu / sai dạng → KHÔNG chạy (không bao giờ lưu token thô)
        raise ConfigError("CONNECT_ENCRYPTION_KEY thiếu hoặc sai dạng Fernet") from exc


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken as exc:
        raise ConfigError("Không giải mã được dữ liệu (khoá mã hoá đã đổi?)") from exc


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def sign(secret: str, *parts: str) -> str:
    """HMAC-SHA256 trên các phần nối bằng xuống dòng; trả base64url không padding."""
    mac = hmac.new(secret.encode(), "\n".join(parts).encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def verify_signature(secret: str, sig: str, ts: str, *parts: str) -> bool:
    try:
        skew = abs(time.time() - int(ts))
    except (TypeError, ValueError):
        return False
    if skew > get_settings().signature_max_skew:
        return False
    return hmac.compare_digest(sign(secret, ts, *parts), sig or "")


def same_origin_prefix(url: str, base: str, path: str | None = None) -> bool:
    """return URL phải cùng scheme + host (+ cổng) với base_url đã đăng ký của bản cài; có `path`
    thì đường dẫn phải đúng bằng đường callback (mã trao tay không rơi vào trang khác cùng tên miền)."""
    from urllib.parse import urlparse
    if any(ch in url for ch in ("\\", "\r", "\n", "\t")) or len(url) > 500:
        return False
    u, b = urlparse(url), urlparse(base)
    ok = bool(u.scheme in ("https", "http") and u.scheme == b.scheme and u.netloc.lower() == b.netloc.lower()
              and not u.username and not u.password)
    if ok and path is not None:
        ok = u.path == path and not u.query and not u.fragment
    return ok
