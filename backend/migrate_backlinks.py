"""
Migrate backlinks table to match updated model.
Adds missing columns and handles rename.
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "genseo.db")

MIGRATIONS = [
    # Add missing columns
    "ALTER TABLE backlinks ADD COLUMN target_domain VARCHAR(500) DEFAULT ''",
    "ALTER TABLE backlinks ADD COLUMN dr_tier VARCHAR(20) DEFAULT 'low'",
    "ALTER TABLE backlinks ADD COLUMN data_source VARCHAR(20) DEFAULT 'manual'",
    "ALTER TABLE backlinks ADD COLUMN is_vip BOOLEAN DEFAULT 0",
    "ALTER TABLE backlinks ADD COLUMN is_disavowed BOOLEAN DEFAULT 0",
    "ALTER TABLE backlinks ADD COLUMN is_spam BOOLEAN DEFAULT 0",
    "ALTER TABLE backlinks ADD COLUMN tags JSON DEFAULT '[]'",
    "ALTER TABLE backlinks ADD COLUMN source_page_title TEXT",
    "ALTER TABLE backlinks ADD COLUMN ref_domain_traffic INTEGER DEFAULT 0",
    "ALTER TABLE backlinks ADD COLUMN first_seen_at DATETIME",
    "ALTER TABLE backlinks ADD COLUMN last_seen_at DATETIME",
    "ALTER TABLE backlinks ADD COLUMN lost_at DATETIME",
    # Migrate data from old columns to new columns
    "UPDATE backlinks SET first_seen_at = first_seen_date WHERE first_seen_date IS NOT NULL AND first_seen_at IS NULL",
    "UPDATE backlinks SET lost_at = lost_date WHERE lost_date IS NOT NULL AND lost_at IS NULL",
    "UPDATE backlinks SET ref_domain_traffic = referring_traffic WHERE referring_traffic IS NOT NULL AND ref_domain_traffic = 0",
    "UPDATE backlinks SET data_source = source WHERE source IS NOT NULL AND data_source = 'manual'",
    # Populate target_domain from target_url
    """UPDATE backlinks SET target_domain = REPLACE(REPLACE(REPLACE(target_url, 'https://', ''), 'http://', ''), 'www.', '') WHERE target_domain = '' OR target_domain IS NULL""",
    # Populate dr_tier from domain_rating
    """UPDATE backlinks SET dr_tier = CASE
        WHEN domain_rating >= 80 THEN 'premium'
        WHEN domain_rating >= 60 THEN 'high'
        WHEN domain_rating >= 30 THEN 'medium'
        ELSE 'low'
    END WHERE dr_tier = 'low' OR dr_tier IS NULL""",
]

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    for sql in MIGRATIONS:
        try:
            cursor.execute(sql)
            print(f"  ✅ {sql[:70]}...")
        except Exception as e:
            err = str(e)
            if "duplicate column" in err.lower():
                print(f"  ⏭️  Column already exists, skipping: {sql[:60]}...")
            else:
                print(f"  ⚠️  {err}: {sql[:60]}...")
    
    conn.commit()
    
    # Verify
    cursor.execute("SELECT count(*) FROM backlinks")
    count = cursor.fetchone()[0]
    print(f"\n📊 Total backlinks in DB: {count}")
    
    conn.close()
    print("✅ Migration complete!")


if __name__ == "__main__":
    migrate()
