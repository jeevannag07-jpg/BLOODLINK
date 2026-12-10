export type BloodGroup = "A+" | "A-" | "B+" | "B-" | "AB+" | "AB-" | "O+" | "O-";

export type BloodComponent = "WHOLE_BLOOD" | "PRBC" | "PLATELETS" | "FFP";

export type UrgencyLevel = "LOW" | "NORMAL" | "HIGH" | "CRITICAL";

export type RequestStatus =
  | "PENDING"
  | "UNDER_REVIEW"
  | "CONFIRMED"
  | "FULFILLED"
  | "REJECTED"
  | "CANCELLED";

export type UserRole = "PATIENT" | "DONOR" | "HOSPITAL_STAFF" | "ADMIN";

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  skip: number;
  limit: number;
}

export interface HospitalPublicResponse {
  id: number;
  name: string;
  address: string;
  city: string;
  state: string;
  pincode: string;
  phone: string;
  email: string;
  is_verified: boolean;
  is_active: boolean;
}

export interface BloodRequestCreatePayload {
  hospital_id: number;
  blood_group: BloodGroup;
  component: BloodComponent;
  units_requested: number;
  urgency: UrgencyLevel;
  patient_location: string;
  required_by: string;
  additional_notes?: string;
}

export interface BloodRequestResponse {
  id: number;
  patient_id: number;
  hospital_id: number;
  blood_group: string;
  component: string;
  units_requested: number;
  urgency: string;
  status: RequestStatus | string;
  patient_location: string;
  required_by: string;
  additional_notes?: string | null;
  reviewed_by?: number | null;
  reviewed_at?: string | null;
  review_notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface BloodRequestStatusHistoryResponse {
  id: number;
  request_id: number;
  from_status?: string | null;
  to_status: string;
  changed_by: number;
  reason?: string | null;
  created_at: string;
}

export interface BloodRequestReservationResponse {
  id: number;
  request_id: number;
  inventory_id: number;
  units_reserved: number;
  status: string;
  created_at: string;
}

export interface BloodRequestDetailResponse extends BloodRequestResponse {
  status_history: BloodRequestStatusHistoryResponse[];
  reservations: BloodRequestReservationResponse[];
}

export interface BloodSearchParams {
  blood_group?: BloodGroup;
  city?: string;
  pincode?: string;
  component?: BloodComponent;
  min_units?: number;
  include_partial?: boolean;
  user_lat?: number;
  user_lon?: number;
  radius_km?: number;
  skip?: number;
  limit?: number;
  radar_mode?: boolean;
}

export interface LocationResolveResponse {
  matched: boolean;
  query: string;
  label?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  source: string;
  coordinate_precision?: string | null;
  is_approximate: boolean;
  message?: string | null;
}

export interface BloodSearchResult {
  hospital_id: number;
  stock_id?: string | null;
  hospital_name: string;
  city: string;
  state: string;
  pincode: string;
  latitude?: number | null;
  longitude?: number | null;
  is_demo?: boolean;
  blood_group: string;
  component: string;
  available_units: number;
  stock_level?: string;
  last_inventory_update: string | null;
  availability_status: string;
  distance_km: number | null;
  distance_label?: string | null;
  is_verified_hospital: boolean;
  confidence_level: string;
  confidence_reasons: string[];
  freshness_status: string;
  earliest_expiry_at: string | null;
  expiring_soon_units: number;
  fulfills_requested_quantity: boolean;
  recommendation_reasons: string[];
  rank_position: number;
}

export interface BloodSearchResponse {
  results: BloodSearchResult[];
  total: number;
  skip: number;
  limit: number;
  disclaimer: string;
}

export interface UserResponse {
  id: number;
  full_name: string;
  email: string;
  phone: string;
  role: UserRole | string;
  hospital_id: number | null;
  is_active: boolean;
  is_verified: boolean;
  created_at?: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: UserResponse;
}

export interface UserRegisterPayload {
  full_name: string;
  email: string;
  phone: string;
  password: string;
  role: "PATIENT" | "DONOR";
}

export interface UserLoginPayload {
  email: string;
  password: string;
}

export interface DonorProfileCreatePayload {
  blood_group: BloodGroup;
  city: string;
  state: string;
  pincode: string;
  address?: string;
  is_available?: boolean;
  last_donation_date?: string;
}

export interface DonorResponse {
  id: number;
  user_id: number;
  blood_group: string;
  city: string;
  state: string;
  pincode: string;
  address?: string | null;
  is_available: boolean;
  last_donation_date?: string | null;
  medically_eligible: boolean;
  eligibility_verified_by?: number | null;
  eligibility_verified_at?: string | null;
  created_at: string;
  updated_at: string;
  eligibility_notice: string;
}

export interface DonorProfileUpdatePayload {
  blood_group?: BloodGroup;
  city?: string;
  state?: string;
  pincode?: string;
  address?: string;
  last_donation_date?: string;
}

export interface DonationResponse {
  id: number;
  donor_id: number;
  hospital_id: number;
  donation_date: string;
  blood_group: string;
  component: string;
  units_donated: number;
  status: "PENDING_VERIFICATION" | "VERIFIED" | "REJECTED" | string;
  verified_by?: number | null;
  verified_at?: string | null;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface NotificationResponse {
  id: number;
  user_id: number;
  event_type: string;
  title: string;
  message: string;
  reference_type?: string | null;
  reference_id?: number | null;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationResponse[];
  total: number;
  unread_count: number;
  skip: number;
  limit: number;
}

export interface HospitalStaffMemberResponse {
  id: number;
  full_name: string;
  email: string;
  phone: string;
  role: string;
  hospital_id: number;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

export interface InventoryCreatePayload {
  blood_group: BloodGroup;
  component: BloodComponent;
  units_total: number;
  units_expired?: number;
  expires_at: string;
  reason?: string;
}

export interface InventoryUpdatePayload {
  blood_group?: BloodGroup;
  component?: BloodComponent;
  units_total?: number;
  units_expired?: number;
  expires_at?: string;
  reason?: string;
}

export interface InventoryResponse {
  id: number;
  hospital_id: number;
  blood_group: string;
  component: string;
  units_total: number;
  units_reserved: number;
  units_expired: number;
  available_units: number;
  is_expired: boolean;
  is_archived: boolean;
  expires_at: string;
  created_at: string;
  updated_at: string;
}

export interface InventoryAuditLogResponse {
  id: number;
  inventory_id: number;
  hospital_id: number;
  actor_id: number;
  action: string;
  delta_total: number;
  delta_reserved: number;
  delta_expired: number;
  units_total_after: number;
  units_reserved_after: number;
  units_expired_after: number;
  reason?: string | null;
  reference_request_id?: number | null;
  created_at: string;
}

export interface DonationCreatePayload {
  donor_id: number;
  donation_date: string;
  blood_group: BloodGroup;
  component: BloodComponent;
  units_donated: number;
  notes?: string;
}

export interface DonationVerifyPayload {
  status: "PENDING_VERIFICATION" | "VERIFIED" | "REJECTED";
  notes?: string;
}

export interface DonorStaffResponse {
  id: number;
  blood_group: string;
  city: string;
  state: string;
  is_available: boolean;
  medically_eligible: boolean;
  eligibility_notice: string;
  full_name?: string | null;
  phone?: string | null;
  last_donation_date?: string | null;
}

export interface DonorEligibilityUpdatePayload {
  medically_eligible: boolean;
  notes?: string;
}

export interface DonorOutreachPayload {
  blood_group?: BloodGroup;
  message: string;
}

export type ShortageRiskLevel = "HIGH" | "MODERATE" | "LOW" | "INSUFFICIENT_DATA";

export type ShortageType =
  | "CURRENT_SHORTAGE"
  | "PROJECTED_SHORTAGE"
  | "ADEQUATE"
  | "INSUFFICIENT_DATA";

export type HistoricalConfidence =
  | "INSUFFICIENT_HISTORY"
  | "LOW_HISTORY"
  | "MODERATE_HISTORY"
  | "HIGH_HISTORY";

export interface ShortageRiskParams {
  hospital_id?: number;
  city?: string;
  blood_group?: BloodGroup;
  component?: BloodComponent;
  include_demo?: boolean;
}

export interface ShortageRiskItem {
  hospital_id: number;
  hospital_name: string;
  city: string;
  state: string;
  pincode: string;
  latitude?: number | null;
  longitude?: number | null;
  is_demo: boolean;
  data_label: string;
  blood_group: string;
  component: string;
  available_units: number;
  reserved_units: number;
  expired_units?: number;
  recent_demand_units?: number;
  outstanding_demand_units: number;
  urgent_demand_units: number;
  open_request_count: number;
  expiring_24h_units: number;
  expiring_72h_units: number;
  expiring_7d_units: number;
  avg_daily_burn_7d: number | null;
  avg_daily_burn_30d: number | null;
  days_of_supply: number | null;
  observed_history_days: number;
  risk_level: ShortageRiskLevel | string;
  shortage_type: ShortageType | string;
  historical_confidence: HistoricalConfidence | string;
  reasons: string[];
  evaluated_at: string;
}

export interface ShortageRiskResponse {
  items: ShortageRiskItem[];
  total: number;
  operational_count: number;
  demo_count: number;
  evaluated_at: string;
  disclaimer: string;
}

export interface TraceabilityHospitalSummary {
  id: number;
  name: string;
  city: string;
  state: string;
  pincode: string;
  verification_status: string;
  is_verified: boolean;
  is_active: boolean;
}

export interface DonationContributionSummary {
  allocation_id: number;
  donation_id: number;
  blood_group: string;
  component: string;
  units_allocated: number;
  verification_status: string;
  donation_date: string;
  verified_at?: string | null;
  allocated_at: string;
  allocated_by?: number | null;
}

export interface InventoryAuditEventSummary {
  id: number;
  action: string;
  delta_total: number;
  delta_reserved: number;
  delta_expired: number;
  units_total_after: number;
  units_reserved_after: number;
  units_expired_after: number;
  reason?: string | null;
  reference_request_id?: number | null;
  actor_id?: number | null;
  created_at: string;
}

export interface RequestStatusEventSummary {
  id: number;
  from_status?: string | null;
  to_status: string;
  reason?: string | null;
  changed_by?: number | null;
  created_at: string;
}

export interface RequestReservationBatchSummary {
  reservation_id: number;
  inventory_id: number;
  blood_group: string;
  component: string;
  units_reserved: number;
  reservation_status: string;
  batch_expires_at: string;
  batch_created_at: string;
  reserved_at: string;
  fulfilled_at?: string | null;
  released_at?: string | null;
  has_donation_lineage: boolean;
  donation_lineage_note: string;
  donation_contributions: DonationContributionSummary[];
  audit_events: InventoryAuditEventSummary[];
}

export interface RequestJourneyResponse {
  request_id: number;
  status: string;
  blood_group: string;
  component: string;
  units_requested: number;
  urgency: string;
  created_at: string;
  required_by: string;
  reviewed_at?: string | null;
  hospital: TraceabilityHospitalSummary;
  status_history: RequestStatusEventSummary[];
  reservations: RequestReservationBatchSummary[];
  lineage_note: string;
}

export interface InventoryReservationSummary {
  reservation_id: number;
  request_id: number;
  request_status: string;
  urgency: string;
  units_reserved: number;
  reservation_status: string;
  reserved_at: string;
  updated_at: string;
}

export interface InventoryJourneyResponse {
  inventory_id: number;
  hospital: TraceabilityHospitalSummary;
  blood_group: string;
  component: string;
  units_total: number;
  units_reserved: number;
  units_expired: number;
  available_units: number;
  expires_at: string;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
  has_donation_lineage: boolean;
  donation_lineage_note: string;
  donation_contributions: DonationContributionSummary[];
  audit_events: InventoryAuditEventSummary[];
  reservations: InventoryReservationSummary[];
}

export interface MessageResponse {
  message: string;
}

export interface HospitalResponse {
  id: number;
  name: string;
  registration_number: string;
  address: string;
  city: string;
  state: string;
  pincode: string;
  phone: string;
  email: string;
  verification_status: "PENDING" | "VERIFIED" | "REJECTED" | string;
  is_verified: boolean;
  is_active: boolean;
  verified_by?: number | null;
  verified_at?: string | null;
  rejection_reason?: string | null;
  created_at: string;
  updated_at: string;
}

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://127.0.0.1:8000";

export class ApiClientError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
  }
}

async function parseErrorDetail(response: Response): Promise<string> {
  let detail = `Request failed with status ${response.status}`;
  try {
    const payload = (await response.json()) as {
      detail?: unknown;
    };
    if (typeof payload.detail === "string") {
      detail = payload.detail;
    } else if (Array.isArray(payload.detail) && payload.detail.length > 0) {
      const first = payload.detail[0] as { msg?: unknown; loc?: unknown };
      if (typeof first?.msg === "string") {
        detail = first.msg;
      }
    }
  } catch {
    // Keep fallback status message when body is not JSON
  }
  return detail;
}

async function apiRequest<T>(
  path: string,
  options: {
    method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
    body?: unknown;
    token?: string | null;
    signal?: AbortSignal;
  } = {}
): Promise<T> {
  const { method = "GET", body, token, signal } = options;
  const headers: Record<string, string> = {
    Accept: "application/json",
  };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiClientError(
      "Unable to reach the BLOODLINK server. Please verify the backend service is running and try again.",
      0
    );
  }

