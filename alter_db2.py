import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'backend')))
import sqlite3

try:
    db = sqlite3.connect('backend/genseo_local.db')
    db.execute('ALTER TABLE rank_history ADD COLUMN top_100 JSON;')
    db.commit()
    print("SUCCESS")
except sqlite3.OperationalError:
    print("Column already exists or another error occurred")
finally:
    db.close()
