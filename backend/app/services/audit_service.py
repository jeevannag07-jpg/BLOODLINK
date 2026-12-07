"""Audit logging service for sensitive operations."""

import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.user import User


def record_audit_log(
    db: Session,
    *,
    actor: Optional[User],
    action: str,
    entity_type: str,
    entity_id: Optional[int] = None,
    hospital_id: Optional[int] = None,
    details: Optional[dict[str, Any] | str] = None,
) -> AuditLog:
    """Append an audit log entry inside the current database transaction."""
    serialized: Optional[str]
    if details is None:
        serialized = None
    elif isinstance(details, str):
        serialized = details
    else:
        serialized = json.dumps(details, default=str)

    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_role=actor.role if actor else None,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        hospital_id=hospital_id,
        details=serialized,
    )
    db.add(entry)
    return entry
