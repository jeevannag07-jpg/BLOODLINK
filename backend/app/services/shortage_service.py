"""Explainable deterministic Shortage Risk Intelligence service.

Distinguishes current shortages (usable stock vs. open unreserved demand) from
projected shortages (near-term expiry exposure and historical burn-rate days of supply).
Strictly isolates `is_demo` facilities from operational historical statistics.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.constants import (
    HistoricalConfidence,
    HospitalVerificationStatus,
    RequestStatus,
    ReservationStatus,
    ShortageRiskLevel,
    UrgencyLevel,
)
from app.models.blood_request import BloodRequest, BloodRequestReservation
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory, InventoryDailySnapshot, ensure_utc
from app.schemas.shortage import ShortageRiskItem, ShortageRiskResponse


@dataclass(frozen=True)
class ShortageRiskRules:
    """Configurable thresholds for deterministic shortage risk evaluation."""

    min_history_days: int = 14
    moderate_history_days: int = 30
    high_history_days: int = 90
    low_stock_buffer_units: int = 3
    high_risk_days_of_supply: float = 2.0
    moderate_risk_days_of_supply: float = 5.0
    expiry_high_ratio: float = 0.5


DEFAULT_SHORTAGE_RULES = ShortageRiskRules()

_OPEN_REQUEST_STATUSES = (
    RequestStatus.PENDING.value,
    RequestStatus.UNDER_REVIEW.value,
    RequestStatus.CONFIRMED.value,
)

_RISK_ORDER = {
    ShortageRiskLevel.HIGH.value: 0,
    ShortageRiskLevel.MODERATE.value: 1,
    ShortageRiskLevel.INSUFFICIENT_DATA.value: 2,
    ShortageRiskLevel.LOW.value: 3,
}


def _classify_historical_confidence(
    distinct_days: int,
    rules: ShortageRiskRules,
) -> str:
    if distinct_days < rules.min_history_days:
        return HistoricalConfidence.INSUFFICIENT_HISTORY.value
    if distinct_days < rules.moderate_history_days:
        return HistoricalConfidence.LOW_HISTORY.value
    if distinct_days < rules.high_history_days:
        return HistoricalConfidence.MODERATE_HISTORY.value
    return HistoricalConfidence.HIGH_HISTORY.value


def evaluate_shortage_risk(
    db: Session,
    *,
    hospital_id: Optional[int] = None,
    city: Optional[str] = None,
    blood_group: Optional[str] = None,
    component: Optional[str] = None,
    include_demo: bool = True,
    now: Optional[datetime] = None,
    rules: ShortageRiskRules = DEFAULT_SHORTAGE_RULES,
) -> ShortageRiskResponse:
    """Evaluate deterministic shortage risk per (hospital, blood_group, component)."""
    evaluated_at = ensure_utc(now or datetime.now(timezone.utc))
    today_utc = evaluated_at.date()
    cutoff_90d = today_utc - timedelta(days=90)
    cutoff_30d = today_utc - timedelta(days=30)
    cutoff_7d = today_utc - timedelta(days=7)

    hosp_query = db.query(Hospital).filter(
        Hospital.is_verified.is_(True),
        Hospital.is_active.is_(True),
        Hospital.verification_status == HospitalVerificationStatus.VERIFIED.value,
    )
    if hospital_id is not None:
        hosp_query = hosp_query.filter(Hospital.id == hospital_id)
    if city:
        hosp_query = hosp_query.filter(Hospital.city.ilike(f"%{city.strip()}%"))
    if not include_demo:
        hosp_query = hosp_query.filter(Hospital.is_demo.is_(False))

    hospitals = {h.id: h for h in hosp_query.all()}
    if not hospitals:
        return ShortageRiskResponse(
            items=[],
            total=0,
            operational_count=0,
            demo_count=0,
            evaluated_at=evaluated_at,
        )

    hosp_ids = list(hospitals.keys())

    # 1. Load non-archived inventory batches for matched hospitals
    inv_query = db.query(BloodInventory).filter(
        BloodInventory.hospital_id.in_(hosp_ids),
        BloodInventory.is_archived.is_(False),
    )
    if blood_group:
        inv_query = inv_query.filter(BloodInventory.blood_group == blood_group)
    if component:
        inv_query = inv_query.filter(BloodInventory.component == component)

    inv_by_key: dict[tuple[int, str, str], list[BloodInventory]] = defaultdict(list)
    for batch in inv_query.all():
        inv_by_key[(batch.hospital_id, batch.blood_group, batch.component)].append(batch)

    # 2. Load open blood requests (excluding FULFILLED, CANCELLED, REJECTED)
    req_query = db.query(BloodRequest).filter(
        BloodRequest.hospital_id.in_(hosp_ids),
        BloodRequest.status.in_(_OPEN_REQUEST_STATUSES),
    )
    if blood_group:
        req_query = req_query.filter(BloodRequest.blood_group == blood_group)
    if component:
        req_query = req_query.filter(BloodRequest.component == component)

    open_requests = req_query.all()
    open_req_ids = [r.id for r in open_requests]

    # Deduct active reservations already allocated to CONFIRMED requests so
    # reserved stock is never double-counted against available_units.
    active_reserved_by_req: dict[int, int] = defaultdict(int)
    if open_req_ids:
        allocs = (
            db.query(BloodRequestReservation)
            .filter(
                BloodRequestReservation.request_id.in_(open_req_ids),
                BloodRequestReservation.status == ReservationStatus.ACTIVE.value,
            )
            .all()
        )
        for alloc in allocs:
            active_reserved_by_req[alloc.request_id] += alloc.units_reserved

    demand_by_key: dict[tuple[int, str, str], dict[str, int]] = defaultdict(
        lambda: {"outstanding": 0, "urgent": 0, "count": 0}
    )
    for req in open_requests:
        key = (req.hospital_id, req.blood_group, req.component)
        already_reserved = (
            active_reserved_by_req.get(req.id, 0)
            if req.status == RequestStatus.CONFIRMED.value
            else 0
        )
        remaining = max(0, req.units_requested - already_reserved)
        demand_by_key[key]["outstanding"] += remaining
        demand_by_key[key]["count"] += 1

        req_by_utc = ensure_utc(req.required_by)
        is_urgent = (
            req.urgency in (UrgencyLevel.HIGH.value, UrgencyLevel.CRITICAL.value)
            or (req_by_utc - evaluated_at).total_seconds() <= 24 * 3600
        )
        if is_urgent:
            demand_by_key[key]["urgent"] += remaining

    # Recent 7-day demand (all non-cancelled/non-rejected requests created in last 7 days)
    recent_cutoff_dt = evaluated_at - timedelta(days=7)
    recent_req_rows = db.query(BloodRequest).filter(
        BloodRequest.hospital_id.in_(hosp_ids),
        BloodRequest.created_at >= recent_cutoff_dt,
        BloodRequest.status.in_(
            (
                RequestStatus.PENDING.value,
                RequestStatus.UNDER_REVIEW.value,
                RequestStatus.CONFIRMED.value,
                RequestStatus.FULFILLED.value,
            )
        ),
    )
    if blood_group:
        recent_req_rows = recent_req_rows.filter(BloodRequest.blood_group == blood_group)
    if component:
        recent_req_rows = recent_req_rows.filter(BloodRequest.component == component)
    recent_demand_by_key: dict[tuple[int, str, str], int] = defaultdict(int)
    for r in recent_req_rows.all():
        recent_demand_by_key[(r.hospital_id, r.blood_group, r.component)] += r.units_requested

    # 3. Load historical snapshots over trailing 90d (strictly isolated by is_demo per hospital)
    snap_rows = (
        db.query(InventoryDailySnapshot)
        .filter(
            InventoryDailySnapshot.hospital_id.in_(hosp_ids),
            InventoryDailySnapshot.snapshot_date >= cutoff_90d,
            InventoryDailySnapshot.snapshot_date <= today_utc,
        )
        .all()
    )
    snaps_by_key: dict[tuple[int, str, str], list[InventoryDailySnapshot]] = defaultdict(list)
    for snap in snap_rows:
        hosp = hospitals.get(snap.hospital_id)
        if hosp is None:
            continue
        # Never mix operational and demo snapshots
        if bool(snap.is_demo) != bool(hosp.is_demo):
            continue
        if blood_group and snap.blood_group != blood_group:
            continue
        if component and snap.component != component:
            continue
        snaps_by_key[(snap.hospital_id, snap.blood_group, snap.component)].append(snap)

    all_keys = sorted(
        set(inv_by_key.keys()) | set(demand_by_key.keys()),
        key=lambda k: (k[0], k[1], k[2]),
    )

    items: list[ShortageRiskItem] = []
    operational_count = 0
    demo_count = 0

    for key in all_keys:
        hosp_id, bg, comp = key
        hosp = hospitals[hosp_id]
        is_demo = bool(hosp.is_demo)
        data_label = "SIMULATED / DEMO" if is_demo else "OPERATIONAL"
        if is_demo:
            demo_count += 1
        else:
            operational_count += 1

        batches = inv_by_key.get(key, [])
        available_units = 0
        reserved_units = 0
        expired_units = 0
        exp_24h = 0
        exp_72h = 0
        exp_7d = 0

        for batch in batches:
            avail = batch.compute_available_units(evaluated_at)
            available_units += avail
            reserved_units += max(0, batch.units_reserved)
            batch_expired = max(0, batch.units_expired)
            if batch.is_batch_expired(evaluated_at):
                batch_expired += max(0, batch.units_total - batch.units_reserved - batch.units_expired)
            expired_units += batch_expired
            if avail > 0:
                hours_left = (
                    ensure_utc(batch.expires_at) - evaluated_at
                ).total_seconds() / 3600.0
                if 0 < hours_left <= 24.0:
                    exp_24h += avail
                if 0 < hours_left <= 72.0:
                    exp_72h += avail
                if 0 < hours_left <= 168.0:
                    exp_7d += avail

        demand = demand_by_key.get(key, {"outstanding": 0, "urgent": 0, "count": 0})
        outstanding_demand = demand["outstanding"]
        urgent_demand = demand["urgent"]
        open_req_count = demand["count"]
        recent_demand_units = recent_demand_by_key.get(key, 0)

        # Historical burn-rate baseline
        snaps = snaps_by_key.get(key, [])
        distinct_days = len({s.snapshot_date for s in snaps})
        hist_confidence = _classify_historical_confidence(distinct_days, rules)

        avg_burn_7d: Optional[float] = None
        avg_burn_30d: Optional[float] = None
        days_of_supply: Optional[float] = None

        if hist_confidence != HistoricalConfidence.INSUFFICIENT_HISTORY.value and snaps:
            snaps_30 = [s for s in snaps if s.snapshot_date >= cutoff_30d]
            snaps_7 = [s for s in snaps if s.snapshot_date >= cutoff_7d]
            if snaps_30:
                days_30 = max(1, len({s.snapshot_date for s in snaps_30}))
                burn_30_total = sum(
                    s.fulfilled_units_day + s.expired_units_day for s in snaps_30
                )
                avg_burn_30d = round(burn_30_total / days_30, 2)
            if snaps_7:
                days_7 = max(1, len({s.snapshot_date for s in snaps_7}))
                burn_7_total = sum(
                    s.fulfilled_units_day + s.expired_units_day for s in snaps_7
                )
                avg_burn_7d = round(burn_7_total / days_7, 2)
                if avg_burn_7d > 0:
                    days_of_supply = round(available_units / avg_burn_7d, 1)

        # Deterministic risk classification
        reasons: list[str] = []
        if is_demo:
            reasons.append("SIMULATED / DEMO facility — excluded from operational forecasting.")

        if (
            not batches
            and outstanding_demand == 0
            and hist_confidence == HistoricalConfidence.INSUFFICIENT_HISTORY.value
        ):
            risk_level = ShortageRiskLevel.INSUFFICIENT_DATA.value
            shortage_type = "INSUFFICIENT_DATA"
            reasons.append("No active inventory batches, open demand, or sufficient historical snapshots.")
        elif available_units == 0 and outstanding_demand == 0 and reserved_units == 0 and hist_confidence == HistoricalConfidence.INSUFFICIENT_HISTORY.value:
            risk_level = ShortageRiskLevel.INSUFFICIENT_DATA.value
            shortage_type = "INSUFFICIENT_DATA"
            reasons.append("Zero usable stock with no open demand and insufficient historical observations.")
        elif available_units == 0 and outstanding_demand > 0:
            risk_level = ShortageRiskLevel.HIGH.value
            shortage_type = "CURRENT_SHORTAGE"
            reasons.append(
                f"Current shortage: 0 usable units available against {outstanding_demand} unit(s) of open demand."
            )
        elif available_units < outstanding_demand:
            risk_level = ShortageRiskLevel.HIGH.value
            shortage_type = "CURRENT_SHORTAGE"
            reasons.append(
                f"Current shortage: {available_units} usable unit(s) cannot cover {outstanding_demand} unit(s) of open demand."
            )
        elif urgent_demand > 0 and (available_units - exp_24h) < urgent_demand:
            risk_level = ShortageRiskLevel.HIGH.value
            shortage_type = "PROJECTED_SHORTAGE"
            reasons.append(
                f"Imminent 24h expiry risk: {exp_24h} unit(s) expire within 24h, leaving insufficient stock for {urgent_demand} urgent unit(s)."
            )
        elif days_of_supply is not None and days_of_supply <= rules.high_risk_days_of_supply:
            risk_level = ShortageRiskLevel.HIGH.value
            shortage_type = "PROJECTED_SHORTAGE"
            reasons.append(
                f"Projected shortage: {days_of_supply} days of supply at 7-day burn rate ({avg_burn_7d} u/day)."
            )
        elif (
            available_units <= rules.low_stock_buffer_units
            or (available_units - exp_72h) < outstanding_demand
            or (available_units > 0 and (exp_72h / available_units) >= rules.expiry_high_ratio)
            or (days_of_supply is not None and days_of_supply <= rules.moderate_risk_days_of_supply)
        ):
            risk_level = ShortageRiskLevel.MODERATE.value
            shortage_type = "PROJECTED_SHORTAGE"
            if available_units <= rules.low_stock_buffer_units:
                reasons.append(
                    f"Low stock buffer: {available_units} usable unit(s) (threshold <= {rules.low_stock_buffer_units})."
                )
            if exp_72h > 0:
                reasons.append(
                    f"72h expiry exposure: {exp_72h} of {available_units} usable unit(s) expire within 72h."
                )
            if days_of_supply is not None and days_of_supply <= rules.moderate_risk_days_of_supply:
                reasons.append(
                    f"Moderate days of supply: {days_of_supply} days at 7-day burn rate ({avg_burn_7d} u/day)."
                )
        else:
            risk_level = ShortageRiskLevel.LOW.value
            shortage_type = "ADEQUATE"
            reasons.append(
                f"Adequate usable stock ({available_units} unit(s)) relative to open demand ({outstanding_demand} unit(s))."
            )
            if exp_7d > 0:
                reasons.append(f"Notice: {exp_7d} unit(s) expire within 7 days.")

        if hist_confidence == HistoricalConfidence.INSUFFICIENT_HISTORY.value:
            reasons.append(
                f"Historical baseline unavailable ({distinct_days} of {rules.min_history_days} required observation days)."
            )

        items.append(
            ShortageRiskItem(
                hospital_id=hosp.id,
                hospital_name=hosp.name,
                city=hosp.city,
                state=hosp.state,
                pincode=hosp.pincode,
                latitude=hosp.latitude,
                longitude=hosp.longitude,
                is_demo=is_demo,
                data_label=data_label,
                blood_group=bg,
                component=comp,
                available_units=available_units,
                reserved_units=reserved_units,
                expired_units=expired_units,
                recent_demand_units=recent_demand_units,
                outstanding_demand_units=outstanding_demand,
                urgent_demand_units=urgent_demand,
                open_request_count=open_req_count,
                expiring_24h_units=exp_24h,
                expiring_72h_units=exp_72h,
                expiring_7d_units=exp_7d,
                avg_daily_burn_7d=avg_burn_7d,
                avg_daily_burn_30d=avg_burn_30d,
                days_of_supply=days_of_supply,
                observed_history_days=distinct_days,
                risk_level=risk_level,
                shortage_type=shortage_type,
                historical_confidence=hist_confidence,
                reasons=reasons,
                evaluated_at=evaluated_at,
            )
        )

    items.sort(
        key=lambda x: (
            _RISK_ORDER.get(x.risk_level, 9),
            x.is_demo,
            x.available_units,
            -x.outstanding_demand_units,
            x.hospital_name.lower(),
        )
    )

    return ShortageRiskResponse(
        items=items,
        total=len(items),
        operational_count=operational_count,
        demo_count=demo_count,
        evaluated_at=evaluated_at,
    )
