# BLOODLINK Backend

BLOODLINK is a verified blood availability, donor connection, and hospital inventory management API built with FastAPI, SQLAlchemy, Pydantic v2, Alembic, JWT authentication, and Argon2 password hashing.

## Architecture Overview

```
app/
  core/         # Settings, constants/enums, JWT/Argon2 security, RBAC dependencies, rate limiter
  models/       # SQLAlchemy models (User, Hospital, DonorProfile, BloodInventory, BloodRequest, Notification, AuditLog)
  schemas/      # Pydantic v2 request/response contracts
  services/     # Transactional business logic, atomic FEFO stock reservation, audit logging
  routers/      # FastAPI routers grouped by OpenAPI tags
  scripts/      # CLI utilities (admin bootstrap)
  tests/        # Isolated pytest suite using FastAPI TestClient
alembic/        # Schema migrations
```

### Core Clinical & Safety Invariants

- **Donor availability != Hospital inventory**: Marking a donor profile available never modifies `blood_inventory`.
- **No automatic clinical decisions**: Compatibility, suitability, and donor medical eligibility must be confirmed by verified hospital personnel.
- **Explicit hospital reservation**: Submitting a blood request creates a `PENDING` record only; inventory is reserved atomically only when verified hospital staff transition the request to `CONFIRMED`.
- **No silent history deletion**: `DELETE /inventory/{inventory_id}` soft-archives the record and preserves `inventory_audit_logs`.

## Local Setup & Startup

From `BLOODLINK/backend`:

```powershell
# 1. Activate virtual environment
.\venv\Scripts\Activate.ps1

# 2. Configure environment (copy .env.example if .env does not exist)
Copy-Item .env.example .env

# 3. Apply database migrations
alembic upgrade head

# 4. (Optional) Bootstrap the first ADMIN user via CLI
python -m app.scripts.create_admin --email admin@bloodlink.org --full-name "System Admin" --phone "9999999999"

# 5. Start the API server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Interactive OpenAPI docs:
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## Running Automated Tests

Tests run against an isolated temporary SQLite file per test and never touch `bloodlink.db`:

```powershell
.\venv\Scripts\python.exe -m pytest app/tests -v
```

## Deployment on Render

> [!WARNING]
> **SQLite Ephemeral Filesystem Notice**: Local development uses SQLite (`bloodlink.db`). Render's default web service filesystem is ephemeral — local SQLite files are wiped on restarts and redeployments. Before storing real operational records in production, configure a **managed PostgreSQL database** (`DATABASE_URL=postgresql+psycopg://...` with `psycopg[binary]` enabled in `requirements.txt`) or mount a **Render Persistent Disk**.

1. Connect the repository to Render (or use `render.yaml`, setting `rootDir: BLOODLINK/backend`).
2. Set environment variables in Render Dashboard:
   - `SECRET_KEY`: cryptographically random string (>= 32 chars)
   - `DATABASE_URL`: Render Managed PostgreSQL connection URL
   - `CORS_ORIGINS`: comma-separated production Next.js origins (e.g. `https://bloodlink.vercel.app`)
   - `ENVIRONMENT`: `production`
3. Build command:
   ```bash
   pip install -r requirements.txt
   ```
4. Start command:
   ```bash
   alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
   ```
5. Health check path: `/health`

## Documentation

See [API_REFERENCE.md](./API_REFERENCE.md) for full endpoint contracts, error responses, and Next.js integration examples.
