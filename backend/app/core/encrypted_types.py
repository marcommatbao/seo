"""
EncryptedString — SQLAlchemy column type that encrypts at the application layer.

Values are transparently encrypted on write (via KeyManager/Fernet) and decrypted
on read. The DB stores TEXT (ciphertext is longer than plaintext, so VARCHAR-bound
columns must be widened to TEXT — see _run_column_migrations()).

Backward compatible: KeyManager.decrypt_value() returns legacy unprefixed plaintext
as-is, so existing plaintext rows read fine until the backfill encrypts them.
"""
from __future__ import annotations

from sqlalchemy import TypeDecorator, Text


class EncryptedString(TypeDecorator):
    """Transparently encrypt/decrypt a string column at rest."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        # On write: encrypt plaintext. Defensive: if it already carries an
        # enc:/plain: prefix, leave it (avoids double-encryption).
        if value is None:
            return None
        if isinstance(value, str) and (value.startswith("enc:") or value.startswith("plain:")):
            return value
        from app.core.key_manager import key_manager, require_encryption_for
        if not key_manager.encryption_enabled:
            # SaaS Phase 6: trong ngữ cảnh KHÁCH, không ghi bí mật dạng thô (mật khẩu WP/CMS,
            # token Telegram, MFA secret...) — fail-closed thay vì âm thầm lưu "plain:".
            from app.config import get_settings
            from app.core.credentials import current_account_id
            acc = current_account_id()
            if acc is not None or get_settings().is_template:  # template: mọi dữ liệu là của khách
                require_encryption_for(acc)
        return key_manager.encrypt_value(value)

    def process_result_value(self, value, dialect):
        # On read: decrypt. Handles enc:/plain:/legacy-unprefixed plaintext.
        if value is None:
            return None
        from app.core.key_manager import key_manager
        return key_manager.decrypt_value(value)
