"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AlertBanner,
  Badge,
  ErrorState,
  LoadingState,
  ProtectedRoute,
  TaskFlowHeader,
  type BadgeVariant,
} from "@/components";
import { CheckCircleIcon, InfoIcon } from "@/components/ui/Icons";
import {
  ApiClientError,
  getBloodRequestDetail,
  getHospitalById,
  type BloodRequestDetailResponse,
  type HospitalPublicResponse,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

const COMPONENT_LABELS: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "Packed Red Blood Cells (PRBC)",
  PLATELETS: "Single Donor Platelets (SDP)",
  FFP: "Fresh Frozen Plasma (FFP)",
};

const COMPONENT_SHORT: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "PRBC",
  PLATELETS: "Platelets",
  FFP: "FFP",
};

function statusBadgeVariant(status: string): BadgeVariant {
  switch (status) {
    case "CONFIRMED":
    case "FULFILLED":
      return "success";
    case "REJECTED":
    case "CANCELLED":
      return "error";
    case "PENDING":
    case "UNDER_REVIEW":
    default:
      return "warning";
  }
}

function statusHeading(status: string): { title: string; subtitle: string } {
  switch (status) {
    case "UNDER_REVIEW":
      return {
        title: "Blood Request Under Review",
        subtitle:
          "Hospital blood-bank staff are reviewing stock and clinical details. No units are reserved yet.",
      };
    case "CONFIRMED":
      return {
        title: "Blood Reservation Confirmed",
        subtitle:
          "Hospital staff have reserved units for this request. Cross-matching and release remain subject to facility verification.",
      };
    case "FULFILLED":
      return {
        title: "Blood Request Fulfilled",
        subtitle:
          "Reserved units have been issued by the hospital blood bank.",
      };
    case "REJECTED":
      return {
        title: "Blood Request Rejected",
        subtitle:
          "The hospital blood bank could not fulfil this request. You may search other verified facilities.",
      };
    case "CANCELLED":
      return {
        title: "Blood Request Cancelled",
        subtitle: "This request has been cancelled and any reservations released.",
      };
    case "PENDING":
    default:
      return {
        title: "Blood Request Submitted",
        subtitle:
          "Your request is PENDING hospital review. Submitting a request does not reserve blood stock.",
      };
  }
}

function formatTimestamp(isoString: string): string {
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) {
    return isoString;
  }
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(parsed);
}

