"""Authentication, login, and staff invitation acceptance routes."""

from fastapi import APIRouter, Depends, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.auth import (
    StaffAcceptInvitationRequest,
    TokenResponse,
    UserLogin,
    UserResponse,
    UserRegister,
)
from app.services import auth_service


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new patient or donor account",
)
def register_user(
    user_data: UserRegister,
    db: Session = Depends(get_db),
):
    return auth_service.register_public_user(db, user_data)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate with JSON email and password",
)
def login_user(
    credentials: UserLogin,
    request: Request,
    db: Session = Depends(get_db),
):
    return auth_service.authenticate_user(
        db,
        email=str(credentials.email),
        password=credentials.password,
        client_ip=_client_ip(request),
    )


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="OAuth2 password flow login for Swagger / API clients",
)
def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    return auth_service.authenticate_user(
        db,
        email=form_data.username,
        password=form_data.password,
        client_ip=_client_ip(request),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the currently authenticated user profile",
)
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    return current_user


@router.post(
    "/staff/accept-invitation",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Complete hospital staff onboarding with an invitation token",
)
def accept_staff_invitation(
    payload: StaffAcceptInvitationRequest,
    db: Session = Depends(get_db),
):
    return auth_service.accept_staff_invitation(db, payload)
