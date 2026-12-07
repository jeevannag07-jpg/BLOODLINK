"""FastAPI authentication and role-based authorization dependencies."""

from typing import Callable, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy.orm import Session

from app.core.constants import HospitalVerificationStatus, UserRole
from app.core.security import decode_access_token
from app.database import get_db
from app.models.hospital import Hospital
from app.models.user import User


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


def _credentials_exception() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate JWT bearer token and return the active authenticated user."""
    credentials_exception = _credentials_exception()

    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        user_id_int = int(user_id)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id_int).first()
    if user is None or not user.is_active:
        raise credentials_exception

    return user


def get_current_user_optional(
    token: Optional[str] = Depends(optional_oauth2_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Return authenticated user if a valid token is supplied, else None."""
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if user_id is None:
            return None
        user_id_int = int(user_id)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None

    user = db.query(User).filter(User.id == user_id_int).first()
    if user is None or not user.is_active:
        return None
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Dependency factory enforcing that current user holds one of allowed_roles."""
    allowed_values = {r.value for r in allowed_roles}

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this operation",
            )
        return current_user

    return _checker


require_patient = require_roles(UserRole.PATIENT)
require_donor = require_roles(UserRole.DONOR)
require_admin = require_roles(UserRole.ADMIN)


def require_hospital_staff(
    current_user: User = Depends(get_current_user),
) -> User:
    """Require an authenticated HOSPITAL_STAFF user linked to a hospital."""
    if current_user.role != UserRole.HOSPITAL_STAFF.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hospital staff privileges required",
        )
    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff account is not assigned to an authorized hospital",
        )
    return current_user


def require_verified_hospital_staff(
    current_user: User = Depends(require_hospital_staff),
    db: Session = Depends(get_db),
) -> User:
    """Require HOSPITAL_STAFF belonging to an active, verified hospital."""
    hospital = (
        db.query(Hospital)
        .filter(Hospital.id == current_user.hospital_id)
        .first()
    )
    if (
        hospital is None
        or not hospital.is_active
        or not hospital.is_verified
        or hospital.verification_status != HospitalVerificationStatus.VERIFIED.value
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your hospital must be active and verified to perform this action",
        )
    return current_user
