"""System-wide security and compliance audit log SQLAlchemy model."""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func

from app.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)

    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    actor_role = Column(String(30), nullable=True)

    action = Column(String(60), nullable=False, index=True)

    entity_type = Column(String(50), nullable=False, index=True)

    entity_id = Column(Integer, nullable=True)

    hospital_id = Column(Integer, ForeignKey("hospitals.id"), nullable=True, index=True)

    details = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
