"""Read-only Blood Journey Traceability service.

Reconstructs batch-level blood journeys from verified donations through inventory
allocations, audit events, reservations, and fulfilment/release without exposing
donor PII or fabricating missing historical links.
"""

from collections import defaultdict
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.constants import UserRole
from app.models.blood_request import (
    BloodRequest,
    BloodRequestReservation,
    BloodRequestStatusHistory,
)
from app.models.donor import DonationRecord
from app.models.hospital import Hospital
from app.models.inventory import (
    BloodInventory,
    InventoryAuditLog,
    InventoryBatchDonation,
    ensure_utc,
)
from app.models.user import User
from app.schemas.traceability import (
    DonationContributionSummary,
    InventoryAuditEventSummary,
    InventoryJourneyResponse,
    InventoryReservationSummary,
    RequestJourneyResponse,
    RequestReservationBatchSummary,
    RequestStatusEventSummary,
    TraceabilityHospitalSummary,
)


def _opt_utc(dt: Optional[datetime]) -> Optional[datetime]:
    return ensure_utc(dt) if dt is not None else None


def _hospital_summary(hosp: Hospital) -> TraceabilityHospitalSummary:
    return TraceabilityHospitalSummary(
        id=hosp.id,
        name=hosp.name,
        city=hosp.city,
        state=hosp.state,
        pincode=hosp.pincode,
        verification_status=hosp.verification_status,
        is_verified=bool(hosp.is_verified),
        is_active=bool(hosp.is_active),
    )


def _build_contributions(
    links: list[InventoryBatchDonation],
    donations_by_id: dict[int, DonationRecord],
    *,
    include_actor_ids: bool,
) -> list[DonationContributionSummary]:
    contributions: list[DonationContributionSummary] = []
    for link in links:
        don = donations_by_id.get(link.donation_id)
        if don is None:
            continue
        contributions.append(
            DonationContributionSummary(
                allocation_id=link.id,
                donation_id=don.id,
                blood_group=don.blood_group,
                component=don.component,
                units_allocated=link.units_allocated,
                verification_status=don.status,
                donation_date=ensure_utc(don.donation_date),
                verified_at=_opt_utc(don.verified_at),
                allocated_at=ensure_utc(link.created_at),
                allocated_by=link.created_by if include_actor_ids else None,
            )
        )
    return contributions


