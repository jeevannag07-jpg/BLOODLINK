"""Transactional donation-to-inventory batch lineage service."""

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import DonationStatus, UserRole
from app.database import acquire_write_lock
from app.models.donor import DonationRecord
from app.models.inventory import (
    BloodInventory,
    InventoryAuditLog,
    InventoryBatchDonation,
)
from app.models.user import User
from app.schemas.lineage import DonationAllocationCreate
from app.services.audit_service import record_audit_log


def allocate_donation_to_inventory(
    db: Session,
    *,
    staff_user: User,
    inventory_id: int,
    data: DonationAllocationCreate,
) -> InventoryBatchDonation:
    """Link a verified donation to an inventory batch of the same hospital.

    Validates hospital ownership, VERIFIED status, blood group & component match,
    uniqueness, and transactional non-over-allocation without modifying donation
    or inventory quantities.
    """
    if data.units_allocated <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="units_allocated must be a positive integer",
        )

    acquire_write_lock(db)
    bind = db.get_bind()
    is_pg = bind is not None and bind.dialect.name != "sqlite"

    inv_q = db.query(BloodInventory).filter(BloodInventory.id == inventory_id)
    if is_pg:
        inv_q = inv_q.with_for_update()
    batch = inv_q.first()

    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory batch not found",
        )
    if batch.hospital_id != staff_user.hospital_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to link donations to another hospital's inventory",
        )
    if batch.is_archived:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot link donations to an archived inventory batch",
        )

    don_q = db.query(DonationRecord).filter(DonationRecord.id == data.donation_id)
    if is_pg:
        don_q = don_q.with_for_update()
    donation = don_q.first()

    if donation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Donation record not found",
        )
    if donation.hospital_id != staff_user.hospital_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to allocate a donation from another hospital",
        )
    if donation.status != DonationStatus.VERIFIED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only VERIFIED donations may be linked to inventory batches",
        )
    if donation.blood_group != batch.blood_group:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Blood group mismatch: donation is {donation.blood_group}, "
                f"batch is {batch.blood_group}"
            ),
        )
    if donation.component != batch.component:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Component mismatch: donation is {donation.component}, "
                f"batch is {batch.component}"
            ),
        )

    existing_link = (
        db.query(InventoryBatchDonation)
        .filter(
            InventoryBatchDonation.inventory_id == batch.id,
            InventoryBatchDonation.donation_id == donation.id,
        )
        .first()
    )
    if existing_link is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This donation is already linked to this inventory batch",
        )

    already_from_donation = int(
        db.query(func.coalesce(func.sum(InventoryBatchDonation.units_allocated), 0))
        .filter(InventoryBatchDonation.donation_id == donation.id)
        .scalar()
        or 0
    )
    if already_from_donation + data.units_allocated > donation.units_donated:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Allocation exceeds donation capacity: {already_from_donation} already "
                f"allocated out of {donation.units_donated} donated unit(s)"
            ),
        )

    already_to_batch = int(
        db.query(func.coalesce(func.sum(InventoryBatchDonation.units_allocated), 0))
        .filter(InventoryBatchDonation.inventory_id == batch.id)
        .scalar()
        or 0
    )
    if already_to_batch + data.units_allocated > batch.units_total:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Allocation exceeds inventory batch total units ({batch.units_total})"
            ),
        )

    link = InventoryBatchDonation(
        inventory_id=batch.id,
        donation_id=donation.id,
        units_allocated=data.units_allocated,
        created_by=staff_user.id,
    )
    db.add(link)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate or conflicting donation allocation",
        )

    db.add(
        InventoryAuditLog(
            inventory_id=batch.id,
            hospital_id=batch.hospital_id,
            actor_id=staff_user.id,
            action="LINK_DONATION",
            delta_total=0,
            delta_reserved=0,
            delta_expired=0,
            units_total_after=batch.units_total,
            units_reserved_after=batch.units_reserved,
            units_expired_after=batch.units_expired,
            reason=(
                f"Linked {data.units_allocated} unit(s) from verified donation #{donation.id}"
            ),
        )
    )
    record_audit_log(
        db,
        actor=staff_user,
        action="DONATION_ALLOCATED_TO_INVENTORY",
        entity_type="inventory_batch_donation",
        entity_id=link.id,
        hospital_id=staff_user.hospital_id,
        details={
            "inventory_id": batch.id,
            "donation_id": donation.id,
            "units_allocated": data.units_allocated,
        },
    )
    db.commit()
    db.refresh(link)
    return link


def list_inventory_donations(
    db: Session,
    *,
    current_user: User,
    inventory_id: int,
) -> list[InventoryBatchDonation]:
    """List lineage allocations for an inventory batch with hospital isolation."""
    batch = db.query(BloodInventory).filter(BloodInventory.id == inventory_id).first()
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory batch not found",
        )
    if current_user.role == UserRole.HOSPITAL_STAFF.value:
        if batch.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view another hospital's batch lineage",
            )
    elif current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )

    return (
        db.query(InventoryBatchDonation)
        .filter(InventoryBatchDonation.inventory_id == inventory_id)
        .order_by(InventoryBatchDonation.created_at.asc(), InventoryBatchDonation.id.asc())
        .all()
    )
