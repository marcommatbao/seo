from app.models.database import engine
import sqlalchemy
insp = sqlalchemy.inspect(engine)
db_cols = set(c['name'] for c in insp.get_columns('backlinks'))
from app.models.link_building import Backlink
model_cols = set(c.name for c in Backlink.__table__.columns)
missing = sorted(model_cols - db_cols)
extra = sorted(db_cols - model_cols)
with open('col_diff.txt', 'w') as f:
    f.write(f"Missing in DB: {missing}\n")
    f.write(f"Extra in DB: {extra}\n")
    f.write(f"DB columns: {sorted(db_cols)}\n")
    f.write(f"Model columns: {sorted(model_cols)}\n")
print("Written to col_diff.txt")
