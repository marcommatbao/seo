"""
GenSeo AI — Link Building Tracker API  ★  v2.0
=================================================
CRUD + import CSV + health check + competitor gap +
velocity snapshot + follow-up scheduler.
Synchronous SQLAlchemy (SQLite compatible).
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import or_, func
from sqlalchemy.orm import Session

from app.models.database import get_db, SessionLocal
from app.models.workspace import Workspace
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.models.link_building import (
    Backlink, BacklinkHistory, BacklinkAlert, BacklinkCheckSchedule,
    OutreachCampaign, OutreachProspect, OutreachEmail,
    BrokenLink, CompetitorDomain, CompetitorBacklink,
    LinkVelocitySnapshot, LinkImportJob,
)
from app.schemas.link_building import (
    BacklinkCreate, BacklinkUpdate, BulkBacklinkUpdate,
    CampaignCreate, CampaignUpdate,
    ProspectCreate, ProspectUpdate, ProspectStatusUpdate,
    SendEmailPayload,
    BrokenLinkCreate, BrokenLinkUpdate,
    CompetitorCreate, ScheduleUpdate,
    LINK_STATUSES, OUTREACH_STATUSES, LINK_CATEGORIES,
    AHREFS_CSV_COLUMNS, MOZ_CSV_COLUMNS,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ══════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════

def _extract_domain(url: str) -> str:
    try:
        parsed = urlparse(url if "://" in url else f"https://{url}")
        domain = parsed.netloc or parsed.path.split("/")[0]
        # Case-insensitive: "Example.com" and "example.com" used to count as
        # 2 different domains in referring-domain counts, top_domains, and
        # gap-analysis dedup.
        return domain.removeprefix("www.").lower()
    except Exception:
        return url.lower()


def _parse_date(s: str) -> date | None:
    if not s or not s.strip():
        return None
    for fmt in ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%b %d, %Y", "%Y-%m-%dT%H:%M:%S"]:
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except Exception:
            continue
    return None


def _ser_link(l: Backlink) -> dict:
    cfg = LINK_STATUSES.get(l.status, {})
    cat = LINK_CATEGORIES.get(l.category or "", {})
    return {
        "id": l.id, "source_url": l.source_url, "source_domain": l.source_domain,
        "target_url": l.target_url, "anchor_text": l.anchor_text,
        "link_type": l.link_type,
        "category": l.category or "", "category_label": cat.get("label", ""),
        "tier": (l.dr_tier.value if hasattr(l.dr_tier, "value") else str(l.dr_tier)), "domain_rating": l.domain_rating,
        "domain_authority": l.domain_authority, "ref_domain_traffic": l.ref_domain_traffic,
        "spam_score": l.spam_score,
        "status": l.status, "status_label": cfg.get("label", ""), "status_color": cfg.get("color", ""),
        "is_live": l.is_live, "http_status": l.http_status,
        "last_checked_at": l.last_checked_at.isoformat() if l.last_checked_at else None,
        "first_seen_at": l.first_seen_at.isoformat() if l.first_seen_at else None,
        "lost_at": l.lost_at.isoformat() if l.lost_at else None,
        "source": getattr(l, "data_source", "manual"), "notes": l.notes,
        "created_at": l.created_at.isoformat() if l.created_at else None,
        "is_indexed": l.is_indexed,
        "index_checked_at": l.index_checked_at.isoformat() if l.index_checked_at else None,
    }


def _ser_campaign(c: OutreachCampaign) -> dict:
    return {
        "id": c.id, "name": c.name, "description": c.description,
        "goal": c.goal, "status": c.status,
        "target_keyword": c.target_keyword, "target_niche": c.target_niche,
        "target_links": c.target_links,
        "total_prospects": c.total_prospects, "contacted_count": c.contacted_count,
        "replied_count": c.replied_count, "won_count": c.won_count, "lost_count": c.lost_count,
        "conversion_rate": round(c.won_count / max(c.contacted_count, 1) * 100),
        "followup_days": c.followup_days, "max_followups": c.max_followups,
        "auto_followup": c.auto_followup,
        "email_template_subject": c.email_template_subject,
        "email_template_body": c.email_template_body,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


def _ser_prospect(p: OutreachProspect) -> dict:
    cfg = OUTREACH_STATUSES.get(p.status, {})
    return {
        "id": p.id, "campaign_id": p.campaign_id,
        "prospect_url": p.prospect_url, "prospect_domain": p.prospect_domain,
        "page_title": p.page_title, "prospect_type": p.prospect_type,
        "domain_rating": p.domain_rating, "domain_authority": p.domain_authority,
        "organic_traffic": p.organic_traffic, "spam_score": p.spam_score,
        "niche_relevance": p.niche_relevance,
        "contact_name": p.contact_name, "contact_email": p.contact_email,
        "contact_twitter": p.contact_twitter, "contact_linkedin": p.contact_linkedin,
        "status": p.status, "status_label": cfg.get("label", ""), "status_color": cfg.get("color", ""),
        "status_icon": cfg.get("icon", ""), "priority": p.priority,
        "emails_sent": p.emails_sent,
        "last_email_at": p.last_email_at.isoformat() if p.last_email_at else None,
        "next_followup_at": p.next_followup_at.isoformat() if p.next_followup_at else None,
        "link_url": p.link_url, "link_type": p.link_type,
        "link_received_at": p.link_received_at.isoformat() if p.link_received_at else None,
        "notes": p.notes, "tags": p.tags or [], "assigned_to": p.assigned_to,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


def _ser_broken(b: BrokenLink) -> dict:
    return {
        "id": b.id, "source_url": b.source_url, "broken_url": b.broken_url,
        "anchor_text": b.anchor_text, "link_type": b.link_type,
        "http_status": b.http_status, "error_type": b.error_type,
        "fix_status": b.fix_status, "fix_suggestion": b.fix_suggestion,
        "fixed_at": b.fixed_at.isoformat() if b.fixed_at else None,
        "assigned_to": b.assigned_to, "notes": b.notes,
        "first_found_at": b.first_found_at.isoformat() if b.first_found_at else None,
        "last_checked_at": b.last_checked_at.isoformat() if b.last_checked_at else None,
    }


def _recalc_campaign(db: Session, campaign_id: int):
    prospects = db.query(OutreachProspect).filter(OutreachProspect.campaign_id == campaign_id).all()
    contacted_statuses = {"contacted", "followed_up", "replied", "negotiating", "won", "lost"}
    replied_statuses = {"replied", "negotiating", "won"}
    c = db.query(OutreachCampaign).filter(OutreachCampaign.id == campaign_id).first()
    if c:
        c.total_prospects = len(prospects)
        c.contacted_count = sum(1 for p in prospects if p.status in contacted_statuses)
        c.replied_count = sum(1 for p in prospects if p.status in replied_statuses)
        c.won_count = sum(1 for p in prospects if p.status == "won")
        c.lost_count = sum(1 for p in prospects if p.status == "lost")
        db.commit()


# ══════════════════════════════════════════════════════════════════
#  1. DASHBOARD
# ══════════════════════════════════════════════════════════════════

@router.get("/analytics")
def get_dashboard(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    links = db.query(Backlink).filter(Backlink.workspace_id == workspace_id).all()
    active = [l for l in links if l.status == "active"]
    lost = [l for l in links if l.status == "lost"]
    broken = [l for l in links if l.status == "broken"]

    ref_domains = len(set(l.source_domain for l in active))
    dofollow = sum(1 for l in active if l.link_type == "dofollow")
    avg_dr = round(sum(l.domain_rating for l in active) / max(len(active), 1), 1)

    # DR distribution
    dr_dist = {
        "0_20": sum(1 for l in active if l.domain_rating < 20),
        "20_40": sum(1 for l in active if 20 <= l.domain_rating < 40),
        "40_60": sum(1 for l in active if 40 <= l.domain_rating < 60),
        "60_80": sum(1 for l in active if 60 <= l.domain_rating < 80),
        "80_100": sum(1 for l in active if l.domain_rating >= 80),
    }
    tier_dist = {
        "tier1": sum(1 for l in active if (l.dr_tier.value if hasattr(l.dr_tier, "value") else str(l.dr_tier)) in ["premium", "high"]),
        "tier2": sum(1 for l in active if (l.dr_tier.value if hasattr(l.dr_tier, "value") else str(l.dr_tier)) == "medium"),
        "tier3": sum(1 for l in active if (l.dr_tier.value if hasattr(l.dr_tier, "value") else str(l.dr_tier)) == "low")
    }

    # Category — đếm theo category THẬT của từng link (cột nullable, free-form,
    # slug khớp LINK_CATEGORIES). Link chưa gắn category gom vào "uncategorized"
    # (cùng quy ước với seo_audit.py) thay vì dồn hết vào 1 bucket rỗng.
    cat_dist = {}
    for l in active:
        cat_key = l.category or "uncategorized"
        cat_dist[cat_key] = cat_dist.get(cat_key, 0) + 1

    # Top referring domains
    dm = {}
    for l in active:
        d = l.source_domain
        if d not in dm:
            dm[d] = {"domain": d, "links": 0, "dr": l.domain_rating}
        dm[d]["links"] += 1
    top_domains = sorted(dm.values(), key=lambda x: (x["dr"], x["links"]), reverse=True)[:10]

    # Velocity (last 12)
    velocity = db.query(LinkVelocitySnapshot).filter(
        LinkVelocitySnapshot.workspace_id == workspace_id,
    ).order_by(LinkVelocitySnapshot.snapshot_date.desc()).limit(12).all()
    vel_data = [{"date": str(v.snapshot_date), "total": v.total_backlinks,
                 "gained": v.gained_this_period, "lost": v.lost_this_period,
                 "domains": v.referring_domains} for v in reversed(velocity)]

    # Outreach
    campaigns = db.query(OutreachCampaign).filter(
        OutreachCampaign.workspace_id == workspace_id, OutreachCampaign.status == "active",
    ).all()
    total_contacted = sum(c.contacted_count for c in campaigns)
    outreach = {
        "active_campaigns": len(campaigns),
        "total_prospects": sum(c.total_prospects for c in campaigns),
        "won": sum(c.won_count for c in campaigns),
        "reply_rate": round(sum(c.replied_count for c in campaigns) / max(total_contacted, 1) * 100),
    }

    # Broken unfixed
    unfixed = db.query(BrokenLink).filter(
        BrokenLink.workspace_id == workspace_id, BrokenLink.fix_status == "unfixed",
    ).count()

    # Recent gains/losses
    week_ago = date.today() - timedelta(days=7)
    recent_gained = db.query(Backlink).filter(
        Backlink.workspace_id == workspace_id, Backlink.first_seen_at >= week_ago,
        Backlink.status == "active",
    ).order_by(Backlink.first_seen_at.desc()).limit(5).all()
    recent_lost = db.query(Backlink).filter(
        Backlink.workspace_id == workspace_id, Backlink.lost_at >= week_ago,
        Backlink.status == "lost",
    ).order_by(Backlink.lost_at.desc()).limit(5).all()

    return {
        "overview": {"total_active": len(active), "total_lost": len(lost), "total_broken": len(broken),
                     "referring_domains": ref_domains, "dofollow": dofollow,
                     "nofollow": len(active) - dofollow, "avg_dr": avg_dr},
        "dr_distribution": dr_dist, "tier_distribution": tier_dist,
        "category_breakdown": cat_dist, "top_domains": top_domains,
        "velocity": vel_data, "outreach": outreach, "broken_links_count": unfixed,
        "recent_gained": [_ser_link(l) for l in recent_gained],
        "recent_lost": [_ser_link(l) for l in recent_lost],
    }


# ══════════════════════════════════════════════════════════════════
#  2. BACKLINKS CRUD
# ══════════════════════════════════════════════════════════════════

@router.get("/backlinks")
def list_backlinks(
    workspace_id: int = Depends(require_workspace_access),
    status: Optional[str] = None, category: Optional[str] = None,
    link_type: Optional[str] = None, tier: Optional[int] = None,
    search: Optional[str] = None,
    dr_min: Optional[int] = None, dr_max: Optional[int] = None,
    date_from: Optional[str] = None, date_to: Optional[str] = None,
    sort_by: str = "first_seen_at", sort_dir: str = "desc",
    page: int = 1, per_page: int = 50,
    db: Session = Depends(get_db),
):
    q = db.query(Backlink).filter(Backlink.workspace_id == workspace_id)
    if status:
        q = q.filter(Backlink.status == status)
    if category:
        q = q.filter(Backlink.category == category)
    if link_type:
        q = q.filter(Backlink.link_type == link_type)
    if tier:
        q = q.filter(Backlink.dr_tier == tier)
    if search:
        pat = f"%{search}%"
        q = q.filter(or_(Backlink.source_domain.ilike(pat), Backlink.anchor_text.ilike(pat),
                         Backlink.source_url.ilike(pat)))
    if dr_min is not None:
        q = q.filter(Backlink.domain_rating >= dr_min)
    if dr_max is not None:
        q = q.filter(Backlink.domain_rating <= dr_max)
    if date_from:
        q = q.filter(Backlink.first_seen_at >= date.fromisoformat(date_from))
    if date_to:
        q = q.filter(Backlink.first_seen_at <= date.fromisoformat(date_to))

    sort_col = getattr(Backlink, sort_by, Backlink.first_seen_at)
    q = q.order_by(sort_col.desc() if sort_dir == "desc" else sort_col.asc())
    total = q.count()
    items = q.offset((page - 1) * per_page).limit(per_page).all()

    return {"items": [_ser_link(l) for l in items], "total": total,
            "page": page, "per_page": per_page, "total_pages": -(-total // per_page)}


@router.post("/backlinks")
def create_backlink(body: BacklinkCreate, workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    # NOTE: this used to pass link_position/category/tier/notes/language/source
    # as Backlink(...) kwargs — none of those are real column names on the
    # model (real ones are dr_tier/data_source; link_position/language never
    # existed at all) — every call raised TypeError immediately. Verified by
    # direct instantiation before this fix.
    domain = body.source_domain or _extract_domain(body.source_url)
    link = Backlink(
        workspace_id=workspace_id,
        target_domain=body.target_domain or _extract_domain(body.target_url),
        target_url=body.target_url,
        source_url=body.source_url, source_domain=domain,
        source_page_title=body.source_page_title,
        anchor_text=body.anchor_text,
        link_type=body.link_type,
        status=body.status,
        domain_rating=body.domain_rating,
        domain_authority=body.domain_authority,
        ref_domain_traffic=body.ref_domain_traffic,
        spam_score=body.spam_score,
        dr_tier=body.dr_tier,
        is_vip=body.is_vip,
        is_disavowed=body.is_disavowed,
        is_spam=body.is_spam,
        tags=body.tags,
        data_source=body.data_source,
        category=body.category,
        notes=body.notes,
        first_seen_at=body.first_seen_at or date.today(),
        last_seen_at=body.last_seen_at,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return _ser_link(link)

@router.patch("/backlinks/bulk")
def bulk_update_backlinks(workspace_id: int = Depends(require_workspace_access), body: BulkBacklinkUpdate = None, db: Session = Depends(get_db)):
    if not body or not body.link_ids:
        return {"success": False, "message": "No link IDs provided"}
    
    links = db.query(Backlink).filter(
        Backlink.workspace_id == workspace_id,
        Backlink.id.in_(body.link_ids)
    ).all()
    
    for l in links:
        if body.status is not None:
            if body.status == "lost" and getattr(l, "status", None) != "lost":
                l.lost_at = date.today()
            l.status = body.status
        if body.is_vip is not None:
            l.is_vip = body.is_vip
        if body.is_disavowed is not None:
            l.is_disavowed = body.is_disavowed
        
        # Merge tags (simple approach: use sets)
        current_tags = set(l.tags or [])
        if body.tags_add:
            current_tags.update(body.tags_add)
        if body.tags_remove:
            current_tags.difference_update(body.tags_remove)
        l.tags = list(current_tags)
        
    db.commit()
    return {"success": True, "updated_count": len(links)}


@router.patch("/backlinks/{link_id}")
def update_backlink(link_id: int, body: BacklinkUpdate, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    link = db.query(Backlink).filter(Backlink.id == link_id).first()
    if not link:
        raise HTTPException(404, "Backlink not found")
    assert_workspace_access(link.workspace_id, current_user)
    updates = body.dict(exclude_unset=True)
    # NOTE: this used to set updates["tier"] = calc_tier(...) — "tier" isn't a
    # real column (it's "dr_tier"), so setattr() below silently created a
    # throwaway instance attribute that was never persisted; separately,
    # calc_tier() returns an int (1/2/3) which wouldn't have matched the
    # dr_tier column's DrTier string-enum anyway. dr_tier is a normal client-
    # supplied field on BacklinkUpdate now (matches BacklinkCreate) — trust it
    # directly instead of re-deriving it here.
    if updates.get("status") == "lost" and not link.lost_at:
        updates["lost_at"] = date.today()
    for k, v in updates.items():
        setattr(link, k, v)
    db.commit()
    db.refresh(link)
    return _ser_link(link)


@router.delete("/backlinks/{link_id}")
def delete_backlink(link_id: int, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    link = db.query(Backlink).filter(Backlink.id == link_id).first()
    if link:
        assert_workspace_access(link.workspace_id, current_user)
        db.delete(link)
        db.commit()
    return {"success": True}

@router.get("/backlinks/{link_id}/health-history")
def get_health_history(link_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_active_user)):
    link = db.query(Backlink).filter(Backlink.id == link_id).first()
    if not link:
        raise HTTPException(404, "Backlink not found")
    assert_workspace_access(link.workspace_id, current_user)
    logs = db.query(BacklinkHistory).filter(
        BacklinkHistory.backlink_id == link_id,
    ).order_by(BacklinkHistory.checked_at.desc()).limit(50).all()
    return {"logs": [{"id": h.id, "status": h.status, "http_status": h.http_status,
                      "response_ms": h.response_ms, "anchor_text": h.anchor_text,
                      "checked_at": h.checked_at.isoformat() if h.checked_at else None} for h in logs]}




# ══════════════════════════════════════════════════════════════════
#  3. IMPORT CSV
# ══════════════════════════════════════════════════════════════════

COLUMN_MAPS = {
    "ahrefs": {"source_url": "Referring page URL", "target_url": "URL to", "anchor_text": "Anchor",
               "domain_rating": "DR", "link_type": "Type", "ref_domain_traffic": "Traffic",
               "first_seen_at": "First seen", "lost_at": "Lost"},
    "semrush": {"source_url": "Source URL", "target_url": "Target URL", "anchor_text": "Anchor Text",
                "domain_rating": "Authority Score", "link_type": "Rel",
                "first_seen_at": "First Seen", "lost_at": "Last Seen"},
    "moz": {"source_url": "Page URL", "target_url": "Link URL", "anchor_text": "Anchor Text",
            "domain_rating": "DA", "link_type": "Type", "first_seen_at": "First Crawled"},
    "manual": {"source_url": "source_url", "target_url": "target_url", "anchor_text": "anchor_text",
               "domain_rating": "domain_rating", "link_type": "link_type", "first_seen_at": "first_seen_at"},
}


@router.post("/backlinks/import/csv")
def import_csv(
    workspace_id: int = Depends(require_workspace_access),
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db),
):
    contents = file.file.read()

    from app.services.csv_import import parse_csv_file
    try:
        rows, tool, count = parse_csv_file(contents, workspace_id)
    except Exception as e:
        raise HTTPException(400, f"Error parsing CSV: {e}")

    job = LinkImportJob(workspace_id=workspace_id, source=tool, status="processing",
                        total_rows=count, file_name=file.filename,
                        started_at=datetime.now(timezone.utc))
    db.add(job)
    db.commit()
    db.refresh(job)

    if background_tasks:
        background_tasks.add_task(_process_csv_import, job.id, workspace_id, rows, tool)
    else:
        _process_csv_import(job.id, workspace_id, rows, tool)

    return {"job_id": job.id, "total_rows": count, "tool": tool, "message": f"Đang import {count} backlinks..."}


def _process_csv_import(job_id: int, workspace_id: int, rows: list, source: str):
    db = SessionLocal()
    imported = skipped = 0
    errors = []
    try:
        for i, row_data in enumerate(rows):
            try:
                src_url = row_data.get("source_url", "").strip()
                if not src_url:
                    skipped += 1
                    continue
                exists = db.query(Backlink).filter(
                    Backlink.workspace_id == workspace_id, Backlink.source_url == src_url,
                ).first()
                if exists:
                    skipped += 1
                    continue
                
                bl = Backlink(**row_data)
                db.add(bl)
                imported += 1
                if imported % 100 == 0:
                    db.commit()
            except Exception as e:
                errors.append({"row": i + 2, "error": str(e)})
        db.commit()

        job = db.query(LinkImportJob).filter(LinkImportJob.id == job_id).first()
        if job:
            job.status = "completed"
            job.imported_count = imported
            job.skipped_count = skipped
            job.error_count = len(errors)
            job.error_log = errors[:50]
            job.completed_at = datetime.now(timezone.utc)
            db.commit()
    except Exception as e:
        logger.error("CSV import failed: %s", e, exc_info=True)
    finally:
        db.close()


@router.get("/backlinks/import/{job_id}/status")
def get_import_status(job_id: int, db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_active_user)):
    job = db.query(LinkImportJob).filter(LinkImportJob.id == job_id).first()
    if not job:
        raise HTTPException(404, "Import job not found")
    assert_workspace_access(job.workspace_id, current_user)
    done = job.imported_count + job.skipped_count + job.error_count
    return {"status": job.status, "total_rows": job.total_rows,
            "imported_count": job.imported_count, "skipped_count": job.skipped_count,
            "error_count": job.error_count,
            "progress": round(done / max(job.total_rows, 1) * 100)}


# ══════════════════════════════════════════════════════════════════
#  4. HEALTH CHECK
# ══════════════════════════════════════════════════════════════════

@router.post("/backlinks/{link_id}/check")
def check_single_link(link_id: int, background_tasks: BackgroundTasks, db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_active_user)):
    link = db.query(Backlink).filter(Backlink.id == link_id).first()
    if not link:
        raise HTTPException(404, "Backlink not found")
    assert_workspace_access(link.workspace_id, current_user)
    background_tasks.add_task(_bg_check_link, link_id, link.workspace_id)
    return {"message": "Đang kiểm tra link..."}


@router.post("/check-now")
def check_all_links(workspace_id: int = Depends(require_workspace_access), background_tasks: BackgroundTasks = None,
                    db: Session = Depends(get_db)):
    ids = [l.id for l in db.query(Backlink.id).filter(
        Backlink.workspace_id == workspace_id, Backlink.status.in_(["active", "pending"]),
    ).all()]
    if background_tasks:
        background_tasks.add_task(_bg_check_batch, ids, workspace_id)
    return {"message": f"Đang kiểm tra {len(ids)} links...", "count": len(ids)}


def _bg_check_link(link_id: int, workspace_id: int):
    import httpx
    db = SessionLocal()
    try:
        link = db.query(Backlink).filter(Backlink.id == link_id).first()
        if not link:
            return

        import asyncio
        from app.services.link_spider import check_single_backlink
        
        # Gọi LinkSpider (async wrapper)
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Fallback if somehow already in event loop
                import threading
                def _run_async(coro):
                    res = []
                    def _t():
                        l = asyncio.new_event_loop()
                        res.append(l.run_until_complete(coro))
                        l.close()
                    t = threading.Thread(target=_t)
                    t.start()
                    t.join()
                    return res[0]
                spider_result = _run_async(check_single_backlink(source_url=link.source_url, target_url=link.target_url or ""))
            else:
                spider_result = loop.run_until_complete(check_single_backlink(source_url=link.source_url, target_url=link.target_url or ""))
        except RuntimeError:
            spider_result = asyncio.run(check_single_backlink(source_url=link.source_url, target_url=link.target_url or ""))
        except Exception as e:
            logger.error("Spider exception: %s", e)
            spider_result = {"status": "broken", "http_status": 0, "response_ms": 0, "anchor_text": None, "link_type": "unknown"}

        http_status = spider_result.get("http_status") or 0
        resp_ms = spider_result.get("response_ms") or 0
        is_live = (spider_result.get("status") in ["active", "nofollow"])
        
        old_status = link.status
        new_status = spider_result.get("status")

        link.is_live = is_live
        link.http_status = http_status
        link.last_checked_at = datetime.now(timezone.utc)
        if spider_result.get("anchor_text"):
            link.anchor_text = spider_result["anchor_text"]
            
        link.status = new_status
        if not is_live and old_status == "active" and not link.lost_at:
            link.lost_at = date.today()

        log = BacklinkHistory(
            backlink_id=link_id, workspace_id=workspace_id,
            status=new_status, http_status=http_status, response_ms=resp_ms,
            anchor_text=link.anchor_text,
            checked_at=datetime.now(timezone.utc)
        )
        db.add(log)
        db.commit()
    except Exception as e:
        logger.error("Health check failed for link %d: %s", link_id, e)
    finally:
        db.close()


def _bg_check_batch(link_ids: list[int], workspace_id: int):
    for lid in link_ids:
        try:
            _bg_check_link(lid, workspace_id)
        except Exception as e:
            logger.error("Batch check error link %d: %s", lid, e)


# ══════════════════════════════════════════════════════════════════
#  5. OUTREACH CAMPAIGNS
# ══════════════════════════════════════════════════════════════════

@router.get("/outreach/campaigns")
def list_campaigns(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    items = db.query(OutreachCampaign).filter(
        OutreachCampaign.workspace_id == workspace_id,
    ).order_by(OutreachCampaign.created_at.desc()).all()
    return {"campaigns": [_ser_campaign(c) for c in items]}


@router.post("/outreach/campaigns")
def create_campaign(body: CampaignCreate, workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    c = OutreachCampaign(workspace_id=workspace_id, **body.dict())
    db.add(c)
    db.commit()
    db.refresh(c)
    return _ser_campaign(c)


@router.patch("/outreach/campaigns/{cid}")
def update_campaign(cid: int, body: CampaignUpdate, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    c = db.query(OutreachCampaign).filter(OutreachCampaign.id == cid).first()
    if not c:
        raise HTTPException(404, "Campaign not found")
    assert_workspace_access(c.workspace_id, current_user)
    for k, v in body.dict(exclude_unset=True).items():
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    return _ser_campaign(c)


@router.delete("/outreach/campaigns/{cid}")
def delete_campaign(cid: int, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    c = db.query(OutreachCampaign).filter(OutreachCampaign.id == cid).first()
    if c:
        assert_workspace_access(c.workspace_id, current_user)
        db.delete(c)
        db.commit()
    return {"success": True}


# ── Prospects ─────────────────────────────────────────────────

@router.get("/prospects/list")
def list_all_prospects(
    workspace_id: int = Query(...),
    status: Optional[str] = None, search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Every outreach prospect in a workspace, across all campaigns.

    The Link Building page has always called this path, but only the
    per-campaign route existed — so the prospect list silently stayed empty
    (the caller swallowed the 404). Returns a bare array: that is the shape
    the page already expects.
    """
    q = (
        db.query(OutreachProspect)
        .join(OutreachCampaign, OutreachProspect.campaign_id == OutreachCampaign.id)
        .filter(OutreachCampaign.workspace_id == workspace_id)
    )
    assert_workspace_access(workspace_id, current_user)
    if status:
        q = q.filter(OutreachProspect.status == status)
    if search:
        pat = f"%{search}%"
        q = q.filter(or_(OutreachProspect.prospect_domain.ilike(pat),
                         OutreachProspect.contact_name.ilike(pat)))
    items = q.order_by(OutreachProspect.domain_rating.desc()).all()
    return [_ser_prospect(p) for p in items]


