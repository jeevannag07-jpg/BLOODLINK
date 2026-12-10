"""Donor profile, donation verification, and outreach services."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.constants import (
    DonationStatus,
    NotificationEventType,
    UserRole,
)
from app.models.donor import DonationRecord, DonorProfile
from app.models.hospital import Hospital
from app.models.inventory import InventoryBatchDonation, ensure_utc
from app.models.user import User
from app.schemas.donor import (
    DonationCreate,
    DonationVerify,
    DonorAvailabilityUpdate,
    DonorEligibilityUpdate,
    DonorOutreachRequest,
    DonorProfileCreate,
    DonorProfileUpdate,
    DonorPublicResponse,
    DonorResponse,
    DonorStaffResponse,
)
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification


def create_donor_profile(
    db: Session,
    *,
    donor_user: User,
    data: DonorProfileCreate,
) -> DonorProfile:
    """Create a donor profile for an authenticated DONOR user."""
    existing = (
        db.query(DonorProfile)
        .filter(DonorProfile.user_id == donor_user.id)
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Donor profile already exists for this user",
        )

    profile = DonorProfile(
        user_id=donor_user.id,
        blood_group=data.blood_group.value,
        city=data.city,
        state=data.state,
        pincode=data.pincode,
        address=data.address,
        is_available=data.is_available,
        last_donation_date=data.last_donation_date,
        medically_eligible=False,
    )
    db.add(profile)
    db.flush()
    record_audit_log(
        db,
        actor=donor_user,
        action="DONOR_PROFILE_CREATED",
        entity_type="donor_profile",
        entity_id=profile.id,
        details={"blood_group": profile.blood_group, "city": profile.city},
    )
    db.commit()
    db.refresh(profile)
    return profile


def get_my_donor_profile(db: Session, *, donor_user: User) -> DonorProfile:
    """Return the authenticated donor's own profile."""
    profile = (
        db.query(DonorProfile)
        .filter(DonorProfile.user_id == donor_user.id)
        .first()
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Donor profile not found",
        )
    return profile


def update_my_donor_profile(
    db: Session,
    *,
    donor_user: User,
    data: DonorProfileUpdate,
) -> DonorProfile:
    """Update donor profile fields without allowing self-verification of eligibility."""
    profile = get_my_donor_profile(db, donor_user=donor_user)

    update_data = data.model_dump(exclude_unset=True)
    if "blood_group" in update_data and update_data["blood_group"] is not None:
        update_data["blood_group"] = update_data["blood_group"].value

    for field, value in update_data.items():
        setattr(profile, field, value)

    record_audit_log(
        db,
        actor=donor_user,
        action="DONOR_PROFILE_UPDATED",
        entity_type="donor_profile",
        entity_id=profile.id,
        details={"updated_fields": sorted(update_data.keys())},
    )
    db.commit()
    db.refresh(profile)
    return profile


def update_my_availability(
    db: Session,
    *,
    donor_user: User,
    data: DonorAvailabilityUpdate,
) -> DonorProfile:
    """Update donor contact availability without altering inventory or eligibility."""
    profile = get_my_donor_profile(db, donor_user=donor_user)
    profile.is_available = data.is_available

    record_audit_log(
        db,
        actor=donor_user,
        action="DONOR_AVAILABILITY_UPDATED",
        entity_type="donor_profile",
        entity_id=profile.id,
        details={"is_available": profile.is_available},
    )
    db.commit()
    db.refresh(profile)
    return profile


def get_donor_by_id(
    db: Session,
    *,
    donor_id: int,
    current_user: User,
) -> DonorResponse | DonorStaffResponse | DonorPublicResponse:
    """Fetch a donor profile with strict role- and consent-based privacy filtering."""
    profile = db.query(DonorProfile).filter(DonorProfile.id == donor_id).first()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Donor not found",
        )

    user_account = db.query(User).filter(User.id == profile.user_id).first()

    if current_user.id == profile.user_id or current_user.role == UserRole.ADMIN.value:
        return DonorResponse.model_validate(profile)

    if user_account is None or not user_account.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Donor not found",
        )

    if current_user.role == UserRole.HOSPITAL_STAFF.value:
        hospital = (
            db.query(Hospital)
            .filter(Hospital.id == current_user.hospital_id)
            .first()
        )
        if hospital is None or not hospital.is_verified or not hospital.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only verified hospital staff can view donor details",
            )
        return DonorStaffResponse(
            id=profile.id,
            blood_group=profile.blood_group,
            city=profile.city,
            state=profile.state,
            is_available=profile.is_available,
            medically_eligible=profile.medically_eligible,
            full_name=user_account.full_name if profile.is_available else None,
            phone=user_account.phone if profile.is_available else None,
            last_donation_date=profile.last_donation_date,
        )

    if not profile.is_available:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This donor is not open to public availability listing",
        )

    return DonorPublicResponse.model_validate(profile)


