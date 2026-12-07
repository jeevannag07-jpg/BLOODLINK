"""Hospital onboarding, admin verification, staff invitation, and isolation tests."""

from datetime import datetime, timedelta, timezone

from app.core.constants import UserRole


def test_hospital_registration_admin_verification_and_staff_onboarding(
    client, user_factory, auth_headers_factory
):
    admin = user_factory(email="admin@bloodlink.org", role=UserRole.ADMIN, is_verified=True)
    patient = user_factory(email="patient@bloodlink.org", role=UserRole.PATIENT)

    reg_res = client.post(
        "/hospitals/register",
        json={
            "name": "Apex Medical Center",
            "registration_number": "HOSP-2026-001",
            "address": "100 Health Avenue",
            "city": "Pune",
            "state": "Maharashtra",
            "pincode": "411001",
            "phone": "9811112222",
            "email": "contact@apexmed.org",
        },
    )
    assert reg_res.status_code == 201
    hosp = reg_res.json()
    assert hosp["is_verified"] is False
    assert hosp["verification_status"] == "PENDING"
    hosp_id = hosp["id"]

    # Non-admin cannot verify hospital
    assert (
        client.patch(
            f"/hospitals/{hosp_id}/verification",
            json={"verification_status": "VERIFIED"},
            headers=auth_headers_factory(patient),
        ).status_code
        == 403
    )

    # Cannot invite staff before hospital is verified
    pre_invite = client.post(
        f"/hospitals/{hosp_id}/staff/invitations",
        json={"email": "nurse@apexmed.org"},
        headers=auth_headers_factory(admin),
    )
    assert pre_invite.status_code == 403

    # Admin verifies hospital
    verify_res = client.patch(
        f"/hospitals/{hosp_id}/verification",
        json={"verification_status": "VERIFIED"},
        headers=auth_headers_factory(admin),
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["is_verified"] is True

    # Admin invites staff member
    invite_res = client.post(
        f"/hospitals/{hosp_id}/staff/invitations",
        json={"email": "staff@apexmed.org"},
        headers=auth_headers_factory(admin),
    )
    assert invite_res.status_code == 201
    invite_token = invite_res.json()["invitation_token"]
    assert invite_token

    # Staff accepts invitation
    onboard_res = client.post(
        "/auth/staff/accept-invitation",
        json={
            "invitation_token": invite_token,
            "full_name": "Dr. Meera Nair",
            "phone": "9822223333",
            "password": "StaffPassword123!",
        },
    )
    assert onboard_res.status_code == 201
    staff_body = onboard_res.json()
    assert staff_body["role"] == "HOSPITAL_STAFF"
    assert staff_body["hospital_id"] == hosp_id

    # Single-use invitation cannot be reused
    reuse_res = client.post(
        "/auth/staff/accept-invitation",
        json={
            "invitation_token": invite_token,
            "full_name": "Replay User",
            "phone": "9822223334",
            "password": "StaffPassword123!",
        },
    )
    assert reuse_res.status_code == 400


def test_unverified_hospital_cannot_publish_inventory_and_cross_hospital_blocked(
    client, user_factory, hospital_factory, auth_headers_factory
):
    unverified_hosp = hospital_factory(verified=False)
    verified_hosp = hospital_factory(verified=True)

    unverified_staff = user_factory(
        email="unv@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=unverified_hosp.id,
        is_verified=True,
    )
    verified_staff = user_factory(
        email="ver@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=verified_hosp.id,
        is_verified=True,
    )

    future = (datetime.now(timezone.utc) + timedelta(days=20)).isoformat()
    unv_inv = client.post(
        "/inventory/",
        json={
            "blood_group": "O+",
            "component": "WHOLE_BLOOD",
            "units_total": 5,
            "expires_at": future,
        },
        headers=auth_headers_factory(unverified_staff),
    )
    assert unv_inv.status_code == 403

    # Cross-hospital access rejected
    assert (
        client.get(
            f"/hospitals/{unverified_hosp.id}",
            headers=auth_headers_factory(verified_staff),
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/hospitals/{unverified_hosp.id}/staff/invitations",
            json={"email": "other@hosp.org"},
            headers=auth_headers_factory(verified_staff),
        ).status_code
        == 403
    )


def test_invitation_expiry_revocation_hospital_rejection_and_staff_views(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    from app.core.security import hash_token
    from app.models.hospital import HospitalStaffInvitation

    admin = user_factory(email="adm.hosp@bloodlink.org", role=UserRole.ADMIN, is_verified=True)
    hosp = hospital_factory(verified=True)
    staff = user_factory(
        email="lead.staff@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )
    staff_h = auth_headers_factory(staff)
    admin_h = auth_headers_factory(admin)

    # /hospitals/me & /hospitals/me/staff
    assert client.get("/hospitals/me", headers=staff_h).status_code == 200
    me_staff = client.get("/hospitals/me/staff", headers=staff_h)
    assert me_staff.status_code == 200
    assert me_staff.json()["total"] == 1

    # Re-inviting same email revokes old invitation token
    inv1 = client.post(
        "/hospitals/me/staff/invitations",
        json={"email": "new.nurse@hosp.org"},
        headers=staff_h,
    ).json()["invitation_token"]
    inv2 = client.post(
        "/hospitals/me/staff/invitations",
        json={"email": "new.nurse@hosp.org"},
        headers=staff_h,
    ).json()["invitation_token"]

    assert (
        client.post(
            "/auth/staff/accept-invitation",
            json={
                "invitation_token": inv1,
                "full_name": "Old Token",
                "phone": "9811111111",
                "password": "Password123!",
            },
        ).status_code
        == 400
    )

    # Expired invitation token rejected
    expired_raw = "expired-token-value-1234567890"
    db_session.add(
        HospitalStaffInvitation(
            hospital_id=hosp.id,
            email="expired@hosp.org",
            token_hash=hash_token(expired_raw),
            invited_by=admin.id,
            expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
    )
    db_session.commit()
    assert (
        client.post(
            "/auth/staff/accept-invitation",
            json={
                "invitation_token": expired_raw,
                "full_name": "Expired Staff",
                "phone": "9811111112",
                "password": "Password123!",
            },
        ).status_code
        == 400
    )

    # Valid latest invitation works
    assert (
        client.post(
            "/auth/staff/accept-invitation",
            json={
                "invitation_token": inv2,
                "full_name": "Nurse Priya",
                "phone": "9811111113",
                "password": "Password123!",
            },
        ).status_code
        == 201
    )

    # Admin rejecting hospital revokes staff ability to publish inventory
    rej = client.patch(
        f"/hospitals/{hosp.id}/verification",
        json={"verification_status": "REJECTED", "rejection_reason": "License expired"},
        headers=admin_h,
    )
    assert rej.status_code == 200
    assert rej.json()["is_verified"] is False
    assert (
        client.post(
            "/inventory/",
            json={
                "blood_group": "O+",
                "units_total": 3,
                "expires_at": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
            },
            headers=staff_h,
        ).status_code
        == 403
    )

    # Public listing excludes rejected hospital; admin sees it
    pub_list = client.get("/hospitals/").json()
    assert all(item["id"] != hosp.id for item in pub_list["items"])
    adm_list = client.get("/hospitals/?verification_status=REJECTED", headers=admin_h).json()
    assert any(item["id"] == hosp.id for item in adm_list["items"])
