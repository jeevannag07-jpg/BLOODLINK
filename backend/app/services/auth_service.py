"""Authentication, registration, and staff invitation acceptance services."""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import HospitalVerificationStatus, UserRole
from app.core.rate_limit import LoginRateLimiter, login_rate_limiter
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.hospital import Hospital, HospitalStaffInvitation
from app.models.inventory import ensure_utc
from app.models.user import User
from app.schemas.auth import StaffAcceptInvitationRequest, UserRegister
from app.services.audit_service import record_audit_log


def register_public_user(db: Session, user_data: UserRegister) -> User:
    """Register a public PATIENT or DONOR account with Argon2 password hashing."""
    email = str(user_data.email).strip().lower()

    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    new_user = User(
        full_name=user_data.full_name,
        email=email,
        phone=user_data.phone,
        password_hash=hash_password(user_data.password),
        role=user_data.role,
        is_active=True,
        is_verified=False,
    )

    try:
        db.add(new_user)
        db.flush()
        record_audit_log(
            db,
            actor=new_user,
            action="USER_REGISTERED",
            entity_type="user",
            entity_id=new_user.id,
            details={"role": new_user.role},
        )
        db.commit()
        db.refresh(new_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    return new_user


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    client_ip: str = "unknown",
    limiter: LoginRateLimiter = login_rate_limiter,
) -> dict:
    """Validate credentials with rate limiting and return JWT token payload."""
    normalized_email = email.strip().lower()
    rate_key = f"{client_ip}:{normalized_email}"
    ip_rate_key = f"ip:{client_ip}"

    limiter.max_attempts = settings.LOGIN_RATE_LIMIT_ATTEMPTS
    limiter.window_seconds = settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS

    if limiter.is_limited(rate_key) or limiter.is_limited(
        ip_rate_key, max_attempts=settings.LOGIN_RATE_LIMIT_ATTEMPTS * 3
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please try again shortly.",
        )

    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not verify_password(password, user.password_hash):
        limiter.record_failure(rate_key)
        limiter.record_failure(ip_rate_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive",
        )

    limiter.clear(rate_key)
    limiter.clear(ip_rate_key)

    token_claims: dict[str, object] = {
        "sub": str(user.id),
        "role": user.role,
    }
    if user.hospital_id is not None:
        token_claims["hospital_id"] = user.hospital_id

    access_token = create_access_token(token_claims)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user,
    }


def accept_staff_invitation(
    db: Session,
    payload: StaffAcceptInvitationRequest,
) -> User:
    """Provision a HOSPITAL_STAFF account from a valid, unused hospital invitation."""
    token_digest = hash_token(payload.invitation_token)
    invite = (
        db.query(HospitalStaffInvitation)
        .filter(HospitalStaffInvitation.token_hash == token_digest)
        .first()
    )

    if invite is None or invite.is_revoked or invite.accepted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already used staff invitation token",
        )

    now = datetime.now(timezone.utc)
    if ensure_utc(invite.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Staff invitation token has expired",
        )

    hospital = db.query(Hospital).filter(Hospital.id == invite.hospital_id).first()
    if (
        hospital is None
        or not hospital.is_active
        or not hospital.is_verified
        or hospital.verification_status != HospitalVerificationStatus.VERIFIED.value
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Associated hospital is not active and verified",
        )

    existing_user = db.query(User).filter(User.email == invite.email).first()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this invited email already exists",
        )

    staff_user = User(
        full_name=payload.full_name,
        email=invite.email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role=UserRole.HOSPITAL_STAFF.value,
        hospital_id=hospital.id,
        is_active=True,
        is_verified=True,
    )

    try:
        db.add(staff_user)
        db.flush()

        invite.accepted_at = now
        invite.accepted_user_id = staff_user.id

        record_audit_log(
            db,
            actor=staff_user,
            action="HOSPITAL_STAFF_ONBOARDED",
            entity_type="user",
            entity_id=staff_user.id,
            hospital_id=hospital.id,
            details={"invitation_id": invite.id},
        )
        db.commit()
        db.refresh(staff_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to complete staff onboarding due to duplicate account",
        )

    return staff_user
