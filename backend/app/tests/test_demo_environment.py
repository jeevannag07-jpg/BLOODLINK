"""Tests for the isolated demo environment seeder, shortage scenarios, and isolation."""

from collections import Counter
import os
import pytest

from app.core.constants import ShortageRiskLevel
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory, InventoryAuditLog
from app.scripts import seed_demo_environment as demo_seeder
from app.services.shortage_service import evaluate_shortage_risk


def test_demo_seeder_refuses_postgres_and_prod_db(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-test.neon.tech/neondb")
    with pytest.raises(SystemExit):
        demo_seeder.assert_isolated_demo_target()

    monkeypatch.setenv("DATABASE_URL", "sqlite:///./bloodlink.db")
    with pytest.raises(SystemExit):
        demo_seeder.assert_isolated_demo_target()


def test_demo_seeder_creates_40_batches_5_hospitals_and_4_shortage_levels(tmp_path, monkeypatch):
    demo_db = tmp_path / "bloodlink_demo.db"
    demo_url = f"sqlite:///{demo_db.as_posix()}"
    monkeypatch.setattr(demo_seeder, "DEMO_DB_PATH", demo_db)
    monkeypatch.setattr(demo_seeder, "DEMO_DATABASE_URL", demo_url)
    monkeypatch.setenv("DATABASE_URL", demo_url)

    demo_seeder.init_demo_schema()
    first = demo_seeder.seed_demo_database()
    assert first["hospitals_created"] == 5
    assert first["staff_created"] == 5
    assert first["batches_created"] == 40

    # Idempotent rerun creates 0 duplicates
    second = demo_seeder.seed_demo_database()
    assert second["hospitals_created"] == 0
    assert second["staff_created"] == 0
    assert second["batches_created"] == 0
    assert second["snapshots_created"] == 0

    db = demo_seeder.create_demo_session()
    try:
        hospitals = db.query(Hospital).all()
        assert len(hospitals) == 5
        assert all(h.is_demo for h in hospitals)

        batches = db.query(BloodInventory).all()
        assert len(batches) == 40
        counts = Counter(b.blood_group for b in batches)
        assert dict(counts) == {
            "O+": 7,
            "O-": 5,
            "A+": 6,
            "A-": 4,
            "B+": 6,
            "B-": 4,
            "AB+": 4,
            "AB-": 4,
        }

        reasons = [
            r[0].split(":")[0]
            for r in db.query(InventoryAuditLog.reason)
            .filter(InventoryAuditLog.reason.like("DEMO-BATCH-%"))
            .all()
        ]
        assert len(set(reasons)) == 40

        central = db.query(Hospital).filter(Hospital.registration_number == "DEMO-REG-001").first()
        assert central is not None
        shortage = evaluate_shortage_risk(db, hospital_id=central.id)
        by_group = {(item.blood_group, item.component): item for item in shortage.items}

        assert by_group[("O-", "PRBC")].risk_level == ShortageRiskLevel.HIGH.value
        assert by_group[("A+", "PRBC")].risk_level == ShortageRiskLevel.MODERATE.value
        assert by_group[("B+", "PRBC")].risk_level == ShortageRiskLevel.LOW.value
        assert by_group[("AB-", "PRBC")].risk_level == ShortageRiskLevel.INSUFFICIENT_DATA.value
        assert len(by_group[("O-", "PRBC")].history_points) >= 14
        assert by_group[("O-", "PRBC")].last_snapshot_date is not None
    finally:
        db.close()
