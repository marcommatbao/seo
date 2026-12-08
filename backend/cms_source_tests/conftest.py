"""Private DB harness: bypass database/env initialization, use real ORM models.
Run separately from backend/tests (whose global fixtures access configured DB).
"""
import sys
import types
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
package = types.ModuleType("app.models")
package.__path__ = [str(root / "app/models")]
sys.modules["app.models"] = package
module = types.ModuleType("app.models.database")
module.Base = declarative_base()
module.engine = create_engine("sqlite://")
module.SessionLocal = sessionmaker(bind=module.engine)
module.get_db = lambda: None
sys.modules[module.__name__] = module
