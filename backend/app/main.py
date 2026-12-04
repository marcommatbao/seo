import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.models.database import engine, Base
from app.api.routes import dashboard, audit, geo, index_mgr, content
from app.api.routes import dashboard_overview as dashboard_overview_routes
from app.api.routes import knowledge as knowledge_routes
from app.api.routes import copilot as copilot_routes
from app.api.routes import keyword as keyword_routes
from app.api.routes import workspace as workspace_routes
from app.api.routes import calendar as calendar_routes
from app.api.routes import settings as settings_routes
from app.api.routes import auth as auth_routes
from app.api.routes import backlink as backlink_routes
from app.api.routes import rank_tracker as rank_tracker_routes
from app.api.routes import roi as roi_routes
from app.api.routes import health as health_routes
from app.api.routes import local_seo as local_seo_routes
from app.api.routes import ai_defense as ai_defense_routes
from app.api.routes import link_building as link_building_routes
from app.api.routes import client_portal as client_portal_routes
from app.api.routes import competitive_intel as competitive_intel_routes
from app.api.routes import gsc_command_center as gsc_command_routes
from app.api.routes import articles as articles_routes
from app.api.routes import keyword_alerts as keyword_alerts_routes
from app.api.routes import trends as trends_routes
from app.api.routes import ga4 as ga4_routes
from app.api.routes import dataforseo as dataforseo_routes
from app.api.routes import reports as reports_routes
from app.api.routes import cluster_plan as cluster_plan_routes
from app.api.routes import keyword_sources as keyword_sources_routes
from app.api.routes import seo_audit as seo_audit_routes
from app.api.routes import content_calendar as content_calendar_routes
from app.api.routes import content_planner as content_planner_routes
from app.api.routes import content_ai as content_ai_routes
from app.api.routes import traffic_anomaly as traffic_anomaly_routes
from app.api.routes import internal_links as internal_links_routes
from app.api.routes import content_decay as content_decay_routes
from app.api.routes import weekly_summary as weekly_summary_routes
from app.api.routes import ai_chat as ai_chat_routes
from app.api.routes import social_backlink as social_backlink_routes
from app.api.routes import ai_visibility as ai_visibility_routes
from app.api.routes import aio_intelligence as aio_intelligence_routes
from app.api.routes import geo_score as geo_score_routes
from app.api.routes import content_health as content_health_routes
from app.api.routes import content_schema as content_schema_routes
from app.api.routes import kpi as kpi_routes
from app.api.routes import audit_logs as audit_logs_routes
from app.api.routes import mfa as mfa_routes
from app.api.routes import api_keys as api_keys_routes
from app.api.routes import connector_docs as connector_docs_routes
from app.api.routes import seo_report as seo_report_routes          # Phase 8
from app.api.routes import seo_intelligence as seo_intel_routes     # Phase 9
from app.api.routes import seo_automation as seo_automation_routes  # Phase 10
from app.api.routes import seo_solo_policy as seo_solo_policy_routes  # Phase 11

from fastapi import Depends
from app.middleware.auth_middleware import get_current_user_or_api_key

# Single dependency list — applied to every router
# Accepts both JWT Bearer token AND X-API-Key header
_auth = [Depends(get_current_user_or_api_key)]

# Import models so tables are created
from app.models import workspace as _ws_model  # noqa: F401
from app.models import auth as _auth_model # noqa: F401
from app.models import calendar as _cal_model  # noqa: F401
from app.models import backlink as _bl_model  # noqa: F401
from app.models import rank_tracker as _rt_model  # noqa: F401
from app.models import roi as _roi_model  # noqa: F401
from app.models import local_seo as _ls_model  # noqa: F401
from app.models import ai_defense as _ad_model  # noqa: F401
from app.models import link_building as _lb_model  # noqa: F401
from app.models import index_boost as _ib_model  # noqa: F401
from app.models import client_portal as _cp_model  # noqa: F401
from app.models import competitive_intel as _ci_model  # noqa: F401
from app.models import gsc_command_center as _gsc_model  # noqa: F401
from app.models import index_status as _is_model  # noqa: F401
from app.models import article as _article_model  # noqa: F401
from app.models import keyword_alert as _ka_model  # noqa: F401
from app.models import seo_audit as _seo_audit_model  # noqa: F401
from app.models import content_calendar as _cc_model  # noqa: F401
from app.models import content_planner as _cp2_model  # noqa: F401
from app.models import traffic_anomaly as _ta_model  # noqa: F401
from app.models import agent_monitor as _am_model  # noqa: F401  (Phase 5)
from app.models import connector as _conn_model    # noqa: F401  (Phase 6)
from app.models import template as _tpl_model      # noqa: F401  (Phase 7)
from app.models import internal_link as _il_model  # noqa: F401
from app.models import content_decay as _cd_model  # noqa: F401
from app.models import rank_tracker as _rt_model  # noqa: F401
from app.models import social_backlink as _sb_model  # noqa: F401
from app.models import competitor_keywords as _ck_model  # noqa: F401
from app.models import keyword_research_run as _krr_model  # noqa: F401  # lịch sử Keyword Intel
from app.models import ai_visibility as _aiv_model  # noqa: F401
from app.models import geo_intelligence as _geo_intel_model  # noqa: F401
from app.models import audit_log as _audit_log_model  # noqa: F401
from app.models import article_keyword as _ak_model  # noqa: F401  # Publish→Track link
from app.models import knowledge as _knowledge_model  # noqa: F401  # SEO Intelligence OS
from app.models import api_key as _api_key_model   # noqa: F401  # Long-lived API keys
from app.models import automation as _auto_model   # noqa: F401  (Phase 10)
from app.models import api_health as _api_health_model  # noqa: F401  # 3rd-party API health/quota history
from app.models import account as _account_model  # noqa: F401  # SaaS Phase 1: accounts + plans
from app.models import tenant_credential as _tenant_cred_model  # noqa: F401  # SaaS Phase 2: khoá API của khách
from app.models import google_connection as _google_conn_model  # noqa: F401  # SaaS Phase 3: kết nối Google

# Engine riêng cho mọi việc DB chạy lúc import (create_all, ALTER, các sweep).
# Các việc này chạy TRƯỚC khi uvicorn worker mở cổng: một câu ALTER TABLE chờ
# khoá (vd một phiên khác đang "idle in transaction" giữ bảng) sẽ treo import
# vĩnh viễn → port 8000 không bao giờ nghe → frontend báo ECONNREFUSED api:8000,
# mọi /api/* 500, restart không cứu (sự cố 30/09–13/10). Có lock_timeout /
# statement_timeout thì câu đó lỗi sau vài giây, bị log + bỏ qua, app vẫn boot.
# Engine riêng (NullPool) để các tham số này KHÔNG lọt vào pool của request thật.
def _make_boot_engine():
    from app.models.database import DATABASE_URL
    if not DATABASE_URL.startswith("postgres"):
        return engine  # SQLite dev — không có lock_timeout, dùng engine chung
    from sqlalchemy import create_engine as _create_engine
    from sqlalchemy.pool import NullPool
    return _create_engine(
        DATABASE_URL,
        poolclass=NullPool,
        connect_args={
            "connect_timeout": 10,
            "options": "-c lock_timeout=5s -c statement_timeout=60s",
        },
    )

_boot_engine = _make_boot_engine()

# Khởi tạo tables — chờ Postgres sẵn sàng trước khi create_all.
# Không bọc retry thì lúc redeploy api có thể khởi động TRƯỚC khi postgres
# kịp accept connection (depends_on không có condition: service_healthy) →
# create_all ném OperationalError ngay khi import module → uvicorn không boot
# được → container crash-loop, port 8000 không bao giờ mở → frontend proxy báo
# ECONNREFUSED → toàn bộ /api/* trả 500/503. Retry biến race tạm thời này thành
# một lần chờ có thể phục hồi.
def _init_db_with_retry(max_wait_seconds: int = 90) -> None:
    import time as _time
    import logging as _lg
    from sqlalchemy.exc import OperationalError as _OpErr
    _log = _lg.getLogger(__name__)
    deadline = _time.time() + max_wait_seconds
    attempt = 0
    while True:
        attempt += 1
        try:
            Base.metadata.create_all(bind=_boot_engine)
            if attempt > 1:
                _log.info("✅ Database reachable after %d attempt(s) — tables initialized", attempt)
            return
        except _OpErr as _e:
            if _time.time() >= deadline:
                # Đã hết thời gian chờ — vẫn không kết nối được DB. Cho phép app
                # boot lên (uvicorn mở port, /health sống) để container không
                # crash-loop; các route chạm DB sẽ tự lỗi đến khi DB trở lại.
                _log.error("❌ Database still unreachable after %ds — booting app "
                           "without create_all (routes touching DB will fail until "
                           "Postgres recovers): %s", max_wait_seconds, _e)
                return
            _log.warning("⏳ Database not ready (attempt %d) — retrying in 3s: %s",
                         attempt, _e)
            _time.sleep(3)

_init_db_with_retry()

