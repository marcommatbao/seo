from app.models.database import engine, Base
# Import all models to ensure they are registered in Base.metadata
import app.models.workspace
import app.models.gsc_command_center
import app.models.roi

from sqlalchemy import text

def fix_all_tables():
    conn = engine.connect()
    
    for table_name, table_obj in Base.metadata.tables.items():
        print(f"\nChecking table: {table_name}")
        
        # Get existing columns in DB
        result = conn.execute(text(f"PRAGMA table_info({table_name})"))
        db_cols = {row[1] for row in result.fetchall()}
        
        # Get columns defined in SQLAlchemy
        model_cols = {c.name: c for c in table_obj.columns}
        
        missing = set(model_cols.keys()) - db_cols
        if not missing:
            print("  -> OK (no missing columns)")
            continue
            
        print("  -> Missing columns: " + str(missing))
        
        for col_name in sorted(missing):
            col = model_cols[col_name]
            col_type = str(col.type)
            default_clause = ""
            
            if col.default is not None and hasattr(col.default, "arg"):
                arg = col.default.arg
                if isinstance(arg, str):
                    default_clause = f" DEFAULT '{arg}'"
                elif isinstance(arg, (int, float, bool)):
                    default_clause = f" DEFAULT {arg}"
            
            # Simple alter table
            sql = f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}{default_clause}"
            print("    -> Executing: " + sql)
            try:
                conn.execute(text(sql))
                conn.commit()
            except Exception as e:
                print(f"    -> Error adding column {col_name}: {e}")
                
    conn.close()
    print("\nDatabase schema fix completed!")

if __name__ == "__main__":
    fix_all_tables()
