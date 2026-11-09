"""Cấu hình GenSeo Connect — đọc từ biến môi trường, không có giá trị bí mật mặc định."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _scopes() -> tuple[str, ...]:
    raw = os.getenv("CONNECT_ALLOWED_SCOPES", "")
    if raw.strip():
        return tuple(s for s in raw.split() if s)
    return (
        "openid", "email", "profile",
        "https://www.googleapis.com/auth/webmasters.readonly",
        "https://www.googleapis.com/auth/analytics.readonly",
    )


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./connect.db"))
    public_url: str = field(default_factory=lambda: os.getenv("CONNECT_PUBLIC_URL", "").rstrip("/"))
    google_client_id: str = field(default_factory=lambda: os.getenv("GOOGLE_CLIENT_ID", ""))
    google_client_secret: str = field(default_factory=lambda: os.getenv("GOOGLE_CLIENT_SECRET", ""))
    encryption_key: str = field(default_factory=lambda: os.getenv("CONNECT_ENCRYPTION_KEY", ""))
    admin_token: str = field(default_factory=lambda: os.getenv("CONNECT_ADMIN_TOKEN", ""))
    allowed_scopes: tuple[str, ...] = field(default_factory=_scopes)
    # Đường callback CỐ ĐỊNH của bản cài — mã trao tay chỉ được gửi về đúng đường này
    instance_callback_path: str = field(default_factory=lambda: os.getenv(
        "CONNECT_INSTANCE_CALLBACK_PATH", "/api/v1/gsc-command/oauth/callback"))
    # Số proxy tin cậy đứng trước cổng (Traefik = 1). IP khách = phần tử thứ N tính từ cuối X-Forwarded-For
    trusted_proxy_hops: int = field(default_factory=lambda: int(os.getenv("CONNECT_TRUSTED_PROXY_HOPS", "1")))
    signature_max_skew: int = 300       # giây — chữ ký bản cài lệch giờ quá mức này bị từ chối
    flow_ttl: int = 600                 # giây — luồng đăng nhập Google
    handoff_ttl: int = 60               # giây — mã trao tay dùng 1 lần

    @property
    def redirect_uri(self) -> str:
        return f"{self.public_url}/callback"


def get_settings() -> Settings:
    return Settings()