# Safe column migrations — ADD COLUMN IF NOT EXISTS for new columns added after initial deploy
def _run_column_migrations():
    import sqlalchemy as _sa
    import logging as _lg
    _log = _lg.getLogger(__name__)
    migrations = [
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS oauth_provider VARCHAR(50)",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS oauth_id VARCHAR(255)",
        "CREATE INDEX IF NOT EXISTS ix_users_oauth_id ON users (oauth_id)",
        # MFA / 2FA columns
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_secret VARCHAR(500)",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_enabled BOOLEAN DEFAULT FALSE",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_backup_codes JSON",
        # Rank tracker: KD + Search Intent (cpc/tags/has_image_pack already exist)
        "ALTER TABLE tracked_keywords ADD COLUMN IF NOT EXISTS keyword_difficulty INTEGER",
        "ALTER TABLE tracked_keywords ADD COLUMN IF NOT EXISTS search_intent VARCHAR(20)",
        # Widen secret columns → TEXT so Fernet ciphertext (longer than plaintext)
        # never overflows. EncryptedString stores ciphertext at the app layer.
        "ALTER TABLE workspaces ALTER COLUMN nextjs_api_key TYPE TEXT",
        "ALTER TABLE workspaces ALTER COLUMN wp_app_password TYPE TEXT",
        "ALTER TABLE workspaces ALTER COLUMN telegram_bot_token TYPE TEXT",
        "ALTER TABLE workspaces ALTER COLUMN nano_banana_api_key TYPE TEXT",
        "ALTER TABLE geo_analyses ADD COLUMN IF NOT EXISTS aio_text TEXT",
        "ALTER TABLE ai_visibility_results ADD COLUMN IF NOT EXISTS competitor_aio_domains JSON",
        "ALTER TABLE ai_visibility_results ADD COLUMN IF NOT EXISTS model VARCHAR(100)",
        "ALTER TABLE ai_visibility_results ADD COLUMN IF NOT EXISTS checked_at TIMESTAMP",
        "ALTER TABLE ai_visibility_results ADD COLUMN IF NOT EXISTS location_code INTEGER",
        "ALTER TABLE ai_visibility_results ADD COLUMN IF NOT EXISTS language_code VARCHAR(10)",
        "ALTER TABLE ai_visibility_results ADD COLUMN IF NOT EXISTS real_call_verified BOOLEAN",
        # GEO/AEO Intelligence: weighted multi-engine citation score per snapshot
        "ALTER TABLE ai_visibility_snapshots ADD COLUMN IF NOT EXISTS geo_score FLOAT DEFAULT 0.0",
        # GEO Monitor: enrichment provenance — a quick scan carries sentiment/
        # competitors/share_of_voice forward from the last full scan. Persist the
        # flag so GET /overview (what users actually see on every page load) can
        # label those numbers as carried-forward, not just the one-shot POST /scan.
        "ALTER TABLE ai_visibility_snapshots ADD COLUMN IF NOT EXISTS enrichment_carried_forward BOOLEAN DEFAULT FALSE",
        "ALTER TABLE ai_visibility_snapshots ADD COLUMN IF NOT EXISTS enrichment_measured_at TIMESTAMP",
        # Rank Tracker: per-workspace SERP-feature Telegram alert toggle
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS serp_alert_notify_telegram BOOLEAN DEFAULT TRUE",
        # Platform type (wordpress | nextjs | matbao_news) — must exist before news cols
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS platform_type VARCHAR(20) DEFAULT 'wordpress'",
        # Public URL pattern — headless sites serve articles on a different
        # host/path than the CMS permalink (image-wp.matbao.in/<slug>/ vs
        # matbao.in/articles/<slug>). Internal Links needs it to stop
        # proposing dead targets.
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS public_url_pattern VARCHAR(500)",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS wp_api_url VARCHAR(500)",
        # Internal Links can now source from the headless CMS, whose article
        # ids are ObjectId strings rather than WordPress integers.
        "ALTER TABLE internal_link_opportunities ADD COLUMN IF NOT EXISTS cms_post_id VARCHAR(64)",
        "ALTER TABLE internal_link_opportunities ADD COLUMN IF NOT EXISTS source_slug VARCHAR(300)",
        # matbao.net News (Tin tức) publish target
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS news_api_url VARCHAR(500)",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS news_api_key TEXT",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS news_default_machuyenmuc INTEGER",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS news_default_servicetype INTEGER",
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS news_post_id INTEGER",
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS news_post_url VARCHAR(500)",
        # Competitive Intel: volume/KD nay lấy từ DataForSEO thật. NULL = chưa
        # lấy được, thay cho hằng số 1000 và KD do AI đoán trước đây.
        "ALTER TABLE content_gaps ADD COLUMN IF NOT EXISTS data_source VARCHAR(20)",
        "ALTER TABLE content_gaps ALTER COLUMN search_volume DROP DEFAULT",
        "ALTER TABLE content_gaps ALTER COLUMN keyword_difficulty DROP DEFAULT",
        "ALTER TABLE content_gaps ALTER COLUMN traffic_potential DROP DEFAULT",
        # Headless CMS publish target (platform_type = 'cms_headless')
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS cms_username VARCHAR(255)",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS cms_password TEXT",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS cms_default_category_id VARCHAR(64)",
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS cms_post_id VARCHAR(64)",
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS cms_post_url VARCHAR(500)",
        # Content Engine: schema markup (schema_json already exists)
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS schema_type VARCHAR(80) DEFAULT ''",
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS schema_auto_generated BOOLEAN DEFAULT TRUE",
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS schema_mode VARCHAR(30) DEFAULT 'auto_safe'",
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS schema_meta_sync VARCHAR(20) DEFAULT ''",
        # Workspace-level schema defaults
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS schema_enabled BOOLEAN DEFAULT TRUE",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS schema_mode_default VARCHAR(30) DEFAULT 'auto_safe'",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS schema_auto_validate BOOLEAN DEFAULT TRUE",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS schema_inject_method VARCHAR(20) DEFAULT 'content'",
        "ALTER TABLE traffic_anomalies ADD COLUMN IF NOT EXISTS recurrence_count INTEGER DEFAULT 0",
        # TIMESTAMP cho PostgreSQL, bỏ qua nếu SQLite (SQLite dùng DATETIME, PG dùng TIMESTAMP)
        "ALTER TABLE rank_check_schedules ADD COLUMN IF NOT EXISTS last_run TIMESTAMP",
        # ── audit_logs v1 → v2: thêm full audit trail columns ──────────
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS workspace_id   INTEGER",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS action         VARCHAR(100)",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS entity_type    VARCHAR(100)",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS entity_id      VARCHAR(100)",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS entity_name    VARCHAR(500)",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS payload_before JSONB",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS payload_after  JSONB",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS http_method    VARCHAR(10)",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS http_path      VARCHAR(500)",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS status         VARCHAR(20) DEFAULT 'success'",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS error_message  VARCHAR(1000)",
        "ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS created_at     TIMESTAMPTZ",
        # Backfill: copy v1 method/path → http_method/http_path
        "UPDATE audit_logs SET http_method=method, http_path=path WHERE http_method IS NULL AND method IS NOT NULL",
        "UPDATE audit_logs SET created_at=timestamp WHERE created_at IS NULL AND timestamp IS NOT NULL",
        # Indexes
        "CREATE INDEX IF NOT EXISTS ix_audit_ws_created    ON audit_logs (workspace_id, created_at)",
        "CREATE INDEX IF NOT EXISTS ix_audit_user_created  ON audit_logs (user_id, created_at)",
        "CREATE INDEX IF NOT EXISTS ix_audit_entity        ON audit_logs (entity_type, entity_id)",
        "CREATE INDEX IF NOT EXISTS ix_audit_action_entity ON audit_logs (action, entity_type)",
        # url_index_status — GSC-detail + tracking columns added after v1; a
        # missing column made the bulk-scan INSERT fail → aborted transaction →
        # scan hung. Idempotent ADD IF NOT EXISTS self-heals the drift.
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS session_id        VARCHAR(100)",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS checked_at        TIMESTAMP",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS verdict           VARCHAR(50)",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS coverage_state    VARCHAR(200)",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS robots_txt_state  VARCHAR(100)",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS indexing_state    VARCHAR(100)",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS page_fetch_state  VARCHAR(100)",
        # Provenance of each bulk-scan row: gsc_api | crawler (NULL = scanned
        # before this column existed, method genuinely unknown).
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS check_method      VARCHAR(30)",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS last_crawl_time   VARCHAR(100)",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS published_date    VARCHAR(50)",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS previous_status   VARCHAR(50)",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS is_deindex_alert  INTEGER DEFAULT 0",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS deindex_detected_at TIMESTAMP",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS submitted_at      TIMESTAMP",
        "ALTER TABLE url_index_status ADD COLUMN IF NOT EXISTS submission_status VARCHAR(50)",
        # bulk_scan_sessions — progress/result columns
        "ALTER TABLE bulk_scan_sessions ADD COLUMN IF NOT EXISTS checkpoint_url       VARCHAR(2048)",
        "ALTER TABLE bulk_scan_sessions ADD COLUMN IF NOT EXISTS results_summary_json TEXT",
        "ALTER TABLE bulk_scan_sessions ADD COLUMN IF NOT EXISTS completed_at         TIMESTAMP",
        "ALTER TABLE bulk_scan_sessions ADD COLUMN IF NOT EXISTS total_urls           INTEGER DEFAULT 0",
        "ALTER TABLE bulk_scan_sessions ADD COLUMN IF NOT EXISTS checked_urls         INTEGER DEFAULT 0",
        # api_keys: widen key_prefix VARCHAR(12) → VARCHAR(20) to fit "genseo_xxxxxxxx..."
        "ALTER TABLE api_keys ALTER COLUMN key_prefix TYPE VARCHAR(20)",
        # cp_items: columns added after initial create_all (bi-directional article link + strategy fields)
        "ALTER TABLE cp_items ADD COLUMN IF NOT EXISTS article_id VARCHAR(36)",
        "ALTER TABLE cp_items ADD COLUMN IF NOT EXISTS assigned_to INTEGER",
        "ALTER TABLE cp_items ADD COLUMN IF NOT EXISTS target_url TEXT",
        "ALTER TABLE cp_items ADD COLUMN IF NOT EXISTS funnel_stage VARCHAR(20)",
        "ALTER TABLE cp_items ADD COLUMN IF NOT EXISTS search_intent VARCHAR(30)",
        "ALTER TABLE cp_items ADD COLUMN IF NOT EXISTS tags JSON",
        "ALTER TABLE cp_items ADD COLUMN IF NOT EXISTS slug VARCHAR(500)",
        # audit_issues: Agent Readiness remediation metadata (AUDIT → FIX ROUTE → EXECUTE)
        "ALTER TABLE audit_issues ADD COLUMN IF NOT EXISTS fix_availability VARCHAR(40)",
        "ALTER TABLE audit_issues ADD COLUMN IF NOT EXISTS fix_owner        VARCHAR(40)",
        "ALTER TABLE audit_issues ADD COLUMN IF NOT EXISTS fix_route        VARCHAR(200)",
        "ALTER TABLE audit_issues ADD COLUMN IF NOT EXISTS fix_mode         VARCHAR(40)",
        "ALTER TABLE audit_issues ADD COLUMN IF NOT EXISTS next_action_cta  VARCHAR(120)",
        "ALTER TABLE audit_issues ADD COLUMN IF NOT EXISTS priority_tier    VARCHAR(40)",
        "ALTER TABLE audit_issues ADD COLUMN IF NOT EXISTS why_it_matters   TEXT",
        "ALTER TABLE audit_issues ADD COLUMN IF NOT EXISTS generator_key    VARCHAR(60)",
        "ALTER TABLE audit_issues ADD COLUMN IF NOT EXISTS remediation_meta JSON",
        "ALTER TABLE audit_sessions ADD COLUMN IF NOT EXISTS score_agent_readiness  FLOAT",
        "ALTER TABLE audit_sessions ADD COLUMN IF NOT EXISTS agent_readiness_report JSON",
        # Phase 5 — agent_monitors + agent_monitor_events created via create_all;
        # add missing cols defensively in case table already exists from a partial deploy
        "ALTER TABLE agent_monitors ADD COLUMN IF NOT EXISTS muted_categories JSON",
        "ALTER TABLE agent_monitors ADD COLUMN IF NOT EXISTS baseline_snapshot JSON",
        "ALTER TABLE agent_monitors ADD COLUMN IF NOT EXISTS baseline_score FLOAT",
        "ALTER TABLE agent_monitors ADD COLUMN IF NOT EXISTS baseline_saved_at TIMESTAMP",
        "ALTER TABLE agent_monitors ADD COLUMN IF NOT EXISTS drift_trend VARCHAR(20)",
        # Phase 6 — connector_configs + connector_apply_logs created via create_all
        "ALTER TABLE connector_configs ADD COLUMN IF NOT EXISTS last_test_detail VARCHAR(300)",
        "ALTER TABLE connector_configs ADD COLUMN IF NOT EXISTS available_ops JSON",
        # Phase 7 — workspace_templates, workspace_overrides, rollout_jobs, rollout_audit_entries
        # created via create_all; defensive col additions for partial-deploy safety
        "ALTER TABLE workspace_templates ADD COLUMN IF NOT EXISTS rollout_notes TEXT",
        "ALTER TABLE workspace_templates ADD COLUMN IF NOT EXISTS version INTEGER DEFAULT 1",
        "ALTER TABLE rollout_jobs ADD COLUMN IF NOT EXISTS recheck_results JSON",
        "ALTER TABLE rollout_jobs ADD COLUMN IF NOT EXISTS excluded_sites JSON",
        # Phase 10 — automation_workflows + automation_steps (created via create_all above;
        # defensive ADD IF NOT EXISTS guards partial-deploy or schema-drift scenarios)
        "ALTER TABLE automation_workflows ADD COLUMN IF NOT EXISTS failure_class      VARCHAR(60)",
        "ALTER TABLE automation_workflows ADD COLUMN IF NOT EXISTS escalation_note    TEXT",
        "ALTER TABLE automation_workflows ADD COLUMN IF NOT EXISTS escalation_target  VARCHAR(60)",
        "ALTER TABLE automation_workflows ADD COLUMN IF NOT EXISTS rollback_available BOOLEAN DEFAULT FALSE",
        "ALTER TABLE automation_workflows ADD COLUMN IF NOT EXISTS rolled_back        BOOLEAN DEFAULT FALSE",
        "ALTER TABLE automation_workflows ADD COLUMN IF NOT EXISTS rollback_at        TIMESTAMP",
        "ALTER TABLE automation_steps ADD COLUMN IF NOT EXISTS gate_detail VARCHAR(300)",
        # Phase 11 — Solo Safety Policy columns on workspaces table
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS solo_policy_mode        VARCHAR(20) DEFAULT 'balanced'",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS solo_pause_all          BOOLEAN DEFAULT FALSE",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS solo_dry_run_first      BOOLEAN DEFAULT FALSE",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS solo_auto_recheck       BOOLEAN DEFAULT TRUE",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS solo_disable_prod_apply BOOLEAN DEFAULT FALSE",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS solo_overwrite_protect  BOOLEAN DEFAULT TRUE",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS solo_policy_overrides   JSON",
        # Link Building: category/notes are edited in BacklinkModal.tsx but the
        # route layer never had real columns to write them to (create_backlink
        # was passing category="" as a Backlink(...) kwarg, which isn't a real
        # column — TypeError on every single backlink creation).
        "ALTER TABLE backlinks ADD COLUMN IF NOT EXISTS category VARCHAR(50)",
        "ALTER TABLE backlinks ADD COLUMN IF NOT EXISTS notes    TEXT",
        # Phase 6A — per-workspace opt-in for GEO Visibility auto-scan (costs
        # real Gemini calls; default OFF so cost only applies to workspaces
        # that explicitly want it monitored).
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS geo_scan_enabled BOOLEAN DEFAULT FALSE",
        # Link Building: data_source moved off the native Postgres "linksource"
        # enum type to plain VARCHAR (see model comment). DROP DEFAULT first —
        # the existing default is bound to the old enum type and can block the
        # TYPE change — then convert, then restore a plain-string default.
        # Each is its own no-op-safe statement (caught below) once converted.
        "ALTER TABLE backlinks ALTER COLUMN data_source DROP DEFAULT",
        "ALTER TABLE backlinks ALTER COLUMN data_source TYPE VARCHAR(20) USING data_source::text",
        "ALTER TABLE backlinks ALTER COLUMN data_source SET DEFAULT 'manual'",
        # The real cause of the "won" outreach status crash — this column
        # never existed at all, not the data_source enum value above.
        "ALTER TABLE backlinks ADD COLUMN IF NOT EXISTS outreach_prospect_id INTEGER",
        # Backlink Monitor: ai_quality_label chỉ có ~3/50 link mỗi lần sync là
        # nhận xét Gemini thật, phần còn lại suy từ Domain Rating. Persist cờ
        # tự khai để UI dán nhãn đúng thay vì coi tất cả là đánh giá AI.
        # Hai dòng: bản IF NOT EXISTS cho Postgres (prod), bản trần cho SQLite
        # (DATABASE_URL mặc định của dev — SQLite không hiểu IF NOT EXISTS).
        # Dòng nào không hợp cú pháp/đã có cột thì bị catch & log bên dưới.
        "ALTER TABLE backlink_entries ADD COLUMN IF NOT EXISTS ai_scored BOOLEAN DEFAULT FALSE",
        "ALTER TABLE backlink_entries ADD COLUMN ai_scored BOOLEAN DEFAULT FALSE",
        # Zero-Click Strategy: khi Gemini lỗi, mọi keyword rơi vào bộ số mặc định
        # cứng (volume 1000 / risk medium / CTR 8% / action keep / score 50) —
        # nhìn y hệt ước tính AI thật, và data_source vẫn có thể là "dataforseo"
        # (nhãn đó chỉ nói về 4 cờ SERP feature). Persist cờ tự khai để UI phân
        # biệt "AI ước tính" với "hằng số mặc định vì AI lỗi".
        # DEFAULT TRUE: nhánh bình thường là gọi Gemini thật, chỉ nhánh fallback
        # ghi FALSE. Hai dòng: bản IF NOT EXISTS cho Postgres (prod), bản trần
        # cho SQLite (dev — SQLite không hiểu IF NOT EXISTS trong ADD COLUMN).
        "ALTER TABLE zero_click_keywords ADD COLUMN IF NOT EXISTS ai_estimated BOOLEAN DEFAULT TRUE",
        "ALTER TABLE zero_click_keywords ALTER COLUMN search_volume DROP DEFAULT",
        "ALTER TABLE zero_click_keywords ALTER COLUMN estimated_ctr DROP DEFAULT",
        "ALTER TABLE zero_click_keywords ALTER COLUMN opportunity_score DROP DEFAULT",
        "ALTER TABLE zero_click_keywords ADD COLUMN ai_estimated BOOLEAN DEFAULT TRUE",
        # SaaS Phase 1 — tenant. Bản IF NOT EXISTS cho Postgres, bản trần cho SQLite.
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS account_id INTEGER",
        "ALTER TABLE users ADD COLUMN account_id INTEGER",
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS account_id INTEGER",
        "ALTER TABLE workspaces ADD COLUMN account_id INTEGER",
        "CREATE INDEX IF NOT EXISTS ix_users_account_id ON users (account_id)",
        "CREATE INDEX IF NOT EXISTS ix_workspaces_account_id ON workspaces (account_id)",
        # SaaS Phase 3 — website trỏ tới kết nối Google của khách
        "ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS google_connection_id INTEGER",
        "ALTER TABLE workspaces ADD COLUMN google_connection_id INTEGER",
        "CREATE INDEX IF NOT EXISTS ix_workspaces_google_connection_id ON workspaces (google_connection_id)",
        # SaaS Phase 4 — xác minh email, lời mời, hạn gói
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified_at TIMESTAMP",
        "ALTER TABLE users ADD COLUMN email_verified_at TIMESTAMP",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS invited_by INTEGER",
        "ALTER TABLE google_connections ADD COLUMN IF NOT EXISTS broker_connection_id VARCHAR(64)",
        "ALTER TABLE index_boost_configs ADD COLUMN IF NOT EXISTS public_token VARCHAR(48)",
        "ALTER TABLE index_boost_configs ADD COLUMN IF NOT EXISTS platform VARCHAR(30)",
        "ALTER TABLE index_boost_configs ADD COLUMN IF NOT EXISTS sitemap_verified_at TIMESTAMP",
        "ALTER TABLE index_boost_configs ADD COLUMN IF NOT EXISTS hub_verified_at TIMESTAMP",
        "CREATE UNIQUE INDEX IF NOT EXISTS ix_index_boost_configs_public_token ON index_boost_configs (public_token)",
        "ALTER TABLE google_connections ADD COLUMN broker_connection_id VARCHAR(64)",
        "ALTER TABLE users ADD COLUMN invited_by INTEGER",
        "ALTER TABLE accounts ADD COLUMN IF NOT EXISTS paid_until TIMESTAMP",
        "ALTER TABLE accounts ADD COLUMN paid_until TIMESTAMP",
        # user tạo trước Phase 4 (do admin tạo, đang dùng được) coi như đã xác minh — mọi khách
        # trừ tài khoản tự đăng ký còn chờ xác minh; user được mời (invited_by) giữ NULL tới khi nhận lời mời
        "UPDATE users SET email_verified_at = COALESCE(created_at, CURRENT_TIMESTAMP) WHERE email_verified_at IS NULL AND invited_by IS NULL AND (account_id IS NULL OR account_id NOT IN (SELECT id FROM accounts WHERE status = 'pending'))",
    ]
    # AUTOCOMMIT — each statement commits independently so one failure (e.g. a
    # table that doesn't exist yet) does NOT abort the whole transaction and
    # roll back columns that were added successfully (PostgreSQL behaviour).
    with _boot_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        for sql in migrations:
            try:
                conn.execute(_sa.text(sql))
            except Exception as _e:
                # Logged (not silently swallowed) — a failed migration used to
                # be invisible; a table not existing yet on first run (handled
                # by create_all above) is the expected/harmless case, but a
                # real failure (e.g. a bad ALTER) should show up in the logs.
                _log.warning("Column migration skipped/failed: %s — %s", sql, _e)

        # Diagnostic: confirm the data_source column type after migration,
        # since a prior "ALTER TYPE ... ADD VALUE" attempt on this exact
        # column silently didn't take effect and left no trace to debug from.
        try:
            row = conn.execute(_sa.text(
                "SELECT data_type, udt_name FROM information_schema.columns "
                "WHERE table_name='backlinks' AND column_name='data_source'"
            )).first()
            _log.warning("backlinks.data_source column after migration: %s", dict(row._mapping) if row else "NOT FOUND")
        except Exception as _e:
            _log.warning("Could not introspect backlinks.data_source: %s", _e)

