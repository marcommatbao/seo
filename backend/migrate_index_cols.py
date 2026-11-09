"""Add is_indexed and index_checked_at columns to backlinks table."""
from app.models.database import engine
from sqlalchemy import text

with engine.connect() as conn:
    # Add is_indexed
    try:
        conn.execute(text("ALTER TABLE backlinks ADD COLUMN is_indexed BOOLEAN"))
        conn.commit()
        print("✅ Added is_indexed column")
    except Exception as e:
        print(f"is_indexed: {e}")

    # Add index_checked_at
    try:
        conn.execute(text("ALTER TABLE backlinks ADD COLUMN index_checked_at DATETIME"))
        conn.commit()
        print("✅ Added index_checked_at column")
    except Exception as e:
        print(f"index_checked_at: {e}")

print("Done!")
