"""Explainable Blood Availability Confidence Engine.

Evaluates how trustworthy and current a hospital's reported blood inventory is
using deterministic, configurable business rules—never fabricated percentages or AI.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, Sequence

from app.core.constants import ConfidenceLevel, HospitalVerificationStatus
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory, ensure_utc
from app.schemas.search import ConfidenceAssessment


@dataclass(frozen=True)
class ConfidenceRules:
    """Configurable thresholds for blood availability confidence scoring."""

    fresh_max_hours: float = 24.0
    moderate_max_hours: float = 72.0
    expiring_soon_hours: float = 72.0
    low_stock_threshold: int = 3


DEFAULT_CONFIDENCE_RULES = ConfidenceRules()


def evaluate_inventory_confidence(
    *,
    hospital: Hospital,
    batches: Sequence[BloodInventory],
    required_units: int = 1,
    audit_log_count: int = 0,
    now: Optional[datetime] = None,
    rules: ConfidenceRules = DEFAULT_CONFIDENCE_RULES,
) -> ConfidenceAssessment:
    """Compute explainable confidence level and reasons for a hospital's blood stock."""
    current = ensure_utc(now or datetime.now(timezone.utc))

    is_hosp_verified = bool(
        hospital.is_verified
        and hospital.is_active
        and hospital.verification_status == HospitalVerificationStatus.VERIFIED.value
    )
    if not is_hosp_verified:
        reasons = [
            "Hospital is not currently active and verified; unverified stock cannot be trusted for clinical coordination."
        ]
        return ConfidenceAssessment(
            confidence_level=ConfidenceLevel.UNVERIFIED.value,
            freshness_status="UNKNOWN",
            last_updated_hours_ago=None,
            expiring_soon_units=0,
            earliest_expiry_at=None,
            confidence_reasons=reasons,
        )

    valid_batches: list[tuple[BloodInventory, int, datetime]] = []
    has_invalid_quantity = False
    has_missing_timestamp = False

    for batch in batches:
        if batch.is_archived or batch.is_batch_expired(current):
            continue
        if (
            batch.units_total < 0
            or batch.units_reserved < 0
            or batch.units_expired < 0
            or (batch.units_reserved + batch.units_expired) > batch.units_total
        ):
            has_invalid_quantity = True
            continue
        avail = batch.compute_available_units(current)
        if avail <= 0:
            continue
        if batch.updated_at is None:
            has_missing_timestamp = True
            continue
        valid_batches.append((batch, avail, ensure_utc(batch.updated_at)))

    if has_invalid_quantity and not valid_batches:
        return ConfidenceAssessment(
            confidence_level=ConfidenceLevel.LOW_CONFIDENCE.value,
            freshness_status="UNKNOWN",
            last_updated_hours_ago=None,
            expiring_soon_units=0,
            earliest_expiry_at=None,
            confidence_reasons=[
                "Inventory batch quantities failed consistency validation."
            ],
        )

    if has_missing_timestamp and not valid_batches:
        return ConfidenceAssessment(
            confidence_level=ConfidenceLevel.LOW_CONFIDENCE.value,
            freshness_status="UNKNOWN",
            last_updated_hours_ago=None,
            expiring_soon_units=0,
            earliest_expiry_at=None,
            confidence_reasons=[
                "Inventory timestamp is missing; freshness cannot be verified."
            ],
        )

    if not valid_batches:
        return ConfidenceAssessment(
            confidence_level=ConfidenceLevel.LOW_CONFIDENCE.value,
            freshness_status="UNKNOWN",
            last_updated_hours_ago=None,
            expiring_soon_units=0,
            earliest_expiry_at=None,
            confidence_reasons=[
                "No active, non-expired, unreserved units are available."
            ],
        )

    total_available = sum(avail for _, avail, _ in valid_batches)
    latest_update = max(ts for _, _, ts in valid_batches)
    hours_ago = max(0.0, round((current - latest_update).total_seconds() / 3600.0, 2))

    earliest_expiry = min(ensure_utc(b.expires_at) for b, _, _ in valid_batches)
    expiring_soon_units = sum(
        avail
        for b, avail, _ in valid_batches
        if (ensure_utc(b.expires_at) - current).total_seconds()
        <= rules.expiring_soon_hours * 3600.0
    )

    reasons: list[str] = [
        "Hospital is active and administratively verified."
    ]

    if hours_ago <= rules.fresh_max_hours:
        freshness_status = "FRESH"
        reasons.append(
            f"Inventory was updated {hours_ago:.1f}h ago (within {int(rules.fresh_max_hours)}h)."
        )
    elif hours_ago <= rules.moderate_max_hours:
        freshness_status = "AGING"
        reasons.append(
            f"Inventory was updated {hours_ago:.1f}h ago (between {int(rules.fresh_max_hours)}h and {int(rules.moderate_max_hours)}h)."
        )
    else:
        freshness_status = "STALE"
        reasons.append(
            f"Inventory has not been updated for {hours_ago:.1f}h (older than {int(rules.moderate_max_hours)}h)."
        )

    if has_invalid_quantity:
        reasons.append("One or more batches had invalid quantities and were excluded.")
    if has_missing_timestamp:
        reasons.append("One or more batches lacked an update timestamp and were excluded.")

    if expiring_soon_units > 0:
        reasons.append(
            f"{expiring_soon_units} available unit(s) expire within {int(rules.expiring_soon_hours)}h."
        )

    is_partial = total_available < max(1, required_units)
    if is_partial:
        reasons.append(
            f"Partial stock: {total_available} unit(s) available vs {required_units} requested."
        )
    else:
        reasons.append(
            f"Sufficient non-expired stock ({total_available} unit(s) available)."
        )

    if audit_log_count > 0:
        reasons.append(f"Backed by {audit_log_count} inventory audit record(s).")

    # Deterministic classification rules
    if (
        freshness_status == "STALE"
        or has_invalid_quantity
        or has_missing_timestamp
        or (freshness_status == "AGING" and (expiring_soon_units == total_available or is_partial))
    ):
        level = ConfidenceLevel.LOW_CONFIDENCE.value
    elif (
        freshness_status == "FRESH"
        and expiring_soon_units == 0
        and not is_partial
        and total_available > rules.low_stock_threshold
    ):
        level = ConfidenceLevel.HIGH_CONFIDENCE.value
    elif freshness_status == "FRESH" and expiring_soon_units == 0 and not is_partial:
        # Fresh & sufficient stock, even if low absolute count (1..3 units)
        level = ConfidenceLevel.HIGH_CONFIDENCE.value
    else:
        level = ConfidenceLevel.MODERATE_CONFIDENCE.value

    return ConfidenceAssessment(
        confidence_level=level,
        freshness_status=freshness_status,
        last_updated_hours_ago=hours_ago,
        expiring_soon_units=expiring_soon_units,
        earliest_expiry_at=earliest_expiry,
        confidence_reasons=reasons,
    )
