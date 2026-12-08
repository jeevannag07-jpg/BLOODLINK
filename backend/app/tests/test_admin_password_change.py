"""Tests for the admin-only password rotation script."""

import pytest

from app.core.constants import UserRole
from app.core.security import hash_password
from app.models.audit_log import AuditLog
from app.models.user import User
from app.scripts.change_admin_password import change_admin_password


def test_admin_password_change_rotates_hash_and_invalidates_old_password(client, db_session):
    old_pw = "InitialAdmin#2026"
    new_pw = "RotatedAdmin#2026"

    admin = User(
        full_name="Prod Admin",
        email="admin-rotate@example.org",
        phone="9999900001",
        password_hash=hash_password(old_pw),
        role=UserRole.ADMIN.value,
        is_active=True,
        is_verified=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)

    # Old password works before rotation
    res_before = client.post(
        "/auth/login",
        json={"email": "admin-rotate@example.org", "password": old_pw},
    )
    assert res_before.status_code == 200

    updated = change_admin_password(
        db_session,
        email="admin-rotate@example.org",
        current_password=old_pw,
        new_password=new_pw,
    )
    assert updated.id == admin.id
    assert updated.password_hash.startswith("$argon2")
    assert db_session.query(User).filter(User.role == UserRole.ADMIN.value).count() == 1

    # Old password no longer works
    res_old = client.post(
        "/auth/login",
        json={"email": "admin-rotate@example.org", "password": old_pw},
    )
    assert res_old.status_code == 401

    # New password works
    res_new = client.post(
        "/auth/login",
        json={"email": "admin-rotate@example.org", "password": new_pw},
    )
    assert res_new.status_code == 200
    assert res_new.json()["user"]["role"] == UserRole.ADMIN.value

    audit = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "ADMIN_PASSWORD_CHANGED_CLI", AuditLog.entity_id == admin.id)
        .first()
    )
    assert audit is not None
    assert new_pw not in (audit.details or "")
    assert old_pw not in (audit.details or "")


def test_admin_password_change_rejects_wrong_current_password(db_session):
    admin = User(
        full_name="Prod Admin",
        email="admin-wrong@example.org",
        phone="9999900002",
        password_hash=hash_password("CorrectAdmin#2026"),
        role=UserRole.ADMIN.value,
        is_active=True,
        is_verified=True,
    )
    db_session.add(admin)
    db_session.commit()

    with pytest.raises(ValueError, match="Current password is incorrect"):
        change_admin_password(
            db_session,
            email="admin-wrong@example.org",
            current_password="WrongPassword#123",
            new_password="NewAdmin#2026",
        )


def test_admin_password_change_rejects_non_admin_account(db_session):
    patient = User(
        full_name="Patient User",
        email="patient-no-rotate@example.org",
        phone="9999900003",
        password_hash=hash_password("PatientPass#2026"),
        role=UserRole.PATIENT.value,
        is_active=True,
        is_verified=True,
    )
    db_session.add(patient)
    db_session.commit()

    with pytest.raises(ValueError, match="restricted to ADMIN accounts"):
        change_admin_password(
            db_session,
            email="patient-no-rotate@example.org",
            current_password="PatientPass#2026",
            new_password="NewPatient#2026",
        )
