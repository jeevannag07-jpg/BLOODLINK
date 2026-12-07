"""SQLAlchemy model registry for Alembic and application imports."""

from app.models.audit_log import AuditLog
from app.models.blood_request import (
    BloodRequest,
    BloodRequestReservation,
    BloodRequestStatusHistory,
)
from app.models.donor import DonationRecord, DonorProfile
from app.models.hospital import Hospital, HospitalStaffInvitation
from app.models.inventory import (
    BloodInventory,
    InventoryAuditLog,
    InventoryBatchDonation,
    InventoryDailySnapshot,
)
from app.models.notification import Notification
from app.models.user import User

__all__ = [
    "AuditLog",
    "BloodInventory",
    "BloodRequest",
    "BloodRequestReservation",
    "BloodRequestStatusHistory",
    "DonationRecord",
    "DonorProfile",
    "Hospital",
    "HospitalStaffInvitation",
    "InventoryAuditLog",
    "InventoryBatchDonation",
    "InventoryDailySnapshot",
    "Notification",
    "User",
]
