"""Donor profile and donation history Pydantic schemas."""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.constants import BloodComponent, BloodGroup, DonationStatus


ELIGIBILITY_DISCLAIMER = (
    "Donor availability indicates willingness to be contacted only and is not "
    "proof of medical eligibility or transfusion suitability."
)


class DonorProfileCreate(BaseModel):
    blood_group: BloodGroup
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    pincode: str = Field(min_length=4, max_length=10)
    address: Optional[str] = Field(default=None, max_length=300)
    is_available: bool = False
    last_donation_date: Optional[date] = None

    @field_validator("city", "state", "pincode")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("address")
    @classmethod
    def strip_optional(cls, value: Optional[str]) -> Optional[str]:
        return value.strip() if value is not None else None

    @field_validator("last_donation_date")
    @classmethod
    def validate_last_donation_date(cls, value: Optional[date]) -> Optional[date]:
        if value is not None and value > date.today():
            raise ValueError("Last donation date cannot be in the future")
        return value


class DonorProfileUpdate(BaseModel):
    blood_group: Optional[BloodGroup] = None
    city: Optional[str] = Field(default=None, min_length=2, max_length=100)
    state: Optional[str] = Field(default=None, min_length=2, max_length=100)
    pincode: Optional[str] = Field(default=None, min_length=4, max_length=10)
    address: Optional[str] = Field(default=None, max_length=300)
    last_donation_date: Optional[date] = None

    @field_validator("city", "state", "pincode", "address")
    @classmethod
    def strip_optional(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("last_donation_date")
    @classmethod
    def validate_last_donation_date(cls, value: Optional[date]) -> Optional[date]:
        if value is not None and value > date.today():
            raise ValueError("Last donation date cannot be in the future")
        return value


class DonorAvailabilityUpdate(BaseModel):
    is_available: bool


class DonorEligibilityUpdate(BaseModel):
    medically_eligible: bool
    notes: Optional[str] = Field(default=None, max_length=300)


class DonorResponse(BaseModel):
    """Full donor profile returned only to the donor owner or admins."""

    id: int
    user_id: int
    blood_group: str
    city: str
    state: str
    pincode: str
    address: Optional[str] = None
    is_available: bool
    last_donation_date: Optional[date] = None
    medically_eligible: bool
    eligibility_verified_by: Optional[int] = None
    eligibility_verified_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    eligibility_notice: str = ELIGIBILITY_DISCLAIMER

    model_config = ConfigDict(from_attributes=True)


class DonorPublicResponse(BaseModel):
    """Privacy-preserving donor summary excluding all private contact details."""

    id: int
    blood_group: str
    city: str
    state: str
    is_available: bool
    medically_eligible: bool
    eligibility_notice: str = ELIGIBILITY_DISCLAIMER

    model_config = ConfigDict(from_attributes=True)


class DonorStaffResponse(DonorPublicResponse):
    """Staff-facing donor view with contact info only when donor opted in."""

    full_name: Optional[str] = None
    phone: Optional[str] = None
    last_donation_date: Optional[date] = None


class DonationCreate(BaseModel):
    donor_id: int = Field(gt=0)
    donation_date: datetime
    blood_group: BloodGroup
    component: BloodComponent = BloodComponent.WHOLE_BLOOD
    units_donated: int = Field(default=1, gt=0, le=10)
    notes: Optional[str] = Field(default=None, max_length=500)


class DonationVerify(BaseModel):
    status: DonationStatus
    notes: Optional[str] = Field(default=None, max_length=500)


class DonationResponse(BaseModel):
    id: int
    donor_id: int
    hospital_id: int
    donation_date: datetime
    blood_group: str
    component: str
    units_donated: int
    status: str
    verified_by: Optional[int] = None
    verified_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DonorOutreachRequest(BaseModel):
    blood_group: Optional[BloodGroup] = None
    message: str = Field(
        default="A verified hospital has an urgent need for blood donation.",
        min_length=5,
        max_length=400,
    )
