import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), "genseo.db")
print(f"Connecting to {db_path}")

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("UPDATE workspaces SET gsc_property = 'sc-domain:matbao.net' WHERE id = 1")
    cursor.execute("UPDATE workspaces SET gsc_property = 'sc-domain:matbao.in' WHERE id = 2")
    conn.commit()
    print("Successfully updated workspace 1 and 2")
except Exception as e:
    print(f"Failed: {e}")
finally:
    if 'conn' in locals():
        conn.close()