function RequestDetailContent() {
  const params = useParams<{ id: string }>();
  const { token } = useAuth();

  const requestId = Number(params?.id);
  const isValidId = Number.isInteger(requestId) && requestId > 0;

  const [detail, setDetail] = useState<BloodRequestDetailResponse | null>(null);
  const [hospital, setHospital] = useState<HospitalPublicResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(isValidId);
  const [errorMessage, setErrorMessage] = useState<string | null>(
    isValidId ? null : "Invalid blood request ID."
  );
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    if (!token || !isValidId) {
      return;
    }

    const controller = new AbortController();

    getBloodRequestDetail(token, requestId, controller.signal)
      .then((reqData) => {
        setDetail(reqData);
        setErrorMessage(null);
        return getHospitalById(reqData.hospital_id, controller.signal).catch(
          () => null
        );
      })
      .then((hosp) => {
        if (hosp) setHospital(hosp);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        const message =
          err instanceof ApiClientError
            ? err.message
            : "Unable to load blood request details.";
        setErrorMessage(message);
        setDetail(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [token, requestId, isValidId, reloadTick]);

  const heading = statusHeading(detail?.status ?? "PENDING");
  const sortedHistory = detail
    ? [...detail.status_history].sort(
        (a, b) =>
          new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
      )
    : [];

  return (
    <div className="min-h-screen flex flex-col bg-background text-on-background">
      <TaskFlowHeader
        backHref="/requests"
        backLabel="My Requests"
        rightSlot={
          <div className="flex items-center gap-gutter-md">
            {isValidId ? (
              <Link
                href={`/request/${requestId}/journey`}
                className="font-label text-label-md text-primary hover:text-primary-dark whitespace-nowrap"
              >
                Blood Journey
              </Link>
            ) : null}
            <Link
              href="/search"
              className="font-label text-label-md text-secondary-text hover:text-on-surface whitespace-nowrap"
            >
              Find Blood
            </Link>
          </div>
        }
      />

      <main className="flex-1 max-w-5xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg flex flex-col gap-gutter-lg">
        {loading ? (
          <LoadingState message="Loading blood request status..." rows={4} />
        ) : errorMessage || !detail ? (
          <ErrorState
            title="Could not load blood request"
            message={errorMessage ?? "Blood request not found."}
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
            {/* Confirmation & Summary Banner */}
            <section className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
              <div className="flex flex-wrap items-start justify-between gap-gutter-md border-b border-outline pb-gutter-md">
                <div className="flex items-start gap-gutter-md">
                  {detail.status === "CONFIRMED" ||
                  detail.status === "FULFILLED" ? (
                    <CheckCircleIcon className="w-6 h-6 text-success mt-0.5 shrink-0" />
                  ) : (
                    <InfoIcon className="w-6 h-6 text-primary mt-0.5 shrink-0" />
                  )}
                  <div className="flex flex-col gap-gutter-xs">
                    <h1 className="font-headline text-headline-md text-on-surface">
                      {heading.title}
                    </h1>
                    <p className="font-body text-body-md text-secondary-text">
                      {heading.subtitle}
                    </p>
                  </div>
                </div>

                <div className="flex flex-col items-start sm:items-end gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text uppercase">
                    Request Reference
                  </span>
                  <span className="font-mono text-mono-md text-on-surface bg-surface-container-low px-gutter-sm py-1 border border-outline rounded-sm tabular-nums">
                    REQ-{detail.id}
                  </span>
                </div>
              </div>

              {/* 5-Column Request Summary Grid */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-gutter-md">
                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text uppercase">
                    Target Hospital
                  </span>
                  <span className="font-label text-label-lg text-on-surface">
                    {hospital ? hospital.name : `Hospital #${detail.hospital_id}`}
                  </span>
                  <span className="font-mono text-mono-sm text-secondary-text tabular-nums">
                    {hospital
                      ? `${hospital.city} • ${hospital.pincode}`
                      : detail.patient_location}
                  </span>
                </div>

                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text uppercase whitespace-nowrap">
                    Group &amp; Component
                  </span>
                  <span className="font-headline text-title-md text-primary">
                    {detail.blood_group} •{" "}
                    {COMPONENT_SHORT[detail.component] ?? detail.component}
                  </span>
                  <span className="font-body text-body-sm text-secondary-text">
                    {COMPONENT_LABELS[detail.component] ?? detail.component}
                  </span>
                </div>

                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text uppercase">
                    Requested Units
                  </span>
                  <span className="font-mono text-mono-md text-on-surface tabular-nums">
                    {detail.units_requested}{" "}
                    {detail.units_requested === 1 ? "unit" : "units"}
                  </span>
                  <span className="font-label text-label-sm text-secondary-text">
                    Urgency: {detail.urgency}
                  </span>
                </div>

                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text uppercase">
                    Submitted / Required By
                  </span>
                  <span className="font-mono text-mono-sm text-on-surface tabular-nums">
                    {formatTimestamp(detail.created_at)}
                  </span>
                  <span className="font-mono text-mono-sm text-secondary-text tabular-nums">
                    Due: {formatTimestamp(detail.required_by)}
                  </span>
                </div>

                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text uppercase">
                    Current Status
                  </span>
                  <Badge variant={statusBadgeVariant(detail.status)} dot>
                    {detail.status}
                  </Badge>
                </div>
              </div>

              {detail.additional_notes ? (
                <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text uppercase">
                    Patient Notes
                  </span>
                  <p className="font-body text-body-sm text-on-surface">
                    {detail.additional_notes}
                  </p>
                </div>
              ) : null}

              {detail.review_notes ? (
                <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text uppercase">
                    Hospital Review Notes
                  </span>
                  <p className="font-body text-body-sm text-on-surface">
                    {detail.review_notes}
                  </p>
                </div>
              ) : null}

              <AlertBanner variant="info" title="Clinical Safeguard:">
                A PENDING or UNDER_REVIEW request does not reserve hospital
                stock. Units are reserved only when hospital staff transition
                the request to CONFIRMED after verifying stock and performing
                cross-matching.
              </AlertBanner>
            </section>

            {/* Reservations (Only shown when real reservations exist) */}
            {detail.reservations.length > 0 ? (
              <section className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
                <h2 className="font-headline text-headline-sm text-on-surface">
                  Inventory Reservations
                </h2>
                <div className="divide-y divide-outline border border-outline rounded-sm">
                  {detail.reservations.map((res) => (
                    <div
                      key={res.id}
                      className="px-gutter-md py-gutter-sm flex flex-wrap items-center justify-between gap-gutter-sm"
                    >
                      <span className="font-mono text-mono-sm text-on-surface tabular-nums">
                        Batch #{res.inventory_id} • {res.units_reserved}{" "}
                        {res.units_reserved === 1 ? "unit" : "units"} reserved
                      </span>
                      <div className="flex items-center gap-gutter-sm">
                        <Badge
                          variant={
                            res.status === "RELEASED" ? "neutral" : "success"
                          }
                          dot
                        >
                          {res.status}
                        </Badge>
                        <span className="font-mono text-mono-sm text-secondary-text tabular-nums">
                          {formatTimestamp(res.created_at)}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            ) : null}

            {/* Chronological Status History */}
            <section className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-lg">
              <div className="border-b border-outline pb-gutter-md">
                <h2 className="font-headline text-headline-sm text-on-surface">
                  Request Status &amp; Timeline
                </h2>
                <p className="font-body text-body-sm text-secondary-text">
                  Recorded status transitions from the hospital blood bank
                  audit trail.
                </p>
              </div>

              {sortedHistory.length === 0 ? (
                <p className="font-body text-body-sm text-secondary-text">
                  No status history entries recorded yet.
                </p>
              ) : (
                <ol className="flex flex-col divide-y divide-outline border border-outline rounded-sm">
                  {sortedHistory.map((ev, index) => {
                    const dotColor =
                      ev.to_status === "REJECTED" || ev.to_status === "CANCELLED"
                        ? "bg-error"
                        : ev.to_status === "CONFIRMED" ||
                          ev.to_status === "FULFILLED"
                        ? "bg-success"
                        : index === 0
                        ? "bg-primary"
                        : "bg-warning";

                    return (
                      <li
                        key={ev.id}
                        className="p-gutter-md flex flex-col sm:flex-row sm:items-start justify-between gap-gutter-sm bg-surface"
                      >
                        <div className="flex items-start gap-gutter-md">
                          <span
                            className={[
                              "w-2.5 h-2.5 rounded-full mt-1.5 shrink-0",
                              dotColor,
                            ].join(" ")}
                            aria-hidden="true"
                          />
                          <div className="flex flex-col gap-gutter-xs">
                            <div className="flex flex-wrap items-center gap-gutter-sm">
                              <span className="font-headline text-title-md text-on-surface">
                                {ev.to_status}
                              </span>
                              {ev.from_status ? (
                                <span className="font-mono text-mono-sm text-secondary-text">
                                  from {ev.from_status}
                                </span>
                              ) : null}
                            </div>
                            {ev.reason ? (
                              <p className="font-body text-body-md text-on-surface">
                                {ev.reason}
                              </p>
                            ) : null}
                          </div>
                        </div>
                        <span className="font-mono text-mono-sm text-secondary-text tabular-nums whitespace-nowrap">
                          {formatTimestamp(ev.created_at)}
                        </span>
                      </li>
                    );
                  })}
                </ol>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}

export default function RequestDetailPage() {
  return (
    <ProtectedRoute allowedRoles={["PATIENT"]} loginHref="/login">
      <RequestDetailContent />
    </ProtectedRoute>
  );
}
