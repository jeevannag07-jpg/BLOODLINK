"""Public verified blood inventory discovery and search routes."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.constants import BloodComponent, BloodGroup
from app.database import get_db
from app.schemas.search import BloodSearchResponse, LocationResolveResponse
from app.services import search_service


router = APIRouter(
    prefix="/search",
    tags=["Blood Discovery"],
)


@router.get(
    "/locations/resolve",
    response_model=LocationResolveResponse,
    summary="Resolve a supported Karnataka town name or PIN code to reference coordinates",
)
def resolve_location(
    query: str = Query(..., min_length=2, max_length=100),
):
    return search_service.resolve_location_query(query)


@router.get(
    "/blood",
    response_model=BloodSearchResponse,
    summary="Search verified hospitals for available non-expired blood inventory",
)
def search_blood(
    blood_group: Optional[BloodGroup] = Query(default=None),
    city: Optional[str] = Query(default=None, max_length=100),
    pincode: Optional[str] = Query(default=None, max_length=10),
    component: Optional[BloodComponent] = Query(default=None),
    min_units: int = Query(default=1, ge=1, le=1000),
    include_partial: bool = Query(default=False),
    user_lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    user_lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    radius_km: Optional[float] = Query(default=None, gt=0.0, le=500.0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=250),
    radar_mode: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    if (user_lat is None) != (user_lon is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Both user_lat and user_lon must be provided together.",
        )
    if radius_km is not None and (user_lat is None or user_lon is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="user_lat and user_lon are required when radius_km is provided.",
        )
    return search_service.search_available_blood(
        db,
        blood_group=blood_group.value if blood_group else None,
        city=city,
        pincode=pincode,
        component=component.value if component else None,
        min_units=min_units,
        include_partial=include_partial,
        user_lat=user_lat,
        user_lon=user_lon,
        radius_km=radius_km,
        skip=skip,
        limit=limit,
        radar_mode=radar_mode,
    )
