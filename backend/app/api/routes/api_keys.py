"""
GenSeo AI — API Key management routes
POST   /api/v1/api-keys          create a new key (returns plaintext ONCE)
GET    /api/v1/api-keys          list my keys (no plaintext)
DELETE /api/v1/api-keys/{key_id} revoke a key
"""
import hashlib
import secrets
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)

from app.models.database import get_db
from app.models.api_key import ApiKey
from app.models.auth import User
from app.middleware.auth_middleware import get_current_active_user
from app.schemas.api_key import ApiKeyCreate, ApiKeyResponse

router = APIRouter(prefix="/api-keys", tags=["API Keys"])

_KEY_PREFIX = "genseo_"
_PREFIX_DISPLAY_LEN = 9  # "genseo_xx" (9) + "..." = 12 chars → fits VARCHAR(12)


def _generate_key() -> tuple[str, str, str]:
    """Return (plaintext, sha256_hash, display_prefix)."""
    token = secrets.token_hex(32)          # 64 hex chars
    plaintext = f"{_KEY_PREFIX}{token}"
    key_hash = hashlib.sha256(plaintext.encode()).hexdigest()
    prefix = plaintext[:_PREFIX_DISPLAY_LEN] + "..."
    return plaintext, key_hash, prefix


@router.post("", status_code=status.HTTP_201_CREATED)
def create_api_key(
    payload: ApiKeyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    try:
        plaintext, key_hash, prefix = _generate_key()
        now = datetime.now(timezone.utc)

        # An API key must never grant broader access than its creator
        # actually has — a user restricted to specific workspaces (non-empty
        # workspace_ids, per this app's convention) cannot request a key
        # scoped to a workspace they don't own. Admin/superadmin already
        # have unrestricted access, so no intersection is needed for them.
        requested_ids = payload.workspace_ids or []
        if current_user.role not in ("admin", "superadmin") and current_user.workspace_ids:
            allowed = set(current_user.workspace_ids)
            requested_ids = [w for w in requested_ids if w in allowed]

        key = ApiKey(
            user_id=current_user.id,
            name=payload.name,
            key_hash=key_hash,
            key_prefix=prefix,
            scopes=["read"],
            workspace_ids=requested_ids,
            is_active=True,
            expires_at=payload.expires_at,
            created_at=now,
        )
        db.add(key)
        db.commit()
        db.refresh(key)

        return {
            "id": key.id,
            "name": key.name,
            "key_prefix": key.key_prefix,
            "scopes": key.scopes or ["read"],
            "workspace_ids": key.workspace_ids,
            "is_active": key.is_active,
            "expires_at": key.expires_at.isoformat() if key.expires_at else None,
            "last_used_at": None,
            "created_at": (key.created_at or now).isoformat(),
            "key": plaintext,
        }
    except Exception as e:
        db.rollback()
        log.error("create_api_key failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("", response_model=list[ApiKeyResponse])
def list_api_keys(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    # Revoking is a soft delete (is_active = False) so the audit trail survives,
    # but this listing never filtered on it — revoked keys kept showing forever
    # and reappeared after every refresh, making "Thu hồi" look like it had not
    # worked. It had: get_current_user_or_api_key() only accepts is_active keys.
    keys = (
        db.query(ApiKey)
        .filter(ApiKey.user_id == current_user.id, ApiKey.is_active == True)  # noqa: E712
        .order_by(ApiKey.created_at.desc())
        .all()
    )
    return keys


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_api_key(
    key_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    key = db.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.user_id == current_user.id).first()
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")
    key.is_active = False
    db.commit()
