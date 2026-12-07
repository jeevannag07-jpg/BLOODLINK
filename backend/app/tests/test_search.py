"""Blood discovery and search endpoint tests."""

from datetime import datetime, timedelta, timezone

from app.core.constants import UserRole
from app.models.inventory import BloodInventory


def test_blood_search_filters_and_exclusions(
    client, user_factory, hospital_factory, db_session
):
    verified_hosp = hospital_factory(
        name="Verified Metro Hospital",
        city="Bengaluru",
        pincode="560001",
        verified=True,
        active=True,
    )
    unverified_hosp = hospital_factory(
        name="Unverified Clinic",
        city="Bengaluru",
        pincode="560001",
        verified=False,
        active=True,
    )
    inactive_hosp = hospital_factory(
        name="Closed Hospital",
        city="Bengaluru",
        pincode="560001",
        verified=True,
        active=False,
    )

    future = datetime.now(timezone.utc) + timedelta(days=20)
    past = datetime.now(timezone.utc) - timedelta(days=1)

    # Donor profile alone must NEVER show up as inventory
    user_factory(email="donor.search@example.com", role=UserRole.DONOR)

    db_session.add_all(
        [
            # Valid O+ stock at verified hospital (5 available)
            BloodInventory(
                hospital_id=verified_hosp.id,
                blood_group="O+",
                component="WHOLE_BLOOD",
                units_total=8,
                units_reserved=2,
                units_expired=1,
                expires_at=future,
            ),
            # Expired O+ stock at verified hospital (must be excluded)
            BloodInventory(
                hospital_id=verified_hosp.id,
                blood_group="O+",
                component="WHOLE_BLOOD",
                units_total=10,
                units_reserved=0,
                units_expired=0,
                expires_at=past,
            ),
            # Zero-available A+ stock at verified hospital (must be excluded)
            BloodInventory(
                hospital_id=verified_hosp.id,
                blood_group="A+",
                component="WHOLE_BLOOD",
                units_total=4,
                units_reserved=4,
                units_expired=0,
                expires_at=future,
            ),
            # Stock at unverified hospital (must be excluded)
            BloodInventory(
                hospital_id=unverified_hosp.id,
                blood_group="O+",
                component="WHOLE_BLOOD",
                units_total=10,
                units_reserved=0,
                units_expired=0,
                expires_at=future,
            ),
            # Stock at inactive hospital (must be excluded)
            BloodInventory(
                hospital_id=inactive_hosp.id,
                blood_group="O+",
                component="WHOLE_BLOOD",
                units_total=10,
                units_reserved=0,
                units_expired=0,
                expires_at=future,
            ),
        ]
    )
    db_session.commit()

    res = client.get("/search/blood?blood_group=O%2B&city=Bengaluru&pincode=560001")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    item = body["results"][0]
    assert item["hospital_id"] == verified_hosp.id
    assert item["available_units"] == 5
    assert "disclaimer" in body

    # Zero-available A+ excluded
    a_plus = client.get("/search/blood?blood_group=A%2B")
    assert a_plus.status_code == 200
    assert a_plus.json()["total"] == 0

    # min_units filter
    high_min = client.get("/search/blood?blood_group=O%2B&min_units=6")
    assert high_min.status_code == 200
    assert high_min.json()["total"] == 0
