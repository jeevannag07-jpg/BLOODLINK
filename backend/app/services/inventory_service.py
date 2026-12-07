"""Blood inventory management and audit trail services."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import UserRole
from app.database import acquire_write_lock
from app.models.inventory import BloodInventory, InventoryAuditLog, ensure_utc
from app.models.user import User
from app.schemas.inventory import (
    InventoryCreate,
    InventoryResponse,
    InventoryUpdate,
)
from app.services.audit_service import record_audit_log


def to_inventory_response(
    item: BloodInventory,
    now: Optional[datetime] = None,
) -> InventoryResponse:
    """Convert ORM BloodInventory to response schema with dynamic expiry calculation."""
    current = ensure_utc(now or datetime.now(timezone.utc))
    expired_flag = item.is_batch_expired(current)
    available = item.compute_available_units(current)
    return InventoryResponse(
        id=item.id,
        hospital_id=item.hospital_id,
        blood_group=item.blood_group,
        component=item.component,
        units_total=item.units_total,
        units_reserved=item.units_reserved,
        units_expired=item.units_expired,
        available_units=available,
        is_expired=expired_flag,
        is_archived=item.is_archived,
        expires_at=ensure_utc(item.expires_at),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _record_inventory_audit(
    db: Session,
    *,
    item: BloodInventory,
    actor_id: int,
    action: str,
    delta_total: int = 0,
    delta_reserved: int = 0,
    delta_expired: int = 0,
    reason: Optional[str] = None,
    reference_request_id: Optional[int] = None,
) -> InventoryAuditLog:
    log = InventoryAuditLog(
        inventory_id=item.id,
        hospital_id=item.hospital_id,
        actor_id=actor_id,
        action=action,
        delta_total=delta_total,
        delta_reserved=delta_reserved,
        delta_expired=delta_expired,
        units_total_after=item.units_total,
        units_reserved_after=item.units_reserved,
        units_expired_after=item.units_expired,
        reason=reason,
        reference_request_id=reference_request_id,
    )
    db.add(log)
    return log


def record_expired_batches(
    db: Session,
    *,
    hospital_id: Optional[int] = None,
    now: Optional[datetime] = None,
    actor_id: Optional[int] = None,
    commit: bool = True,
    use_savepoint: bool = True,
) -> list[InventoryAuditLog]:
    """Idempotently record EXPIRE audit events for non-archived batches past expires_at.

    Updates `units_expired` to `units_total - units_reserved` (preserving reservations
    and never double-counting expired units) and relies on both `newly_expired > 0`
    and the `uq_inventory_audit_expire` partial unique index to prevent duplicates.
    """
    current = ensure_utc(now or datetime.now(timezone.utc))
    query = db.query(BloodInventory).filter(
        BloodInventory.is_archived.is_(False),
        BloodInventory.expires_at <= current,
    )
    if hospital_id is not None:
        query = query.filter(BloodInventory.hospital_id == hospital_id)

    candidates = query.order_by(BloodInventory.id.asc()).all()
    if not candidates:
        return []

    candidate_ids = [b.id for b in candidates]
    existing_expire_ids = {
        row[0]
        for row in db.query(InventoryAuditLog.inventory_id)
        .filter(
            InventoryAuditLog.inventory_id.in_(candidate_ids),
            InventoryAuditLog.action == "EXPIRE",
        )
        .all()
    }

    recorded: list[InventoryAuditLog] = []
    for batch in candidates:
        if batch.id in existing_expire_ids:
            continue
        target_expired = max(batch.units_expired, batch.units_total - batch.units_reserved)
        newly_expired = target_expired - batch.units_expired
        if newly_expired <= 0:
            continue

        try:
            if use_savepoint:
                with db.begin_nested():
                    batch.units_expired = target_expired
                    if actor_id is not None:
                        batch.updated_by = actor_id
                    log = InventoryAuditLog(
                        inventory_id=batch.id,
                        hospital_id=batch.hospital_id,
                        actor_id=actor_id,
                        action="EXPIRE",
                        delta_total=0,
                        delta_reserved=0,
                        delta_expired=newly_expired,
                        units_total_after=batch.units_total,
                        units_reserved_after=batch.units_reserved,
                        units_expired_after=batch.units_expired,
                        reason=(
                            f"Batch expired at {ensure_utc(batch.expires_at).isoformat()} "
                            f"({newly_expired} unit(s) transitioned to expired)."
                        ),
                    )
                    db.add(log)
                    db.flush()
            else:
                batch.units_expired = target_expired
                if actor_id is not None:
                    batch.updated_by = actor_id
                log = InventoryAuditLog(
                    inventory_id=batch.id,
                    hospital_id=batch.hospital_id,
                    actor_id=actor_id,
                    action="EXPIRE",
                    delta_total=0,
                    delta_reserved=0,
                    delta_expired=newly_expired,
                    units_total_after=batch.units_total,
                    units_reserved_after=batch.units_reserved,
                    units_expired_after=batch.units_expired,
                    reason=(
                        f"Batch expired at {ensure_utc(batch.expires_at).isoformat()} "
                        f"({newly_expired} unit(s) transitioned to expired)."
                    ),
                )
                db.add(log)
                db.flush()
            recorded.append(log)
            existing_expire_ids.add(batch.id)
        except IntegrityError:
            if not use_savepoint:
                raise
            # Another concurrent worker already recorded the EXPIRE event for this batch.
            continue

    if commit and recorded:
        db.commit()

    return recorded


def create_inventory(
    db: Session,
    *,
    staff_user: User,
    data: InventoryCreate,
) -> InventoryResponse:
    """Create a new blood inventory batch for the verified staff's hospital."""
    now = datetime.now(timezone.utc)
    expires_at_utc = ensure_utc(data.expires_at)
    if expires_at_utc <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot add already-expired blood inventory",
        )

    item = BloodInventory(
        hospital_id=staff_user.hospital_id,
        blood_group=data.blood_group.value,
        component=data.component.value,
        units_total=data.units_total,
        units_reserved=0,
        units_expired=data.units_expired,
        expires_at=expires_at_utc,
        is_archived=False,
        created_by=staff_user.id,
        updated_by=staff_user.id,
    )
    db.add(item)
    db.flush()

    _record_inventory_audit(
        db,
        item=item,
        actor_id=staff_user.id,
        action="CREATE",
        delta_total=item.units_total,
        delta_expired=item.units_expired,
        reason=data.reason,
    )
    record_audit_log(
        db,
        actor=staff_user,
        action="INVENTORY_CREATED",
        entity_type="blood_inventory",
        entity_id=item.id,
        hospital_id=staff_user.hospital_id,
        details={
            "blood_group": item.blood_group,
            "component": item.component,
            "units_total": item.units_total,
        },
    )
    db.commit()
    db.refresh(item)
    return to_inventory_response(item)


