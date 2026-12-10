"""Intelligent verified hospital blood discovery, matching, and ranking service."""

from collections import defaultdict
from datetime import datetime, timezone
import math
import re
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.constants import ConfidenceLevel, HospitalVerificationStatus
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory, InventoryAuditLog, ensure_utc
from app.schemas.search import (
    BloodSearchResponse,
    BloodSearchResult,
    LocationResolveResponse,
)
from app.services.confidence_service import evaluate_inventory_confidence

_CONFIDENCE_RANK = {
    ConfidenceLevel.HIGH_CONFIDENCE.value: 0,
    ConfidenceLevel.MODERATE_CONFIDENCE.value: 1,
    ConfidenceLevel.LOW_CONFIDENCE.value: 2,
    ConfidenceLevel.UNVERIFIED.value: 3,
}

_FRESHNESS_RANK = {
    "FRESH": 0,
    "AGING": 1,
    "STALE": 2,
    "UNKNOWN": 3,
}


# Deterministic local Karnataka reference coordinates derived from existing
# project geocoded reference towns and demo facility localities.
_TOWN_REFERENCE_COORDS: dict[str, tuple[str, float, float]] = {
    "davanagere": ("Davanagere, Karnataka", 14.4666, 75.9242),
    "harihar": ("Harihar, Karnataka", 14.5134, 75.8039),
    "chitradurga": ("Chitradurga, Karnataka", 14.2300, 76.4000),
    "ranebennur": ("Ranebennur, Karnataka", 14.6212, 75.6346),
    "honnali": ("Honnali, Karnataka", 14.2373, 75.6496),
    "hubballi": ("Hubballi, Karnataka", 15.3478, 75.1338),
    "hubli": ("Hubballi, Karnataka", 15.3478, 75.1338),
}

_PIN_REFERENCE_COORDS: dict[str, tuple[str, float, float]] = {
    "577001": ("Davanagere Central region (approx. reference for PIN 577001), Karnataka", 14.4666, 75.9242),
    "577002": ("PJ Extension, Davanagere region (approx. reference for PIN 577002), Karnataka", 14.4580, 75.9185),
    "577004": ("Hadadi Road, Davanagere region (approx. reference for PIN 577004), Karnataka", 14.4525, 75.9310),
    "577005": ("Vidyanagar, Davanagere region (approx. reference for PIN 577005), Karnataka", 14.4365, 75.9158),
    "577601": ("Harihar region (approx. reference for PIN 577601), Karnataka", 14.5134, 75.8039),
    "577501": ("Chitradurga region (approx. reference for PIN 577501), Karnataka", 14.2300, 76.4000),
    "581115": ("Ranebennur region (approx. reference for PIN 581115), Karnataka", 14.6212, 75.6346),
    "577217": ("Honnali region (approx. reference for PIN 577217), Karnataka", 14.2373, 75.6496),
    "580020": ("Hubballi Central region (approx. reference for PIN 580020), Karnataka", 15.3478, 75.1338),
    "580021": ("Vidyanagar, Hubballi region (approx. reference for PIN 580021), Karnataka", 15.3638, 75.1276),
    "580023": ("Keshwapur, Hubballi region (approx. reference for PIN 580023), Karnataka", 15.3611, 75.1479),
    "580030": ("Gokul Road, Hubballi region (approx. reference for PIN 580030), Karnataka", 15.3520, 75.0960),
}


