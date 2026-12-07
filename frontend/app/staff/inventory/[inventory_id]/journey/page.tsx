"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import {
  AlertBanner,
  Badge,
  Button,
  EmptyState,
  ErrorState,
  LoadingState,
  ProtectedRoute,
  WorkspaceShell,
  type BadgeVariant,
  type WorkspaceNavItem,
} from "@/components";
import {
  ApiClientError,
  getInventoryJourney,
  type InventoryJourneyResponse,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

const COMPONENT_LABELS: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "Packed Red Blood Cells (PRBC)",
  PLATELETS: "Single Donor Platelets (SDP)",
  FFP: "Fresh Frozen Plasma (FFP)",
};

function statusVariant(status: string): BadgeVariant {
  switch (status) {
    case "VERIFIED":
    case "CONFIRMED":
    case "FULFILLED":
    case "CREATE":
    case "LINK_DONATION":
      return "success";
    case "REJECTED":
    case "CANCELLED":
    case "RELEASED":
    case "EXPIRE":
    case "ARCHIVE":
    case "RELEASE":
      return "error";
    case "PENDING":
    case "UNDER_REVIEW":
    case "ACTIVE":
    case "RESERVE":
    case "UPDATE":
    default:
      return "warning";
  }
}

function formatTimestamp(iso?: string | null): string {
  if (!iso) return "Timestamp unavailable";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(parsed);
}

