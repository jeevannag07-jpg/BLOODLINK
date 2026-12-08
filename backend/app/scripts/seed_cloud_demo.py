"""Guarded, idempotent cloud-demo seeder for an isolated PostgreSQL demo database.

This script is strictly separated from `seed_demo_environment.py` (local SQLite)
and enforces multiple safety checks so it can NEVER seed the production Neon
database (`bloodlink-prod` / `cool-cell-05069195` / `ep-noisy-unit-bi8a7vre`)
or any local SQLite database.

Usage:
    $env:ENVIRONMENT="production"
    $env:DATABASE_URL="postgresql://..."
    $env:DEMO_STAFF_PASSWORD="<strong-demo-password-min-12-chars>"
    $env:BLOODLINK_CLOUD_DEMO_CONFIRM="YES"
    python -m app.scripts.seed_cloud_demo --confirm-cloud-demo --expected-db-host "<demo-neon-host>"
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import os
from typing import Optional
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.core.constants import HospitalVerificationStatus, UserRole
from app.core.security import hash_password
from app.database import SessionLocal
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory, InventoryAuditLog
from app.models.user import User
from app.scripts.seed_demo_environment import (
    DEMO_HOSPITALS,
    DEMO_INVENTORY,
    _seed_historical_snapshots,
)
from app.services.snapshot_service import collect_daily_snapshots


# Known production Neon identifiers that must NEVER be seeded with demo data.
FORBIDDEN_PRODUCTION_MARKERS = (
    "cool-cell-05069195",
    "ep-noisy-unit-bi8a7vre",
    "bloodlink.db",
    "bloodlink_demo.db",
)


def validate_cloud_demo_target(
    *,
    database_url: str,
    expected_db_host: str,
    confirm_flag: bool,
    confirm_env: str,
    staff_password: str,
) -> str:
    """Validate explicit confirmation, password policy, and target DB identity."""
    if not confirm_flag or confirm_env != "YES":
        raise SystemExit(
            "REFUSED: Pass --confirm-cloud-demo and set BLOODLINK_CLOUD_DEMO_CONFIRM=YES."
        )

    if not staff_password or len(staff_password) < 12:
        raise SystemExit(
            "REFUSED: DEMO_STAFF_PASSWORD must be explicitly set (minimum 12 characters)."
        )

    raw = database_url.strip()
    lowered = raw.lower()
    if not (
        lowered.startswith("postgres://")
        or lowered.startswith("postgresql://")
        or lowered.startswith("postgresql+psycopg://")
    ):
        raise SystemExit(
            "REFUSED: seed_cloud_demo requires a PostgreSQL DATABASE_URL (SQLite is rejected)."
        )

    for marker in FORBIDDEN_PRODUCTION_MARKERS:
        if marker in lowered:
            raise SystemExit(
                f"REFUSED: Target DATABASE_URL matches forbidden production/local marker '{marker}'."
            )

    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()
    expected = expected_db_host.strip().lower()
    if not expected or expected not in host:
        raise SystemExit(
            "REFUSED: Target database hostname does not match --expected-db-host."
        )

    return host


def assert_demo_database_safe_to_seed(
    db: Session,
    *,
    allow_existing_demo: bool = False,
) -> None:
    """Require an empty target database on first seed, or strictly demo-only rows on rerun."""
    hosp_count = db.query(Hospital).count()
    user_count = db.query(User).count()

    if hosp_count == 0 and user_count == 0:
        return

    if not allow_existing_demo:
        raise SystemExit(
            "REFUSED: Target database is not empty. Pass --allow-existing-demo only "
            "when rerunning against an already-verified demo database."
        )

    non_demo_hospitals = db.query(Hospital).filter(Hospital.is_demo.is_(False)).count()
    if non_demo_hospitals > 0:
        raise SystemExit(
            "REFUSED: Target database contains operational (is_demo=False) hospitals."
        )


def seed_cloud_demo_database(
    db: Session,
    *,
    staff_password: str,
    allow_existing_demo: bool = False,
    now: Optional[datetime] = None,
) -> dict[str, int]:
    """Idempotently seed the 5 demo hospitals, 5 staff users, 40 batches, and snapshots."""
    assert_demo_database_safe_to_seed(db, allow_existing_demo=allow_existing_demo)

    ref_now = now or datetime.now(timezone.utc)
    today_utc = ref_now.date()
    pw_hash = hash_password(staff_password)

    counts = {
        "hospitals_created": 0,
        "hospitals_reused": 0,
        "staff_created": 0,
        "staff_reused": 0,
        "batches_created": 0,
        "batches_reused": 0,
        "snapshots_created": 0,
    }

    hospital_by_code: dict[str, Hospital] = {}
    staff_by_code: dict[str, User] = {}

    for spec in DEMO_HOSPITALS:
        hosp = (
            db.query(Hospital)
            .filter(Hospital.registration_number == spec.registration_number)
            .first()
        )
        if hosp is None:
            hosp = Hospital(
                name=spec.name,
                registration_number=spec.registration_number,
                address=spec.address,
                city=spec.city,
                state=spec.state,
                pincode=spec.pincode,
                latitude=spec.latitude,
                longitude=spec.longitude,
                is_demo=True,
                phone=spec.phone,
                email=spec.email,
                verification_status=HospitalVerificationStatus.VERIFIED.value,
                is_verified=True,
                is_active=True,
                verified_at=ref_now,
            )
            db.add(hosp)
            db.flush()
            counts["hospitals_created"] += 1
        else:
            counts["hospitals_reused"] += 1
        hospital_by_code[spec.code] = hosp

        staff = db.query(User).filter(User.email == spec.staff_email).first()
        if staff is None:
            staff = User(
                full_name=spec.staff_name,
                email=spec.staff_email,
                phone=spec.staff_phone,
                password_hash=pw_hash,
                role=UserRole.HOSPITAL_STAFF.value,
                hospital_id=hosp.id,
                is_active=True,
                is_verified=True,
            )
            db.add(staff)
            db.flush()
            counts["staff_created"] += 1
        else:
            counts["staff_reused"] += 1
        staff_by_code[spec.code] = staff

    existing_batch_codes = {
        row[0].split(":")[0]
        for row in db.query(InventoryAuditLog.reason)
        .filter(InventoryAuditLog.reason.like("DEMO-BATCH-%"))
        .all()
        if row[0]
    }

    for idx, item in enumerate(DEMO_INVENTORY):
        if item.batch_code in existing_batch_codes:
            counts["batches_reused"] += 1
            continue

        hosp = hospital_by_code[item.hospital_code]
        staff = staff_by_code[item.hospital_code]
        expires_at = ref_now + timedelta(days=item.expires_in_days)
        batch = BloodInventory(
            hospital_id=hosp.id,
            blood_group=item.blood_group.value,
            component=item.component.value,
            units_total=item.units_total,
            units_reserved=item.units_reserved,
            units_expired=item.units_expired,
            expires_at=expires_at,
            is_archived=False,
            created_by=staff.id,
            updated_by=staff.id,
        )
        db.add(batch)
        db.flush()

        db.add(
            InventoryAuditLog(
                inventory_id=batch.id,
                hospital_id=hosp.id,
                actor_id=staff.id,
                action="CREATE",
                delta_total=item.units_total,
                delta_reserved=item.units_reserved,
                delta_expired=item.units_expired,
                units_total_after=item.units_total,
                units_reserved_after=item.units_reserved,
                units_expired_after=item.units_expired,
                reason=f"{item.batch_code}: {item.note}",
                created_at=ref_now - timedelta(hours=(idx % 12) + 1),
            )
        )
        counts["batches_created"] += 1

    db.flush()
    central = hospital_by_code["DEMO-HOSP-01"]
    counts["snapshots_created"] += _seed_historical_snapshots(
        db,
        central_hospital_id=central.id,
        today_utc=today_utc,
    )
    today_stats = collect_daily_snapshots(db, snapshot_date=today_utc, now=ref_now)
    counts["snapshots_created"] += today_stats.get("snapshots_created", 0)
    db.commit()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed an isolated cloud PostgreSQL BLOODLINK demo database."
    )
    parser.add_argument(
        "--confirm-cloud-demo",
        action="store_true",
        help="Explicitly confirm seeding the isolated cloud demo database",
    )
    parser.add_argument(
        "--expected-db-host",
        required=True,
        help="Expected hostname (or substring) of the isolated demo Neon database",
    )
    parser.add_argument(
        "--allow-existing-demo",
        action="store_true",
        help="Allow idempotent rerun if target DB already contains only is_demo=True hospitals",
    )
    args = parser.parse_args()

    db_url = os.environ.get("DATABASE_URL", "")
    staff_pw = os.environ.get("DEMO_STAFF_PASSWORD", "")
    host = validate_cloud_demo_target(
        database_url=db_url,
        expected_db_host=args.expected_db_host,
        confirm_flag=args.confirm_cloud_demo,
        confirm_env=os.environ.get("BLOODLINK_CLOUD_DEMO_CONFIRM", ""),
        staff_password=staff_pw,
    )

    with SessionLocal() as db:
        summary = seed_cloud_demo_database(
            db,
            staff_password=staff_pw,
            allow_existing_demo=args.allow_existing_demo,
        )

    print(f"Cloud demo DB seeded safely on host: {host}")
    print("Summary:", summary)


if __name__ == "__main__":
    main()
