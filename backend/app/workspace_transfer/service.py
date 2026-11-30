"""Pure signing and scoped DB operations. Signing key is injected by the router."""
import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select, update, text
from sqlalchemy.exc import IntegrityError, OperationalError

from app.models.account import Account, Plan, INTERNAL_ACCOUNT_ID
from app.models.workspace import Workspace
from .contracts import ALLOWLIST, Metadata, TransferFile

TTL = 600


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def fail(code=409):
    raise HTTPException(code, "Không thể chuyển workspace. Hãy kiểm tra quyền, dữ liệu và xem trước lại.")


def scope(db, user, account_id):
    if user.role not in ("admin", "superadmin"):
        fail(403)
    if user.role == "superadmin":
        if not account_id or account_id < 1:
            fail(400)
        target = account_id
    else:
        target = user.account_id or INTERNAL_ACCOUNT_ID
        if account_id is not None and account_id != target:
            fail(403)
    account = db.get(Account, target)
    if account is None or account.status not in ("trial", "active"):
        fail(403)
    return target


def rows(db, account):
    clause = Workspace.account_id == account
    if account == INTERNAL_ACCOUNT_ID:
        clause = clause | Workspace.account_id.is_(None)
    # Never load encrypted columns, even incidentally.
    result = db.execute(select(Workspace.id, Workspace.name, Workspace.site_url, Workspace.is_active,
                               Workspace.updated_at).where(clause).order_by(Workspace.id).limit(1001)).all()
    if len(result) > 1000:
        fail(409)
    return result


def snapshot(db, account):
    a = db.get(Account, account)
    plan = db.get(Plan, a.plan_code)
    return digest({"rows": [[str(v) for v in r] for r in rows(db, account)],
                   "metadata": [list(r) for r in db.execute(select(*(getattr(Workspace, f) for f in ALLOWLIST)).where(Workspace.id.in_([r.id for r in rows(db, account)])).order_by(Workspace.id))],
                   "plan": a.plan_code, "overrides": a.plan_overrides_json,
                   "limit": plan.max_websites if plan else None, "status": a.status})


def quota(db, account, count):
    a = db.get(Account, account)
    p = db.get(Plan, a.plan_code)
    cap = (a.plan_overrides_json or {}).get("max_websites", p.max_websites if p else None)
    # Reserve space for inactive imports too: they cannot bypass the plan by batching.
    if cap is not None and len(rows(db, account)) + count > cap:
        fail(402)


def conflicts(db, account, data):
    existing = rows(db, account)
    urls, names = set(), set()
    for r in existing:
        try:
            urls.add(Metadata(name=r.name, site_url=r.site_url).site_url)
        except ValueError:
            urls.add(r.site_url)
        names.add(r.name.strip().casefold())
    for w in data.workspaces:
        if w.site_url in urls or w.name.casefold() in names:
            fail()
        urls.add(w.site_url)
        names.add(w.name.casefold())
    quota(db, account, len(data.workspaces))


def export_file(db, account, ids):
    if len(set(ids)) != len(ids) or any(i < 1 for i in ids):
        fail(400)
    allowed = {r.id for r in rows(db, account)}
    if not set(ids) <= allowed:
        fail(403)
    records = db.execute(select(*(getattr(Workspace, f) for f in ALLOWLIST))
                         .where(Workspace.id.in_(ids)).order_by(Workspace.id)).mappings().all()
    try:
        data = [Metadata.model_validate(dict(r)) for r in records]
    except (ValueError, KeyError):
        fail(422)
    return TransferFile(format="genseo-workspace-metadata", version=1,
                        source_label="GenSEO", exported_at=datetime.now(timezone.utc), workspaces=tuple(data))


def sign(payload, key):
    raw = base64.urlsafe_b64encode(canonical(payload).encode()).decode()
    mac = hmac.new(key.encode(), b"genseo-workspace-preview-v1:" + raw.encode(), hashlib.sha256).hexdigest()
    return raw + "." + mac


def verify(token, key, now=None):
    try:
        raw, mac = token.split(".")
        expected = sign(json.loads(base64.urlsafe_b64decode(raw)), key)
        if not hmac.compare_digest(token, expected):
            fail(400)
        payload = json.loads(base64.urlsafe_b64decode(raw))
        if payload["expires"] <= (time.time() if now is None else now):
            fail(409)
        return payload
    except (ValueError, KeyError, TypeError, UnicodeError):
        fail(400)


def preview(db, user, account, data, key):
    conflicts(db, account, data)
    payload = {"actor": user.id, "account": account, "revision": 1,
               "snapshot": snapshot(db, account), "expires": int(time.time()) + TTL,
               "data": data.model_dump(mode="json")}
    return {"preview_token": sign(payload, key), "expires_at": payload["expires"],
            "hash": digest(payload["data"]), "workspaces": [w.model_dump() for w in data.workspaces]}


def apply(db, user, account, token, key):
    payload = verify(token, key)
    if payload["actor"] != user.id or payload["account"] != account or payload["revision"] != 1:
        fail(403)
    data = TransferFile.model_validate_json(canonical(payload["data"]))
    try:
        # Actual write locks the account on PostgreSQL and SQLite before snapshot check.
        # Concurrent transfer calls serialize; uniqueness also protects URL inserts.
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("LOCK TABLE workspaces IN SHARE ROW EXCLUSIVE MODE"))
        db.execute(update(Account).where(Account.id == account).values(id=Account.id))
        db.expire_all()
        account_row = db.get(Account, account)
        db.execute(select(Plan.code).where(Plan.code == account_row.plan_code).with_for_update())
        if payload["expires"] <= time.time() or snapshot(db, account) != payload["snapshot"]:
            fail()
        conflicts(db, account, data)
        created = []
        for metadata in data.workspaces:
            ws = Workspace(**metadata.model_dump(), account_id=account, is_active=False,
                           geo_scan_enabled=False, anomaly_notify_telegram=False,
                           serp_alert_notify_telegram=False, schema_enabled=False,
                           schema_auto_validate=False)
            db.add(ws)
            db.flush()
            created.append({"id": ws.id, "name": ws.name, "site_url": ws.site_url, "is_active": False})
        db.commit()
        return {"created": created}
    except (IntegrityError, OperationalError):
        db.rollback()
        fail()
    except Exception:
        db.rollback()
        raise


def readback_rows(db, account):
    clause = Workspace.account_id == account
    if account == INTERNAL_ACCOUNT_ID:
        clause = clause | Workspace.account_id.is_(None)
    # IDs, status and metadata must come from the same statement, never zip
    # independent snapshots while another session may add/delete rows.
    records = db.execute(select(Workspace.id, Workspace.is_active,
                               *(getattr(Workspace, f) for f in ALLOWLIST))
                         .where(clause).order_by(Workspace.id).limit(1001)).mappings().all()
    if len(records) > 1000:
        fail(409)
    try:
        return [{"id": r["id"], "is_active": r["is_active"],
                 "metadata": Metadata.model_validate({f: r[f] for f in ALLOWLIST}).model_dump()}
                for r in records]
    except (ValueError, KeyError):
        fail(422)
