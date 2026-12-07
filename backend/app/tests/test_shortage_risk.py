"""Tests for Phase 12.2 Deterministic Shortage Risk Engine and historical snapshot guard."""

from datetime import datetime, timedelta, timezone

import pytest

from app.core.constants import (
    HistoricalConfidence,
    RequestStatus,
    ReservationStatus,
    ShortageRiskLevel,
    UrgencyLevel,
    UserRole,
)
from app.models.blood_request import BloodRequest, BloodRequestReservation
from app.models.inventory import BloodInventory, InventoryDailySnapshot
from app.services.shortage_service import evaluate_shortage_risk
from app.services.snapshot_service import collect_daily_snapshots


def test_past_snapshot_collection_rejected(db_session):
    now = datetime.now(timezone.utc)
    yesterday = (now - timedelta(days=1)).date()
    with pytest.raises(ValueError, match="past date"):
        collect_daily_snapshots(db_session, snapshot_date=yesterday, now=now)


def test_shortage_scenarios_stock_demand_expiry_and_closed_requests(
    user_factory, hospital_factory, db_session
):
    now = datetime.now(timezone.utc)
    patient = user_factory(email="req.patient@example.com", role=UserRole.PATIENT)

    # Hosp 1: No inventory + open PENDING demand -> HIGH (CURRENT_SHORTAGE)
    h1 = hospital_factory(name="Hosp Zero Stock", verified=True)
    # Hosp 2: Adequate inventory + no open demand -> LOW (ADEQUATE)
    h2 = hospital_factory(name="Hosp Adequate", verified=True)
    # Hosp 3: Low stock (2u) vs high demand (6u) -> HIGH (CURRENT_SHORTAGE)
    h3 = hospital_factory(name="Hosp Low vs High", verified=True)
    # Hosp 4: 5u expiring within 24h + 4u urgent demand -> HIGH (PROJECTED_SHORTAGE)
    h4 = hospital_factory(name="Hosp 24h Expiry", verified=True)
    # Hosp 5: 6u expiring within 72h, no demand -> MODERATE (PROJECTED_SHORTAGE)
    h5 = hospital_factory(name="Hosp 72h Expiry", verified=True)
    # Hosp 6: 0 usable stock + 0 open demand + <14d history -> INSUFFICIENT_DATA
    h6 = hospital_factory(name="Hosp Empty Batch", verified=True)

    db_session.add_all(
        [
            BloodInventory(
                hospital_id=h2.id,
                blood_group="O+",
                component="PRBC",
                units_total=12,
                units_reserved=0,
                units_expired=0,
                expires_at=now + timedelta(days=20),
            ),
            BloodInventory(
                hospital_id=h3.id,
                blood_group="O-",
                component="PRBC",
                units_total=2,
                units_reserved=0,
                units_expired=0,
                expires_at=now + timedelta(days=15),
            ),
            BloodInventory(
                hospital_id=h4.id,
                blood_group="A+",
                component="PLATELETS",
                units_total=5,
                units_reserved=0,
                units_expired=0,
                expires_at=now + timedelta(hours=12),
            ),
            BloodInventory(
                hospital_id=h5.id,
                blood_group="B+",
                component="PRBC",
                units_total=6,
                units_reserved=0,
                units_expired=0,
                expires_at=now + timedelta(hours=48),
            ),
            BloodInventory(
                hospital_id=h6.id,
                blood_group="AB-",
                component="FFP",
                units_total=3,
                units_reserved=0,
                units_expired=3,
                expires_at=now + timedelta(days=10),
            ),
        ]
    )

    # Open, Fulfilled, and Cancelled requests
    db_session.add_all(
        [
            BloodRequest(
                patient_id=patient.id,
                hospital_id=h1.id,
                blood_group="O-",
                component="PRBC",
                units_requested=3,
                urgency=UrgencyLevel.HIGH.value,
                status=RequestStatus.PENDING.value,
                patient_location="Davanagere",
                required_by=now + timedelta(hours=12),
            ),
            # Fulfilled and Cancelled requests at h2 must be EXCLUDED
            BloodRequest(
                patient_id=patient.id,
                hospital_id=h2.id,
                blood_group="O+",
                component="PRBC",
                units_requested=10,
                urgency=UrgencyLevel.NORMAL.value,
                status=RequestStatus.FULFILLED.value,
                patient_location="Davanagere",
                required_by=now + timedelta(days=1),
            ),
            BloodRequest(
                patient_id=patient.id,
                hospital_id=h2.id,
                blood_group="O+",
                component="PRBC",
                units_requested=10,
                urgency=UrgencyLevel.NORMAL.value,
                status=RequestStatus.CANCELLED.value,
                patient_location="Davanagere",
                required_by=now + timedelta(days=1),
            ),
            # High demand at h3
            BloodRequest(
                patient_id=patient.id,
                hospital_id=h3.id,
                blood_group="O-",
                component="PRBC",
                units_requested=6,
                urgency=UrgencyLevel.CRITICAL.value,
                status=RequestStatus.UNDER_REVIEW.value,
                patient_location="Davanagere",
                required_by=now + timedelta(hours=6),
            ),
            # Urgent demand at h4
            BloodRequest(
                patient_id=patient.id,
                hospital_id=h4.id,
                blood_group="A+",
                component="PLATELETS",
                units_requested=4,
                urgency=UrgencyLevel.CRITICAL.value,
                status=RequestStatus.PENDING.value,
                patient_location="Davanagere",
                required_by=now + timedelta(hours=8),
            ),
        ]
    )
    db_session.commit()

    res = evaluate_shortage_risk(db_session, now=now)
    by_hosp = {item.hospital_id: item for item in res.items}

    assert by_hosp[h1.id].risk_level == ShortageRiskLevel.HIGH.value
    assert by_hosp[h1.id].shortage_type == "CURRENT_SHORTAGE"
    assert by_hosp[h1.id].outstanding_demand_units == 3

    assert by_hosp[h2.id].risk_level == ShortageRiskLevel.LOW.value
    assert by_hosp[h2.id].shortage_type == "ADEQUATE"
    assert by_hosp[h2.id].outstanding_demand_units == 0  # Fulfilled & Cancelled excluded

    assert by_hosp[h3.id].risk_level == ShortageRiskLevel.HIGH.value
    assert by_hosp[h3.id].shortage_type == "CURRENT_SHORTAGE"
    assert by_hosp[h3.id].available_units == 2
    assert by_hosp[h3.id].outstanding_demand_units == 6

    assert by_hosp[h4.id].risk_level == ShortageRiskLevel.HIGH.value
    assert by_hosp[h4.id].shortage_type == "PROJECTED_SHORTAGE"
    assert by_hosp[h4.id].expiring_24h_units == 5

    assert by_hosp[h5.id].risk_level == ShortageRiskLevel.MODERATE.value
    assert by_hosp[h5.id].expiring_72h_units == 6

    assert by_hosp[h6.id].risk_level == ShortageRiskLevel.INSUFFICIENT_DATA.value
    assert by_hosp[h6.id].historical_confidence == HistoricalConfidence.INSUFFICIENT_HISTORY.value


