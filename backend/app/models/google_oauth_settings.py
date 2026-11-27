"""Platform singleton; ciphertext is never serialized by API routes."""
from sqlalchemy import CheckConstraint, Column, Integer, String, Text
from app.models.database import Base


class GoogleOAuthSettings(Base):
    __tablename__ = "google_oauth_settings"
    __table_args__ = (CheckConstraint("id = 1", name="google_oauth_settings_singleton"),)
    id = Column(Integer, primary_key=True, default=1)
    client_id = Column(String(1024), nullable=True)
    client_secret_encrypted = Column(Text, nullable=True)
    auth_mode = Column(String(16), nullable=True)