try:
    _run_column_migrations()
except Exception:
    pass


# SaaS Phase 1 — seed gói, tạo account nội bộ id=1, gán mọi dữ liệu cũ vào đó,
# đổi unique(site_url) toàn bảng → unique(account_id, site_url). Idempotent:
# sau lần boot đầu mọi câu là no-op. Chạy trên _boot_engine (lock_timeout) để
# một khoá bảng không treo cả API.
def _bootstrap_accounts():
    import sqlalchemy as _sa
    import logging as _lg
    from app.models.account import DEFAULT_PLANS, INTERNAL_ACCOUNT_ID, INTERNAL_PLAN_CODE
    _log = _lg.getLogger(__name__)
    is_pg = _boot_engine.dialect.name == "postgresql"

    with _boot_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        def run(sql, params=None, label=""):
            try:
                return conn.execute(_sa.text(sql), params or {})
            except Exception as _e:
                _log.warning("Account bootstrap step skipped/failed (%s): %s", label or sql[:60], _e)
                return None

        cols = ("code", "name", "max_websites", "max_tracked_keywords", "max_crawl_pages_per_audit",
                "max_audit_schedules", "max_members", "max_google_connections")
        for plan in DEFAULT_PLANS:
            exists = run("SELECT 1 FROM plans WHERE code = :c", {"c": plan["code"]}, "plan exists")
            if exists is not None and exists.first() is None:
                run(f"INSERT INTO plans ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})",
                    {c: plan.get(c) for c in cols}, f"seed plan {plan['code']}")

        acc = run("SELECT 1 FROM accounts WHERE id = :i", {"i": INTERNAL_ACCOUNT_ID}, "account 1 exists")
        if acc is not None and acc.first() is None:
            run("INSERT INTO accounts (id, name, slug, status, plan_code, allow_env_fallback) "
                "VALUES (:i, 'Mắt Bão nội bộ', 'matbao-noi-bo', 'active', :p, :t)",
                {"i": INTERNAL_ACCOUNT_ID, "p": INTERNAL_PLAN_CODE, "t": True}, "create account 1")
        from app.config import get_settings as _gs_boot
        _org = (getattr(_gs_boot(), "ORG_NAME", "") or "").strip()
        if getattr(_gs_boot(), "is_template", False):
            # Bản template: không hiện "Mắt Bão nội bộ" cho khách — gói của bản cài riêng
            run("UPDATE plans SET name = :n WHERE code = :c", {"n": "Bản cài riêng", "c": INTERNAL_PLAN_CODE},
                "template plan name")
        if _org:  # bản template: account 1 là tổ chức của chính khách cài
            run("UPDATE accounts SET name = :n WHERE id = :i", {"n": _org[:200], "i": INTERNAL_ACCOUNT_ID},
                "org name")
        if is_pg:
            # id 1 chèn tay → sequence phải > MAX(id). Chạy MỌI lần boot (idempotent):
            # nếu process chết giữa INSERT và setval, lần boot sau vẫn tự lành.
            run("SELECT setval(pg_get_serial_sequence('accounts','id'), "
                "GREATEST((SELECT MAX(id) FROM accounts), 1))", label="accounts sequence")

        r = run("UPDATE workspaces SET account_id = :i WHERE account_id IS NULL",
                {"i": INTERNAL_ACCOUNT_ID}, "backfill workspaces")
        if r is not None and r.rowcount:
            _log.info("🏢 Account backfill: %d workspace(s) → account %d", r.rowcount, INTERNAL_ACCOUNT_ID)
        r = run("UPDATE users SET account_id = :i WHERE account_id IS NULL AND role <> 'superadmin'",
                {"i": INTERNAL_ACCOUNT_ID}, "backfill users")
        if r is not None and r.rowcount:
            _log.info("🏢 Account backfill: %d user(s) → account %d", r.rowcount, INTERNAL_ACCOUNT_ID)

        if is_pg:
            run("ALTER TABLE workspaces DROP CONSTRAINT IF EXISTS workspaces_site_url_key",
                label="drop global unique site_url")
        run("CREATE UNIQUE INDEX IF NOT EXISTS ux_workspaces_account_site ON workspaces (account_id, site_url)",
            label="unique (account_id, site_url)")

        if is_pg:
            # Kiểm sau: còn ràng buộc unique CHỈ trên site_url (tên khác, hoặc DROP bị
            # lock_timeout) thì khách B thêm tên miền khách A sẽ ra 500 — báo to.
            left = run(
                "SELECT c.conname FROM pg_constraint c "
                "JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey) "
                "WHERE c.conrelid = 'workspaces'::regclass AND c.contype = 'u' "
                "GROUP BY c.conname HAVING array_agg(a.attname::text) = ARRAY['site_url']",
                label="verify unique site_url gone")
            names = [r[0] for r in left.fetchall()] if left is not None else ["<không kiểm được>"]
            if names:
                _log.error("❌ Account bootstrap: workspaces vẫn còn unique toàn bảng trên site_url: %s", names)