def test_reserved_inventory_not_double_counted_against_confirmed_request(
    user_factory, hospital_factory, db_session
):
    now = datetime.now(timezone.utc)
    patient = user_factory(email="res.patient@example.com", role=UserRole.PATIENT)
    hosp = hospital_factory(name="Hosp Reserved Check", verified=True)

    # 10 total, 4 reserved -> 6 usable available
    batch = BloodInventory(
        hospital_id=hosp.id,
        blood_group="B+",
        component="PRBC",
        units_total=10,
        units_reserved=4,
        units_expired=0,
        expires_at=now + timedelta(days=20),
    )
    db_session.add(batch)
    db_session.flush()

    req = BloodRequest(
        patient_id=patient.id,
        hospital_id=hosp.id,
        blood_group="B+",
        component="PRBC",
        units_requested=4,
        urgency=UrgencyLevel.NORMAL.value,
        status=RequestStatus.CONFIRMED.value,
        patient_location="Davanagere",
        required_by=now + timedelta(days=1),
    )
    db_session.add(req)
    db_session.flush()

    db_session.add(
        BloodRequestReservation(
            request_id=req.id,
            inventory_id=batch.id,
            units_reserved=4,
            status=ReservationStatus.ACTIVE.value,
        )
    )
    db_session.commit()

    res = evaluate_shortage_risk(db_session, hospital_id=hosp.id, now=now)
    assert res.total == 1
    item = res.items[0]
    assert item.available_units == 6
    assert item.reserved_units == 4
    # CONFIRMED request's 4 reserved units are already deducted -> 0 remaining unreserved demand
    assert item.outstanding_demand_units == 0
    assert item.risk_level == ShortageRiskLevel.LOW.value


