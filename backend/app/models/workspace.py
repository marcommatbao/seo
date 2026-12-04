"""
GenSeo AI — Workspace Model  ★  v7.1
======================================
SQLAlchemy model for Multi-site Workspace management.
Supports WordPress (App Password) and Next.js + MySQL (API Key) platforms.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import false, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from app.models.database import Base
import app.models.account  # noqa: F401  — đăng ký bảng accounts/plans cho khoá ngoại account_id
from app.core.encrypted_types import EncryptedString  # encrypts secrets at rest


class Workspace(Base):
    """Multi-site Workspace — mỗi row = 1 website (WordPress hoặc Next.js)."""

    __tablename__ = "workspaces"
    # SaaS Phase 1: unique theo khách, không phải toàn bảng — hai khách được
    # theo dõi cùng một tên miền, và khách B thêm URL khách A từng xoá không
    # còn "hồi sinh" workspace của A.
    __table_args__ = (UniqueConstraint("account_id", "site_url", name="ux_workspaces_account_site"),)

    publishing_enabled = Column(Boolean, nullable=False, default=False, server_default=false())

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    # Khách sở hữu website. NULL chỉ tồn tại trước backfill (main.py gán account 1).
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True, index=True)
    name = Column(String(255), nullable=False, comment="Tên site (hiển thị)")
    site_url = Column(String(500), nullable=False, comment="URL website")

    # ── Platform Type (v7.1) ──────────────────────────────────────────
    platform_type = Column(String(20), default="wordpress", nullable=False,
                           comment="wordpress | nextjs | matbao_news")
    nextjs_api_url = Column(String(500), nullable=True,
                            comment="Base URL Next.js site (VD: https://matbao.net)")
    nextjs_api_key = Column(EncryptedString, nullable=True,
                            comment="API Key để xác thực với Next.js API (encrypted at rest)")

    # ── Public URL pattern (headless: CMS host ≠ public host) ─────────
    # WordPress REST returns its own permalink (VD https://image-wp.matbao.in/<slug>/)
    # which is NOT the page readers see (https://matbao.in/articles/<slug>).
    # Without this, Internal Links compares and inserts the CMS URL or a
    # legacy one and produces dead links. Empty = normal WordPress site.
    public_url_pattern = Column(String(500), nullable=True,
                                comment="Mẫu URL công khai của bài viết, VD: https://matbao.in/articles/{slug}")
    # Where the WordPress REST API actually lives. On a headless site that is
    # NOT site_url — matbao.in serves a Next.js app and answers 404 on
    # /wp-json, while the content sits on image-wp.matbao.in. Empty = use
    # site_url, which is right for an ordinary WordPress install.
    wp_api_url = Column(String(500), nullable=True,
                        comment="Base URL WordPress REST nếu khác site_url, VD: https://image-wp.matbao.in")

    # ── Headless CMS (site đã rời WordPress, VD matbao.in) ────────────
    # This CMS authenticates with email+password only — it exposes no API-key
    # mechanism — so GenSeo has to hold a real account and log in as it. Every
    # article it publishes is attributed to that account.
    cms_username = Column(String(255), nullable=True,
                          comment="Email đăng nhập CMS headless")
    cms_password = Column(EncryptedString, nullable=True,
                          comment="Mật khẩu tài khoản CMS (encrypted at rest)")
    cms_default_category_id = Column(String(64), nullable=True,
                                     comment="Chuyên mục mặc định khi đăng (ObjectId)")

    # ── matbao.net News (Tin tức) API ─────────────────────────────────
    news_api_url = Column(String(500), nullable=True,
                          comment="News API base URL (VD: https://api-ai.matbao.com/api/News)")
    news_api_key = Column(EncryptedString, nullable=True,
                          comment="X-Api-Key cho News API (encrypted at rest; dev cấp khi go-live)")
    news_default_machuyenmuc = Column(Integer, nullable=True,
                                      comment="Chuyên mục mặc định: 1=Tin công ty,2=Tin công nghệ,3=Thông báo")
    news_default_servicetype = Column(Integer, nullable=True,
                                      comment="Loại dịch vụ mặc định (1..12 theo News API doc)")

    # ── WordPress Auth ────────────────────────────────────────────────
    wp_username = Column(String(255), nullable=True)
    wp_app_password = Column(EncryptedString, nullable=True, comment="Application Password (WP ≥5.6) — encrypted at rest")
    seo_plugin = Column(String(50), default="rankmath", comment="rankmath | yoast")
    wp_max_autofix_per_min = Column(Integer, default=10)

    # ── Google Search Console ─────────────────────────────────────────
    gsc_property = Column(String(500), nullable=True, comment="GSC property URL")
    gsc_credentials_json = Column(EncryptedString, nullable=True, comment="Service Account JSON — encrypted at rest")

    # ── Site Metadata ─────────────────────────────────────────────────
    niche = Column(String(255), nullable=True, comment="Lĩnh vực chính của site")
    language = Column(String(10), default="vi", comment="Ngôn ngữ mặc định")
    timezone = Column(String(50), default="Asia/Ho_Chi_Minh")
    brand_colors = Column(String(255), nullable=True, comment="HEX colors (comma-separated)")

    # ── Telegram Bot ──────────────────────────────────────────────────
    telegram_bot_token = Column(EncryptedString, nullable=True, comment="encrypted at rest")
    telegram_chat_id = Column(String(100), nullable=True)

    # ── Image Generation (legacy — kept for DB migration) ───────────────
    nano_banana_api_key = Column(EncryptedString, nullable=True, comment="encrypted at rest")
    nano_banana_project_id = Column(String(100), nullable=True)

    # ── GA4 (v6.0 — ROI Intelligence) ────────────────────────────────
    ga4_measurement_id = Column(String(50), nullable=True, comment="G-XXXXXXXXXX")
    ga4_property_id = Column(String(50), nullable=True, comment="GA4 Property ID")
    # SaaS Phase 3: kết nối Google (OAuth chỉ đọc của khách) mà website này dùng cho GSC + GA4
    google_connection_id = Column(Integer, nullable=True, index=True)
    ga4_credentials_json = Column(EncryptedString, nullable=True, comment="GA4 SA JSON — encrypted at rest")
    conversion_event_name = Column(String(100), default="generate_lead", comment="GA4 event name")
    revenue_currency = Column(String(10), default="VND")
    revenue_config = Column(Text, nullable=True, comment="JSON: per-conversion-type value config")
    industry = Column(String(100), nullable=True, comment="Ngành: dich_vu, ecommerce, b2b, saas")

    # ── Site Color (v6.0 — Master Calendar) ──────────────────────────
    site_color = Column(String(20), default="#3B82F6", comment="Màu đại diện trên calendar")

    # ── Stats (cached, updated periodically) ──────────────────────────
    monthly_target = Column(Integer, default=0, comment="Bài mục tiêu/tháng")
    published_count = Column(Integer, default=0, comment="Đã publish tháng này")
    pending_count = Column(Integer, default=0, comment="Đang chờ duyệt")
    avg_seo_score = Column(Integer, default=0, comment="Điểm SEO trung bình")

    # ── Anomaly Detection Thresholds (per-workspace, nullable = use global defaults) ──
    anomaly_click_drop_threshold      = Column(Float, nullable=True, comment="% click drop to alert (default: 25)")
    anomaly_position_drop_threshold   = Column(Float, nullable=True, comment="positions lost to alert (default: 3)")
    anomaly_ctr_drop_threshold        = Column(Float, nullable=True, comment="% CTR drop to alert (default: 20)")
    anomaly_impression_drop_threshold = Column(Float, nullable=True, comment="% impression drop to alert (default: 20)")
    anomaly_notify_telegram           = Column(Boolean, default=True, comment="Send Telegram alert on anomaly")

    # ── SERP-feature alert (Rank Tracker) ──
    serp_alert_notify_telegram        = Column(Boolean, default=True, comment="Telegram alert when high-value SERP features (AI Overview, Featured Snippet) appear/disappear")

    # ── Schema markup defaults (Content Engine) ──
    schema_enabled       = Column(Boolean, default=True, comment="Inject JSON-LD schema on publish for this workspace")
    schema_mode_default  = Column(String(30), default="auto_safe", comment="disabled|auto_safe|custom_append_only|custom_override — inherited by new articles")
    schema_auto_validate = Column(Boolean, default=True, comment="Validate schema before injecting on publish; skip injection if invalid")
    schema_inject_method = Column(String(20), default="content", comment="content (=<script> in body, no WP plugin needed) | meta (=_genseo_schema_* post meta + WP helper renders in head)")

    # ── GEO Visibility auto-scan (opt-in — costs real Gemini calls) ────
    geo_scan_enabled = Column(Boolean, default=False, comment="Bật GEO Visibility auto-scan theo lịch cho workspace này (tốn Gemini quota)")

    # ── Timestamps ────────────────────────────────────────────────────
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    @property
    def wp_base_url(self) -> str:
        """Base URL to talk to this site's WordPress REST API.

        Use this — never site_url — whenever you are about to hit /wp-json.
        On a headless site the two differ: matbao.in serves a Next.js app and
        answers 404 on /wp-json, while the WordPress behind it lives on
        image-wp.matbao.in. site_url stays the public website address, which
        is what SEO Audit, GSC and domain extraction need.
        """
        return (getattr(self, "wp_api_url", None) or self.site_url or "").rstrip("/")

    def __repr__(self) -> str:
        return f"<Workspace {self.id}: {self.name} ({self.site_url})>"
