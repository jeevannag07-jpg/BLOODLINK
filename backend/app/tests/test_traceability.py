"""Tests for Phase 13.2 Blood Journey Traceability APIs, RBAC, privacy, and donation safeguard."""

from datetime import datetime, timedelta, timezone
import json

from app.core.constants import DonationStatus, UserRole
from app.models.donor import DonationRecord, DonorProfile


def _create_donation(
    db_session,
    user_factory,
    *,
    full_name: str,
    email: str,
    phone: str,
    hospital_id: int,
    blood_group: str = "O-",
    component: str = "PRBC",
    units_donated: int = 3,
    status: str = DonationStatus.VERIFIED.value,
) -> tuple[DonationRecord, DonorProfile]:
    donor_user = user_factory(
        full_name=full_name,
        email=email,
        phone=phone,
        role=UserRole.DONOR,
    )
    profile = DonorProfile(
        user_id=donor_user.id,
        blood_group=blood_group,
        city="Davanagere",
        state="Karnataka",
        pincode="577001",
        address="Secret Donor Street 123",
        is_available=True,
        medically_eligible=True,
    )
    db_session.add(profile)
    db_session.flush()

    don = DonationRecord(
        donor_id=profile.id,
        hospital_id=hospital_id,
        donation_date=datetime.now(timezone.utc) - timedelta(days=1),
        blood_group=blood_group,
        component=component,
        units_donated=units_donated,
        status=status,
        verified_at=datetime.now(timezone.utc) if status == DonationStatus.VERIFIED.value else None,
    )
    db_session.add(don)
    db_session.flush()
    return don, profile