def get_request_journey(
    db: Session,
    *,
    current_user: User,
    request_id: int,
) -> RequestJourneyResponse:
    """Reconstruct batch-level blood journey for an authorized request."""
    req = (
        db.query(BloodRequest)
        .options(
            joinedload(BloodRequest.hospital),
            joinedload(BloodRequest.status_history),
        )
        .filter(BloodRequest.id == request_id)
        .first()
    )
    if req is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Blood request not found",
        )

    is_patient_view = False
    if current_user.role == UserRole.PATIENT.value:
        if req.patient_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another patient's blood request journey",
            )
        is_patient_view = True
    elif current_user.role == UserRole.HOSPITAL_STAFF.value:
        if current_user.hospital_id is None or req.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another hospital's blood request journey",
            )
    elif current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to access request traceability",
        )

    include_actor_ids = not is_patient_view

    # Chronological status history
    sorted_history = sorted(
        req.status_history,
        key=lambda h: (ensure_utc(h.created_at), h.id),
    )
    status_history = [
        RequestStatusEventSummary(
            id=h.id,
            from_status=h.from_status,
            to_status=h.to_status,
            reason=h.reason,
            changed_by=h.changed_by if include_actor_ids else None,
            created_at=ensure_utc(h.created_at),
        )
        for h in sorted_history
    ]

    # Grouped reservations + batches + audit logs + donation contributions
    reservations = (
        db.query(BloodRequestReservation)
        .filter(BloodRequestReservation.request_id == req.id)
        .order_by(BloodRequestReservation.created_at.asc(), BloodRequestReservation.id.asc())
        .all()
    )
    batch_ids = list({r.inventory_id for r in reservations})

    batches_by_id: dict[int, BloodInventory] = {}
    links_by_batch: dict[int, list[InventoryBatchDonation]] = defaultdict(list)
    donations_by_id: dict[int, DonationRecord] = {}
    logs_by_batch: dict[int, list[InventoryAuditLog]] = defaultdict(list)

    if batch_ids:
        for b in (
            db.query(BloodInventory)
            .filter(
                BloodInventory.id.in_(batch_ids),
                BloodInventory.hospital_id == req.hospital_id,
            )
            .all()
        ):
            batches_by_id[b.id] = b

        links = (
            db.query(InventoryBatchDonation)
            .filter(InventoryBatchDonation.inventory_id.in_(batch_ids))
            .order_by(InventoryBatchDonation.created_at.asc(), InventoryBatchDonation.id.asc())
            .all()
        )
        donation_ids = list({lnk.donation_id for lnk in links})
        if donation_ids:
            for d in (
                db.query(DonationRecord)
                .filter(
                    DonationRecord.id.in_(donation_ids),
                    DonationRecord.hospital_id == req.hospital_id,
                )
                .all()
            ):
                donations_by_id[d.id] = d
        for lnk in links:
            links_by_batch[lnk.inventory_id].append(lnk)

        for log in (
            db.query(InventoryAuditLog)
            .filter(
                InventoryAuditLog.inventory_id.in_(batch_ids),
                InventoryAuditLog.hospital_id == req.hospital_id,
                InventoryAuditLog.reference_request_id == req.id,
                InventoryAuditLog.action.in_(["RESERVE", "FULFIL", "RELEASE"]),
            )
            .order_by(InventoryAuditLog.created_at.asc(), InventoryAuditLog.id.asc())
            .all()
        ):
            logs_by_batch[log.inventory_id].append(log)

    res_summaries: list[RequestReservationBatchSummary] = []
    any_pooled = False

    for res in reservations:
        batch = batches_by_id.get(res.inventory_id)
        if batch is None:
            continue

        batch_links = links_by_batch.get(batch.id, [])
        contributions = _build_contributions(
            batch_links,
            donations_by_id,
            include_actor_ids=include_actor_ids,
        )
        if len(contributions) > 1:
            any_pooled = True

        batch_logs = logs_by_batch.get(batch.id, [])
        audit_events = [
            InventoryAuditEventSummary(
                id=lg.id,
                action=lg.action,
                delta_total=lg.delta_total,
                delta_reserved=lg.delta_reserved,
                delta_expired=lg.delta_expired,
                units_total_after=lg.units_total_after,
                units_reserved_after=lg.units_reserved_after,
                units_expired_after=lg.units_expired_after,
                reason=lg.reason,
                reference_request_id=lg.reference_request_id,
                actor_id=lg.actor_id if include_actor_ids else None,
                created_at=ensure_utc(lg.created_at),
            )
            for lg in batch_logs
        ]

        fulfilled_at: Optional[datetime] = None
        released_at: Optional[datetime] = None
        for lg in batch_logs:
            if lg.action == "FULFIL" and fulfilled_at is None:
                fulfilled_at = ensure_utc(lg.created_at)
            elif lg.action == "RELEASE" and released_at is None:
                released_at = ensure_utc(lg.created_at)

        has_lineage = len(contributions) > 0
        if not has_lineage:
            note = "No linked donation lineage recorded for this inventory batch."
        elif len(contributions) > 1:
            note = (
                "Batch contains pooled contributions from multiple verified donations; "
                "individual patient units are not mapped to a single donor."
            )
        else:
            note = "Batch-level lineage linked to verified hospital donation."

        res_summaries.append(
            RequestReservationBatchSummary(
                reservation_id=res.id,
                inventory_id=batch.id,
                blood_group=batch.blood_group,
                component=batch.component,
                units_reserved=res.units_reserved,
                reservation_status=res.status,
                batch_expires_at=ensure_utc(batch.expires_at),
                batch_created_at=ensure_utc(batch.created_at),
                reserved_at=ensure_utc(res.created_at),
                fulfilled_at=fulfilled_at,
                released_at=released_at,
                has_donation_lineage=has_lineage,
                donation_lineage_note=note,
                donation_contributions=contributions,
                audit_events=audit_events,
            )
        )

    lineage_note = (
        "Batch-level traceability only. Pooled batches list all contributing verified "
        "donations without claiming single-donor unit mapping."
        if any_pooled
        else "Batch-level traceability based on verified reservation and audit records."
    )

    return RequestJourneyResponse(
        request_id=req.id,
        status=req.status,
        blood_group=req.blood_group,
        component=req.component,
        units_requested=req.units_requested,
        urgency=req.urgency,
        created_at=ensure_utc(req.created_at),
        required_by=ensure_utc(req.required_by),
        reviewed_at=_opt_utc(req.reviewed_at),
        hospital=_hospital_summary(req.hospital),
        status_history=status_history,
        reservations=res_summaries,
        lineage_note=lineage_note,
    )


