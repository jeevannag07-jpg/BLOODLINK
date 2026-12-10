"""Patient blood request workflow and atomic stock reservation service."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.constants import (
    ALLOWED_REQUEST_TRANSITIONS,
    HospitalVerificationStatus,
    NotificationEventType,
    RequestStatus,
    ReservationStatus,
    UserRole,
)
from app.database import acquire_write_lock
from app.models.blood_request import (
    BloodRequest,
    BloodRequestReservation,
    BloodRequestStatusHistory,
)
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory, InventoryAuditLog, ensure_utc
from app.models.user import User
from app.schemas.blood_request import BloodRequestCreate, BloodRequestStatusUpdate
from app.services.audit_service import record_audit_log
from app.services.notification_service import (
    create_notification,
    notify_hospital_staff,
)


def create_blood_request(
    db: Session,
    *,
    patient_user: User,
    data: BloodRequestCreate,
) -> BloodRequest:
    """Create a PENDING blood request without reserving hospital inventory."""
    hospital = db.query(Hospital).filter(Hospital.id == data.hospital_id).first()
    if (
        hospital is None
        or not hospital.is_active
        or not hospital.is_verified
        or hospital.verification_status != HospitalVerificationStatus.VERIFIED.value
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target hospital is not active and verified",
        )

    required_by_utc = ensure_utc(data.required_by)
    if required_by_utc <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="required_by timestamp must be in the future",
        )

    duplicate_active = (
        db.query(BloodRequest)
        .filter(
            BloodRequest.patient_id == patient_user.id,
            BloodRequest.hospital_id == hospital.id,
            BloodRequest.blood_group == data.blood_group.value,
            BloodRequest.component == data.component.value,
            BloodRequest.units_requested == data.units_requested,
            BloodRequest.urgency == data.urgency.value,
            BloodRequest.status.in_(
                (
                    RequestStatus.PENDING.value,
                    RequestStatus.UNDER_REVIEW.value,
                    RequestStatus.CONFIRMED.value,
                )
            ),
        )
        .first()
    )
    if duplicate_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An identical active blood request already exists for this hospital",
        )

    req = BloodRequest(
        patient_id=patient_user.id,
        hospital_id=hospital.id,
        blood_group=data.blood_group.value,
        component=data.component.value,
        units_requested=data.units_requested,
        urgency=data.urgency.value,
        status=RequestStatus.PENDING.value,
        patient_location=data.patient_location,
        required_by=required_by_utc,
        additional_notes=data.additional_notes,
    )
    db.add(req)
    db.flush()

    history = BloodRequestStatusHistory(
        request_id=req.id,
        from_status=None,
        to_status=RequestStatus.PENDING.value,
        changed_by=patient_user.id,
        reason="Request submitted by patient",
    )
    db.add(history)

    notify_hospital_staff(
        db,
        hospital_id=hospital.id,
        event_type=NotificationEventType.NEW_BLOOD_REQUEST,
        title=f"New {req.urgency} blood request #{req.id}",
        message=(
            f"A new request for {req.units_requested} unit(s) of "
            f"{req.blood_group} ({req.component}) requires hospital review."
        ),
        reference_type="blood_request",
        reference_id=req.id,
    )
    record_audit_log(
        db,
        actor=patient_user,
        action="BLOOD_REQUEST_CREATED",
        entity_type="blood_request",
        entity_id=req.id,
        hospital_id=hospital.id,
        details={
            "blood_group": req.blood_group,
            "component": req.component,
            "units_requested": req.units_requested,
        },
    )
    db.commit()
    db.refresh(req)
    return req


def list_my_requests(
    db: Session,
    *,
    patient_user: User,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[BloodRequest], int]:
    """List requests submitted by the authenticated patient."""
    query = db.query(BloodRequest).filter(BloodRequest.patient_id == patient_user.id)
    total = query.count()
    items = (
        query.order_by(BloodRequest.created_at.desc(), BloodRequest.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total


def list_hospital_requests(
    db: Session,
    *,
    staff_user: User,
    status_filter: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[BloodRequest], int]:
    """List blood requests assigned strictly to the staff user's hospital."""
    query = db.query(BloodRequest).filter(
        BloodRequest.hospital_id == staff_user.hospital_id
    )
    if status_filter:
        query = query.filter(BloodRequest.status == status_filter)

    total = query.count()
    items = (
        query.order_by(BloodRequest.created_at.desc(), BloodRequest.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total


def get_blood_request_detail(
    db: Session,
    *,
    current_user: User,
    request_id: int,
) -> BloodRequest:
    """Fetch request details enforcing patient, hospital, and donor privacy boundaries."""
    req = (
        db.query(BloodRequest)
        .options(
            joinedload(BloodRequest.status_history),
            joinedload(BloodRequest.reservations),
        )
        .filter(BloodRequest.id == request_id)
        .first()
    )
    if req is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Blood request not found",
        )

    if current_user.role == UserRole.PATIENT.value:
        if req.patient_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view another patient's request",
            )
        return req

    if current_user.role == UserRole.HOSPITAL_STAFF.value:
        if req.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view requests for another hospital",
            )
        hospital = (
            db.query(Hospital)
            .filter(Hospital.id == current_user.hospital_id)
            .first()
        )
        if hospital is None or not hospital.is_verified or not hospital.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Hospital is not active and verified",
            )
        return req

    if current_user.role == UserRole.ADMIN.value:
        return req

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Donors cannot access patient blood request details",
    )


