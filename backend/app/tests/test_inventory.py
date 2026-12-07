"""Blood inventory CRUD, expiry calculation, constraints, and isolation tests."""

from datetime import datetime, timedelta, timezone

from app.core.constants import UserRole
from app.models.inventory import BloodInventory


def test_inventory_add_update_archive_and_constraints(
    client, user_factory, hospital_factory, auth_headers_factory
):
    hosp1 = hospital_factory(verified=True)
    hosp2 = hospital_factory(verified=True)
    staff1 = user_factory(
        email="s1@hosp1.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp1.id,
        is_verified=True,
    )
    staff2 = user_factory(
        email="s2@hosp2.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp2.id,
        is_verified=True,
    )
    patient = user_factory(email="p@example.com", role=UserRole.PATIENT)

    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

    # Unauthorized roles rejected
    assert (
        client.post(
            "/inventory/",
            json={"blood_group": "A+", "units_total": 5, "expires_at": future},
            headers=auth_headers_factory(patient),
        ).status_code
        == 403
    )

    # Expired batch rejected on creation
    assert (
        client.post(
            "/inventory/",
            json={"blood_group": "A+", "units_total": 5, "expires_at": past},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 400
    )

    # Invalid stock rejected (expired > total)
    assert (
        client.post(
            "/inventory/",
            json={
                "blood_group": "A+",
                "units_total": 5,
                "units_expired": 6,
                "expires_at": future,
            },
            headers=auth_headers_factory(staff1),
        ).status_code
        == 422
    )

    # Valid stock created
    create_res = client.post(
        "/inventory/",
        json={
            "blood_group": "O-",
            "component": "PRBC",
            "units_total": 10,
            "units_expired": 2,
            "expires_at": future,
        },
        headers=auth_headers_factory(staff1),
    )
    assert create_res.status_code == 201
    inv = create_res.json()
    assert inv["available_units"] == 8
    inv_id = inv["id"]

    # Update stock
    upd_res = client.put(
        f"/inventory/{inv_id}",
        json={"units_total": 12, "units_expired": 3},
        headers=auth_headers_factory(staff1),
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["available_units"] == 9

    # Cross-hospital staff rejected
    assert (
        client.put(
            f"/inventory/{inv_id}",
            json={"units_total": 20},
            headers=auth_headers_factory(staff2),
        ).status_code
        == 403
    )

    # Archive preserves audit trail
    del_res = client.delete(f"/inventory/{inv_id}", headers=auth_headers_factory(staff1))
    assert del_res.status_code == 200
    assert del_res.json()["is_archived"] is True
    assert del_res.json()["available_units"] == 0

    audit_res = client.get(
        f"/inventory/{inv_id}/audit", headers=auth_headers_factory(staff1)
    )
    assert audit_res.status_code == 200
    assert audit_res.json()["total"] == 3  # CREATE, UPDATE, ARCHIVE


def test_dynamically_expired_stock_excluded_without_double_counting(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    hosp = hospital_factory(verified=True)
    staff = user_factory(
        email="exp@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )

    expired_batch = BloodInventory(
        hospital_id=hosp.id,
        blood_group="B+",
        component="WHOLE_BLOOD",
        units_total=10,
        units_reserved=0,
        units_expired=3,
        expires_at=datetime.now(timezone.utc) - timedelta(hours=2),
    )
    db_session.add(expired_batch)
    db_session.commit()
    db_session.refresh(expired_batch)

    assert expired_batch.compute_available_units() == 0
    assert expired_batch.compute_effective_expired_units() == 10

    listed = client.get("/inventory/hospital/me", headers=auth_headers_factory(staff))
    assert listed.status_code == 200
    assert listed.json()["total"] == 0

    listed_all = client.get(
        "/inventory/hospital/me?include_expired=true",
        headers=auth_headers_factory(staff),
    )
    assert listed_all.status_code == 200
    assert listed_all.json()["total"] == 1
    assert listed_all.json()["items"][0]["available_units"] == 0
    assert listed_all.json()["items"][0]["is_expired"] is True


def test_reserved_inventory_protections_and_db_constraints(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    import pytest
    from sqlalchemy.exc import IntegrityError

    hosp = hospital_factory(verified=True)
    staff = user_factory(
        email="guard@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )
    patient = user_factory(email="guard.pat@example.com", role=UserRole.PATIENT)
    staff_h = auth_headers_factory(staff)
    pat_h = auth_headers_factory(patient)

    future = (datetime.now(timezone.utc) + timedelta(days=15)).isoformat()
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

    inv = client.post(
        "/inventory/",
        json={"blood_group": "O+", "units_total": 5, "expires_at": future},
        headers=staff_h,
    ).json()
    inv_id = inv["id"]

    req = client.post(
        "/requests/",
        json={
            "hospital_id": hosp.id,
            "blood_group": "O+",
            "component": "WHOLE_BLOOD",
            "units_requested": 3,
            "patient_location": "Bengaluru",
            "required_by": future,
        },
        headers=pat_h,
    ).json()
    assert (
        client.patch(
            f"/requests/{req['id']}/status",
            json={"status": "CONFIRMED"},
            headers=staff_h,
        ).status_code
        == 200
    )

    # Cannot archive, reduce below reserved, or backdate expiry while reserved > 0
    assert client.delete(f"/inventory/{inv_id}", headers=staff_h).status_code == 409
    assert (
        client.put(
            f"/inventory/{inv_id}",
            json={"units_total": 2},
            headers=staff_h,
        ).status_code
        == 409
    )
    assert (
        client.put(
            f"/inventory/{inv_id}",
            json={"expires_at": past},
            headers=staff_h,
        ).status_code
        == 409
    )

    # DB-level check constraint prevents reserved + expired > total
    bad_batch = BloodInventory(
        hospital_id=hosp.id,
        blood_group="A+",
        component="WHOLE_BLOOD",
        units_total=5,
        units_reserved=3,
        units_expired=3,
        expires_at=datetime.now(timezone.utc) + timedelta(days=10),
    )
    db_session.add(bad_batch)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
