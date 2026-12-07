# BLOODLINK API Reference & Next.js Integration Guide

## 1. Base URL & Headers

- **Local Development**: `http://127.0.0.1:8000`
- **Production (Render)**: `https://<your-render-service>.onrender.com`
- **Interactive Docs**: `/docs` (Swagger UI), `/redoc` (ReDoc), `/openapi.json` (OpenAPI 3.1 schema)

### Bearer Token Usage
Protected endpoints require the HTTP `Authorization` header:
```http
Authorization: Bearer <access_token>
Content-Type: application/json
```
- Tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default `30`).
- Deactivated users (`is_active = false`) are immediately rejected with `401 Unauthorized` even if their JWT has not yet expired.

---

## 2. Error Handling

All JSON errors follow FastAPI's consistent structure:

```json
{
  "detail": "Human-readable error explanation"
}
```

For `422 Unprocessable Entity` (Pydantic validation errors):
```json
{
  "detail": [
    {
      "loc": ["body", "units_requested"],
      "msg": "Input should be greater than 0",
      "type": "greater_than"
    }
  ]
}
```

Status codes:
- `400 Bad Request`: Domain rule violation (e.g. past `required_by`, expired inventory batch on create, invalid/expired invite token).
- `401 Unauthorized`: Invalid credentials, missing/malformed/expired JWT, or deactivated account.
- `403 Forbidden`: Role mismatch, unverified/inactive hospital, inactive user login, or cross-hospital/cross-user access attempt.
- `404 Not Found`: Missing resource or unverified hospital hidden from public view.
- `409 Conflict`: Duplicate email/registration number, invalid state transition, double reservation, insufficient non-expired stock, or reserved stock conflict.
- `422 Unprocessable Entity`: Schema validation error.
- `429 Too Many Requests`: Login rate limit exceeded.

---

## 3. Core Integration Workflows

### A. Authentication Process
1. **Register** (`POST /auth/register`) with `role` set to `"PATIENT"` or `"DONOR"`. (`HOSPITAL_STAFF` and `ADMIN` cannot self-register publicly.)
2. **Login** (`POST /auth/login` for JSON clients like Next.js, or `POST /auth/token` for OAuth2 form clients).
3. Store `access_token` securely and pass it in `Authorization: Bearer <token>`.
4. Fetch current profile via `GET /auth/me` on app initialization.

