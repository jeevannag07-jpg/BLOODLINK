"""Domain constants, enums, and state-transition rules for BLOODLINK."""

from enum import Enum


class UserRole(str, Enum):
    PATIENT = "PATIENT"
    DONOR = "DONOR"
    HOSPITAL_STAFF = "HOSPITAL_STAFF"
    ADMIN = "ADMIN"


class BloodGroup(str, Enum):
    A_POS = "A+"
    A_NEG = "A-"
    B_POS = "B+"
    B_NEG = "B-"
    AB_POS = "AB+"
    AB_NEG = "AB-"
    O_POS = "O+"
    O_NEG = "O-"


class BloodComponent(str, Enum):
    WHOLE_BLOOD = "WHOLE_BLOOD"
    PRBC = "PRBC"
    PLATELETS = "PLATELETS"
    FFP = "FFP"


class UrgencyLevel(str, Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class RequestStatus(str, Enum):
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    CONFIRMED = "CONFIRMED"
    FULFILLED = "FULFILLED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


ALLOWED_REQUEST_TRANSITIONS: dict[RequestStatus, set[RequestStatus]] = {
    RequestStatus.PENDING: {
        RequestStatus.UNDER_REVIEW,
        RequestStatus.CONFIRMED,
        RequestStatus.REJECTED,
        RequestStatus.CANCELLED,
    },
    RequestStatus.UNDER_REVIEW: {
        RequestStatus.CONFIRMED,
        RequestStatus.REJECTED,
        RequestStatus.CANCELLED,
    },
    RequestStatus.CONFIRMED: {
        RequestStatus.FULFILLED,
        RequestStatus.REJECTED,
        RequestStatus.CANCELLED,
    },
    RequestStatus.FULFILLED: set(),
    RequestStatus.REJECTED: set(),
    RequestStatus.CANCELLED: set(),
}


class HospitalVerificationStatus(str, Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class DonationStatus(str, Enum):
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class ReservationStatus(str, Enum):
    ACTIVE = "ACTIVE"
    FULFILLED = "FULFILLED"
    RELEASED = "RELEASED"


class NotificationEventType(str, Enum):
    NEW_BLOOD_REQUEST = "NEW_BLOOD_REQUEST"
    REQUEST_UNDER_REVIEW = "REQUEST_UNDER_REVIEW"
    REQUEST_CONFIRMED = "REQUEST_CONFIRMED"
    REQUEST_REJECTED = "REQUEST_REJECTED"
    REQUEST_CANCELLED = "REQUEST_CANCELLED"
    REQUEST_FULFILLED = "REQUEST_FULFILLED"
    DONOR_OUTREACH = "DONOR_OUTREACH"
    DONATION_VERIFICATION = "DONATION_VERIFICATION"


class ConfidenceLevel(str, Enum):
    HIGH_CONFIDENCE = "HIGH CONFIDENCE"
    MODERATE_CONFIDENCE = "MODERATE CONFIDENCE"
    LOW_CONFIDENCE = "LOW CONFIDENCE"
    UNVERIFIED = "UNVERIFIED"


class ShortageRiskLevel(str, Enum):
    HIGH = "HIGH"
    MODERATE = "MODERATE"
    LOW = "LOW"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class HistoricalConfidence(str, Enum):
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    LOW_HISTORY = "LOW_HISTORY"
    MODERATE_HISTORY = "MODERATE_HISTORY"
    HIGH_HISTORY = "HIGH_HISTORY"