def test_historical_burn_rate_and_demo_isolation(hospital_factory, db_session):
    now = datetime.now(timezone.utc)
    today = now.date()

    real_hosp = hospital_factory(name="Operational Burn Hosp", verified=True)
    real_hosp.is_demo = False
    demo_hosp = hospital_factory(name="Demo Burn Hosp", verified=True)
    demo_hosp.is_demo = True
    db_session.flush()

    # Operational hospital has 8 units available, 0 open requests, and 15 days of snapshots
    # with 5 units/day burn -> 8 / 5 = 1.6 days_of_supply -> HIGH (PROJECTED_SHORTAGE)
    db_session.add_all(
        [
            BloodInventory(
                hospital_id=real_hosp.id,
                blood_group="O+",
                component="PRBC",
                units_total=8,
                units_reserved=0,
                units_expired=0,
                expires_at=now + timedelta(days=20),
            ),
            BloodInventory(
                hospital_id=demo_hosp.id,
                blood_group="O+",
                component="PRBC",
                units_total=8,
                units_reserved=0,
                units_expired=0,
                expires_at=now + timedelta(days=20),
            ),
        ]
    )

    for offset in range(1, 16):
        snap_day = today - timedelta(days=offset)
        # 15 operational snapshot days (4 fulfilled + 1 expired = 5 burn/day)
        db_session.add(
            InventoryDailySnapshot(
                snapshot_date=snap_day,
                captured_at=now - timedelta(days=offset),
                hospital_id=real_hosp.id,
                blood_group="O+",
                component="PRBC",
                available_units=10,
                reserved_units=0,
                expiring_72h_units=0,
                fulfilled_units_day=4,
                expired_units_day=1,
                is_demo=False,
            )
        )
        # Seeded demo snapshots on the demo hospital must stay isolated
        db_session.add(
            InventoryDailySnapshot(
                snapshot_date=snap_day,
                captured_at=now - timedelta(days=offset),
                hospital_id=demo_hosp.id,
                blood_group="O+",
                component="PRBC",
                available_units=10,
                reserved_units=0,
                expiring_72h_units=0,
                fulfilled_units_day=1,
                expired_units_day=0,
                is_demo=True,
            )
        )
    db_session.commit()

    res = evaluate_shortage_risk(db_session, now=now)
    assert res.operational_count == 1
    assert res.demo_count == 1

    by_id = {i.hospital_id: i for i in res.items}
    real_item = by_id[real_hosp.id]
    assert real_item.is_demo is False
    assert real_item.data_label == "OPERATIONAL"
    assert real_item.observed_history_days == 15
    assert real_item.historical_confidence == HistoricalConfidence.LOW_HISTORY.value
    assert real_item.avg_daily_burn_7d == 5.0
    assert real_item.avg_daily_burn_30d == 5.0
    assert real_item.days_of_supply == 1.6
    assert real_item.risk_level == ShortageRiskLevel.HIGH.value
    assert real_item.shortage_type == "PROJECTED_SHORTAGE"

    demo_item = by_id[demo_hosp.id]
    assert demo_item.is_demo is True
    assert demo_item.data_label == "SIMULATED / DEMO"
    assert demo_item.avg_daily_burn_7d == 1.0  # Not polluted by operational 5.0/day


