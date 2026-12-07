"""CLI utility to create or promote an ADMIN user safely without hardcoded secrets.

Usage:
    python -m app.scripts.create_admin --email admin@example.org --full-name "System Admin" --phone "9999999999"
"""

import argparse
import getpass

from app.core.constants import UserRole
from app.core.security import hash_password
from app.database import SessionLocal
from app.models.user import User
from app.services.audit_service import record_audit_log


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a BLOODLINK administrator")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument("--full-name", required=True, help="Admin full name")
    parser.add_argument("--phone", required=True, help="Admin phone number")
    parser.add_argument(
        "--password",
        required=False,
        help="Admin password (if omitted, prompted securely)",
    )
    args = parser.parse_args()

    password = args.password or getpass.getpass("Admin password (min 8 chars): ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters long.")

    email = args.email.strip().lower()
    with SessionLocal() as db:
        existing = db.query(User).filter(User.email == email).first()
        if existing is not None:
            raise SystemExit(f"User with email {email} already exists.")

        admin = User(
            full_name=args.full_name.strip(),
            email=email,
            phone=args.phone.strip(),
            password_hash=hash_password(password),
            role=UserRole.ADMIN.value,
            is_active=True,
            is_verified=True,
        )
        db.add(admin)
        db.flush()
        record_audit_log(
            db,
            actor=admin,
            action="ADMIN_CREATED_CLI",
            entity_type="user",
            entity_id=admin.id,
        )
        db.commit()
        print(f"Created ADMIN user id={admin.id} email={admin.email}")


if __name__ == "__main__":
    main()