def test_request_journey_multi_batch_pooled_donations_and_patient_privacy(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    hosp1 = hospital_factory(name="Trace Hosp 1", city="Davanagere", verified=True)
    hosp2 = hospital_factory(name="Trace Hosp 2", city="Hubballi", verified=True)

    staff1 = user_factory(
        full_name="Staff Private Name",
        email="staff.private@hosp1.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp1.id,
        is_verified=True,
    )
    staff2 = user_factory(
        email="staff2@hosp2.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp2.id,
        is_verified=True,
    )
    admin = user_factory(email="trace.admin@bloodlink.org", role=UserRole.ADMIN)
    patient1 = user_factory(email="trace.p1@example.com", role=UserRole.PATIENT)
    patient2 = user_factory(email="trace.p2@example.com", role=UserRole.PATIENT)

    don1, prof1 = _create_donation(
        db_session,
        user_factory,
        full_name="Secret Donor One",
        email="secret.donor1@example.com",
        phone="9111111111",
        hospital_id=hosp1.id,
        blood_group="O-",
        component="PRBC",
        units_donated=2,
    )
    don2, _ = _create_donation(
        db_session,
        user_factory,
        full_name="Secret Donor Two",
        email="secret.donor2@example.com",
        phone="9222222222",
        hospital_id=hosp1.id,
        blood_group="O-",
        component="PRBC",
        units_donated=2,
    )
    db_session.commit()

    # Batch 1 (2 units, earlier expiry, linked to TWO pooled donations 1u + 1u)
    b1 = client.post(
        "/inventory/",
        json={
            "blood_group": "O-",
            "component": "PRBC",
            "units_total": 2,
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
        },
        headers=auth_headers_factory(staff1),
    ).json()["id"]

    # Batch 2 (3 units, later expiry, UNLINKED to test missing lineage honesty)
    b2 = client.post(
        "/inventory/",
        json={
            "blood_group": "O-",
            "component": "PRBC",
            "units_total": 3,
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=15)).isoformat(),
        },
        headers=auth_headers_factory(staff1),
    ).json()["id"]

    assert (
        client.post(
            f"/inventory/{b1}/donations",
            json={"donation_id": don1.id, "units_allocated": 1},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/inventory/{b1}/donations",
            json={"donation_id": don2.id, "units_allocated": 1},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 201
    )

    # Patient 1 creates a request for 4 units (splits across b1=2u and b2=2u)
    req = client.post(
        "/requests/",
        json={
            "hospital_id": hosp1.id,
            "blood_group": "O-",
            "component": "PRBC",
            "units_requested": 4,
            "urgency": "HIGH",
            "patient_location": "Davanagere",
            "required_by": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        },
        headers=auth_headers_factory(patient1),
    )
    assert req.status_code == 201
    req_id = req.json()["id"]

    # Staff confirms and fulfils request
    assert (
        client.patch(
            f"/requests/{req_id}/status",
            json={"status": "CONFIRMED", "reason": "Verified stock"},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/requests/{req_id}/status",
            json={"status": "FULFILLED", "reason": "Issued to ward"},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 200
    )

    # Unauthenticated -> 401
    assert client.get(f"/traceability/requests/{req_id}").status_code == 401
    # Donor role -> 403
    donor_user = db_session.query(DonorProfile).filter(DonorProfile.id == prof1.id).first().user
    assert (
        client.get(
            f"/traceability/requests/{req_id}",
            headers=auth_headers_factory(donor_user),
        ).status_code
        == 403
    )
    # Other patient -> 403
    assert (
        client.get(
            f"/traceability/requests/{req_id}",
            headers=auth_headers_factory(patient2),
        ).status_code
        == 403
    )
    # Other hospital staff -> 403
    assert (
        client.get(
            f"/traceability/requests/{req_id}",
            headers=auth_headers_factory(staff2),
        ).status_code
        == 403
    )

    # Patient 1 accesses own request journey
    pat_res = client.get(
        f"/traceability/requests/{req_id}",
        headers=auth_headers_factory(patient1),
    )
    assert pat_res.status_code == 200
    body = pat_res.json()
    assert body["request_id"] == req_id
    assert body["status"] == "FULFILLED"
    assert [s["to_status"] for s in body["status_history"]] == [
        "PENDING",
        "CONFIRMED",
        "FULFILLED",
    ]
    assert len(body["reservations"]) == 2

    res_by_batch = {r["inventory_id"]: r for r in body["reservations"]}
    assert res_by_batch[b1]["units_reserved"] == 2
    assert res_by_batch[b1]["reservation_status"] == "FULFILLED"
    assert res_by_batch[b1]["fulfilled_at"] is not None
    assert res_by_batch[b1]["has_donation_lineage"] is True
    assert len(res_by_batch[b1]["donation_contributions"]) == 2
    assert "pooled" in res_by_batch[b1]["donation_lineage_note"].lower()

    assert res_by_batch[b2]["units_reserved"] == 2
    assert res_by_batch[b2]["has_donation_lineage"] is False
    assert res_by_batch[b2]["donation_contributions"] == []

    # Strict Patient PII redaction check
    serialized = json.dumps(body)
    for forbidden in [
        "Secret Donor One",
        "secret.donor1@example.com",
        "9111111111",
        "Secret Donor Street 123",
        "staff.private@hosp1.org",
    ]:
        assert forbidden not in serialized
    for ev in body["status_history"]:
        assert ev["changed_by"] is None
    for contrib in res_by_batch[b1]["donation_contributions"]:
        assert contrib["allocated_by"] is None

    # Staff1 and Admin see actor IDs and full operational lineage
    staff_res = client.get(
        f"/traceability/requests/{req_id}",
        headers=auth_headers_factory(staff1),
    )
    assert staff_res.status_code == 200
    assert staff_res.json()["status_history"][0]["changed_by"] == patient1.id

    admin_res = client.get(
        f"/traceability/requests/{req_id}",
        headers=auth_headers_factory(admin),
    )
    assert admin_res.status_code == 200


def test_request_release_history_and_inventory_journey_and_rejection_safeguard(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    hosp1 = hospital_factory(name="Inv Trace Hosp 1", verified=True)
    hosp2 = hospital_factory(name="Inv Trace Hosp 2", verified=True)
    staff1 = user_factory(
        email="invtrace1@hosp1.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp1.id,
        is_verified=True,
    )
    staff2 = user_factory(
        email="invtrace2@hosp2.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp2.id,
        is_verified=True,
    )
    admin = user_factory(email="invtrace.admin@bloodlink.org", role=UserRole.ADMIN)
    patient = user_factory(email="invtrace.pat@example.com", role=UserRole.PATIENT)

    don_allocated, _ = _create_donation(
        db_session,
        user_factory,
        full_name="Allocated Donor",
        email="alloc.don@example.com",
        phone="9333333333",
        hospital_id=hosp1.id,
        blood_group="A+",
        component="PRBC",
        units_donated=3,
    )
    don_unallocated, _ = _create_donation(
        db_session,
        user_factory,
        full_name="Unallocated Donor",
        email="unalloc.don@example.com",
        phone="9444444444",
        hospital_id=hosp1.id,
        blood_group="A+",
        component="PRBC",
        units_donated=2,
        status=DonationStatus.PENDING_VERIFICATION.value,
    )
    db_session.commit()

    # Batch A (linked) & Batch B (unlinked)
    b_linked = client.post(
        "/inventory/",
        json={
            "blood_group": "A+",
            "component": "PRBC",
            "units_total": 5,
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=10)).isoformat(),
        },
        headers=auth_headers_factory(staff1),
    ).json()["id"]
    b_unlinked = client.post(
        "/inventory/",
        json={
            "blood_group": "A+",
            "component": "PRBC",
            "units_total": 4,
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=20)).isoformat(),
        },
        headers=auth_headers_factory(staff1),
    ).json()["id"]

    assert (
        client.post(
            f"/inventory/{b_linked}/donations",
            json={"donation_id": don_allocated.id, "units_allocated": 3},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 201
    )

    # Confirm then cancel request -> exercises RESERVE and RELEASE history
    req_id = client.post(
        "/requests/",
        json={
            "hospital_id": hosp1.id,
            "blood_group": "A+",
            "component": "PRBC",
            "units_requested": 2,
            "urgency": "NORMAL",
            "patient_location": "Davanagere",
            "required_by": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        },
        headers=auth_headers_factory(patient),
    ).json()["id"]

    assert (
        client.patch(
            f"/requests/{req_id}/status",
            json={"status": "CONFIRMED"},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/requests/{req_id}/status",
            json={"status": "CANCELLED", "reason": "No longer required"},
            headers=auth_headers_factory(patient),
        ).status_code
        == 200
    )

    # Request journey shows released_at and RELEASE audit event
    rj = client.get(
        f"/traceability/requests/{req_id}",
        headers=auth_headers_factory(staff1),
    )
    assert rj.status_code == 200
    rj_res = rj.json()["reservations"][0]
    assert rj_res["reservation_status"] == "RELEASED"
    assert rj_res["released_at"] is not None
    assert [e["action"] for e in rj_res["audit_events"]] == ["RESERVE", "RELEASE"]

    # Inventory journey RBAC
    assert client.get(f"/traceability/inventory/{b_linked}").status_code == 401
    assert (
        client.get(
            f"/traceability/inventory/{b_linked}",
            headers=auth_headers_factory(patient),
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/traceability/inventory/{b_linked}",
            headers=auth_headers_factory(staff2),
        ).status_code
        == 403
    )

    # Staff1 & Admin inventory journey
    ij = client.get(
        f"/traceability/inventory/{b_linked}",
        headers=auth_headers_factory(staff1),
    )
    assert ij.status_code == 200
    ij_body = ij.json()
    assert ij_body["has_donation_lineage"] is True
    assert len(ij_body["donation_contributions"]) == 1
    assert [e["action"] for e in ij_body["audit_events"]] == [
        "CREATE",
        "LINK_DONATION",
        "RESERVE",
        "RELEASE",
    ]
    assert len(ij_body["reservations"]) == 1
    assert ij_body["reservations"][0]["request_id"] == req_id

    ij_unlinked = client.get(
        f"/traceability/inventory/{b_unlinked}",
        headers=auth_headers_factory(admin),
    )
    assert ij_unlinked.status_code == 200
    assert ij_unlinked.json()["has_donation_lineage"] is False
    assert ij_unlinked.json()["donation_contributions"] == []

    # Donation integrity safeguard: rejecting allocated donation returns 409
    rej_alloc = client.patch(
        f"/donors/donations/{don_allocated.id}/verify",
        json={"status": "REJECTED", "notes": "Attempted post-allocation reject"},
        headers=auth_headers_factory(staff1),
    )
    assert rej_alloc.status_code == 409

    # Rejecting unallocated donation preserves existing 200 behavior
    rej_unalloc = client.patch(
        f"/donors/donations/{don_unallocated.id}/verify",
        json={"status": "REJECTED", "notes": "Failed screening"},
        headers=auth_headers_factory(staff1),
    )
    assert rej_unalloc.status_code == 200
    assert rej_unalloc.json()["status"] == "REJECTED"
