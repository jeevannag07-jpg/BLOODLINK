# BLOODLINK Admin Setup & Hospital Onboarding Guide

## 1. Secure First Administrator Bootstrap

Public registration (`/auth/register`) only creates `PATIENT` or `DONOR` accounts and cannot create `ADMIN` or `HOSPITAL_STAFF` accounts.

To create the first production `ADMIN` safely without putting credentials in Git, logs, or chat:

1. Open a private terminal on your local machine in `backend/`:
   ```powershell
   cd backend
   .\venv\Scripts\Activate.ps1
   pip install psycopg[binary]==3.3.9
   ```
2. Temporarily set `DATABASE_URL` in your current terminal session to your Neon `production` connection string (do **not** save it in `.env` or commit it):
   ```powershell
   $env:DATABASE_URL="postgresql://<your-neon-pooled-or-direct-uri>"
   $env:ENVIRONMENT="production"
   $env:SECRET_KEY="<temporary-32+-char-string>"
   ```
3. Run the CLI script without `--password` so `getpass` prompts securely without saving the password in shell history:
   ```powershell
   python -m app.scripts.create_admin --email <admin-email> --full-name "<Full Name>" --phone "<Phone>"
   ```
4. Clear `$env:DATABASE_URL` / close the terminal immediately afterward.

The script hashes the password with **Argon2**, assigns `role="ADMIN"`, marks the account `is_active=True` and `is_verified=True`, and records an `ADMIN_CREATED_CLI` entry in `audit_logs`.

## 2. Hospital Onboarding Workflow

1. **Hospital Registration**: A hospital submits an onboarding application via `POST /hospitals/register`. New hospitals start with `verification_status="PENDING"` and do not appear in public search or Blood Radar.
2. **Admin Verification**: Sign in as `ADMIN` and approve the hospital via `PATCH /hospitals/{hospital_id}/verification` (`verification_status="VERIFIED"`).
3. **Staff Invitation**: The `ADMIN` (or an existing verified staff member of that hospital) creates a time-limited staff invitation token via `POST /hospitals/{hospital_id}/staff/invitations` (expires after `STAFF_INVITE_EXPIRE_HOURS`, default 72 hours).
4. **Staff Activation**: The invited staff member registers using the invitation token, binding their account to `hospital_id` with `role="HOSPITAL_STAFF"`.

## 3. Credential Security & Recovery

- Never share `DATABASE_URL`, `SECRET_KEY`, admin passwords, or staff invite tokens in chat, screenshots, or Git.
- Never run `seed_karnataka_demo.py` against the production database.
- If an admin password is lost, use the password-recovery flow or create/reactivate an admin account directly via `create_admin.py` against the production database.
