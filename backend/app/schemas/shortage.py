"""Deterministic Shortage Risk Intelligence Pydantic schemas."""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field


SHORTAGE_DISCLAIMER = (
    "Shortage risk is computed deterministically from current verified hospital "
    "inventory, near-term expiry schedules, open blood requests, and historical "
    "daily snapshots where available. It is not an ML probability forecast."
)


class ShortageHistoryPoint(BaseModel):
    snapshot_date: date
    available_units: int
    reserved_units: int
    expiring_72h_units: int
    fulfilled_units_day: int
    expired_units_day: int


class ShortageRiskItem(BaseModel):
    hospital_id: int
    hospital_name: str
    city: str
    state: str
    pincode: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_demo: bool
    data_label: str

    blood_group: str
    component: str

    available_units: int
    reserved_units: int
    outstanding_demand_units: int
    urgent_demand_units: int
    open_request_count: int

    expiring_24h_units: int
    expiring_72h_units: int
    expiring_7d_units: int

    avg_daily_burn_7d: Optional[float] = None
    avg_daily_burn_30d: Optional[float] = None
    days_of_supply: Optional[float] = None
    observed_history_days: int = 0
    last_snapshot_date: Optional[date] = None
    history_points: List[ShortageHistoryPoint] = Field(default_factory=list)

    risk_level: str
    shortage_type: str
    historical_confidence: str
    reasons: List[str] = Field(default_factory=list)
    evaluated_at: datetime


class ShortageRiskResponse(BaseModel):
    items: List[ShortageRiskItem]
    total: int
    operational_count: int
    demo_count: int
    evaluated_at: datetime
    disclaimer: str = SHORTAGE_DISCLAIMER
