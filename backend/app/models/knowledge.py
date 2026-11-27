"""
GenSeo AI — SEO Intelligence OS (Knowledge Layer)  ★  Slice 1
=============================================================
Living-knowledge tables for the SEO/Google/AI-Search policy system.

Slice 1 is intentionally LEAN: 2 tables. Topics / score-breakdown / affected
modules live as JSON columns on knowledge_items (not separate tables yet) — the
normalized policy_rules / impacts / approvals tables come in Slice 2/3.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Index,
)

from app.models.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class KnowledgeSource(Base):
    """A monitored source (RSS/Atom feed). Tier drives how much authority its
    items carry — only Tier 1 (official/canonical) may reach high confidence."""

    __tablename__ = "knowledge_sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    feed_url = Column(String(1000), nullable=False)
    site_url = Column(String(1000), nullable=True)
    tier = Column(Integer, default=2)                # 1 official, 2 industry, 3 watchlist
    source_type = Column(String(40), default="industry")  # official|industry|watchlist
    is_active = Column(Boolean, default=True)
    credibility_score = Column(Integer, default=50)  # 0-100, baseline authority
    last_fetched_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow)


class KnowledgeItem(Base):
    """A single ingested knowledge item, scored deterministically (no AI)."""

    __tablename__ = "knowledge_items"
    __table_args__ = (
        UniqueConstraint("canonical_url", name="uq_knowledge_canonical_url"),
        Index("ix_knowledge_importance", "importance_score"),
        Index("ix_knowledge_published", "published_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, nullable=True, index=True)
    source_name = Column(String(200), nullable=True)   # denormalized for display
    source_tier = Column(Integer, default=2)

    title = Column(String(1000), nullable=False)
    canonical_url = Column(String(1000), nullable=False)
    summary = Column(Text, nullable=True)              # normalized snippet (no AI)

    published_at = Column(DateTime, nullable=True)
    discovered_at = Column(DateTime, default=_utcnow)

    topics = Column(JSON, default=list)                # ["spam_policy", ...]
    affected_modules = Column(JSON, default=list)      # ["content_engine", ...]
    actionable = Column(Boolean, default=False)

    importance_score = Column(Integer, default=0)
    score_breakdown = Column(JSON, default=dict)       # {authority, trigger, ...}
    level = Column(String(20), default="low")          # low|watchlist|medium|high|critical
    confidence = Column(String(20), default="low")     # high(tier1)|medium(tier2)|low(tier3)

    # advisory-only in Slice 1 (policy candidates come in Slice 2)
    status = Column(String(20), default="new")         # new|watch|feed|alerted|archived
    is_alert = Column(Boolean, default=False)          # qualifies for banner/digest

    created_at = Column(DateTime, default=_utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source_name": self.source_name,
            "source_tier": self.source_tier,
            "title": self.title,
            "canonical_url": self.canonical_url,
            "summary": self.summary,
            "published_at": str(self.published_at) if self.published_at else None,
            "discovered_at": str(self.discovered_at) if self.discovered_at else None,
            "topics": self.topics or [],
            "affected_modules": self.affected_modules or [],
            "actionable": self.actionable,
            "importance_score": self.importance_score,
            "score_breakdown": self.score_breakdown or {},
            "level": self.level,
            "confidence": self.confidence,
            "status": self.status,
            "is_alert": self.is_alert,
        }


class PolicyRule(Base):
    """A policy candidate/rule derived from one or more knowledge items.
    Lifecycle: advisory → recommended → enforced → archived. NEVER auto-enforced
    — enforcement requires human approval (Slice 3 wires enforced policies into
    module guardrails; Slice 2 is the data + approval lifecycle)."""

    __tablename__ = "policy_rules"
    __table_args__ = (Index("ix_policy_status", "status"),)

    id = Column(Integer, primary_key=True, index=True)
    policy_key = Column(String(80), nullable=True, index=True)   # primary topic key
    title = Column(String(500), nullable=False)
    summary = Column(Text, nullable=True)
    why_it_matters = Column(Text, nullable=True)
    risk_if_ignored = Column(Text, nullable=True)

    severity = Column(String(20), default="medium")             # low|medium|high|critical
    confidence_level = Column(String(20), default="medium")     # high|medium|low
    importance_score = Column(Integer, default=0)
    status = Column(String(20), default="recommended")          # advisory|recommended|enforced|archived
    version = Column(Integer, default=1)
    scope = Column(String(40), default="global")

    affected_modules = Column(JSON, default=list)               # ["content_engine", ...]
    recommendation_by_module = Column(JSON, default=dict)       # {module: "do X"}
    source_item_ids = Column(JSON, default=list)               # [knowledge_item.id, ...]
    source_tiers = Column(JSON, default=list)

    created_by = Column(Integer, nullable=True)
    created_by_email = Column(String(255), nullable=True)
    approved_by = Column(Integer, nullable=True)
    approved_by_email = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=_utcnow)
    approved_at = Column(DateTime, nullable=True)
    activated_at = Column(DateTime, nullable=True)
    archived_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    def to_dict(self, with_sources: bool = False) -> dict:
        d = {
            "id": self.id,
            "policy_key": self.policy_key,
            "title": self.title,
            "summary": self.summary,
            "why_it_matters": self.why_it_matters,
            "risk_if_ignored": self.risk_if_ignored,
            "severity": self.severity,
            "confidence_level": self.confidence_level,
            "importance_score": self.importance_score,
            "status": self.status,
            "version": self.version,
            "scope": self.scope,
            "affected_modules": self.affected_modules or [],
            "recommendation_by_module": self.recommendation_by_module or {},
            "source_count": len(self.source_item_ids or []),
            "source_tiers": self.source_tiers or [],
            "created_by_email": self.created_by_email,
            "approved_by_email": self.approved_by_email,
            "created_at": str(self.created_at) if self.created_at else None,
            "approved_at": str(self.approved_at) if self.approved_at else None,
            "activated_at": str(self.activated_at) if self.activated_at else None,
        }
        if with_sources:
            d["source_item_ids"] = self.source_item_ids or []
        return d


class KnowledgeSetting(Base):
    """Tiny key/value store for module-level flags — notably the guardrails
    KILL-SWITCH (`guardrails_enabled`) so a bad enforced policy can be
    neutralised instantly without un-approving each one."""

    __tablename__ = "knowledge_settings"

    key = Column(String(80), primary_key=True)
    value = Column(String(255), nullable=True)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)


class PolicyApproval(Base):
    """Audit trail for every policy lifecycle action (approval timeline)."""

    __tablename__ = "policy_approvals"
    __table_args__ = (Index("ix_policy_approval_rule", "policy_rule_id"),)

    id = Column(Integer, primary_key=True, index=True)
    policy_rule_id = Column(Integer, nullable=False, index=True)
    reviewer_user_id = Column(Integer, nullable=True)
    reviewer_email = Column(String(255), nullable=True)
    action = Column(String(30), nullable=False)   # created|approve|request_changes|archive|rollback|deactivate
    from_status = Column(String(20), nullable=True)
    to_status = Column(String(20), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "action": self.action,
            "from_status": self.from_status,
            "to_status": self.to_status,
            "reviewer_email": self.reviewer_email,
            "notes": self.notes,
            "created_at": str(self.created_at) if self.created_at else None,
        }
