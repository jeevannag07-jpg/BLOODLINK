"""Tests for the guarded cloud-demo seeder safety checks and idempotency."""

import pytest

from app.core.constants import HospitalVerificationStatus
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory
from app.scripts.seed_cloud_demo import (
    seed_cloud_demo_database,
    validate_cloud_demo_target,
)


def test_cloud_demo_seeder_refuses_production_and_sqlite_urls():
    # Rejects SQLite
    with pytest.raises(SystemExit):
        validate_cloud_demo_target(
            database_url="sqlite:///./bloodlink_demo.db",
            expected_db_host="bloodlink",
            confirm_flag=True,
            confirm_env="YES",
            staff_password="StrongDemoPassword#2026",
        )

    # Rejects production Neon project / endpoint markers
    with pytest.raises(SystemExit):
        validate_cloud_demo_target(
            database_url="postgresql://u:p@ep-noisy-unit-bi8a7vre-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require",
            expected_db_host="ep-noisy-unit",
            confirm_flag=True,
            confirm_env="YES",
            staff_password="StrongDemoPassword#2026",
        )

    # Rejects host mismatch
    with pytest.raises(SystemExit):
        validate_cloud_demo_target(
            database_url="postgresql://u:p@ep-demo-123.ap-southeast-1.aws.neon.tech/neondb?sslmode=require",
            expected_db_host="ep-wrong-host",
            confirm_flag=True,
            confirm_env="YES",
            staff_password="StrongDemoPassword#2026",
        )

    # Rejects weak/missing password
    with pytest.raises(SystemExit):
        validate_cloud_demo_target(
            database_url="postgresql://u:p@ep-demo-123.ap-southeast-1.aws.neon.tech/neondb?sslmode=require",
            expected_db_host="ep-demo-123",
            confirm_flag=True,
            confirm_env="YES",
            staff_password="short",
        )

    # Accepts valid isolated demo PostgreSQL target
    host = validate_cloud_demo_target(
        database_url="postgresql://u:p@ep-demo-123-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require",
        expected_db_host="ep-demo-123",
        confirm_flag=True,
        confirm_env="YES",
        staff_password="StrongDemoPassword#2026",
    )
    assert "ep-demo-123" in host


def test_cloud_demo_seeder_requires_empty_db_and_is_idempotent(db_session):
    # First seed on empty DB succeeds
    first = seed_cloud_demo_database(
        db_session,
        staff_password="StrongDemoPassword#2026",
        allow_existing_demo=False,
    )
    assert first["hospitals_created"] == 5
    assert first["staff_created"] == 5
    assert first["batches_created"] == 40
    assert db_session.query(BloodInventory).count() == 40

    # Rerunning without --allow-existing-demo is refused
    with pytest.raises(SystemExit):
        seed_cloud_demo_database(
            db_session,
            staff_password="StrongDemoPassword#2026",
            allow_existing_demo=False,
        )

    # Rerunning with --allow-existing-demo is idempotent
    second = seed_cloud_demo_database(
        db_session,
        staff_password="StrongDemoPassword#2026",
        allow_existing_demo=True,
    )
    assert second["hospitals_created"] == 0
    assert second["batches_created"] == 0
    assert db_session.query(BloodInventory).count() == 40

    # Operational (is_demo=False) hospital blocks rerun even with allow_existing_demo=True
    db_session.add(
        Hospital(
            name="Real Hospital",
            registration_number="REAL-REG-001",
            address="1 Real St",
            city="Bengaluru",
            state="Karnataka",
            pincode="560001",
            phone="9999999999",
            email="real@hospital.org",
            is_demo=False,
            verification_status=HospitalVerificationStatus.VERIFIED.value,
            is_verified=True,
            is_active=True,
        )
    )
    db_session.commit()

    with pytest.raises(SystemExit):
        seed_cloud_demo_database(
            db_session,
            staff_password="StrongDemoPassword#2026",
            allow_existing_demo=True,
        )