try:
    _bootstrap_accounts()
except Exception as _e:
    import logging as _lg
    _lg.getLogger(__name__).error("❌ Account bootstrap failed: %s", _e)


# SaaS Phase 3 — chuyển token GSC dạng file (/app/keys/gsc_token_ws{id}.json[.enc]) sang
# bảng google_connections: mỗi website có token file mà chưa gắn kết nối → một kết nối
# thuộc khách của website (scope lọc về chỉ đọc). File bị XOÁ sau khi lưu vào DB (không
# để refresh token nằm trong file). Idempotent, an toàn khi 2 worker chạy cùng lúc.
def _migrate_gsc_file_tokens():
    import logging as _lg
    from datetime import datetime as _dt
    from app.core.key_manager import key_manager
    from app.models.database import SessionLocal
    from app.integrations.google_connection import readonly_scopes
    from app.models.google_connection import GoogleConnection
    from app.models.workspace import Workspace
    _log = _lg.getLogger(__name__)
    s = SessionLocal()
    moved = 0
    try:
        ws_rows = s.query(Workspace.id, Workspace.account_id).filter(Workspace.google_connection_id.is_(None)).all()
        for ws_id, acc_id in ws_rows:
            data = key_manager._try_load(ws_id) if ws_id and ws_id > 0 else None
            if not data or not (data.get("refresh_token") or data.get("token")):
                continue
            conn = GoogleConnection(account_id=acc_id or 1, user_id=None, google_sub=None,
                                    refresh_token=data.get("refresh_token"), access_token=data.get("token"),
                                    access_token_expires_at=_dt(1970, 1, 1),  # buộc refresh lần đầu
                                    granted_scopes=readonly_scopes(data.get("scopes")), status="active")
            s.add(conn)
            s.flush()
            n = s.query(Workspace).filter(Workspace.id == ws_id, Workspace.google_connection_id.is_(None)) \
                .update({"google_connection_id": conn.id}, synchronize_session=False)
            if not n:  # worker khác vừa di trú website này
                s.delete(conn)
            s.commit()
            if n:
                moved += 1
                from app.core import key_manager as _km
                tdir = _km._get_token_dir()
                for name in (f"gsc_token_ws{ws_id}.json.enc", f"gsc_token_ws{ws_id}.json"):
                    f = tdir / name
                    try:
                        f.unlink(missing_ok=True)  # token đã nằm (mã hoá) trong DB — không giữ bản file
                    except OSError as _oe:
                        _log.error("❌ Không xoá được %s sau di trú: %s", name, _oe)
        if moved:
            _log.info("🔗 GSC token di trú: %d website → google_connections", moved)
    except Exception as _e:
        s.rollback()
        _log.error("❌ GSC token migration failed: %s", _e)
    finally:
        s.close()