def list_my_donations(
    db: Session,
    *,
    donor_user: User,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[DonationRecord], int]:
    """List donation records belonging to the authenticated donor."""
    profile = get_my_donor_profile(db, donor_user=donor_user)
    query = db.query(DonationRecord).filter(DonationRecord.donor_id == profile.id)
    total = query.count()
    items = (
        query.order_by(DonationRecord.donation_date.desc(), DonationRecord.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total


def list_donors_for_staff(
    db: Session,
    *,
    staff_user: User,
    blood_group: Optional[str] = None,
    city: Optional[str] = None,
    available_only: bool = False,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[DonorStaffResponse], int]:
    """List registered donors for verified hospital staff with privacy masking."""
    query = (
        db.query(DonorProfile, User)
        .join(User, DonorProfile.user_id == User.id)
        .filter(User.is_active.is_(True))
    )
    if blood_group:
        query = query.filter(DonorProfile.blood_group == blood_group)
    if city:
        query = query.filter(DonorProfile.city.ilike(f"%{city.strip()}%"))
    if available_only:
        query = query.filter(DonorProfile.is_available.is_(True))

    total = query.count()
    rows = (
        query.order_by(DonorProfile.is_available.desc(), DonorProfile.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    items = [
        DonorStaffResponse(
            id=profile.id,
            blood_group=profile.blood_group,
            city=profile.city,
            state=profile.state,
            is_available=profile.is_available,
            medically_eligible=profile.medically_eligible,
            full_name=user_account.full_name if profile.is_available else None,
            phone=user_account.phone if profile.is_available else None,
            last_donation_date=profile.last_donation_date,
        )
        for profile, user_account in rows
    ]
    return items, total


def list_hospital_donations(
    db: Session,
    *,
    staff_user: User,
    status_filter: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[DonationRecord], int]:
    """List donation records belonging strictly to the staff user's hospital."""
    query = db.query(DonationRecord).filter(
        DonationRecord.hospital_id == staff_user.hospital_id
    )
    if status_filter:
        query = query.filter(DonationRecord.status == status_filter)
    total = query.count()
    items = (
        query.order_by(DonationRecord.donation_date.desc(), DonationRecord.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total


def record_and_verify_donation(
    db: Session,
    *,
    staff_user: User,
    data: DonationCreate,
) -> DonationRecord:
    """Record a verified donation by authorized hospital staff for their hospital.

    Note: Recording a donation does NOT automatically add blood inventory units.
    """
    donor = db.query(DonorProfile).filter(DonorProfile.id == data.donor_id).first()
    if donor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Donor profile not found",
        )

    now = datetime.now(timezone.utc)
    donation_dt = ensure_utc(data.donation_date)
    if donation_dt > now + timedelta(minutes=5):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Donation date cannot be in the future",
        )

    day_start = donation_dt.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    duplicate_donation = (
        db.query(DonationRecord)
        .filter(
            DonationRecord.donor_id == donor.id,
            DonationRecord.hospital_id == staff_user.hospital_id,
            DonationRecord.blood_group == data.blood_group.value,
            DonationRecord.component == data.component.value,
            DonationRecord.units_donated == data.units_donated,
            DonationRecord.donation_date >= day_start,
            DonationRecord.donation_date < day_end,
            DonationRecord.status != DonationStatus.REJECTED.value,
        )
        .first()
    )
    if duplicate_donation is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A matching donation record already exists for this donor on this date",
        )

    record = DonationRecord(
        donor_id=donor.id,
        hospital_id=staff_user.hospital_id,
        donation_date=donation_dt,
        blood_group=data.blood_group.value,
        component=data.component.value,
        units_donated=data.units_donated,
        status=DonationStatus.VERIFIED.value,
        verified_by=staff_user.id,
        verified_at=now,
        notes=data.notes,
    )
    db.add(record)

    donated_day = donation_dt.date()
    if donor.last_donation_date is None or donated_day > donor.last_donation_date:
        donor.last_donation_date = donated_day

    db.flush()
    create_notification(
        db,
        user_id=donor.user_id,
        event_type=NotificationEventType.DONATION_VERIFICATION,
        title="Donation verified",
        message=(
            f"Your donation of {record.units_donated} unit(s) ({record.blood_group}) "
            "has been verified by hospital staff."
        ),
        reference_type="donation",
        reference_id=record.id,
    )
    record_audit_log(
        db,
        actor=staff_user,
        action="DONATION_VERIFIED",
        entity_type="donation_record",
        entity_id=record.id,
        hospital_id=staff_user.hospital_id,
        details={"donor_id": donor.id, "units_donated": record.units_donated},
    )
    db.commit()
    db.refresh(record)
    return record


def verify_existing_donation(
    db: Session,
    *,
    staff_user: User,
    donation_id: int,
    data: DonationVerify,
) -> DonationRecord:
    """Verify or reject a donation record belonging to the staff user's hospital."""
    record = db.query(DonationRecord).filter(DonationRecord.id == donation_id).first()
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Donation record not found",
        )
    if record.hospital_id != staff_user.hospital_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to verify donations for another hospital",
        )

    if data.status == DonationStatus.REJECTED:
        has_allocations = (
            db.query(InventoryBatchDonation.id)
            .filter(InventoryBatchDonation.donation_id == record.id)
            .first()
        )
        if has_allocations is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot reject a donation that has existing inventory allocations",
            )

    now = datetime.now(timezone.utc)
    record.status = data.status.value
    record.verified_by = staff_user.id
    record.verified_at = now
    if data.notes is not None:
        record.notes = data.notes

    donor = db.query(DonorProfile).filter(DonorProfile.id == record.donor_id).first()
    if donor is not None:
        if data.status == DonationStatus.VERIFIED:
            donated_day = record.donation_date.date()
            if donor.last_donation_date is None or donated_day > donor.last_donation_date:
                donor.last_donation_date = donated_day
        create_notification(
            db,
            user_id=donor.user_id,
            event_type=NotificationEventType.DONATION_VERIFICATION,
            title=f"Donation {data.status.value.lower()}",
            message=f"Your donation record #{record.id} status is now {data.status.value}.",
            reference_type="donation",
            reference_id=record.id,
        )

    record_audit_log(
        db,
        actor=staff_user,
        action="DONATION_STATUS_UPDATED",
        entity_type="donation_record",
        entity_id=record.id,
        hospital_id=staff_user.hospital_id,
        details={"status": record.status},
    )
    db.commit()
    db.refresh(record)
    return record


