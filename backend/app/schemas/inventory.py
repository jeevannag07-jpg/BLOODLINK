"""Blood inventory and inventory audit Pydantic schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.constants import BloodComponent, BloodGroup


class InventoryCreate(BaseModel):
    blood_group: BloodGroup
    component: BloodComponent = BloodComponent.WHOLE_BLOOD
    units_total: int = Field(gt=0, le=10000)
    units_expired: int = Field(default=0, ge=0, le=10000)
    expires_at: datetime
    reason: Optional[str] = Field(default="Initial stock entry", max_length=300)

    @model_validator(mode="after")
    def validate_units(self) -> "InventoryCreate":
        if self.units_expired > self.units_total:
            raise ValueError("Expired units cannot exceed total units")
        return self


class InventoryUpdate(BaseModel):
    blood_group: Optional[BloodGroup] = None
    component: Optional[BloodComponent] = None
    units_total: Optional[int] = Field(default=None, ge=0, le=10000)
    units_expired: Optional[int] = Field(default=None, ge=0, le=10000)
    expires_at: Optional[datetime] = None
    reason: Optional[str] = Field(default=None, max_length=300)


class InventoryResponse(BaseModel):
    id: int
    hospital_id: int
    blood_group: str
    component: str
    units_total: int
    units_reserved: int
    units_expired: int
    available_units: int
    is_expired: bool
    is_archived: bool
    expires_at: datetime
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InventoryAuditLogResponse(BaseModel):
    id: int
    inventory_id: int
    hospital_id: int
    actor_id: int
    action: str
    delta_total: int
    delta_reserved: int
    delta_expired: int
    units_total_after: int
    units_reserved_after: int
    units_expired_after: int
    reason: Optional[str] = None
    reference_request_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
