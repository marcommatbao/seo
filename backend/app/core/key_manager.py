"""
GenSeo AI — Key Manager
========================
Encrypt/decrypt GSC OAuth token files at rest using Fernet symmetric encryption.

Setup:
    1. Generate a key:
       python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    2. Set KEY_ENCRYPTION_SECRET in Coolify environment variables.

Behavior:
    - KEY_ENCRYPTION_SECRET set   → files saved encrypted (.enc extension)
    - KEY_ENCRYPTION_SECRET unset → files saved as plain JSON + warning logged
    - Migration: if encrypted file not found, falls back to plain JSON so
      existing deployments continue to work after adding encryption

File layout:
    /app/keys/gsc_token_ws{id}.json     ← plain JSON (legacy / no encryption)
    /app/keys/gsc_token_ws{id}.json.enc ← Fernet-encrypted (preferred)
"""

from __future__ import annotations

import json
import logging
import os
import stat
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Encrypted files use this suffix so they co-exist with legacy plain files
_ENC_SUFFIX = ".enc"

# Token directory — must match gsc_client.TOKEN_DIR
# Reads from env KEY_STORAGE_PATH so it can be overridden in tests
_DEFAULT_TOKEN_DIR = Path(os.environ.get("KEY_STORAGE_PATH", "/app/keys"))


def _get_token_dir() -> Path:
    # Prefer /app/keys (Docker); fall back to local keys/ for dev
    if _DEFAULT_TOKEN_DIR.exists():
        return _DEFAULT_TOKEN_DIR
    local = Path(__file__).resolve().parent.parent.parent / "keys"
    local.mkdir(parents=True, exist_ok=True)
    return local


