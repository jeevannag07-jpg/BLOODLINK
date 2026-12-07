"""Tests for 20-facility Karnataka demo seeding, duplicate prevention, coordinates, and Haversine distance."""

from app.core.constants import ConfidenceLevel, HospitalVerificationStatus
from app.models.hospital import Hospital
from app.models.inventory import BloodInventory
from app.scripts.seed_karnataka_demo import DEMO_FACILITIES, seed_karnataka_demo_network
from app.services.search_service import haversine_km


def test_karnataka_demo_seeding_idempotent_and_valid_coordinates(db_session):
    # First run seeds 20 facilities
    summary1 = seed_karnataka_demo_network(db_session)
    assert summary1["created_hospitals"] == 20
    assert summary1["skipped_hospitals"] == 0
    assert summary1["created_batches"] >= 20

    # Second run creates 0 duplicates
    summary2 = seed_karnataka_demo_network(db_session)
    assert summary2["created_hospitals"] == 0
    assert summary2["skipped_hospitals"] == 20
    assert summary2["created_batches"] == 0

    hospitals = db_session.query(Hospital).filter(Hospital.is_demo.is_(True)).all()
    assert len(hospitals) == 20

    # Verify regional distribution
    city_counts: dict[str, int] = {}
    verified_count = 0
    unverified_count = 0
    for hosp in hospitals:
        city_counts[hosp.city] = city_counts.get(hosp.city, 0) + 1
        assert hosp.latitude is not None and 12.0 <= hosp.latitude <= 18.0
        assert hosp.longitude is not None and 74.0 <= hosp.longitude <= 78.5
        assert hosp.is_demo is True
        if hosp.verification_status == HospitalVerificationStatus.VERIFIED.value:
            verified_count += 1
        else:
            unverified_count += 1

    assert city_counts == {
        "Davanagere": 5,
        "Harihar": 3,
        "Chitradurga": 3,
        "Ranebennur": 3,
        "Honnali": 2,
        "Hubballi": 4,
    }
    assert verified_count == 18
    assert unverified_count == 2


def test_haversine_distance_and_confidence_scenarios(client, db_session):
    # Davanagere (14.4666, 75.9242) to Harihar (14.5134, 75.8039) ~ 13.9 km straight-line
    d = haversine_km(14.4666, 75.9242, 14.5134, 75.8039)
    assert 12.0 <= d <= 16.0

    seed_karnataka_demo_network(db_session)

    # Search O- PRBC with user coordinates in Davanagere and include_partial=true
    res = client.get(
        "/search/blood?blood_group=O-&component=PRBC&min_units=4&include_partial=true&user_lat=14.4666&user_lon=75.9242"
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] >= 4

    levels = {r["confidence_level"] for r in body["results"]}
    assert ConfidenceLevel.HIGH_CONFIDENCE.value in levels
    assert ConfidenceLevel.MODERATE_CONFIDENCE.value in levels

    # Verify unverified facilities (DEMO-KA-05, DEMO-KA-14) are never returned
    names = [r["hospital_name"] for r in body["results"]]
    assert not any("Unverified" in n for n in names)

    # Verify demo flag, valid coordinates, and straight-line distance label
    first = body["results"][0]
    assert first["is_demo"] is True
    assert first["latitude"] is not None
    assert first["longitude"] is not None
    assert first["distance_km"] is not None
    assert first["distance_label"] == "Straight-line distance"
    assert first["fulfills_requested_quantity"] is True

    # Verify zero-available facilities (DEMO-KA-08, DEMO-KA-20) do not appear as available
    assert not any("Tungabhadra" in n or "Gokul Road" in n for n in names)

    # Verify partial stock (DEMO-KA-04 has 2 units < 4) appears with fulfills_requested_quantity=False
    partial_rows = [r for r in body["results"] if "Mandipet" in r["hospital_name"]]
    assert len(partial_rows) == 1
    assert partial_rows[0]["fulfills_requested_quantity"] is False
    assert partial_rows[0]["availability_status"] == "PARTIAL_STOCK"

    # Verify all 20 spec entries have unique registration codes
    assert len({f.code for f in DEMO_FACILITIES}) == 20
    assert db_session.query(BloodInventory).count() >= 20
