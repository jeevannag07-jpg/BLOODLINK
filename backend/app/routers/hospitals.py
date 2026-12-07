"""Hospital registration, verification, and staff onboarding routes."""

from typing import Optional, Union

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.constants import HospitalVerificationStatus, UserRole
from app.core.dependencies import (
    get_current_user,
    get_current_user_optional,
    require_admin,
    require_hospital_staff,
    require_verified_hospital_staff,
)
from app.database import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.hospital import (
    HospitalPublicResponse,
    HospitalRegister,
    HospitalResponse,
    HospitalStaffInviteCreate,
    HospitalStaffInviteResponse,
    HospitalStaffMemberResponse,
    HospitalVerificationUpdate,
)
from app.services import hospital_service


router = APIRouter(
    prefix="/hospitals",
    tags=["Hospitals"],
)


@router.post(
    "/register",
    response_model=HospitalResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a hospital onboarding application (starts unverified)",
)
def register_hospital(
    data: HospitalRegister,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    return hospital_service.register_hospital(db, data=data, actor=current_user)


@router.get(
    "/me",
    response_model=HospitalResponse,
    summary="Get the authenticated staff user's assigned hospital",
)
def get_my_hospital(
    current_user: User = Depends(require_hospital_staff),
    db: Session = Depends(get_db),
):
    return hospital_service.get_my_hospital(db, staff_user=current_user)


@router.get(
    "/me/staff",
    response_model=PaginatedResponse[HospitalStaffMemberResponse],
    summary="List staff members of the authenticated staff user's hospital",
)
def list_my_hospital_staff(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_hospital_staff),
    db: Session = Depends(get_db),
):
    items, total = hospital_service.list_hospital_staff(
        db,
        actor=current_user,
        hospital_id=current_user.hospital_id,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse(
        items=[HospitalStaffMemberResponse.model_validate(u) for u in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post(
    "/me/staff/invitations",
    response_model=HospitalStaffInviteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invite a new staff member to the authenticated staff's verified hospital",
)
def invite_staff_to_my_hospital(
    data: HospitalStaffInviteCreate,
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    return hospital_service.create_staff_invitation(
        db,
        actor=current_user,
        hospital_id=current_user.hospital_id,
        email=str(data.email),
    )


@router.get(
    "/",
    response_model=Union[
        PaginatedResponse[HospitalResponse],
        PaginatedResponse[HospitalPublicResponse],
    ],
    summary="List verified hospitals (or all hospitals for admins)",
)
def list_hospitals(
    verification_status: Optional[HospitalVerificationStatus] = Query(default=None),
    city: Optional[str] = Query(default=None, max_length=100),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    items, total = hospital_service.list_hospitals(
        db,
        current_user=current_user,
        verification_status=verification_status.value if verification_status else None,
        city=city,
        skip=skip,
        limit=limit,
    )
    if current_user is not None and current_user.role == UserRole.ADMIN.value:
        return PaginatedResponse(
            items=[HospitalResponse.model_validate(h) for h in items],
            total=total,
            skip=skip,
            limit=limit,
        )
    return PaginatedResponse(
        items=[HospitalPublicResponse.model_validate(h) for h in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{hospital_id}",
    response_model=Union[HospitalResponse, HospitalPublicResponse],
    summary="Get hospital details with cross-hospital access protection",
)
def get_hospital(
    hospital_id: int,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    return hospital_service.get_hospital_by_id(
        db, hospital_id=hospital_id, current_user=current_user
    )


@router.patch(
    "/{hospital_id}/verification",
    response_model=HospitalResponse,
    tags=["Administration"],
    summary="Approve or reject a hospital registration (ADMIN only)",
)
def verify_hospital(
    hospital_id: int,
    data: HospitalVerificationUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return hospital_service.verify_hospital(
        db, admin_user=admin_user, hospital_id=hospital_id, data=data
    )


@router.post(
    "/{hospital_id}/staff/invitations",
    response_model=HospitalStaffInviteResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Administration"],
    summary="Create a staff onboarding invitation for a verified hospital",
)
def invite_hospital_staff(
    hospital_id: int,
    data: HospitalStaffInviteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return hospital_service.create_staff_invitation(
        db, actor=current_user, hospital_id=hospital_id, email=str(data.email)
    )