try:
    _migrate_gsc_file_tokens()
except Exception:
    pass


# One-time-equivalent data cleanup: drop the GSC-shaped values the OLD bulk
# index checker fabricated for crawler-only checks. Before check_method
# existed, the heuristic fallback wrote verdict="PASS"/"FAIL" and
# robots_txt_state="ALLOWED" as though Google had answered — that code path
# never contacted Google at all. The write path is fixed (crawler rows now
# store NULL for both, and record check_method='crawler'), but rows scanned by
# the old code still carry those strings, and the readers that take `verdict`
# straight off the row without consulting check_method would present them as
# real again: prepare_submit_batch()'s `r.coverage_state or r.verdict or
# r.status` reason, and the Verdict column of the bulk-scan CSV export.
#
# Deliberately scoped to that old code's exact signature instead of the
# broader "any row with no check_method", because check_method IS NULL does
# NOT by itself mean "fabricated" in this schema:
#   * the CURRENT error path stores verdict=str(exc) and clears check_method on
#     purpose — a real error message that must not be erased;
#   * index_manager.bulk_check_index_status() puts a human-readable crawler
#     reason in verdict and never sets check_method;
#   * index_scheduler.job_weekly_rescan() writes REAL GSC verdicts but forgets
#     to set check_method (see report — worth fixing separately). Those rows
#     carry the indexing_state / page_fetch_state that GSC returns, which the
#     fabricated crawler rows always left NULL.
# Idempotent: the same predicate that selects a stale row stops matching once
# it is cleared, so after the first real run every boot is a no-op UPDATE
# affecting zero rows.
def _purge_fabricated_index_verdicts():
    import sqlalchemy as _sa
    import logging as _lg
    _log = _lg.getLogger(__name__)

    try:
        with _boot_engine.begin() as conn:
            cleaned = conn.execute(_sa.text(
                "UPDATE url_index_status "
                "SET verdict = NULL, robots_txt_state = NULL "
                "WHERE check_method IS NULL "
                "  AND verdict IN ('PASS', 'FAIL') "
                "  AND robots_txt_state = 'ALLOWED' "
                "  AND indexing_state IS NULL "
                "  AND page_fetch_state IS NULL"
            )).rowcount
        if cleaned:
            _log.info(
                "🧹 Index provenance cleanup: cleared fabricated verdict/"
                "robots_txt_state on %d crawler-only url_index_status row(s)",
                cleaned,
            )
    except Exception as _e:
        # url_index_status may not exist yet on a fresh DB — create_all handles that
        _log.warning("Index verdict cleanup skipped/failed: %s", _e)


try:
    _purge_fabricated_index_verdicts()
except Exception:
    pass


# One-time-equivalent sweep: encrypt any legacy PLAINTEXT workspace secrets in
# place. Idempotent + self-healing — values already carrying an enc:/plain:
# prefix are skipped, so after the first boot this is a no-op (a tiny SELECT
# over the small workspaces table). Runs only when a real Fernet key is set,
# so we never downgrade plaintext to a fake 'plain:' wrapper.
def _encrypt_legacy_workspace_secrets():
    import sqlalchemy as _sa
    import logging as _lg
    _log = _lg.getLogger(__name__)

    from app.core.key_manager import key_manager
    if not key_manager.encryption_enabled:
        _log.warning("Secret backfill skipped: KEY_ENCRYPTION_SECRET not set")
        return

    secret_cols = [
        "nextjs_api_key", "wp_app_password", "gsc_credentials_json",
        "telegram_bot_token", "nano_banana_api_key", "ga4_credentials_json",
    ]
    col_list = ", ".join(secret_cols)
    encrypted = 0
    try:
        with _boot_engine.begin() as conn:
            rows = conn.execute(
                _sa.text(f"SELECT id, {col_list} FROM workspaces ORDER BY id")
            ).mappings().all()
            for row in rows:
                for col in secret_cols:
                    val = row[col]
                    if not val:
                        continue
                    if val.startswith("enc:") or val.startswith("plain:"):
                        continue
                    conn.execute(
                        _sa.text(f"UPDATE workspaces SET {col} = :v WHERE id = :i"),
                        {"v": key_manager.encrypt_value(val), "i": row["id"]},
                    )
                    encrypted += 1
        if encrypted:
            _log.info("🔐 Secret backfill: encrypted %d legacy plaintext value(s)", encrypted)
    except Exception as _e:
        # workspaces table may not exist on a fresh DB — create_all handles that
        _log.warning("Secret backfill skipped/failed: %s", _e)

try:
    _encrypt_legacy_workspace_secrets()
except Exception:
    pass


# Self-healing sweep: recompute Rank-Tracker search_intent for every tracked
# keyword using the current (improved) rule-based classifier. Intent is derived
# purely from the keyword string, so recomputing is always correct and there is
# no human-edited value to clobber. Idempotent: only rows whose label actually
# changes are written, so after the first boot this is a no-op tiny SELECT.
def _reclassify_keyword_intents():
    import sqlalchemy as _sa
    import logging as _lg
    _log = _lg.getLogger(__name__)
    from app.utils.keyword_intent import classify_intent

    updated = 0
    try:
        with _boot_engine.begin() as conn:
            rows = conn.execute(
                _sa.text("SELECT id, keyword, search_intent FROM tracked_keywords")
            ).mappings().all()
            for row in rows:
                new_intent = classify_intent(row["keyword"])
                if new_intent != row["search_intent"]:
                    conn.execute(
                        _sa.text(
                            "UPDATE tracked_keywords SET search_intent = :v WHERE id = :i"
                        ),
                        {"v": new_intent, "i": row["id"]},
                    )
                    updated += 1
        if updated:
            _log.info("🎯 Intent backfill: reclassified %d tracked keyword(s)", updated)
    except Exception as _e:
        # tracked_keywords table may not exist on a fresh DB — create_all handles that
        _log.warning("Intent backfill skipped/failed: %s", _e)

try:
    _reclassify_keyword_intents()
except Exception:
    pass

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.core.rate_limiter import limiter

