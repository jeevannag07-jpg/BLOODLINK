"""Blood discovery search and confidence engine Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


SEARCH_DISCLAIMER = (
    "Results reflect hospital-reported non-expired blood inventory only and do not "
    "guarantee transfusion compatibility or clinical suitability. Donor availability "
    "is tracked separately and excluded from inventory counts."
)


class ConfidenceAssessment(BaseModel):
    confidence_level: str
    freshness_status: str
    last_updated_hours_ago: Optional[float] = None
    expiring_soon_units: int = 0
    earliest_expiry_at: Optional[datetime] = None
    confidence_reasons: List[str] = Field(default_factory=list)


class BloodSearchResult(BaseModel):
    hospital_id: int
    stock_id: Optional[str] = None
    hospital_name: str
    city: str
    state: str
    pincode: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_demo: bool = False
    blood_group: str
    component: str
    available_units: int
    stock_level: str = "ADEQUATE"
    last_inventory_update: Optional[datetime] = None
    availability_status: str
    distance_km: Optional[float] = None
    distance_label: Optional[str] = None

    # Phase 9: Confidence & Intelligent Discovery fields
    is_verified_hospital: bool = True
    confidence_level: str = "MODERATE CONFIDENCE"
    confidence_reasons: List[str] = Field(default_factory=list)
    freshness_status: str = "FRESH"
    earliest_expiry_at: Optional[datetime] = None
    expiring_soon_units: int = 0
    fulfills_requested_quantity: bool = True
    recommendation_reasons: List[str] = Field(default_factory=list)
    rank_position: int = 1


class BloodSearchResponse(BaseModel):
    results: List[BloodSearchResult]
    total: int
    skip: int
    limit: int
    disclaimer: str = SEARCH_DISCLAIMER


class LocationResolveResponse(BaseModel):
    matched: bool
    query: str
    label: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    source: str
    coordinate_precision: Optional[str] = None
    is_approximate: bool = False
    message: Optional[str] = None
