"""Daily inventory snapshot collection service for Predictive Shortage Intelligence.

Timezone & Snapshot Semantics:
- All `snapshot_date` boundaries are evaluated in UTC (`[00:00:00Z, +24h)`).
- Before aggregating current stock, `record_expired_batches` is executed within the
  same unit of work so newly expired batches emit idempotent `EXPIRE` audit events.
- Current `available_units`, `reserved_units`, and `expiring_72h_units` are aggregated
  from non-archived `BloodInventory` rows per `(hospital_id, blood_group, component)`.
- Daily outflows (`fulfilled_units_day`, `expired_units_day`) are aggregated strictly
  from `InventoryAuditLog` events whose `created_at` falls within `snapshot_date` UTC.
- `is_demo` is copied from `Hospital.is_demo` so demo and operational data never mix.
- Repeated runs for the same `snapshot_date` upsert in place without creating duplicates.
"""

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.hospital import Hospital
from app.models.inventory import (
    BloodInventory,
    InventoryAuditLog,
    InventoryDailySnapshot,
    ensure_utc,
)
from app.services.inventory_service import record_expired_batches


def collect_daily_snapshots(
    db: Session,
    *,
    snapshot_date: Optional[date] = None,
    now: Optional[datetime] = None,
) -> dict[str, int]:
    """Collect and idempotently upsert daily inventory snapshots in UTC.

    Protects historical snapshot integrity: rejects `snapshot_date` earlier than
    the current UTC date (`captured_at.date()`), while permitting same-day upserts.
    """
    captured_at = ensure_utc(now or datetime.now(timezone.utc))
    target_date = snapshot_date or captured_at.date()
    if target_date < captured_at.date():
        raise ValueError(
            f"Cannot collect or overwrite historical snapshot for past date {target_date.isoformat()} "
            f"(current UTC date is {captured_at.date().isoformat()})."
        )
    day_start = datetime.combine(target_date, time.min, tzinfo=timezone.utc)
    day_end = day_start + timedelta(days=1)

    try:
        # 1. Ensure expired batches have recorded idempotent EXPIRE audit events
        expire_logs = record_expired_batches(
            db,
            now=captured_at,
            actor_id=None,
            commit=False,
            use_savepoint=False,
        )

        # 2. Load hospitals to preserve is_demo accurately
        hospitals = {
            h.id: h
            for h in db.query(Hospital).all()
        }

        aggregates: dict[tuple[int, str, str], dict[str, int]] = defaultdict(
            lambda: {
                "available_units": 0,
                "reserved_units": 0,
                "expiring_72h_units": 0,
                "fulfilled_units_day": 0,
                "expired_units_day": 0,
            }
        )

        # 3. Aggregate current non-archived inventory state
        batches = (
            db.query(BloodInventory)
            .filter(BloodInventory.is_archived.is_(False))
            .all()
        )
        for batch in batches:
            if batch.hospital_id not in hospitals:
                continue
            key = (batch.hospital_id, batch.blood_group, batch.component)
            avail = batch.compute_available_units(captured_at)
            aggregates[key]["available_units"] += avail
            aggregates[key]["reserved_units"] += max(0, batch.units_reserved)

            if avail > 0:
                seconds_to_expiry = (
                    ensure_utc(batch.expires_at) - captured_at
                ).total_seconds()
                if 0 < seconds_to_expiry <= 72 * 3600:
                    aggregates[key]["expiring_72h_units"] += avail

        # 4. Aggregate daily fulfilled & expired outflows from InventoryAuditLog
        day_logs = (
            db.query(InventoryAuditLog, BloodInventory.blood_group, BloodInventory.component)
            .join(BloodInventory, InventoryAuditLog.inventory_id == BloodInventory.id)
            .filter(
                InventoryAuditLog.created_at >= day_start,
                InventoryAuditLog.created_at < day_end,
                InventoryAuditLog.action.in_(["FULFIL", "EXPIRE", "UPDATE"]),
            )
            .all()
        )
        for log, blood_group, component in day_logs:
            if log.hospital_id not in hospitals:
                continue
            key = (log.hospital_id, blood_group, component)
            if log.action == "FULFIL":
                aggregates[key]["fulfilled_units_day"] += abs(log.delta_total)
            elif log.action in ("EXPIRE", "UPDATE") and log.delta_expired > 0:
                aggregates[key]["expired_units_day"] += log.delta_expired

        # 5. Upsert idempotently per (hospital_id, blood_group, component, snapshot_date)
        existing_rows = {
            (row.hospital_id, row.blood_group, row.component): row
            for row in db.query(InventoryDailySnapshot)
            .filter(InventoryDailySnapshot.snapshot_date == target_date)
            .all()
        }

        created = 0
        updated = 0
        demo_count = 0
        operational_count = 0

        for key, metrics in aggregates.items():
            hospital_id, blood_group, component = key
            hosp = hospitals[hospital_id]
            is_demo = bool(hosp.is_demo)
            if is_demo:
                demo_count += 1
            else:
                operational_count += 1

            existing = existing_rows.get(key)
            if existing is not None:
                existing.captured_at = captured_at
                existing.available_units = metrics["available_units"]
                existing.reserved_units = metrics["reserved_units"]
                existing.expiring_72h_units = metrics["expiring_72h_units"]
                existing.fulfilled_units_day = metrics["fulfilled_units_day"]
                existing.expired_units_day = metrics["expired_units_day"]
                existing.is_demo = is_demo
                updated += 1
            else:
                db.add(
                    InventoryDailySnapshot(
                        snapshot_date=target_date,
                        captured_at=captured_at,
                        hospital_id=hospital_id,
                        blood_group=blood_group,
                        component=component,
                        available_units=metrics["available_units"],
                        reserved_units=metrics["reserved_units"],
                        expiring_72h_units=metrics["expiring_72h_units"],
                        fulfilled_units_day=metrics["fulfilled_units_day"],
                        expired_units_day=metrics["expired_units_day"],
                        is_demo=is_demo,
                    )
                )
                created += 1

        db.commit()
        return {
            "created": created,
            "updated": updated,
            "expired_events_recorded": len(expire_logs),
            "demo_snapshots": demo_count,
            "operational_snapshots": operational_count,
        }
    except Exception:
        db.rollback()
        raise
