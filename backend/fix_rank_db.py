import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.models.database import engine, Base
from app.models.rank_tracker import RankingAnnotation, TrackedKeyword
import sqlalchemy

print("Creating new tables...")
Base.metadata.create_all(bind=engine)
print("Done creating tables.")

print("Adding tags column to tracked_keywords...")
try:
    with engine.connect() as conn:
        conn.execute(sqlalchemy.text("ALTER TABLE tracked_keywords ADD COLUMN tags JSON;"))
        conn.commit()
    print("Added tags successfully!")
except Exception as e:
    print("Tags column might already exist or error:", e)
