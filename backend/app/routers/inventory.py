"""Blood inventory management routes for verified hospital staff."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.constants import (
    BloodComponent,
    BloodGroup,
    HospitalVerificationStatus,
    UserRole,
)
from app.core.dependencies import get_current_user, require_verified_hospital_staff
from app.database import get_db
from app.models.hospital import Hospital
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.inventory import (
    InventoryAuditLogResponse,
    InventoryCreate,
    InventoryResponse,
    InventoryUpdate,
)
from app.schemas.lineage import (
    DonationAllocationCreate,
    InventoryBatchDonationResponse,
)
from app.services import inventory_service, lineage_service


router = APIRouter(
    prefix="/inventory",
    tags=["Inventory"],
)


def _ensure_verified_staff_or_admin(current_user: User, db: Session) -> None:
    if current_user.role == UserRole.ADMIN.value:
        return
    if current_user.role != UserRole.HOSPITAL_STAFF.value or current_user.hospital_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verified hospital staff privileges required",
        )
    hospital = db.query(Hospital).filter(Hospital.id == current_user.hospital_id).first()
    if (
        hospital is None
        or not hospital.is_active
        or not hospital.is_verified
        or hospital.verification_status != HospitalVerificationStatus.VERIFIED.value
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your hospital must be active and verified to manage inventory",
        )


@router.post(
    "/",
    response_model=InventoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add new verified blood inventory stock",
)
def create_inventory(
    data: InventoryCreate,
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    return inventory_service.create_inventory(db, staff_user=current_user, data=data)


@router.get(
    "/",
    response_model=PaginatedResponse[InventoryResponse],
    summary="List hospital inventory scoped by hospital ownership",
)
def list_inventory(
    hospital_id: Optional[int] = Query(default=None, gt=0),
    blood_group: Optional[BloodGroup] = Query(default=None),
    component: Optional[BloodComponent] = Query(default=None),
    include_expired: bool = Query(default=False),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_verified_staff_or_admin(current_user, db)
    items, total = inventory_service.list_inventory(
        db,
        current_user=current_user,
        hospital_id=hospital_id,
        blood_group=blood_group.value if blood_group else None,
        component=component.value if component else None,
        include_expired=include_expired,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get(
    "/hospital/me",
    response_model=PaginatedResponse[InventoryResponse],
    summary="List inventory batches for the authenticated staff's hospital",
)
def get_my_hospital_inventory(
    blood_group: Optional[BloodGroup] = Query(default=None),
    component: Optional[BloodComponent] = Query(default=None),
    include_expired: bool = Query(default=False),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    items, total = inventory_service.list_inventory(
        db,
        current_user=current_user,
        hospital_id=current_user.hospital_id,
        blood_group=blood_group.value if blood_group else None,
        component=component.value if component else None,
        include_expired=include_expired,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get(
    "/{inventory_id}",
    response_model=InventoryResponse,
    summary="Get a single blood inventory batch",
)
def get_inventory_item(
    inventory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_verified_staff_or_admin(current_user, db)
    return inventory_service.get_inventory_item(
        db, current_user=current_user, inventory_id=inventory_id
    )


@router.get(
    "/{inventory_id}/audit",
    response_model=PaginatedResponse[InventoryAuditLogResponse],
    summary="Get immutable audit history for an inventory batch",
)
def get_inventory_audit_trail(
    inventory_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    items, total = inventory_service.list_inventory_audit_logs(
        db,
        staff_user=current_user,
        inventory_id=inventory_id,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse(
        items=[InventoryAuditLogResponse.model_validate(x) for x in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.put(
    "/{inventory_id}",
    response_model=InventoryResponse,
    summary="Update a blood inventory batch",
)
def update_inventory(
    inventory_id: int,
    data: InventoryUpdate,
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    return inventory_service.update_inventory(
        db, staff_user=current_user, inventory_id=inventory_id, data=data
    )


@router.delete(
    "/{inventory_id}",
    response_model=InventoryResponse,
    summary="Archive an inventory batch without deleting stock history",
)
def archive_inventory(
    inventory_id: int,
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    return inventory_service.archive_inventory(
        db, staff_user=current_user, inventory_id=inventory_id
    )


@router.post(
    "/{inventory_id}/donations",
    response_model=InventoryBatchDonationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Link a verified donation to an inventory batch",
)
def allocate_donation_to_batch(
    inventory_id: int,
    data: DonationAllocationCreate,
    current_user: User = Depends(require_verified_hospital_staff),
    db: Session = Depends(get_db),
):
    return lineage_service.allocate_donation_to_inventory(
        db,
        staff_user=current_user,
        inventory_id=inventory_id,
        data=data,
    )


@router.get(
    "/{inventory_id}/donations",
    response_model=list[InventoryBatchDonationResponse],
    summary="List verified donation allocations linked to an inventory batch",
)
def list_batch_donations(
    inventory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_verified_staff_or_admin(current_user, db)
    return lineage_service.list_inventory_donations(
        db,
        current_user=current_user,
        inventory_id=inventory_id,
    )