def _restrict_permissions(path: Path) -> None:
    """Set file to owner-read/write only (chmod 600)."""
    try:
        path.chmod(stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass  # ignore on systems that don't support it (e.g. Windows)


class KeyManager:
    """
    Encrypted storage for GSC OAuth tokens.

    Thread-safe: Fernet operations are stateless.
    Singleton pattern via module-level instance `key_manager`.
    """

    def __init__(self, encryption_key: Optional[str] = None) -> None:
        raw = encryption_key or os.environ.get("KEY_ENCRYPTION_SECRET", "")
        self._cipher = None

        if raw:
            try:
                from cryptography.fernet import Fernet, InvalidToken  # noqa: F401
                self._cipher = Fernet(raw.encode() if isinstance(raw, str) else raw)
                logger.debug("KeyManager: encryption enabled")
            except Exception as exc:
                logger.warning(
                    "KeyManager: invalid KEY_ENCRYPTION_SECRET — tokens will be stored "
                    "as plain JSON. Error: %s", exc
                )
        else:
            logger.warning(
                "KeyManager: KEY_ENCRYPTION_SECRET not set — GSC tokens stored as plain "
                "JSON. Set this variable in Coolify for at-rest encryption."
            )

    @property
    def encryption_enabled(self) -> bool:
        return self._cipher is not None

    # ──────────────────────────────────────────────────────────────────
    # Generic string encryption (MFA secrets, etc.)
    # ──────────────────────────────────────────────────────────────────

    def encrypt_value(self, plaintext: str) -> str:
        """
        Encrypt a string. Returns ciphertext prefixed with 'enc:' so we can
        detect encrypted vs plain values on read. Falls back to plain (with
        'plain:' prefix) if no cipher configured.
        """
        if plaintext is None:
            return plaintext
        if self._cipher:
            token = self._cipher.encrypt(plaintext.encode()).decode()
            return f"enc:{token}"
        return f"plain:{plaintext}"

    def decrypt_value(self, stored: str) -> Optional[str]:
        """
        Decrypt a value produced by encrypt_value(). Handles both 'enc:' and
        'plain:' prefixes, plus legacy unprefixed plaintext.
        Returns None on decryption failure.
        """
        if stored is None:
            return None
        if stored.startswith("plain:"):
            return stored[len("plain:"):]
        if stored.startswith("enc:"):
            if not self._cipher:
                logger.error("Cannot decrypt mfa_secret: KEY_ENCRYPTION_SECRET not set")
                return None
            try:
                return self._cipher.decrypt(stored[len("enc:"):].encode()).decode()
            except Exception as exc:
                logger.error("Failed to decrypt value: %s", exc)
                return None
        # Legacy: unprefixed plaintext
        return stored

    # ──────────────────────────────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────────────────────────────

    def save_token(self, workspace_id: int, token_data: dict) -> Path:
        """
        Encrypt (if key is set) and save token file.
        Sets file permissions to 600.
        Returns the path written.
        """
        token_dir = _get_token_dir()
        token_dir.mkdir(parents=True, exist_ok=True)

        raw_bytes = json.dumps(token_data).encode()

        if self._cipher:
            encrypted = self._cipher.encrypt(raw_bytes)
            path = token_dir / f"gsc_token_ws{workspace_id}.json{_ENC_SUFFIX}"
            path.write_bytes(encrypted)
            # Remove legacy plain file if it exists
            plain = token_dir / f"gsc_token_ws{workspace_id}.json"
            if plain.exists():
                plain.unlink()
        else:
            path = token_dir / f"gsc_token_ws{workspace_id}.json"
            path.write_bytes(raw_bytes)

        _restrict_permissions(path)
        logger.info("GSC token saved: ws=%d encrypted=%s", workspace_id, self.encryption_enabled)
        return path

    def load_token(self, workspace_id: int) -> Optional[dict]:
        """
        Load and decrypt the token workspace_id connected itself (plain JSON
        still read for backward compatibility). Returns None if there is none.

        SaaS Phase 3: KHÔNG còn mượn token của workspace 1 (GSC_SHARED_TOKEN_WORKSPACES
        bị bỏ) — website dùng chung một tài khoản Google thì trỏ cùng một kết nối
        trong bảng google_connections (cùng khách).
        """
        if not isinstance(workspace_id, int) or isinstance(workspace_id, bool) or workspace_id <= 0:
            return None
        return self._try_load(workspace_id)

    def delete_token(self, workspace_id: int) -> bool:
        """Delete both encrypted and plain token files. Returns True if deleted."""
        token_dir = _get_token_dir()
        deleted = False
        for name in (
            f"gsc_token_ws{workspace_id}.json{_ENC_SUFFIX}",
            f"gsc_token_ws{workspace_id}.json",
        ):
            path = token_dir / name
            if path.exists():
                path.unlink()
                deleted = True
                logger.info("GSC token deleted: %s", path)
        return deleted

    def token_exists(self, workspace_id: int) -> bool:
        """Check if a token file exists for this workspace."""
        token_dir = _get_token_dir()
        enc  = token_dir / f"gsc_token_ws{workspace_id}.json{_ENC_SUFFIX}"
        plain = token_dir / f"gsc_token_ws{workspace_id}.json"
        return enc.exists() or plain.exists()

    def _plaintext_token_workspace_ids(self) -> list[int]:
        """Workspace ids that still have a legacy plain (non-.enc) token file."""
        token_dir = _get_token_dir()
        ids: list[int] = []
        for path in token_dir.glob("gsc_token_ws*.json"):
            try:
                ids.append(int(path.stem.removeprefix("gsc_token_ws")))
            except ValueError:
                continue
        return ids

    def count_plaintext_tokens(self) -> int:
        """How many GSC token files are still stored unencrypted on disk."""
        return len(self._plaintext_token_workspace_ids())

    def migrate_plaintext_tokens(self) -> int:
        """
        Force-migrate every legacy plaintext token to encrypted, using the
        same opportunistic-upgrade path `_try_load` already applies lazily on
        read — this just triggers that read for every plaintext file found
        instead of waiting for the workspace's token to be used naturally.
        No-op (returns 0) if no cipher is configured.
        """
        if not self._cipher:
            return 0
        migrated = 0
        for ws_id in self._plaintext_token_workspace_ids():
            if self._try_load(ws_id) is not None:
                migrated += 1
        return migrated

    # ──────────────────────────────────────────────────────────────────
    # Internal helpers
    # ──────────────────────────────────────────────────────────────────

    def _try_load(self, workspace_id: int) -> Optional[dict]:
        """Try to load encrypted file, then plain JSON fallback."""
        token_dir = _get_token_dir()

        # 1. Try encrypted file
        enc_path = token_dir / f"gsc_token_ws{workspace_id}.json{_ENC_SUFFIX}"
        if enc_path.exists():
            if self._cipher:
                try:
                    from cryptography.fernet import InvalidToken
                    data = self._cipher.decrypt(enc_path.read_bytes())
                    return json.loads(data)
                except (InvalidToken, Exception) as exc:
                    logger.error("Failed to decrypt GSC token ws%d: %s", workspace_id, exc)
                    return None
            else:
                # Encrypted file exists but no cipher — warn and skip
                logger.warning(
                    "GSC token ws%d is encrypted but KEY_ENCRYPTION_SECRET is not set. "
                    "Set the secret to decrypt.", workspace_id
                )
                return None

        # 2. Fall back to plain JSON
        plain_path = token_dir / f"gsc_token_ws{workspace_id}.json"
        if plain_path.exists():
            try:
                with plain_path.open() as f:
                    data = json.load(f)
                # Opportunistically upgrade to encrypted if cipher is available
                if self._cipher:
                    logger.info(
                        "Upgrading GSC token ws%d from plain JSON to encrypted", workspace_id
                    )
                    self.save_token(workspace_id, data)  # re-saves encrypted, removes plain
                return data
            except (json.JSONDecodeError, OSError) as exc:
                logger.error("Failed to read GSC token ws%d: %s", workspace_id, exc)
                return None

        return None


# ──────────────────────────────────────────────────────────────────────
# Module-level singleton — import and use directly
# ──────────────────────────────────────────────────────────────────────
key_manager = KeyManager()


def require_encryption_for(account_id: Optional[int]) -> None:
    """SaaS Phase 6: KHÔNG lưu khoá API / token Google của KHÁCH khi chưa bật mã hoá
    (thiếu/sai KEY_ENCRYPTION_SECRET → KeyManager âm thầm lưu dạng ``plain:``). Nội bộ Mắt Bão
    giữ hành vi cũ. Fail-closed: 503 để bản template triển khai thiếu cấu hình lộ ra ngay."""
    from fastapi import HTTPException

    from app.config import get_settings
    from app.models.account import INTERNAL_ACCOUNT_ID
    if key_manager.encryption_enabled:
        return
    # Bản template (Phase 7): account 1 LÀ khách tự cài — không có "nội bộ Mắt Bão" để miễn
    if not get_settings().is_template and (account_id or INTERNAL_ACCOUNT_ID) == INTERNAL_ACCOUNT_ID:
        return
    logger.error("Từ chối lưu bí mật của account=%s: KEY_ENCRYPTION_SECRET chưa cấu hình/không hợp lệ", account_id)
    raise HTTPException(status_code=503, detail={
        "code": "ENCRYPTION_NOT_CONFIGURED",
        "message": "Máy chủ chưa bật mã hoá lưu trữ — chưa thể lưu khoá. Vui lòng liên hệ Mắt Bão.",
    })
