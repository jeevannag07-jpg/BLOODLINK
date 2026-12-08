"""CLI utility to securely rotate an existing ADMIN user's password.

Usage:
    python -m app.scripts.change_admin_password --email admin@example.org
"""

import argparse
import getpass

from sqlalchemy.orm import Session

from app.core.constants import UserRole
from app.core.security import hash_password, verify_password
from app.database import SessionLocal
from app.models.user import User
from app.services.audit_service import record_audit_log


def change_admin_password(
    db: Session,
    *,
    email: str,
    current_password: str,
    new_password: str,
) -> User:
    """Verify current credentials for an existing ADMIN and store an Argon2 hash."""
    normalized_email = email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if user is None:
        raise ValueError(f"User with email {normalized_email} not found.")
    if user.role != UserRole.ADMIN.value:
        raise ValueError("Password rotation via this utility is restricted to ADMIN accounts.")
    if not user.is_active:
        raise ValueError("Cannot rotate password for an inactive ADMIN account.")
    if not verify_password(current_password, user.password_hash):
        raise ValueError("Current password is incorrect.")
    if len(new_password) < 8:
        raise ValueError("New password must be at least 8 characters long.")
    if new_password == current_password:
        raise ValueError("New password must differ from the current password.")

    user.password_hash = hash_password(new_password)
    record_audit_log(
        db,
        actor=user,
        action="ADMIN_PASSWORD_CHANGED_CLI",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return user


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Securely change an existing BLOODLINK ADMIN password"
    )
    parser.add_argument("--email", required=True, help="Existing ADMIN email address")
    args = parser.parse_args()

    current_password = getpass.getpass("Current ADMIN password: ")
    new_password = getpass.getpass("New ADMIN password (min 8 chars): ")
    confirm_password = getpass.getpass("Confirm new ADMIN password: ")
    if new_password != confirm_password:
        raise SystemExit("New password and confirmation do not match.")

    with SessionLocal() as db:
        try:
            admin = change_admin_password(
                db,
                email=args.email,
                current_password=current_password,
                new_password=new_password,
            )
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc

    print(f"Updated password for ADMIN user id={admin.id} email={admin.email}")


if __name__ == "__main__":
    main()
