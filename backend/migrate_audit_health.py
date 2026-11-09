"""Migration: Add URL Health Map columns to audit_page_results"""
from app.models.database import engine
from sqlalchemy import text

migrations = [
    "ALTER TABLE audit_page_results ADD COLUMN inlinks_count INTEGER DEFAULT 0",
    "ALTER TABLE audit_page_results ADD COLUMN gsc_clicks INTEGER DEFAULT 0",
    "ALTER TABLE audit_page_results ADD COLUMN gsc_impressions INTEGER DEFAULT 0",
    "ALTER TABLE audit_page_results ADD COLUMN gsc_position FLOAT DEFAULT 0",
    "ALTER TABLE audit_page_results ADD COLUMN gsc_ctr FLOAT DEFAULT 0",
    "ALTER TABLE audit_page_results ADD COLUMN link_health VARCHAR(20) DEFAULT 'unknown'",
]

with engine.connect() as conn:
    for sql in migrations:
        try:
            conn.execute(text(sql))
            col = sql.split("ADD COLUMN ")[1].split(" ")[0]
            print(f"  OK: {col}")
        except Exception as e:
            if "duplicate column" in str(e).lower():
                col = sql.split("ADD COLUMN ")[1].split(" ")[0]
                print(f"  SKIP (exists): {col}")
            else:
                print(f"  ERROR: {e}")
    conn.commit()
    print("Migration completed!")