app = FastAPI(title="GenSeo AI API", version="7.1.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


from fastapi.responses import JSONResponse as _JSONResponse
from app.core.gemini import GeminiNotConfigured as _GeminiNotConfigured


@app.exception_handler(_GeminiNotConfigured)
async def _gemini_not_configured_handler(request, exc):
    # SaaS Phase 2: khách chưa nhập khoá = trạng thái "chưa cấu hình", không phải lỗi hệ thống
    return _JSONResponse(status_code=409, content={
        "detail": {"code": "PROVIDER_NOT_CONFIGURED", "provider": "gemini",
                   "message": "Tính năng này cần khoá Google Gemini. Vào Cài đặt › Khoá API để nhập.",
                   "configure_url": "/settings/api-keys#gemini"}})


from sqlalchemy.exc import StatementError as _StatementError


@app.exception_handler(_StatementError)
async def _statement_error_handler(request, exc):
    # SaaS Phase 6: chốt mã hoá ở EncryptedString ném HTTPException lúc flush → SQLAlchemy bọc
    # thành StatementError; trả đúng mã gốc (503 ENCRYPTION_NOT_CONFIGURED) thay vì 500.
    from fastapi import HTTPException as _HTTPException
    orig = getattr(exc, "orig", None)
    if isinstance(orig, _HTTPException):
        return _JSONResponse(status_code=orig.status_code, content={"detail": orig.detail})
    import logging as _lg_se
    _lg_se.getLogger(__name__).error("Database statement error: %s", exc)
    return _JSONResponse(status_code=500, content={"detail": "Lỗi lưu dữ liệu"})
# Without this middleware the limiter's default_limits never apply — only
# routes with an explicit @limiter.limit were limited.
from slowapi.middleware import SlowAPIMiddleware
app.add_middleware(SlowAPIMiddleware)

# ── Sensitive Data Log Masking ───────────────────────────────────────
# Apply SensitiveDataFilter to all loggers so API keys / tokens never
# appear in plaintext in log output, regardless of log level or handler.
import logging as _logging
from app.core.log_filter import SensitiveDataFilter as _SDF
from app.core.log_filter import install_global_masking as _install_masking
_install_masking()  # every record from every logger (app.*, httpx, uvicorn…)
_sensitive_filter = _SDF()
for _logger_name in ("", "uvicorn", "uvicorn.error", "uvicorn.access",
                     "fastapi", "celery", "celery.task", "sqlalchemy.engine"):
    _logging.getLogger(_logger_name).addFilter(_sensitive_filter)

from app.config import get_settings as _get_settings
_settings = _get_settings()

# Build CORS origins from env — dev origins only when DEBUG=true
origins = list({_settings.FRONTEND_URL, *_settings.CORS_ORIGINS})
if _settings.DEBUG:
    origins += ["http://localhost:5173", "http://localhost:3000"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── X-Forwarded-Host → request.url.host ───────────────────────────────
# uvicorn's --proxy-headers only handles X-Forwarded-Proto/For, NOT Host.
# Behind Next.js rewrite, FastAPI's Host header is the internal Docker
# service name (e.g. "api:8000"), so any 307 trailing-slash redirect emits
# Location: https://api:8000/... which the browser cannot reach. This
# middleware rewrites the Host header to the X-Forwarded-Host value so
# FastAPI builds redirect URLs using the public domain.
@app.middleware("http")
async def honor_forwarded_host(request, call_next):
    fwd_host = request.headers.get("x-forwarded-host")
    if fwd_host:
        new_headers = [
            (k, fwd_host.encode() if k == b"host" else v)
            for k, v in request.scope["headers"]
        ]
        request.scope["headers"] = new_headers
    return await call_next(request)


# ── Viewer role enforcement ──────────────────────────────────────────
# Only ~5/259 write endpoints explicitly guard role. Rather than audit
# each one, block viewers globally from mutating methods so a viewer
# token can't trigger Check Ranks / Run Audit / Generate Content / etc.
# Viewers still GET everything. Auth routes stay open (refresh / logout).
_WRITE_METHODS = {"POST", "PATCH", "DELETE", "PUT"}
_VIEWER_WRITE_ALLOWLIST = {
    "/api/v1/auth/login",
    "/api/v1/auth/logout",
    "/api/v1/auth/refresh",
    "/api/v1/auth/me",
    "/api/v1/auth/microsoft/exchange",
}
# Prefix-based allowlist for routes with path params (e.g. DELETE /api/v1/api-keys/5)
_VIEWER_WRITE_PREFIX_ALLOWLIST = {
    "/api/v1/api-keys",  # viewers can create/revoke their own API keys
}


@app.middleware("http")
async def enforce_viewer_readonly(request, call_next):
    if request.method not in _WRITE_METHODS:
        return await call_next(request)

    # API keys are read-only by contract (see get_current_user_or_api_key's
    # docstring) — block ALL writes made via X-API-Key, before consulting the
    # viewer allowlist below (that allowlist is for Bearer-token viewers
    # managing their own API keys, not for the API key itself to write).
    # This closes a bypass where routes with no per-route auth dependency of
    # their own (relying only on this middleware for write protection) could
    # be mutated via an API key despite the "viewer-only, no escalation"
    # contract — e.g. copilot.py's WordPress-mutating routes.
    if request.headers.get("x-api-key"):
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=403,
            content={"detail": "API key chỉ có quyền đọc (read-only), không được thao tác ghi."},
        )

    path = request.url.path
    if path in _VIEWER_WRITE_ALLOWLIST or any(path.startswith(p) for p in _VIEWER_WRITE_PREFIX_ALLOWLIST):
        return await call_next(request)

    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return await call_next(request)  # unauth request, let route handle 401
    token = auth.split(" ", 1)[1].strip()
    try:
        import jwt as _jwt
        from app.services.auth_service import SECRET_KEY, ALGORITHM
        claims = _jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = claims.get("sub")
    except Exception:
        return await call_next(request)  # bad token, let route handle 401
    from app.services.auth_service import AuthService
    if not AuthService.is_staff_access_claims(claims):
        return await call_next(request)  # not a staff token, let route handle 401

    # Read the CURRENT role from DB rather than trusting the JWT's role
    # claim — a just-demoted admin (e.g. admin → viewer via User Management)
    # would otherwise keep bypassing this write-block until their token
    # naturally expires, since the claim was baked in at login time.
    role = ""
    if email:
        try:
            from app.models.database import SessionLocal
            from app.models.auth import User
            with SessionLocal() as _db:
                user = _db.query(User).filter(User.email == email).first()
                role = (user.role or "").lower() if user else ""
        except Exception:
            role = (claims.get("role") or "").lower()  # DB hiccup — fall back to claim rather than block

    if role == "viewer":
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=403,
            content={"detail": "Tài khoản VIEWER chỉ được xem, không được thao tác."},
        )
    return await call_next(request)


# ── Audit Logging Middleware ─────────────────────────────────────────
# Ghi lại mọi thao tác write (POST/PUT/PATCH/DELETE) kèm user + IP.
# Fire-and-forget — lỗi DB không bao giờ làm hỏng request gốc.
_AUDIT_SKIP_PREFIXES = ("/api/v1/auth/", "/api/v1/health/", "/health", "/media/")

@app.middleware("http")
async def audit_log_middleware(request, call_next):
    response = await call_next(request)
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return response
    path = request.url.path
    if any(path.startswith(p) for p in _AUDIT_SKIP_PREFIXES):
        return response
    user_id, user_email, user_role = None, None, None
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        try:
            import jwt as _jwt
            from app.services.auth_service import SECRET_KEY, ALGORITHM
            claims = _jwt.decode(auth_header.split(" ", 1)[1], SECRET_KEY, algorithms=[ALGORITHM])
            user_id    = claims.get("id")
            user_email = claims.get("sub")
            user_role  = claims.get("role")
        except Exception:
            pass
    # Last hop = appended by our own reverse proxy, not client-spoofable
    # (see auth.py::login_for_access_token for why [0] is wrong here).
    ip = (request.headers.get("x-forwarded-for", "") or "").split(",")[-1].strip()
    if not ip and request.client:
        ip = request.client.host
    try:
        from app.models.database import SessionLocal
        from app.models.audit_log import AuditLog
        with SessionLocal() as _db:
            _db.add(AuditLog(
                user_id=user_id, user_email=user_email, user_role=user_role,
                action=f"{request.method} {path}",
                http_method=request.method,
                http_path=path,
                status_code=response.status_code,
                status="success" if response.status_code < 400 else "failed",
                ip_address=ip or "unknown",
                user_agent=request.headers.get("user-agent", "")[:500],
            ))
            _db.commit()
    except Exception:
        pass  # audit failure must never break the response
    return response


import os
from fastapi.staticfiles import StaticFiles
os.makedirs("data/media", exist_ok=True)
app.mount("/media", StaticFiles(directory="data/media"), name="media")

# ── Routes ────────────────────────────────────────────────────────────
# Routers với public endpoints — KHÔNG có _auth dependency:
#   auth_routes  : login / register / OAuth callbacks (public by design)
#   health_routes: /status dùng cho Docker healthcheck + monitoring
#   gsc_command  : /oauth/callback phải public (Google redirect không mang JWT)
# Tất cả routers còn lại dùng _auth = [Depends(get_current_active_user)]
app.include_router(auth_routes.router, prefix="/api/v1/auth", tags=["Auth & Users"])
app.include_router(health_routes.router, prefix="/api/v1/health", tags=["v7.0: System Health Monitor"])
# GSC: public_router chứa /oauth/callback (Google redirect, không có JWT)
# router chứa OAuth connect flow + routes ghi + /accounts (lộ token) — Bearer-only,
# auth baked-in tại router level
app.include_router(gsc_command_routes.public_router, prefix="/api/v1/gsc-command", tags=["Module 15: GSC Command Center"])
app.include_router(gsc_command_routes.router, prefix="/api/v1/gsc-command", tags=["Module 15: GSC Command Center"])
# read_router: các endpoint GSC đọc thuần analytics/report. Mang sẵn
# Depends(get_current_user_or_api_key) ở router level nên KHÔNG thêm
# dependencies=_auth (sẽ thành gate đôi) — cùng pattern với client_portal
# client_router bên dưới. Đây là router cho phép Connector API (X-API-Key) chạm
# tới GET /api/v1/gsc-command/keywords như connector_docs.py đã công bố; trước
# đây toàn bộ module nằm sau get_current_active_user (Bearer-only) nên key luôn 401.
app.include_router(gsc_command_routes.read_router, prefix="/api/v1/gsc-command", tags=["Module 15: GSC Command Center"])