def _reserve_inventory_for_request(
    db: Session,
    *,
    req: BloodRequest,
    actor_id: int,
    now: datetime,
) -> None:
    """Atomically reserve FEFO non-expired inventory units for a request."""
    existing_active = (
        db.query(BloodRequestReservation)
        .filter(
            BloodRequestReservation.request_id == req.id,
            BloodRequestReservation.status == ReservationStatus.ACTIVE.value,
        )
        .first()
    )
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inventory is already reserved for this request",
        )

    inv_query = (
        db.query(BloodInventory)
        .filter(
            BloodInventory.hospital_id == req.hospital_id,
            BloodInventory.blood_group == req.blood_group,
            BloodInventory.component == req.component,
            BloodInventory.is_archived.is_(False),
            BloodInventory.expires_at > now,
        )
        .order_by(BloodInventory.expires_at.asc(), BloodInventory.id.asc())
    )
    bind = db.get_bind()
    if bind is not None and bind.dialect.name != "sqlite":
        inv_query = inv_query.with_for_update()

    batches = inv_query.all()

    total_available = sum(batch.compute_available_units(now) for batch in batches)
    if total_available < req.units_requested:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Insufficient available non-expired stock: requested "
                f"{req.units_requested}, available {total_available}"
            ),
        )

    remaining = req.units_requested
    for batch in batches:
        if remaining <= 0:
            break
        avail = batch.compute_available_units(now)
        if avail <= 0:
            continue
        take = min(avail, remaining)
        batch.units_reserved += take
        batch.updated_by = actor_id

        allocation = BloodRequestReservation(
            request_id=req.id,
            inventory_id=batch.id,
            units_reserved=take,
            status=ReservationStatus.ACTIVE.value,
        )
        db.add(allocation)
        db.add(
            InventoryAuditLog(
                inventory_id=batch.id,
                hospital_id=batch.hospital_id,
                actor_id=actor_id,
                action="RESERVE",
                delta_reserved=take,
                units_total_after=batch.units_total,
                units_reserved_after=batch.units_reserved,
                units_expired_after=batch.units_expired,
                reason=f"Reserved for blood request #{req.id}",
                reference_request_id=req.id,
            )
        )
        remaining -= take


