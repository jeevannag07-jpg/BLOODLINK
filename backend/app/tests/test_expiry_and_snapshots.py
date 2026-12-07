"""Tests for Phase 12.1 idempotent EXPIRE event logging and daily inventory snapshots."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from app.core.constants import UserRole
from app.models.inventory import (
    BloodInventory,
    InventoryAuditLog,
    InventoryDailySnapshot,
)
from app.services.inventory_service import record_expired_batches
from app.services.snapshot_service import collect_daily_snapshots


def test_expired_batch_records_single_idempotent_expire_event_and_preserves_reserved(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    hosp = hospital_factory(verified=True)
    staff = user_factory(
        email="expire.staff@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )

    now = datetime.now(timezone.utc)
    # 10 total, 3 reserved, 2 manually expired, expires_at in the past -> 5 newly expired
    batch = BloodInventory(
        hospital_id=hosp.id,
        blood_group="O-",
        component="PRBC",
        units_total=10,
        units_reserved=3,
        units_expired=2,
        expires_at=now - timedelta(hours=3),
    )
    # Archived expired batch must NOT generate an EXPIRE event
    archived_batch = BloodInventory(
        hospital_id=hosp.id,
        blood_group="A+",
        component="WHOLE_BLOOD",
        units_total=4,
        units_reserved=0,
        units_expired=0,
        expires_at=now - timedelta(hours=5),
        is_archived=True,
    )
    db_session.add_all([batch, archived_batch])
    db_session.commit()
    db_session.refresh(batch)

    # First sweep records 1 EXPIRE event with delta_expired=5
    logs_first = record_expired_batches(db_session, now=now, actor_id=staff.id)
    assert len(logs_first) == 1
    assert logs_first[0].inventory_id == batch.id
    assert logs_first[0].hospital_id == hosp.id
    assert logs_first[0].action == "EXPIRE"
    assert logs_first[0].delta_expired == 5
    assert logs_first[0].units_total_after == 10
    assert logs_first[0].units_reserved_after == 3
    assert logs_first[0].units_expired_after == 7

    db_session.refresh(batch)
    assert batch.units_reserved == 3
    assert batch.units_expired == 7
    assert batch.compute_available_units(now) == 0
    assert batch.compute_effective_expired_units(now) == 7

    # Repeated sweep & repeated /inventory/hospital/me reads do NOT duplicate EXPIRE
    logs_second = record_expired_batches(db_session, now=now, actor_id=staff.id)
    assert logs_second == []

    res = client.get(
        "/inventory/hospital/me?include_expired=true",
        headers=auth_headers_factory(staff),
    )
    assert res.status_code == 200

    expire_count = (
        db_session.query(InventoryAuditLog)
        .filter(
            InventoryAuditLog.inventory_id == batch.id,
            InventoryAuditLog.action == "EXPIRE",
        )
        .count()
    )
    assert expire_count == 1
    assert (
        db_session.query(InventoryAuditLog)
        .filter(InventoryAuditLog.inventory_id == archived_batch.id)
        .count()
        == 0
    )


def test_daily_snapshots_aggregation_idempotency_and_demo_isolation(
    hospital_factory, db_session
):
    demo_hosp = hospital_factory(name="Demo Hosp", verified=True)
    demo_hosp.is_demo = True
    real_hosp = hospital_factory(name="Real Hosp", verified=True)
    real_hosp.is_demo = False
    db_session.flush()

    now = datetime.now(timezone.utc)
    # Demo hospital: two different blood groups / components
    b_demo_1 = BloodInventory(
        hospital_id=demo_hosp.id,
        blood_group="O-",
        component="PRBC",
        units_total=10,
        units_reserved=2,
        units_expired=0,
        expires_at=now + timedelta(hours=36),  # expiring within 72h
    )
    b_demo_2 = BloodInventory(
        hospital_id=demo_hosp.id,
        blood_group="O-",
        component="FFP",
        units_total=6,
        units_reserved=0,
        units_expired=0,
        expires_at=now + timedelta(days=20),
    )
    # Non-demo hospital: active batch + expired batch
    b_real_active = BloodInventory(
        hospital_id=real_hosp.id,
        blood_group="A+",
        component="PRBC",
        units_total=12,
        units_reserved=1,
        units_expired=0,
        expires_at=now + timedelta(days=10),
    )
    b_real_expired = BloodInventory(
        hospital_id=real_hosp.id,
        blood_group="A+",
        component="PRBC",
        units_total=4,
        units_reserved=0,
        units_expired=0,
        expires_at=now - timedelta(hours=1),
    )
    db_session.add_all([b_demo_1, b_demo_2, b_real_active, b_real_expired])
    db_session.flush()

    # Simulate a FULFIL audit log today on b_real_active
    db_session.add(
        InventoryAuditLog(
            inventory_id=b_real_active.id,
            hospital_id=real_hosp.id,
            actor_id=None,
            action="FULFIL",
            delta_total=-3,
            delta_reserved=-3,
            delta_expired=0,
            units_total_after=12,
            units_reserved_after=1,
            units_expired_after=0,
            created_at=now,
        )
    )
    db_session.commit()

    # First snapshot run
    summary1 = collect_daily_snapshots(db_session, now=now)
    assert summary1["created"] == 3
    assert summary1["updated"] == 0
    assert summary1["expired_events_recorded"] == 1
    assert summary1["demo_snapshots"] == 2
    assert summary1["operational_snapshots"] == 1

    # Second snapshot run on same date is idempotent (updates, no duplicates)
    summary2 = collect_daily_snapshots(db_session, now=now)
    assert summary2["created"] == 0
    assert summary2["updated"] == 3
    assert summary2["expired_events_recorded"] == 0

    snaps = db_session.query(InventoryDailySnapshot).all()
    assert len(snaps) == 3

    by_key = {(s.hospital_id, s.blood_group, s.component): s for s in snaps}

    s_demo_prbc = by_key[(demo_hosp.id, "O-", "PRBC")]
    assert s_demo_prbc.is_demo is True
    assert s_demo_prbc.available_units == 8
    assert s_demo_prbc.reserved_units == 2
    assert s_demo_prbc.expiring_72h_units == 8

    s_demo_ffp = by_key[(demo_hosp.id, "O-", "FFP")]
    assert s_demo_ffp.is_demo is True
    assert s_demo_ffp.available_units == 6
    assert s_demo_ffp.expiring_72h_units == 0

    s_real = by_key[(real_hosp.id, "A+", "PRBC")]
    assert s_real.is_demo is False
    assert s_real.available_units == 11
    assert s_real.reserved_units == 1
    assert s_real.fulfilled_units_day == 3
    assert s_real.expired_units_day == 4


def test_snapshot_failure_rolls_back_without_corrupting_inventory(
    hospital_factory, db_session
):
    hosp = hospital_factory(verified=True)
    now = datetime.now(timezone.utc)
    batch = BloodInventory(
        hospital_id=hosp.id,
        blood_group="B+",
        component="PRBC",
        units_total=5,
        units_reserved=0,
        units_expired=0,
        expires_at=now - timedelta(hours=1),
    )
    db_session.add(batch)
    db_session.commit()

    with patch.object(db_session, "commit", side_effect=RuntimeError("Simulated DB error")):
        with pytest.raises(RuntimeError, match="Simulated DB error"):
            collect_daily_snapshots(db_session, now=now)

    db_session.expire_all()
    refreshed = db_session.query(BloodInventory).filter(BloodInventory.id == batch.id).first()
    assert refreshed is not None
    assert refreshed.units_expired == 0
    assert db_session.query(InventoryDailySnapshot).count() == 0
