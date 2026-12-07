"""Authentication and authorization tests."""

from datetime import timedelta

from app.core.constants import UserRole
from app.core.security import create_access_token


def test_register_patient_and_donor_success(client):
    res = client.post(
        "/auth/register",
        json={
            "full_name": "  Asha Rao  ",
            "email": "  Asha.Rao@Example.COM ",
            "phone": "9876543210",
            "password": "Password123!",
            "role": "PATIENT",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["email"] == "asha.rao@example.com"
    assert data["full_name"] == "Asha Rao"
    assert data["role"] == "PATIENT"
    assert "password_hash" not in data

    donor_res = client.post(
        "/auth/register",
        json={
            "full_name": "Ravi Kumar",
            "email": "ravi.donor@example.com",
            "phone": "9876543211",
            "password": "Password123!",
            "role": "DONOR",
        },
    )
    assert donor_res.status_code == 201
    assert donor_res.json()["role"] == "DONOR"


def test_public_registration_blocks_staff_and_admin_roles(client):
    for role in ("HOSPITAL_STAFF", "ADMIN"):
        res = client.post(
            "/auth/register",
            json={
                "full_name": "Blocked User",
                "email": f"{role.lower()}@example.com",
                "phone": "9876543210",
                "password": "Password123!",
                "role": role,
            },
        )
        assert res.status_code == 422


def test_duplicate_email_rejected(client):
    payload = {
        "full_name": "Dup User",
        "email": "dup@example.com",
        "phone": "9876543210",
        "password": "Password123!",
        "role": "PATIENT",
    }
    assert client.post("/auth/register", json=payload).status_code == 201
    dup_payload = {**payload, "email": "DUP@example.com"}
    res = client.post("/auth/register", json=dup_payload)
    assert res.status_code == 409


def test_login_json_and_oauth2_token_success(client):
    client.post(
        "/auth/register",
        json={
            "full_name": "Login User",
            "email": "login@example.com",
            "phone": "9876543210",
            "password": "Password123!",
            "role": "PATIENT",
        },
    )

    json_res = client.post(
        "/auth/login",
        json={"email": "LOGIN@example.com", "password": "Password123!"},
    )
    assert json_res.status_code == 200
    body = json_res.json()
    assert body["token_type"] == "bearer"
    assert "access_token" in body
    assert body["user"]["email"] == "login@example.com"
    assert "password_hash" not in body["user"]

    token_res = client.post(
        "/auth/token",
        data={"username": "login@example.com", "password": "Password123!"},
    )
    assert token_res.status_code == 200
    assert "access_token" in token_res.json()


def test_invalid_password_and_unknown_email_return_generic_401(client):
    client.post(
        "/auth/register",
        json={
            "full_name": "Safe User",
            "email": "safe@example.com",
            "phone": "9876543210",
            "password": "Password123!",
            "role": "PATIENT",
        },
    )
    wrong_pw = client.post(
        "/auth/login",
        json={"email": "safe@example.com", "password": "WrongPassword!"},
    )
    unknown = client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401
    assert unknown.status_code == 401
    assert wrong_pw.json()["detail"] == unknown.json()["detail"]


def test_inactive_user_cannot_authenticate(client, user_factory, auth_headers_factory):
    inactive = user_factory(
        email="inactive@example.com",
        role=UserRole.PATIENT,
        is_active=False,
    )
    login_res = client.post(
        "/auth/login",
        json={"email": "inactive@example.com", "password": "StrongPass123!"},
    )
    assert login_res.status_code == 403

    me_res = client.get("/auth/me", headers=auth_headers_factory(inactive))
    assert me_res.status_code == 401


def test_invalid_and_expired_token_rejected_and_me_works(client, user_factory, auth_headers_factory):
    user = user_factory(email="me@example.com", role=UserRole.DONOR)

    assert client.get("/auth/me").status_code == 401
    assert (
        client.get("/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code
        == 401
    )

    expired_token = create_access_token(
        {"sub": str(user.id), "role": user.role},
        expires_delta=timedelta(minutes=-5),
    )
    assert (
        client.get("/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code
        == 401
    )

    ok_res = client.get("/auth/me", headers=auth_headers_factory(user))
    assert ok_res.status_code == 200
    assert ok_res.json()["email"] == "me@example.com"


def test_login_rate_limiting_blocks_brute_force(client, user_factory):
    user_factory(email="victim@example.com", role=UserRole.PATIENT)
    for _ in range(10):
        res = client.post(
            "/auth/login",
            json={"email": "victim@example.com", "password": "BadPassword1"},
        )
        assert res.status_code == 401

    throttled = client.post(
        "/auth/login",
        json={"email": "victim@example.com", "password": "BadPassword1"},
    )
    assert throttled.status_code == 429