  if (!response.ok) {
    const detail = await parseErrorDetail(response);
    throw new ApiClientError(detail, response.status);
  }

  return (await response.json()) as T;
}

export async function searchBloodInventory(
  params: BloodSearchParams,
  signal?: AbortSignal
): Promise<BloodSearchResponse> {
  const query = new URLSearchParams();

  if (params.blood_group) query.set("blood_group", params.blood_group);
  if (params.city) query.set("city", params.city);
  if (params.pincode) query.set("pincode", params.pincode);
  if (params.component) query.set("component", params.component);
  if (params.min_units !== undefined) {
    query.set("min_units", String(params.min_units));
  }
  if (params.include_partial) {
    query.set("include_partial", "true");
  }
  if (params.user_lat !== undefined && params.user_lon !== undefined) {
    query.set("user_lat", String(params.user_lat));
    query.set("user_lon", String(params.user_lon));
  }
  if (params.radius_km !== undefined) {
    query.set("radius_km", String(params.radius_km));
  }
  if (params.skip !== undefined) query.set("skip", String(params.skip));
  if (params.limit !== undefined) query.set("limit", String(params.limit));

  if (params.radar_mode) query.set("radar_mode", "true");

  const qs = query.toString();
  return apiRequest<BloodSearchResponse>(`/search/blood${qs ? `?${qs}` : ""}`, {
    method: "GET",
    signal,
  });
}

