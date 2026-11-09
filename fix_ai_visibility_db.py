"""Fix AI Visibility DB: add ALL missing columns to genseo_local.db"""
import sqlite3
import os

DB_PATH = os.path.join("backend", "genseo_local.db")

def add_column_safe(cursor, table, column, col_type):
    """Add column if it doesn't exist."""
    try:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
        print(f"  ✅ Added {table}.{column}")
    except sqlite3.OperationalError as e:
        if "duplicate column" in str(e).lower():
            print(f"  ⏭️  {table}.{column} already exists")
        else:
            print(f"  ❌ Error adding {table}.{column}: {e}")

def migrate():
    if not os.path.exists(DB_PATH):
        print(f"❌ DB not found at {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # ── 1. Create tables if not exist ──
    print("\n═══ Creating tables if not exist ═══")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ai_visibility_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workspace_id INTEGER NOT NULL,
        brand_name VARCHAR(255) NOT NULL,
        domain VARCHAR(255),
        visibility_score REAL DEFAULT 0.0,
        total_mentions INTEGER DEFAULT 0,
        total_citations INTEGER DEFAULT 0,
        cited_pages_count INTEGER DEFAULT 0,
        openai_mentions INTEGER DEFAULT 0,
        openai_citations INTEGER DEFAULT 0,
        gemini_mentions INTEGER DEFAULT 0,
        gemini_citations INTEGER DEFAULT 0,
        perplexity_mentions INTEGER DEFAULT 0,
        perplexity_citations INTEGER DEFAULT 0,
        ai_overview_mentions INTEGER DEFAULT 0,
        ai_overview_citations INTEGER DEFAULT 0,
        mentions_by_country JSON,
        total_prompts_scanned INTEGER DEFAULT 0,
        sentiment_overall VARCHAR(50),
        sentiment_score REAL DEFAULT 0.0,
        brand_attributes JSON,
        competitors_detected JSON,
        share_of_voice REAL DEFAULT 0.0,
        cited_pages_detail JSON,
        scan_date DATETIME DEFAULT CURRENT_TIMESTAMP,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    print("✅ ai_visibility_snapshots table ready")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ai_visibility_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_id INTEGER REFERENCES ai_visibility_snapshots(id),
        workspace_id INTEGER NOT NULL,
        prompt TEXT NOT NULL,
        platform VARCHAR(50) NOT NULL,
        is_mentioned BOOLEAN DEFAULT 0,
        is_cited BOOLEAN DEFAULT 0,
        citation_url TEXT,
        citation_position INTEGER,
        response_snippet TEXT,
        search_volume INTEGER DEFAULT 0,
        topic_id INTEGER,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    print("✅ ai_visibility_results table ready")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ai_visibility_topics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workspace_id INTEGER NOT NULL,
        snapshot_id INTEGER REFERENCES ai_visibility_snapshots(id),
        topic_name VARCHAR(255) NOT NULL,
        topic_name_vi VARCHAR(255),
        visibility_score REAL DEFAULT 0.0,
        your_mentions INTEGER DEFAULT 0,
        competitor_mentions INTEGER DEFAULT 0,
        ai_volume INTEGER DEFAULT 0,
        prompts_count INTEGER DEFAULT 0,
        topic_prompts JSON,
        intent_distribution JSON,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    print("✅ ai_visibility_topics table ready")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ai_visibility_prompt_configs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workspace_id INTEGER NOT NULL,
        prompt TEXT NOT NULL,
        is_active BOOLEAN DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    print("✅ ai_visibility_prompt_configs table ready")

    # ── 2. Add missing columns (each in separate try/catch) ──
    print("\n═══ Adding missing columns ═══")

    # Snapshots columns
    snapshot_cols = [
        ("sentiment_overall", "VARCHAR(50)"),
        ("sentiment_score", "REAL DEFAULT 0.0"),
        ("brand_attributes", "JSON"),
        ("competitors_detected", "JSON"),
        ("share_of_voice", "REAL DEFAULT 0.0"),
        ("cited_pages_detail", "JSON"),
        ("perplexity_mentions", "INTEGER DEFAULT 0"),
        ("perplexity_citations", "INTEGER DEFAULT 0"),
        ("mentions_by_country", "JSON"),
    ]
    for col, ctype in snapshot_cols:
        add_column_safe(cursor, "ai_visibility_snapshots", col, ctype)

    # Topics columns
    topics_cols = [
        ("competitor_mentions", "INTEGER DEFAULT 0"),
        ("topic_name_vi", "VARCHAR(255)"),
        ("intent_distribution", "JSON"),
        ("topic_prompts", "JSON"),
    ]
    for col, ctype in topics_cols:
        add_column_safe(cursor, "ai_visibility_topics", col, ctype)

    # Results columns
    results_cols = [
        ("topic_id", "INTEGER"),
        ("search_volume", "INTEGER DEFAULT 0"),
    ]
    for col, ctype in results_cols:
        add_column_safe(cursor, "ai_visibility_results", col, ctype)

    conn.commit()
    conn.close()
    print("\n🎉 Migration complete! All tables and columns are up to date.")

if __name__ == "__main__":
    migrate()
