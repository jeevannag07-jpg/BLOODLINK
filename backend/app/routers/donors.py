"""Donor profile, availability, donation verification, and outreach routes."""

from typing import Optional, Union

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.constants import BloodGroup, DonationStatus

from app.core.dependencies import (
    get_current_user,
    require_donor,
    require_verified_hospital_staff,
)
from app.database import get_db
from app.models.user import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.donor import (
    DonationCreate,
    DonationResponse,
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
from app.services import donor_service


router = APIRouter(
    prefix="/donors",
    tags=["Donors"],
)


@router.post(
    "/profile",
    response_model=DonorResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a donor profile (DONOR accounts only)",
)
def create_donor_profile(
    data: DonorProfileCreate,
    current_user: User = Depends(require_donor),
    db: Session = Depends(get_db),
):
    return donor_service.create_donor_profile(db, donor_user=current_user, data=data)


@router.get(
    "/me",
    response_model=DonorResponse,
    summary="Get authenticated donor's own profile",
)
def get_my_donor_profile(
    current_user: User = Depends(require_donor),
    db: Session = Depends(get_db),
):
    return donor_service.get_my_donor_profile(db, donor_user=current_user)


@router.put(
    "/me",
    response_model=DonorResponse,
    summary="Update authenticated donor's profile",
)
def update_my_donor_profile(
    data: DonorProfileUpdate,
    current_user: User = Depends(require_donor),
    db: Session = Depends(get_db),
):
    return donor_service.update_my_donor_profile(db, donor_user=current_user, data=data)


@router.patch(
    "/me/availability",
    response_model=DonorResponse,
    summary="Update donor willingness-to-be-contacted availability",
)
def update_my_availability(
    data: DonorAvailabilityUpdate,
    current_user: User = Depends(require_donor),
    db: Session = Depends(get_db),
):
    return donor_service.update_my_availability(db, donor_user=current_user, data=data)


@router.get(
    "/me/donations",
    response_model=PaginatedResponse[DonationResponse],
    summary="List authenticated donor's donation history",
)
def list_my_donations(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_donor),
    db: Session = Depends(get_db),
):
    items, total = donor_service.list_my_donations(
        db, donor_user=current_user, skip=skip, limit=limit
    )
    return PaginatedResponse(
        items=[DonationResponse.model_validate(x) for x in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post(
    "/donations",
    response_model=DonationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record and verify a donation (verified hospital staff only)",
)
def record_verified_donation(
    data: DonationCreate,
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    return donor_service.record_and_verify_donation(
        db, staff_user=current_user, data=data
    )


@router.patch(
    "/donations/{donation_id}/verify",
    response_model=DonationResponse,
    summary="Verify or reject a donation record at staff's hospital",
)
def verify_donation(
    donation_id: int,
    data: DonationVerify,
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    return donor_service.verify_existing_donation(
        db, staff_user=current_user, donation_id=donation_id, data=data
    )


@router.patch(
    "/{donor_id}/eligibility",
    response_model=DonorResponse,
    summary="Verify donor medical eligibility (verified hospital staff only)",
)
def update_donor_eligibility(
    donor_id: int,
    data: DonorEligibilityUpdate,
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    return donor_service.update_donor_eligibility(
        db, staff_user=current_user, donor_id=donor_id, data=data
    )


@router.post(
    "/{donor_id}/outreach",
    response_model=MessageResponse,
    summary="Send donor outreach notification (verified hospital staff only)",
)
def send_donor_outreach(
    donor_id: int,
    data: DonorOutreachRequest,
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    donor_service.send_donor_outreach(
        db, staff_user=current_user, donor_id=donor_id, data=data
    )
    return MessageResponse(message="Donor outreach notification queued")


@router.get(
    "/hospital/directory",
    response_model=PaginatedResponse[DonorStaffResponse],
    summary="List registered donors for verified hospital staff (privacy-scoped)",
)
def list_donors_for_hospital_staff(
    blood_group: Optional[BloodGroup] = Query(default=None),
    city: Optional[str] = Query(default=None, max_length=100),
    available_only: bool = Query(default=False),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    items, total = donor_service.list_donors_for_staff(
        db,
        staff_user=current_user,
        blood_group=blood_group.value if blood_group else None,
        city=city,
        available_only=available_only,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get(
    "/donations/hospital/me",
    response_model=PaginatedResponse[DonationResponse],
    summary="List donation records belonging strictly to the staff's hospital",
)
def list_my_hospital_donations(
    status_filter: Optional[DonationStatus] = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    items, total = donor_service.list_hospital_donations(
        db,
        staff_user=current_user,
        status_filter=status_filter.value if status_filter else None,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse(
        items=[DonationResponse.model_validate(x) for x in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{donor_id}",
    response_model=Union[DonorResponse, DonorStaffResponse, DonorPublicResponse],
    summary="Get donor profile with role- and privacy-scoped fields",
)
def get_donor_profile(
    donor_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return donor_service.get_donor_by_id(
        db, donor_id=donor_id, current_user=current_user
    )
