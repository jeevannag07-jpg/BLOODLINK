"""Notification persistence and delivery interface service."""

from datetime import datetime, timezone
import logging
from typing import Optional, Protocol

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import NotificationEventType, UserRole
from app.models.notification import Notification
from app.models.user import User
from app.schemas.notification import NotificationListResponse, NotificationResponse


logger = logging.getLogger(__name__)


class NotificationDeliveryChannel(Protocol):
    """Interface for future external delivery adapters (email/SMS)."""

    def send(self, *, recipient_id: int, title: str, message: str) -> bool: ...


class UnconfiguredDeliveryChannel:
    """Safe placeholder that never claims external delivery when unconfigured."""

    def __init__(self, channel_name: str, enabled: bool) -> None:
        self.channel_name = channel_name
        self.enabled = enabled

    def send(self, *, recipient_id: int, title: str, message: str) -> bool:
        if not self.enabled:
            logger.debug(
                "%s notification skipped (channel not configured) for user_id=%s",
                self.channel_name,
                recipient_id,
            )
            return False
        logger.info(
            "%s notification dispatch requested for user_id=%s (no provider configured)",
            self.channel_name,
            recipient_id,
        )
        return False


email_channel = UnconfiguredDeliveryChannel(
    "email", settings.ENABLE_EMAIL_NOTIFICATIONS
)
sms_channel = UnconfiguredDeliveryChannel(
    "sms", settings.ENABLE_SMS_NOTIFICATIONS
)


def create_notification(
    db: Session,
    *,
    user_id: int,
    event_type: NotificationEventType,
    title: str,
    message: str,
    reference_type: Optional[str] = None,
    reference_id: Optional[int] = None,
) -> Notification:
    """Create an in-app notification linked to the business transaction."""
    notification = Notification(
        user_id=user_id,
        event_type=event_type.value,
        title=title[:160],
        message=message[:500],
        reference_type=reference_type,
        reference_id=reference_id,
        is_read=False,
    )
    db.add(notification)
    return notification


def notify_hospital_staff(
    db: Session,
    *,
    hospital_id: int,
    event_type: NotificationEventType,
    title: str,
    message: str,
    reference_type: Optional[str] = None,
    reference_id: Optional[int] = None,
) -> list[Notification]:
    """Notify all active staff members belonging to a specific hospital."""
    staff_users = (
        db.query(User)
        .filter(
            User.hospital_id == hospital_id,
            User.role == UserRole.HOSPITAL_STAFF.value,
            User.is_active.is_(True),
        )
        .all()
    )
    created = []
    for staff in staff_users:
        created.append(
            create_notification(
                db,
                user_id=staff.id,
                event_type=event_type,
                title=title,
                message=message,
                reference_type=reference_type,
                reference_id=reference_id,
            )
        )
    return created


def list_my_notifications(
    db: Session,
    *,
    user_id: int,
    unread_only: bool = False,
    skip: int = 0,
    limit: int = 50,
) -> NotificationListResponse:
    """Return paginated notifications belonging to the authenticated user."""
    base_query = db.query(Notification).filter(Notification.user_id == user_id)
    unread_count = (
        base_query.filter(Notification.is_read.is_(False)).count()
    )

    filtered_query = base_query
    if unread_only:
        filtered_query = filtered_query.filter(Notification.is_read.is_(False))

    total = filtered_query.count()
    rows = (
        filtered_query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return NotificationListResponse(
        items=[NotificationResponse.model_validate(row) for row in rows],
        total=total,
        unread_count=unread_count,
        skip=skip,
        limit=limit,
    )


def mark_notification_read(
    db: Session,
    *,
    notification_id: int,
    user_id: int,
) -> Notification:
    """Mark a notification as read after verifying ownership."""
    notification = (
        db.query(Notification).filter(Notification.id == notification_id).first()
    )
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    if notification.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this notification",
        )

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notification)

    return notification
