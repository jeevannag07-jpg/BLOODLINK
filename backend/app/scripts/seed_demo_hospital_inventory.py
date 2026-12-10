"""Idempotent CLI seeder for BLOODLINK Demo Hospital inventory (150 units x 8 = 1,200 units).

Targets ONLY `BLOODLINK Demo Hospital` (`DEMO-JURY-001`, `is_demo=True`).
Supports `--dry-run` (no database writes) and `--confirm-seed` (writes transactionally).

Safety guarantees:
- Refuses local `bloodlink.db`.
- When targeting PostgreSQL, requires `--expected-db-host` verification.
- Never modifies any other hospital or user account.
- Never overwrites existing inventory batches; prevents duplicate seeding via
  deterministic `InventoryAuditLog.reason` keys (`DEMO-JURY-INV-<GROUP>-<COMP>`).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import BloodComponent, BloodGroup
from app.database import SessionLocal
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory, InventoryAuditLog

DEMO_HOSPITAL_REG = "DEMO-JURY-001"
DEMO_HOSPITAL_NAME = "BLOODLINK Demo Hospital"

# 150 units per blood group across 4 components (70 + 40 + 25 + 15 = 150)
COMPONENT_ALLOCATION: tuple[tuple[BloodComponent, int, int], ...] = (
    (BloodComponent.PRBC, 70, 28),
    (BloodComponent.WHOLE_BLOOD, 40, 20),
    (BloodComponent.FFP, 25, 35),
    (BloodComponent.PLATELETS, 15, 5),
)


def validate_safe_target(
    database_url: str,
    expected_db_host: Optional[str] = None,
) -> str:
    """Block local production SQLite `bloodlink.db` and verify PG host if provided."""
    lowered = database_url.strip().lower()
    if "bloodlink.db" in lowered:
        raise ValueError("Refused: cannot run demo inventory seeder against bloodlink.db.")
    if lowered.startswith("postgres"):
        host = (urlparse(database_url.strip()).hostname or "").lower()
        if not expected_db_host or expected_db_host.strip().lower() not in host:
            raise ValueError(
                "Refused: PostgreSQL DATABASE_URL requires matching --expected-db-host."
            )
        return host
    return "sqlite-isolated"


def seed_demo_hospital_inventory(
    db: Session,
    *,
    dry_run: bool = False,
) -> dict[str, object]:
    """Idempotently seed 150 units per blood group (1,200 total) for BLOODLINK Demo Hospital."""
    hospital = (
        db.query(Hospital)
        .filter(Hospital.registration_number == DEMO_HOSPITAL_REG)
        .first()
    )
    if hospital is None:
        raise ValueError(
            f"Target hospital '{DEMO_HOSPITAL_NAME}' ({DEMO_HOSPITAL_REG}) not found."
        )
    if not hospital.is_demo or hospital.name != DEMO_HOSPITAL_NAME:
        raise ValueError(
            f"Hospital {DEMO_HOSPITAL_REG} is not marked as the simulated demo hospital."
        )

    now = datetime.now(timezone.utc)
    batches_created = 0
    batches_skipped = 0
    units_added = 0
    per_group_planned: dict[str, int] = {}

    for bg in BloodGroup:
        group_added = 0
        for comp, units, exp_days in COMPONENT_ALLOCATION:
            seed_key = f"DEMO-JURY-INV-{bg.value}-{comp.value}"
            existing = (
                db.query(InventoryAuditLog)
                .filter(
                    InventoryAuditLog.hospital_id == hospital.id,
                    InventoryAuditLog.reason == seed_key,
                )
                .first()
            )
            if existing is not None:
                batches_skipped += 1
                continue

            if not dry_run:
                batch = BloodInventory(
                    hospital_id=hospital.id,
                    blood_group=bg.value,
                    component=comp.value,
                    units_total=units,
                    units_reserved=0,
                    units_expired=0,
                    expires_at=now + timedelta(days=exp_days),
                    is_archived=False,
                    updated_at=now,
                )
                db.add(batch)
                db.flush()
                db.add(
                    InventoryAuditLog(
                        inventory_id=batch.id,
                        hospital_id=hospital.id,
                        action="CREATE",
                        delta_total=units,
                        delta_reserved=0,
                        delta_expired=0,
                        units_total_after=units,
                        units_reserved_after=0,
                        units_expired_after=0,
                        reason=seed_key,
                    )
                )
            batches_created += 1
            units_added += units
            group_added += units
        per_group_planned[bg.value] = group_added

    if dry_run:
        db.rollback()
    else:
        db.commit()

    return {
        "hospital_id": hospital.id,
        "hospital_name": hospital.name,
        "is_demo": hospital.is_demo,
        "dry_run": dry_run,
        "batches_created": batches_created,
        "batches_skipped": batches_skipped,
        "units_added": units_added,
        "per_group_added": per_group_planned,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Seed 1,200 simulated units (150 x 8 groups) for BLOODLINK Demo Hospital."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without writing to the database.",
    )
    parser.add_argument(
        "--confirm-seed",
        action="store_true",
        help="Explicitly confirm writing demo inventory batches.",
    )
    parser.add_argument(
        "--expected-db-host",
        default=None,
        help="Expected PostgreSQL hostname (required for PostgreSQL/Neon).",
    )
    args = parser.parse_args()

    if not args.dry_run and not args.confirm_seed:
        print("Refused: pass --dry-run to preview or --confirm-seed to write.")
        return 1

    try:
        target = validate_safe_target(settings.DATABASE_URL, args.expected_db_host)
    except ValueError as exc:
        print(str(exc))
        return 1

    print(f"Verified database target: {target}")
    with SessionLocal() as db:
        try:
            summary = seed_demo_hospital_inventory(db, dry_run=args.dry_run)
        except ValueError as exc:
            db.rollback()
            print(str(exc))
            return 1

    print("Demo hospital inventory result:", summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
