"""
Migration: Add planner_item_id to articles table
Links articles to Content Planner items for bi-directional status sync.
"""

import sqlite3
import sys
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "genseo.db")

def migrate():
    if not os.path.exists(DB_PATH):
        print(f"[WARN] Database not found at {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Check if column already exists
    cursor.execute("PRAGMA table_info(articles)")
    columns = [row[1] for row in cursor.fetchall()]

    if "planner_item_id" in columns:
        print("[OK] Column planner_item_id already exists in articles table")
        conn.close()
        return

    print("[MIGRATE] Adding planner_item_id column to articles table...")
    cursor.execute("""
        ALTER TABLE articles
        ADD COLUMN planner_item_id INTEGER
        REFERENCES cp_items(id) ON DELETE SET NULL
    """)
    conn.commit()
    print("[OK] planner_item_id column added successfully")

    conn.close()

if __name__ == "__main__":
    migrate()