def test_shortage_risk_api_endpoint_and_rbac(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    now = datetime.now(timezone.utc)
    hosp = hospital_factory(name="API Hosp", city="Davanagere", verified=True)
    staff = user_factory(
        email="shortage.staff@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )
    patient = user_factory(email="shortage.patient@example.com", role=UserRole.PATIENT)

    db_session.add(
        BloodInventory(
            hospital_id=hosp.id,
            blood_group="O-",
            component="PRBC",
            units_total=10,
            units_reserved=0,
            units_expired=0,
            expires_at=now + timedelta(days=20),
        )
    )
    db_session.commit()

    # Unauthenticated rejected
    assert client.get("/shortage/risk").status_code == 401
    # Patient role rejected
    assert (
        client.get("/shortage/risk", headers=auth_headers_factory(patient)).status_code
        == 403
    )

    res = client.get(
        "/shortage/risk",
        params={"city": "Davanagere", "blood_group": "O-", "include_demo": "false"},
        headers=auth_headers_factory(staff),
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    assert body["operational_count"] == 1
    assert body["demo_count"] == 0
    item = body["items"][0]
    assert item["hospital_id"] == hosp.id
    assert item["blood_group"] == "O-"
    assert item["risk_level"] == ShortageRiskLevel.LOW.value
    assert "disclaimer" in body


def test_historical_confidence_14_30_90_day_thresholds(hospital_factory, db_session):
    now = datetime.now(timezone.utc)
    today = now.date()

    def _setup_hosp_with_days(name: str, num_days: int) -> int:
        hosp = hospital_factory(name=name, verified=True)
        db_session.add(
            BloodInventory(
                hospital_id=hosp.id,
                blood_group="O-",
                component="PRBC",
                units_total=30,
                units_reserved=0,
                units_expired=0,
                expires_at=now + timedelta(days=25),
            )
        )
        for offset in range(1, num_days + 1):
            # Recent 7 days burn 2u/day; older days (8..90) burn 5u/day
            burn = 2 if offset <= 7 else 5
            db_session.add(
                InventoryDailySnapshot(
                    snapshot_date=today - timedelta(days=offset),
                    captured_at=now - timedelta(days=offset),
                    hospital_id=hosp.id,
                    blood_group="O-",
                    component="PRBC",
                    available_units=30,
                    reserved_units=0,
                    expiring_72h_units=0,
                    fulfilled_units_day=burn,
                    expired_units_day=0,
                    is_demo=False,
                )
            )
        db_session.flush()
        return hosp.id

    h13 = _setup_hosp_with_days("Hosp 13d", 13)
    h14 = _setup_hosp_with_days("Hosp 14d", 14)
    h30 = _setup_hosp_with_days("Hosp 30d", 30)
    h90 = _setup_hosp_with_days("Hosp 90d", 90)
    db_session.commit()

    res = evaluate_shortage_risk(db_session, now=now)
    by_id = {i.hospital_id: i for i in res.items}

    assert by_id[h13].observed_history_days == 13
    assert by_id[h13].historical_confidence == HistoricalConfidence.INSUFFICIENT_HISTORY.value
    assert by_id[h13].days_of_supply is None

    assert by_id[h14].observed_history_days == 14
    assert by_id[h14].historical_confidence == HistoricalConfidence.LOW_HISTORY.value

    assert by_id[h30].observed_history_days == 30
    assert by_id[h30].historical_confidence == HistoricalConfidence.MODERATE_HISTORY.value

    assert by_id[h90].observed_history_days == 90
    assert by_id[h90].historical_confidence == HistoricalConfidence.HIGH_HISTORY.value
    # 7-day window uses 2u/day; 30-day window includes 7*2 + 23*5 = 129 / 30 = 4.3 u/day
    assert by_id[h90].avg_daily_burn_7d == 2.0
    assert by_id[h90].avg_daily_burn_30d == 4.3
    assert by_id[h90].days_of_supply == 15.0


def test_shortage_risk_hospital_level_rbac_and_rejected_request_exclusion(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    now = datetime.now(timezone.utc)
    hosp1 = hospital_factory(name="RBAC Hosp 1", city="Davanagere", verified=True)
    hosp2 = hospital_factory(name="RBAC Hosp 2", city="Davanagere", verified=True)
    staff1 = user_factory(
        email="rbac.staff1@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp1.id,
        is_verified=True,
    )
    admin = user_factory(
        email="rbac.admin@bloodlink.org",
        role=UserRole.ADMIN,
        is_verified=True,
    )
    patient = user_factory(email="rbac.patient@example.com", role=UserRole.PATIENT)

    db_session.add_all(
        [
            BloodInventory(
                hospital_id=hosp1.id,
                blood_group="O-",
                component="PRBC",
                units_total=10,
                units_reserved=0,
                units_expired=0,
                expires_at=now + timedelta(days=20),
            ),
            BloodInventory(
                hospital_id=hosp2.id,
                blood_group="O-",
                component="PRBC",
                units_total=10,
                units_reserved=0,
                units_expired=0,
                expires_at=now + timedelta(days=20),
            ),
            # REJECTED O- request at hosp1 must be excluded
            BloodRequest(
                patient_id=patient.id,
                hospital_id=hosp1.id,
                blood_group="O-",
                component="PRBC",
                units_requested=5,
                urgency=UrgencyLevel.HIGH.value,
                status=RequestStatus.REJECTED.value,
                patient_location="Davanagere",
                required_by=now + timedelta(hours=12),
            ),
            # Cross-group A+ request at hosp1 must not affect O-
            BloodRequest(
                patient_id=patient.id,
                hospital_id=hosp1.id,
                blood_group="A+",
                component="PRBC",
                units_requested=4,
                urgency=UrgencyLevel.NORMAL.value,
                status=RequestStatus.PENDING.value,
                patient_location="Davanagere",
                required_by=now + timedelta(days=1),
            ),
        ]
    )
    db_session.commit()

    # Staff1 without hospital_id sees ONLY hosp1 (even with city="Davanagere")
    res_staff = client.get(
        "/shortage/risk",
        params={"city": "Davanagere", "blood_group": "O-", "include_demo": "true"},
        headers=auth_headers_factory(staff1),
    )
    assert res_staff.status_code == 200
    body_staff = res_staff.json()
    assert body_staff["total"] == 1
    assert body_staff["items"][0]["hospital_id"] == hosp1.id
    assert body_staff["items"][0]["outstanding_demand_units"] == 0

    # Staff1 requesting hosp2 explicitly is blocked with 403
    assert (
        client.get(
            "/shortage/risk",
            params={"hospital_id": hosp2.id},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 403
    )

    # Admin can inspect across both hospitals
    res_admin = client.get(
        "/shortage/risk",
        params={"city": "Davanagere", "blood_group": "O-", "include_demo": "false"},
        headers=auth_headers_factory(admin),
    )
    assert res_admin.status_code == 200
    assert res_admin.json()["total"] == 2