def _fulfil_reservations_for_request(
    db: Session,
    *,
    req: BloodRequest,
    actor_id: int,
) -> None:
    """Consume active reservations and deduct units_total on fulfilment."""
    allocations = (
        db.query(BloodRequestReservation)
        .filter(
            BloodRequestReservation.request_id == req.id,
            BloodRequestReservation.status == ReservationStatus.ACTIVE.value,
        )
        .all()
    )
    if not allocations:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No active stock reservations found to fulfil this request",
        )

    for alloc in allocations:
        inv_query = db.query(BloodInventory).filter(
            BloodInventory.id == alloc.inventory_id
        )
        bind = db.get_bind()
        if bind is not None and bind.dialect.name != "sqlite":
            inv_query = inv_query.with_for_update()
        batch = inv_query.first()
        if batch is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Reserved inventory batch no longer exists",
            )
        if batch.units_reserved < alloc.units_reserved or batch.units_total < alloc.units_reserved:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Inventory state inconsistent with active reservation",
            )

        batch.units_reserved -= alloc.units_reserved
        batch.units_total -= alloc.units_reserved
        batch.updated_by = actor_id
        alloc.status = ReservationStatus.FULFILLED.value

        db.add(
            InventoryAuditLog(
                inventory_id=batch.id,
                hospital_id=batch.hospital_id,
                actor_id=actor_id,
                action="FULFIL",
                delta_total=-alloc.units_reserved,
                delta_reserved=-alloc.units_reserved,
                units_total_after=batch.units_total,
                units_reserved_after=batch.units_reserved,
                units_expired_after=batch.units_expired,
                reason=f"Fulfilled blood request #{req.id}",
                reference_request_id=req.id,
            )
        )


def _release_reservations_for_request(
    db: Session,
    *,
    req: BloodRequest,
    actor_id: int,
    reason_label: str,
) -> None:
    """Release all active reservations back to usable inventory."""
    allocations = (
        db.query(BloodRequestReservation)
        .filter(
            BloodRequestReservation.request_id == req.id,
            BloodRequestReservation.status == ReservationStatus.ACTIVE.value,
        )
        .all()
    )
    for alloc in allocations:
        inv_query = db.query(BloodInventory).filter(
            BloodInventory.id == alloc.inventory_id
        )
        bind = db.get_bind()
        if bind is not None and bind.dialect.name != "sqlite":
            inv_query = inv_query.with_for_update()
        batch = inv_query.first()
        if batch is not None:
            release_qty = min(batch.units_reserved, alloc.units_reserved)
            batch.units_reserved -= release_qty
            batch.updated_by = actor_id
            db.add(
                InventoryAuditLog(
                    inventory_id=batch.id,
                    hospital_id=batch.hospital_id,
                    actor_id=actor_id,
                    action="RELEASE",
                    delta_reserved=-release_qty,
                    units_total_after=batch.units_total,
                    units_reserved_after=batch.units_reserved,
                    units_expired_after=batch.units_expired,
                    reason=f"{reason_label} for blood request #{req.id}",
                    reference_request_id=req.id,
                )
            )
        alloc.status = ReservationStatus.RELEASED.value


