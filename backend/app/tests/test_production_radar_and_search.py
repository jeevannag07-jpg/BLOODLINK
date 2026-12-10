"""Tests for Blood Radar (160) and Find Blood (50) production seeder and API."""

from collections import Counter
import pytest

from app.core.constants import BloodGroup
from app.scripts import seed_production_radar_and_search as prod_seeder


def test_production_seeder_guards_and_160_50_counts(db_session, client):
    with pytest.raises(SystemExit):
        prod_seeder.assert_production_neon_target("sqlite:///./bloodlink.db")
    with pytest.raises(SystemExit):
        prod_seeder.assert_production_neon_target(
            "postgresql://u:p@wrong-host.neon.tech/neondb"
        )

    host = prod_seeder.assert_production_neon_target(
        "postgresql://u:p@ep-noisy-unit-bi8a7vre-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require"
    )
    assert "ep-noisy-unit-bi8a7vre" in host

    first = prod_seeder.seed_production_radar_and_search(db_session)
    assert first == {
        "radar_banks_created": 160,
        "radar_batches_created": 160,
        "find_hospitals_created": 5,
        "find_batches_created": 52,
    }
    second = prod_seeder.seed_production_radar_and_search(db_session)
    assert second == {
        "radar_banks_created": 0,
        "radar_batches_created": 0,
        "find_hospitals_created": 0,
        "find_batches_created": 0,
    }

    radar_body = client.get(
        "/search/blood",
        params={"radar_mode": "true", "include_partial": "true", "limit": 200},
    ).json()
    assert radar_body["total"] == 160
    assert Counter(r["blood_group"] for r in radar_body["results"]) == {
        bg.value: 20 for bg in BloodGroup
    }
    assert len({(r["latitude"], r["longitude"]) for r in radar_body["results"]}) == 160
    assert all(r["is_demo"] is True for r in radar_body["results"])

    for bg in BloodGroup:
        per_bg = client.get(
            "/search/blood",
            params={
                "blood_group": bg.value,
                "radar_mode": "true",
                "include_partial": "true",
                "limit": 200,
            },
        )
        assert per_bg.status_code == 200
        assert per_bg.json()["total"] == 20

    find_body = client.get("/search/blood", params={"limit": 100}).json()
    assert find_body["total"] == 50
    assert len({r["blood_group"] for r in find_body["results"]}) == 8
    assert {"LOW", "MODERATE", "ADEQUATE"}.issubset(
        {r["stock_level"] for r in find_body["results"]}
    )
    assert all(r["available_units"] > 0 for r in find_body["results"])
    assert all(r["is_demo"] is True for r in find_body["results"])
