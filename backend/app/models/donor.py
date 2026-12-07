"""Donor profile and verified donation history SQLAlchemy models."""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.constants import BloodComponent, DonationStatus
from app.database import Base


class DonorProfile(Base):
    __tablename__ = "donor_profiles"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
        index=True,
    )

    blood_group = Column(String(3), nullable=False, index=True)

    city = Column(String(100), nullable=False, index=True)

    state = Column(String(100), nullable=False)

    pincode = Column(String(10), nullable=False, index=True)

    address = Column(String(300), nullable=True)

    is_available = Column(Boolean, default=False, nullable=False, index=True)

    last_donation_date = Column(Date, nullable=True)

    medically_eligible = Column(Boolean, default=False, nullable=False)

    eligibility_verified_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    eligibility_verified_at = Column(DateTime(timezone=True), nullable=True)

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

    user = relationship(
        "User",
        back_populates="donor_profile",
        foreign_keys=[user_id],
    )
    donations = relationship(
        "DonationRecord",
        back_populates="donor",
        order_by="DonationRecord.donation_date.desc()",
    )


class DonationRecord(Base):
    __tablename__ = "donation_records"

    __table_args__ = (
        CheckConstraint("units_donated > 0", name="check_units_donated_positive"),
    )

    id = Column(Integer, primary_key=True, index=True)

    donor_id = Column(
        Integer,
        ForeignKey("donor_profiles.id"),
        nullable=False,
        index=True,
    )

    hospital_id = Column(
        Integer,
        ForeignKey("hospitals.id"),
        nullable=False,
        index=True,
    )

    donation_date = Column(DateTime(timezone=True), nullable=False)

    blood_group = Column(String(3), nullable=False)

    component = Column(
        String(30),
        nullable=False,
        default=BloodComponent.WHOLE_BLOOD.value,
    )

    units_donated = Column(Integer, nullable=False, default=1)

    status = Column(
        String(30),
        nullable=False,
        default=DonationStatus.PENDING_VERIFICATION.value,
        index=True,
    )

    verified_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    verified_at = Column(DateTime(timezone=True), nullable=True)

    notes = Column(Text, nullable=True)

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

    donor = relationship("DonorProfile", back_populates="donations")
    hospital = relationship("Hospital")
