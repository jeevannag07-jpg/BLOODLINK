"""Blood request, reservation, and status history Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.constants import (
    BloodComponent,
    BloodGroup,
    RequestStatus,
    UrgencyLevel,
)


class BloodRequestCreate(BaseModel):
    hospital_id: int = Field(gt=0)
    blood_group: BloodGroup
    component: BloodComponent = BloodComponent.WHOLE_BLOOD
    units_requested: int = Field(gt=0, le=100)
    urgency: UrgencyLevel = UrgencyLevel.NORMAL
    patient_location: str = Field(min_length=2, max_length=200)
    required_by: datetime
    additional_notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("patient_location")
    @classmethod
    def strip_location(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Patient location cannot be blank")
        return cleaned


class BloodRequestStatusUpdate(BaseModel):
    status: RequestStatus
    reason: Optional[str] = Field(default=None, max_length=500)


class BloodRequestStatusHistoryResponse(BaseModel):
    id: int
    request_id: int
    from_status: Optional[str] = None
    to_status: str
    changed_by: int
    reason: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BloodRequestReservationResponse(BaseModel):
    id: int
    request_id: int
    inventory_id: int
    units_reserved: int
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BloodRequestResponse(BaseModel):
    id: int
    patient_id: int
    hospital_id: int
    blood_group: str
    component: str
    units_requested: int
    urgency: str
    status: str
    patient_location: str
    required_by: datetime
    additional_notes: Optional[str] = None
    reviewed_by: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    review_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BloodRequestDetailResponse(BloodRequestResponse):
    status_history: List[BloodRequestStatusHistoryResponse] = []
    reservations: List[BloodRequestReservationResponse] = []
