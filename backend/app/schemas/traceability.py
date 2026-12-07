"""Pydantic response schemas for read-only Blood Journey Traceability APIs."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class TraceabilityHospitalSummary(BaseModel):
    id: int
    name: str
    city: str
    state: str
    pincode: str
    verification_status: str
    is_verified: bool
    is_active: bool


class DonationContributionSummary(BaseModel):
    allocation_id: int
    donation_id: int
    blood_group: str
    component: str
    units_allocated: int
    verification_status: str
    donation_date: datetime
    verified_at: Optional[datetime] = None
    allocated_at: datetime
    allocated_by: Optional[int] = None


class InventoryAuditEventSummary(BaseModel):
    id: int
    action: str
    delta_total: int
    delta_reserved: int
    delta_expired: int
    units_total_after: int
    units_reserved_after: int
    units_expired_after: int
    reason: Optional[str] = None
    reference_request_id: Optional[int] = None
    actor_id: Optional[int] = None
    created_at: datetime


class RequestStatusEventSummary(BaseModel):
    id: int
    from_status: Optional[str] = None
    to_status: str
    reason: Optional[str] = None
    changed_by: Optional[int] = None
    created_at: datetime


class RequestReservationBatchSummary(BaseModel):
    reservation_id: int
    inventory_id: int
    blood_group: str
    component: str
    units_reserved: int
    reservation_status: str
    batch_expires_at: datetime
    batch_created_at: datetime
    reserved_at: datetime
    fulfilled_at: Optional[datetime] = None
    released_at: Optional[datetime] = None
    has_donation_lineage: bool
    donation_lineage_note: str
    donation_contributions: List[DonationContributionSummary] = Field(
        default_factory=list
    )
    audit_events: List[InventoryAuditEventSummary] = Field(default_factory=list)


class RequestJourneyResponse(BaseModel):
    request_id: int
    status: str
    blood_group: str
    component: str
    units_requested: int
    urgency: str
    created_at: datetime
    required_by: datetime
    reviewed_at: Optional[datetime] = None
    hospital: TraceabilityHospitalSummary
    status_history: List[RequestStatusEventSummary] = Field(default_factory=list)
    reservations: List[RequestReservationBatchSummary] = Field(default_factory=list)
    lineage_note: str


class InventoryReservationSummary(BaseModel):
    reservation_id: int
    request_id: int
    request_status: str
    urgency: str
    units_reserved: int
    reservation_status: str
    reserved_at: datetime
    updated_at: datetime


class InventoryJourneyResponse(BaseModel):
    inventory_id: int
    hospital: TraceabilityHospitalSummary
    blood_group: str
    component: str
    units_total: int
    units_reserved: int
    units_expired: int
    available_units: int
    expires_at: datetime
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    has_donation_lineage: bool
    donation_lineage_note: str
    donation_contributions: List[DonationContributionSummary] = Field(
        default_factory=list
    )
    audit_events: List[InventoryAuditEventSummary] = Field(default_factory=list)
    reservations: List[InventoryReservationSummary] = Field(default_factory=list)
