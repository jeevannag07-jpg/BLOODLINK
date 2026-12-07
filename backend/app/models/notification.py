"""User notification SQLAlchemy model."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func

from app.database import Base


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    event_type = Column(String(50), nullable=False, index=True)

    title = Column(String(160), nullable=False)

    message = Column(String(500), nullable=False)

    reference_type = Column(String(50), nullable=True)

    reference_id = Column(Integer, nullable=True)

    is_read = Column(Boolean, default=False, nullable=False, index=True)

    read_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
