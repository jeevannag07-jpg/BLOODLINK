"""Repeatable, non-destructive seeding for 20 geographically grounded Karnataka demo blood banks.

Usage:
    python -m app.scripts.seed_karnataka_demo
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.constants import (
    BloodComponent,
    BloodGroup,
    HospitalVerificationStatus,
    RequestStatus,
    UrgencyLevel,
    UserRole,
)
from app.core.security import hash_password
from app.database import SessionLocal
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory
from app.models.user import User
from app.schemas.auth import StaffAcceptInvitationRequest
from app.schemas.blood_request import BloodRequestCreate, BloodRequestStatusUpdate
from app.schemas.hospital import HospitalRegister, HospitalVerificationUpdate
from app.schemas.inventory import InventoryCreate
from app.services import auth_service, hospital_service, inventory_service, request_service
from app.services.audit_service import record_audit_log


@dataclass(frozen=True)
class DemoBatchSpec:
    blood_group: BloodGroup
    component: BloodComponent
    units_total: int
    units_expired: int
    expires_in_days: float
    age_hours: float
    reason: str
    reserve_units: int = 0


@dataclass(frozen=True)
class DemoFacilitySpec:
    code: str
    name: str
    address: str
    city: str
    pincode: str
    latitude: float
    longitude: float
    verified: bool
    batches: tuple[DemoBatchSpec, ...]


DEMO_FACILITIES: tuple[DemoFacilitySpec, ...] = (
    # --- Davanagere (5) ---
    DemoFacilitySpec(
        code="DEMO-KA-01",
        name="BLOODLINK Demo Blood Bank 01 — Davanagere Central",
        address="PB Road, Near Chigateri Circle, Davanagere",
        city="Davanagere",
        pincode="577001",
        latitude=14.4666,
        longitude=75.9242,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.O_NEG, BloodComponent.PRBC, 10, 0, 25, 2, "DEMO High Confidence O- PRBC"),
            DemoBatchSpec(BloodGroup.O_POS, BloodComponent.PRBC, 14, 0, 30, 4, "DEMO High Confidence O+ PRBC"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-02",
        name="BLOODLINK Demo Blood Bank 02 — Vidyanagar Davanagere",
        address="Vidyanagar Main Road, Davanagere",
        city="Davanagere",
        pincode="577005",
        latitude=14.4365,
        longitude=75.9158,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.A_POS, BloodComponent.PRBC, 12, 0, 22, 3, "DEMO High Confidence A+ PRBC"),
            DemoBatchSpec(BloodGroup.B_POS, BloodComponent.WHOLE_BLOOD, 9, 0, 18, 6, "DEMO High Confidence B+ WB"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-03",
        name="BLOODLINK Demo Blood Bank 03 — PJ Extension Davanagere",
        address="PJ Extension 4th Main, Davanagere",
        city="Davanagere",
        pincode="577002",
        latitude=14.4580,
        longitude=75.9185,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.O_NEG, BloodComponent.PRBC, 6, 0, 15, 36, "DEMO Moderate Confidence Aging O- PRBC"),
            DemoBatchSpec(BloodGroup.A_POS, BloodComponent.PLATELETS, 4, 0, 2, 4, "DEMO Expiring <48h Platelets"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-04",
        name="BLOODLINK Demo Blood Bank 04 — Mandipet Davanagere",
        address="Mandipet Market Road, Davanagere",
        city="Davanagere",
        pincode="577001",
        latitude=14.4720,
        longitude=75.9210,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.B_NEG, BloodComponent.FFP, 5, 0, 45, 96, "DEMO Low Confidence Stale B- FFP"),
            DemoBatchSpec(BloodGroup.O_NEG, BloodComponent.PRBC, 2, 0, 20, 5, "DEMO Partial O- PRBC (2 units)"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-05",
        name="BLOODLINK Demo Blood Bank 05 — Hadadi Road Davanagere (Unverified)",
        address="Hadadi Road, Shamanur, Davanagere",
        city="Davanagere",
        pincode="577004",
        latitude=14.4525,
        longitude=75.9310,
        verified=False,
        batches=(),
    ),
    # --- Harihar (3) ---
    DemoFacilitySpec(
        code="DEMO-KA-06",
        name="BLOODLINK Demo Blood Bank 06 — Harihar Central",
        address="Station Road, Harihar",
        city="Harihar",
        pincode="577601",
        latitude=14.5134,
        longitude=75.8039,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.O_POS, BloodComponent.PRBC, 11, 0, 28, 3, "DEMO High Confidence O+ PRBC"),
            DemoBatchSpec(BloodGroup.AB_POS, BloodComponent.WHOLE_BLOOD, 7, 0, 20, 5, "DEMO High Confidence AB+ WB"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-07",
        name="BLOODLINK Demo Blood Bank 07 — Shimoga Road Harihar",
        address="Shimoga Main Road, Harihar",
        city="Harihar",
        pincode="577601",
        latitude=14.5180,
        longitude=75.8095,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.A_NEG, BloodComponent.PRBC, 4, 0, 14, 42, "DEMO Moderate Confidence Aging A- PRBC"),
            DemoBatchSpec(BloodGroup.O_POS, BloodComponent.FFP, 8, 0, 60, 10, "DEMO High Confidence O+ FFP"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-08",
        name="BLOODLINK Demo Blood Bank 08 — Tungabhadra Bank Harihar",
        address="Tungabhadra River Road, Harihar",
        city="Harihar",
        pincode="577601",
        latitude=14.5090,
        longitude=75.7985,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.B_POS, BloodComponent.PRBC, 3, 3, 10, 20, "DEMO Zero Available (All Expired)"),
        ),
    ),
    # --- Chitradurga (3) ---
    DemoFacilitySpec(
        code="DEMO-KA-09",
        name="BLOODLINK Demo Blood Bank 09 — Chitradurga Central",
        address="BD Road, Chitradurga",
        city="Chitradurga",
        pincode="577501",
        latitude=14.2300,
        longitude=76.4000,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.O_NEG, BloodComponent.WHOLE_BLOOD, 8, 0, 24, 4, "DEMO High Confidence O- WB"),
            DemoBatchSpec(BloodGroup.B_POS, BloodComponent.PRBC, 15, 0, 30, 2, "DEMO High Confidence B+ PRBC"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-10",
        name="BLOODLINK Demo Blood Bank 10 — Fort Road Chitradurga",
        address="Fort Main Road, JCR Extension, Chitradurga",
        city="Chitradurga",
        pincode="577501",
        latitude=14.2245,
        longitude=76.3945,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.AB_NEG, BloodComponent.PRBC, 5, 0, 2, 6, "DEMO Moderate Confidence Expiring <48h AB-"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-11",
        name="BLOODLINK Demo Blood Bank 11 — Turuvanur Road Chitradurga",
        address="Turuvanur Road, Kelagote, Chitradurga",
        city="Chitradurga",
        pincode="577501",
        latitude=14.2360,
        longitude=76.4060,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.O_POS, BloodComponent.FFP, 6, 0, 50, 120, "DEMO Low Confidence Stale O+ FFP"),
        ),
    ),
    # --- Ranebennur (3) ---
    DemoFacilitySpec(
        code="DEMO-KA-12",
        name="BLOODLINK Demo Blood Bank 12 — Ranebennur Central",
        address="Station Road, Ranebennur",
        city="Ranebennur",
        pincode="581115",
        latitude=14.6212,
        longitude=75.6346,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.A_POS, BloodComponent.PRBC, 10, 0, 26, 3, "DEMO High Confidence A+ PRBC"),
            DemoBatchSpec(BloodGroup.O_POS, BloodComponent.WHOLE_BLOOD, 9, 0, 20, 5, "DEMO High Confidence O+ WB"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-13",
        name="BLOODLINK Demo Blood Bank 13 — PB Road North Ranebennur",
        address="PB Road North, Ranebennur",
        city="Ranebennur",
        pincode="581115",
        latitude=14.6265,
        longitude=75.6290,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.B_POS, BloodComponent.PLATELETS, 4, 0, 4, 40, "DEMO Moderate Confidence Aging B+ Platelets"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-14",
        name="BLOODLINK Demo Blood Bank 14 — Halageri Road Ranebennur (Unverified)",
        address="Halageri Road, Ranebennur",
        city="Ranebennur",
        pincode="581115",
        latitude=14.6160,
        longitude=75.6395,
        verified=False,
        batches=(),
    ),
    # --- Honnali (2) ---
    DemoFacilitySpec(
        code="DEMO-KA-15",
        name="BLOODLINK Demo Blood Bank 15 — Honnali Central",
        address="Main Bazaar Road, Honnali",
        city="Honnali",
        pincode="577217",
        latitude=14.2373,
        longitude=75.6496,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.O_POS, BloodComponent.PRBC, 8, 0, 21, 4, "DEMO High Confidence O+ PRBC"),
            DemoBatchSpec(BloodGroup.A_NEG, BloodComponent.FFP, 5, 0, 60, 8, "DEMO High Confidence A- FFP"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-16",
        name="BLOODLINK Demo Blood Bank 16 — Shimoga Road Honnali",
        address="Shimoga-Honnali Highway, Honnali",
        city="Honnali",
        pincode="577217",
        latitude=14.2415,
        longitude=75.6455,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.B_NEG, BloodComponent.WHOLE_BLOOD, 4, 0, 19, 100, "DEMO Low Confidence Stale B- WB"),
        ),
    ),
    # --- Hubballi (4) ---
    DemoFacilitySpec(
        code="DEMO-KA-17",
        name="BLOODLINK Demo Blood Bank 17 — Hubballi Central",
        address="Lamington Road, Hubballi",
        city="Hubballi",
        pincode="580020",
        latitude=15.3478,
        longitude=75.1338,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.O_NEG, BloodComponent.PRBC, 11, 0, 27, 2, "DEMO High Confidence O- PRBC"),
            DemoBatchSpec(BloodGroup.O_POS, BloodComponent.PRBC, 16, 0, 32, 3, "DEMO High Confidence O+ PRBC"),
            DemoBatchSpec(BloodGroup.AB_POS, BloodComponent.PLATELETS, 6, 0, 5, 4, "DEMO High Confidence AB+ Platelets"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-18",
        name="BLOODLINK Demo Blood Bank 18 — Vidyanagar Hubballi",
        address="PB Road, Vidyanagar, Hubballi",
        city="Hubballi",
        pincode="580021",
        latitude=15.3638,
        longitude=75.1276,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.B_POS, BloodComponent.PRBC, 14, 0, 25, 6, "DEMO High Confidence B+ PRBC"),
            DemoBatchSpec(BloodGroup.A_POS, BloodComponent.FFP, 10, 0, 80, 5, "DEMO High Confidence A+ FFP"),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-19",
        name="BLOODLINK Demo Blood Bank 19 — Keshwapur Hubballi",
        address="Kusugal Road, Keshwapur, Hubballi",
        city="Hubballi",
        pincode="580023",
        latitude=15.3611,
        longitude=75.1479,
        verified=True,
        batches=(
            DemoBatchSpec(
                BloodGroup.O_NEG,
                BloodComponent.PRBC,
                6,
                0,
                2,
                12,
                "DEMO Expiring <48h & Partial Reserved O- PRBC",
                reserve_units=2,
            ),
        ),
    ),
    DemoFacilitySpec(
        code="DEMO-KA-20",
        name="BLOODLINK Demo Blood Bank 20 — Gokul Road Hubballi",
        address="Gokul Road Industrial Area, Hubballi",
        city="Hubballi",
        pincode="580030",
        latitude=15.3520,
        longitude=75.0960,
        verified=True,
        batches=(
            DemoBatchSpec(BloodGroup.O_POS, BloodComponent.PRBC, 5, 5, 2, 48, "DEMO Zero Available (All Units Expired)"),
        ),
    ),
)


def _get_or_create_demo_admin(db: Session) -> User:
    email = "demo.admin@example.com"
    admin = db.query(User).filter(User.email == email).first()
    if admin is not None:
        return admin
    admin = User(
        full_name="Demo System Admin",
        email=email,
        phone="9900000001",
        password_hash=hash_password("DemoAdminPass123!"),
        role=UserRole.ADMIN.value,
        is_active=True,
        is_verified=True,
    )
    db.add(admin)
    db.flush()
    record_audit_log(
        db,
        actor=admin,
        action="DEMO_ADMIN_SEEDED",
        entity_type="user",
        entity_id=admin.id,
    )
    db.commit()
    db.refresh(admin)
    return admin


def _get_or_create_demo_patient(db: Session) -> User:
    email = "demo.patient@example.com"
    pat = db.query(User).filter(User.email == email).first()
    if pat is not None:
        return pat
    pat = User(
        full_name="Rohan Kulkarni (Demo)",
        email=email,
        phone="9900000020",
        password_hash=hash_password("DemoPatientPass123!"),
        role=UserRole.PATIENT.value,
        is_active=True,
        is_verified=True,
    )
    db.add(pat)
    db.commit()
    db.refresh(pat)
    return pat


def seed_karnataka_demo_network(db: Session) -> dict[str, int]:
    """Idempotently seed the 20 Karnataka demo facilities, staff, and inventory."""
    admin = _get_or_create_demo_admin(db)
    demo_patient = _get_or_create_demo_patient(db)
    now = datetime.now(timezone.utc)

    created_hospitals = 0
    skipped_hospitals = 0
    created_batches = 0

    for idx, spec in enumerate(DEMO_FACILITIES, start=1):
        existing_hosp: Optional[Hospital] = (
            db.query(Hospital)
            .filter(Hospital.registration_number == spec.code)
            .first()
        )
        if existing_hosp is not None:
            skipped_hospitals += 1
            continue

        hosp_email = f"demo.facility.{idx:02d}@example.com"
        hosp = hospital_service.register_hospital(
            db,
            data=HospitalRegister(
                name=spec.name,
                registration_number=spec.code,
                address=spec.address,
                city=spec.city,
                state="Karnataka",
                pincode=spec.pincode,
                latitude=spec.latitude,
                longitude=spec.longitude,
                is_demo=True,
                phone=f"0819200{idx:04d}",
                email=hosp_email,
            ),
            actor=admin,
        )
        created_hospitals += 1

        if not spec.verified:
            continue

        hospital_service.verify_hospital(
            db,
            admin_user=admin,
            hospital_id=hosp.id,
            data=HospitalVerificationUpdate(
                verification_status="VERIFIED",
                is_active=True,
            ),
        )

        staff_email = f"demo.ka{idx:02d}.staff@example.com"
        staff_user = db.query(User).filter(User.email == staff_email).first()
        if staff_user is None:
            invite = hospital_service.create_staff_invitation(
                db,
                actor=admin,
                hospital_id=hosp.id,
                email=staff_email,
            )
            staff_user = auth_service.accept_staff_invitation(
                db,
                StaffAcceptInvitationRequest(
                    invitation_token=invite.invitation_token,
                    full_name=f"Demo Blood Bank Officer {idx:02d}",
                    phone=f"990010{idx:04d}",
                    password="DemoStaffPass123!",
                ),
            )

        for batch_spec in spec.batches:
            exp_dt = now + timedelta(days=batch_spec.expires_in_days)
            inv = inventory_service.create_inventory(
                db,
                staff_user=staff_user,
                data=InventoryCreate(
                    blood_group=batch_spec.blood_group,
                    component=batch_spec.component,
                    units_total=batch_spec.units_total,
                    units_expired=batch_spec.units_expired,
                    expires_at=exp_dt,
                    reason=batch_spec.reason,
                ),
            )
            created_batches += 1

            # Set realistic age_hours timestamp for freshness/staleness scenarios
            target_ts = now - timedelta(hours=batch_spec.age_hours)
            db.query(BloodInventory).filter(BloodInventory.id == inv.id).update(
                {"updated_at": target_ts}
            )
            db.commit()

            if batch_spec.reserve_units > 0:
                req = request_service.create_blood_request(
                    db,
                    patient_user=demo_patient,
                    data=BloodRequestCreate(
                        hospital_id=hosp.id,
                        blood_group=batch_spec.blood_group,
                        component=batch_spec.component,
                        units_requested=batch_spec.reserve_units,
                        urgency=UrgencyLevel.HIGH,
                        patient_location=f"{spec.city} • {spec.pincode}",
                        required_by=now + timedelta(hours=12),
                        additional_notes="DEMO reservation scenario",
                    ),
                )
                request_service.update_blood_request_status(
                    db,
                    current_user=staff_user,
                    request_id=req.id,
                    data=BloodRequestStatusUpdate(
                        status=RequestStatus.CONFIRMED,
                        reason="DEMO reservation for partial stock scenario",
                    ),
                )

    return {
        "created_hospitals": created_hospitals,
        "skipped_hospitals": skipped_hospitals,
        "created_batches": created_batches,
    }


def main() -> None:
    with SessionLocal() as db:
        summary = seed_karnataka_demo_network(db)
        print(
            f"Karnataka demo seed complete: "
            f"created_hospitals={summary['created_hospitals']}, "
            f"skipped_hospitals={summary['skipped_hospitals']}, "
            f"created_batches={summary['created_batches']}"
        )


if __name__ == "__main__":
    main()
