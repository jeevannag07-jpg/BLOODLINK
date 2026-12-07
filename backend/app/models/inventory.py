"""Blood inventory and inventory audit trail SQLAlchemy models."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import false, func

from app.core.constants import BloodComponent
from app.database import Base


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. from SQLite) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class BloodInventory(Base):
    __tablename__ = "blood_inventory"

    __table_args__ = (
        CheckConstraint(
            "units_total >= 0",
            name="check_units_total_non_negative",
        ),
        CheckConstraint(
            "units_reserved >= 0",
            name="check_reserved_units_non_negative",
        ),
        CheckConstraint(
            "units_expired >= 0",
            name="check_expired_units_non_negative",
        ),
        CheckConstraint(
            "units_reserved + units_expired <= units_total",
            name="check_reserved_plus_expired_lte_total",
        ),
        Index(
            "ix_inventory_lookup",
            "hospital_id",
            "blood_group",
            "component",
            "expires_at",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    hospital_id = Column(
        Integer,
        ForeignKey("hospitals.id"),
        nullable=False,
        index=True,
    )

    blood_group = Column(String(3), nullable=False, index=True)

    component = Column(
        String(30),
        nullable=False,
        default=BloodComponent.WHOLE_BLOOD.value,
        index=True,
    )

    units_total = Column(Integer, nullable=False)

    units_reserved = Column(Integer, default=0, nullable=False)

    units_expired = Column(Integer, default=0, nullable=False)

    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)

    is_archived = Column(Boolean, default=False, nullable=False, index=True)

    archived_at = Column(DateTime(timezone=True), nullable=True)

    archived_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)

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

    hospital = relationship("Hospital")
    audit_logs = relationship(
        "InventoryAuditLog",
        back_populates="inventory",
        order_by="InventoryAuditLog.created_at.desc()",
    )

    def is_batch_expired(self, now: Optional[datetime] = None) -> bool:
        """Return True if the batch's expiry timestamp has passed."""
        current = ensure_utc(now or datetime.now(timezone.utc))
        return ensure_utc(self.expires_at) <= current

    def compute_available_units(self, now: Optional[datetime] = None) -> int:
        """Calculate usable, non-expired, unreserved units without double-counting."""
        if self.is_archived or self.is_batch_expired(now):
            return 0
        return max(0, self.units_total - self.units_reserved - self.units_expired)

    def compute_effective_expired_units(self, now: Optional[datetime] = None) -> int:
        """Return expired units without double-counting manual and timestamp expiry."""
        if self.is_batch_expired(now):
            return max(self.units_expired, self.units_total - self.units_reserved)
        return self.units_expired


class InventoryAuditLog(Base):
    """Immutable audit log recording every inventory state mutation."""

    __tablename__ = "inventory_audit_logs"

    __table_args__ = (
        Index(
            "uq_inventory_audit_expire",
            "inventory_id",
            unique=True,
            sqlite_where=text("action = 'EXPIRE'"),
            postgresql_where=text("action = 'EXPIRE'"),
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    inventory_id = Column(
        Integer,
        ForeignKey("blood_inventory.id"),
        nullable=False,
        index=True,
    )

    hospital_id = Column(
        Integer,
        ForeignKey("hospitals.id"),
        nullable=False,
        index=True,
    )

    actor_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True,
        index=True,
    )

    action = Column(String(30), nullable=False, index=True)

    delta_total = Column(Integer, default=0, nullable=False)
    delta_reserved = Column(Integer, default=0, nullable=False)
    delta_expired = Column(Integer, default=0, nullable=False)

    units_total_after = Column(Integer, nullable=False)
    units_reserved_after = Column(Integer, nullable=False)
    units_expired_after = Column(Integer, nullable=False)

    reason = Column(String(300), nullable=True)

    reference_request_id = Column(
        Integer,
        ForeignKey("blood_requests.id"),
        nullable=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    inventory = relationship("BloodInventory", back_populates="audit_logs")


class InventoryDailySnapshot(Base):
    """Append-only daily inventory and outflow snapshot per hospital, group, and component."""

    __tablename__ = "inventory_daily_snapshots"

    __table_args__ = (
        UniqueConstraint(
            "hospital_id",
            "blood_group",
            "component",
            "snapshot_date",
            name="uq_snapshot_hospital_group_comp_date",
        ),
        CheckConstraint("available_units >= 0", name="check_snapshot_available_non_neg"),
        CheckConstraint("reserved_units >= 0", name="check_snapshot_reserved_non_neg"),
        CheckConstraint("expiring_72h_units >= 0", name="check_snapshot_expiring_non_neg"),
        CheckConstraint("fulfilled_units_day >= 0", name="check_snapshot_fulfilled_non_neg"),
        CheckConstraint("expired_units_day >= 0", name="check_snapshot_expired_non_neg"),
        Index(
            "ix_snapshot_date_group_comp",
            "snapshot_date",
            "blood_group",
            "component",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    snapshot_date = Column(Date, nullable=False, index=True)

    captured_at = Column(DateTime(timezone=True), nullable=False)

    hospital_id = Column(
        Integer,
        ForeignKey("hospitals.id"),
        nullable=False,
        index=True,
    )

    blood_group = Column(String(3), nullable=False, index=True)

    component = Column(String(30), nullable=False, index=True)

    available_units = Column(Integer, nullable=False, default=0)

    reserved_units = Column(Integer, nullable=False, default=0)

    expiring_72h_units = Column(Integer, nullable=False, default=0)

    fulfilled_units_day = Column(Integer, nullable=False, default=0)

    expired_units_day = Column(Integer, nullable=False, default=0)

    is_demo = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
        index=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    hospital = relationship("Hospital")


class InventoryBatchDonation(Base):
    """Relational lineage linking verified donations to inventory batches.

    Represents the quantity contributed by a verified donation to a batch
    (batch-level lineage, not the batch's remaining stock).
    """

    __tablename__ = "inventory_batch_donations"

    __table_args__ = (
        UniqueConstraint(
            "inventory_id",
            "donation_id",
            name="uq_inventory_batch_donation",
        ),
        CheckConstraint(
            "units_allocated > 0",
            name="check_units_allocated_positive",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    inventory_id = Column(
        Integer,
        ForeignKey("blood_inventory.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    donation_id = Column(
        Integer,
        ForeignKey("donation_records.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    units_allocated = Column(Integer, nullable=False)

    created_by = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    inventory = relationship("BloodInventory")
    donation = relationship("DonationRecord")
