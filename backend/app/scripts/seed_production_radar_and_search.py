"""Idempotent PostgreSQL production seeder for Blood Radar (160) and Find Blood (50).

Seeds ONLY simulated demo facilities (`is_demo=True`) into the verified Neon
PostgreSQL production database:
- 160 unique Blood Radar facilities (`DEMO-RADAR-001` .. `DEMO-RADAR-160`), 20 per blood group
- 5 Find Blood demo facilities (`DEMO-FIND-HOSP-01` .. `DEMO-FIND-HOSP-05`)
- 50 eligible Find Blood stock records (`DEMO-FIND-001` .. `DEMO-FIND-050`) across all 8 groups
- 2 intentionally ineligible records (1 expired, 1 fully reserved) excluded from search

Safety guarantees:
- Refuses SQLite or any unexpected database hostname (expects `ep-noisy-unit-bi8a7vre`).
- Creates ZERO user, patient, donor, or staff accounts.
- Never modifies or deletes existing hospitals, inventory, or users.
- Idempotent: checks registration_number, email, and audit reason before inserting.
- Single transaction with rollback on any error.

Usage:
    $env:ENVIRONMENT="production"
    $env:SECRET_KEY="<32+-char-temp-secret>"
    $env:DATABASE_URL="postgresql://..."
    python -m app.scripts.seed_production_radar_and_search --confirm-production
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import BloodComponent, BloodGroup, HospitalVerificationStatus
from app.database import SessionLocal
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory, InventoryAuditLog

EXPECTED_NEON_HOST_PREFIX = "ep-noisy-unit-bi8a7vre"

KARNATAKA_CITIES: tuple[tuple[str, float, float, str, str], ...] = (
    ("Bengaluru", 12.9716, 77.5946, "560001", "Bengaluru Urban"),
    ("Mysuru", 12.2958, 76.6394, "570001", "Mysuru"),
    ("Mangaluru", 12.9141, 74.8560, "575001", "Dakshina Kannada"),
    ("Hubballi", 15.3647, 75.1240, "580020", "Dharwad"),
    ("Dharwad", 15.4589, 75.0078, "580001", "Dharwad"),
    ("Belagavi", 15.8497, 74.4977, "590001", "Belagavi"),
    ("Kalaburagi", 17.3297, 76.8343, "585101", "Kalaburagi"),
    ("Davanagere", 14.4644, 75.9218, "577001", "Davanagere"),
    ("Shivamogga", 13.9299, 75.5681, "577201", "Shivamogga"),
    ("Tumakuru", 13.3379, 77.1173, "572101", "Tumakuru"),
    ("Ballari", 15.1394, 76.9214, "583101", "Ballari"),
    ("Vijayapura", 16.8302, 75.7100, "586101", "Vijayapura"),
    ("Udupi", 13.3409, 74.7421, "576101", "Udupi"),
    ("Hassan", 13.0072, 76.0962, "573201", "Hassan"),
    ("Mandya", 12.5218, 76.8951, "571401", "Mandya"),
    ("Raichur", 16.2120, 77.3439, "584101", "Raichur"),
    ("Bidar", 17.9104, 77.5199, "585401", "Bidar"),
    ("Chitradurga", 14.2251, 76.3980, "577501", "Chitradurga"),
    ("Kolar", 13.1362, 78.1291, "563101", "Kolar"),
    ("Chikkamagaluru", 13.3161, 75.7720, "577101", "Chikkamagaluru"),
)

CITY_OFFSETS: tuple[tuple[float, float, str], ...] = (
    (0.012, 0.014, "Central Sector"),
    (-0.014, 0.018, "East Extension"),
    (0.018, -0.015, "North Block"),
    (-0.016, -0.012, "South Campus"),
    (0.025, 0.008, "Medical Enclave"),
    (-0.009, 0.026, "Civil Lines"),
    (0.007, -0.025, "Ring Road"),
    (-0.024, -0.009, "District Hub"),
)

RADAR_BLOOD_GROUPS: tuple[BloodGroup, ...] = (
    BloodGroup.O_POS,
    BloodGroup.O_NEG,
    BloodGroup.A_POS,
    BloodGroup.A_NEG,
    BloodGroup.B_POS,
    BloodGroup.B_NEG,
    BloodGroup.AB_POS,
    BloodGroup.AB_NEG,
)

COMPONENTS_ROTATION: tuple[BloodComponent, ...] = (
    BloodComponent.PRBC,
    BloodComponent.WHOLE_BLOOD,
    BloodComponent.PLATELETS,
    BloodComponent.FFP,
)


def _radar_stock_profile(city_idx: int, group_idx: int) -> tuple[int, int, int, int]:
    """Return (units_total, units_reserved, units_expired, expires_in_days)."""
    slot = (city_idx + group_idx * 3) % 20
    if slot < 8:
        avail = 10 + ((city_idx + group_idx) % 13)
        reserved = 1 if slot % 2 == 0 else 0
        return avail + reserved, reserved, 0, 18 + (slot * 2)
    if slot < 13:
        avail = 4 + ((city_idx + group_idx) % 5)
        reserved = 1 if slot == 10 else 0
        return avail + reserved, reserved, 0, 12 + slot
    if slot < 17:
        avail = 1 + ((city_idx + group_idx) % 3)
        return avail, 0, 0, 6 + (slot - 13) * 2
    return 4, 4, 0, 14

PROD_FIND_HOSPITALS: tuple[tuple[str, str, str, str, str, float, float, str], ...] = (
    (
        "DEMO-FIND-HOSP-01",
        "BLOODLINK Sahyadri Memorial Blood Centre",
        "140 Gandhi Bazaar Main Road",
        "Shivamogga",
        "577201",
        13.9325,
        75.5712,
        "9200000301",
    ),
    (
        "DEMO-FIND-HOSP-02",
        "BLOODLINK Malaprabha Medical Blood Bank",
        "220 College Road, Tilakwadi",
        "Belagavi",
        "590001",
        15.8452,
        74.5015,
        "9200000302",
    ),
    (
        "DEMO-FIND-HOSP-03",
        "BLOODLINK Siddaganga Regional Blood Unit",
        "310 B.H. Road, Ashok Nagar",
        "Tumakuru",
        "572101",
        13.3412,
        77.1210,
        "9200000303",
    ),
    (
        "DEMO-FIND-HOSP-04",
        "BLOODLINK Karavali Coastal Blood Bank",
        "450 Manipal Highway, Kadiyali",
        "Udupi",
        "576101",
        13.3445,
        74.7495,
        "9200000304",
    ),
    (
        "DEMO-FIND-HOSP-05",
        "BLOODLINK Cauvery Heritage Blood Centre",
        "510 Irwin Road, Lashkar Mohalla",
        "Mysuru",
        "570001",
        12.3112,
        76.6524,
        "9200000305",
    ),
)

# 50 eligible Find Blood stock records distributed across 5 hospitals (10 unique
# (hospital, blood_group, component) pairs each) + 2 excluded records.
# Distribution across blood groups:
# O+: 8, O-: 6, A+: 8, A-: 5, B+: 8, B-: 5, AB+: 5, AB-: 5 (Total = 50)
PROD_FIND_BATCH_SPECS: tuple[
    tuple[str, int, BloodGroup, BloodComponent, int, int, int, int], ...
] = (
    # Hospital 1 (10 eligible)
    ("DEMO-FIND-001", 0, BloodGroup.O_POS, BloodComponent.PRBC, 18, 2, 0, 26),
    ("DEMO-FIND-002", 0, BloodGroup.O_NEG, BloodComponent.PRBC, 3, 1, 0, 14),
    ("DEMO-FIND-003", 0, BloodGroup.A_POS, BloodComponent.WHOLE_BLOOD, 8, 0, 0, 21),
    ("DEMO-FIND-004", 0, BloodGroup.A_NEG, BloodComponent.PRBC, 12, 0, 0, 24),
    ("DEMO-FIND-005", 0, BloodGroup.B_POS, BloodComponent.PRBC, 6, 1, 0, 18),
    ("DEMO-FIND-006", 0, BloodGroup.B_NEG, BloodComponent.FFP, 2, 0, 0, 32),
    ("DEMO-FIND-007", 0, BloodGroup.AB_POS, BloodComponent.PRBC, 14, 1, 0, 23),
    ("DEMO-FIND-008", 0, BloodGroup.AB_NEG, BloodComponent.PRBC, 3, 0, 0, 12),
    ("DEMO-FIND-009", 0, BloodGroup.O_POS, BloodComponent.FFP, 9, 0, 0, 30),
    ("DEMO-FIND-010", 0, BloodGroup.A_POS, BloodComponent.PLATELETS, 2, 0, 0, 5),
    # Hospital 2 (10 eligible)
    ("DEMO-FIND-011", 1, BloodGroup.O_POS, BloodComponent.WHOLE_BLOOD, 15, 0, 0, 20),
    ("DEMO-FIND-012", 1, BloodGroup.O_NEG, BloodComponent.WHOLE_BLOOD, 6, 0, 0, 15),
    ("DEMO-FIND-013", 1, BloodGroup.A_POS, BloodComponent.PRBC, 14, 2, 0, 25),
    ("DEMO-FIND-014", 1, BloodGroup.A_NEG, BloodComponent.WHOLE_BLOOD, 5, 0, 0, 13),
    ("DEMO-FIND-015", 1, BloodGroup.B_POS, BloodComponent.WHOLE_BLOOD, 11, 0, 0, 27),
    ("DEMO-FIND-016", 1, BloodGroup.B_NEG, BloodComponent.PRBC, 4, 0, 0, 19),
    ("DEMO-FIND-017", 1, BloodGroup.AB_POS, BloodComponent.FFP, 7, 0, 0, 28),
    ("DEMO-FIND-018", 1, BloodGroup.AB_NEG, BloodComponent.WHOLE_BLOOD, 2, 0, 0, 16),
    ("DEMO-FIND-019", 1, BloodGroup.B_POS, BloodComponent.FFP, 8, 0, 0, 31),
    ("DEMO-FIND-020", 1, BloodGroup.O_POS, BloodComponent.PLATELETS, 7, 0, 0, 6),
    # Hospital 3 (10 eligible)
    ("DEMO-FIND-021", 2, BloodGroup.O_POS, BloodComponent.PRBC, 20, 3, 0, 29),
    ("DEMO-FIND-022", 2, BloodGroup.O_NEG, BloodComponent.PRBC, 8, 1, 0, 17),
    ("DEMO-FIND-023", 2, BloodGroup.A_POS, BloodComponent.FFP, 10, 0, 0, 24),
    ("DEMO-FIND-024", 2, BloodGroup.A_NEG, BloodComponent.FFP, 7, 0, 0, 34),
    ("DEMO-FIND-025", 2, BloodGroup.B_POS, BloodComponent.PRBC, 13, 0, 0, 22),
    ("DEMO-FIND-026", 2, BloodGroup.B_NEG, BloodComponent.WHOLE_BLOOD, 2, 0, 0, 10),
    ("DEMO-FIND-027", 2, BloodGroup.AB_POS, BloodComponent.PLATELETS, 6, 0, 0, 4),
    ("DEMO-FIND-028", 2, BloodGroup.AB_NEG, BloodComponent.PRBC, 4, 0, 0, 14),
    ("DEMO-FIND-029", 2, BloodGroup.A_POS, BloodComponent.WHOLE_BLOOD, 16, 0, 0, 26),
    ("DEMO-FIND-030", 2, BloodGroup.O_NEG, BloodComponent.FFP, 5, 0, 0, 28),
    # Hospital 4 (10 eligible)
    ("DEMO-FIND-031", 3, BloodGroup.O_POS, BloodComponent.FFP, 12, 0, 0, 33),
    ("DEMO-FIND-032", 3, BloodGroup.O_NEG, BloodComponent.PRBC, 5, 0, 0, 18),
    ("DEMO-FIND-033", 3, BloodGroup.A_POS, BloodComponent.PRBC, 17, 1, 0, 25),
    ("DEMO-FIND-034", 3, BloodGroup.A_NEG, BloodComponent.PRBC, 3, 0, 0, 11),
    ("DEMO-FIND-035", 3, BloodGroup.B_POS, BloodComponent.PLATELETS, 9, 0, 0, 5),
    ("DEMO-FIND-036", 3, BloodGroup.B_NEG, BloodComponent.PRBC, 6, 0, 0, 20),
    ("DEMO-FIND-037", 3, BloodGroup.AB_POS, BloodComponent.WHOLE_BLOOD, 10, 0, 0, 21),
    ("DEMO-FIND-038", 3, BloodGroup.AB_NEG, BloodComponent.FFP, 5, 0, 0, 30),
    ("DEMO-FIND-039", 3, BloodGroup.B_POS, BloodComponent.WHOLE_BLOOD, 14, 0, 0, 24),
    ("DEMO-FIND-040", 3, BloodGroup.O_POS, BloodComponent.WHOLE_BLOOD, 9, 0, 0, 16),
    # Hospital 5 (10 eligible)
    ("DEMO-FIND-041", 4, BloodGroup.O_POS, BloodComponent.PRBC, 13, 1, 0, 22),
    ("DEMO-FIND-042", 4, BloodGroup.O_NEG, BloodComponent.FFP, 3, 0, 0, 27),
    ("DEMO-FIND-043", 4, BloodGroup.A_POS, BloodComponent.PRBC, 11, 0, 0, 20),
    ("DEMO-FIND-044", 4, BloodGroup.A_NEG, BloodComponent.PRBC, 4, 0, 0, 13),
    ("DEMO-FIND-045", 4, BloodGroup.B_POS, BloodComponent.PRBC, 8, 0, 0, 17),
    ("DEMO-FIND-046", 4, BloodGroup.B_NEG, BloodComponent.PRBC, 5, 0, 0, 29),
    ("DEMO-FIND-047", 4, BloodGroup.AB_POS, BloodComponent.PRBC, 11, 0, 0, 23),
    ("DEMO-FIND-048", 4, BloodGroup.AB_NEG, BloodComponent.PRBC, 6, 0, 0, 19),
    ("DEMO-FIND-049", 4, BloodGroup.A_POS, BloodComponent.FFP, 7, 0, 0, 31),
    ("DEMO-FIND-050", 4, BloodGroup.B_POS, BloodComponent.FFP, 12, 0, 0, 35),
    # 2 intentionally ineligible batches (expired + fully reserved) — excluded from Find Blood
    ("DEMO-FIND-EXP-01", 0, BloodGroup.AB_POS, BloodComponent.WHOLE_BLOOD, 6, 0, 6, -3),
    ("DEMO-FIND-RES-01", 1, BloodGroup.O_POS, BloodComponent.PLATELETS, 5, 5, 0, 5),
)


def assert_production_neon_target(database_url: str) -> str:
    """Verify DATABASE_URL targets PostgreSQL on the expected Neon production host."""
    if not database_url.startswith("postgresql"):
        raise SystemExit(
            "REFUSED: Production seeder requires PostgreSQL DATABASE_URL (refusing SQLite)."
        )
    parsed = urlparse(database_url)
    host = parsed.hostname or ""
    if EXPECTED_NEON_HOST_PREFIX not in host:
        raise SystemExit(
            f"REFUSED: Database host '{host}' does not match expected Neon host "
            f"'{EXPECTED_NEON_HOST_PREFIX}'."
        )
    return host


def seed_production_radar_and_search(db: Session) -> dict[str, int]:
    """Idempotently seed 160 Blood Radar facilities and 50 Find Blood stock records."""
    now = datetime.now(timezone.utc)
    radar_banks_created = 0
    radar_batches_created = 0
    find_hospitals_created = 0
    find_batches_created = 0

    # 1. Seed 160 Blood Radar facilities (20 per blood group x 8 groups)
    seq = 0
    for group_idx, bg in enumerate(RADAR_BLOOD_GROUPS):
        d_lat, d_lon, sector_label = CITY_OFFSETS[group_idx]
        for city_idx, (city, base_lat, base_lon, pincode, district) in enumerate(
            KARNATAKA_CITIES
        ):
            seq += 1
            reg_no = f"DEMO-RADAR-{seq:03d}"
            email = f"radar.{seq:03d}@demo.bloodlink.org"
            hosp = (
                db.query(Hospital)
                .filter(
                    (Hospital.registration_number == reg_no)
                    | (Hospital.email == email)
                )
                .first()
            )
            if hosp is None:
                hosp = Hospital(
                    name=f"{city} {sector_label} Blood Bank ({bg.value})",
                    registration_number=reg_no,
                    address=f"{100 + seq} {sector_label}, {district} District [SIMULATED DEMO DATA]",
                    city=city,
                    state="Karnataka",
                    pincode=pincode,
                    latitude=round(base_lat + d_lat, 5),
                    longitude=round(base_lon + d_lon, 5),
                    is_demo=True,
                    phone=f"91{seq:08d}",
                    email=email,
                    verification_status=HospitalVerificationStatus.VERIFIED.value,
                    is_verified=True,
                    is_active=True,
                )
                db.add(hosp)
                db.flush()
                radar_banks_created += 1

            existing_batch = (
                db.query(BloodInventory)
                .filter(BloodInventory.hospital_id == hosp.id)
                .first()
            )
            if existing_batch is None:
                component = COMPONENTS_ROTATION[
                    (city_idx + group_idx) % len(COMPONENTS_ROTATION)
                ]
                u_tot, u_res, u_exp, exp_days = _radar_stock_profile(city_idx, group_idx)
                batch = BloodInventory(
                    hospital_id=hosp.id,
                    blood_group=bg.value,
                    component=component.value,
                    units_total=u_tot,
                    units_reserved=u_res,
                    units_expired=u_exp,
                    expires_at=now + timedelta(days=exp_days),
                    is_archived=False,
                    updated_at=now - timedelta(hours=(seq % 48)),
                )
                db.add(batch)
                db.flush()
                db.add(
                    InventoryAuditLog(
                        inventory_id=batch.id,
                        hospital_id=hosp.id,
                        action="CREATE",
                        delta_total=u_tot,
                        delta_reserved=u_res,
                        delta_expired=u_exp,
                        units_total_after=u_tot,
                        units_reserved_after=u_res,
                        units_expired_after=u_exp,
                        reason=f"{reg_no}: Simulated Blood Radar bank inventory",
                    )
                )
                radar_batches_created += 1

    # 2. Seed 5 Find Blood facilities + 50 eligible (+ 2 excluded) stock records
    find_hospitals: list[Hospital] = []
    for reg_no, name, address, city, pincode, lat, lon, phone in PROD_FIND_HOSPITALS:
        email = f"{reg_no.lower()}@demo.bloodlink.org"
        hosp = (
            db.query(Hospital)
            .filter(
                (Hospital.registration_number == reg_no) | (Hospital.email == email)
            )
            .first()
        )
        if hosp is None:
            hosp = Hospital(
                name=name,
                registration_number=reg_no,
                address=f"{address} [SIMULATED DEMO DATA]",
                city=city,
                state="Karnataka",
                pincode=pincode,
                latitude=lat,
                longitude=lon,
                is_demo=True,
                phone=phone,
                email=email,
                verification_status=HospitalVerificationStatus.VERIFIED.value,
                is_verified=True,
                is_active=True,
            )
            db.add(hosp)
            db.flush()
            find_hospitals_created += 1
        find_hospitals.append(hosp)

    for idx, (code, hosp_idx, bg, comp, u_tot, u_res, u_exp, exp_days) in enumerate(
        PROD_FIND_BATCH_SPECS
    ):
        existing_log = (
            db.query(InventoryAuditLog)
            .filter(InventoryAuditLog.reason.like(f"{code}:%"))
            .first()
        )
        if existing_log is not None:
            continue
        hosp = find_hospitals[hosp_idx]
        batch = BloodInventory(
            hospital_id=hosp.id,
            blood_group=bg.value,
            component=comp.value,
            units_total=u_tot,
            units_reserved=u_res,
            units_expired=u_exp,
            expires_at=now + timedelta(days=exp_days),
            is_archived=False,
            updated_at=now - timedelta(hours=idx),
        )
        db.add(batch)
        db.flush()
        db.add(
            InventoryAuditLog(
                inventory_id=batch.id,
                hospital_id=hosp.id,
                action="CREATE",
                delta_total=u_tot,
                delta_reserved=u_res,
                delta_expired=u_exp,
                units_total_after=u_tot,
                units_reserved_after=u_res,
                units_expired_after=u_exp,
                reason=f"{code}: Simulated Find Blood stock record",
            )
        )
        find_batches_created += 1

    db.commit()
    return {
        "radar_banks_created": radar_banks_created,
        "radar_batches_created": radar_batches_created,
        "find_hospitals_created": find_hospitals_created,
        "find_batches_created": find_batches_created,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Idempotently seed 160 Blood Radar + 50 Find Blood simulated records in Neon production."
    )
    parser.add_argument(
        "--confirm-production",
        action="store_true",
        help="Confirm seeding simulated radar/search records into Neon production.",
    )
    args = parser.parse_args()
    if not args.confirm_production:
        print("Refused: pass --confirm-production to execute.")
        return 1

    host = assert_production_neon_target(settings.DATABASE_URL)
    print(f"Verified PostgreSQL host: {host}")

    db = SessionLocal()
    try:
        db_name = db.execute(text("SELECT current_database()")).scalar()
        existing_hospitals = db.query(Hospital).count()
        existing_batches = db.query(BloodInventory).count()
        print(
            f"Pre-seed state: database={db_name}, hospitals={existing_hospitals}, inventory_batches={existing_batches}"
        )
        summary = seed_production_radar_and_search(db)
        after_hospitals = db.query(Hospital).count()
        after_batches = db.query(BloodInventory).count()
        print("Seeding complete:")
        for k, v in summary.items():
            print(f"  - {k}: {v}")
        print(
            f"Post-seed state: hospitals={after_hospitals}, inventory_batches={after_batches}"
        )
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