def list_inventory(
    db: Session,
    *,
    current_user: User,
    hospital_id: Optional[int] = None,
    blood_group: Optional[str] = None,
    component: Optional[str] = None,
    include_expired: bool = False,
    include_archived: bool = False,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[InventoryResponse], int]:
    """List blood inventory strictly scoped by hospital ownership."""
    query = db.query(BloodInventory)

    if current_user.role == UserRole.HOSPITAL_STAFF.value:
        if hospital_id is not None and hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view another hospital's inventory",
            )
        query = query.filter(BloodInventory.hospital_id == current_user.hospital_id)
    elif current_user.role == UserRole.ADMIN.value:
        if hospital_id is not None:
            query = query.filter(BloodInventory.hospital_id == hospital_id)
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Use /search/blood for public blood availability search",
        )

    if not include_archived:
        query = query.filter(BloodInventory.is_archived.is_(False))
    if blood_group:
        query = query.filter(BloodInventory.blood_group == blood_group)
    if component:
        query = query.filter(BloodInventory.component == component)

    now = datetime.now(timezone.utc)
    target_hosp = (
        current_user.hospital_id
        if current_user.role == UserRole.HOSPITAL_STAFF.value
        else hospital_id
    )
    record_expired_batches(
        db,
        hospital_id=target_hosp,
        now=now,
        actor_id=current_user.id,
        commit=True,
    )

    if not include_expired:
        query = query.filter(BloodInventory.expires_at > now)

    all_rows = query.order_by(
        BloodInventory.expires_at.asc(), BloodInventory.id.asc()
    ).all()

    if not include_expired:
        filtered = [
            row for row in all_rows
            if (row.units_total - row.units_expired) > 0
        ]
    else:
        filtered = all_rows

    total = len(filtered)
    sliced = filtered[skip : skip + limit]
    return [to_inventory_response(row, now) for row in sliced], total


def get_inventory_item(
    db: Session,
    *,
    current_user: User,
    inventory_id: int,
) -> InventoryResponse:
    """Get a single inventory batch enforcing hospital isolation."""
    item = db.query(BloodInventory).filter(BloodInventory.id == inventory_id).first()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory item not found",
        )

    if current_user.role == UserRole.HOSPITAL_STAFF.value:
        if item.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another hospital's inventory",
            )
    elif current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )

    return to_inventory_response(item)


