"""Hermetic suite: no default database, application settings, env or app.main.

Run alone with --confcutdir=tests/publication_permission. Explicit stand-ins are
installed BEFORE importing ORM/publishers; production implementations under test
are otherwise unchanged. SQLite files are created only in pytest tmp_path.
"""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from sqlalchemy.orm import declarative_base

models = types.ModuleType("app.models")
models.__path__ = [str(Path(__file__).resolve().parents[2] / "app/models")]
sys.modules[models.__name__] = models

database = types.ModuleType("app.models.database")
database.Base = declarative_base()
sys.modules[database.__name__] = database
config = types.ModuleType("app.config")
def forbidden_settings():
    raise AssertionError("Settings access forbidden in isolated tests")
config.get_settings = forbidden_settings
sys.modules[config.__name__] = config
# Task/scheduler imports remain isolated; no real Celery settings import.
celery = types.ModuleType("app.celery_app")
celery.celery_app = None
sys.modules[celery.__name__] = celery
scheduler_guard = types.ModuleType("app.services.scheduler_guard")
scheduler_guard.should_run_schedulers = lambda: False
sys.modules[scheduler_guard.__name__] = scheduler_guard