function InventoryJourneyContent() {
  const params = useParams<{ inventory_id: string }>();
  const router = useRouter();
  const { user, token, logout } = useAuth();
  const isAdmin = user?.role === "ADMIN";

  const inventoryId = Number(params?.inventory_id);
  const isValidId = Number.isInteger(inventoryId) && inventoryId > 0;

  const [journey, setJourney] = useState<InventoryJourneyResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(isValidId);
  const [errorMessage, setErrorMessage] = useState<string | null>(
    isValidId ? null : "Invalid inventory batch identifier."
  );
  const [reloadTick, setReloadTick] = useState<number>(0);

  useEffect(() => {
    if (!token || !isValidId) return;
    const controller = new AbortController();

    getInventoryJourney(token, inventoryId, controller.signal)
      .then((res) => {
        setJourney(res);
        setErrorMessage(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (err instanceof ApiClientError && err.status === 401) {
          logout();
          router.replace("/staff/login");
          return;
        }
        const message =
          err instanceof ApiClientError
            ? err.status === 404
              ? "Inventory batch not found."
              : err.status === 403
                ? "You are not authorized to view this hospital's inventory journey."
                : err.message
            : "Unable to load inventory journey right now.";
        setErrorMessage(message);
        setJourney(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [token, inventoryId, isValidId, reloadTick, logout, router]);

  const totalAllocatedUnits = useMemo(() => {
    if (!journey) return 0;
    return journey.donation_contributions.reduce(
      (sum, c) => sum + c.units_allocated,
      0
    );
  }, [journey]);

  const navItems: WorkspaceNavItem[] = isAdmin
    ? [
        { label: "Shortage Intelligence", href: "/shortage" },
        { label: "Blood Radar", href: "/radar" },
        { label: "Account Security", href: "/account/security" },
      ]
    : [
        { label: "Staff Dashboard", href: "/staff/dashboard" },
        { label: "Shortage Intelligence", href: "/shortage" },
        { label: "Account Security", href: "/account/security" },
      ];

  const identityCard = (
    <div className="flex flex-col gap-gutter-xs">
      <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
        {journey ? journey.hospital.name : "Hospital Facility"}
      </span>
      <p className="font-headline text-title-md text-on-surface">
        {isValidId ? `BATCH-${inventoryId}` : "Inventory Batch"}
      </p>
      <p className="font-mono text-mono-sm text-secondary-text-on-bg">
        {journey
          ? `${journey.hospital.city} • ${journey.hospital.pincode}`
          : "Batch Traceability"}
      </p>
    </div>
  );

  const sidebarFooter = (
    <div className="flex flex-col gap-gutter-sm">
      <div className="flex flex-col gap-gutter-xs">
        <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
          {isAdmin ? "Administrator" : "Authorized Staff"}
        </span>
        <p className="font-label text-label-lg text-on-surface">
          {user?.full_name ?? "User"}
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
      title={isValidId ? `Inventory Journey • BATCH-${inventoryId}` : "Inventory Journey"}
      subtitle="Batch-level donation lineage, immutable audit events, and reservation traceability."
      badgeText={journey?.is_archived ? "Archived" : "Active Batch"}
      identityCard={identityCard}
      sidebarFooter={sidebarFooter}
      navItems={navItems}
      headerActions={
        <Link
          href="/staff/dashboard"
          className="font-label text-label-md text-primary hover:text-primary-dark whitespace-nowrap"
        >
          Back to Dashboard
        </Link>
      }
    >
      {loading ? (
        <LoadingState message="Loading inventory batch journey..." rows={4} />
      ) : errorMessage || !journey ? (
        <ErrorState
          title="Could not load inventory journey"
          message={errorMessage ?? "Inventory batch journey unavailable."}
          onRetry={
            isValidId
              ? () => {
                  setLoading(true);
                  setErrorMessage(null);
                  setReloadTick((t) => t + 1);
                }
              : undefined
          }
        />
      ) : (
        <div className="flex flex-col gap-gutter-lg">
          {/* Batch Overview */}
          <section className="bg-surface border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
            <div className="flex flex-wrap items-start justify-between gap-2 border-b border-outline pb-gutter-sm">
              <div className="flex flex-col gap-1">
                <h2 className="font-headline text-title-md text-on-surface">
                  {journey.blood_group} •{" "}
                  {COMPONENT_LABELS[journey.component] ?? journey.component}
                </h2>
                <p className="font-body text-body-sm text-secondary-text">
                  {journey.hospital.name} • {journey.hospital.city},{" "}
                  {journey.hospital.state} ({journey.hospital.pincode})
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={journey.is_archived ? "neutral" : "success"} dot>
                  {journey.is_archived ? "Archived" : "Active"}
                </Badge>
                <Badge variant="neutral">
                  Expires {formatTimestamp(journey.expires_at)}
                </Badge>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-gutter-sm">
              <div className="bg-surface-container-low border border-outline rounded-sm p-3">
                <span className="font-label text-label-sm text-secondary-text uppercase block">
                  Available Units
                </span>
                <span className="font-headline text-title-md text-primary tabular-nums">
                  {journey.available_units}
                </span>
              </div>
              <div className="bg-surface-container-low border border-outline rounded-sm p-3">
                <span className="font-label text-label-sm text-secondary-text uppercase block">
                  Total Units
                </span>
                <span className="font-headline text-title-md text-on-surface tabular-nums">
                  {journey.units_total}
                </span>
              </div>
              <div className="bg-surface-container-low border border-outline rounded-sm p-3">
                <span className="font-label text-label-sm text-secondary-text uppercase block">
                  Reserved Units
                </span>
                <span className="font-headline text-title-md text-on-surface tabular-nums">
                  {journey.units_reserved}
                </span>
              </div>
              <div className="bg-surface-container-low border border-outline rounded-sm p-3">
                <span className="font-label text-label-sm text-secondary-text uppercase block">
                  Expired Units
                </span>
                <span className="font-headline text-title-md text-on-surface tabular-nums">
                  {journey.units_expired}
                </span>
              </div>
            </div>

            <div className="flex flex-wrap gap-gutter-md text-body-sm font-body text-secondary-text">
              <span>Created: {formatTimestamp(journey.created_at)}</span>
              <span>Last Updated: {formatTimestamp(journey.updated_at)}</span>
            </div>
          </section>

          {/* Donation Contributions */}
          <section
            aria-labelledby="donation-contrib-heading"
            className="bg-surface border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2
                id="donation-contrib-heading"
                className="font-headline text-title-md text-on-surface"
              >
                Linked Donation Contributions
              </h2>
              {journey.has_donation_lineage ? (
                <Badge variant="success">
                  Total Contributed: {totalAllocatedUnits}u (Lineage Only)
                </Badge>
              ) : null}
            </div>

            <AlertBanner variant="info" title="Accounting Distinction">
              Donation allocations record historical batch-level contributions
              and do not represent current available stock.
            </AlertBanner>

            {!journey.has_donation_lineage ||
            journey.donation_contributions.length === 0 ? (
              <EmptyState
                title="Donation contribution history is not available for this inventory batch."
                description="This unlinked batch retains its verified hospital stock status, but no donation-to-batch lineage records exist."
              />
            ) : (
              <div className="overflow-x-auto border border-outline rounded-sm">
                <table className="w-full border-collapse text-left">
                  <thead>
                    <tr className="bg-surface-container-low border-b border-outline">
                      <th className="px-3 py-2 font-label text-label-sm text-secondary-text-on-bg uppercase">
                        Donation Ref
                      </th>
                      <th className="px-3 py-2 font-label text-label-sm text-secondary-text-on-bg uppercase">
                        Status
                      </th>
                      <th className="px-3 py-2 font-label text-label-sm text-secondary-text-on-bg uppercase text-right">
                        Allocated
                      </th>
                      <th className="px-3 py-2 font-label text-label-sm text-secondary-text-on-bg uppercase">
                        Donated At
                      </th>
                      <th className="px-3 py-2 font-label text-label-sm text-secondary-text-on-bg uppercase">
                        Verified At
                      </th>
                      <th className="px-3 py-2 font-label text-label-sm text-secondary-text-on-bg uppercase">
                        Allocated At
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-outline">
                    {journey.donation_contributions.map((c) => (
                      <tr key={c.allocation_id}>
                        <td className="px-3 py-2 font-mono text-mono-sm text-on-surface">
                          DON-{c.donation_id}
                        </td>
                        <td className="px-3 py-2">
                          <Badge variant={statusVariant(c.verification_status)}>
                            {c.verification_status}
                          </Badge>
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-mono-sm text-on-surface tabular-nums">
                          {c.units_allocated}u
                        </td>
                        <td className="px-3 py-2 font-mono text-mono-sm text-secondary-text whitespace-nowrap">
                          {formatTimestamp(c.donation_date)}
                        </td>
                        <td className="px-3 py-2 font-mono text-mono-sm text-secondary-text whitespace-nowrap">
                          {c.verified_at
                            ? formatTimestamp(c.verified_at)
                            : "Unavailable"}
                        </td>
                        <td className="px-3 py-2 font-mono text-mono-sm text-secondary-text whitespace-nowrap">
                          {formatTimestamp(c.allocated_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Inventory Audit Timeline */}
          <section
            aria-labelledby="audit-timeline-heading"
            className="bg-surface border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md"
          >
            <h2
              id="audit-timeline-heading"
              className="font-headline text-title-md text-on-surface"
            >
              Inventory Event Timeline ({journey.audit_events.length})
            </h2>

            {journey.audit_events.length === 0 ? (
              <EmptyState
                title="No audit events recorded"
                description="No inventory audit history entries exist for this batch."
              />
            ) : (
              <ol className="divide-y divide-outline border border-outline rounded-sm">
                {journey.audit_events.map((ev) => (
                  <li
                    key={ev.id}
                    className="p-gutter-md flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                  >
                    <div className="flex flex-col gap-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={statusVariant(ev.action)}>
                          {ev.action}
                        </Badge>
                        <span className="font-mono text-mono-sm text-on-surface">
                          Total {ev.units_total_after}u • Reserved{" "}
                          {ev.units_reserved_after}u • Expired{" "}
                          {ev.units_expired_after}u
                        </span>
                        {ev.reference_request_id ? (
                          <Link
                            href={`/request/${ev.reference_request_id}/journey`}
                            className="font-mono text-mono-sm text-primary hover:underline"
                          >
                            REQ-{ev.reference_request_id}
                          </Link>
                        ) : null}
                      </div>
                      <p className="font-body text-body-sm text-secondary-text">
                        {ev.reason || "No reason recorded."}
                        {ev.actor_id ? ` • Actor #${ev.actor_id}` : " • System"}
                      </p>
                    </div>
                    <span className="font-mono text-mono-sm text-secondary-text tabular-nums whitespace-nowrap">
                      {formatTimestamp(ev.created_at)}
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </section>

          {/* Related Requests */}
          <section
            aria-labelledby="related-requests-heading"
            className="bg-surface border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md"
          >
            <h2
              id="related-requests-heading"
              className="font-headline text-title-md text-on-surface"
            >
              Related Blood Requests ({journey.reservations.length})
            </h2>

            {journey.reservations.length === 0 ? (
              <EmptyState
                title="No reservations linked to this batch"
                description="No patient blood requests have reserved stock from this batch."
              />
            ) : (
              <div className="divide-y divide-outline border border-outline rounded-sm">
                {journey.reservations.map((r) => (
                  <div
                    key={r.reservation_id}
                    className="px-gutter-md py-3 flex flex-wrap items-center justify-between gap-2"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        href={`/request/${r.request_id}/journey`}
                        className="font-mono text-mono-md text-primary hover:underline"
                      >
                        REQ-{r.request_id}
                      </Link>
                      <Badge variant={statusVariant(r.reservation_status)}>
                        {r.reservation_status}
                      </Badge>
                      <span className="font-body text-body-sm text-on-surface">
                        {r.units_reserved}u reserved • Request: {r.request_status} (
                        {r.urgency})
                      </span>
                    </div>
                    <span className="font-mono text-mono-sm text-secondary-text">
                      Reserved {formatTimestamp(r.reserved_at)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </WorkspaceShell>
  );
}

export default function InventoryJourneyPage() {
  return (
    <ProtectedRoute
      allowedRoles={["HOSPITAL_STAFF", "ADMIN"]}
      loginHref="/staff/login"
    >
      <InventoryJourneyContent />
    </ProtectedRoute>
  );
}
