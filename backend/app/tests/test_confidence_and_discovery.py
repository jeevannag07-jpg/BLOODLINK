"""Automated tests for Blood Availability Confidence Engine and Intelligent Hospital Discovery."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.core.constants import ConfidenceLevel, UserRole
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory
from app.services.confidence_service import evaluate_inventory_confidence


def _make_hospital(*, verified: bool = True, active: bool = True) -> Hospital:
    return Hospital(
        id=1,
        name="Test Hospital",
        registration_number="REG-001",
        address="1 Main Road",
        city="Bengaluru",
        state="Karnataka",
        pincode="560001",
        phone="08011112222",
        email="hosp@example.com",
        verification_status="VERIFIED" if verified else "PENDING",
        is_verified=verified,
        is_active=active,
    )


def _make_batch(
    *,
    units_total: int = 10,
    units_reserved: int = 0,
    units_expired: int = 0,
    hours_ago: float = 2.0,
    expires_in_days: float = 14.0,
    is_archived: bool = False,
    missing_updated_at: bool = False,
    now: datetime,
):
    batch = BloodInventory(
        id=1,
        hospital_id=1,
        blood_group="O-",
        component="PRBC",
        units_total=units_total,
        units_reserved=units_reserved,
        units_expired=units_expired,
        expires_at=now + timedelta(days=expires_in_days),
        is_archived=is_archived,
    )
    batch.updated_at = None if missing_updated_at else (now - timedelta(hours=hours_ago))
    return batch


def test_confidence_engine_classifications_and_edge_cases():
    now = datetime.now(timezone.utc)
    verified_hosp = _make_hospital(verified=True, active=True)
    unverified_hosp = _make_hospital(verified=False, active=True)

    # 1. Fresh inventory -> HIGH CONFIDENCE
    fresh_res = evaluate_inventory_confidence(
        hospital=verified_hosp,
        batches=[_make_batch(units_total=8, hours_ago=2, expires_in_days=15, now=now)],
        required_units=4,
        audit_log_count=1,
        now=now,
    )
    assert fresh_res.confidence_level == ConfidenceLevel.HIGH_CONFIDENCE.value
    assert fresh_res.freshness_status == "FRESH"
    assert len(fresh_res.confidence_reasons) >= 2

    # 2. Stale inventory (> 72h) -> LOW CONFIDENCE
    stale_res = evaluate_inventory_confidence(
        hospital=verified_hosp,
        batches=[_make_batch(units_total=8, hours_ago=96, expires_in_days=15, now=now)],
        required_units=2,
        now=now,
    )
    assert stale_res.confidence_level == ConfidenceLevel.LOW_CONFIDENCE.value
    assert stale_res.freshness_status == "STALE"

    # 3. Missing timestamps -> LOW CONFIDENCE
    missing_ts_res = evaluate_inventory_confidence(
        hospital=verified_hosp,
        batches=[_make_batch(units_total=5, missing_updated_at=True, now=now)],
        now=now,
    )
    assert missing_ts_res.confidence_level == ConfidenceLevel.LOW_CONFIDENCE.value

    # 4. Unverified hospital -> UNVERIFIED
    unver_res = evaluate_inventory_confidence(
        hospital=unverified_hosp,
        batches=[_make_batch(units_total=10, hours_ago=1, now=now)],
        now=now,
    )
    assert unver_res.confidence_level == ConfidenceLevel.UNVERIFIED.value

    # 5. Expired inventory -> LOW CONFIDENCE (0 available)
    exp_res = evaluate_inventory_confidence(
        hospital=verified_hosp,
        batches=[_make_batch(units_total=10, expires_in_days=-1, now=now)],
        now=now,
    )
    assert exp_res.confidence_level == ConfidenceLevel.LOW_CONFIDENCE.value

    # 6. Archived batches -> LOW CONFIDENCE (0 available)
    arch_res = evaluate_inventory_confidence(
        hospital=verified_hosp,
        batches=[_make_batch(units_total=10, is_archived=True, now=now)],
        now=now,
    )
    assert arch_res.confidence_level == ConfidenceLevel.LOW_CONFIDENCE.value

    # 7. Reserved quantities fully consume stock -> LOW CONFIDENCE
    res_only = evaluate_inventory_confidence(
        hospital=verified_hosp,
        batches=[_make_batch(units_total=5, units_reserved=5, now=now)],
        now=now,
    )
    assert res_only.confidence_level == ConfidenceLevel.LOW_CONFIDENCE.value

    # 8. Partial availability (fresh) -> MODERATE CONFIDENCE
    partial_res = evaluate_inventory_confidence(
        hospital=verified_hosp,
        batches=[_make_batch(units_total=2, hours_ago=1, now=now)],
        required_units=5,
        now=now,
    )
    assert partial_res.confidence_level == ConfidenceLevel.MODERATE_CONFIDENCE.value

    # 9. Invalid quantities -> LOW CONFIDENCE
    invalid_batch = SimpleNamespace(
        is_archived=False,
        is_batch_expired=lambda _now=None: False,
        units_total=5,
        units_reserved=4,
        units_expired=3,
        updated_at=now,
        expires_at=now + timedelta(days=10),
        compute_available_units=lambda _now=None: 0,
    )
    inv_res = evaluate_inventory_confidence(
        hospital=verified_hosp,
        batches=[invalid_batch],  # type: ignore[list-item]
        now=now,
    )
    assert inv_res.confidence_level == ConfidenceLevel.LOW_CONFIDENCE.value

    # 10. Multiple batches (one expiring soon <72h, one longer) -> MODERATE CONFIDENCE + expiring_soon_units
    multi_res = evaluate_inventory_confidence(
        hospital=verified_hosp,
        batches=[
            _make_batch(units_total=3, hours_ago=2, expires_in_days=2, now=now),
            _make_batch(units_total=5, hours_ago=1, expires_in_days=20, now=now),
        ],
        required_units=4,
        now=now,
    )
    assert multi_res.confidence_level == ConfidenceLevel.MODERATE_CONFIDENCE.value
    assert multi_res.expiring_soon_units == 3


def test_intelligent_hospital_discovery_ranking_and_partial(
    client, hospital_factory, db_session
):
    now = datetime.now(timezone.utc)

    hosp_fresh_exact = hospital_factory(
        name="Alpha Fresh Exact PIN",
        city="Bengaluru",
        pincode="560001",
        verified=True,
        active=True,
    )
    hosp_stale = hospital_factory(
        name="Beta Stale Stock",
        city="Bengaluru",
        pincode="560002",
        verified=True,
        active=True,
    )
    hosp_partial = hospital_factory(
        name="Gamma Partial Stock",
        city="Bengaluru",
        pincode="560001",
        verified=True,
        active=True,
    )
    hosp_unverified = hospital_factory(
        name="Delta Unverified",
        city="Bengaluru",
        pincode="560001",
        verified=False,
        active=True,
    )

    b_fresh = BloodInventory(
        hospital_id=hosp_fresh_exact.id,
        blood_group="O-",
        component="PRBC",
        units_total=6,
        units_reserved=0,
        units_expired=0,
        expires_at=now + timedelta(days=20),
    )
    b_stale = BloodInventory(
        hospital_id=hosp_stale.id,
        blood_group="O-",
        component="PRBC",
        units_total=12,
        units_reserved=0,
        units_expired=0,
        expires_at=now + timedelta(days=20),
    )
    b_partial = BloodInventory(
        hospital_id=hosp_partial.id,
        blood_group="O-",
        component="PRBC",
        units_total=2,
        units_reserved=0,
        units_expired=0,
        expires_at=now + timedelta(days=20),
    )
    b_unver = BloodInventory(
        hospital_id=hosp_unverified.id,
        blood_group="O-",
        component="PRBC",
        units_total=20,
        units_reserved=0,
        units_expired=0,
        expires_at=now + timedelta(days=20),
    )

    db_session.add_all([b_fresh, b_stale, b_partial, b_unver])
    db_session.commit()

    # Backdate stale batch updated_at via SQLAlchemy update
    db_session.query(BloodInventory).filter(BloodInventory.id == b_stale.id).update(
        {"updated_at": now - timedelta(hours=100)}
    )
    db_session.commit()

    # Search min_units=4 with include_partial=True
    res = client.get(
        "/search/blood?blood_group=O-&component=PRBC&city=Bengaluru&min_units=4&include_partial=true"
    )
    assert res.status_code == 200
    body = res.json()
    names = [r["hospital_name"] for r in body["results"]]
    assert "Delta Unverified" not in names
    assert names == ["Alpha Fresh Exact PIN", "Beta Stale Stock", "Gamma Partial Stock"]

    first, second, third = body["results"]
    assert first["confidence_level"] == ConfidenceLevel.HIGH_CONFIDENCE.value
    assert first["fulfills_requested_quantity"] is True
    assert first["distance_km"] is None  # Never invents coordinates
    assert len(first["recommendation_reasons"]) >= 2

    assert second["confidence_level"] == ConfidenceLevel.LOW_CONFIDENCE.value
    assert second["freshness_status"] == "STALE"

    assert third["fulfills_requested_quantity"] is False
    assert third["availability_status"] == "PARTIAL_STOCK"

    # Invalid parameters rejected
    assert client.get("/search/blood?min_units=0").status_code == 422
    assert client.get("/search/blood?blood_group=INVALID").status_code == 422


def test_discovery_reflects_inventory_updates_and_request_reservations(
    client, user_factory, hospital_factory, auth_headers_factory
):
    hosp = hospital_factory(verified=True, active=True, city="Bengaluru", pincode="560001")
    staff = user_factory(
        email="disc.staff@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )
    patient = user_factory(email="disc.pat@example.com", role=UserRole.PATIENT)
    staff_h = auth_headers_factory(staff)
    pat_h = auth_headers_factory(patient)

    # Patient cannot create inventory (403)
    future = (datetime.now(timezone.utc) + timedelta(days=15)).isoformat()
    assert (
        client.post(
            "/inventory/",
            json={"blood_group": "B+", "component": "PRBC", "units_total": 5, "expires_at": future},
            headers=pat_h,
        ).status_code
        == 403
    )

    inv = client.post(
        "/inventory/",
        json={"blood_group": "B+", "component": "PRBC", "units_total": 5, "expires_at": future},
        headers=staff_h,
    )
    assert inv.status_code == 201
    inv_id = inv.json()["id"]

    # Search reflects 5 units
    s1 = client.get("/search/blood?blood_group=B%2B&component=PRBC").json()
    assert s1["results"][0]["available_units"] == 5

    # Patient creates request (PENDING -> still 5 available)
    req = client.post(
        "/requests/",
        json={
            "hospital_id": hosp.id,
            "blood_group": "B+",
            "component": "PRBC",
            "units_requested": 3,
            "urgency": "HIGH",
            "patient_location": "Bengaluru",
            "required_by": (datetime.now(timezone.utc) + timedelta(hours=10)).isoformat(),
        },
        headers=pat_h,
    )
    assert req.status_code == 201
    req_id = req.json()["id"]

    # Staff confirms -> reserves 3 units -> search shows 2 available
    assert (
        client.patch(
            f"/requests/{req_id}/status",
            json={"status": "CONFIRMED"},
            headers=staff_h,
        ).status_code
        == 200
    )
    s2 = client.get("/search/blood?blood_group=B%2B&component=PRBC").json()
    assert s2["results"][0]["available_units"] == 2

    # Staff updates batch total to 8 -> search shows 5 available
    assert (
        client.put(
            f"/inventory/{inv_id}",
            json={"units_total": 8},
            headers=staff_h,
        ).status_code
        == 200
    )
    s3 = client.get("/search/blood?blood_group=B%2B&component=PRBC").json()
    assert s3["results"][0]["available_units"] == 5
