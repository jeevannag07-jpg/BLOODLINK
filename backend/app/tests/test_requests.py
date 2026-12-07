"""Blood request workflow, atomic reservation, fulfilment, and release tests."""

from datetime import datetime, timedelta, timezone

from app.core.constants import UserRole
from app.models.inventory import BloodInventory


def test_full_blood_request_lifecycle_reservation_and_fulfilment(
    client, user_factory, hospital_factory, auth_headers_factory
):
    hosp = hospital_factory(verified=True)
    staff = user_factory(
        email="req.staff@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )
    patient = user_factory(email="req.patient@example.com", role=UserRole.PATIENT)
    other_patient = user_factory(email="other.pat@example.com", role=UserRole.PATIENT)
    donor = user_factory(email="req.donor@example.com", role=UserRole.DONOR)

    staff_h = auth_headers_factory(staff)
    pat_h = auth_headers_factory(patient)

    future = (datetime.now(timezone.utc) + timedelta(days=15)).isoformat()
    inv_res = client.post(
        "/inventory/",
        json={
            "blood_group": "O+",
            "component": "PRBC",
            "units_total": 6,
            "expires_at": future,
        },
        headers=staff_h,
    )
    inv_id = inv_res.json()["id"]

    # Patient creates request -> PENDING, does NOT reserve inventory
    req_res = client.post(
        "/requests/",
        json={
            "hospital_id": hosp.id,
            "blood_group": "O+",
            "component": "PRBC",
            "units_requested": 4,
            "urgency": "HIGH",
            "patient_location": "Bengaluru",
            "required_by": (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat(),
        },
        headers=pat_h,
    )
    assert req_res.status_code == 201
    req_id = req_res.json()["id"]
    assert req_res.json()["status"] == "PENDING"

    inv_after_req = client.get(f"/inventory/{inv_id}", headers=staff_h).json()
    assert inv_after_req["units_reserved"] == 0
    assert inv_after_req["available_units"] == 6

    # Patient cannot approve own request; donor cannot access request
    assert (
        client.patch(
            f"/requests/{req_id}/status",
            json={"status": "CONFIRMED"},
            headers=pat_h,
        ).status_code
        == 403
    )
    assert (
        client.get(f"/requests/{req_id}", headers=auth_headers_factory(donor)).status_code
        == 403
    )
    assert (
        client.get(
            f"/requests/{req_id}", headers=auth_headers_factory(other_patient)
        ).status_code
        == 403
    )

    # Invalid transition PENDING -> FULFILLED rejected
    assert (
        client.patch(
            f"/requests/{req_id}/status",
            json={"status": "FULFILLED"},
            headers=staff_h,
        ).status_code
        == 409
    )

    # Review -> Confirm -> atomic reservation
    assert (
        client.patch(
            f"/requests/{req_id}/status",
            json={"status": "UNDER_REVIEW", "reason": "Checking compatibility"},
            headers=staff_h,
        ).status_code
        == 200
    )
    confirm_res = client.patch(
        f"/requests/{req_id}/status",
        json={"status": "CONFIRMED", "reason": "Cross-match complete"},
        headers=staff_h,
    )
    assert confirm_res.status_code == 200
    assert confirm_res.json()["status"] == "CONFIRMED"

    inv_after_confirm = client.get(f"/inventory/{inv_id}", headers=staff_h).json()
    assert inv_after_confirm["units_reserved"] == 4
    assert inv_after_confirm["available_units"] == 2

    # Duplicate confirmation / double reservation rejected
    dup_confirm = client.patch(
        f"/requests/{req_id}/status",
        json={"status": "CONFIRMED"},
        headers=staff_h,
    )
    assert dup_confirm.status_code == 409

    # Fulfilment deducts total and reserved
    fulfil_res = client.patch(
        f"/requests/{req_id}/status",
        json={"status": "FULFILLED"},
        headers=staff_h,
    )
    assert fulfil_res.status_code == 200
    assert fulfil_res.json()["status"] == "FULFILLED"

    inv_after_fulfil = client.get(f"/inventory/{inv_id}", headers=staff_h).json()
    assert inv_after_fulfil["units_total"] == 2
    assert inv_after_fulfil["units_reserved"] == 0
    assert inv_after_fulfil["available_units"] == 2

    # Terminal transition rejected
    assert (
        client.patch(
            f"/requests/{req_id}/status",
            json={"status": "CANCELLED"},
            headers=pat_h,
        ).status_code
        == 409
    )

    # Status history recorded
    detail = client.get(f"/requests/{req_id}", headers=pat_h).json()
    assert [h["to_status"] for h in detail["status_history"]] == [
        "PENDING",
        "UNDER_REVIEW",
        "CONFIRMED",
        "FULFILLED",
    ]


def test_cancellation_and_rejection_release_reservations_and_insufficient_stock_blocked(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    hosp1 = hospital_factory(verified=True)
    hosp2 = hospital_factory(verified=True)
    staff1 = user_factory(
        email="s1.rel@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp1.id,
        is_verified=True,
    )
    staff2 = user_factory(
        email="s2.rel@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp2.id,
        is_verified=True,
    )
    patient = user_factory(email="p.rel@example.com", role=UserRole.PATIENT)

    staff1_h = auth_headers_factory(staff1)
    pat_h = auth_headers_factory(patient)

    # Add 3 valid units and 5 expired units (expired must NOT be reservable)
    future = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    inv_res = client.post(
        "/inventory/",
        json={
            "blood_group": "AB+",
            "component": "FFP",
            "units_total": 3,
            "expires_at": future,
        },
        headers=staff1_h,
    )
    inv_id = inv_res.json()["id"]
    db_session.add(
        BloodInventory(
            hospital_id=hosp1.id,
            blood_group="AB+",
            component="FFP",
            units_total=5,
            units_reserved=0,
            units_expired=0,
            expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
    )
    db_session.commit()

    # Request 5 units -> fails confirmation due to insufficient non-expired stock
    req_big = client.post(
        "/requests/",
        json={
            "hospital_id": hosp1.id,
            "blood_group": "AB+",
            "component": "FFP",
            "units_requested": 5,
            "patient_location": "Bengaluru",
            "required_by": future,
        },
        headers=pat_h,
    ).json()
    insufficient = client.patch(
        f"/requests/{req_big['id']}/status",
        json={"status": "CONFIRMED"},
        headers=staff1_h,
    )
    assert insufficient.status_code == 409

    # Request 2 units -> confirm -> cancel by patient -> reservation released
    req_ok = client.post(
        "/requests/",
        json={
            "hospital_id": hosp1.id,
            "blood_group": "AB+",
            "component": "FFP",
            "units_requested": 2,
            "patient_location": "Bengaluru",
            "required_by": future,
        },
        headers=pat_h,
    ).json()
    assert (
        client.patch(
            f"/requests/{req_ok['id']}/status",
            json={"status": "CONFIRMED"},
            headers=staff1_h,
        ).status_code
        == 200
    )
    assert client.get(f"/inventory/{inv_id}", headers=staff1_h).json()["units_reserved"] == 2

    # Cross-hospital staff cannot modify request
    assert (
        client.patch(
            f"/requests/{req_ok['id']}/status",
            json={"status": "REJECTED"},
            headers=auth_headers_factory(staff2),
        ).status_code
        == 403
    )

    cancel_res = client.patch(
        f"/requests/{req_ok['id']}/status",
        json={"status": "CANCELLED", "reason": "No longer needed"},
        headers=pat_h,
    )
    assert cancel_res.status_code == 200
    inv_released = client.get(f"/inventory/{inv_id}", headers=staff1_h).json()
    assert inv_released["units_reserved"] == 0
    assert inv_released["available_units"] == 3


def test_confirmed_rejection_releases_stock_and_fefo_exhausts_batch_to_zero(
    client, user_factory, hospital_factory, auth_headers_factory
):
    hosp = hospital_factory(verified=True)
    staff = user_factory(
        email="fefo.staff@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )
    patient = user_factory(email="fefo.pat@example.com", role=UserRole.PATIENT)
    staff_h = auth_headers_factory(staff)
    pat_h = auth_headers_factory(patient)

    sooner = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    later = (datetime.now(timezone.utc) + timedelta(days=25)).isoformat()

    b1 = client.post(
        "/inventory/",
        json={
            "blood_group": "B-",
            "component": "PLATELETS",
            "units_total": 2,
            "expires_at": sooner,
        },
        headers=staff_h,
    ).json()
    b2 = client.post(
        "/inventory/",
        json={
            "blood_group": "B-",
            "component": "PLATELETS",
            "units_total": 3,
            "expires_at": later,
        },
        headers=staff_h,
    ).json()

    # Request 3 units -> confirm -> reject -> stock fully released
    r1 = client.post(
        "/requests/",
        json={
            "hospital_id": hosp.id,
            "blood_group": "B-",
            "component": "PLATELETS",
            "units_requested": 3,
            "patient_location": "Bengaluru",
            "required_by": sooner,
        },
        headers=pat_h,
    ).json()
    assert (
        client.patch(
            f"/requests/{r1['id']}/status",
            json={"status": "CONFIRMED"},
            headers=staff_h,
        ).status_code
        == 200
    )
    assert client.get(f"/inventory/{b1['id']}", headers=staff_h).json()["units_reserved"] == 2
    assert client.get(f"/inventory/{b2['id']}", headers=staff_h).json()["units_reserved"] == 1

    assert (
        client.patch(
            f"/requests/{r1['id']}/status",
            json={"status": "REJECTED", "reason": "Compatibility mismatch"},
            headers=staff_h,
        ).status_code
        == 200
    )
    assert client.get(f"/inventory/{b1['id']}", headers=staff_h).json()["units_reserved"] == 0
    assert client.get(f"/inventory/{b2['id']}", headers=staff_h).json()["units_reserved"] == 0

    # Re-request 4 units -> confirm -> fulfil -> b1 reaches units_total=0 cleanly
    r2 = client.post(
        "/requests/",
        json={
            "hospital_id": hosp.id,
            "blood_group": "B-",
            "component": "PLATELETS",
            "units_requested": 4,
            "patient_location": "Bengaluru",
            "required_by": sooner,
        },
        headers=pat_h,
    ).json()
    assert (
        client.patch(
            f"/requests/{r2['id']}/status",
            json={"status": "CONFIRMED"},
            headers=staff_h,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/requests/{r2['id']}/status",
            json={"status": "FULFILLED"},
            headers=staff_h,
        ).status_code
        == 200
    )
    b1_after = client.get(f"/inventory/{b1['id']}", headers=staff_h).json()
    b2_after = client.get(f"/inventory/{b2['id']}", headers=staff_h).json()
    assert b1_after["units_total"] == 0
    assert b1_after["units_reserved"] == 0
    assert b2_after["units_total"] == 1
    assert b2_after["units_reserved"] == 0


def test_simultaneous_requests_never_oversell_inventory(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    import threading
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker
    from fastapi import HTTPException
    from app.database import Base
    from app.models import Hospital, User
    from app.schemas.blood_request import BloodRequestStatusUpdate
    from app.core.constants import RequestStatus
    from app.services.request_service import update_blood_request_status
    from app.models.blood_request import BloodRequest

    db_file = tmp_path / "concurrent_requests.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 15},
    )

    @event.listens_for(engine, "connect")
    def _pragma(conn, _):
        c = conn.cursor()
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=5000")
        c.close()

    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with Session() as seed:
        hosp = Hospital(
            name="Concurrent Hospital",
            registration_number="CONC-001",
            address="1 Road",
            city="Bengaluru",
            state="KA",
            pincode="560001",
            phone="9800000000",
            email="conc@hosp.org",
            verification_status="VERIFIED",
            is_verified=True,
            is_active=True,
        )
        seed.add(hosp)
        seed.flush()
        patient = User(
            full_name="Pat",
            email="conc.pat@example.com",
            phone="9800000001",
            password_hash="hash",
            role="PATIENT",
        )
        staff = User(
            full_name="Staff",
            email="conc.staff@hosp.org",
            phone="9800000002",
            password_hash="hash",
            role="HOSPITAL_STAFF",
            hospital_id=hosp.id,
            is_verified=True,
        )
        seed.add_all([patient, staff])
        seed.flush()
        inv = BloodInventory(
            hospital_id=hosp.id,
            blood_group="O+",
            component="WHOLE_BLOOD",
            units_total=5,
            units_reserved=0,
            units_expired=0,
            expires_at=datetime.now(timezone.utc) + timedelta(days=10),
        )
        seed.add(inv)
        seed.flush()
        req1 = BloodRequest(
            patient_id=patient.id,
            hospital_id=hosp.id,
            blood_group="O+",
            component="WHOLE_BLOOD",
            units_requested=4,
            urgency="CRITICAL",
            status="PENDING",
            patient_location="Bengaluru",
            required_by=datetime.now(timezone.utc) + timedelta(hours=6),
        )
        req2 = BloodRequest(
            patient_id=patient.id,
            hospital_id=hosp.id,
            blood_group="O+",
            component="WHOLE_BLOOD",
            units_requested=4,
            urgency="CRITICAL",
            status="PENDING",
            patient_location="Bengaluru",
            required_by=datetime.now(timezone.utc) + timedelta(hours=6),
        )
        seed.add_all([req1, req2])
        seed.commit()
        r1_id, r2_id, staff_id = req1.id, req2.id, staff.id

    barrier = threading.Barrier(2)

    def confirm_request(req_id: int) -> str:
        with Session() as s:
            staff_user = s.query(User).filter(User.id == staff_id).first()
            barrier.wait()
            try:
                update_blood_request_status(
                    s,
                    current_user=staff_user,
                    request_id=req_id,
                    data=BloodRequestStatusUpdate(status=RequestStatus.CONFIRMED),
                )
                return "CONFIRMED"
            except HTTPException as exc:
                return f"HTTP_{exc.status_code}"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = sorted(list(pool.map(confirm_request, [r1_id, r2_id])))

    assert outcomes == ["CONFIRMED", "HTTP_409"]
    with Session() as verify:
        inv_after = verify.query(BloodInventory).first()
        assert inv_after.units_reserved == 4
        assert inv_after.compute_available_units() == 1
    engine.dispose()
