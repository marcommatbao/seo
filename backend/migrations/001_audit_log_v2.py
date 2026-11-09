"""
Migration 001 — Audit Log v1 → v2
===================================
Thêm các columns mới cho full audit trail.
Có thể chạy nhiều lần — dùng ADD COLUMN IF NOT EXISTS (PostgreSQL).

Chạy thủ công:
    cd backend && python migrations/001_audit_log_v2.py

Hoặc tự động khi app khởi động qua _run_column_migrations() trong main.py.
"""

import os
import sys

# Allow running from backend/ directory
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    os.environ.get("DATABASE_URL", "sqlite:///./genseo_local.db"),
)

_SQLITE = "sqlite" in DATABASE_URL

# ── Columns to add ──────────────────────────────────────────────────
# Tuples: (column_name, column_def_postgresql, column_def_sqlite)
_NEW_COLUMNS: list[tuple[str, str, str]] = [
    ("workspace_id",    "INTEGER",       "INTEGER"),
    ("action",          "VARCHAR(100)",  "VARCHAR(100)"),
    ("entity_type",     "VARCHAR(100)",  "VARCHAR(100)"),
    ("entity_id",       "VARCHAR(100)",  "VARCHAR(100)"),
    ("entity_name",     "VARCHAR(500)",  "VARCHAR(500)"),
    ("payload_before",  "JSONB",         "TEXT"),
    ("payload_after",   "JSONB",         "TEXT"),
    ("http_method",     "VARCHAR(10)",   "VARCHAR(10)"),
    ("http_path",       "VARCHAR(500)",  "VARCHAR(500)"),
    ("status",          "VARCHAR(20) DEFAULT 'success'", "VARCHAR(20) DEFAULT 'success'"),
    ("error_message",   "VARCHAR(1000)", "VARCHAR(1000)"),
    # created_at alias (v1 used "timestamp")
    ("created_at",      "TIMESTAMPTZ",   "DATETIME"),
]

# Columns that existed in v1 — rename for clarity
_RENAME_COLUMNS: list[tuple[str, str]] = [
    ("method", "http_method"),
    ("path",   "http_path"),
]

# Indexes to add
_INDEXES = [
    "CREATE INDEX IF NOT EXISTS ix_audit_ws_created    ON audit_logs (workspace_id, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_audit_user_created  ON audit_logs (user_id, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_audit_entity        ON audit_logs (entity_type, entity_id)",
    "CREATE INDEX IF NOT EXISTS ix_audit_action_entity ON audit_logs (action, entity_type)",
]


def run_migration(engine) -> None:
    with engine.connect() as conn:

        # 1. Add new columns (idempotent)
        for col, pg_def, sq_def in _NEW_COLUMNS:
            col_def = sq_def if _SQLITE else pg_def
            try:
                if _SQLITE:
                    conn.execute(text(
                        f"ALTER TABLE audit_logs ADD COLUMN {col} {col_def}"
                    ))
                else:
                    conn.execute(text(
                        f"ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS {col} {col_def}"
                    ))
                print(f"  + added column: {col}")
            except Exception as e:
                if "duplicate column" in str(e).lower() or "already exists" in str(e).lower():
                    print(f"  ~ column exists (skip): {col}")
                else:
                    print(f"  ! column {col} error: {e}")

        # 2. Backfill: copy method→http_method, path→http_path where they exist in v1
        if not _SQLITE:
            try:
                conn.execute(text(
                    "UPDATE audit_logs SET http_method = method, http_path = path "
                    "WHERE http_method IS NULL AND method IS NOT NULL"
                ))
                print("  ~ backfilled http_method/http_path from v1 method/path")
            except Exception as e:
                print(f"  ~ backfill skipped: {e}")

        # 3. Backfill: created_at from timestamp (v1 column name)
        if not _SQLITE:
            try:
                conn.execute(text(
                    "UPDATE audit_logs SET created_at = timestamp "
                    "WHERE created_at IS NULL AND timestamp IS NOT NULL"
                ))
                print("  ~ backfilled created_at from timestamp")
            except Exception as e:
                print(f"  ~ backfill created_at skipped: {e}")

        # 4. Add indexes (idempotent — IF NOT EXISTS)
        if not _SQLITE:
            for idx_sql in _INDEXES:
                try:
                    conn.execute(text(idx_sql))
                    print(f"  + index: {idx_sql.split('ix_')[1].split(' ')[0]}")
                except Exception as e:
                    print(f"  ~ index error: {e}")

        conn.commit()
    print("Migration 001 complete.")


if __name__ == "__main__":
    engine = create_engine(DATABASE_URL)
    print(f"Running migration 001 on {DATABASE_URL[:40]}...")
    run_migration(engine)
