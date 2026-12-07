"""Tests for Phase 13.1 Donation-to-Inventory Lineage Foundation."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.constants import DonationStatus, UserRole
from app.database import Base
from app.models.donor import DonationRecord, DonorProfile
from app.models.inventory import (
    BloodInventory,
    InventoryAuditLog,
    InventoryBatchDonation,
)
from app.schemas.lineage import DonationAllocationCreate
from app.services.lineage_service import allocate_donation_to_inventory


def _make_donor_and_donation(
    db_session,
    user_factory,
    *,
    email: str,
    hospital_id: int,
    blood_group: str = "O-",
    component: str = "PRBC",
    units_donated: int = 4,
    status: str = DonationStatus.VERIFIED.value,
) -> DonationRecord:
    donor_user = user_factory(email=email, role=UserRole.DONOR)
    profile = DonorProfile(
        user_id=donor_user.id,
        blood_group=blood_group,
        city="Davanagere",
        state="Karnataka",
        pincode="577001",
        is_available=True,
        medically_eligible=True,
    )
    db_session.add(profile)
    db_session.flush()

    don = DonationRecord(
        donor_id=profile.id,
        hospital_id=hospital_id,
        donation_date=datetime.now(timezone.utc) - timedelta(days=1),
        blood_group=blood_group,
        component=component,
        units_donated=units_donated,
        status=status,
    )
    db_session.add(don)
    db_session.flush()
    return don


def test_lineage_allocation_validation_and_audit(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    hosp1 = hospital_factory(name="Lineage Hosp 1", verified=True)
    hosp2 = hospital_factory(name="Lineage Hosp 2", verified=True)
    staff1 = user_factory(
        email="lin.staff1@hosp1.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp1.id,
        is_verified=True,
    )
    staff2 = user_factory(
        email="lin.staff2@hosp2.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp2.id,
        is_verified=True,
    )
    future = datetime.now(timezone.utc) + timedelta(days=20)

    # Batch created via standard POST /inventory/ without donation linkage
    inv_res = client.post(
        "/inventory/",
        json={
            "blood_group": "O-",
            "component": "PRBC",
            "units_total": 6,
            "expires_at": future.isoformat(),
        },
        headers=auth_headers_factory(staff1),
    )
    assert inv_res.status_code == 201
    batch_id = inv_res.json()["id"]

    don_verified = _make_donor_and_donation(
        db_session,
        user_factory,
        email="don.verified@example.com",
        hospital_id=hosp1.id,
        blood_group="O-",
        component="PRBC",
        units_donated=4,
        status=DonationStatus.VERIFIED.value,
    )
    don_unverified = _make_donor_and_donation(
        db_session,
        user_factory,
        email="don.pending@example.com",
        hospital_id=hosp1.id,
        blood_group="O-",
        component="PRBC",
        units_donated=2,
        status=DonationStatus.PENDING_VERIFICATION.value,
    )
    don_other_hosp = _make_donor_and_donation(
        db_session,
        user_factory,
        email="don.other@example.com",
        hospital_id=hosp2.id,
        blood_group="O-",
        component="PRBC",
        units_donated=2,
        status=DonationStatus.VERIFIED.value,
    )
    don_wrong_bg = _make_donor_and_donation(
        db_session,
        user_factory,
        email="don.wrongbg@example.com",
        hospital_id=hosp1.id,
        blood_group="A+",
        component="PRBC",
        units_donated=2,
        status=DonationStatus.VERIFIED.value,
    )
    don_wrong_comp = _make_donor_and_donation(
        db_session,
        user_factory,
        email="don.wrongcomp@example.com",
        hospital_id=hosp1.id,
        blood_group="O-",
        component="FFP",
        units_donated=2,
        status=DonationStatus.VERIFIED.value,
    )
    db_session.commit()

    # Zero & negative allocation rejected (422)
    assert (
        client.post(
            f"/inventory/{batch_id}/donations",
            json={"donation_id": don_verified.id, "units_allocated": 0},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/inventory/{batch_id}/donations",
            json={"donation_id": don_verified.id, "units_allocated": -1},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 422
    )

    # Unverified donation rejected (400)
    assert (
        client.post(
            f"/inventory/{batch_id}/donations",
            json={"donation_id": don_unverified.id, "units_allocated": 1},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 400
    )

    # Cross-hospital donation & cross-hospital staff rejected (403)
    assert (
        client.post(
            f"/inventory/{batch_id}/donations",
            json={"donation_id": don_other_hosp.id, "units_allocated": 1},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/inventory/{batch_id}/donations",
            json={"donation_id": don_verified.id, "units_allocated": 1},
            headers=auth_headers_factory(staff2),
        ).status_code
        == 403
    )

    # Blood group & component mismatch rejected (400)
    assert (
        client.post(
            f"/inventory/{batch_id}/donations",
            json={"donation_id": don_wrong_bg.id, "units_allocated": 1},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/inventory/{batch_id}/donations",
            json={"donation_id": don_wrong_comp.id, "units_allocated": 1},
            headers=auth_headers_factory(staff1),
        ).status_code
        == 400
    )

    # Successful allocation (3 units out of 4)
    ok_res = client.post(
        f"/inventory/{batch_id}/donations",
        json={"donation_id": don_verified.id, "units_allocated": 3},
        headers=auth_headers_factory(staff1),
    )
    assert ok_res.status_code == 201
    link = ok_res.json()
    assert link["inventory_id"] == batch_id
    assert link["donation_id"] == don_verified.id
    assert link["units_allocated"] == 3
    assert link["created_by"] == staff1.id

    # Duplicate link rejected (409)
    dup_res = client.post(
        f"/inventory/{batch_id}/donations",
        json={"donation_id": don_verified.id, "units_allocated": 1},
        headers=auth_headers_factory(staff1),
    )
    assert dup_res.status_code == 409

    # Audit log recorded without altering batch quantities
    batch_obj = db_session.query(BloodInventory).filter(BloodInventory.id == batch_id).first()
    assert batch_obj.units_total == 6
    assert (
        db_session.query(InventoryAuditLog)
        .filter(
            InventoryAuditLog.inventory_id == batch_id,
            InventoryAuditLog.action == "LINK_DONATION",
        )
        .count()
        == 1
    )

    # RESTRICT FK prevents deleting linked donation
    db_session.delete(don_verified)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_many_to_one_one_to_many_and_overallocation(
    client, user_factory, hospital_factory, auth_headers_factory, db_session
):
    hosp = hospital_factory(name="Lineage Multi Hosp", verified=True)
    staff = user_factory(
        email="lin.multi@hosp.org",
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
        is_verified=True,
    )
    future = datetime.now(timezone.utc) + timedelta(days=20)

    b1 = BloodInventory(
        hospital_id=hosp.id,
        blood_group="B+",
        component="PRBC",
        units_total=5,
        units_reserved=0,
        units_expired=0,
        expires_at=future,
    )
    b2 = BloodInventory(
        hospital_id=hosp.id,
        blood_group="B+",
        component="PRBC",
        units_total=5,
        units_reserved=0,
        units_expired=0,
        expires_at=future + timedelta(days=2),
    )
    db_session.add_all([b1, b2])
    db_session.flush()

    d1 = _make_donor_and_donation(
        db_session,
        user_factory,
        email="multi.d1@example.com",
        hospital_id=hosp.id,
        blood_group="B+",
        component="PRBC",
        units_donated=3,
    )
    d2 = _make_donor_and_donation(
        db_session,
        user_factory,
        email="multi.d2@example.com",
        hospital_id=hosp.id,
        blood_group="B+",
        component="PRBC",
        units_donated=3,
    )
    db_session.commit()

    # One donation (d1: 3u) split across two batches (b1: 2u, b2: 1u)
    assert (
        client.post(
            f"/inventory/{b1.id}/donations",
            json={"donation_id": d1.id, "units_allocated": 2},
            headers=auth_headers_factory(staff),
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/inventory/{b2.id}/donations",
            json={"donation_id": d1.id, "units_allocated": 1},
            headers=auth_headers_factory(staff),
        ).status_code
        == 201
    )

    # Over-allocation from d1 (0 remaining) to a third batch is rejected (409)
    b3 = BloodInventory(
        hospital_id=hosp.id,
        blood_group="B+",
        component="PRBC",
        units_total=5,
        units_reserved=0,
        units_expired=0,
        expires_at=future + timedelta(days=4),
    )
    db_session.add(b3)
    db_session.commit()
    assert (
        client.post(
            f"/inventory/{b3.id}/donations",
            json={"donation_id": d1.id, "units_allocated": 1},
            headers=auth_headers_factory(staff),
        ).status_code
        == 409
    )

    # Multiple donations contributing to one batch (b1 gets d1=2u + d2=3u = 5u)
    assert (
        client.post(
            f"/inventory/{b1.id}/donations",
            json={"donation_id": d2.id, "units_allocated": 3},
            headers=auth_headers_factory(staff),
        ).status_code
        == 201
    )

    list_res = client.get(
        f"/inventory/{b1.id}/donations",
        headers=auth_headers_factory(staff),
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) == 2


def test_concurrent_donation_allocation_prevents_overallocation(
    tmp_path, user_factory, hospital_factory
):
    db_file = tmp_path / "concurrent_lineage.db"
    eng = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 15},
    )

    @event.listens_for(eng, "connect")
    def _pragma(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()

    Base.metadata.create_all(bind=eng)
    LocalSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)

    s = LocalSession()
    try:
        from app.models.hospital import Hospital
        from app.models.user import User

        hosp = Hospital(
            name="Conc Hosp",
            registration_number="CONC-LIN-01",
            address="Main Rd",
            city="Davanagere",
            state="Karnataka",
            pincode="577001",
            phone="9999999999",
            email="conc@hosp.org",
            verification_status="VERIFIED",
            is_verified=True,
            is_active=True,
        )
        s.add(hosp)
        s.flush()

        staff = User(
            full_name="Conc Staff",
            email="conc.staff@hosp.org",
            phone="9999999991",
            password_hash="x",
            role=UserRole.HOSPITAL_STAFF.value,
            hospital_id=hosp.id,
            is_active=True,
            is_verified=True,
        )
        donor_u = User(
            full_name="Conc Donor",
            email="conc.donor@example.com",
            phone="9999999992",
            password_hash="x",
            role=UserRole.DONOR.value,
            is_active=True,
            is_verified=True,
        )
        s.add_all([staff, donor_u])
        s.flush()

        prof = DonorProfile(
            user_id=donor_u.id,
            blood_group="O+",
            city="Davanagere",
            state="Karnataka",
            pincode="577001",
        )
        s.add(prof)
        s.flush()

        don = DonationRecord(
            donor_id=prof.id,
            hospital_id=hosp.id,
            donation_date=datetime.now(timezone.utc) - timedelta(hours=2),
            blood_group="O+",
            component="PRBC",
            units_donated=2,
            status=DonationStatus.VERIFIED.value,
        )
        future = datetime.now(timezone.utc) + timedelta(days=10)
        b1 = BloodInventory(
            hospital_id=hosp.id,
            blood_group="O+",
            component="PRBC",
            units_total=5,
            units_reserved=0,
            units_expired=0,
            expires_at=future,
        )
        b2 = BloodInventory(
            hospital_id=hosp.id,
            blood_group="O+",
            component="PRBC",
            units_total=5,
            units_reserved=0,
            units_expired=0,
            expires_at=future,
        )
        s.add_all([don, b1, b2])
        s.commit()
        staff_id, don_id, b1_id, b2_id = staff.id, don.id, b1.id, b2.id
    finally:
        s.close()

    def _worker(target_batch_id: int) -> str:
        ws = LocalSession()
        try:
            u = ws.query(User).filter(User.id == staff_id).first()
            allocate_donation_to_inventory(
                ws,
                staff_user=u,
                inventory_id=target_batch_id,
                data=DonationAllocationCreate(donation_id=don_id, units_allocated=2),
            )
            return "OK"
        except Exception:
            return "CONFLICT"
        finally:
            ws.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(_worker, [b1_id, b2_id]))

    assert outcomes.count("OK") == 1
    assert outcomes.count("CONFLICT") == 1

    check_s = LocalSession()
    try:
        links = (
            check_s.query(InventoryBatchDonation)
            .filter(InventoryBatchDonation.donation_id == don_id)
            .all()
        )
        assert sum(l.units_allocated for l in links) == 2
    finally:
        check_s.close()
        eng.dispose()
