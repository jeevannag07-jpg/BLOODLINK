"""Tests for Phase 11.1 Blood Radar location resolver and radius-based discovery."""

from datetime import datetime, timedelta, timezone

from app.models.inventory import BloodInventory
from app.scripts.seed_karnataka_demo import seed_karnataka_demo_network


def test_location_resolver_supported_towns_and_pins(client):
    # Supported town name
    res_town = client.get("/search/locations/resolve", params={"query": "Davanagere"})
    assert res_town.status_code == 200
    body_town = res_town.json()
    assert body_town["matched"] is True
    assert body_town["label"] == "Davanagere, Karnataka"
    assert body_town["latitude"] == 14.4666
    assert body_town["longitude"] == 75.9242
    assert body_town["source"] == "karnataka_reference_town"
    assert body_town["coordinate_precision"] == "town_reference"
    assert body_town["is_approximate"] is False

    # Supported PIN code from project reference dataset (explicitly marked approximate)
    res_pin = client.get("/search/locations/resolve", params={"query": "577601"})
    assert res_pin.status_code == 200
    body_pin = res_pin.json()
    assert body_pin["matched"] is True
    assert body_pin["label"] == "Harihar region (approx. reference for PIN 577601), Karnataka"
    assert body_pin["latitude"] == 14.5134
    assert body_pin["longitude"] == 75.8039
    assert body_pin["source"] == "karnataka_approximate_pin_reference"
    assert body_pin["coordinate_precision"] == "approximate_regional_pin_reference"
    assert body_pin["is_approximate"] is True
    assert "Approximate regional reference; not an exact PIN centroid." in body_pin["message"]


def test_location_resolver_normalization_unsupported_and_invalid(client):
    # Case & whitespace normalization
    res_norm = client.get(
        "/search/locations/resolve", params={"query": "  hUbBaLlI,  karnataka  "}
    )
    assert res_norm.status_code == 200
    assert res_norm.json()["matched"] is True
    assert res_norm.json()["label"] == "Hubballi, Karnataka"

    # PIN with internal space
    res_pin_space = client.get("/search/locations/resolve", params={"query": " 577 001 "})
    assert res_pin_space.status_code == 200
    assert res_pin_space.json()["matched"] is True
    assert res_pin_space.json()["query"] == "577001"

    # Unsupported town & PIN
    res_unsup_town = client.get("/search/locations/resolve", params={"query": "Mysuru"})
    assert res_unsup_town.status_code == 200
    assert res_unsup_town.json()["matched"] is False
    assert res_unsup_town.json()["latitude"] is None
    assert "not in the supported Karnataka" in res_unsup_town.json()["message"]

    res_unsup_pin = client.get("/search/locations/resolve", params={"query": "560001"})
    assert res_unsup_pin.status_code == 200
    assert res_unsup_pin.json()["matched"] is False

    # Invalid inputs (blank, short PIN, symbols)
    assert client.get("/search/locations/resolve", params={"query": "   "}).status_code == 422
    assert client.get("/search/locations/resolve", params={"query": "123"}).status_code == 422
    assert client.get("/search/locations/resolve", params={"query": "!@#$"}).status_code == 422