export async function resolveSearchLocation(
  query: string,
  signal?: AbortSignal
): Promise<LocationResolveResponse> {
  const params = new URLSearchParams({ query });
  return apiRequest<LocationResolveResponse>(
    `/search/locations/resolve?${params.toString()}`,
    {
      method: "GET",
      signal,
    }
  );
}

export async function getShortageRisk(
  token: string,
  params: ShortageRiskParams = {},
  signal?: AbortSignal
): Promise<ShortageRiskResponse> {
  const query = new URLSearchParams();
  if (params.hospital_id !== undefined) {
    query.set("hospital_id", String(params.hospital_id));
  }
  if (params.city) query.set("city", params.city);
  if (params.blood_group) query.set("blood_group", params.blood_group);
  if (params.component) query.set("component", params.component);
  if (params.include_demo !== undefined) {
    query.set("include_demo", params.include_demo ? "true" : "false");
  }
  const qs = query.toString();
  return apiRequest<ShortageRiskResponse>(
    `/shortage/risk${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function getRequestJourney(
  token: string,
  requestId: number,
  signal?: AbortSignal
): Promise<RequestJourneyResponse> {
  return apiRequest<RequestJourneyResponse>(
    `/traceability/requests/${requestId}`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function getInventoryJourney(
  token: string,
  inventoryId: number,
  signal?: AbortSignal
): Promise<InventoryJourneyResponse> {
  return apiRequest<InventoryJourneyResponse>(
    `/traceability/inventory/${inventoryId}`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function registerUser(
  payload: UserRegisterPayload
): Promise<UserResponse> {
  return apiRequest<UserResponse>("/auth/register", {
    method: "POST",
    body: payload,
  });
}

export async function loginUser(
  payload: UserLoginPayload
): Promise<TokenResponse> {
  return apiRequest<TokenResponse>("/auth/login", {
    method: "POST",
    body: payload,
  });
}

export async function getCurrentUser(
  token: string,
  signal?: AbortSignal
): Promise<UserResponse> {
  return apiRequest<UserResponse>("/auth/me", {
    method: "GET",
    token,
    signal,
  });
}

export async function createDonorProfile(
  token: string,
  payload: DonorProfileCreatePayload
): Promise<DonorResponse> {
  return apiRequest<DonorResponse>("/donors/profile", {
    method: "POST",
    token,
    body: payload,
  });
}

export async function getMyHospital(token: string): Promise<HospitalResponse> {
  return apiRequest<HospitalResponse>("/hospitals/me", {
    method: "GET",
    token,
  });
}

export async function listVerifiedHospitals(
  signal?: AbortSignal
): Promise<PaginatedResponse<HospitalPublicResponse>> {
  return apiRequest<PaginatedResponse<HospitalPublicResponse>>(
    "/hospitals/?limit=100",
    {
      method: "GET",
      signal,
    }
  );
}

export async function getHospitalById(
  hospitalId: number,
  signal?: AbortSignal
): Promise<HospitalPublicResponse> {
  return apiRequest<HospitalPublicResponse>(`/hospitals/${hospitalId}`, {
    method: "GET",
    signal,
  });
}

export async function createBloodRequest(
  token: string,
  payload: BloodRequestCreatePayload
): Promise<BloodRequestResponse> {
  return apiRequest<BloodRequestResponse>("/requests/", {
    method: "POST",
    token,
    body: payload,
  });
}

export async function listMyRequests(
  token: string,
  params: { skip?: number; limit?: number } = {},
  signal?: AbortSignal
): Promise<PaginatedResponse<BloodRequestResponse>> {
  const query = new URLSearchParams();
  if (params.skip !== undefined) query.set("skip", String(params.skip));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  const qs = query.toString();
  return apiRequest<PaginatedResponse<BloodRequestResponse>>(
    `/requests/me${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function getBloodRequestDetail(
  token: string,
  requestId: number,
  signal?: AbortSignal
): Promise<BloodRequestDetailResponse> {
  return apiRequest<BloodRequestDetailResponse>(`/requests/${requestId}`, {
    method: "GET",
    token,
    signal,
  });
}

export async function getMyDonorProfile(
  token: string,
  signal?: AbortSignal
): Promise<DonorResponse> {
  return apiRequest<DonorResponse>("/donors/me", {
    method: "GET",
    token,
    signal,
  });
}

export async function updateMyDonorProfile(
  token: string,
  payload: DonorProfileUpdatePayload
): Promise<DonorResponse> {
  return apiRequest<DonorResponse>("/donors/me", {
    method: "PUT",
    token,
    body: payload,
  });
}

export async function updateMyDonorAvailability(
  token: string,
  isAvailable: boolean
): Promise<DonorResponse> {
  return apiRequest<DonorResponse>("/donors/me/availability", {
    method: "PATCH",
    token,
    body: { is_available: isAvailable },
  });
}

export async function listMyDonations(
  token: string,
  params: { skip?: number; limit?: number } = {},
  signal?: AbortSignal
): Promise<PaginatedResponse<DonationResponse>> {
  const query = new URLSearchParams();
  if (params.skip !== undefined) query.set("skip", String(params.skip));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  const qs = query.toString();
  return apiRequest<PaginatedResponse<DonationResponse>>(
    `/donors/me/donations${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function listMyNotifications(
  token: string,
  params: { unread_only?: boolean; skip?: number; limit?: number } = {},
  signal?: AbortSignal
): Promise<NotificationListResponse> {
  const query = new URLSearchParams();
  if (params.unread_only) query.set("unread_only", "true");
  if (params.skip !== undefined) query.set("skip", String(params.skip));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  const qs = query.toString();
  return apiRequest<NotificationListResponse>(
    `/notifications/me${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function markNotificationRead(
  token: string,
  notificationId: number
): Promise<NotificationResponse> {
  return apiRequest<NotificationResponse>(
    `/notifications/${notificationId}/read`,
    {
      method: "PATCH",
      token,
    }
  );
}

export async function getMyHospitalStaff(
  token: string,
  signal?: AbortSignal
): Promise<PaginatedResponse<HospitalStaffMemberResponse>> {
  return apiRequest<PaginatedResponse<HospitalStaffMemberResponse>>(
    "/hospitals/me/staff?limit=100",
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function listMyHospitalInventory(
  token: string,
  params: {
    blood_group?: BloodGroup;
    component?: BloodComponent;
    include_expired?: boolean;
    skip?: number;
    limit?: number;
  } = {},
  signal?: AbortSignal
): Promise<PaginatedResponse<InventoryResponse>> {
  const query = new URLSearchParams();
  if (params.blood_group) query.set("blood_group", params.blood_group);
  if (params.component) query.set("component", params.component);
  if (params.include_expired !== undefined) {
    query.set("include_expired", String(params.include_expired));
  }
  if (params.skip !== undefined) query.set("skip", String(params.skip));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  const qs = query.toString();
  return apiRequest<PaginatedResponse<InventoryResponse>>(
    `/inventory/hospital/me${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function createInventoryBatch(
  token: string,
  payload: InventoryCreatePayload
): Promise<InventoryResponse> {
  return apiRequest<InventoryResponse>("/inventory/", {
    method: "POST",
    token,
    body: payload,
  });
}

export async function updateInventoryBatch(
  token: string,
  inventoryId: number,
  payload: InventoryUpdatePayload
): Promise<InventoryResponse> {
  return apiRequest<InventoryResponse>(`/inventory/${inventoryId}`, {
    method: "PUT",
    token,
    body: payload,
  });
}

export async function archiveInventoryBatch(
  token: string,
  inventoryId: number
): Promise<InventoryResponse> {
  return apiRequest<InventoryResponse>(`/inventory/${inventoryId}`, {
    method: "DELETE",
    token,
  });
}

export async function getInventoryAuditTrail(
  token: string,
  inventoryId: number,
  signal?: AbortSignal
): Promise<PaginatedResponse<InventoryAuditLogResponse>> {
  return apiRequest<PaginatedResponse<InventoryAuditLogResponse>>(
    `/inventory/${inventoryId}/audit?limit=50`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function listHospitalRequests(
  token: string,
  params: { status?: RequestStatus; skip?: number; limit?: number } = {},
  signal?: AbortSignal
): Promise<PaginatedResponse<BloodRequestResponse>> {
  const query = new URLSearchParams();
  if (params.status) query.set("status", params.status);
  if (params.skip !== undefined) query.set("skip", String(params.skip));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  const qs = query.toString();
  return apiRequest<PaginatedResponse<BloodRequestResponse>>(
    `/requests/hospital/me${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function updateRequestStatus(
  token: string,
  requestId: number,
  status: RequestStatus,
  reason?: string
): Promise<BloodRequestResponse> {
  return apiRequest<BloodRequestResponse>(`/requests/${requestId}/status`, {
    method: "PATCH",
    token,
    body: { status, reason: reason?.trim() || undefined },
  });
}

export async function recordVerifiedDonation(
  token: string,
  payload: DonationCreatePayload
): Promise<DonationResponse> {
  return apiRequest<DonationResponse>("/donors/donations", {
    method: "POST",
    token,
    body: payload,
  });
}

export async function verifyDonationRecord(
  token: string,
  donationId: number,
  payload: DonationVerifyPayload
): Promise<DonationResponse> {
  return apiRequest<DonationResponse>(
    `/donors/donations/${donationId}/verify`,
    {
      method: "PATCH",
      token,
      body: payload,
    }
  );
}

export async function listHospitalDonors(
  token: string,
  params: {
    blood_group?: BloodGroup;
    city?: string;
    available_only?: boolean;
    skip?: number;
    limit?: number;
  } = {},
  signal?: AbortSignal
): Promise<PaginatedResponse<DonorStaffResponse>> {
  const query = new URLSearchParams();
  if (params.blood_group) query.set("blood_group", params.blood_group);
  if (params.city) query.set("city", params.city);
  if (params.available_only) query.set("available_only", "true");
  if (params.skip !== undefined) query.set("skip", String(params.skip));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  const qs = query.toString();
  return apiRequest<PaginatedResponse<DonorStaffResponse>>(
    `/donors/hospital/directory${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function listHospitalDonations(
  token: string,
  params: {
    status?: "PENDING_VERIFICATION" | "VERIFIED" | "REJECTED";
    skip?: number;
    limit?: number;
  } = {},
  signal?: AbortSignal
): Promise<PaginatedResponse<DonationResponse>> {
  const query = new URLSearchParams();
  if (params.status) query.set("status", params.status);
  if (params.skip !== undefined) query.set("skip", String(params.skip));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  const qs = query.toString();
  return apiRequest<PaginatedResponse<DonationResponse>>(
    `/donors/donations/hospital/me${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      token,
      signal,
    }
  );
}

export async function getDonorById(
  token: string,
  donorId: number,
  signal?: AbortSignal
): Promise<DonorStaffResponse> {
  return apiRequest<DonorStaffResponse>(`/donors/${donorId}`, {
    method: "GET",
    token,
    signal,
  });
}

export async function updateDonorEligibility(
  token: string,
  donorId: number,
  payload: DonorEligibilityUpdatePayload
): Promise<DonorResponse> {
  return apiRequest<DonorResponse>(`/donors/${donorId}/eligibility`, {
    method: "PATCH",
    token,
    body: payload,
  });
}

export async function sendDonorOutreach(
  token: string,
  donorId: number,
  payload: DonorOutreachPayload
): Promise<MessageResponse> {
  return apiRequest<MessageResponse>(`/donors/${donorId}/outreach`, {
    method: "POST",
    token,
    body: payload,
  });
}