def update_blood_request_status(
    db: Session,
    *,
    current_user: User,
    request_id: int,
    data: BloodRequestStatusUpdate,
) -> BloodRequest:
    """Transition blood request status with RBAC and atomic inventory locking."""
    actor_id = current_user.id
    actor_role = current_user.role
    actor_hospital_id = current_user.hospital_id
    target_status = data.status

    if actor_role not in {UserRole.PATIENT.value, UserRole.HOSPITAL_STAFF.value}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update blood request status",
        )

    if actor_role == UserRole.PATIENT.value and target_status != RequestStatus.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patients can only cancel their own requests",
        )

    if actor_role == UserRole.HOSPITAL_STAFF.value:
        if actor_hospital_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff account is not assigned to a hospital",
            )
        hospital = (
            db.query(Hospital).filter(Hospital.id == actor_hospital_id).first()
        )
        if (
            hospital is None
            or not hospital.is_active
            or not hospital.is_verified
            or hospital.verification_status != HospitalVerificationStatus.VERIFIED.value
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only verified active hospital staff can process requests",
            )

    acquire_write_lock(db)

    req_query = db.query(BloodRequest).filter(BloodRequest.id == request_id)
    bind = db.get_bind()
    if bind is not None and bind.dialect.name != "sqlite":
        req_query = req_query.with_for_update()

    req = req_query.first()
    if req is None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Blood request not found",
        )

    if actor_role == UserRole.PATIENT.value and req.patient_id != actor_id:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to cancel another patient's request",
        )
    if actor_role == UserRole.HOSPITAL_STAFF.value and req.hospital_id != actor_hospital_id:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify requests assigned to another hospital",
        )

    current_status = RequestStatus(req.status)
    if target_status not in ALLOWED_REQUEST_TRANSITIONS[current_status]:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Invalid status transition from {current_status.value} "
                f"to {target_status.value}"
            ),
        )

    now = datetime.now(timezone.utc)

    try:
        if target_status == RequestStatus.CONFIRMED:
            _reserve_inventory_for_request(db, req=req, actor_id=actor_id, now=now)
        elif target_status == RequestStatus.FULFILLED:
            _fulfil_reservations_for_request(db, req=req, actor_id=actor_id)
        elif (
            current_status == RequestStatus.CONFIRMED
            and target_status in {RequestStatus.REJECTED, RequestStatus.CANCELLED}
        ):
            _release_reservations_for_request(
                db,
                req=req,
                actor_id=actor_id,
                reason_label=f"Released upon {target_status.value.lower()}",
            )

        req.status = target_status.value
        if actor_role == UserRole.HOSPITAL_STAFF.value:
            req.reviewed_by = actor_id
            req.reviewed_at = now
            if data.reason is not None:
                req.review_notes = data.reason

        db.add(
            BloodRequestStatusHistory(
                request_id=req.id,
                from_status=current_status.value,
                to_status=target_status.value,
                changed_by=actor_id,
                reason=data.reason,
            )
        )

        event_map = {
            RequestStatus.UNDER_REVIEW: (
                NotificationEventType.REQUEST_UNDER_REVIEW,
                f"Request #{req.id} under review",
                f"Your request #{req.id} is currently under review by hospital staff.",
            ),
            RequestStatus.CONFIRMED: (
                NotificationEventType.REQUEST_CONFIRMED,
                f"Request #{req.id} confirmed",
                f"Hospital staff have confirmed stock for request #{req.id}.",
            ),
            RequestStatus.REJECTED: (
                NotificationEventType.REQUEST_REJECTED,
                f"Request #{req.id} rejected",
                f"Your request #{req.id} could not be fulfilled by the hospital.",
            ),
            RequestStatus.FULFILLED: (
                NotificationEventType.REQUEST_FULFILLED,
                f"Request #{req.id} fulfilled",
                f"Your request #{req.id} has been marked as fulfilled.",
            ),
            RequestStatus.CANCELLED: (
                NotificationEventType.REQUEST_CANCELLED,
                f"Request #{req.id} cancelled",
                f"Blood request #{req.id} has been cancelled.",
            ),
        }
        event_type, title, message = event_map[target_status]
        if actor_role == UserRole.PATIENT.value:
            notify_hospital_staff(
                db,
                hospital_id=req.hospital_id,
                event_type=event_type,
                title=title,
                message=message,
                reference_type="blood_request",
                reference_id=req.id,
            )
        else:
            create_notification(
                db,
                user_id=req.patient_id,
                event_type=event_type,
                title=title,
                message=message,
                reference_type="blood_request",
                reference_id=req.id,
            )

        actor_ref = db.query(User).filter(User.id == actor_id).first()
        record_audit_log(
            db,
            actor=actor_ref,
            action="BLOOD_REQUEST_STATUS_CHANGED",
            entity_type="blood_request",
            entity_id=req.id,
            hospital_id=req.hospital_id,
            details={
                "from_status": current_status.value,
                "to_status": target_status.value,
                "reason": data.reason,
            },
        )
        db.commit()
        db.refresh(req)
    except HTTPException:
        db.rollback()
        raise

    return req
