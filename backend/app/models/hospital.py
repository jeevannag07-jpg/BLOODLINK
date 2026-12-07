"""Hospital and hospital staff invitation SQLAlchemy models."""

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import false, func

from app.core.constants import HospitalVerificationStatus
from app.database import Base


class Hospital(Base):
    __tablename__ = "hospitals"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(200), nullable=False)

    registration_number = Column(
        String(100),
        unique=True,
        nullable=False,
    )

    address = Column(String(300), nullable=False)

    city = Column(String(100), nullable=False, index=True)

    state = Column(String(100), nullable=False)

    pincode = Column(String(10), nullable=False, index=True)

    latitude = Column(Float, nullable=True)

    longitude = Column(Float, nullable=True)

    is_demo = Column(Boolean, default=False, server_default=false(), nullable=False, index=True)

    phone = Column(String(20), nullable=False)

    email = Column(String(255), unique=True, nullable=False)

    verification_status = Column(
        String(20),
        default=HospitalVerificationStatus.PENDING.value,
        nullable=False,
        index=True,
    )

    is_verified = Column(Boolean, default=False, nullable=False, index=True)

    is_active = Column(Boolean, default=True, nullable=False)

    verified_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    verified_at = Column(DateTime(timezone=True), nullable=True)

    rejection_reason = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    staff_members = relationship(
        "User",
        back_populates="hospital",
        foreign_keys="User.hospital_id",
    )
    invitations = relationship(
        "HospitalStaffInvitation",
        back_populates="hospital",
    )


class HospitalStaffInvitation(Base):
    """Single-use, time-limited invitation for onboarding verified hospital staff."""

    __tablename__ = "hospital_staff_invitations"

    id = Column(Integer, primary_key=True, index=True)

    hospital_id = Column(
        Integer,
        ForeignKey("hospitals.id"),
        nullable=False,
        index=True,
    )

    email = Column(String(255), nullable=False, index=True)

    token_hash = Column(String(64), unique=True, nullable=False, index=True)

    invited_by = Column(Integer, ForeignKey("users.id"), nullable=False)

    expires_at = Column(DateTime(timezone=True), nullable=False)

    accepted_at = Column(DateTime(timezone=True), nullable=True)

    accepted_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    is_revoked = Column(Boolean, default=False, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    hospital = relationship("Hospital", back_populates="invitations")