app.include_router(dashboard.router, prefix="/api/v1/projects", tags=["Dashboard"], dependencies=_auth)
app.include_router(dashboard_overview_routes.router, prefix="/api/v1/dashboard", tags=["Dashboard Overview"], dependencies=_auth)
app.include_router(knowledge_routes.router, prefix="/api/v1/knowledge", tags=["SEO Intelligence OS"], dependencies=_auth)
app.include_router(audit.router, prefix="/api/v1/audit", tags=["Module 1: Technical SEO Audit"], dependencies=_auth)
app.include_router(geo.router, prefix="/api/v1/geo", tags=["Module 2: GEO Monitor"], dependencies=_auth)
app.include_router(index_mgr.router, prefix="/api/v1/index", tags=["Module 3: Index Manager"], dependencies=_auth)
from app.api.routes import index_boost as index_boost_routes  # 15/10: ép index trang của chính website
app.include_router(index_boost_routes.router, prefix="/api/v1/index-boost", tags=["Module 3: Ép index"], dependencies=_auth)
from app.api.routes import index_boost_public as index_boost_public_routes  # công khai theo mã khó đoán
app.include_router(index_boost_public_routes.router, prefix="/api/v1/public/index-boost", tags=["Module 3: Ép index (công khai)"])
app.include_router(content.router, prefix="/api/v1/content", tags=["Module 4: Content Engine"], dependencies=_auth)
app.include_router(copilot_routes.router, prefix="/api/v1/copilot", tags=["Module 2B: AI Co-Pilot"], dependencies=_auth)
app.include_router(keyword_routes.router, prefix="/api/v1/keyword", tags=["Module 5: Keyword Intelligence"], dependencies=_auth)
app.include_router(workspace_routes.router, prefix="/api/v1/workspaces", tags=["Multi-site Workspace"], dependencies=_auth)

from app.workspace_inspection.router import build_router as _inspection_router
from app.middleware.auth_middleware import get_current_active_user as _inspection_principal, assert_workspace_access as _inspection_guard
from app.models.database import get_db as _inspection_db
app.include_router(_inspection_router(_inspection_db, _inspection_principal, _inspection_guard),
                   prefix="/api/v1/workspace-inspection", tags=["Workspace inspection"])

from app.workspace_transfer.router import build_router as _transfer_router
from app.middleware.auth_middleware import require_admin as _transfer_admin, require_mfa_if_admin as _transfer_mfa
from app.models.database import get_db as _transfer_db
from app.services.auth_service import SECRET_KEY as _transfer_signing_key
app.include_router(_transfer_router(_transfer_db, _transfer_admin, _transfer_mfa, lambda: _transfer_signing_key),
                   prefix="/api/v1/workspace-transfer", tags=["Workspace metadata transfer"], dependencies=_auth)
app.include_router(calendar_routes.router, prefix="/api/v1/calendar", tags=["Module 6: Content Calendar"], dependencies=_auth)
app.include_router(backlink_routes.router, prefix="/api/v1/backlinks", tags=["Module 7: Backlink Monitor"], dependencies=_auth)
from app.backlink_catalog.router import create_router as _catalog_router
from app.middleware.auth_middleware import assert_workspace_access as _catalog_workspace_guard
from app.models.database import get_db as _catalog_db
app.include_router(_catalog_router(_catalog_db, get_current_user_or_api_key, _catalog_workspace_guard), tags=["Backlink Catalog"])
app.include_router(rank_tracker_routes.router, prefix="/api/v1/rank-tracker", tags=["Module 8: SERP Rank Tracker"], dependencies=_auth)
app.include_router(roi_routes.router, prefix="/api/v1/roi", tags=["Module 9: ROI Intelligence"], dependencies=_auth)
app.include_router(local_seo_routes.router, prefix="/api/v1/local-seo", tags=["Module 10: Local SEO"], dependencies=_auth)
app.include_router(ai_defense_routes.router, prefix="/api/v1/ai-defense", tags=["Module 11: AI Overview Defense"], dependencies=_auth)
app.include_router(link_building_routes.router, prefix="/api/v1/link-building", tags=["Module 12: Link Building"], dependencies=_auth)
app.include_router(client_portal_routes.router, prefix="/api/v1/client-portal", tags=["Module 13: Client Portal"], dependencies=_auth)
# public_router: /clients/login only — external ClientAccount holders authenticate
# with their own email/password, not an internal JWT/API-key, so it must NOT sit
# behind _auth (it used to, making external client login impossible).
app.include_router(client_portal_routes.public_router, prefix="/api/v1/client-portal", tags=["Module 13: Client Portal"])
# client_router: /my/* — external ClientAccount holders using the token returned by
# /clients/login. Gated by get_current_client (ClientAccount table); must NOT carry
# _auth, which only accepts internal User/API-key auth and would defeat the point.
app.include_router(client_portal_routes.client_router, prefix="/api/v1/client-portal", tags=["Module 13: Client Portal (client-facing)"])
app.include_router(competitive_intel_routes.router, prefix="/api/v1/competitive-intel", tags=["Module 14: Competitive Intelligence"], dependencies=_auth)
app.include_router(articles_routes.router, prefix="/api/v1/articles", tags=["Content Engine: Articles"], dependencies=_auth)
app.include_router(keyword_alerts_routes.router, prefix="/api/v1/keyword-alerts", tags=["Keyword Alerts"], dependencies=_auth)
app.include_router(trends_routes.router, prefix="/api/v1/trends", tags=["Google Trends"], dependencies=_auth)
app.include_router(ga4_routes.router, prefix="/api/v1/ga4", tags=["Google Analytics 4"], dependencies=_auth)
app.include_router(dataforseo_routes.router, prefix="/api/v1/dataforseo", tags=["DataForSEO"], dependencies=_auth)
app.include_router(reports_routes.router, prefix="/api/v1/reports", tags=["PDF Reports"], dependencies=_auth)
app.include_router(settings_routes.router, prefix="/api/v1/settings", tags=["Settings & API Connections"], dependencies=_auth)
from app.api.routes import account_credentials as account_credentials_routes  # SaaS Phase 2
app.include_router(account_credentials_routes.router, prefix="/api/v1/account/credentials", tags=["SaaS: Khoá API của khách"], dependencies=_auth)
from app.api.routes import google_oauth as google_oauth_routes  # SaaS Phase 3
app.include_router(google_oauth_routes.router, prefix="/api/v1/google", tags=["SaaS: Kết nối Google"], dependencies=_auth)
# SaaS Phase 4 — đăng ký công khai, tài khoản khách, console Mắt Bão, webhook thanh toán
from app.api.routes import signup as signup_routes, account_self as account_self_routes, admin_accounts as admin_accounts_routes
if not _settings.is_template:
    # Bản template (Phase 7): khách tự cài, tự trả hosting → không đăng ký công khai,
    # không console khách, không webhook thanh toán (route không tồn tại = 404).
    app.include_router(signup_routes.router, prefix="/api/v1/signup", tags=["SaaS: Đăng ký dùng thử"])  # công khai
    app.include_router(admin_accounts_routes.router, prefix="/api/v1/admin/accounts", tags=["SaaS: Console tài khoản khách"], dependencies=_auth)
    app.include_router(admin_accounts_routes.billing_router, prefix="/api/v1/billing", tags=["SaaS: Thanh toán"])  # công khai, ký HMAC
app.include_router(account_self_routes.router, prefix="/api/v1/account", tags=["SaaS: Tài khoản khách"], dependencies=_auth)
app.include_router(ai_chat_routes.router, prefix="/api/v1/ai-chat", tags=["AI Chatbot"], dependencies=_auth)
app.include_router(cluster_plan_routes.router, prefix="/api/v1/cluster-plan", tags=["Cluster Planning"], dependencies=_auth)
app.include_router(keyword_sources_routes.router, prefix="/api/v1/keyword-sources", tags=["Keyword Sources"], dependencies=_auth)
app.include_router(seo_audit_routes.router, prefix="/api/v1/seo-audit", tags=["SEO Audit (Full Site)"], dependencies=_auth)
app.include_router(content_calendar_routes.router, prefix="/api/v1/content-calendar", tags=["Content Calendar"], dependencies=_auth)
app.include_router(content_planner_routes.router, prefix="/api/v1/content-planner", tags=["Module 16: Content Planner"], dependencies=_auth)
app.include_router(content_ai_routes.router, prefix="/api/content", tags=["Content AI"], dependencies=_auth)
app.include_router(traffic_anomaly_routes.router, tags=["Traffic Anomaly Detection"], dependencies=_auth)
app.include_router(internal_links_routes.router, tags=["Internal Link Automation"], dependencies=_auth)
app.include_router(content_decay_routes.router, tags=["Content Decay Detection"], dependencies=_auth)
app.include_router(weekly_summary_routes.router, tags=["Weekly SEO Summary"], dependencies=_auth)
app.include_router(social_backlink_routes.router, prefix="/api/v1/social-backlinks", tags=["Module 17: Social Backlink Hub"], dependencies=_auth)
app.include_router(ai_visibility_routes.router, tags=["GEO - AI Visibility"], dependencies=_auth)
app.include_router(aio_intelligence_routes.router, prefix="/api/v1/aio", tags=["Module 11E: AIO Intelligence (GEO Tấn Công)"], dependencies=_auth)
app.include_router(geo_score_routes.router, tags=["GEO/AEO Intelligence"], dependencies=_auth)
app.include_router(content_health_routes.router, tags=["Content Health Loop"], dependencies=_auth)
app.include_router(content_schema_routes.router, dependencies=_auth)
app.include_router(kpi_routes.router, prefix="/api/v1/kpi", tags=["SEO Employee KPI"], dependencies=_auth)
app.include_router(audit_logs_routes.router, prefix="/api/v1/audit-logs", tags=["Audit Logs"], dependencies=_auth)
# MFA router — NO _auth dependency: /verify is public (user has no access token
# yet during login). Other routes carry their own get_current_active_user.
app.include_router(mfa_routes.router, prefix="/api/v1/auth/mfa", tags=["MFA / 2FA"])
app.include_router(api_keys_routes.router, prefix="/api/v1", tags=["API Keys"], dependencies=_auth)
# Public — no auth, shareable link with embedded key
app.include_router(connector_docs_routes.router, prefix="/api/v1")
app.include_router(seo_report_routes.router, prefix="/api/v1/seo-reports", tags=["Phase 8: Readiness Reports"], dependencies=_auth)
app.include_router(seo_intel_routes.router, prefix="/api/v1/seo-intelligence", tags=["Phase 9: Readiness Intelligence"], dependencies=_auth)
app.include_router(seo_automation_routes.router, prefix="/api/v1/seo-automation", tags=["Phase 10: Automation"], dependencies=_auth)
app.include_router(seo_solo_policy_routes.router, prefix="/api/v1/seo-solo-policy", tags=["Phase 11: Solo Safety Policy"], dependencies=_auth)


