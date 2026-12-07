"""Donor profile, privacy, donation verification, and outreach tests."""

from datetime import datetime, timezone

from app.core.constants import UserRole
from app.models.inventory import BloodInventory


def test_donor_profile_lifecycle_and_role_restrictions(
    client, user_factory, auth_headers_factory, db_session
):
    patient = user_factory(email="patient1@example.com", role=UserRole.PATIENT)
    donor = user_factory(email="donor1@example.com", role=UserRole.DONOR)

    patient_headers = auth_headers_factory(patient)
    donor_headers = auth_headers_factory(donor)

    profile_payload = {
        "blood_group": "O+",
        "city": "Bengaluru",
        "state": "Karnataka",
        "pincode": "560001",
        "address": "Indiranagar",
        "is_available": False,
    }
    assert client.post("/donors/profile", json=profile_payload, headers=patient_headers).status_code == 403

    created = client.post("/donors/profile", json=profile_payload, headers=donor_headers)
    assert created.status_code == 201
    body = created.json()
    assert body["blood_group"] == "O+"
    assert body["medically_eligible"] is False
    assert body["is_available"] is False

    # Duplicate profile blocked
    assert client.post("/donors/profile", json=profile_payload, headers=donor_headers).status_code == 409

    # Update profile
    updated = client.put(
        "/donors/me",
        json={"city": "Mysuru", "pincode": "570001"},
        headers=donor_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["city"] == "Mysuru"

    # Toggle availability does NOT create inventory or set medically_eligible
    avail = client.patch(
        "/donors/me/availability",
        json={"is_available": True},
        headers=donor_headers,
    )
    assert avail.status_code == 200
    assert avail.json()["is_available"] is True
    assert avail.json()["medically_eligible"] is False
    assert db_session.query(BloodInventory).count() == 0


def test_donor_privacy_and_staff_verification_boundaries(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    donor_user = user_factory(
        email="donor.privacy@example.com",
        role=UserRole.DONOR,
        full_name="Private Donor",
        phone="9998887776",
    )
    other_patient = user_factory(email="other.patient@example.com", role=UserRole.PATIENT)
    hosp1 = hospital_factory(verified=True)
    hosp2 = hospital_factory(verified=True)
    staff1 = user_factory(
        email="staff1@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp1.id,
        is_verified=True,
    )
    staff2 = user_factory(
        email="staff2@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp2.id,
        is_verified=True,
    )

    donor_res = client.post(
        "/donors/profile",
        json={
            "blood_group": "A+",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "pincode": "600001",
            "address": "12 Secret Lane",
            "is_available": False,
        },
        headers=auth_headers_factory(donor_user),
    )
    donor_id = donor_res.json()["id"]

    # Unauthenticated rejected
    assert client.get(f"/donors/{donor_id}").status_code == 401
    # Unavailable donor hidden from patient
    assert client.get(f"/donors/{donor_id}", headers=auth_headers_factory(other_patient)).status_code == 403

    # Make donor open to contact
    client.patch(
        "/donors/me/availability",
        json={"is_available": True},
        headers=auth_headers_factory(donor_user),
    )
    # Patient sees non-PII summary only
    pub_view = client.get(f"/donors/{donor_id}", headers=auth_headers_factory(other_patient))
    assert pub_view.status_code == 200
    pub_json = pub_view.json()
    assert "phone" not in pub_json
    assert "address" not in pub_json
    assert "pincode" not in pub_json

    # Verified staff can record & verify a donation without modifying inventory
    donation_res = client.post(
        "/donors/donations",
        json={
            "donor_id": donor_id,
            "donation_date": datetime.now(timezone.utc).isoformat(),
            "blood_group": "A+",
            "component": "WHOLE_BLOOD",
            "units_donated": 1,
            "notes": "Completed safely",
        },
        headers=auth_headers_factory(staff1),
    )
    assert donation_res.status_code == 201
    donation_id = donation_res.json()["id"]
    assert donation_res.json()["status"] == "VERIFIED"
    assert db_session.query(BloodInventory).count() == 0

    # Cross-hospital staff cannot verify/modify hospital 1's donation record
    cross_verify = client.patch(
        f"/donors/donations/{donation_id}/verify",
        json={"status": "REJECTED"},
        headers=auth_headers_factory(staff2),
    )
    assert cross_verify.status_code == 403

    # Patient cannot verify a donation
    assert (
        client.post(
            "/donors/donations",
            json={
                "donor_id": donor_id,
                "donation_date": datetime.now(timezone.utc).isoformat(),
                "blood_group": "A+",
                "units_donated": 1,
            },
            headers=auth_headers_factory(other_patient),
        ).status_code
        == 403
    )

    # Donor sees own donation history and received verification notification
    hist = client.get("/donors/me/donations", headers=auth_headers_factory(donor_user))
    assert hist.status_code == 200
    assert hist.json()["total"] == 1

    outreach = client.post(
        f"/donors/{donor_id}/outreach",
        json={"blood_group": "A+", "message": "Need A+ blood donors this week."},
        headers=auth_headers_factory(staff1),
    )
    assert outreach.status_code == 200


def test_donor_medical_eligibility_and_date_validations(
    client, user_factory, hospital_factory, auth_headers_factory
):
    donor = user_factory(email="elig.donor@example.com", role=UserRole.DONOR)
    patient = user_factory(email="elig.pat@example.com", role=UserRole.PATIENT)
    hosp = hospital_factory(verified=True)
    staff = user_factory(
        email="elig.staff@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )

    donor_h = auth_headers_factory(donor)
    staff_h = auth_headers_factory(staff)

    # Future last_donation_date rejected
    future_date = "2099-01-01"
    assert (
        client.post(
            "/donors/profile",
            json={
                "blood_group": "B+",
                "city": "Delhi",
                "state": "Delhi",
                "pincode": "110001",
                "last_donation_date": future_date,
            },
            headers=donor_h,
        ).status_code
        == 422
    )

    profile = client.post(
        "/donors/profile",
        json={
            "blood_group": "B+",
            "city": "Delhi",
            "state": "Delhi",
            "pincode": "110001",
        },
        headers=donor_h,
    ).json()
    donor_id = profile["id"]

    # Donor/patient cannot mark medical eligibility
    assert (
        client.patch(
            f"/donors/{donor_id}/eligibility",
            json={"medically_eligible": True},
            headers=donor_h,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/donors/{donor_id}/eligibility",
            json={"medically_eligible": True},
            headers=auth_headers_factory(patient),
        ).status_code
        == 403
    )

    # Verified hospital staff can verify medical eligibility
    elig_res = client.patch(
        f"/donors/{donor_id}/eligibility",
        json={"medically_eligible": True, "notes": "Passed hemoglobin screening"},
        headers=staff_h,
    )
    assert elig_res.status_code == 200
    assert elig_res.json()["medically_eligible"] is True
    assert elig_res.json()["eligibility_verified_by"] == staff.id

    # Future donation_date rejected
    assert (
        client.post(
            "/donors/donations",
            json={
                "donor_id": donor_id,
                "donation_date": "2099-01-01T10:00:00Z",
                "blood_group": "B+",
                "units_donated": 1,
            },
            headers=staff_h,
        ).status_code
        == 400
    )
