"""Notification isolation, health check, and OpenAPI schema tests."""

from datetime import datetime, timedelta, timezone

from app.core.constants import UserRole


def test_notifications_user_isolation_and_read_status(
    client, user_factory, hospital_factory, auth_headers_factory
):
    hosp = hospital_factory(verified=True)
    staff = user_factory(
        email="notif.staff@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )
    patient1 = user_factory(email="notif.p1@example.com", role=UserRole.PATIENT)
    patient2 = user_factory(email="notif.p2@example.com", role=UserRole.PATIENT)

    future = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    req = client.post(
        "/requests/",
        json={
            "hospital_id": hosp.id,
            "blood_group": "O+",
            "component": "WHOLE_BLOOD",
            "units_requested": 1,
            "patient_location": "Bengaluru",
            "required_by": future,
        },
        headers=auth_headers_factory(patient1),
    ).json()

    # Staff received NEW_BLOOD_REQUEST notification
    staff_notifs = client.get(
        "/notifications/me", headers=auth_headers_factory(staff)
    ).json()
    assert staff_notifs["total"] == 1
    assert staff_notifs["unread_count"] == 1
    staff_notif_id = staff_notifs["items"][0]["id"]

    # Another user cannot mark staff's notification read
    assert (
        client.patch(
            f"/notifications/{staff_notif_id}/read",
            headers=auth_headers_factory(patient2),
        ).status_code
        == 403
    )

    # Staff marks own notification read
    read_res = client.patch(
        f"/notifications/{staff_notif_id}/read",
        headers=auth_headers_factory(staff),
    )
    assert read_res.status_code == 200
    assert read_res.json()["is_read"] is True

    # Staff transitions request -> patient1 gets notification
    client.patch(
        f"/requests/{req['id']}/status",
        json={"status": "UNDER_REVIEW"},
        headers=auth_headers_factory(staff),
    )
    pat1_notifs = client.get(
        "/notifications/me", headers=auth_headers_factory(patient1)
    ).json()
    assert pat1_notifs["total"] == 1
    assert pat1_notifs["items"][0]["event_type"] == "REQUEST_UNDER_REVIEW"

    # Patient2 has zero notifications
    pat2_notifs = client.get(
        "/notifications/me", headers=auth_headers_factory(patient2)
    ).json()
    assert pat2_notifs["total"] == 0


def test_health_and_openapi_tags(client):
    home = client.get("/")
    assert home.status_code == 200
    assert home.json()["status"] == "running"

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert health.json()["database"] == "connected"

    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    paths = schema.json()["paths"]
    assert "/auth/register" in paths
    assert "/donors/profile" in paths
    assert "/hospitals/register" in paths
    assert "/inventory/" in paths
    assert "/requests/" in paths
    assert "/search/blood" in paths
    assert "/notifications/me" in paths


def test_cors_preflight_and_admin_audit_logs(client, user_factory, auth_headers_factory):
    cors_res = client.options(
        "/search/blood",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert cors_res.status_code == 200
    assert cors_res.headers.get("access-control-allow-origin") == "http://localhost:3000"

    admin = user_factory(email="audit.admin@bloodlink.org", role=UserRole.ADMIN, is_verified=True)
    patient = user_factory(email="audit.pat@bloodlink.org", role=UserRole.PATIENT)

    assert (
        client.get("/admin/audit-logs", headers=auth_headers_factory(patient)).status_code
        == 403
    )
    logs_res = client.get("/admin/audit-logs", headers=auth_headers_factory(admin))
    assert logs_res.status_code == 200
    assert "items" in logs_res.json()
