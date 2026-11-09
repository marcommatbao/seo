"""Fix missing columns in workspaces table."""
from app.models.database import engine
from app.models.workspace import Workspace
from sqlalchemy import text

model_cols = {c.name: c for c in Workspace.__table__.columns}

conn = engine.connect()
result = conn.execute(text("PRAGMA table_info(workspaces)"))
db_cols = {row[1] for row in result.fetchall()}

missing = set(model_cols.keys()) - db_cols
print("Missing columns: " + str(missing))

for col_name in sorted(missing):
    col = model_cols[col_name]
    col_type = str(col.type)
    default_clause = ""

    if col.default is not None and hasattr(col.default, "arg"):
        arg = col.default.arg
        if isinstance(arg, str):
            default_clause = " DEFAULT '" + arg + "'"
        elif isinstance(arg, (int, float)):
            default_clause = " DEFAULT " + str(arg)

    sql = "ALTER TABLE workspaces ADD COLUMN " + col_name + " " + col_type + default_clause
    print("  -> " + sql)
    conn.execute(text(sql))
    conn.commit()

conn.close()
print("Done! All missing columns added!")

# Verify
conn2 = engine.connect()
result2 = conn2.execute(text("PRAGMA table_info(workspaces)"))
final_cols = [row[1] for row in result2.fetchall()]
print("Total columns now: " + str(len(final_cols)))
conn2.close()

# Test create
from app.models.database import SessionLocal
db = SessionLocal()
try:
    ws = Workspace(name='_test_', site_url='https://_test_.dev', monthly_target=0)
    db.add(ws)
    db.commit()
    print("CREATE TEST: OK (id=" + str(ws.id) + ")")
    db.delete(ws)
    db.commit()
    print("Cleaned up test record")
except Exception as e:
    print("CREATE TEST FAILED: " + str(e))
finally:
    db.close()
