"""
GenSeo AI — Long-lived API Key model
Keys are hashed (SHA-256) at rest; plaintext is shown only once at creation.
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON, ForeignKey, func
from app.models.database import Base


class ApiKey(Base):
    __tablename__ = "api_keys"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    user_id      = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name         = Column(String(255), nullable=False)
    key_hash     = Column(String(64), unique=True, nullable=False, index=True)  # SHA-256 hex
    key_prefix   = Column(String(20), nullable=False)                            # first chars for display
    scopes       = Column(JSON, default=["read"])                                # ["read"] only for now
    workspace_ids = Column(JSON, nullable=True)                                  # null = inherit from user
    is_active    = Column(Boolean, default=True, nullable=False)
    expires_at   = Column(DateTime, nullable=True)                               # null = never expires
    last_used_at = Column(DateTime, nullable=True)
    created_at   = Column(DateTime, server_default=func.now())

    def __repr__(self) -> str:
        return f"<ApiKey {self.id}: {self.key_prefix}... user={self.user_id}>"