def get_inventory_journey(
    db: Session,
    *,
    current_user: User,
    inventory_id: int,
) -> InventoryJourneyResponse:
    """Reconstruct complete batch-level journey for an inventory batch."""
    batch = (
        db.query(BloodInventory)
        .options(joinedload(BloodInventory.hospital))
        .filter(BloodInventory.id == inventory_id)
        .first()
    )
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory batch not found",
        )

    if current_user.role == UserRole.HOSPITAL_STAFF.value:
        if current_user.hospital_id is None or batch.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another hospital's inventory journey",
            )
    elif current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to access inventory traceability",
        )

    links = (
        db.query(InventoryBatchDonation)
        .filter(InventoryBatchDonation.inventory_id == batch.id)
        .order_by(InventoryBatchDonation.created_at.asc(), InventoryBatchDonation.id.asc())
        .all()
    )
    donation_ids = list({lnk.donation_id for lnk in links})
    donations_by_id: dict[int, DonationRecord] = {}
    if donation_ids:
        for d in (
            db.query(DonationRecord)
            .filter(
                DonationRecord.id.in_(donation_ids),
                DonationRecord.hospital_id == batch.hospital_id,
            )
            .all()
        ):
            donations_by_id[d.id] = d

    contributions = _build_contributions(
        links,
        donations_by_id,
        include_actor_ids=True,
    )
    has_lineage = len(contributions) > 0
    if not has_lineage:
        lineage_note = "Donation lineage is unavailable (no linked donation records)."
    elif len(contributions) > 1:
        lineage_note = (
            f"Batch received pooled contributions from {len(contributions)} donations."
        )
    else:
        lineage_note = "Batch-level lineage linked to verified donation."

    audit_logs = (
        db.query(InventoryAuditLog)
        .filter(
            InventoryAuditLog.inventory_id == batch.id,
            InventoryAuditLog.hospital_id == batch.hospital_id,
        )
        .order_by(InventoryAuditLog.created_at.asc(), InventoryAuditLog.id.asc())
        .all()
    )
    audit_events = [
        InventoryAuditEventSummary(
            id=lg.id,
            action=lg.action,
            delta_total=lg.delta_total,
            delta_reserved=lg.delta_reserved,
            delta_expired=lg.delta_expired,
            units_total_after=lg.units_total_after,
            units_reserved_after=lg.units_reserved_after,
            units_expired_after=lg.units_expired_after,
            reason=lg.reason,
            reference_request_id=lg.reference_request_id,
            actor_id=lg.actor_id,
            created_at=ensure_utc(lg.created_at),
        )
        for lg in audit_logs
    ]

    reservations = (
        db.query(BloodRequestReservation)
        .options(joinedload(BloodRequestReservation.request))
        .filter(BloodRequestReservation.inventory_id == batch.id)
        .order_by(BloodRequestReservation.created_at.asc(), BloodRequestReservation.id.asc())
        .all()
    )
    res_summaries: list[InventoryReservationSummary] = []
    for res in reservations:
        if res.request is None or res.request.hospital_id != batch.hospital_id:
            continue
        res_summaries.append(
            InventoryReservationSummary(
                reservation_id=res.id,
                request_id=res.request_id,
                request_status=res.request.status,
                urgency=res.request.urgency,
                units_reserved=res.units_reserved,
                reservation_status=res.status,
                reserved_at=ensure_utc(res.created_at),
                updated_at=ensure_utc(res.updated_at),
            )
        )

    now = datetime.now(timezone.utc)
    return InventoryJourneyResponse(
        inventory_id=batch.id,
        hospital=_hospital_summary(batch.hospital),
        blood_group=batch.blood_group,
        component=batch.component,
        units_total=batch.units_total,
        units_reserved=batch.units_reserved,
        units_expired=batch.units_expired,
        available_units=batch.compute_available_units(now),
        expires_at=ensure_utc(batch.expires_at),
        is_archived=bool(batch.is_archived),
        created_at=ensure_utc(batch.created_at),
        updated_at=ensure_utc(batch.updated_at),
        has_donation_lineage=has_lineage,
        donation_lineage_note=lineage_note,
        donation_contributions=contributions,
        audit_events=audit_events,
        reservations=res_summaries,
    )
