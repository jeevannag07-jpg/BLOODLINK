"""Patient-to-hospital blood request and status workflow routes."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.constants import RequestStatus
from app.core.dependencies import (
    get_current_user,
    require_patient,
    require_verified_hospital_staff,
)
from app.database import get_db
from app.models.user import User
from app.schemas.blood_request import (
    BloodRequestCreate,
    BloodRequestDetailResponse,
    BloodRequestResponse,
    BloodRequestStatusUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services import request_service


router = APIRouter(
    prefix="/requests",
    tags=["Blood Requests"],
)


@router.post(
    "/",
    response_model=BloodRequestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a patient blood request to a verified hospital",
)
def create_blood_request(
    data: BloodRequestCreate,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return request_service.create_blood_request(
        db, patient_user=current_user, data=data
    )


@router.get(
    "/me",
    response_model=PaginatedResponse[BloodRequestResponse],
    summary="List blood requests submitted by the authenticated patient",
)
def list_my_requests(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    items, total = request_service.list_my_requests(
        db, patient_user=current_user, skip=skip, limit=limit
    )
    return PaginatedResponse(
        items=[BloodRequestResponse.model_validate(r) for r in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/hospital/me",
    response_model=PaginatedResponse[BloodRequestResponse],
    summary="List blood requests assigned to the authenticated staff's hospital",
)
def list_my_hospital_requests(
    status_filter: Optional[RequestStatus] = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    items, total = request_service.list_hospital_requests(
        db,
        staff_user=current_user,
        status_filter=status_filter.value if status_filter else None,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse(
        items=[BloodRequestResponse.model_validate(r) for r in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{request_id}",
    response_model=BloodRequestDetailResponse,
    summary="Get blood request details including status history and reservations",
)
def get_blood_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return request_service.get_blood_request_detail(
        db, current_user=current_user, request_id=request_id
    )


@router.patch(
    "/{request_id}/status",
    response_model=BloodRequestResponse,
    summary="Transition blood request status with atomic inventory reservation/release",
)
def update_blood_request_status(
    request_id: int,
    data: BloodRequestStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return request_service.update_blood_request_status(
        db, current_user=current_user, request_id=request_id, data=data
    )