@router.get("/outreach/campaigns/{cid}/prospects")
def list_prospects(
    cid: int, workspace_id: int = Query(...),
    status: Optional[str] = None, search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    campaign = db.query(OutreachCampaign).filter(OutreachCampaign.id == cid).first()
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    assert_workspace_access(campaign.workspace_id, current_user)
    q = db.query(OutreachProspect).filter(OutreachProspect.campaign_id == cid)
    if status:
        q = q.filter(OutreachProspect.status == status)
    if search:
        pat = f"%{search}%"
        q = q.filter(or_(OutreachProspect.prospect_domain.ilike(pat),
                         OutreachProspect.contact_name.ilike(pat)))
    items = q.order_by(OutreachProspect.domain_rating.desc()).all()

    funnel = {}
    for s in OUTREACH_STATUSES:
        funnel[s] = sum(1 for p in items if p.status == s)

    return {"prospects": [_ser_prospect(p) for p in items], "funnel": funnel,
            "total": len(items)}


def _campaign_in_workspace(db: Session, campaign_id: int, workspace_id: int) -> "OutreachCampaign":
    """A caller-supplied campaign_id must belong to the workspace being written to."""
    campaign = db.query(OutreachCampaign).filter(
        OutreachCampaign.id == campaign_id,
        OutreachCampaign.workspace_id == workspace_id,
    ).first()
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    return campaign


@router.post("/outreach/campaigns/{cid}/prospects")
def add_prospect(cid: int, body: ProspectCreate, workspace_id: int = Query(...),
                 db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_active_user)):
    campaign = db.query(OutreachCampaign).filter(OutreachCampaign.id == cid).first()
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    assert_workspace_access(campaign.workspace_id, current_user)
    domain = body.prospect_domain or _extract_domain(body.prospect_url)
    # Workspace comes from the authorized campaign, never from the query string.
    p = OutreachProspect(campaign_id=cid, workspace_id=campaign.workspace_id, prospect_domain=domain,
                         **body.dict(exclude={"prospect_domain"}))
    db.add(p)
    db.commit()
    db.refresh(p)
    _recalc_campaign(db, cid)
    return _ser_prospect(p)


