"""
GenSeo AI — MFA / 2FA Service (TOTP)
=====================================
Google Authenticator compatible TOTP với QR provisioning + backup codes.

TOTP secret được mã hóa at-rest qua KeyManager (Fernet) trước khi lưu DB.
"""
from __future__ import annotations

import base64
import io
import logging
import secrets
from typing import Optional

import pyotp
import qrcode

from app.models.auth import User

logger = logging.getLogger(__name__)

_ISSUER = "GenSeo AI"


class MFAService:

    # ── Secret ────────────────────────────────────────────────────────

    def generate_secret(self) -> str:
        """Tạo TOTP secret mới (base32)."""
        return pyotp.random_base32()

    # ── QR code ───────────────────────────────────────────────────────

    def generate_qr_code(self, email: str, secret: str) -> str:
        """
        Trả về data-URI base64 PNG của QR code để hiển thị trên frontend.
        Quét bằng Google Authenticator / Authy / 1Password.
        """
        totp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
            name=email, issuer_name=_ISSUER,
        )
        img = qrcode.make(totp_uri)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode()
        return f"data:image/png;base64,{b64}"

    # ── Verify TOTP ───────────────────────────────────────────────────

    def verify_totp(self, secret: str, code: str) -> bool:
        """Verify 6-digit code, valid_window=1 (±30s drift tolerance)."""
        if not secret or not code:
            return False
        code = code.strip().replace(" ", "")
        try:
            return pyotp.TOTP(secret).verify(code, valid_window=1)
        except Exception as exc:
            logger.warning("TOTP verify error: %s", exc)
            return False

    # ── Backup codes ──────────────────────────────────────────────────

    def generate_backup_codes(self, n: int = 8) -> list[str]:
        """Tạo n backup codes dạng XXXX-XXXX (hex, dễ đọc)."""
        codes = []
        for _ in range(n):
            raw = secrets.token_hex(4).upper()  # 8 hex chars
            codes.append(f"{raw[:4]}-{raw[4:]}")
        return codes

    def verify_backup_code(self, user: User, code: str, db) -> bool:
        """
        Verify và consume backup code (xóa khỏi list sau khi dùng — one-time).
        Returns True nếu code hợp lệ và đã được consume.
        """
        if not user.mfa_backup_codes:
            return False
        normalized = code.strip().upper().replace(" ", "")
        # Accept with or without dash
        candidates = {normalized, normalized.replace("-", "")}
        remaining = list(user.mfa_backup_codes)
        for stored in remaining:
            if stored in candidates or stored.replace("-", "") in candidates:
                remaining.remove(stored)
                user.mfa_backup_codes = remaining
                db.commit()
                logger.info("Backup code consumed for user %s (%d left)", user.id, len(remaining))
                return True
        return False

    # ── Encrypted secret storage ──────────────────────────────────────

    def encrypt_secret(self, secret: str) -> str:
        """Mã hóa TOTP secret trước khi lưu DB."""
        from app.core.key_manager import key_manager
        return key_manager.encrypt_value(secret)

    def decrypt_secret(self, stored: str) -> Optional[str]:
        """Giải mã TOTP secret từ DB."""
        from app.core.key_manager import key_manager
        return key_manager.decrypt_value(stored)

    def get_user_secret(self, user: User) -> Optional[str]:
        """Lấy plaintext TOTP secret của user (đã decrypt)."""
        if not user.mfa_secret:
            return None
        return self.decrypt_secret(user.mfa_secret)


mfa_service = MFAService()