**Example Login Request (`POST /auth/login`)**:
```json
{
  "email": "patient.test@example.com",
  "password": "StrongPassword123!"
}
```
**Example Login Response (`200 OK`)**:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "full_name": "Test Patient",
    "email": "patient.test@example.com",
    "phone": "9876543210",
    "role": "PATIENT",
    "hospital_id": null,
    "is_active": true,
    "is_verified": false,
    "created_at": "2026-12-02T16:52:53Z"
  }
}
```

### B. Patient Workflow
1. **Search verified hospital stock** (no auth required): `GET /search/blood?blood_group=O%2B&city=Bengaluru&min_units=1`
   - Returns only verified, active hospitals with non-expired, unreserved units (`available_units > 0`).
   - `distance_km` is `null` (coordinates are not fabricated).
2. **Submit blood request** (`POST /requests/`, role `PATIENT`):
   - Saved as `PENDING`. Does **not** reserve stock automatically.
3. **Track requests** (`GET /requests/me`, `GET /requests/{request_id}`).
4. **Cancel if needed** (`PATCH /requests/{request_id}/status` with `{"status": "CANCELLED"}`), which atomically releases any active reservations if already confirmed.
5. **Read notifications** (`GET /notifications/me`, `PATCH /notifications/{notification_id}/read`).

### C. Donor Workflow
1. **Create donor profile** (`POST /donors/profile`, role `DONOR`). `medically_eligible` always starts `false`.
2. **Update profile** (`PUT /donors/me`) or **toggle willingness to be contacted** (`PATCH /donors/me/availability`).
   - Marking `is_available: true` never alters hospital inventory or medical eligibility.
3. **View verified donation history** (`GET /donors/me/donations`).
4. **Receive outreach/verification notifications** (`GET /notifications/me`).

### D. Hospital Staff Onboarding Workflow
1. **Hospital submits application** (`POST /hospitals/register`) → starts `PENDING` (`is_verified: false`).
2. **Admin verifies hospital** (`PATCH /hospitals/{hospital_id}/verification`, role `ADMIN`).
3. **Admin or verified hospital staff creates invite** (`POST /hospitals/{hospital_id}/staff/invitations` or `POST /hospitals/me/staff/invitations`) → returns a single-use `invitation_token`.
4. **Staff completes onboarding** (`POST /auth/staff/accept-invitation`) → creates `HOSPITAL_STAFF` account bound to `hospital_id`.

### E. Inventory Workflow (Verified `HOSPITAL_STAFF` only)
1. **Add batch** (`POST /inventory/`): requires `units_total > 0`, `expires_at` in the future.
2. **Inspect hospital stock** (`GET /inventory/hospital/me` or `GET /inventory/{inventory_id}`).
3. **Update batch** (`PUT /inventory/{inventory_id}`): enforces `units_reserved + units_expired <= units_total`.
4. **Archive batch** (`DELETE /inventory/{inventory_id}`): soft-archives when `units_reserved == 0` and preserves `GET /inventory/{inventory_id}/audit`.

### F. Blood Request Fulfilment Workflow (Verified `HOSPITAL_STAFF`)
1. **List assigned requests** (`GET /requests/hospital/me`).
2. **Review** (`PATCH /requests/{id}/status` → `"UNDER_REVIEW"`).
3. **Confirm** (`PATCH /requests/{id}/status` → `"CONFIRMED"`): atomically reserves FEFO (`expires_at ASC`) non-expired inventory; returns `409` if stock is insufficient or already reserved.
4. **Fulfil** (`PATCH /requests/{id}/status` → `"FULFILLED"`): atomically deducts `units_reserved` and `units_total`.
5. **Reject / Cancel** (`PATCH /requests/{id}/status` → `"REJECTED"` or `"CANCELLED"`): releases any active reservations back to `available_units`.

---

## 4. Complete Endpoint Reference

### Authentication (`/auth`)

| Method | Endpoint | Auth | Role | Request Body | Response Body | Errors |
|---|---|---|---|---|---|---|
| `POST` | `/auth/register` | None | Public (`PATIENT` / `DONOR`) | `{ full_name, email, phone, password, role }` | `201 UserResponse` | `409`, `422` |
| `POST` | `/auth/login` | None | Any active user | `{ email, password }` | `200 TokenResponse` | `401`, `403`, `429` |
| `POST` | `/auth/token` | None | Any active user | OAuth2 form (`username, password`) | `200 TokenResponse` | `401`, `403`, `429` |
| `GET` | `/auth/me` | Bearer JWT | Any authenticated | — | `200 UserResponse` | `401` |
| `POST` | `/auth/staff/accept-invitation` | None | Invited staff | `{ invitation_token, full_name, phone, password }` | `201 UserResponse` | `400`, `403`, `409` |

### Donors (`/donors`)

| Method | Endpoint | Auth | Role | Request Body | Response Body | Errors |
|---|---|---|---|---|---|---|
| `POST` | `/donors/profile` | Bearer JWT | `DONOR` | `{ blood_group, city, state, pincode, address?, is_available, last_donation_date? }` | `201 DonorResponse` | `401`, `403`, `409`, `422` |
| `GET` | `/donors/me` | Bearer JWT | `DONOR` | — | `200 DonorResponse` | `401`, `403`, `404` |
| `PUT` | `/donors/me` | Bearer JWT | `DONOR` | `{ blood_group?, city?, state?, pincode?, address?, last_donation_date? }` | `200 DonorResponse` | `401`, `403`, `404`, `422` |
| `PATCH` | `/donors/me/availability` | Bearer JWT | `DONOR` | `{ is_available: bool }` | `200 DonorResponse` | `401`, `403`, `404` |
| `GET` | `/donors/me/donations` | Bearer JWT | `DONOR` | Query: `skip, limit` | `200 PaginatedResponse<DonationResponse>` | `401`, `403`, `404` |
| `GET` | `/donors/{donor_id}` | Bearer JWT | Role- & privacy-scoped | — | `200 DonorResponse \| DonorStaffResponse \| DonorPublicResponse` | `401`, `403`, `404` |
| `POST` | `/donors/donations` | Bearer JWT | Verified `HOSPITAL_STAFF` | `{ donor_id, donation_date, blood_group, component, units_donated, notes? }` | `201 DonationResponse` | `400`, `401`, `403`, `404` |
| `PATCH` | `/donors/donations/{donation_id}/verify` | Bearer JWT | Verified `HOSPITAL_STAFF` (own) | `{ status, notes? }` | `200 DonationResponse` | `401`, `403`, `404` |
| `PATCH` | `/donors/{donor_id}/eligibility` | Bearer JWT | Verified `HOSPITAL_STAFF` | `{ medically_eligible, notes? }` | `200 DonorResponse` | `401`, `403`, `404` |
| `POST` | `/donors/{donor_id}/outreach` | Bearer JWT | Verified `HOSPITAL_STAFF` | `{ blood_group?, message }` | `200 { message }` | `400`, `401`, `403`, `404` |

### Hospitals (`/hospitals`) & Administration (`/admin`)

| Method | Endpoint | Auth | Role | Request Body | Response Body | Errors |
|---|---|---|---|---|---|---|
| `POST` | `/hospitals/register` | Optional | Public / Any | `{ name, registration_number, address, city, state, pincode, phone, email }` | `201 HospitalResponse` (`PENDING`) | `409`, `422` |
| `GET` | `/hospitals/` | Optional | Public (verified) / `ADMIN` (all) | Query: `verification_status?, city?, skip, limit` | `200 PaginatedResponse` | `422` |
| `GET` | `/hospitals/me` | Bearer JWT | `HOSPITAL_STAFF` | — | `200 HospitalResponse` | `401`, `403`, `404` |
| `GET` | `/hospitals/me/staff` | Bearer JWT | `HOSPITAL_STAFF` | Query: `skip, limit` | `200 PaginatedResponse<HospitalStaffMemberResponse>` | `401`, `403` |
| `POST` | `/hospitals/me/staff/invitations` | Bearer JWT | Verified `HOSPITAL_STAFF` | `{ email }` | `201 HospitalStaffInviteResponse` | `401`, `403`, `409` |
| `GET` | `/hospitals/{hospital_id}` | Optional | Public (verified) / Own Staff / `ADMIN` | — | `200 HospitalResponse \| HospitalPublicResponse` | `403`, `404` |
| `PATCH` | `/hospitals/{hospital_id}/verification` | Bearer JWT | `ADMIN` | `{ verification_status: "VERIFIED" \| "REJECTED", is_active?, rejection_reason? }` | `200 HospitalResponse` | `401`, `403`, `404` |
| `POST` | `/hospitals/{hospital_id}/staff/invitations` | Bearer JWT | `ADMIN` or own Verified `HOSPITAL_STAFF` | `{ email }` | `201 HospitalStaffInviteResponse` | `401`, `403`, `404`, `409` |
| `GET` | `/admin/audit-logs` | Bearer JWT | `ADMIN` | Query: `entity_type?, action?, hospital_id?, skip, limit` | `200 PaginatedResponse<AuditLogResponse>` | `401`, `403` |
| `PATCH` | `/admin/users/{user_id}/status` | Bearer JWT | `ADMIN` | `{ is_active: bool }` | `200 UserResponse` | `400`, `401`, `403`, `404` |

### Blood Inventory (`/inventory`)

| Method | Endpoint | Auth | Role | Request Body | Response Body | Errors |
|---|---|---|---|---|---|---|
| `POST` | `/inventory/` | Bearer JWT | Verified `HOSPITAL_STAFF` | `{ blood_group, component, units_total, units_expired?, expires_at, reason? }` | `201 InventoryResponse` | `400`, `401`, `403`, `422` |
| `GET` | `/inventory/` | Bearer JWT | Verified `HOSPITAL_STAFF` (own) / `ADMIN` | Query: `hospital_id?, blood_group?, component?, include_expired, skip, limit` | `200 PaginatedResponse<InventoryResponse>` | `401`, `403` |
| `GET` | `/inventory/hospital/me` | Bearer JWT | Verified `HOSPITAL_STAFF` | Query: `blood_group?, component?, include_expired, skip, limit` | `200 PaginatedResponse<InventoryResponse>` | `401`, `403` |
| `GET` | `/inventory/{inventory_id}` | Bearer JWT | Verified `HOSPITAL_STAFF` (own) / `ADMIN` | — | `200 InventoryResponse` | `401`, `403`, `404` |
| `GET` | `/inventory/{inventory_id}/audit` | Bearer JWT | Verified `HOSPITAL_STAFF` (own) | Query: `skip, limit` | `200 PaginatedResponse<InventoryAuditLogResponse>` | `401`, `403`, `404` |
| `PUT` | `/inventory/{inventory_id}` | Bearer JWT | Verified `HOSPITAL_STAFF` (own) | `{ blood_group?, component?, units_total?, units_expired?, expires_at?, reason? }` | `200 InventoryResponse` | `400`, `401`, `403`, `404`, `409` |
| `DELETE` | `/inventory/{inventory_id}` | Bearer JWT | Verified `HOSPITAL_STAFF` (own) | — | `200 InventoryResponse` | `401`, `403`, `404`, `409` |

### Blood Requests (`/requests`), Search (`/search`), Notifications (`/notifications`), Health

| Method | Endpoint | Auth | Role | Request / Query | Response Body | Errors |
|---|---|---|---|---|---|---|
| `POST` | `/requests/` | Bearer JWT | `PATIENT` | `{ hospital_id, blood_group, component, units_requested, urgency, patient_location, required_by, additional_notes? }` | `201 BloodRequestResponse` | `400`, `401`, `403`, `422` |
| `GET` | `/requests/me` | Bearer JWT | `PATIENT` | Query: `skip, limit` | `200 PaginatedResponse<BloodRequestResponse>` | `401`, `403` |
| `GET` | `/requests/hospital/me` | Bearer JWT | Verified `HOSPITAL_STAFF` | Query: `status?, skip, limit` | `200 PaginatedResponse<BloodRequestResponse>` | `401`, `403` |
| `GET` | `/requests/{request_id}` | Bearer JWT | Owner `PATIENT` / Target `HOSPITAL_STAFF` / `ADMIN` | — | `200 BloodRequestDetailResponse` | `401`, `403`, `404` |
| `PATCH` | `/requests/{request_id}/status` | Bearer JWT | Owner `PATIENT` (`CANCELLED`) / Target Verified `HOSPITAL_STAFF` | `{ status, reason? }` | `200 BloodRequestResponse` | `400`, `401`, `403`, `404`, `409` |
| `GET` | `/search/blood` | None | Public | `blood_group?, city?, pincode?, component?, min_units=1, skip=0, limit=20` | `200 BloodSearchResponse` | `422` |
| `GET` | `/notifications/me` | Bearer JWT | Any authenticated | `unread_only=false, skip=0, limit=20` | `200 NotificationListResponse` | `401` |
| `PATCH` | `/notifications/{notification_id}/read` | Bearer JWT | Owner | — | `200 NotificationResponse` | `401`, `403`, `404` |
| `GET` | `/health` | None | Public | — | `200 { status, service, database }` | — |

---

## 5. Example Payloads & Next.js TypeScript Helper

### Blood Search (`GET /search/blood?blood_group=O%2B&city=Bengaluru`)
```json
{
  "results": [
    {
      "hospital_id": 1,
      "hospital_name": "Verified Metro Hospital",
      "city": "Bengaluru",
      "state": "Karnataka",
      "pincode": "560001",
      "blood_group": "O+",
      "component": "WHOLE_BLOOD",
      "available_units": 5,
      "last_inventory_update": "2026-12-02T17:30:00Z",
      "availability_status": "AVAILABLE",
      "distance_km": null
    }
  ],
  "total": 1,
  "skip": 0,
  "limit": 20,
  "disclaimer": "Results reflect hospital-reported non-expired blood inventory only and do not guarantee transfusion compatibility or clinical suitability. Donor availability is tracked separately and excluded from inventory counts."
}
```

### Submit Blood Request (`POST /requests/`)
```json
{
  "hospital_id": 1,
  "blood_group": "O+",
  "component": "PRBC",
  "units_requested": 2,
  "urgency": "HIGH",
  "patient_location": "Indiranagar, Bengaluru",
  "required_by": "2026-12-03T12:00:00Z",
  "additional_notes": "Pre-operative standby"
}
```

### Next.js Client (`lib/api.ts`)
```ts
const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { token?: string } = {}
): Promise<T> {
  const { token, headers, ...rest } = options;
  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...headers,
    },
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(
      typeof err.detail === "string" ? err.detail : `HTTP ${res.status}`
    );
  }
  return res.json() as Promise<T>;
}
```