def resolve_location_query(raw_query: str) -> LocationResolveResponse:
    """Resolve supported Karnataka town names and PIN codes to reference coordinates."""
    collapsed = re.sub(r"\s+", " ", raw_query.strip())
    if not collapsed or not re.search(r"[A-Za-z0-9]", collapsed):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Location query must contain a valid town name or 6-digit PIN code.",
        )

    compact_digits = collapsed.replace(" ", "")
    if compact_digits.isdigit():
        if len(compact_digits) != 6:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="PIN code queries must be exactly 6 digits.",
            )
        pin_match = _PIN_REFERENCE_COORDS.get(compact_digits)
        if pin_match:
            label, lat, lon = pin_match
            return LocationResolveResponse(
                matched=True,
                query=compact_digits,
                label=label,
                latitude=lat,
                longitude=lon,
                source="karnataka_approximate_pin_reference",
                coordinate_precision="approximate_regional_pin_reference",
                is_approximate=True,
                message="Approximate regional reference; not an exact PIN centroid.",
            )
        return LocationResolveResponse(
            matched=False,
            query=compact_digits,
            label=None,
            latitude=None,
            longitude=None,
            source="unmatched",
            coordinate_precision=None,
            is_approximate=False,
            message=(
                f"PIN code {compact_digits} is not in the supported Karnataka "
                "reference dataset."
            ),
        )

    normalized_town = collapsed.lower()
    if normalized_town.endswith(", karnataka"):
        normalized_town = normalized_town[: -len(", karnataka")].strip()
    elif normalized_town.endswith(" karnataka"):
        normalized_town = normalized_town[: -len(" karnataka")].strip()

    town_match = _TOWN_REFERENCE_COORDS.get(normalized_town)
    if town_match:
        label, lat, lon = town_match
        return LocationResolveResponse(
            matched=True,
            query=collapsed,
            label=label,
            latitude=lat,
            longitude=lon,
            source="karnataka_reference_town",
            coordinate_precision="town_reference",
            is_approximate=False,
            message="Resolved to town reference coordinates.",
        )

    return LocationResolveResponse(
        matched=False,
        query=collapsed,
        label=None,
        latitude=None,
        longitude=None,
        source="unmatched",
        message=(
            f"Location '{collapsed}' is not in the supported Karnataka reference "
            "dataset (Davanagere, Harihar, Chitradurga, Ranebennur, Honnali, Hubballi)."
        ),
    )


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute straight-line geodesic distance in kilometers using the Haversine formula."""
    earth_radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(earth_radius_km * c, 1)


def _location_proximity_score(
    hospital: Hospital,
    city: Optional[str],
    pincode: Optional[str],
) -> tuple[int, Optional[str]]:
    """Compute deterministic location match tier without inventing coordinates."""
    if pincode:
        clean_pin = pincode.strip()
        if hospital.pincode == clean_pin:
            return 2, f"Exact PIN code match ({hospital.pincode})."
        if len(clean_pin) >= 3 and hospital.pincode.startswith(clean_pin[:3]):
            return 1, f"Nearby PIN region ({hospital.pincode})."

    if city:
        clean_city = city.strip().lower()
        if hospital.city.strip().lower() == clean_city:
            return 2, f"Exact city match ({hospital.city})."
        if clean_city in hospital.city.strip().lower():
            return 1, f"City match ({hospital.city})."

    return 0, None


def _compute_stock_level(available_units: int) -> str:
    if available_units <= 0:
        return "UNAVAILABLE"
    if available_units <= 3:
        return "LOW"
    if available_units <= 9:
        return "MODERATE"
    return "ADEQUATE"


def search_available_blood(
    db: Session,
    *,
    blood_group: Optional[str] = None,
    city: Optional[str] = None,
    pincode: Optional[str] = None,
    component: Optional[str] = None,
    min_units: int = 1,
    include_partial: bool = False,
    user_lat: Optional[float] = None,
    user_lon: Optional[float] = None,
    radius_km: Optional[float] = None,
    skip: int = 0,
    limit: int = 50,
    radar_mode: bool = False,
) -> BloodSearchResponse:
    """Discover, evaluate confidence, and rank verified hospitals by blood availability."""
    now = datetime.now(timezone.utc)

    query = (
        db.query(BloodInventory, Hospital)
        .join(Hospital, BloodInventory.hospital_id == Hospital.id)
        .filter(
            Hospital.is_verified.is_(True),
            Hospital.is_active.is_(True),
            Hospital.verification_status == HospitalVerificationStatus.VERIFIED.value,
            BloodInventory.is_archived.is_(False),
            BloodInventory.expires_at > now,
        )
    )

    if radar_mode:
        has_radar_demo = (
            db.query(Hospital.id)
            .filter(Hospital.registration_number.like("DEMO-RADAR-%"))
            .first()
            is not None
        )
        if has_radar_demo:
            query = query.filter(
                or_(
                    Hospital.is_demo.is_(False),
                    Hospital.registration_number.like("DEMO-RADAR-%"),
                )
            )
    else:
        query = query.filter(
            ~Hospital.registration_number.like("DEMO-RADAR-%"),
            Hospital.registration_number != "DEMO-JURY-001",
        )

    if blood_group:
        query = query.filter(BloodInventory.blood_group == blood_group)
    if component:
        query = query.filter(BloodInventory.component == component)
    if city:
        query = query.filter(Hospital.city.ilike(f"%{city.strip()}%"))
    if pincode:
        query = query.filter(Hospital.pincode == pincode.strip())

    rows = query.all()

    batch_ids = [inv.id for inv, _ in rows]
    audit_counts: dict[int, int] = {}
    if batch_ids:
        audit_rows = (
            db.query(InventoryAuditLog.inventory_id, func.count(InventoryAuditLog.id))
            .filter(InventoryAuditLog.inventory_id.in_(batch_ids))
            .group_by(InventoryAuditLog.inventory_id)
            .all()
        )
        audit_counts = {inv_id: int(cnt) for inv_id, cnt in audit_rows}

    allow_unavailable_radar = bool(radar_mode and min_units <= 1 and include_partial)

    grouped: dict[tuple[int, str, str], dict] = defaultdict(dict)
    for inv, hosp in rows:
        available = inv.compute_available_units(now)
        if available <= 0 and not allow_unavailable_radar:
            continue
        key = (hosp.id, inv.blood_group, inv.component)
        inv_updated = ensure_utc(inv.updated_at) if inv.updated_at else now
        if key not in grouped:
            grouped[key] = {
                "hospital": hosp,
                "blood_group": inv.blood_group,
                "component": inv.component,
                "batches": [inv],
                "available_units": available,
                "last_inventory_update": inv_updated,
                "audit_count": audit_counts.get(inv.id, 0),
            }
        else:
            grouped[key]["batches"].append(inv)
            grouped[key]["available_units"] += available
            grouped[key]["audit_count"] += audit_counts.get(inv.id, 0)
            if inv_updated > grouped[key]["last_inventory_update"]:
                grouped[key]["last_inventory_update"] = inv_updated

    ranked_candidates: list[tuple[tuple, BloodSearchResult]] = []
    for entry in grouped.values():
        avail = entry["available_units"]
        fulfills_qty = avail >= min_units
        if avail <= 0 and not allow_unavailable_radar:
            continue
        if not fulfills_qty and not include_partial:
            continue

        hosp: Hospital = entry["hospital"]
        assessment = evaluate_inventory_confidence(
            hospital=hosp,
            batches=entry["batches"],
            required_units=min_units,
            audit_log_count=entry["audit_count"],
            now=now,
        )

        if avail <= 0:
            availability_status = "TEMPORARILY_UNAVAILABLE"
        elif not fulfills_qty:
            availability_status = "PARTIAL_STOCK"
        elif avail <= 3:
            availability_status = "LOW_STOCK"
        else:
            availability_status = "AVAILABLE"

        stock_level = _compute_stock_level(avail)
        primary_batch = min(entry["batches"], key=lambda b: b.id)
        if hosp.registration_number.startswith("DEMO-RADAR-"):
            stock_id = hosp.registration_number
        else:
            stock_id = f"STK-{primary_batch.id:04d}"

        prox_score, prox_reason = _location_proximity_score(hosp, city, pincode)
        dist_km: Optional[float] = None
        dist_label: Optional[str] = None
        if (
            user_lat is not None
            and user_lon is not None
            and hosp.latitude is not None
            and hosp.longitude is not None
        ):
            dist_km = haversine_km(user_lat, user_lon, hosp.latitude, hosp.longitude)
            dist_label = "Straight-line distance"

        if radius_km is not None:
            if dist_km is None or dist_km > radius_km:
                continue

        rec_reasons: list[str] = ["Verified active hospital blood bank."]
        if avail <= 0:
            rec_reasons.append(
                "Temporarily unavailable: 0 unreserved units currently available."
            )
        elif fulfills_qty:
            rec_reasons.append(
                f"Meets requested quantity ({avail} unit(s) available vs {min_units} requested)."
            )
        else:
            rec_reasons.append(
                f"Partial availability only ({avail} unit(s) available vs {min_units} requested)."
            )
        rec_reasons.append(
            f"Confidence: {assessment.confidence_level} ({assessment.freshness_status.lower()} inventory)."
        )
        if prox_reason:
            rec_reasons.append(prox_reason)
        if dist_km is not None:
            rec_reasons.append(f"Straight-line distance: {dist_km} km.")
        if assessment.expiring_soon_units > 0:
            rec_reasons.append(
                f"Expiry notice: {assessment.expiring_soon_units} unit(s) expire within 72h."
            )

        is_verified_hosp = bool(
            hosp.is_verified
            and hosp.is_active
            and hosp.verification_status == HospitalVerificationStatus.VERIFIED.value
        )

        sort_key = (
            0 if is_verified_hosp else 1,
            0 if avail > 0 else 1,
            0 if fulfills_qty else 1,
            _FRESHNESS_RANK.get(assessment.freshness_status, 3),
            _CONFIDENCE_RANK.get(assessment.confidence_level, 3),
            dist_km if dist_km is not None else float("inf"),
            -prox_score,
            -avail,
            hosp.name.lower(),
        )

        result = BloodSearchResult(
            hospital_id=hosp.id,
            stock_id=stock_id,
            hospital_name=hosp.name,
            city=hosp.city,
            state=hosp.state,
            pincode=hosp.pincode,
            latitude=hosp.latitude,
            longitude=hosp.longitude,
            is_demo=bool(hosp.is_demo),
            blood_group=entry["blood_group"],
            component=entry["component"],
            available_units=avail,
            stock_level=stock_level,
            last_inventory_update=entry["last_inventory_update"],
            availability_status=availability_status,
            distance_km=dist_km,
            distance_label=dist_label,
            is_verified_hospital=is_verified_hosp,
            confidence_level=assessment.confidence_level,
            confidence_reasons=assessment.confidence_reasons,
            freshness_status=assessment.freshness_status,
            earliest_expiry_at=assessment.earliest_expiry_at,
            expiring_soon_units=assessment.expiring_soon_units,
            fulfills_requested_quantity=fulfills_qty,
            recommendation_reasons=rec_reasons,
            rank_position=1,
        )
        ranked_candidates.append((sort_key, result))

    ranked_candidates.sort(key=lambda pair: pair[0])

    ordered_results: list[BloodSearchResult] = []
    for idx, (_, res) in enumerate(ranked_candidates, start=1):
        res.rank_position = idx
        ordered_results.append(res)

    total = len(ordered_results)
    paginated = ordered_results[skip : skip + limit]

    return BloodSearchResponse(
        results=paginated,
        total=total,
        skip=skip,
        limit=limit,
    )
