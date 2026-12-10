"""End-to-end isolated verification of integrated inventory, shortage, request, and donor workflows."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone

import pytest

from app.core.constants import BloodGroup, HospitalVerificationStatus, UserRole
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory
from app.scripts.seed_demo_hospital_inventory import (
    DEMO_HOSPITAL_NAME,
    DEMO_HOSPITAL_REG,
    seed_demo_hospital_inventory,
    validate_safe_target,
)
from app.services.shortage_service import evaluate_shortage_risk


def _auth_headers(client, email: str, password: str) -> dict[str, str]:
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_demo_hospital_inventory_seeder_150_per_group_and_idempotency(
    db_session, hospital_factory
):
    with pytest.raises(ValueError, match="bloodlink.db"):
        validate_safe_target("sqlite:///./bloodlink.db")
    with pytest.raises(ValueError, match="expected-db-host"):
        validate_safe_target("postgresql://u:p@other.neon.tech/neondb", "ep-noisy-unit-bi8a7vre")

    other = hospital_factory(name="Untouched Hospital", verified=True, active=True)
    demo_hosp = Hospital(
        name=DEMO_HOSPITAL_NAME,
        registration_number=DEMO_HOSPITAL_REG,
        address="100 Demo Academic Avenue",
        city="Bengaluru",
        state="Karnataka",
        pincode="560001",
        latitude=12.9716,
        longitude=77.5946,
        is_demo=True,
        phone="9000000901",
        email="demo.hospital@bloodlink-demo.org",
        verification_status=HospitalVerificationStatus.VERIFIED.value,
        is_verified=True,
        is_active=True,
    )
    db_session.add(demo_hosp)
    db_session.commit()
    db_session.refresh(demo_hosp)
    hosp_id = demo_hosp.id

    # Dry run creates 0 rows
    dry = seed_demo_hospital_inventory(db_session, dry_run=True)
    assert dry["dry_run"] is True
    assert dry["units_added"] == 1200
    assert db_session.query(BloodInventory).filter(BloodInventory.hospital_id == hosp_id).count() == 0

    # Confirm seed creates 150 units per blood group (1,200 total)
    seeded = seed_demo_hospital_inventory(db_session, dry_run=False)
    assert seeded["dry_run"] is False
    assert seeded["batches_created"] == 32
    assert seeded["units_added"] == 1200
    assert seeded["per_group_added"] == {bg.value: 150 for bg in BloodGroup}

    # Idempotent rerun creates 0 duplicates
    rerun = seed_demo_hospital_inventory(db_session, dry_run=False)
    assert rerun["batches_created"] == 0
    assert rerun["batches_skipped"] == 32
    assert rerun["units_added"] == 0

    # Verify exact 150 available units per blood group & 0 impact on other hospital
    batches = db_session.query(BloodInventory).filter(BloodInventory.hospital_id == hosp_id).all()
    by_bg: dict[str, int] = defaultdict(int)
    for b in batches:
        by_bg[b.blood_group] += b.compute_available_units()
    assert dict(by_bg) == {bg.value: 150 for bg in BloodGroup}
    assert db_session.query(BloodInventory).filter(BloodInventory.hospital_id == other.id).count() == 0


def test_dynamic_shortage_and_patient_request_integration(
    client, db_session, user_factory, hospital_factory
):
    hosp_a = hospital_factory(name="Hospital Alpha", verified=True, active=True)
    hosp_b = hospital_factory(name="Hospital Beta", verified=True, active=True)
    user_factory(
        email="staff.a@test.org",
        password="Password123!",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp_a.id,
    )
    user_factory(
        email="staff.b@test.org",
        password="Password123!",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp_b.id,
    )
    user_factory(
        email="patient.int@test.org",
        password="Password123!",
        role=UserRole.PATIENT,
    )

    h_staff_a = _auth_headers(client, "staff.a@test.org", "Password123!")
    h_staff_b = _auth_headers(client, "staff.b@test.org", "Password123!")
    h_patient = _auth_headers(client, "patient.int@test.org", "Password123!")

    future = (datetime.now(timezone.utc) + timedelta(days=20)).isoformat()
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

    # Add 5 usable O- PRBC units via API + 3 expired units in DB
    inv1 = client.post(
        "/inventory/",
        headers=h_staff_a,
        json={
            "blood_group": "O-",
            "component": "PRBC",
            "units_total": 5,
            "expires_at": future,
        },
    )
    assert inv1.status_code == 201
    db_session.add(
        BloodInventory(
            hospital_id=hosp_a.id,
            blood_group="O-",
            component="PRBC",
            units_total=3,
            units_reserved=0,
            units_expired=3,
            expires_at=datetime.now(timezone.utc) - timedelta(days=1),
            is_archived=False,
        )
    )
    db_session.commit()

    # Baseline shortage: 5 available, 3 expired, 0 demand -> LOW risk
    s1 = client.get("/shortage/risk", headers=h_staff_a).json()
    item1 = next(i for i in s1["items"] if i["blood_group"] == "O-" and i["component"] == "PRBC")
    assert item1["available_units"] == 5
    assert item1["expired_units"] == 3
    assert item1["risk_level"] == "LOW"

    # Patient submits request for 6 units (exceeds 5 available) -> still recorded as PENDING!
    req_by = (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat()
    req_res = client.post(
        "/requests/",
        headers=h_patient,
        json={
            "hospital_id": hosp_a.id,
            "blood_group": "O-",
            "component": "PRBC",
            "units_requested": 6,
            "urgency": "HIGH",
            "patient_location": "Bengaluru",
            "required_by": req_by,
        },
    )
    assert req_res.status_code == 201
    req_id = req_res.json()["id"]

    # Duplicate identical active request is blocked (409)
    dup_res = client.post(
        "/requests/",
        headers=h_patient,
        json={
            "hospital_id": hosp_a.id,
            "blood_group": "O-",
            "component": "PRBC",
            "units_requested": 6,
            "urgency": "HIGH",
            "patient_location": "Bengaluru",
            "required_by": req_by,
        },
    )
    assert dup_res.status_code == 409

    # Shortage updates dynamically to HIGH (5 available < 6 open demand)
    s2 = client.get("/shortage/risk", headers=h_staff_a).json()
    item2 = next(i for i in s2["items"] if i["blood_group"] == "O-" and i["component"] == "PRBC")
    assert item2["outstanding_demand_units"] == 6
    assert item2["recent_demand_units"] == 6
    assert item2["risk_level"] == "HIGH"
    assert item2["shortage_type"] == "CURRENT_SHORTAGE"

    # Staff A sees request; Staff B cannot access it (403)
    assert client.get("/requests/hospital/me", headers=h_staff_a).json()["total"] == 1
    assert client.get(f"/requests/{req_id}", headers=h_staff_b).status_code == 403
    assert client.get(f"/shortage/risk?hospital_id={hosp_a.id}", headers=h_staff_b).status_code == 403

    # Add 5 more units -> 10 available -> risk updates to LOW, and request can be confirmed/fulfilled
    client.post(
        "/inventory/",
        headers=h_staff_a,
        json={"blood_group": "O-", "component": "PRBC", "units_total": 5, "expires_at": future},
    )
    client.patch(
        f"/requests/{req_id}/status",
        headers=h_staff_a,
        json={"status": "UNDER_REVIEW"},
    )
    client.patch(
        f"/requests/{req_id}/status",
        headers=h_staff_a,
        json={"status": "CONFIRMED"},
    )
    s3 = client.get("/shortage/risk", headers=h_staff_a).json()
    item3 = next(i for i in s3["items"] if i["blood_group"] == "O-" and i["component"] == "PRBC")
    assert item3["available_units"] == 4
    assert item3["reserved_units"] == 6
    assert item3["risk_level"] == "LOW"


def test_donor_directory_privacy_donations_and_lineage_isolation(
    client, db_session, user_factory, hospital_factory
):
    hosp_a = hospital_factory(name="Donor Hosp A", verified=True, active=True)
    hosp_b = hospital_factory(name="Donor Hosp B", verified=True, active=True)
    user_factory(
        email="d.staff.a@test.org",
        password="Password123!",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp_a.id,
    )
    user_factory(
        email="d.staff.b@test.org",
        password="Password123!",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp_b.id,
    )
    user_factory(
        email="donor.open@test.org",
        full_name="Open Donor",
        phone="9800000001",
        password="Password123!",
        role=UserRole.DONOR,
    )
    user_factory(
        email="donor.private@test.org",
        full_name="Private Donor",
        phone="9800000002",
        password="Password123!",
        role=UserRole.DONOR,
    )
    user_factory(
        email="patient.nono@test.org",
        password="Password123!",
        role=UserRole.PATIENT,
    )

    h_staff_a = _auth_headers(client, "d.staff.a@test.org", "Password123!")
    h_staff_b = _auth_headers(client, "d.staff.b@test.org", "Password123!")
    h_donor_open = _auth_headers(client, "donor.open@test.org", "Password123!")
    h_donor_priv = _auth_headers(client, "donor.private@test.org", "Password123!")
    h_patient = _auth_headers(client, "patient.nono@test.org", "Password123!")

    d_open = client.post(
        "/donors/profile",
        headers=h_donor_open,
        json={"blood_group": "A+", "city": "Bengaluru", "state": "Karnataka", "pincode": "560001", "is_available": True},
    ).json()
    d_priv = client.post(
        "/donors/profile",
        headers=h_donor_priv,
        json={"blood_group": "A+", "city": "Bengaluru", "state": "Karnataka", "pincode": "560001", "is_available": False},
    ).json()

    # Unauthorized roles cannot access staff donor endpoints
    assert client.get("/donors/hospital/directory", headers=h_patient).status_code == 403
    assert client.get("/donors/hospital/directory", headers=h_donor_open).status_code == 403
    assert client.get("/donors/donations/hospital/me", headers=h_patient).status_code == 403

    # Staff sees both donors, but private donor's name & phone are masked
    dir_res = client.get("/donors/hospital/directory", headers=h_staff_a)
    assert dir_res.status_code == 200
    by_id = {item["id"]: item for item in dir_res.json()["items"]}
    assert by_id[d_open["id"]]["full_name"] == "Open Donor"
    assert by_id[d_open["id"]]["phone"] == "9800000001"
    assert by_id[d_priv["id"]]["full_name"] is None
    assert by_id[d_priv["id"]]["phone"] is None

    # Staff records verified donation -> does NOT auto-create inventory
    don_dt = datetime.now(timezone.utc).isoformat()
    don_res = client.post(
        "/donors/donations",
        headers=h_staff_a,
        json={
            "donor_id": d_open["id"],
            "donation_date": don_dt,
            "blood_group": "A+",
            "component": "PRBC",
            "units_donated": 2,
        },
    )
    assert don_res.status_code == 201
    don_id = don_res.json()["id"]
    assert db_session.query(BloodInventory).filter(BloodInventory.hospital_id == hosp_a.id).count() == 0

    # Duplicate donation on same date rejected (409)
    dup_don = client.post(
        "/donors/donations",
        headers=h_staff_a,
        json={
            "donor_id": d_open["id"],
            "donation_date": don_dt,
            "blood_group": "A+",
            "component": "PRBC",
            "units_donated": 2,
        },
    )
    assert dup_don.status_code == 409

    # Hospital A sees donation; Hospital B sees 0 donations
    assert client.get("/donors/donations/hospital/me", headers=h_staff_a).json()["total"] == 1
    assert client.get("/donors/donations/hospital/me", headers=h_staff_b).json()["total"] == 0

    # Create batch & link donation for traceability
    future = (datetime.now(timezone.utc) + timedelta(days=25)).isoformat()
    batch = client.post(
        "/inventory/",
        headers=h_staff_a,
        json={"blood_group": "A+", "component": "PRBC", "units_total": 2, "expires_at": future},
    ).json()
    alloc = client.post(
        f"/inventory/{batch['id']}/donations",
        headers=h_staff_a,
        json={"donation_id": don_id, "units_allocated": 2},
    )
    assert alloc.status_code == 201
    trace = client.get(f"/traceability/inventory/{batch['id']}", headers=h_staff_a)
    assert trace.status_code == 200
    assert len(trace.json()["donation_contributions"]) == 1
