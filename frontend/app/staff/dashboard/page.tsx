"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import {
  AlertBanner,
  Badge,
  Button,
  ErrorState,
  LoadingState,
  ProtectedRoute,
  WorkspaceShell,
  type BadgeVariant,
  type WorkspaceNavItem,
} from "@/components";
import { DonorOperationsSection } from "@/components/staff/DonorOperationsSection";
import { InventorySection } from "@/components/staff/InventorySection";
import { RequestQueueSection } from "@/components/staff/RequestQueueSection";
import {
  ApiClientError,
  getMyHospital,
  getMyHospitalStaff,
  getShortageRisk,
  listHospitalRequests,
  listMyHospitalInventory,
  type BloodRequestResponse,
  type HospitalResponse,
  type HospitalStaffMemberResponse,
  type InventoryResponse,
  type RequestStatus,
  type ShortageRiskItem,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

function verificationBadgeVariant(status: string): BadgeVariant {
  switch (status) {
    case "VERIFIED":
      return "success";
    case "REJECTED":
      return "error";
    case "PENDING":
    default:
      return "warning";
  }
}

function StaffDashboardContent() {
  const router = useRouter();
  const { user, token, logout } = useAuth();

  const [hospital, setHospital] = useState<HospitalResponse | null>(null);
  const [staffMembers, setStaffMembers] = useState<
    HospitalStaffMemberResponse[]
  >([]);
  const [batches, setBatches] = useState<InventoryResponse[]>([]);
  const [requests, setRequests] = useState<BloodRequestResponse[]>([]);
  const [shortageItems, setShortageItems] = useState<ShortageRiskItem[]>([]);

  const [includeExpired, setIncludeExpired] = useState<boolean>(true);
  const [requestStatusFilter, setRequestStatusFilter] = useState<string>("ALL");

  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState<number>(0);

  const [addStockOpen, setAddStockOpen] = useState<boolean>(false);
  const [donationModalOpen, setDonationModalOpen] = useState<boolean>(false);
  const [loadedAt, setLoadedAt] = useState<number>(0);

  const isHospitalVerified = Boolean(
    hospital &&
      hospital.is_active &&
      hospital.is_verified &&
      hospital.verification_status === "VERIFIED"
  );

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();

    Promise.all([
      getMyHospital(token),
      getMyHospitalStaff(token, controller.signal).catch(() => ({
        items: [] as HospitalStaffMemberResponse[],
        total: 0,
        skip: 0,
        limit: 100,
      })),
    ])
      .then(async ([hospData, staffData]) => {
        setHospital(hospData);
        setStaffMembers(staffData.items);

        const verified =
          hospData.is_active &&
          hospData.is_verified &&
          hospData.verification_status === "VERIFIED";

        if (!verified) {
          setBatches([]);
          setRequests([]);
          setShortageItems([]);
          setErrorMessage(null);
          return;
        }

        const [invData, reqData, shortageData] = await Promise.all([
          listMyHospitalInventory(
            token,
            { include_expired: includeExpired, limit: 100 },
            controller.signal
          ),
          listHospitalRequests(
            token,
            {
              status:
                requestStatusFilter !== "ALL"
                  ? (requestStatusFilter as RequestStatus)
                  : undefined,
              limit: 100,
            },
            controller.signal
          ),
          getShortageRisk(token, { include_demo: true }, controller.signal).catch(
            () => ({
              items: [] as ShortageRiskItem[],
              total: 0,
              operational_count: 0,
              demo_count: 0,
              evaluated_at: new Date().toISOString(),
              disclaimer: "",
            })
          ),
        ]);

        setBatches(invData.items);
        setRequests(reqData.items);
        setShortageItems(shortageData.items);
        setLoadedAt(Date.now());
        setErrorMessage(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setErrorMessage(
          err instanceof ApiClientError
            ? err.message
            : "Unable to load hospital staff dashboard."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [token, includeExpired, requestStatusFilter, reloadTick]);

  const kpis = useMemo(() => {
    const available = batches.reduce(
      (sum, b) => sum + (b.is_expired ? 0 : b.available_units),
      0
    );
    const reserved = batches.reduce((sum, b) => sum + b.units_reserved, 0);
    const expiredUnits = batches.reduce((sum, b) => sum + b.units_expired, 0);
    const expiring72h = batches.filter((b) => {
      if (b.is_expired || loadedAt === 0) return false;
      const diff = new Date(b.expires_at).getTime() - loadedAt;
      return diff > 0 && diff <= 72 * 60 * 60 * 1000;
    }).length;
    const openRequests = requests.filter(
      (r) => r.status === "PENDING" || r.status === "UNDER_REVIEW"
    ).length;
    const highShortageCount = shortageItems.filter(
      (s) => s.risk_level === "HIGH"
    ).length;
    return {
      available,
      reserved,
      expiredUnits,
      expiring72h,
      openRequests,
      highShortageCount,
    };
  }, [batches, requests, shortageItems, loadedAt]);

  const navItems: WorkspaceNavItem[] = [
    { label: "Overview", href: "#overview", active: true },
    { label: "Shortage Intelligence", href: "#shortage", badgeCount: kpis.highShortageCount },
    { label: "Inventory", href: "#inventory" },
    {
      label: "Patient Requests",
      href: "#requests",
      badgeCount: kpis.openRequests,
    },
    { label: "Donor Operations", href: "#donors" },
    { label: "Full Shortage View", href: "/shortage" },
    { label: "Account Security", href: "/account/security" },
  ];

  const identityCard = (
    <div className="flex flex-col gap-gutter-xs">
      <div className="flex items-center justify-between gap-gutter-xs">
        <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
          Hospital Facility
        </span>
        {hospital ? (
          <Badge variant={verificationBadgeVariant(hospital.verification_status)} dot>
            {hospital.verification_status}
          </Badge>
        ) : null}
      </div>
      <p className="font-headline text-title-md text-on-surface">
        {hospital?.name ?? "Loading..."}
      </p>
      <p className="font-mono text-mono-sm text-secondary-text-on-bg tabular-nums">
        {hospital ? `${hospital.city} • ${hospital.pincode}` : ""}
      </p>
    </div>
  );

  const sidebarFooter = (
    <div className="flex flex-col gap-gutter-sm">
      <div className="flex flex-col gap-gutter-xs">
        <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
          Authorized Staff
        </span>
        <p className="font-label text-label-lg text-on-surface">
          {user?.full_name ?? "Staff"}
        </p>
        <p className="font-body text-body-sm text-secondary-text-on-bg">
          {user?.email ?? ""}
        </p>
      </div>
      <Button
        variant="secondary"
        size="sm"
        fullWidth
        onClick={() => {
          logout();
          router.push("/staff/login");
        }}
      >
        Sign Out
      </Button>
    </div>
  );

  return (
    <WorkspaceShell
      title="Hospital Blood Bank Operations"
      subtitle={
        hospital
          ? `Registration: ${hospital.registration_number} • Staff release & cross-matching required`
          : "Loading hospital details..."
      }
      identityCard={identityCard}
      sidebarFooter={sidebarFooter}
      navItems={navItems}
      headerActions={
        isHospitalVerified ? (
          <div className="flex flex-wrap items-center gap-gutter-sm">
            <Button
              variant="secondary"
              size="md"
              onClick={() => setDonationModalOpen(true)}
            >
              Record Donation
            </Button>
            <Button
              variant="primary"
              size="md"
              onClick={() => setAddStockOpen(true)}
            >
              + Add Stock
            </Button>
          </div>
        ) : null
      }
    >
      {loading ? (
        <LoadingState message="Loading hospital operations..." rows={4} />
      ) : errorMessage || !hospital ? (
        <ErrorState
          title="Could not load hospital dashboard"
          message={errorMessage ?? "Hospital record not found."}
          onRetry={() => {
            setLoading(true);
            setErrorMessage(null);
            setReloadTick((t) => t + 1);
          }}
        />
      ) : (
        <>
          {/* Clinical Safeguard */}
          <AlertBanner variant="info" title="Clinical Authority:">
            Hospital staff manually confirm stock availability and perform
            cross-matching prior to unit release. BLOODLINK does not automate
            transfusion compatibility decisions.
          </AlertBanner>

          {/* Hospital Profile & Verification Overview */}
          <section
            id="overview"
            aria-labelledby="overview-heading"
            className="flex flex-col gap-gutter-lg"
          >
            <div className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
              <div className="flex flex-wrap items-start justify-between gap-gutter-md border-b border-outline pb-gutter-md">
                <div>
                  <h2
                    id="overview-heading"
                    className="font-headline text-headline-sm text-on-surface"
                  >
                    {hospital.name}
                  </h2>
                  <p className="font-body text-body-sm text-secondary-text">
                    {hospital.address}, {hospital.city}, {hospital.state} •{" "}
                    {hospital.pincode}
                  </p>
                </div>
                <Badge
                  variant={verificationBadgeVariant(hospital.verification_status)}
                  dot
                >
                  {hospital.verification_status}
                </Badge>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-md font-body text-body-sm">
                <div>
                  <span className="font-label text-label-sm text-secondary-text uppercase block">
                    Registration Number
                  </span>
                  <span className="font-mono text-mono-md text-on-surface">
                    {hospital.registration_number}
                  </span>
                </div>
                <div>
                  <span className="font-label text-label-sm text-secondary-text uppercase block">
                    Contact
                  </span>
                  <span className="font-mono text-mono-sm text-on-surface">
                    {hospital.phone} • {hospital.email}
                  </span>
                </div>
                <div>
                  <span className="font-label text-label-sm text-secondary-text uppercase block">
                    Staff Accounts
                  </span>
                  <span className="font-mono text-mono-md text-on-surface">
                    {staffMembers.length} active/listed
                  </span>
                </div>
              </div>

              {hospital.rejection_reason ? (
                <AlertBanner variant="error" title="Rejection Reason:">
                  {hospital.rejection_reason}
                </AlertBanner>
              ) : null}

              {staffMembers.length > 0 ? (
                <div className="pt-gutter-sm border-t border-outline">
                  <span className="font-label text-label-sm text-secondary-text uppercase block mb-gutter-xs">
                    Facility Staff Roster
                  </span>
                  <div className="flex flex-wrap gap-gutter-sm">
                    {staffMembers.map((m) => (
                      <span
                        key={m.id}
                        className="px-gutter-sm py-1 bg-surface-container-low border border-outline rounded-sm font-body text-body-sm text-on-surface"
                      >
                        {m.full_name} ({m.email})
                      </span>
                    ))}
                  </div>
                </div>
              ) : null}
            </div>

            {/* Verification Gate */}
            {!isHospitalVerified ? (
              <AlertBanner
                variant="warning"
                title="Operational Modules Locked:"
              >
                Your hospital verification status is currently{" "}
                <strong>{hospital.verification_status}</strong> (active:{" "}
                {String(hospital.is_active)}). Inventory management, patient
                request approvals, donation recording, and donor outreach remain
                disabled until an administrator verifies your hospital.
              </AlertBanner>
            ) : (
              /* 4-Column Operational KPI Strip */
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 bg-surface border border-outline rounded divide-y sm:divide-y-0 sm:divide-x divide-outline">
                <div className="p-gutter-lg flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-md text-secondary-text uppercase">
                    Available Stock
                  </span>
                  <span className="font-headline text-headline-lg-mobile lg:text-headline-lg text-on-surface font-mono tabular-nums">
                    {kpis.available}
                  </span>
                  <span className="font-body text-body-sm text-secondary-text">
                    Non-expired units ready for allocation
                  </span>
                </div>

                <div className="p-gutter-lg flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-md text-secondary-text uppercase">
                    Reserved Units
                  </span>
                  <span className="font-headline text-headline-lg-mobile lg:text-headline-lg text-on-surface font-mono tabular-nums">
                    {kpis.reserved}
                  </span>
                  <span className="font-body text-body-sm text-secondary-text">
                    Held for CONFIRMED patient requests
                  </span>
                </div>

                <div className="p-gutter-lg flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-md text-secondary-text uppercase">
                    Expiring (72h) / Expired
                  </span>
                  <div className="flex items-center gap-gutter-sm">
                    <span className="font-headline text-headline-lg-mobile lg:text-headline-lg text-warning font-mono tabular-nums">
                      {kpis.expiring72h}
                    </span>
                    <span className="font-mono text-mono-md text-error tabular-nums">
                      / {kpis.expiredUnits} exp units
                    </span>
                  </div>
                  <span className="font-body text-body-sm text-secondary-text">
                    Batches expiring soon &amp; expired units
                  </span>
                </div>

                <div className="p-gutter-lg flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-md text-secondary-text uppercase">
                    Open Requests
                  </span>
                  <span className="font-headline text-headline-lg-mobile lg:text-headline-lg text-primary font-mono tabular-nums">
                    {kpis.openRequests}
                  </span>
                  <span className="font-body text-body-sm text-secondary-text">
                    PENDING or UNDER_REVIEW requests
                  </span>
                </div>
              </div>
            )}
          </section>

          {isHospitalVerified && token ? (
            <>
              <section
                id="shortage"
                aria-labelledby="staff-shortage-heading"
                className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md"
              >
                <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                  <div>
                    <h2
                      id="staff-shortage-heading"
                      className="font-headline text-headline-sm text-on-surface"
                    >
                      Live Blood Shortage Intelligence
                    </h2>
                    <p className="font-body text-body-sm text-secondary-text">
                      Deterministic risk derived directly from your hospital&apos;s
                      current inventory, expiry exposure, and open patient requests.
                    </p>
                  </div>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => router.push("/shortage")}
                  >
                    Open Full Shortage Console
                  </Button>
                </div>

                {shortageItems.length === 0 ? (
                  <p className="font-body text-body-sm text-secondary-text">
                    No active blood-group shortage assessments yet. Add inventory or
                    receive patient requests to compute live risk.
                  </p>
                ) : (
                  <div className="overflow-x-auto border border-outline rounded-sm">
                    <table className="w-full text-left border-collapse">
                      <thead>
                        <tr className="bg-surface-container-low border-b border-outline font-label text-label-sm text-secondary-text uppercase">
                          <th className="py-2 px-3">Group / Comp</th>
                          <th className="py-2 px-3 text-right">Available</th>
                          <th className="py-2 px-3 text-right">Reserved</th>
                          <th className="py-2 px-3 text-right">Expired</th>
                          <th className="py-2 px-3 text-right">Open Demand</th>
                          <th className="py-2 px-3">Risk Level</th>
                          <th className="py-2 px-3">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-outline font-body text-body-sm">
                        {shortageItems.map((item) => (
                          <tr
                            key={`${item.hospital_id}-${item.blood_group}-${item.component}`}
                          >
                            <td className="py-2 px-3 font-medium text-on-surface whitespace-nowrap">
                              {item.blood_group} • {item.component}
                            </td>
                            <td className="py-2 px-3 text-right font-mono tabular-nums">
                              {item.available_units}
                            </td>
                            <td className="py-2 px-3 text-right font-mono tabular-nums">
                              {item.reserved_units}
                            </td>
                            <td className="py-2 px-3 text-right font-mono tabular-nums text-secondary-text">
                              {item.expired_units ?? 0}
                            </td>
                            <td className="py-2 px-3 text-right font-mono tabular-nums">
                              {item.outstanding_demand_units}
                            </td>
                            <td className="py-2 px-3">
                              <Badge
                                variant={
                                  item.risk_level === "HIGH"
                                    ? "error"
                                    : item.risk_level === "MODERATE"
                                    ? "warning"
                                    : item.risk_level === "LOW"
                                    ? "success"
                                    : "neutral"
                                }
                                dot
                              >
                                {item.risk_level}
                              </Badge>
                            </td>
                            <td className="py-2 px-3 text-secondary-text whitespace-nowrap">
                              {item.shortage_type}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              <InventorySection
                token={token}
                batches={batches}
                includeExpired={includeExpired}
                onIncludeExpiredChange={(v) => setIncludeExpired(v)}
                onRefresh={() => setReloadTick((t) => t + 1)}
                addModalOpen={addStockOpen}
                onCloseAddModal={() => setAddStockOpen(false)}
              />

              <RequestQueueSection
                token={token}
                requests={requests}
                statusFilter={requestStatusFilter}
                onStatusFilterChange={(s) => setRequestStatusFilter(s)}
                onRefreshAll={() => setReloadTick((t) => t + 1)}
              />

              <DonorOperationsSection
                token={token}
                donationModalOpen={donationModalOpen}
                onCloseDonationModal={() => setDonationModalOpen(false)}
              />
            </>
          ) : null}
        </>
      )}
    </WorkspaceShell>
  );
}

export default function HospitalStaffDashboardPage() {
  return (
    <ProtectedRoute allowedRoles={["HOSPITAL_STAFF"]} loginHref="/staff/login">
      <StaffDashboardContent />
    </ProtectedRoute>
  );
}
