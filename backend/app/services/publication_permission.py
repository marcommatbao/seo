"""Explicit publication permission; no connection/configuration at import time."""
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

HOLD_REASON = "workspace_publication_held"


class PublicationHeld(HTTPException):
    def __init__(self):
        super().__init__(409, detail=HOLD_REASON)


def require_publication_check(check):
    """Publishers without an explicitly scoped database check fail closed."""
    if check is None:
        raise PublicationHeld()
    check()


def publication_check(db, workspace_id):
    """Read only flags in a fresh short transaction, avoiding ORM/snapshot caches.

    No lock spans network I/O. Revocation committed before this read prevents
    dispatch; a request already authorized/dispatched cannot be cancelled.
    """
    bind = db.get_bind()

    def check():
        from app.models.workspace import Workspace
        with Session(bind=bind) as fresh:
            flags = fresh.execute(select(Workspace.is_active, Workspace.publishing_enabled)
                                  .where(Workspace.id == workspace_id)).first()
            if not flags or not all(value is True for value in flags):
                raise PublicationHeld()
    return check


def normalized_site(value):
    try:
        parsed = urlsplit(value.strip() if "://" in value else "https://" + value.strip())
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError()
        host = parsed.hostname.rstrip(".").encode("idna").decode("ascii").lower()
        port = parsed.port
        if port == (443 if parsed.scheme.lower() == "https" else 80):
            port = None
        return (parsed.scheme.lower(), host, port, parsed.path.rstrip("/"), parsed.query)
    except (ValueError, AttributeError, UnicodeError):
        raise HTTPException(422, "Invalid confirmed_site_url") from None


def assert_publication_admin_mfa(user):
    # This separate consent route requires MFA even where ordinary workspace
    # administration permits tenant/template admins without MFA.
    if user.role not in ("admin", "superadmin"):
        raise HTTPException(403, "Admin required")
    if not getattr(user, "mfa_enabled", False) or "otp" not in getattr(user, "_session_amr", ()):
        raise HTTPException(403, "Publication permission requires an MFA-authenticated session")


def set_publication_permission(db, workspace_id, data):
    """Caller enforces admin + MFA + tenant scope. Own commit, CAS + row lock."""
    from app.models.workspace import Workspace
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).with_for_update().populate_existing().first()
    if ws is None:
        raise HTTPException(404, "Workspace không tồn tại")
    if normalized_site(data.confirmed_site_url) != normalized_site(ws.site_url):
        raise HTTPException(409, "confirmed_site_url does not match workspace")
    if data.confirmation != ("ALLOW PUBLISH" if data.enabled else "HOLD PUBLISH"):
        raise HTTPException(422, "Invalid publication confirmation")
    if data.enabled and not ws.is_active:
        raise HTTPException(409, "Workspace must be active before enabling publication")
    changed = db.execute(update(Workspace).where(
        Workspace.id == workspace_id,
        Workspace.publishing_enabled == data.expected_enabled,
        Workspace.is_active == ws.is_active,
        Workspace.site_url == ws.site_url,
    ).values(publishing_enabled=data.enabled), execution_options={"synchronize_session": False})
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Publication permission changed; reload workspace")
    db.commit()
    db.refresh(ws)
    return ws


def apply_workspace_changes(ws, changes):
    """Called with workspace row lock. Credential-only updates preserve flags."""
    if "publishing_enabled" in changes:
        raise HTTPException(422, "Use publishing-permission endpoint")
    if "is_active" in changes:
        if changes["is_active"] is None:
            raise HTTPException(422, "is_active must be boolean")
        if changes["is_active"] != ws.is_active or changes["is_active"] is False:
            ws.publishing_enabled = False
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(ws, "publishing_enabled")
    # Consent belongs to the actual publishing destination and platform, not
    # merely the display URL. Credential-only changes do not change that scope.
    destination_fields = ("site_url", "wp_api_url", "nextjs_api_url", "news_api_url", "platform_type")
    if any(key in changes and changes[key] != getattr(ws, key) for key in destination_fields):
        ws.publishing_enabled = False
    for key, value in changes.items():
        setattr(ws, key, value)
