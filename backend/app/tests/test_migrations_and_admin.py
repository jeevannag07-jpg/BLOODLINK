"""Alembic migration lifecycle, admin user management, and OpenAPI docs tests."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.core.constants import UserRole


def test_alembic_clean_upgrade_downgrade_cycle(tmp_path: Path):
    backend_dir = Path(__file__).resolve().parents[2]
    db_file = tmp_path / "alembic_clean.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    # Override settings.DATABASE_URL for env.py via environment variable
    import os

    prev_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = db_url
    try:
        from app.core.config import settings

        original_url = settings.DATABASE_URL
        settings.DATABASE_URL = db_url
        try:
            command.upgrade(cfg, "head")
            eng = create_engine(db_url)
            insp = inspect(eng)
            tables = set(insp.get_table_names())
            assert {
                "users",
                "hospitals",
                "hospital_staff_invitations",
                "donor_profiles",
                "donation_records",
                "blood_inventory",
                "inventory_audit_logs",
                "inventory_batch_donations",
                "inventory_daily_snapshots",
                "blood_requests",
                "blood_request_reservations",
                "blood_request_status_history",
                "notifications",
                "audit_logs",
                "alembic_version",
            }.issubset(tables)
            with eng.connect() as conn:
                ver = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
                assert ver == "0005_inventory_batch_donations"
            eng.dispose()

            command.downgrade(cfg, "base")
            command.upgrade(cfg, "head")
        finally:
            settings.DATABASE_URL = original_url
    finally:
        if prev_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev_url


def test_admin_user_deactivation_and_swagger_docs(
    client, user_factory, auth_headers_factory
):
    admin = user_factory(
        email="sys.admin@bloodlink.org", role=UserRole.ADMIN, is_verified=True
    )
    patient = user_factory(email="target.pat@example.com", role=UserRole.PATIENT)

    admin_h = auth_headers_factory(admin)
    pat_h = auth_headers_factory(patient)

    # Non-admin blocked
    assert (
        client.patch(
            f"/admin/users/{patient.id}/status",
            json={"is_active": False},
            headers=pat_h,
        ).status_code
        == 403
    )

    # Admin cannot deactivate self
    assert (
        client.patch(
            f"/admin/users/{admin.id}/status",
            json={"is_active": False},
            headers=admin_h,
        ).status_code
        == 400
    )

    # Deactivating patient revokes existing JWT access immediately
    assert client.get("/auth/me", headers=pat_h).status_code == 200
    deact = client.patch(
        f"/admin/users/{patient.id}/status",
        json={"is_active": False},
        headers=admin_h,
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False
    assert client.get("/auth/me", headers=pat_h).status_code == 401

    # Swagger /docs reachable
    docs_res = client.get("/docs")
    assert docs_res.status_code == 200
    assert "SwaggerUIBundle" in docs_res.text
