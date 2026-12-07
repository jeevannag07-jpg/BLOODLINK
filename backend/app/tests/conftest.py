"""Pytest fixtures providing an isolated SQLite database per test."""

from pathlib import Path
from typing import Callable, Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.constants import HospitalVerificationStatus, UserRole
from app.core.rate_limit import login_rate_limiter
from app.core.security import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models.hospital import Hospital
from app.models.user import User


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_bloodlink.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    login_rate_limiter.reset_all()

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    login_rate_limiter.reset_all()


@pytest.fixture()
def user_factory(db_session: Session) -> Callable[..., User]:
    def _create_user(
        *,
        email: str,
        role: UserRole = UserRole.PATIENT,
        full_name: str = "Test User",
        phone: str = "9876543210",
        password: str = "StrongPass123!",
        is_active: bool = True,
        is_verified: bool = False,
        hospital_id: int | None = None,
    ) -> User:
        user = User(
            full_name=full_name,
            email=email.lower(),
            phone=phone,
            password_hash=hash_password(password),
            role=role.value,
            is_active=is_active,
            is_verified=is_verified,
            hospital_id=hospital_id,
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        return user

    return _create_user


@pytest.fixture()
def auth_headers_factory() -> Callable[[User], dict[str, str]]:
    def _headers(user: User) -> dict[str, str]:
        claims = {"sub": str(user.id), "role": user.role}
        if user.hospital_id is not None:
            claims["hospital_id"] = user.hospital_id
        token = create_access_token(claims)
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.fixture()
def hospital_factory(db_session: Session) -> Callable[..., Hospital]:
    counter = {"idx": 0}

    def _create_hospital(
        *,
        name: str | None = None,
        city: str = "Bengaluru",
        state: str = "Karnataka",
        pincode: str = "560001",
        verified: bool = True,
        active: bool = True,
    ) -> Hospital:
        counter["idx"] += 1
        i = counter["idx"]
        hospital = Hospital(
            name=name or f"City Hospital {i}",
            registration_number=f"REG-TEST-{i:04d}",
            address=f"{i} Main Road",
            city=city,
            state=state,
            pincode=pincode,
            phone="9800000001",
            email=f"hospital{i}@example.org",
            verification_status=(
                HospitalVerificationStatus.VERIFIED.value
                if verified
                else HospitalVerificationStatus.PENDING.value
            ),
            is_verified=verified,
            is_active=active,
        )
        db_session.add(hospital)
        db_session.commit()
        db_session.refresh(hospital)
        return hospital

    return _create_hospital