@router.patch("/outreach/prospects/{pid}/status")
def update_prospect_status(pid: int, body: ProspectStatusUpdate, workspace_id: int = Query(...),
                           db: Session = Depends(get_db),
                           current_user: User = Depends(get_current_active_user)):
    p = db.query(OutreachProspect).filter(OutreachProspect.id == pid).first()
    if not p:
        raise HTTPException(404, "Prospect not found")
    assert_workspace_access(p.workspace_id, current_user)
    p.status = body.status
    if body.notes:
        p.notes = ((p.notes or "") + f"\n[{date.today()}] {body.notes}").strip()

    if body.status == "won" and body.link_url:
        p.link_url = body.link_url
        p.link_type = body.link_type
        p.link_received_at = datetime.now(timezone.utc)
        # The backlink belongs to the prospect's (authorized) workspace.
        ws = db.query(Workspace).filter(Workspace.id == p.workspace_id).first()
        target_domain = _extract_domain(ws.site_url) if ws and ws.site_url else ""
        # NOTE: tier=/source= aren't real Backlink column names (dr_tier/
        # data_source are) and target_domain (NOT NULL) was missing entirely
        # — same class of bug fixed in create_backlink above.
        bl = Backlink(workspace_id=p.workspace_id, source_url=body.link_url,
                      source_domain=p.prospect_domain, target_url="/",
                      target_domain=target_domain,
                      link_type=body.link_type or "dofollow",
                      domain_rating=p.domain_rating,
                      status="active", first_seen_at=date.today(),
                      outreach_prospect_id=p.id, data_source="outreach")
        bl.dr_tier = bl.dr_tier_value  # reuse the model's own DR→tier mapping
        db.add(bl)

    if body.status == "contacted":
        campaign = db.query(OutreachCampaign).filter(OutreachCampaign.id == p.campaign_id).first()
        p.last_email_at = datetime.now(timezone.utc)
        p.emails_sent = (p.emails_sent or 0) + 1
        if campaign:
            p.next_followup_at = datetime.now(timezone.utc) + timedelta(days=campaign.followup_days)

    db.commit()
    db.refresh(p)
    _recalc_campaign(db, p.campaign_id)
    return _ser_prospect(p)


