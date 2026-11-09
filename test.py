import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'backend')))
import traceback
from app.models.database import SessionLocal
from app.services.rank_tracker_service import add_keywords

try:
    db = SessionLocal()
    add_keywords(db, 3, ['seo tools'], 'desktop', 'Vietnam', None)
    print('SUCCESS')
except Exception as e:
    traceback.print_exc()
finally:
    db.close()