def update_inventory(
    db: Session,
    *,
    staff_user: User,
    inventory_id: int,
    data: InventoryUpdate,
) -> InventoryResponse:
    """Update an inventory batch atomically while enforcing stock invariants."""
    actor_id = staff_user.id
    actor_hospital_id = staff_user.hospital_id
    actor_role = staff_user.role

    acquire_write_lock(db)

    query = db.query(BloodInventory).filter(BloodInventory.id == inventory_id)
    bind = db.get_bind()
    if bind is not None and bind.dialect.name != "sqlite":
        query = query.with_for_update()

    item = query.first()
    if item is None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory item not found",
        )
    if item.hospital_id != actor_hospital_id:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify another hospital's inventory",
        )
    if item.is_archived:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Archived inventory records cannot be modified",
        )

    old_total = item.units_total
    old_expired = item.units_expired

    new_total = data.units_total if data.units_total is not None else item.units_total
    new_expired = (
        data.units_expired if data.units_expired is not None else item.units_expired
    )

    if new_total < 0 or new_expired < 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stock units cannot be negative",
        )
    if new_expired > new_total:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expired units cannot exceed total units",
        )
    if item.units_reserved + new_expired > new_total:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Reserved plus expired units cannot exceed total units",
        )

    if data.blood_group is not None:
        if item.units_reserved > 0 and data.blood_group.value != item.blood_group:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot change blood group while units are reserved",
            )
        item.blood_group = data.blood_group.value

    if data.component is not None:
        if item.units_reserved > 0 and data.component.value != item.component:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot change component while units are reserved",
            )
        item.component = data.component.value

    if data.expires_at is not None:
        new_expiry = ensure_utc(data.expires_at)
        if item.units_reserved > 0 and new_expiry <= datetime.now(timezone.utc):
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot expire an inventory batch while units are reserved",
            )
        item.expires_at = new_expiry

    item.units_total = new_total
    item.units_expired = new_expired
    item.updated_by = actor_id

    _record_inventory_audit(
        db,
        item=item,
        actor_id=actor_id,
        action="UPDATE",
        delta_total=new_total - old_total,
        delta_expired=new_expired - old_expired,
        reason=data.reason or "Manual inventory update",
    )

    actor_ref = db.query(User).filter(User.id == actor_id).first()
    record_audit_log(
        db,
        actor=actor_ref,
        action="INVENTORY_UPDATED",
        entity_type="blood_inventory",
        entity_id=item.id,
        hospital_id=actor_hospital_id,
        details={
            "actor_role": actor_role,
            "units_total": item.units_total,
            "units_reserved": item.units_reserved,
            "units_expired": item.units_expired,
        },
    )
    db.commit()
    db.refresh(item)
    return to_inventory_response(item)


def archive_inventory(
    db: Session,
    *,
    staff_user: User,
    inventory_id: int,
) -> InventoryResponse:
    """Soft-archive an inventory batch so stock history is never silently deleted."""
    actor_id = staff_user.id
    actor_hospital_id = staff_user.hospital_id

    acquire_write_lock(db)

    item = (
        db.query(BloodInventory).filter(BloodInventory.id == inventory_id).first()
    )
    if item is None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory item not found",
        )
    if item.hospital_id != actor_hospital_id:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to archive another hospital's inventory",
        )
    if item.is_archived:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inventory item is already archived",
        )
    if item.units_reserved > 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot archive inventory with active reservations",
        )

    item.is_archived = True
    item.archived_at = datetime.now(timezone.utc)
    item.archived_by = actor_id
    item.updated_by = actor_id

    _record_inventory_audit(
        db,
        item=item,
        actor_id=actor_id,
        action="ARCHIVE",
        reason="Batch archived by hospital staff (history preserved)",
    )
    actor_ref = db.query(User).filter(User.id == actor_id).first()
    record_audit_log(
        db,
        actor=actor_ref,
        action="INVENTORY_ARCHIVED",
        entity_type="blood_inventory",
        entity_id=item.id,
        hospital_id=actor_hospital_id,
    )
    db.commit()
    db.refresh(item)
    return to_inventory_response(item)


def list_inventory_audit_logs(
    db: Session,
    *,
    staff_user: User,
    inventory_id: int,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[InventoryAuditLog], int]:
    """Return audit trail for an inventory batch belonging to staff's hospital."""
    item = db.query(BloodInventory).filter(BloodInventory.id == inventory_id).first()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory item not found",
        )
    if item.hospital_id != staff_user.hospital_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view audit logs for another hospital",
        )

    query = db.query(InventoryAuditLog).filter(
        InventoryAuditLog.inventory_id == inventory_id
    )
    total = query.count()
    items = (
        query.order_by(InventoryAuditLog.created_at.desc(), InventoryAuditLog.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total
