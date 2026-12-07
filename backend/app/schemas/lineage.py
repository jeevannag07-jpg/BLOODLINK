"""Pydantic schemas for donation-to-inventory lineage allocations."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DonationAllocationCreate(BaseModel):
    donation_id: int = Field(gt=0)
    units_allocated: int = Field(gt=0, le=1000)


class InventoryBatchDonationResponse(BaseModel):
    id: int
    inventory_id: int
    donation_id: int
    units_allocated: int
    created_by: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