def test_radius_discovery_filtering_distance_and_validation(
    client, hospital_factory, db_session
):
    seed_karnataka_demo_network(db_session)

    # Verified hospital WITHOUT coordinates (must be handled safely)
    no_coord_hosp = hospital_factory(
        name="No Coord Verified Hospital",
        city="Davanagere",
        pincode="577001",
        verified=True,
        active=True,
    )
    future = datetime.now(timezone.utc) + timedelta(days=20)
    db_session.add(
        BloodInventory(
            hospital_id=no_coord_hosp.id,
            blood_group="O-",
            component="PRBC",
            units_total=10,
            units_reserved=0,
            units_expired=0,
            expires_at=future,
        )
    )
    db_session.commit()

    # Search O- PRBC within 20 km of Davanagere (14.4666, 75.9242)
    # Davanagere facilities (~0-3 km) are included; Hubballi (~130 km) is excluded;
    # No Coord Verified Hospital is excluded when radius_km is set.
    res = client.get(
        "/search/blood",
        params={
            "blood_group": "O-",
            "component": "PRBC",
            "min_units": 1,
            "user_lat": 14.4666,
            "user_lon": 75.9242,
            "radius_km": 20.0,
        },
    )
    assert res.status_code == 200
    body = res.json()
    names = [r["hospital_name"] for r in body["results"]]
    assert any("Davanagere Central" in n for n in names)
    assert not any("Hubballi" in n for n in names)
    assert "No Coord Verified Hospital" not in names
    for item in body["results"]:
        assert item["distance_km"] is not None
        assert item["distance_km"] <= 20.0
        assert item["distance_label"] == "Straight-line distance"

    # Wider radius (150 km) includes Hubballi (~129.6 km)
    res_wide = client.get(
        "/search/blood",
        params={
            "blood_group": "O-",
            "component": "PRBC",
            "min_units": 1,
            "user_lat": 14.4666,
            "user_lon": 75.9242,
            "radius_km": 150.0,
        },
    )
    assert res_wide.status_code == 200
    wide_names = [r["hospital_name"] for r in res_wide.json()["results"]]
    assert any("Hubballi Central" in n for n in wide_names)

    # When radius_km is omitted, existing behavior includes hospital without coordinates
    res_no_radius = client.get(
        "/search/blood",
        params={
            "blood_group": "O-",
            "component": "PRBC",
            "min_units": 1,
            "user_lat": 14.4666,
            "user_lon": 75.9242,
        },
    )
    assert res_no_radius.status_code == 200
    no_radius_names = [r["hospital_name"] for r in res_no_radius.json()["results"]]
    assert "No Coord Verified Hospital" in no_radius_names

    # Invalid radius & missing coordinate pairs rejected
    assert (
        client.get(
            "/search/blood",
            params={"user_lat": 14.4666, "user_lon": 75.9242, "radius_km": 0},
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/search/blood",
            params={"user_lat": 14.4666, "user_lon": 75.9242, "radius_km": 501},
        ).status_code
        == 422
    )
    assert client.get("/search/blood", params={"radius_km": 25}).status_code == 422
    assert client.get("/search/blood", params={"user_lat": 14.4666}).status_code == 422


def test_radius_discovery_excludes_unverified_inactive_archived_and_expired(
    client, hospital_factory, db_session
):
    future = datetime.now(timezone.utc) + timedelta(days=15)
    past = datetime.now(timezone.utc) - timedelta(days=1)

    unverified = hospital_factory(
        name="Unverified Near Hosp",
        city="Davanagere",
        pincode="577001",
        verified=False,
        active=True,
    )
    unverified.latitude = 14.4666
    unverified.longitude = 75.9242

    inactive = hospital_factory(
        name="Inactive Near Hosp",
        city="Davanagere",
        pincode="577001",
        verified=True,
        active=False,
    )
    inactive.latitude = 14.4666
    inactive.longitude = 75.9242

    verified = hospital_factory(
        name="Verified Near Hosp",
        city="Davanagere",
        pincode="577001",
        verified=True,
        active=True,
    )
    verified.latitude = 14.4666
    verified.longitude = 75.9242

    db_session.flush()
    db_session.add_all(
        [
            BloodInventory(
                hospital_id=unverified.id,
                blood_group="A-",
                component="PRBC",
                units_total=5,
                units_reserved=0,
                units_expired=0,
                expires_at=future,
            ),
            BloodInventory(
                hospital_id=inactive.id,
                blood_group="A-",
                component="PRBC",
                units_total=5,
                units_reserved=0,
                units_expired=0,
                expires_at=future,
            ),
            BloodInventory(
                hospital_id=verified.id,
                blood_group="A-",
                component="PRBC",
                units_total=5,
                units_reserved=0,
                units_expired=0,
                expires_at=future,
                is_archived=True,
            ),
            BloodInventory(
                hospital_id=verified.id,
                blood_group="A-",
                component="PRBC",
                units_total=5,
                units_reserved=0,
                units_expired=0,
                expires_at=past,
            ),
        ]
    )
    db_session.commit()

    res = client.get(
        "/search/blood",
        params={
            "blood_group": "A-",
            "component": "PRBC",
            "user_lat": 14.4666,
            "user_lon": 75.9242,
            "radius_km": 10.0,
        },
    )
    assert res.status_code == 200
    assert res.json()["total"] == 0
