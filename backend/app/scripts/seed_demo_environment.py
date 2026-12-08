"""Isolated, repeatable demo environment seeder for BLOODLINK.

Creates and seeds `backend/bloodlink_demo.db` ONLY — never touches
`backend/bloodlink.db` or any PostgreSQL/Neon production database.

Usage:
    python -m app.scripts.seed_demo_environment --demo
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys
from typing import Optional

from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.constants import (
    BloodComponent,
    BloodGroup,
    HospitalVerificationStatus,
    UserRole,
)
from app.core.security import hash_password
from app.models.hospital import Hospital
from app.models.inventory import (
    BloodInventory,
    InventoryAuditLog,
    InventoryDailySnapshot,
)
from app.models.user import User
from app.services.snapshot_service import collect_daily_snapshots


BACKEND_DIR = Path(__file__).resolve().parents[2]
DEMO_DB_PATH = BACKEND_DIR / "bloodlink_demo.db"
DEMO_DATABASE_URL = f"sqlite:///{DEMO_DB_PATH.as_posix()}"


@dataclass(frozen=True)
class DemoHospitalSpec:
    code: str
    name: str
    registration_number: str
    address: str
    city: str
    state: str
    pincode: str
    latitude: float
    longitude: float
    phone: str
    email: str
    staff_email: str
    staff_name: str
    staff_phone: str


@dataclass(frozen=True)
class DemoInventorySpec:
    batch_code: str
    hospital_code: str
    blood_group: BloodGroup
    component: BloodComponent
    units_total: int
    units_reserved: int
    units_expired: int
    expires_in_days: int
    note: str


DEMO_HOSPITALS: tuple[DemoHospitalSpec, ...] = (
    DemoHospitalSpec(
        code="DEMO-HOSP-01",
        name="BLOODLINK Central Medical Hospital",
        registration_number="DEMO-REG-001",
        address="100 Demo Health Avenue, Central District",
        city="Bengaluru",
        state="Karnataka",
        pincode="560001",
        latitude=12.9716,
        longitude=77.5946,
        phone="9000000101",
        email="central.demo@bloodlink.org",
        staff_email="staff1@demo.bloodlink.org",
        staff_name="Demo Staff — Central",
        staff_phone="9000000201",
    ),
    DemoHospitalSpec(
        code="DEMO-HOSP-02",
        name="BLOODLINK City General Hospital",
        registration_number="DEMO-REG-002",
        address="200 Demo Civic Road, West Wing",
        city="Mysuru",
        state="Karnataka",
        pincode="570001",
        latitude=12.2958,
        longitude=76.6394,
        phone="9000000102",
        email="city.demo@bloodlink.org",
        staff_email="staff2@demo.bloodlink.org",
        staff_name="Demo Staff — City General",
        staff_phone="9000000202",
    ),
    DemoHospitalSpec(
        code="DEMO-HOSP-03",
        name="BLOODLINK Emergency Care Centre",
        registration_number="DEMO-REG-003",
        address="300 Demo Trauma Corridor, North Sector",
        city="Hubballi",
        state="Karnataka",
        pincode="580020",
        latitude=15.3647,
        longitude=75.1240,
        phone="9000000103",
        email="emergency.demo@bloodlink.org",
        staff_email="staff3@demo.bloodlink.org",
        staff_name="Demo Staff — Emergency",
        staff_phone="9000000203",
    ),
    DemoHospitalSpec(
        code="DEMO-HOSP-04",
        name="BLOODLINK Regional Medical Institute",
        registration_number="DEMO-REG-004",
        address="400 Demo Coastal Campus, South Zone",
        city="Mangaluru",
        state="Karnataka",
        pincode="575001",
        latitude=12.9141,
        longitude=74.8560,
        phone="9000000104",
        email="regional.demo@bloodlink.org",
        staff_email="staff4@demo.bloodlink.org",
        staff_name="Demo Staff — Regional",
        staff_phone="9000000204",
    ),
    DemoHospitalSpec(
        code="DEMO-HOSP-05",
        name="BLOODLINK Community Health Hospital",
        registration_number="DEMO-REG-005",
        address="500 Demo Ring Road, East Block",
        city="Davanagere",
        state="Karnataka",
        pincode="577001",
        latitude=14.4644,
        longitude=75.9218,
        phone="9000000105",
        email="community.demo@bloodlink.org",
        staff_email="staff5@demo.bloodlink.org",
        staff_name="Demo Staff — Community",
        staff_phone="9000000205",
    ),
)


# Exactly 40 simulated inventory records across all 8 ABO/Rh blood groups:
# O+: 7, O-: 5, A+: 6, A-: 4, B+: 6, B-: 4, AB+: 4, AB-: 4 (Total = 40)
DEMO_INVENTORY: tuple[DemoInventorySpec, ...] = (
    # --- Hospital 1: BLOODLINK Central Medical Hospital (8 records) ---
    # Includes the 4 Shortage Intelligence demonstration groups (O-, A+, B+, AB-)
    DemoInventorySpec("DEMO-BATCH-001", "DEMO-HOSP-01", BloodGroup.O_NEG, BloodComponent.PRBC, 4, 0, 0, 10, "Central O- PRBC (HIGH shortage scenario)"),
    DemoInventorySpec("DEMO-BATCH-002", "DEMO-HOSP-01", BloodGroup.A_POS, BloodComponent.PRBC, 8, 0, 0, 14, "Central A+ PRBC (MODERATE shortage scenario)"),
    DemoInventorySpec("DEMO-BATCH-003", "DEMO-HOSP-01", BloodGroup.B_POS, BloodComponent.PRBC, 14, 0, 0, 22, "Central B+ PRBC (LOW shortage scenario)"),
    DemoInventorySpec("DEMO-BATCH-004", "DEMO-HOSP-01", BloodGroup.AB_NEG, BloodComponent.PRBC, 3, 0, 3, -2, "Central AB- PRBC expired (INSUFFICIENT_DATA scenario)"),
    DemoInventorySpec("DEMO-BATCH-005", "DEMO-HOSP-01", BloodGroup.O_POS, BloodComponent.PRBC, 18, 2, 0, 28, "Central O+ PRBC reserve"),
    DemoInventorySpec("DEMO-BATCH-006", "DEMO-HOSP-01", BloodGroup.A_NEG, BloodComponent.WHOLE_BLOOD, 5, 0, 0, 5, "Central A- Whole Blood (<=7d expiry)"),
    DemoInventorySpec("DEMO-BATCH-007", "DEMO-HOSP-01", BloodGroup.B_NEG, BloodComponent.FFP, 6, 0, 0, 32, "Central B- FFP"),
    DemoInventorySpec("DEMO-BATCH-008", "DEMO-HOSP-01", BloodGroup.AB_POS, BloodComponent.PLATELETS, 7, 0, 0, 3, "Central AB+ Platelets (<=7d expiry)"),

    # --- Hospital 2: BLOODLINK City General Hospital (8 records) ---
    DemoInventorySpec("DEMO-BATCH-009", "DEMO-HOSP-02", BloodGroup.O_POS, BloodComponent.PRBC, 15, 0, 0, 19, "City O+ PRBC"),
    DemoInventorySpec("DEMO-BATCH-010", "DEMO-HOSP-02", BloodGroup.O_POS, BloodComponent.WHOLE_BLOOD, 11, 1, 0, 6, "City O+ Whole Blood (<=7d expiry)"),
    DemoInventorySpec("DEMO-BATCH-011", "DEMO-HOSP-02", BloodGroup.O_NEG, BloodComponent.WHOLE_BLOOD, 6, 0, 0, 12, "City O- Whole Blood"),
    DemoInventorySpec("DEMO-BATCH-012", "DEMO-HOSP-02", BloodGroup.A_POS, BloodComponent.WHOLE_BLOOD, 16, 0, 0, 29, "City A+ Whole Blood"),
    DemoInventorySpec("DEMO-BATCH-013", "DEMO-HOSP-02", BloodGroup.A_NEG, BloodComponent.PRBC, 3, 0, 0, 9, "City A- PRBC"),
    DemoInventorySpec("DEMO-BATCH-014", "DEMO-HOSP-02", BloodGroup.B_POS, BloodComponent.PLATELETS, 9, 0, 0, 4, "City B+ Platelets (<=7d expiry)"),
    DemoInventorySpec("DEMO-BATCH-015", "DEMO-HOSP-02", BloodGroup.B_NEG, BloodComponent.PRBC, 4, 0, 0, 17, "City B- PRBC"),
    DemoInventorySpec("DEMO-BATCH-016", "DEMO-HOSP-02", BloodGroup.AB_POS, BloodComponent.PRBC, 9, 0, 0, 26, "City AB+ PRBC"),

    # --- Hospital 3: BLOODLINK Emergency Care Centre (8 records) ---
    DemoInventorySpec("DEMO-BATCH-017", "DEMO-HOSP-03", BloodGroup.O_POS, BloodComponent.PRBC, 20, 3, 0, 31, "Emergency O+ PRBC"),
    DemoInventorySpec("DEMO-BATCH-018", "DEMO-HOSP-03", BloodGroup.O_NEG, BloodComponent.PRBC, 8, 1, 0, 15, "Emergency O- PRBC"),
    DemoInventorySpec("DEMO-BATCH-019", "DEMO-HOSP-03", BloodGroup.A_POS, BloodComponent.PLATELETS, 7, 0, 0, 2, "Emergency A+ Platelets (<=7d expiry)"),
    DemoInventorySpec("DEMO-BATCH-020", "DEMO-HOSP-03", BloodGroup.A_NEG, BloodComponent.FFP, 7, 0, 0, 35, "Emergency A- FFP"),
    DemoInventorySpec("DEMO-BATCH-021", "DEMO-HOSP-03", BloodGroup.B_POS, BloodComponent.PRBC, 12, 0, 0, 21, "Emergency B+ PRBC"),
    DemoInventorySpec("DEMO-BATCH-022", "DEMO-HOSP-03", BloodGroup.B_NEG, BloodComponent.WHOLE_BLOOD, 2, 0, 0, 6, "Emergency B- Whole Blood (<=7d expiry)"),
    DemoInventorySpec("DEMO-BATCH-023", "DEMO-HOSP-03", BloodGroup.AB_POS, BloodComponent.FFP, 5, 0, 0, 24, "Emergency AB+ FFP"),
    DemoInventorySpec("DEMO-BATCH-024", "DEMO-HOSP-03", BloodGroup.AB_NEG, BloodComponent.PRBC, 4, 0, 0, 11, "Emergency AB- PRBC"),

    # --- Hospital 4: BLOODLINK Regional Medical Institute (8 records) ---
    DemoInventorySpec("DEMO-BATCH-025", "DEMO-HOSP-04", BloodGroup.O_POS, BloodComponent.FFP, 13, 0, 0, 36, "Regional O+ FFP"),
    DemoInventorySpec("DEMO-BATCH-026", "DEMO-HOSP-04", BloodGroup.O_POS, BloodComponent.PLATELETS, 8, 0, 0, 5, "Regional O+ Platelets (<=7d expiry)"),
    DemoInventorySpec("DEMO-BATCH-027", "DEMO-HOSP-04", BloodGroup.O_NEG, BloodComponent.PRBC, 5, 0, 0, 18, "Regional O- PRBC"),
    DemoInventorySpec("DEMO-BATCH-028", "DEMO-HOSP-04", BloodGroup.A_POS, BloodComponent.PRBC, 18, 2, 0, 27, "Regional A+ PRBC"),
    DemoInventorySpec("DEMO-BATCH-029", "DEMO-HOSP-04", BloodGroup.A_POS, BloodComponent.FFP, 10, 0, 0, 13, "Regional A+ FFP"),
    DemoInventorySpec("DEMO-BATCH-030", "DEMO-HOSP-04", BloodGroup.B_POS, BloodComponent.WHOLE_BLOOD, 16, 0, 0, 25, "Regional B+ Whole Blood"),
    DemoInventorySpec("DEMO-BATCH-031", "DEMO-HOSP-04", BloodGroup.B_POS, BloodComponent.FFP, 7, 0, 0, 30, "Regional B+ FFP"),
    DemoInventorySpec("DEMO-BATCH-032", "DEMO-HOSP-04", BloodGroup.AB_NEG, BloodComponent.WHOLE_BLOOD, 2, 0, 0, 16, "Regional AB- Whole Blood"),

    # --- Hospital 5: BLOODLINK Community Health Hospital (8 records) ---
    DemoInventorySpec("DEMO-BATCH-033", "DEMO-HOSP-05", BloodGroup.O_POS, BloodComponent.WHOLE_BLOOD, 9, 0, 0, 10, "Community O+ Whole Blood"),
    DemoInventorySpec("DEMO-BATCH-034", "DEMO-HOSP-05", BloodGroup.O_NEG, BloodComponent.FFP, 3, 0, 0, 23, "Community O- FFP"),
    DemoInventorySpec("DEMO-BATCH-035", "DEMO-HOSP-05", BloodGroup.A_POS, BloodComponent.PRBC, 11, 0, 0, 20, "Community A+ PRBC"),
    DemoInventorySpec("DEMO-BATCH-036", "DEMO-HOSP-05", BloodGroup.A_NEG, BloodComponent.PRBC, 4, 0, 0, 12, "Community A- PRBC"),
    DemoInventorySpec("DEMO-BATCH-037", "DEMO-HOSP-05", BloodGroup.B_POS, BloodComponent.PRBC, 8, 0, 0, 8, "Community B+ PRBC"),
    DemoInventorySpec("DEMO-BATCH-038", "DEMO-HOSP-05", BloodGroup.B_NEG, BloodComponent.PRBC, 5, 0, 0, 29, "Community B- PRBC"),
    DemoInventorySpec("DEMO-BATCH-039", "DEMO-HOSP-05", BloodGroup.AB_POS, BloodComponent.WHOLE_BLOOD, 10, 0, 0, 19, "Community AB+ Whole Blood"),
    DemoInventorySpec("DEMO-BATCH-040", "DEMO-HOSP-05", BloodGroup.AB_NEG, BloodComponent.FFP, 5, 0, 2, -1, "Community AB- FFP partially expired"),
)


def assert_isolated_demo_target() -> None:
    """Refuse to run if DATABASE_URL points to PostgreSQL, Neon, or bloodlink.db."""
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        lowered = env_url.lower()
        if (
            lowered.startswith("postgres")
            or "neon.tech" in lowered
            or "bloodlink.db" in lowered
            or not lowered.startswith("sqlite:///")
            or "bloodlink_demo.db" not in lowered
        ):
            raise SystemExit(
                "REFUSED: seed_demo_environment only runs against isolated "
                f"sqlite:///{DEMO_DB_PATH.as_posix()} (got unsafe DATABASE_URL)."
            )


def init_demo_schema() -> None:
    """Initialize backend/bloodlink_demo.db schema via Alembic migrations."""
    env = os.environ.copy()
    env["DATABASE_URL"] = DEMO_DATABASE_URL
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        env=env,
        check=True,
    )


def create_demo_session() -> Session:
    """Build an isolated SQLAlchemy Session bound strictly to bloodlink_demo.db."""
    engine = create_engine(
        DEMO_DATABASE_URL,
        connect_args={"check_same_thread": False, "timeout": 15},
        pool_pre_ping=True,
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return SessionFactory()


def _seed_historical_snapshots(
    db: Session,
    *,
    central_hospital_id: int,
    today_utc: date,
) -> int:
    """Seed deterministic 20-day historical snapshots for Central Hospital.

    Combined with today's `collect_daily_snapshots` run, this gives 21 days
    of history (`LOW_HISTORY` confidence >= 14 days) for O-, A+, and B+, while
    leaving AB- with only 3 snapshots (`INSUFFICIENT_HISTORY`).
    """
    created = 0
    existing = {
        (s.hospital_id, s.blood_group, s.component, s.snapshot_date)
        for s in db.query(InventoryDailySnapshot)
        .filter(InventoryDailySnapshot.hospital_id == central_hospital_id)
        .all()
    }

    # 20 prior days (today - 20 .. today - 1) for O- (HIGH), A+ (MODERATE), B+ (LOW)
    for days_ago in range(20, 0, -1):
        snap_date = today_utc - timedelta(days=days_ago)

        # O- PRBC: declining from 28 -> 5, 3 units fulfilled/day in last 7 days
        o_neg_avail = max(4, 4 + int((days_ago - 1) * 1.2))
        o_neg_burn = 3 if days_ago <= 7 else 1

        # A+ PRBC: declining from 22 -> 9, 2 units fulfilled/day in last 7 days
        a_pos_avail = max(8, 8 + int((days_ago - 1) * 0.7))
        a_pos_burn = 2 if days_ago <= 7 else 1

        # B+ PRBC: stable 14-16 units, 1 unit fulfilled/day
        b_pos_avail = 14 + (days_ago % 3)
        b_pos_burn = 1

        specs = [
            (BloodGroup.O_NEG.value, BloodComponent.PRBC.value, o_neg_avail, o_neg_burn),
            (BloodGroup.A_POS.value, BloodComponent.PRBC.value, a_pos_avail, a_pos_burn),
            (BloodGroup.B_POS.value, BloodComponent.PRBC.value, b_pos_avail, b_pos_burn),
        ]
        for bg, comp, avail, burn in specs:
            key = (central_hospital_id, bg, comp, snap_date)
            if key in existing:
                continue
            db.add(
                InventoryDailySnapshot(
                    snapshot_date=snap_date,
                    captured_at=datetime.combine(snap_date, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=23),
                    hospital_id=central_hospital_id,
                    blood_group=bg,
                    component=comp,
                    available_units=avail,
                    reserved_units=0,
                    expiring_72h_units=0,
                    fulfilled_units_day=burn,
                    expired_units_day=0,
                    is_demo=True,
                )
            )
            created += 1

    # Only 2 prior snapshots for AB- PRBC (< 14 days -> INSUFFICIENT_DATA)
    for days_ago in (2, 1):
        snap_date = today_utc - timedelta(days=days_ago)
        key = (central_hospital_id, BloodGroup.AB_NEG.value, BloodComponent.PRBC.value, snap_date)
        if key not in existing:
            db.add(
                InventoryDailySnapshot(
                    snapshot_date=snap_date,
                    captured_at=datetime.combine(snap_date, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=23),
                    hospital_id=central_hospital_id,
                    blood_group=BloodGroup.AB_NEG.value,
                    component=BloodComponent.PRBC.value,
                    available_units=0,
                    reserved_units=0,
                    expiring_72h_units=0,
                    fulfilled_units_day=0,
                    expired_units_day=0,
                    is_demo=True,
                )
            )
            created += 1

    db.flush()
    return created


def seed_demo_database(
    *,
    now: Optional[datetime] = None,
    staff_password: Optional[str] = None,
) -> dict[str, int]:
    """Seed 5 fictional hospitals, 5 staff accounts, 40 batches, and snapshots."""
    ref_now = now or datetime.now(timezone.utc)
    today_utc = ref_now.date()
    demo_pw = staff_password or os.environ.get("DEMO_STAFF_PASSWORD") or "DemoStaff#2026!"
    pw_hash = hash_password(demo_pw)

    db = create_demo_session()
    counts = {
        "hospitals_created": 0,
        "hospitals_reused": 0,
        "staff_created": 0,
        "staff_reused": 0,
        "batches_created": 0,
        "batches_reused": 0,
        "snapshots_created": 0,
    }

    try:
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

        # Collect today's snapshot via the real snapshot service
        today_stats = collect_daily_snapshots(
            db,
            snapshot_date=today_utc,
            now=ref_now,
        )
        counts["snapshots_created"] += today_stats.get("snapshots_created", 0)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    return counts


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed isolated BLOODLINK demo database (backend/bloodlink_demo.db)"
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Explicitly confirm seeding the isolated local demo database",
    )
    args = parser.parse_args()

    if not args.demo and os.environ.get("BLOODLINK_DEMO_MODE") != "1":
        raise SystemExit(
            "Refusing to run without explicit demo mode. Pass --demo or set BLOODLINK_DEMO_MODE=1."
        )

    assert_isolated_demo_target()
    init_demo_schema()
    summary = seed_demo_database()
    print(f"Isolated demo DB ready at: {DEMO_DB_PATH}")
    print("Summary:", summary)


if __name__ == "__main__":
    main()
