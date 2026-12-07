"""Blood request, atomic stock reservation, and status history models."""

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.constants import RequestStatus, ReservationStatus, UrgencyLevel
from app.database import Base


class BloodRequest(Base):
    __tablename__ = "blood_requests"

    __table_args__ = (
        CheckConstraint(
            "units_requested > 0",
            name="check_requested_units_positive",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    patient_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    hospital_id = Column(
        Integer,
        ForeignKey("hospitals.id"),
        nullable=False,
        index=True,
    )

    blood_group = Column(String(3), nullable=False)

    component = Column(String(30), nullable=False)

    units_requested = Column(Integer, nullable=False)

    urgency = Column(
        String(20),
        nullable=False,
        default=UrgencyLevel.NORMAL.value,
    )

    status = Column(
        String(30),
        nullable=False,
        default=RequestStatus.PENDING.value,
        index=True,
    )

    patient_location = Column(String(200), nullable=False)

    required_by = Column(DateTime(timezone=True), nullable=False)

    additional_notes = Column(Text, nullable=True)

    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    review_notes = Column(Text, nullable=True)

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

    patient = relationship("User", foreign_keys=[patient_id])
    hospital = relationship("Hospital", foreign_keys=[hospital_id])
    reservations = relationship(
        "BloodRequestReservation",
        back_populates="request",
    )
    status_history = relationship(
        "BloodRequestStatusHistory",
        back_populates="request",
        order_by="BloodRequestStatusHistory.created_at.asc()",
    )


class BloodRequestReservation(Base):
    """Links a confirmed BloodRequest to exact reserved BloodInventory batches."""

    __tablename__ = "blood_request_reservations"

    __table_args__ = (
        CheckConstraint(
            "units_reserved > 0",
            name="check_allocation_units_positive",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    request_id = Column(
        Integer,
        ForeignKey("blood_requests.id"),
        nullable=False,
        index=True,
    )

    inventory_id = Column(
        Integer,
        ForeignKey("blood_inventory.id"),
        nullable=False,
        index=True,
    )

    units_reserved = Column(Integer, nullable=False)

    status = Column(
        String(20),
        nullable=False,
        default=ReservationStatus.ACTIVE.value,
        index=True,
    )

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

    request = relationship("BloodRequest", back_populates="reservations")
    inventory = relationship("BloodInventory")


class BloodRequestStatusHistory(Base):
    """Audit trail of all blood request status transitions."""

    __tablename__ = "blood_request_status_history"

    id = Column(Integer, primary_key=True, index=True)

    request_id = Column(
        Integer,
        ForeignKey("blood_requests.id"),
        nullable=False,
        index=True,
    )

    from_status = Column(String(30), nullable=True)

    to_status = Column(String(30), nullable=False)

    changed_by = Column(Integer, ForeignKey("users.id"), nullable=False)

    reason = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    request = relationship("BloodRequest", back_populates="status_history")
