"""Read-only Blood Journey Traceability routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.traceability import (
    InventoryJourneyResponse,
    RequestJourneyResponse,
)
from app.services import traceability_service


router = APIRouter(
    prefix="/traceability",
    tags=["Traceability"],
)


@router.get(
    "/requests/{request_id}",
    response_model=RequestJourneyResponse,
    summary="Reconstruct batch-level blood journey for a blood request",
)
def get_request_journey(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return traceability_service.get_request_journey(
        db,
        current_user=current_user,
        request_id=request_id,
    )


@router.get(
    "/inventory/{inventory_id}",
    response_model=InventoryJourneyResponse,
    summary="Reconstruct batch-level blood journey for an inventory batch",
)
def get_inventory_journey(
    inventory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return traceability_service.get_inventory_journey(
        db,
        current_user=current_user,
        inventory_id=inventory_id,
    )
