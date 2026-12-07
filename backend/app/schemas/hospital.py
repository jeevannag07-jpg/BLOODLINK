"""Hospital registration, verification, and staff onboarding schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class HospitalRegister(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    registration_number: str = Field(min_length=3, max_length=100)
    address: str = Field(min_length=5, max_length=300)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    pincode: str = Field(min_length=4, max_length=10)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    is_demo: bool = False
    phone: str = Field(min_length=10, max_length=20)
    email: EmailStr

    @field_validator("name", "registration_number", "address", "city", "state", "pincode", "phone")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class HospitalVerificationUpdate(BaseModel):
    verification_status: Literal["VERIFIED", "REJECTED"]
    is_active: Optional[bool] = None
    rejection_reason: Optional[str] = Field(default=None, max_length=500)


class HospitalResponse(BaseModel):
    id: int
    name: str
    registration_number: str
    address: str
    city: str
    state: str
    pincode: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_demo: bool = False
    phone: str
    email: EmailStr
    verification_status: str
    is_verified: bool
    is_active: bool
    verified_by: Optional[int] = None
    verified_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HospitalPublicResponse(BaseModel):
    id: int
    name: str
    address: str
    city: str
    state: str
    pincode: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_demo: bool = False
    phone: str
    email: EmailStr
    is_verified: bool
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class HospitalStaffInviteCreate(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class HospitalStaffInviteResponse(BaseModel):
    id: int
    hospital_id: int
    email: EmailStr
    expires_at: datetime
    invitation_token: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HospitalStaffMemberResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    phone: str
    role: str
    hospital_id: int
    is_active: bool
    is_verified: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
