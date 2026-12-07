"""Deterministic Shortage Risk Intelligence routes."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.constants import BloodComponent, BloodGroup, UserRole
from app.core.dependencies import require_roles
from app.database import get_db
from app.models.user import User
from app.schemas.shortage import ShortageRiskResponse
from app.services import shortage_service


router = APIRouter(
    prefix="/shortage",
    tags=["Shortage Intelligence"],
)


@router.get(
    "/risk",
    response_model=ShortageRiskResponse,
    summary="Evaluate deterministic blood shortage risk across verified hospitals",
)
def get_shortage_risk(
    hospital_id: Optional[int] = Query(default=None, gt=0),
    city: Optional[str] = Query(default=None, max_length=100),
    blood_group: Optional[BloodGroup] = Query(default=None),
    component: Optional[BloodComponent] = Query(default=None),
    include_demo: bool = Query(default=True),
    current_user: User = Depends(require_roles(UserRole.HOSPITAL_STAFF, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    effective_hospital_id = hospital_id
    if current_user.role == UserRole.HOSPITAL_STAFF.value:
        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Hospital staff user is not linked to any hospital",
            )
        if hospital_id is not None and hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another hospital's shortage risk",
            )
        effective_hospital_id = current_user.hospital_id

    return shortage_service.evaluate_shortage_risk(
        db,
        hospital_id=effective_hospital_id,
        city=city,
        blood_group=blood_group.value if blood_group else None,
        component=component.value if component else None,
        include_demo=include_demo,
    )
