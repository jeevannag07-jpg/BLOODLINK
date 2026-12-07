"""Hospital onboarding, admin verification, and staff invitation services."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import HospitalVerificationStatus, UserRole
from app.core.security import generate_secure_token, hash_token
from app.models.hospital import Hospital, HospitalStaffInvitation
from app.models.user import User
from app.schemas.hospital import (
    HospitalPublicResponse,
    HospitalRegister,
    HospitalResponse,
    HospitalStaffInviteResponse,
    HospitalVerificationUpdate,
)
from app.services.audit_service import record_audit_log


def register_hospital(
    db: Session,
    *,
    data: HospitalRegister,
    actor: Optional[User] = None,
) -> Hospital:
    """Register a new hospital starting in unverified PENDING state."""
    email = str(data.email).strip().lower()
    existing = (
        db.query(Hospital)
        .filter(
            (Hospital.registration_number == data.registration_number)
            | (Hospital.email == email)
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A hospital with this registration number or email already exists",
        )

    hospital = Hospital(
        name=data.name,
        registration_number=data.registration_number,
        address=data.address,
        city=data.city,
        state=data.state,
        pincode=data.pincode,
        latitude=data.latitude,
        longitude=data.longitude,
        is_demo=data.is_demo,
        phone=data.phone,
        email=email,
        verification_status=HospitalVerificationStatus.PENDING.value,
        is_verified=False,
        is_active=True,
    )

    try:
        db.add(hospital)
        db.flush()
        record_audit_log(
            db,
            actor=actor,
            action="HOSPITAL_REGISTERED",
            entity_type="hospital",
            entity_id=hospital.id,
            hospital_id=hospital.id,
            details={"registration_number": hospital.registration_number},
        )
        db.commit()
        db.refresh(hospital)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A hospital with this registration number or email already exists",
        )

    return hospital


def get_my_hospital(db: Session, *, staff_user: User) -> Hospital:
    """Return the hospital assigned to the authenticated HOSPITAL_STAFF user."""
    hospital = db.query(Hospital).filter(Hospital.id == staff_user.hospital_id).first()
    if hospital is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned hospital not found",
        )
    return hospital


def get_hospital_by_id(
    db: Session,
    *,
    hospital_id: int,
    current_user: Optional[User],
) -> HospitalResponse | HospitalPublicResponse:
    """Retrieve a hospital with strict cross-hospital and verification isolation."""
    hospital = db.query(Hospital).filter(Hospital.id == hospital_id).first()
    if hospital is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hospital not found",
        )

    if current_user is not None:
        if current_user.role == UserRole.ADMIN.value:
            return HospitalResponse.model_validate(hospital)
        if current_user.role == UserRole.HOSPITAL_STAFF.value:
            if current_user.hospital_id != hospital_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Not authorized to access another hospital's records",
                )
            return HospitalResponse.model_validate(hospital)

    if (
        not hospital.is_active
        or not hospital.is_verified
        or hospital.verification_status != HospitalVerificationStatus.VERIFIED.value
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hospital not found",
        )
    return HospitalPublicResponse.model_validate(hospital)


def list_hospitals(
    db: Session,
    *,
    current_user: Optional[User],
    verification_status: Optional[str] = None,
    city: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[Hospital], int]:
    """List hospitals; non-admin users only see verified and active hospitals."""
    query = db.query(Hospital)
    is_admin = current_user is not None and current_user.role == UserRole.ADMIN.value

    if not is_admin:
        query = query.filter(
            Hospital.is_verified.is_(True),
            Hospital.is_active.is_(True),
            Hospital.verification_status == HospitalVerificationStatus.VERIFIED.value,
        )
    elif verification_status:
        query = query.filter(Hospital.verification_status == verification_status)

    if city:
        query = query.filter(Hospital.city.ilike(f"%{city.strip()}%"))

    total = query.count()
    items = (
        query.order_by(Hospital.created_at.desc(), Hospital.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total


def verify_hospital(
    db: Session,
    *,
    admin_user: User,
    hospital_id: int,
    data: HospitalVerificationUpdate,
) -> Hospital:
    """Approve or reject a hospital onboarding application (ADMIN only)."""
    hospital = db.query(Hospital).filter(Hospital.id == hospital_id).first()
    if hospital is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hospital not found",
        )

    now = datetime.now(timezone.utc)
    hospital.verification_status = data.verification_status
    hospital.is_verified = (
        data.verification_status == HospitalVerificationStatus.VERIFIED.value
    )
    hospital.verified_by = admin_user.id
    hospital.verified_at = now
    hospital.rejection_reason = (
        data.rejection_reason
        if data.verification_status == HospitalVerificationStatus.REJECTED.value
        else None
    )
    if data.is_active is not None:
        hospital.is_active = data.is_active

    record_audit_log(
        db,
        actor=admin_user,
        action="HOSPITAL_VERIFICATION_UPDATED",
        entity_type="hospital",
        entity_id=hospital.id,
        hospital_id=hospital.id,
        details={
            "verification_status": hospital.verification_status,
            "is_verified": hospital.is_verified,
            "is_active": hospital.is_active,
            "rejection_reason": hospital.rejection_reason,
        },
    )
    db.commit()
    db.refresh(hospital)
    return hospital


def create_staff_invitation(
    db: Session,
    *,
    actor: User,
    hospital_id: int,
    email: str,
) -> HospitalStaffInviteResponse:
    """Create a single-use staff onboarding invitation for a verified hospital."""
    if actor.role == UserRole.HOSPITAL_STAFF.value and actor.hospital_id != hospital_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to invite staff for another hospital",
        )
    if actor.role not in {UserRole.ADMIN.value, UserRole.HOSPITAL_STAFF.value}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to invite hospital staff",
        )

    hospital = db.query(Hospital).filter(Hospital.id == hospital_id).first()
    if hospital is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hospital not found",
        )
    if (
        not hospital.is_active
        or not hospital.is_verified
        or hospital.verification_status != HospitalVerificationStatus.VERIFIED.value
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot onboard staff for an unverified or inactive hospital",
        )

    normalized_email = email.strip().lower()
    existing_user = db.query(User).filter(User.email == normalized_email).first()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user account with this email already exists",
        )

    pending_invites = (
        db.query(HospitalStaffInvitation)
        .filter(
            HospitalStaffInvitation.hospital_id == hospital.id,
            HospitalStaffInvitation.email == normalized_email,
            HospitalStaffInvitation.accepted_at.is_(None),
            HospitalStaffInvitation.is_revoked.is_(False),
        )
        .all()
    )
    for old_invite in pending_invites:
        old_invite.is_revoked = True

    raw_token = generate_secure_token()
    expires_at = datetime.now(timezone.utc) + timedelta(
        hours=settings.STAFF_INVITE_EXPIRE_HOURS
    )

    invite = HospitalStaffInvitation(
        hospital_id=hospital.id,
        email=normalized_email,
        token_hash=hash_token(raw_token),
        invited_by=actor.id,
        expires_at=expires_at,
    )
    db.add(invite)
    db.flush()
    record_audit_log(
        db,
        actor=actor,
        action="HOSPITAL_STAFF_INVITED",
        entity_type="hospital_staff_invitation",
        entity_id=invite.id,
        hospital_id=hospital.id,
        details={"invited_email": normalized_email},
    )
    db.commit()
    db.refresh(invite)

    return HospitalStaffInviteResponse(
        id=invite.id,
        hospital_id=invite.hospital_id,
        email=invite.email,
        expires_at=invite.expires_at,
        invitation_token=raw_token,
        created_at=invite.created_at,
    )


def list_hospital_staff(
    db: Session,
    *,
    actor: User,
    hospital_id: int,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[User], int]:
    """List staff users for a hospital with cross-hospital isolation."""
    if actor.role == UserRole.HOSPITAL_STAFF.value and actor.hospital_id != hospital_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view another hospital's staff",
        )
    if actor.role not in {UserRole.ADMIN.value, UserRole.HOSPITAL_STAFF.value}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )

    query = db.query(User).filter(
        User.hospital_id == hospital_id,
        User.role == UserRole.HOSPITAL_STAFF.value,
    )
    total = query.count()
    items = (
        query.order_by(User.created_at.desc(), User.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total
