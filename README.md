# BLOODLINK

BLOODLINK is a blood availability discovery, hospital inventory coordination, shortage intelligence, and batch-level blood journey traceability platform.

## Production URLs

- **Frontend (Vercel Hobby Free)**: https://bloodlink-alpha-sepia.vercel.app
- **Backend API (Render Free Web Service)**: https://bloodlink-api-0g16.onrender.com
- **Backend Health Check**: https://bloodlink-api-0g16.onrender.com/health
- **Database**: Neon PostgreSQL 16 (Free Tier)

## Core Features

1. **Authentication & RBAC**: JWT bearer authentication with Argon2 password hashing (`PATIENT`, `DONOR`, `HOSPITAL_STAFF`, `ADMIN`), login rate limiting, and hospital-scoped staff isolation.
2. **Public Blood Discovery & Search**: Search verified hospitals' non-expired blood inventory by blood group, component, city, and minimum units, with deterministic availability confidence scoring.
3. **Intelligent Blood Radar**: Interactive MapLibre 2D geographic view of verified hospital blood availability and distance comparison.
4. **Patient Blood Requests & Tracking**: Request creation, status lifecycle (`PENDING`, `CONFIRMED`, `RESERVED`, `FULFILLED`, `CANCELLED`), and FEFO batch reservation.
5. **Donor Portal & Operations**: Voluntary donor registration, availability status, and staff-verified donation recording.
6. **Hospital Inventory & Expiry Management**: Batch-level blood inventory tracking, expiry enforcement, and immutable inventory audit logs.
7. **Shortage Intelligence**: Deterministic rule-based shortage-risk assessments (`HIGH`, `MODERATE`, `LOW`, `INSUFFICIENT_DATA`) using historical daily snapshots and 72-hour expiry windows.
8. **Blood Journey Traceability**: Batch-level lineage (`inventory_batch_donations`) connecting donations → verification → inventory allocation → reservation → fulfilment, with role-based privacy redaction for patients.
9. **Hospital Onboarding & Admin Controls**: Unverified hospital registration (`PENDING`), admin verification (`PATCH /hospitals/{id}/verification`), and tokenized hospital staff invitations.

## Technology Stack

- **Frontend**: Next.js 16 (App Router, React 19, TypeScript), Tailwind CSS v4, MapLibre GL
- **Backend**: FastAPI, SQLAlchemy 2.1, Alembic, Pydantic Settings, PyJWT, Argon2 (`pwdlib`), `psycopg` v3
- **Database**: SQLite (local development) / PostgreSQL 16 (production on Neon)

## Architecture

- `frontend/` — Next.js 16 application consuming `NEXT_PUBLIC_API_URL`
- `backend/` — FastAPI REST API, SQLAlchemy models, Alembic migrations (`0001`–`0005`), and pytest suite
- `render.yaml` — Render Free Web Service Blueprint (`bloodlink-api`)

## Local Development Setup

### Backend
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit backend/.env and set a strong SECRET_KEY (min 32 chars)
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend
```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

## Known Limitations

- **Prototype / Non-Commercial Hosting**: Hosted strictly on free tiers (Vercel Hobby, Render Free, Neon Free). Render Free sleeps after 15 minutes of inactivity (~50–60s cold start), and Neon Free suspends compute after 5 minutes of inactivity.
- **No Real Hospital Partnerships**: Any demo data used locally is simulated. Production Neon starts empty until real hospitals are onboarded and verified by an administrator.
- **No Automated Cron on Free Tier**: Daily inventory snapshot collection (`app.scripts.collect_daily_snapshots`) is an on-demand CLI script and is not scheduled automatically on Render Free.
- **Deterministic Logic Only**: Availability confidence and shortage intelligence use deterministic rules and historical snapshots — no ML, deep learning, or NLP models are used.
