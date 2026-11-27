"""Additive, idempotent migration. Run from backend: python migrations/002_google_oauth_settings.py.
No seed/reset: absent values retain environment configuration. Rollback: stop using
this feature before dropping this table; keep ciphertext backup and encryption key.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.models.database import engine
from app.models.google_oauth_settings import GoogleOAuthSettings


def run_migration(bind):
    GoogleOAuthSettings.__table__.create(bind, checkfirst=True)


if __name__ == "__main__":
    run_migration(engine)
