"""Administrative audit log and user account management routes."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.admin import AuditLogResponse, UserStatusUpdate
from app.schemas.auth import UserResponse
from app.schemas.common import PaginatedResponse
from app.services.audit_service import record_audit_log


router = APIRouter(
    prefix="/admin",
    tags=["Administration"],
)


@router.get(
    "/audit-logs",
    response_model=PaginatedResponse[AuditLogResponse],
    summary="Query system audit logs (ADMIN only)",
)
def list_audit_logs(
    entity_type: Optional[str] = Query(default=None, max_length=50),
    action: Optional[str] = Query(default=None, max_length=60),
    hospital_id: Optional[int] = Query(default=None, gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog)
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    if action:
        query = query.filter(AuditLog.action == action)
    if hospital_id is not None:
        query = query.filter(AuditLog.hospital_id == hospital_id)

    total = query.count()
    items = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return PaginatedResponse(
        items=[AuditLogResponse.model_validate(x) for x in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.patch(
    "/users/{user_id}/status",
    response_model=UserResponse,
    summary="Activate or deactivate a user account (ADMIN only)",
)
def update_user_status(
    user_id: int,
    data: UserStatusUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    if target.id == admin_user.id and not data.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account",
        )
    target.is_active = data.is_active
    record_audit_log(
        db,
        actor=admin_user,
        action="USER_STATUS_UPDATED",
        entity_type="user",
        entity_id=target.id,
        details={"is_active": data.is_active},
    )
    db.commit()
    db.refresh(target)
    return target
