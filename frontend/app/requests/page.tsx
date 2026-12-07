"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertBanner,
  Badge,
  Button,
  ButtonLink,
  DataTable,
  EmptyState,
  ErrorState,
  LoadingState,
  ProtectedRoute,
  TaskFlowHeader,
  type BadgeVariant,
  type DataTableColumn,
} from "@/components";
import {
  ApiClientError,
  listMyRequests,
  type BloodRequestResponse,
  type PaginatedResponse,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

const PAGE_SIZE = 20;

const COMPONENT_SHORT: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "PRBC",
  PLATELETS: "Platelets",
  FFP: "FFP",
};

function statusVariant(status: string): BadgeVariant {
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

function formatDate(isoString: string): string {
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

function MyRequestsContent() {
  const { token } = useAuth();

  const [skip, setSkip] = useState(0);
  const [data, setData] =
    useState<PaginatedResponse<BloodRequestResponse> | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();

    listMyRequests(token, { skip, limit: PAGE_SIZE }, controller.signal)
      .then((res) => {
        setData(res);
        setErrorMessage(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        const message =
          err instanceof ApiClientError
            ? err.message
            : "Unable to load your blood requests.";
        setErrorMessage(message);
        setData(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [token, skip, reloadTick]);

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const hasPrev = skip > 0;
  const hasNext = skip + PAGE_SIZE < total;

  const columns: DataTableColumn<BloodRequestResponse>[] = [
    {
      key: "id",
      header: "Request ID",
      className: "font-mono text-mono-md text-on-surface tabular-nums whitespace-nowrap",
      render: (r) => `REQ-${r.id}`,
    },
    {
      key: "group",
      header: "Group / Comp",
      className: "whitespace-nowrap",
      render: (r) => (
        <span>
          <span className="font-headline text-title-md text-primary">
            {r.blood_group}
          </span>{" "}
          <span className="font-body text-body-sm text-secondary-text">
            {COMPONENT_SHORT[r.component] ?? r.component}
          </span>
        </span>
      ),
    },
    {
      key: "units",
      header: "Units",
      align: "right",
      className: "font-mono text-mono-md text-on-surface tabular-nums whitespace-nowrap",
      render: (r) =>
        `${r.units_requested} ${r.units_requested === 1 ? "unit" : "units"}`,
    },
    {
      key: "urgency",
      header: "Urgency",
      className: "font-label text-label-md text-on-surface whitespace-nowrap",
      render: (r) => r.urgency,
    },
    {
      key: "location",
      header: "Patient Location",
      render: (r) => (
        <span className="font-body text-body-sm text-on-surface">
          {r.patient_location}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      className: "whitespace-nowrap",
      render: (r) => (
        <Badge variant={statusVariant(r.status)} dot>
          {r.status}
        </Badge>
      ),
    },
    {
      key: "created",
      header: "Submitted",
      className: "font-mono text-mono-sm text-secondary-text tabular-nums whitespace-nowrap",
      render: (r) => formatDate(r.created_at),
    },
    {
      key: "action",
      header: "Tracking",
      align: "right",
      className: "whitespace-nowrap",
      render: (r) => (
        <Link
          href={`/requests/${r.id}`}
          className="font-label text-label-md text-primary hover:text-primary-dark"
        >
          View Timeline
        </Link>
      ),
    },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-background text-on-background">
      <TaskFlowHeader
        backHref="/search"
        backLabel="Find Blood"
        rightSlot={
          <ButtonLink href="/request" variant="primary" size="sm">
            New Blood Request
          </ButtonLink>
        }
      />

      <main className="flex-1 max-w-5xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg flex flex-col gap-gutter-lg">
        <div className="flex flex-wrap items-end justify-between gap-gutter-md border-b border-outline pb-gutter-md">
          <div className="flex flex-col gap-gutter-xs">
            <h1 className="font-headline text-headline-lg-mobile lg:text-headline-lg text-on-surface">
              My Blood Requests
            </h1>
            <p className="font-body text-body-md text-secondary-text-on-bg">
              Track hospital review and reservation status for requests you have
              submitted.
            </p>
          </div>
        </div>

        <AlertBanner variant="info" title="Status Distinction:">
          PENDING and UNDER_REVIEW requests await hospital staff action. Blood
          units are reserved only when a request reaches CONFIRMED.
        </AlertBanner>

        {loading ? (
          <LoadingState message="Loading your blood requests..." rows={3} />
        ) : errorMessage ? (
          <ErrorState
            title="Could not load blood requests"
            message={errorMessage}
            onRetry={() => {
              setLoading(true);
              setErrorMessage(null);
              setReloadTick((t) => t + 1);
            }}
          />
        ) : items.length === 0 ? (
          <EmptyState
            title="No blood requests submitted yet"
            description="Search verified hospital blood stock first or submit a structured blood request to a verified hospital blood bank."
            action={
              <div className="flex flex-wrap justify-center gap-gutter-sm">
                <ButtonLink href="/search" variant="primary" size="md">
                  Search Hospital Stock
                </ButtonLink>
                <ButtonLink href="/request" variant="secondary" size="md">
                  Submit Request
                </ButtonLink>
              </div>
            }
          />
        ) : (
          <>
            <DataTable
              columns={columns}
              rows={items}
              getRowKey={(r) => r.id}
              caption="Patient blood request history"
              headerBar={
                <div className="flex items-center justify-between">
                  <span className="font-label text-label-md text-on-surface">
                    Showing {items.length} of {total}{" "}
                    {total === 1 ? "request" : "requests"}
                  </span>
                </div>
              }
              renderMobileRow={(r) => (
                <div className="p-gutter-md flex flex-col gap-gutter-sm">
                  <div className="flex items-start justify-between gap-gutter-sm">
                    <div>
                      <p className="font-mono text-mono-md text-on-surface">
                        REQ-{r.id}
                      </p>
                      <p className="font-body text-body-sm text-secondary-text">
                        {r.patient_location}
                      </p>
                    </div>
                    <Badge variant={statusVariant(r.status)} dot>
                      {r.status}
                    </Badge>
                  </div>
                  <div className="flex items-center justify-between pt-gutter-xs">
                    <span className="font-mono text-mono-sm text-primary tabular-nums">
                      {r.blood_group}{" "}
                      {COMPONENT_SHORT[r.component] ?? r.component} •{" "}
                      {r.units_requested}{" "}
                      {r.units_requested === 1 ? "unit" : "units"}
                    </span>
                    <Link
                      href={`/requests/${r.id}`}
                      className="font-label text-label-md text-primary hover:text-primary-dark"
                    >
                      View Timeline
                    </Link>
                  </div>
                </div>
              )}
            />

            {total > PAGE_SIZE ? (
              <div className="bg-surface border border-outline rounded px-gutter-md py-gutter-sm flex items-center justify-between">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={!hasPrev}
                  onClick={() => {
                    setLoading(true);
                    setSkip(Math.max(0, skip - PAGE_SIZE));
                  }}
                >
                  Previous
                </Button>
                <span className="font-mono text-mono-sm text-secondary-text tabular-nums">
                  Page {Math.floor(skip / PAGE_SIZE) + 1} of{" "}
                  {Math.ceil(total / PAGE_SIZE)}
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={!hasNext}
                  onClick={() => {
                    setLoading(true);
                    setSkip(skip + PAGE_SIZE);
                  }}
                >
                  Next
                </Button>
              </div>
            ) : null}
          </>
        )}
      </main>
    </div>
  );
}

export default function RequestsHistoryPage() {
  return (
    <ProtectedRoute allowedRoles={["PATIENT"]} loginHref="/login">
      <MyRequestsContent />
    </ProtectedRoute>
  );
}