@router.patch("/outreach/prospects/{pid}")
def update_prospect(pid: int, body: ProspectUpdate, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    p = db.query(OutreachProspect).filter(OutreachProspect.id == pid).first()
    if not p:
        raise HTTPException(404, "Prospect not found")
    assert_workspace_access(p.workspace_id, current_user)
    for k, v in body.dict(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return _ser_prospect(p)


# ── Emails ────────────────────────────────────────────────────

@router.post("/outreach/prospects/{pid}/email")
def log_email(pid: int, body: SendEmailPayload, workspace_id: int = Query(...),
              db: Session = Depends(get_db),
              current_user: User = Depends(get_current_active_user)):
    p = db.query(OutreachProspect).filter(OutreachProspect.id == pid).first()
    if not p:
        raise HTTPException(404, "Prospect not found")
    assert_workspace_access(p.workspace_id, current_user)
    e = OutreachEmail(prospect_id=pid, workspace_id=p.workspace_id, direction="sent",
                      subject=body.subject, body=body.body, email_type=body.email_type,
                      sent_at=datetime.now(timezone.utc), status="sent")
    db.add(e)
    p.last_email_at = datetime.now(timezone.utc)
    p.emails_sent = (p.emails_sent or 0) + 1
    db.commit()
    return {"success": True, "email_id": e.id}


@router.get("/outreach/prospects/{pid}/emails")
def get_prospect_emails(pid: int, db: Session = Depends(get_db),
                        current_user: User = Depends(get_current_active_user)):
    p = db.query(OutreachProspect).filter(OutreachProspect.id == pid).first()
    if not p:
        raise HTTPException(404, "Prospect not found")
    assert_workspace_access(p.workspace_id, current_user)
    emails = db.query(OutreachEmail).filter(OutreachEmail.prospect_id == pid).order_by(
        OutreachEmail.sent_at.asc()).all()
    return {"emails": [{"id": e.id, "direction": e.direction, "subject": e.subject,
                        "body": e.body, "email_type": e.email_type, "status": e.status,
                        "sent_at": e.sent_at.isoformat() if e.sent_at else None,
                        "is_opened": e.is_opened} for e in emails]}


# ══════════════════════════════════════════════════════════════════
#  6. BROKEN LINKS
# ══════════════════════════════════════════════════════════════════

@router.get("/broken-links")
def list_broken_links(workspace_id: int = Depends(require_workspace_access), fix_status: Optional[str] = None,
                      link_type: Optional[str] = None, page: int = 1, per_page: int = 50,
                      db: Session = Depends(get_db)):
    q = db.query(BrokenLink).filter(BrokenLink.workspace_id == workspace_id)
    if fix_status:
        q = q.filter(BrokenLink.fix_status == fix_status)
    if link_type:
        q = q.filter(BrokenLink.link_type == link_type)
    q = q.order_by(BrokenLink.first_found_at.desc())
    total = q.count()
    items = q.offset((page - 1) * per_page).limit(per_page).all()
    unfixed = db.query(BrokenLink).filter(
        BrokenLink.workspace_id == workspace_id, BrokenLink.fix_status == "unfixed").count()
    return {"items": [_ser_broken(b) for b in items], "total": total,
            "total_pages": -(-total // per_page), "unfixed": unfixed}


@router.get("/broken-links/export")
def export_broken_links(workspace_id: int = Depends(require_workspace_access),
                        fix_status: Optional[str] = None, link_type: Optional[str] = None,
                        db: Session = Depends(get_db)):
    """Export the broken links ALREADY stored for this workspace as CSV.

    Nothing is detected or generated here: rows only ever get into
    `broken_links` through POST /broken-links (manual entry / import). There
    is no automatic broken-link crawler in this codebase yet, so an empty
    table exports an empty CSV (headers only) rather than anything invented.
    """
    from fastapi.responses import Response

    q = db.query(BrokenLink).filter(BrokenLink.workspace_id == workspace_id)
    if fix_status:
        q = q.filter(BrokenLink.fix_status == fix_status)
    if link_type:
        q = q.filter(BrokenLink.link_type == link_type)
    rows = q.order_by(BrokenLink.first_found_at.desc()).all()

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "id", "source_url", "broken_url", "anchor_text", "link_type",
        "http_status", "error_type", "fix_status", "fix_suggestion",
        "notes", "first_found_at", "last_checked_at", "fixed_at",
    ])
    for b in rows:
        w.writerow([
            b.id, b.source_url, b.broken_url, b.anchor_text or "", b.link_type or "",
            b.http_status if b.http_status is not None else "", b.error_type or "",
            b.fix_status or "", b.fix_suggestion or "", b.notes or "",
            b.first_found_at.isoformat() if b.first_found_at else "",
            b.last_checked_at.isoformat() if b.last_checked_at else "",
            b.fixed_at.isoformat() if b.fixed_at else "",
        ])

    filename = f"broken-links-ws{workspace_id}-{datetime.now(timezone.utc).date()}.csv"
    # UTF-8 BOM so Excel renders Vietnamese anchor text / notes correctly.
    return Response(
        content="﻿" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/broken-links")
def create_broken_link(body: BrokenLinkCreate, workspace_id: int = Depends(require_workspace_access),
                       db: Session = Depends(get_db)):
    bl = BrokenLink(workspace_id=workspace_id, **body.dict())
    db.add(bl)
    db.commit()
    db.refresh(bl)
    return _ser_broken(bl)


@router.patch("/broken-links/{bid}")
def update_broken_link(bid: int, body: BrokenLinkUpdate, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_active_user)):
    bl = db.query(BrokenLink).filter(BrokenLink.id == bid).first()
    if not bl:
        raise HTTPException(404, "Broken link not found")
    assert_workspace_access(bl.workspace_id, current_user)
    updates = body.dict(exclude_unset=True)
    if updates.get("fix_status") == "fixed":
        updates["fixed_at"] = datetime.now(timezone.utc)
    for k, v in updates.items():
        setattr(bl, k, v)
    db.commit()
    return {"success": True}


# ══════════════════════════════════════════════════════════════════
#  7. COMPETITOR ANALYSIS + GAP
# ══════════════════════════════════════════════════════════════════

@router.get("/competitors")
def list_competitors(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    items = db.query(CompetitorDomain).filter(CompetitorDomain.workspace_id == workspace_id).all()
    return {"competitors": [{"id": c.id, "domain": c.domain, "label": c.label,
                             "domain_rating": c.domain_rating, "domain_authority": c.domain_authority,
                             "total_backlinks": c.total_backlinks, "referring_domains": c.referring_domains,
                             "organic_traffic": c.organic_traffic,
                             "last_synced_at": c.last_synced_at.isoformat() if c.last_synced_at else None,
                             } for c in items]}


@router.post("/competitors")
def add_competitor(body: CompetitorCreate, workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    domain = _extract_domain(body.domain)
    c = CompetitorDomain(workspace_id=workspace_id, domain=domain, label=body.label,
                         domain_rating=body.domain_rating, domain_authority=body.domain_authority)
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "domain": c.domain}


@router.delete("/competitors/{cid}")
def delete_competitor(cid: int, db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_active_user)):
    c = db.query(CompetitorDomain).filter(CompetitorDomain.id == cid).first()
    if c:
        assert_workspace_access(c.workspace_id, current_user)
        db.delete(c)
        db.commit()
    return {"success": True}


@router.get("/competitors/{cid}/gap")
def get_link_gap(cid: int, workspace_id: int = Query(...), dr_min: int = 20,
                 page: int = 1, per_page: int = 50, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_active_user)):
    competitor = db.query(CompetitorDomain).filter(CompetitorDomain.id == cid).first()
    if not competitor:
        raise HTTPException(404, "Competitor not found")
    assert_workspace_access(competitor.workspace_id, current_user)
    q = db.query(CompetitorBacklink).filter(
        CompetitorBacklink.competitor_id == cid,
        CompetitorBacklink.we_have_link == False,  # noqa: E712
        CompetitorBacklink.domain_rating >= dr_min,
    ).order_by(CompetitorBacklink.domain_rating.desc())
    total = q.count()
    items = q.offset((page - 1) * per_page).limit(per_page).all()
    return {"opportunities": [{"id": i.id, "source_domain": i.source_domain,
                               "source_url": i.source_url, "anchor_text": i.anchor_text,
                               "domain_rating": i.domain_rating, "link_type": i.link_type,
                               "in_outreach": i.in_outreach,
                               "first_seen": i.first_seen.isoformat() if i.first_seen else None,
                               } for i in items],
            "total": total, "total_pages": -(-total // per_page)}


@router.post("/competitors/gap/{gap_id}/add-outreach")
def add_gap_to_outreach(gap_id: int, campaign_id: int = Query(...),
                        workspace_id: int = Query(...), db: Session = Depends(get_db),
                        current_user: User = Depends(get_current_active_user)):
    gap = db.query(CompetitorBacklink).filter(CompetitorBacklink.id == gap_id).first()
    if not gap:
        raise HTTPException(404, "Gap link not found")
    assert_workspace_access(gap.workspace_id, current_user)
    _campaign_in_workspace(db, campaign_id, gap.workspace_id)
    p = OutreachProspect(campaign_id=campaign_id, workspace_id=gap.workspace_id,
                         prospect_url=gap.source_url or f"https://{gap.source_domain}",
                         prospect_domain=gap.source_domain, domain_rating=gap.domain_rating,
                         status="new")
    db.add(p)
    gap.in_outreach = True
    gap.outreach_prospect_id = p.id
    db.commit()
    _recalc_campaign(db, campaign_id)
    return {"success": True, "prospect_id": p.id}


# ══════════════════════════════════════════════════════════════════
#  8. VELOCITY SNAPSHOT
# ══════════════════════════════════════════════════════════════════

@router.get("/velocity")
def get_velocity(workspace_id: int = Depends(require_workspace_access), limit: int = 24, db: Session = Depends(get_db)):
    items = db.query(LinkVelocitySnapshot).filter(
        LinkVelocitySnapshot.workspace_id == workspace_id,
    ).order_by(LinkVelocitySnapshot.snapshot_date.desc()).limit(limit).all()
    history = [{"id": v.id, "date": v.snapshot_date.isoformat() if v.snapshot_date else None,
                "total": v.total_backlinks, "domains": v.referring_domains,
                "dofollow": v.dofollow_count, "nofollow": v.nofollow_count,
                "gained": v.gained_this_period, "lost": v.lost_this_period,
                "net": v.net_links, "avg_dr": v.avg_dr,
                "tier1": v.tier1_count, "tier2": v.tier2_count, "tier3": v.tier3_count,
                "risk": v.velocity_risk} for v in reversed(items)]
    return {"history": history, "total_snapshots": len(items)}


@router.post("/velocity/snapshot")
def take_snapshot_now(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    _take_velocity_snapshot_sync(workspace_id, db)
    return {"success": True, "message": "Snapshot taken"}


def _take_velocity_snapshot_sync(workspace_id: int, db: Session):
    today = date.today()
    exists = db.query(LinkVelocitySnapshot).filter(
        LinkVelocitySnapshot.workspace_id == workspace_id,
        LinkVelocitySnapshot.snapshot_date == today,
    ).first()
    if exists:
        return

    links = db.query(Backlink).filter(Backlink.workspace_id == workspace_id,
                                      Backlink.status == "active").all()
    week_ago = today - timedelta(days=7)
    gained = db.query(Backlink).filter(
        Backlink.workspace_id == workspace_id, Backlink.first_seen_at >= week_ago,
        Backlink.status == "active").count()
    lost = db.query(Backlink).filter(
        Backlink.workspace_id == workspace_id, Backlink.lost_at >= week_ago,
        Backlink.status == "lost").count()

    ref_domains = len(set(l.source_domain for l in links))
    avg_dr = round(sum(l.domain_rating for l in links) / max(len(links), 1), 1)

    snap = LinkVelocitySnapshot(
        workspace_id=workspace_id, snapshot_date=today,
        total_backlinks=len(links), referring_domains=ref_domains,
        dofollow_count=sum(1 for l in links if l.link_type == "dofollow"),
        nofollow_count=sum(1 for l in links if l.link_type != "dofollow"),
        gained_this_period=gained, lost_this_period=lost, net_links=gained - lost,
        velocity_per_day=round(gained / 7, 2),
        avg_dr=avg_dr,
        tier1_count=sum(1 for l in links if (l.dr_tier.value if hasattr(l.dr_tier, "value") else str(l.dr_tier)) in ["premium", "high"]),
        tier2_count=sum(1 for l in links if (l.dr_tier.value if hasattr(l.dr_tier, "value") else str(l.dr_tier)) == "medium"),
        tier3_count=sum(1 for l in links if (l.dr_tier.value if hasattr(l.dr_tier, "value") else str(l.dr_tier)) == "low"),
    )
    db.add(snap)
    db.commit()


# ══════════════════════════════════════════════════════════════════
#  9. FOLLOW-UP CHECK (called by scheduler)
# ══════════════════════════════════════════════════════════════════

@router.post("/outreach/check-followups")
def check_due_followups(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    due = db.query(OutreachProspect).filter(
        OutreachProspect.workspace_id == workspace_id,
        OutreachProspect.status.in_(["contacted", "followed_up"]),
        OutreachProspect.next_followup_at <= now,
        OutreachProspect.emails_sent < 3,
    ).all()
    return {"due_count": len(due),
            "prospects": [_ser_prospect(p) for p in due]}


# ══════════════════════════════════════════════════════════════════
#  10. CONSTANTS (for frontend)
# ══════════════════════════════════════════════════════════════════

@router.get("/constants")
def get_constants():
    return {"link_statuses": LINK_STATUSES, "outreach_statuses": OUTREACH_STATUSES,
            "link_categories": LINK_CATEGORIES, "column_maps": COLUMN_MAPS}

# ══════════════════════════════════════════════════════════════════
#  11. ALERTS
# ══════════════════════════════════════════════════════════════════

@router.get("/alerts")
def list_alerts(workspace_id: int = Depends(require_workspace_access), unread_only: bool = False, db: Session = Depends(get_db)):
    q = db.query(BacklinkAlert).filter(BacklinkAlert.workspace_id == workspace_id)
    if unread_only:
        q = q.filter(BacklinkAlert.is_read == False)
    alerts = q.order_by(BacklinkAlert.created_at.desc()).limit(50).all()
    return {"alerts": [{"id": a.id, "backlink_id": a.backlink_id,
                        "alert_type": getattr(a.alert_type, "value", str(a.alert_type)),
                        "severity": getattr(a.severity, "value", str(a.severity)),
                        "message": a.message, "is_read": a.is_read,
                        "created_at": a.created_at.isoformat() if a.created_at else None} for a in alerts]}

@router.patch("/alerts/{alert_id}/read")
def mark_alert_read(alert_id: int, workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    alert = db.query(BacklinkAlert).filter(BacklinkAlert.id == alert_id, BacklinkAlert.workspace_id == workspace_id).first()
    if alert:
        alert.is_read = True
        db.commit()
    return {"success": True}

# ══════════════════════════════════════════════════════════════════
#  12. DISAVOW EXPORT
# ══════════════════════════════════════════════════════════════════

@router.get("/disavow-export")
def export_disavow(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    from fastapi.responses import PlainTextResponse
    links = db.query(Backlink).filter(Backlink.workspace_id == workspace_id, Backlink.is_disavowed == True).all()
    
    lines = ["# Disavow exported by GenSeo AI", f"# Date: {datetime.now(timezone.utc).date()}", ""]
    domain_disavowed = set()
    url_disavowed = []
    
    for l in links:
        # Giả định: nếu source_url không có path dài thì disavow domain, khác thì url
        path = getattr(urlparse(l.source_url), "path", "")
        if path in ("", "/"):
            domain_disavowed.add(f"domain:{l.source_domain}")
        else:
            url_disavowed.append(l.source_url)
            
    for d in sorted(domain_disavowed):
        lines.append(d)
    for u in sorted(url_disavowed):
        lines.append(u)
        
    content = "\n".join(lines)
    return PlainTextResponse(content, media_type="text/plain", headers={"Content-Disposition": f"attachment; filename=disavow_{workspace_id}.txt"})

# ══════════════════════════════════════════════════════════════════
#  13. SCHEDULES
# ══════════════════════════════════════════════════════════════════

@router.post("/schedules")
def update_schedule(body: ScheduleUpdate, workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    from app.models.workspace import Workspace
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    target_domain = ""
    if ws and getattr(ws, "site_url", None):
        target_domain = getattr(urlparse(ws.site_url), "netloc", "").removeprefix("www.")
        
    sched = db.query(BacklinkCheckSchedule).filter(BacklinkCheckSchedule.workspace_id == workspace_id).first()
    if not sched:
        sched = BacklinkCheckSchedule(workspace_id=workspace_id, target_domain=target_domain)
        db.add(sched)
    
    sched.weekly_enabled = body.weekly_enabled
    sched.daily_vip = body.daily_vip
    db.commit()
    
    return {"success": True, "message": "Schedule updated"}

# ══════════════════════════════════════════════════════════════════
#  14. IMPORT GSC / AHREFS / MOZ CSV
# ══════════════════════════════════════════════════════════════════

@router.post("/import/csv")
async def import_csv_gsc(
    workspace_id: int = Depends(require_workspace_access),
    source: str = Query("gsc", description="gsc / ahrefs / moz"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    content = await file.read()
    try:
        decoded = content.decode("utf-8")
    except UnicodeDecodeError:
        decoded = content.decode("iso-8859-1", errors="ignore")
    
    reader = csv.DictReader(io.StringIO(decoded))
    rows = list(reader)
    if not rows:
        return {"error": "Empty CSV file"}
        
    imported = 0
    skipped = 0
    
    for idx, row in enumerate(rows):
        source_url = row.get("URL") or row.get("Link") or row.get("Source URL") or row.get("Linking page") or row.get("Site")
        if not source_url:
            skipped += 1
            continue
            
        if not source_url.startswith("http"):
            source_url = "https://" + source_url
            
        source_domain = _extract_domain(source_url)
        target = row.get("Target page") or row.get("Target URL") or "/"
        anchor = row.get("Anchor text") or row.get("Anchor") or ""
        
        exists = db.query(Backlink).filter(
            Backlink.workspace_id == workspace_id,
            Backlink.source_url == source_url,
            Backlink.target_url == target
        ).first()
        
        if exists:
            skipped += 1
            continue
            
        b = Backlink(
            workspace_id=workspace_id,
            target_domain=_extract_domain(target) if target != "/" else "",
            target_url=target,
            source_url=source_url,
            source_domain=source_domain,
            anchor_text=anchor,
            link_type="unknown",
            status="active",
            data_source="gsc" if source == "gsc" else "csv_import"
        )
        db.add(b)
        imported += 1
        
    db.commit()
    return {"message": "Import success", "imported": imported, "skipped": skipped, "total": len(rows)}

# ══════════════════════════════════════════════════════════════════
#  15. PRO-LEVEL UPGRADES (Anchor Text, Link Gap, Check Index)
# ══════════════════════════════════════════════════════════════════

@router.get("/analytics/anchor-text")
def anchor_text_cloud(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    links = db.query(Backlink).filter(Backlink.workspace_id == workspace_id, Backlink.status == "active").all()
    from collections import Counter
    # count non-empty anchors
    anchors = [l.anchor_text.lower().strip() for l in links if l.anchor_text]
    total = len(anchors)
    if total == 0:
        return {"words": [], "over_optimized": False, "top_exact_match_pct": 0}
        
    counts = Counter(anchors)
    top_anchor, top_count = counts.most_common(1)[0]
    pct = round(top_count / total * 100, 1)
    
    # words for cloud
    words = [{"text": k, "value": v} for k, v in counts.items()]
    
    return {
        "words": sorted(words, key=lambda x: x["value"], reverse=True)[:50],
        "over_optimized": pct >= 20,
        "top_exact_match_pct": pct,
        "top_anchor": top_anchor,
        "total_analyzed": total
    }

@router.post("/competitor-gap/push-to-outreach")
def push_gap_to_outreach(
    workspace_id: int = Depends(require_workspace_access),
    campaign_id: int = Query(...),
    db: Session = Depends(get_db)
):
    _campaign_in_workspace(db, campaign_id, workspace_id)
    gaps = db.query(CompetitorBacklink).filter(
        CompetitorBacklink.workspace_id == workspace_id,
        CompetitorBacklink.we_have_link == False,
        CompetitorBacklink.in_outreach == False
    ).limit(50).all()
    
    pushed = 0
    for g in gaps:
        p = OutreachProspect(
            campaign_id=campaign_id,
            workspace_id=workspace_id,
            prospect_domain=g.source_domain,
            prospect_url=g.source_url,
            domain_rating=g.domain_rating,
            status="new"
        )
        db.add(p)
        g.in_outreach = True
        g.outreach_prospect_id = p.id
        pushed += 1
        
    db.commit()
    _recalc_campaign(db, campaign_id)
    return {"message": f"Đã đẩy {pushed} domain rỗng sang Outreach", "pushed": pushed}

@router.post("/indexing/check-backlinks")
async def check_backlinks_indexing_status(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db)
):
    """Kiểm index THẬT cho backlink (trang trên site bên khác): tra Google `site:<url>` qua
    DataForSEO (khoá của khách). Google Indexing API không dùng được cho trang không sở hữu.
    Chưa cấu hình DataForSEO → báo rõ, KHÔNG ghi gì (từng ghi is_indexed bằng random.choice()).
    Mỗi lượt tối đa 50 link chưa index / chưa kiểm; link tra lỗi giữ nguyên trạng thái cũ."""
    from app.services.dataforseo_service import dataforseo_service
    from app.services.social_backlink_service import SocialBacklinkService
    links = db.query(Backlink).filter(
        Backlink.workspace_id == workspace_id,
        or_(Backlink.is_indexed == None, Backlink.is_indexed == False)
    ).limit(50).all()
    if not dataforseo_service._configured:
        return {
            "success": False,
            "message": ("Chưa nhập khoá DataForSEO (Cài đặt › Khoá API) — chưa kiểm được index thật. "
                        "Không có link nào bị thay đổi trạng thái."),
            "checked": 0, "indexed": 0, "eligible_count": len(links),
        }
    found = await SocialBacklinkService.serp_index_check([l.source_url for l in links])
    now = datetime.utcnow()
    indexed = 0
    for l in links:
        if l.source_url in found:
            l.is_indexed = found[l.source_url]
            l.index_checked_at = now
            indexed += int(found[l.source_url])
    db.commit()
    return {
        "success": True,
        "message": f"Đã kiểm {len(found)}/{len(links)} link: {indexed} đã được Google index.",
        "checked": len(found), "indexed": indexed, "eligible_count": len(links),
        "failed_checks": len(links) - len(found),
    }