def update_donor_eligibility(
    db: Session,
    *,
    staff_user: User,
    donor_id: int,
    data: DonorEligibilityUpdate,
) -> DonorProfile:
    """Allow verified medical/hospital staff to record clinical eligibility status."""
    donor = db.query(DonorProfile).filter(DonorProfile.id == donor_id).first()
    if donor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Donor profile not found",
        )

    donor.medically_eligible = data.medically_eligible
    donor.eligibility_verified_by = staff_user.id
    donor.eligibility_verified_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        actor=staff_user,
        action="DONOR_ELIGIBILITY_UPDATED",
        entity_type="donor_profile",
        entity_id=donor.id,
        hospital_id=staff_user.hospital_id,
        details={
            "medically_eligible": data.medically_eligible,
            "notes": data.notes,
        },
    )
    db.commit()
    db.refresh(donor)
    return donor


def send_donor_outreach(
    db: Session,
    *,
    staff_user: User,
    donor_id: int,
    data: DonorOutreachRequest,
) -> None:
    """Send a privacy-safe outreach notification to an available donor."""
    donor = db.query(DonorProfile).filter(DonorProfile.id == donor_id).first()
    if donor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Donor profile not found",
        )
    if not donor.is_available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Donor has opted out of outreach notifications",
        )
    donor_account = db.query(User).filter(User.id == donor.user_id).first()
    if donor_account is None or not donor_account.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Donor account is inactive",
        )

    hospital = (
        db.query(Hospital)
        .filter(Hospital.id == staff_user.hospital_id)
        .first()
    )
    hospital_label = hospital.name if hospital else "A verified hospital"
    blood_label = data.blood_group.value if data.blood_group else donor.blood_group

    create_notification(
        db,
        user_id=donor.user_id,
        event_type=NotificationEventType.DONOR_OUTREACH,
        title=f"Donor outreach from {hospital_label}",
        message=(
            f"{hospital_label} ({hospital.city if hospital else ''}) needs {blood_label} "
            f"support. {data.message}"
        ).strip(),
        reference_type="hospital",
        reference_id=staff_user.hospital_id,
    )
    record_audit_log(
        db,
        actor=staff_user,
        action="DONOR_OUTREACH_SENT",
        entity_type="donor_profile",
        entity_id=donor.id,
        hospital_id=staff_user.hospital_id,
        details={"blood_group": blood_label},
    )
    db.commit()
