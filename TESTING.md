# BLOODLINK Testing & Verification Guide

## 1. Local Backend Test Suite

Run the full pytest suite (uses isolated per-test SQLite databases; never modifies `backend/bloodlink.db`):

```powershell
cd backend
.\venv\Scripts\pytest.exe -q
```

Latest verified result: **51 passed** (covers auth, RBAC, donor workflows, hospital verification & isolation, inventory management, expiry & daily snapshots, requests & FEFO concurrency, search & confidence ranking, Blood Radar, shortage intelligence, donation-to-inventory lineage, traceability privacy, Alembic migrations, and health checks).

## 2. Local Frontend Checks

```powershell
cd frontend
npx tsc --noEmit
npm run lint
npm run build
```

Latest verified results:
- `npx tsc --noEmit`: passed (0 errors)
- `npm run lint`: passed (0 errors)
- `npm run build`: passed (Next.js 16.4.6, 20/20 pages built)

## 3. Production Verification

- `GET https://bloodlink-api-0g16.onrender.com/health` → HTTP `200`, `{"status":"healthy","service":"BLOODLINK backend","database":"connected"}`
- `CORS` verified from `https://bloodlink-alpha-sepia.vercel.app` (`access-control-allow-origin` matches exact Vercel origin).
- Protected API endpoints (`/admin/audit-logs`, `/shortage/risk`, `/requests/my`, `/donors/me`, `/inventory/`, `/traceability/requests/1`, `/traceability/inventory/1`) return HTTP `401` when unauthenticated.
- All 14 frontend routes return HTTP `200` with 0 console errors, 0 page errors, and 0 `localhost` requests.

## 4. Known Testing Limitations

- **Empty production database**: Production Neon contains no seeded demo hospitals, inventory, or users, so `/search` and `/radar` return 0 results until an administrator and verified hospitals are onboarded.
- **Post-login production mutations**: Full authenticated end-to-end mutations (request creation, reservation, fulfilment, shortage intelligence, traceability) are verified in the local 51-test pytest suite rather than creating test records in the clean production database.
