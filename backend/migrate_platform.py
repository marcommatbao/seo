"""
GenSeo AI - Migration: Add platform_type, nextjs_api_url, nextjs_api_key
Run this script ONCE to add 3 new columns to workspaces table.

Usage:
    cd backend
    python migrate_platform.py
"""

import sqlite3
import os
import sys

def _resolve_db_path():
    """Read DATABASE_URL from .env and extract the SQLite file path."""
    env_file = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_file):
        with open(env_file, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if line.startswith("DATABASE_URL="):
                    url = line.split("=", 1)[1].strip()
                    if url.startswith("sqlite:///./"):
                        rel = url[len("sqlite:///./"):]
                        return os.path.join(os.path.dirname(__file__), rel)
                    elif url.startswith("sqlite:///"):
                        return url[len("sqlite:///"):]
    # fallback
    return os.path.join(os.path.dirname(__file__), "genseo_local.db")

DB_PATH = _resolve_db_path()

def run_migration():
    if not os.path.exists(DB_PATH):
        print(f"[ERROR] Database not found: {DB_PATH}")
        print("Make sure the backend has run at least once to create the DB.")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("PRAGMA table_info(workspaces)")
    existing_cols = {row[1] for row in cursor.fetchall()}
    print(f"Current columns: {sorted(existing_cols)}")

    migrations = [
        (
            "platform_type",
            "ALTER TABLE workspaces ADD COLUMN platform_type VARCHAR(20) NOT NULL DEFAULT 'wordpress'"
        ),
        (
            "nextjs_api_url",
            "ALTER TABLE workspaces ADD COLUMN nextjs_api_url VARCHAR(500)"
        ),
        (
            "nextjs_api_key",
            "ALTER TABLE workspaces ADD COLUMN nextjs_api_key VARCHAR(500)"
        ),
    ]

    applied = 0
    for col_name, sql in migrations:
        if col_name in existing_cols:
            print(f"[SKIP]  Column '{col_name}' already exists.")
        else:
            try:
                cursor.execute(sql)
                conn.commit()
                print(f"[OK]    Added column '{col_name}'.")
                applied += 1
            except Exception as e:
                print(f"[ERROR] Cannot add column '{col_name}': {e}")
                conn.rollback()

    conn.close()

    if applied == 0:
        print("\nAll columns already exist. No migration needed.")
    else:
        print(f"\nMigration done. Added {applied} new column(s).")
        print("Restart the backend to apply changes.")


if __name__ == "__main__":
    run_migration()