@app.on_event("startup")
async def startup_event():
    """v7.0 — Run startup health check + audit scheduler."""
    import logging
    logger = logging.getLogger(__name__)

    # Health check
    try:
        from app.infrastructure.health_monitor import run_startup_health_check
        results = await run_startup_health_check()
        logger.info("🏥 Startup health check: %s", results.get("summary", {}))
    except Exception as e:
        logger.warning("⚠️ Startup health check failed: %s", e)

    # Start publish fallback loop
    import asyncio
    async def publish_fallback_loop():
        from app.tasks import process_publish_queue, pre_publish_warning_task
        from datetime import datetime
        last_warning_run = 0
        
        while True:
            try:
                # Call the task function directly since it's a fallback if Celery is down
                if hasattr(process_publish_queue, '__wrapped__'):
                    process_publish_queue.__wrapped__(None)
                else:
                    process_publish_queue(None)
            except Exception as e:
                logger.error(f"Publish fallback failed: {e}")
            
            # Pre-publish warnings every 15 mins (approx 900 seconds)
            # We can just run it every 15 minutes
            current_time = datetime.now().timestamp()
            if current_time - last_warning_run >= 900:
                try:
                    if hasattr(pre_publish_warning_task, '__wrapped__'):
                        pre_publish_warning_task.__wrapped__(None)
                    else:
                        pre_publish_warning_task(None)
                    last_warning_run = current_time
                except Exception as e:
                    logger.error(f"Pre-publish warning fallback failed: {e}")

            await asyncio.sleep(300) # 5 minutes

    asyncio.create_task(publish_fallback_loop())

    # Start audit scheduler. Every scheduler below is gated by
    # scheduler_guard.should_run_schedulers(): with `uvicorn --workers 2` only
    # the elected worker actually runs the cron jobs, so this log line must not
    # claim "started" in the worker that skipped.
    try:
        from app.services.audit_scheduler import audit_scheduler
        from app.services.scheduler_guard import should_run_schedulers
        audit_scheduler.start()
        if should_run_schedulers():
            logger.info("✅ Audit scheduler started")
        else:
            logger.info("⏭️ Scheduler bỏ qua ở process này (process khác đang chạy)")
    except Exception as e:
        logger.warning("⚠️ Audit scheduler failed to start: %s", e)

    # GSC token encryption-at-rest — loud alert if disabled (not just a log
    # line), plus force-migrate any legacy plaintext token left over from
    # before the secret was set (normally only self-heals lazily on next read).
    try:
        from app.core.key_manager import key_manager
        from app.services.telegram_service import send_ops_alert
        if not key_manager.encryption_enabled:
            logger.error("🚨 KEY_ENCRYPTION_SECRET not set — GSC tokens stored as plain JSON")
            await send_ops_alert(
                "🚨 GenSeo AI: KEY_ENCRYPTION_SECRET chưa được set trên Coolify — "
                "GSC OAuth token + workspace secrets đang lưu dạng plain JSON, "
                "KHÔNG mã hoá tại rest. Set biến này trong Coolify env vars rồi redeploy."
            )
        else:
            migrated = key_manager.migrate_plaintext_tokens()
            if migrated:
                logger.info("🔐 Migrated %d legacy plaintext GSC token(s) to encrypted", migrated)
    except Exception as e:
        logger.warning("⚠️ Key encryption startup check failed: %s", e)

    # Auto Create Admin
    try:
        from app.services.auth_service import AuthService
        from app.models.database import SessionLocal
        with SessionLocal() as db:
            data_loss_signal = AuthService.auto_create_admin(db)
        if data_loss_signal and data_loss_signal.get("fresh_admin_created"):
            from app.services.telegram_service import send_ops_alert
            await send_ops_alert(
                "🚨 GenSeo AI: no superadmin found on boot — auto-created "
                f"'{data_loss_signal['admin_email']}'.\n"
                "This is normal ONLY on a brand-new install. If this app has run "
                "before, the database was reset or the volume was lost.\n"
                f"workspaces={data_loss_signal['workspace_count']} "
                f"articles={data_loss_signal['article_count']}"
            )
        elif data_loss_signal and data_loss_signal.get("password_overwritten"):
            from app.services.telegram_service import send_ops_alert
            await send_ops_alert(
                f"⚠️ GenSeo AI: superadmin '{data_loss_signal['admin_email']}' password "
                "did not match ADMIN_INITIAL_PASSWORD on boot and was reset to it. "
                "If you changed the password via the UI recently, that change was just "
                "silently discarded — unset ADMIN_INITIAL_PASSWORD in Coolify once "
                "you're happy with the current password."
            )
    except Exception as e:
        logger.warning("⚠️ Failed to auto-create admin: %s", e)

    # Start rank scheduler
    try:
        from app.services.rank_scheduler import setup_rank_scheduler
        setup_rank_scheduler()
    except Exception as e:
        logger.warning("⚠️ Rank scheduler failed to start: %s", e)

    # Start link building scheduler
    try:
        from app.services.link_scheduler import setup_link_scheduler
        setup_link_scheduler()
    except Exception as e:
        logger.warning("⚠️ Link scheduler failed to start: %s", e)

    # Start index lifecycle scheduler
    try:
        from app.services.index_scheduler import start_index_scheduler
        start_index_scheduler()
    except Exception as e:
        logger.warning("⚠️ Index scheduler failed to start: %s", e)

    # Start publish scheduler — auto-publishes scheduled articles when their time comes
    try:
        from app.services.publish_scheduler import setup_publish_scheduler
        setup_publish_scheduler()
    except Exception as e:
        logger.warning("⚠️ Publish scheduler failed to start: %s", e)

    # Start GEO Visibility auto-scan scheduler (Mon+Thu 08:00 + Tue–Sun 07:30).
    # Master switch OFF by default. Once GEO_AUTO_SCAN_ENABLED=true, actual
    # scans still only run for workspaces with geo_scan_enabled=True (opt-in,
    # Workspace model) — plus a daily Gemini-call budget guard
    # (GEO_SCAN_DAILY_GEMINI_CAP) as a second safety net against runaway cost.
    try:
        if _settings.GEO_AUTO_SCAN_ENABLED:
            from app.services.geo_visibility_scheduler import setup_geo_visibility_scheduler
            setup_geo_visibility_scheduler()
            logger.info("✅ GEO Visibility auto-scan ENABLED (GEO_AUTO_SCAN_ENABLED=true) — scoped to opted-in workspaces + daily budget cap")
        else:
            logger.info("⏸️ GEO Visibility auto-scan DISABLED by default — set GEO_AUTO_SCAN_ENABLED=true to enable (needs Gemini billing)")
    except Exception as e:
        logger.warning("⚠️ GEO Visibility scheduler failed to start: %s", e)

    try:
        from app.services.agent_monitor_scheduler import setup_agent_monitor_scheduler
        setup_agent_monitor_scheduler()
        logger.info("✅ Agent Readiness Monitor scheduler started (Phase 5)")
    except Exception as e:
        logger.warning("⚠️ Agent Monitor scheduler failed to start: %s", e)

    # Content-decay detection (Mon 04:00) + weekly summary send (Sun 20:00) —
    # previously manual-trigger-only / dependent on unconfirmed Celery Beat.
    try:
        from app.services.ops_weekly_scheduler import setup_ops_weekly_scheduler
        setup_ops_weekly_scheduler()
        logger.info("✅ Ops weekly scheduler started (content-decay detection + weekly summary)")
    except Exception as e:
        logger.warning("⚠️ Ops weekly scheduler failed to start: %s", e)


@app.on_event("shutdown")
async def shutdown_event():
    """Graceful shutdown of background services."""
    try:
        from app.services.audit_scheduler import audit_scheduler
        audit_scheduler.shutdown()
    except Exception:
        pass

    try:
        from app.services.rank_scheduler import scheduler as rank_sched
        rank_sched.shutdown(wait=False)
    except Exception:
        pass

    try:
        from app.services.link_scheduler import scheduler as link_sched
        link_sched.shutdown(wait=False)
    except Exception:
        pass

    try:
        from app.services.index_scheduler import scheduler as index_sched
        index_sched.shutdown(wait=False)
    except Exception:
        pass


@app.get("/")
def root():
    return {"message": "Welcome to GenSeo AI Backend API v7.0", "version": "7.0.0"}


@app.get("/health")
async def health_check():
    """Quick health endpoint for Docker/load balancer."""
    return {"status": "ok", "version": "7.0.0"}
