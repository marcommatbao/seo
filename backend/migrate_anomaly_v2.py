"""
GenSeo AI — DB Migration v2: Traffic Anomaly + GA4 + Threshold Columns
=======================================================================
Run once: python migrate_anomaly_v2.py

Adds new columns to:
  - traffic_anomalies: GA4 enrichment fields
  - workspaces: per-workspace anomaly detection thresholds
"""

import sys
import os

# Add backend to path so app.models.database is importable
sys.path.insert(0, os.path.dirname(__file__))

from app.models.database import engine
from sqlalchemy import text

TRAFFIC_ANOMALY_COLUMNS = [
    "ALTER TABLE traffic_anomalies ADD COLUMN sessions_current INTEGER",
    "ALTER TABLE traffic_anomalies ADD COLUMN sessions_previous INTEGER",
    "ALTER TABLE traffic_anomalies ADD COLUMN users_current INTEGER",
    "ALTER TABLE traffic_anomalies ADD COLUMN bounce_rate_current FLOAT",
    "ALTER TABLE traffic_anomalies ADD COLUMN bounce_rate_previous FLOAT",
    "ALTER TABLE traffic_anomalies ADD COLUMN sessions_change_pct FLOAT",
]

WORKSPACE_COLUMNS = [
    "ALTER TABLE workspaces ADD COLUMN anomaly_click_drop_threshold FLOAT",
    "ALTER TABLE workspaces ADD COLUMN anomaly_position_drop_threshold FLOAT",
    "ALTER TABLE workspaces ADD COLUMN anomaly_ctr_drop_threshold FLOAT",
    "ALTER TABLE workspaces ADD COLUMN anomaly_impression_drop_threshold FLOAT",
    "ALTER TABLE workspaces ADD COLUMN anomaly_notify_telegram BOOLEAN DEFAULT 1",
]


def run_migration():
    print("🚀 Running Traffic Anomaly v2 DB migration...")
    added = 0
    skipped = 0

    with engine.connect() as conn:
        for stmt in TRAFFIC_ANOMALY_COLUMNS + WORKSPACE_COLUMNS:
            col_name = stmt.split("ADD COLUMN")[1].strip().split()[0]
            try:
                conn.execute(text(stmt))
                print(f"  ✅ Added column: {col_name}")
                added += 1
            except Exception as e:
                err = str(e).lower()
                if "duplicate column" in err or "already exists" in err:
                    print(f"  ⏩ Skipped (already exists): {col_name}")
                    skipped += 1
                else:
                    print(f"  ❌ Error on {col_name}: {e}")
                    raise
        conn.commit()

    print(f"\n✅ Migration complete: {added} added, {skipped} skipped.")


if __name__ == "__main__":
    run_migration()
