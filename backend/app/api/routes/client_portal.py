"""
GenSeo AI — Client Portal & White-Label Routes  ★  Module 13
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.database import SessionLocal
from app.models.client_portal import (
    ClientAccount, WhiteLabelConfig, ClientReport, ApprovalRequest,
)
from app.middleware.auth_middleware import (
    assert_workspace_access, require_admin, require_workspace_access,
    get_current_client,
)
from app.schemas.client_portal import (
    ClientCreateRequest, ClientUpdateModulesRequest,
    WhiteLabelUpdateRequest, GenerateReportRequest,
    SubmitApprovalRequest, ReviewApprovalRequest, ClientReviewRequest,
)
from app.schemas.auth import LoginRequest, Token
from app.services.client_portal_service import (
    ClientWorkspaceService, WhiteLabelService,
    ClientReportService, ApprovalWorkflowService,
)

# public_router: only /clients/login — external ClientAccount holders
# authenticate with their own email/password, not an internal JWT/API-key,
# so this must NOT sit behind the internal `_auth` dependency (it used to,
# which made external client login impossible without already having
# internal creds).
public_router = APIRouter()

# router: everything else — internal staff only, admin-gated + workspace-scoped.
router = APIRouter(dependencies=[Depends(require_admin)])

# client_router: external ClientAccount holders view/act on their OWN data only.
# Gated by get_current_client (ClientAccount table), NOT require_admin.
client_router = APIRouter(dependencies=[Depends(get_current_client)])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ═══════════ 13A — Client Workspace ═══════════

@router.post("/clients/create")
async def create_client(data: ClientCreateRequest, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    assert_workspace_access(data.workspace_id, current_user)
    result = await ClientWorkspaceService.create_client(
        data.workspace_id, data.email, data.display_name,
        data.role, data.company_name, data.visible_modules, db
    )
    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.get("/clients/list")
def list_clients(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    clients = db.query(ClientAccount).filter(
        ClientAccount.workspace_id == workspace_id
    ).order_by(ClientAccount.created_at.desc()).all()
    return [
        {
            "id": c.id,
            "workspace_id": c.workspace_id,
            "email": c.email,
            "display_name": c.display_name,
            "avatar_url": c.avatar_url,
            "role": c.role,
            "is_active": c.is_active,
            "visible_modules": c.visible_modules,
            "company_name": c.company_name,
            "last_login": c.last_login,
            "login_count": c.login_count,
            "created_at": c.created_at,
        }
        for c in clients
    ]


@router.patch("/clients/{client_id}/modules")
async def update_client_modules(client_id: int, data: ClientUpdateModulesRequest,
                                db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    c = db.query(ClientAccount).filter(ClientAccount.id == client_id).first()
    if c:
        assert_workspace_access(c.workspace_id, current_user)
    return await ClientWorkspaceService.update_modules(client_id, data.visible_modules, db)


@router.patch("/clients/{client_id}/toggle")
def toggle_client(client_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    c = db.query(ClientAccount).filter(ClientAccount.id == client_id).first()
    if c:
        assert_workspace_access(c.workspace_id, current_user)
        c.is_active = not c.is_active
        db.commit()
    return c

@router.delete("/clients/{client_id}")
async def delete_client(client_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    c = db.query(ClientAccount).filter(ClientAccount.id == client_id).first()
    if c:
        assert_workspace_access(c.workspace_id, current_user)
    return await ClientWorkspaceService.delete_client(client_id, db)


# ═══════════ 13B — White-Label ═══════════

@router.get("/whitelabel/config")
async def get_whitelabel(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return await WhiteLabelService.get_or_create_config(workspace_id, db)


@router.post("/whitelabel/update")
async def update_whitelabel(data: WhiteLabelUpdateRequest, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    assert_workspace_access(data.workspace_id, current_user)
    return await WhiteLabelService.update_config(data.workspace_id, data.model_dump(), db)


# ═══════════ 13C — Reports ═══════════

@router.post("/reports/generate")
async def generate_report(data: GenerateReportRequest, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    assert_workspace_access(data.workspace_id, current_user)
    return await ClientReportService.generate_report(
        data.workspace_id, data.client_id, data.report_type, data.sections, db
    )


@router.get("/reports/list")
def list_reports(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return db.query(ClientReport).filter(
        ClientReport.workspace_id == workspace_id
    ).order_by(ClientReport.created_at.desc()).all()


@router.get("/reports/{report_id}")
def get_report(report_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    report = db.query(ClientReport).filter(ClientReport.id == report_id).first()
    if report:
        assert_workspace_access(report.workspace_id, current_user)
    return report


# ═══════════ 13D — Approval Workflow ═══════════

@router.post("/approvals/submit")
async def submit_approval(data: SubmitApprovalRequest, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    assert_workspace_access(data.workspace_id, current_user)
    return await ApprovalWorkflowService.submit_for_approval(
        data.workspace_id, data.client_id, data.content_type,
        data.content_title, data.content_url, data.preview_url,
        data.content_body, db
    )


@router.post("/approvals/review")
async def review_approval(data: ReviewApprovalRequest, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == data.approval_id).first()
    if approval:
        assert_workspace_access(approval.workspace_id, current_user)
    return await ApprovalWorkflowService.review_approval(
        data.approval_id, data.action, data.reviewer_name,
        data.comment, data.inline_comments, db
    )


@router.get("/approvals/list")
def list_approvals(workspace_id: int = Depends(require_workspace_access), status: str = "", db: Session = Depends(get_db)):
    q = db.query(ApprovalRequest).filter(ApprovalRequest.workspace_id == workspace_id)
    if status:
        q = q.filter(ApprovalRequest.status == status)
    return q.order_by(ApprovalRequest.submitted_at.desc()).all()


# ═══════════ Public — external client login (no internal auth) ═══════════

@public_router.post("/clients/login")
async def client_login(request: Request, data: LoginRequest, db: Session = Depends(get_db)):
    from app.services.auth_service import check_login_rate_limit, record_failed_login
    # Same brute-force throttle as staff /auth/login, keyed on the proxy-
    # appended client IP and on the email being guessed.
    xff = request.headers.get("x-forwarded-for", "")
    client_ip = (xff.split(",")[-1].strip() if xff else "") or (request.client.host if request.client else "unknown")
    keys = [f"client-ip:{client_ip}", f"client-email:{(data.email or '').strip().lower()}"]
    if any(check_login_rate_limit(k) for k in keys):
        raise HTTPException(status_code=429, detail="Quá nhiều lần thử đăng nhập. Vui lòng đợi rồi thử lại.")
    res = await ClientWorkspaceService.authenticate_client(data.email, data.password, db)
    if "error" in res:
        for k in keys:
            record_failed_login(k)
        raise HTTPException(status_code=401, detail=res["error"])
    return res


# ═══════════ Client-facing — authenticated ClientAccount, own data only ═══════════

@client_router.get("/my/reports")
def my_reports(client: ClientAccount = Depends(get_current_client), db: Session = Depends(get_db)):
    return db.query(ClientReport).filter(
        ClientReport.workspace_id == client.workspace_id,
        (ClientReport.client_id == client.id) | (ClientReport.client_id.is_(None)),
    ).order_by(ClientReport.created_at.desc()).all()


@client_router.get("/my/reports/{report_id}")
def my_report_detail(report_id: int, client: ClientAccount = Depends(get_current_client), db: Session = Depends(get_db)):
    from fastapi import HTTPException
    report = db.query(ClientReport).filter(ClientReport.id == report_id).first()
    if not report or report.workspace_id != client.workspace_id or (report.client_id is not None and report.client_id != client.id):
        raise HTTPException(status_code=404, detail="Report not found")
    report.viewed_at = datetime.now(timezone.utc)
    if report.status == "sent":
        report.status = "viewed"
    db.commit()
    # SessionLocal dùng expire_on_commit mặc định (True) → sau commit mọi thuộc
    # tính bị expire, FastAPI serialize object rỗng thành {}. refresh để client
    # nhận lại đúng nội dung report.
    db.refresh(report)
    return report


@client_router.get("/my/approvals")
def my_approvals(status: str = "", client: ClientAccount = Depends(get_current_client), db: Session = Depends(get_db)):
    q = db.query(ApprovalRequest).filter(
        ApprovalRequest.workspace_id == client.workspace_id,
        (ApprovalRequest.client_id == client.id) | (ApprovalRequest.client_id.is_(None)),
    )
    if status:
        q = q.filter(ApprovalRequest.status == status)
    return q.order_by(ApprovalRequest.submitted_at.desc()).all()


@client_router.post("/my/approvals/{approval_id}/review")
async def my_review_approval(approval_id: int, data: ClientReviewRequest, client: ClientAccount = Depends(get_current_client), db: Session = Depends(get_db)):
    from fastapi import HTTPException
    approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if not approval or approval.workspace_id != client.workspace_id or (approval.client_id is not None and approval.client_id != client.id):
        raise HTTPException(status_code=404, detail="Approval not found")
    return await ApprovalWorkflowService.review_approval(
        approval_id, data.action, client.display_name, data.comment, data.inline_comments, db
    )
