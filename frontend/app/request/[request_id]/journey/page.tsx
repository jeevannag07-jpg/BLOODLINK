"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AlertBanner,
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  ProtectedRoute,
  TaskFlowHeader,
  type BadgeVariant,
} from "@/components";
import {
  ApiClientError,
  getRequestJourney,
  type RequestJourneyResponse,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

const COMPONENT_LABELS: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "Packed Red Blood Cells (PRBC)",
  PLATELETS: "Single Donor Platelets (SDP)",
  FFP: "Fresh Frozen Plasma (FFP)",
};

const STAGE_LABELS: Record<string, string> = {
  PENDING: "Request Submitted",
  UNDER_REVIEW: "Hospital Review",
  CONFIRMED: "Inventory Reserved",
  FULFILLED: "Blood Fulfilled",
  CANCELLED: "Request Cancelled",
  REJECTED: "Request Rejected",
};

function statusVariant(status: string): BadgeVariant {
  switch (status) {
    case "CONFIRMED":
    case "FULFILLED":
    case "VERIFIED":
      return "success";
    case "REJECTED":
    case "CANCELLED":
    case "RELEASED":
      return "error";
    case "PENDING":
    case "UNDER_REVIEW":
    case "ACTIVE":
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

function RequestJourneyContent() {
  const params = useParams<{ request_id: string }>();
  const router = useRouter();
  const { user, token, logout } = useAuth();

  const requestId = Number(params?.request_id);
  const isValidId = Number.isInteger(requestId) && requestId > 0;

  const [journey, setJourney] = useState<RequestJourneyResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(isValidId);
  const [errorMessage, setErrorMessage] = useState<string | null>(
    isValidId ? null : "Invalid blood request identifier."
  );
  const [reloadTick, setReloadTick] = useState<number>(0);

  useEffect(() => {
    if (!token || !isValidId) return;
    const controller = new AbortController();

    getRequestJourney(token, requestId, controller.signal)
      .then((res) => {
        setJourney(res);
        setErrorMessage(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (err instanceof ApiClientError && err.status === 401) {
          logout();
          router.replace("/login");
          return;
        }
        const message =
          err instanceof ApiClientError
            ? err.status === 404
              ? "Blood request not found."
              : err.status === 403
                ? "You do not have permission to view this blood request journey."
                : err.message
            : "Unable to load blood journey right now.";
        setErrorMessage(message);
        setJourney(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [token, requestId, isValidId, reloadTick, logout, router]);

  const backHref =
    user?.role === "HOSPITAL_STAFF" || user?.role === "ADMIN"
      ? "/staff/dashboard"
      : `/requests/${isValidId ? requestId : ""}`;
  const backLabel =
    user?.role === "HOSPITAL_STAFF" || user?.role === "ADMIN"
      ? "Staff Dashboard"
      : "Request Details";

  return (
    <div className="min-h-screen flex flex-col bg-background text-on-background">
      <TaskFlowHeader
        backHref={backHref}
        backLabel={backLabel}
        rightSlot={
          <Link
            href="/requests"
            className="font-label text-label-md text-secondary-text hover:text-on-surface whitespace-nowrap"
          >
            My Requests
          </Link>
        }
      />

      <main className="flex-1 max-w-5xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg flex flex-col gap-gutter-lg">
        {loading ? (
          <LoadingState message="Loading blood request journey..." rows={4} />
        ) : errorMessage || !journey ? (
          <ErrorState
            title="Could not load blood journey"
            message={errorMessage ?? "Blood request journey unavailable."}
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
          <>
            {/* Request & Hospital Overview */}
            <section className="bg-surface border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
              <div className="flex flex-wrap items-start justify-between gap-gutter-sm border-b border-outline pb-gutter-md">
                <div className="flex flex-col gap-1">
                  <span className="font-label text-label-sm text-primary uppercase">
                    Blood Journey Traceability • REQ-{journey.request_id}
                  </span>
                  <h1 className="font-headline text-headline-md text-on-surface">
                    {journey.blood_group} •{" "}
                    {COMPONENT_LABELS[journey.component] ?? journey.component}
                  </h1>
                  <p className="font-body text-body-sm text-secondary-text">
                    {journey.hospital.name} • {journey.hospital.city},{" "}
                    {journey.hospital.state} ({journey.hospital.pincode})
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant={statusVariant(journey.status)} dot>
                    {journey.status}
                  </Badge>
                  {journey.hospital.is_verified ? (
                    <Badge variant="success">Verified Hospital</Badge>
                  ) : null}
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-gutter-sm">
                <div className="bg-surface-container-low border border-outline rounded-sm p-3">
                  <span className="font-label text-label-sm text-secondary-text uppercase block">
                    Requested Quantity
                  </span>
                  <span className="font-headline text-title-md text-primary tabular-nums">
                    {journey.units_requested}{" "}
                    {journey.units_requested === 1 ? "unit" : "units"}
                  </span>
                </div>
                <div className="bg-surface-container-low border border-outline rounded-sm p-3">
                  <span className="font-label text-label-sm text-secondary-text uppercase block">
                    Urgency
                  </span>
                  <span className="font-headline text-title-md text-on-surface">
                    {journey.urgency}
                  </span>
                </div>
                <div className="bg-surface-container-low border border-outline rounded-sm p-3">
                  <span className="font-label text-label-sm text-secondary-text uppercase block">
                    Submitted
                  </span>
                  <span className="font-mono text-mono-sm text-on-surface">
                    {formatTimestamp(journey.created_at)}
                  </span>
                </div>
                <div className="bg-surface-container-low border border-outline rounded-sm p-3">
                  <span className="font-label text-label-sm text-secondary-text uppercase block">
                    Required By
                  </span>
                  <span className="font-mono text-mono-sm text-on-surface">
                    {formatTimestamp(journey.required_by)}
                  </span>
                </div>
              </div>

              <AlertBanner variant="info" title="Batch-Level Lineage Notice">
                {journey.lineage_note}
              </AlertBanner>
            </section>

            {/* Chronological Request Status Timeline */}
            <section
              aria-labelledby="journey-timeline-heading"
              className="bg-surface border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md"
            >
              <h2
                id="journey-timeline-heading"
                className="font-headline text-title-md text-on-surface"
              >
                Request Lifecycle Timeline
              </h2>

              {journey.status_history.length === 0 ? (
                <EmptyState
                  title="Status history unavailable"
                  description="No recorded status transition events were found for this request."
                />
              ) : (
                <ol className="divide-y divide-outline border border-outline rounded-sm">
                  {journey.status_history.map((ev) => (
                    <li
                      key={ev.id}
                      className="p-gutter-md flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                    >
                      <div className="flex flex-col gap-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant={statusVariant(ev.to_status)} dot>
                            {STAGE_LABELS[ev.to_status] ?? ev.to_status}
                          </Badge>
                          {ev.from_status ? (
                            <span className="font-mono text-mono-sm text-secondary-text">
                              from {ev.from_status}
                            </span>
                          ) : null}
                        </div>
                        {ev.reason ? (
                          <p className="font-body text-body-sm text-on-surface">
                            {ev.reason}
                          </p>
                        ) : null}
                      </div>
                      <span className="font-mono text-mono-sm text-secondary-text tabular-nums whitespace-nowrap">
                        {formatTimestamp(ev.created_at)}
                      </span>
                    </li>
                  ))}
                </ol>
              )}
            </section>

            {/* Inventory Reservations & Donation Contributions */}
            <section
              aria-labelledby="reservations-journey-heading"
              className="bg-surface border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md"
            >
              <h2
                id="reservations-journey-heading"
                className="font-headline text-title-md text-on-surface"
              >
                Reserved Inventory Batches &amp; Donation Lineage
              </h2>

              {journey.reservations.length === 0 ? (
                <EmptyState
                  title="No inventory reservations recorded"
                  description="Units have not been reserved from hospital inventory for this request yet."
                />
              ) : (
                <div className="flex flex-col gap-gutter-md">
                  {journey.reservations.map((res) => (
                    <article
                      key={res.reservation_id}
                      className="border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-md"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-outline pb-gutter-sm">
                        <div className="flex flex-col gap-0.5">
                          <span className="font-headline text-title-sm text-on-surface">
                            Batch BATCH-{res.inventory_id} • {res.blood_group} (
                            {COMPONENT_LABELS[res.component] ?? res.component})
                          </span>
                          <span className="font-body text-body-sm text-secondary-text">
                            Reserved: {res.units_reserved}{" "}
                            {res.units_reserved === 1 ? "unit" : "units"} • Batch
                            Expires {formatTimestamp(res.batch_expires_at)}
                          </span>
                        </div>
                        <Badge variant={statusVariant(res.reservation_status)} dot>
                          {res.reservation_status}
                        </Badge>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-sm text-body-sm font-body">
                        <div className="bg-surface-container-low border border-outline rounded-sm p-2.5">
                          <span className="font-label text-label-sm text-secondary-text block">
                            Reserved At
                          </span>
                          <span className="font-mono text-mono-sm text-on-surface">
                            {formatTimestamp(res.reserved_at)}
                          </span>
                        </div>
                        <div className="bg-surface-container-low border border-outline rounded-sm p-2.5">
                          <span className="font-label text-label-sm text-secondary-text block">
                            Fulfilled At
                          </span>
                          <span className="font-mono text-mono-sm text-on-surface">
                            {res.fulfilled_at
                              ? formatTimestamp(res.fulfilled_at)
                              : "Not fulfilled"}
                          </span>
                        </div>
                        <div className="bg-surface-container-low border border-outline rounded-sm p-2.5">
                          <span className="font-label text-label-sm text-secondary-text block">
                            Released At
                          </span>
                          <span className="font-mono text-mono-sm text-on-surface">
                            {res.released_at
                              ? formatTimestamp(res.released_at)
                              : "Not released"}
                          </span>
                        </div>
                      </div>

                      {/* Donation Contributions */}
                      <div className="flex flex-col gap-2">
                        <h3 className="font-label text-label-sm text-secondary-text-on-bg uppercase">
                          Contributing Donations (
                          {res.donation_contributions.length})
                        </h3>

                        {!res.has_donation_lineage ||
                        res.donation_contributions.length === 0 ? (
                          <div className="bg-surface-container-low border border-outline rounded-sm p-3 text-body-sm font-body text-secondary-text">
                            <p className="text-on-surface font-label text-label-md">
                              Donation contribution history is not available for
                              this inventory batch.
                            </p>
                            <p className="mt-1">
                              This does not mean the blood lacks clinical or
                              hospital verification; it indicates batch-level
                              donation linkage was not recorded when this stock
                              was entered.
                            </p>
                          </div>
                        ) : (
                          <>
                            <p className="font-body text-body-sm text-secondary-text">
                              {res.donation_lineage_note}
                            </p>
                            <div className="divide-y divide-outline border border-outline rounded-sm">
                              {res.donation_contributions.map((c) => (
                                <div
                                  key={c.allocation_id}
                                  className="px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-body-sm font-body"
                                >
                                  <div className="flex flex-wrap items-center gap-2">
                                    <Badge
                                      variant={statusVariant(c.verification_status)}
                                    >
                                      {c.verification_status}
                                    </Badge>
                                    <span className="text-on-surface">
                                      {c.units_allocated}{" "}
                                      {c.units_allocated === 1 ? "unit" : "units"}{" "}
                                      allocated ({c.blood_group})
                                    </span>
                                  </div>
                                  <div className="font-mono text-mono-sm text-secondary-text flex flex-wrap gap-3">
                                    <span>
                                      Verified:{" "}
                                      {c.verified_at
                                        ? formatTimestamp(c.verified_at)
                                        : "Unavailable"}
                                    </span>
                                    <span>
                                      Allocated: {formatTimestamp(c.allocated_at)}
                                    </span>
                                  </div>
                                </div>
                              ))}
                            </div>
                          </>
                        )}
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}

export default function RequestJourneyPage() {
  return (
    <ProtectedRoute
      allowedRoles={["PATIENT", "HOSPITAL_STAFF", "ADMIN"]}
      loginHref="/login"
    >
      <RequestJourneyContent />
    </ProtectedRoute>
  );
}
