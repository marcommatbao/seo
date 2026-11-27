"""Fresh DB reads for every OAuth operation; null fields inherit environment config."""
from dataclasses import dataclass, field
from app.models.google_oauth_settings import GoogleOAuthSettings


@dataclass(frozen=True)
class EffectiveGoogleOAuth:
    client_id: str
    client_secret: str = field(repr=False)
    auth_mode: str


def effective_google_oauth(db=None) -> EffectiveGoogleOAuth:
    from app.config import get_settings
    from app.core.key_manager import key_manager
    from app.models import database
    s = get_settings()
    owned = db is None
    db = db if db is not None else database.SessionLocal()
    try:
        row = db.get(GoogleOAuthSettings, 1, populate_existing=True)
        secret = s.GSC_CLIENT_SECRET or ""
        if row and row.client_secret_encrypted is not None:
            secret = key_manager.decrypt_value(row.client_secret_encrypted)
            if secret is None:
                raise ValueError("Không thể giải mã cấu hình Google OAuth")
        return EffectiveGoogleOAuth(
            row.client_id if row and row.client_id is not None else (s.GSC_CLIENT_ID or ""),
            secret,
            row.auth_mode if row and row.auth_mode is not None else (s.GOOGLE_AUTH_MODE or "direct").strip().lower(),
        )
    finally:
        if owned:
            db.close()
