"use client";

import { useState, type FormEvent } from "react";
import {
  AlertBanner,
  Badge,
  Button,
  DataTable,
  EmptyState,
  LoadingState,
  Modal,
  type BadgeVariant,
  type DataTableColumn,
} from "@/components";
import {
  ApiClientError,
  getBloodRequestDetail,
  updateRequestStatus,
  type BloodRequestDetailResponse,
  type BloodRequestResponse,
  type RequestStatus,
} from "@/lib/api";

const STATUS_OPTIONS: Array<{ value: string; label: string }> = [
  { value: "ALL", label: "All Statuses" },
  { value: "PENDING", label: "Pending" },
  { value: "UNDER_REVIEW", label: "Under Review" },
  { value: "CONFIRMED", label: "Confirmed" },
  { value: "FULFILLED", label: "Fulfilled" },
  { value: "REJECTED", label: "Rejected" },
  { value: "CANCELLED", label: "Cancelled" },
];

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

function formatDateTime(isoString: string): string {
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return isoString;
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(parsed);
}

interface RequestQueueSectionProps {
  token: string;
  requests: BloodRequestResponse[];
  statusFilter: string;
  onStatusFilterChange: (status: string) => void;
  onRefreshAll: () => void;
}

export function RequestQueueSection({
  token,
  requests,
  statusFilter,
  onStatusFilterChange,
  onRefreshAll,
}: RequestQueueSectionProps) {
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  // Reject reason modal
  const [rejectTarget, setRejectTarget] = useState<BloodRequestResponse | null>(
    null
  );
  const [rejectReason, setRejectReason] = useState<string>("");

  // Request detail modal
  const [detailTarget, setDetailTarget] =
    useState<BloodRequestDetailResponse | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  async function handleTransition(
    req: BloodRequestResponse,
    nextStatus: RequestStatus,
    reason?: string
  ) {
    setActionError(null);
    setActionSuccess(null);
    setBusyId(req.id);
    try {
      await updateRequestStatus(token, req.id, nextStatus, reason);
      setActionSuccess(`Request REQ-${req.id} updated to ${nextStatus}.`);
      setRejectTarget(null);
      setRejectReason("");
      onRefreshAll();
    } catch (err: unknown) {
      setActionError(
        err instanceof ApiClientError
          ? err.message
          : `Unable to update REQ-${req.id}.`
      );
    } finally {
      setBusyId(null);
    }
  }

  async function handleOpenDetails(req: BloodRequestResponse) {
    setDetailOpen(true);
    setDetailLoading(true);
    setDetailError(null);
    setDetailTarget(null);
    try {
      const detail = await getBloodRequestDetail(token, req.id);
      setDetailTarget(detail);
    } catch (err: unknown) {
      setDetailError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to load request details."
      );
    } finally {
      setDetailLoading(false);
    }
  }

  function handleRejectSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!rejectTarget) return;
    handleTransition(rejectTarget, "REJECTED", rejectReason);
  }

  const columns: DataTableColumn<BloodRequestResponse>[] = [
    {
      key: "id",
      header: "Request ID",
      className:
        "font-mono text-mono-md text-on-surface tabular-nums whitespace-nowrap",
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
            {r.component}
          </span>
        </span>
      ),
    },
    {
      key: "units",
      header: "Units",
      align: "right",
      className:
        "font-mono text-mono-md text-on-surface tabular-nums whitespace-nowrap",
      render: (r) =>
        `${r.units_requested} ${r.units_requested === 1 ? "unit" : "units"}`,
    },
    {
      key: "location",
      header: "Patient Location",
      render: (r) => (
        <div className="flex flex-col">
          <span className="font-body text-body-sm text-on-surface">
            {r.patient_location}
          </span>
          <span className="font-label text-label-sm text-secondary-text">
            Urgency: {r.urgency}
          </span>
        </div>
      ),
    },
    {
      key: "requested",
      header: "Requested",
      className:
        "font-mono text-mono-sm text-secondary-text tabular-nums whitespace-nowrap",
      render: (r) => formatDateTime(r.created_at),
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
      key: "actions",
      header: "Actions",
      align: "right",
      className: "whitespace-nowrap",
      render: (r) => {
        const isBusy = busyId === r.id;
        return (
          <div className="inline-flex items-center gap-gutter-xs">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => handleOpenDetails(r)}
            >
              Details
            </Button>
            {r.status === "PENDING" ? (
              <Button
                variant="secondary"
                size="sm"
                disabled={isBusy}
                onClick={() => handleTransition(r, "UNDER_REVIEW")}
              >
                Review
              </Button>
            ) : null}
            {r.status === "PENDING" || r.status === "UNDER_REVIEW" ? (
              <Button
                variant="primary"
                size="sm"
                disabled={isBusy}
                onClick={() => handleTransition(r, "CONFIRMED")}
              >
                Confirm
              </Button>
            ) : null}
            {r.status === "CONFIRMED" ? (
              <Button
                variant="primary"
                size="sm"
                disabled={isBusy}
                onClick={() => handleTransition(r, "FULFILLED")}
              >
                Fulfil
              </Button>
            ) : null}
            {r.status === "PENDING" ||
            r.status === "UNDER_REVIEW" ||
            r.status === "CONFIRMED" ? (
              <Button
                variant="danger"
                size="sm"
                disabled={isBusy}
                onClick={() => {
                  setRejectTarget(r);
                  setRejectReason("");
                }}
              >
                Reject
              </Button>
            ) : null}
          </div>
        );
      },
    },
  ];

  return (
    <section
      id="requests"
      aria-labelledby="requests-heading"
      className="flex flex-col gap-gutter-md"
    >
      <div className="flex flex-wrap items-center justify-between gap-gutter-md">
        <div>
          <h2
            id="requests-heading"
            className="font-headline text-headline-sm text-on-surface"
          >
            Patient Request Queue
          </h2>
          <p className="font-body text-body-sm text-secondary-text-on-bg">
            Confirming a request atomically reserves non-expired FEFO stock on
            the server. Rejecting a confirmed request releases reserved units.
          </p>
        </div>

        <select
          value={statusFilter}
          onChange={(e) => onStatusFilterChange(e.target.value)}
          aria-label="Filter requests by status"
          className="px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-sm border border-outline-strong rounded-sm"
        >
          {STATUS_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      </div>

      {actionError ? (
        <AlertBanner variant="error" title="Action failed:">
          {actionError}
        </AlertBanner>
      ) : null}
      {actionSuccess ? (
        <AlertBanner variant="success">{actionSuccess}</AlertBanner>
      ) : null}

      {requests.length === 0 ? (
        <EmptyState
          title="No patient requests found"
          description="Incoming patient blood requests assigned to your hospital will appear here."
        />
      ) : (
        <DataTable
          columns={columns}
          rows={requests}
          getRowKey={(r) => r.id}
          caption="Hospital patient request queue"
          renderMobileRow={(r) => (
            <div className="p-gutter-md flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between gap-gutter-sm">
                <span className="font-mono text-mono-md text-on-surface">
                  REQ-{r.id} • {r.blood_group} ({r.units_requested} units)
                </span>
                <Badge variant={statusVariant(r.status)} dot>
                  {r.status}
                </Badge>
              </div>
              <p className="font-body text-body-sm text-secondary-text">
                {r.patient_location} • Urgency: {r.urgency}
              </p>
              <div className="flex flex-wrap gap-gutter-xs">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => handleOpenDetails(r)}
                >
                  Details
                </Button>
                {(r.status === "PENDING" || r.status === "UNDER_REVIEW") && (
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={busyId === r.id}
                    onClick={() => handleTransition(r, "CONFIRMED")}
                  >
                    Confirm
                  </Button>
                )}
                {r.status === "CONFIRMED" && (
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={busyId === r.id}
                    onClick={() => handleTransition(r, "FULFILLED")}
                  >
                    Fulfil
                  </Button>
                )}
              </div>
            </div>
          )}
        />
      )}

      {/* REJECT REASON MODAL */}
      <Modal
        open={rejectTarget !== null}
        onClose={() => setRejectTarget(null)}
        title="Reject Blood Request"
        subtitle={
          rejectTarget
            ? `REQ-${rejectTarget.id} • ${rejectTarget.blood_group} (${rejectTarget.units_requested} units)`
            : undefined
        }
      >
        <form onSubmit={handleRejectSubmit} className="flex flex-col gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Rejection Reason (optional)
            </span>
            <textarea
              rows={3}
              maxLength={500}
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="e.g. Stock allocated to trauma emergency"
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
            />
          </label>
          <div className="flex items-center justify-end gap-gutter-sm pt-gutter-md border-t border-outline">
            <Button
              variant="secondary"
              size="md"
              onClick={() => setRejectTarget(null)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="danger"
              size="md"
              disabled={busyId === rejectTarget?.id}
            >
              Confirm Rejection
            </Button>
          </div>
        </form>
      </Modal>

      {/* REQUEST DETAIL MODAL */}
      <Modal
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        title="Blood Request Details"
        subtitle={
          detailTarget ? `REQ-${detailTarget.id} • ${detailTarget.status}` : undefined
        }
        maxWidthClass="max-w-xl"
      >
        {detailLoading ? (
          <LoadingState message="Loading request details..." rows={3} />
        ) : detailError ? (
          <AlertBanner variant="error">{detailError}</AlertBanner>
        ) : detailTarget ? (
          <div className="flex flex-col gap-gutter-md">
            <div className="grid grid-cols-2 gap-gutter-sm bg-surface-container-low border border-outline rounded-sm p-gutter-md font-body text-body-sm">
              <div>
                <strong>Blood Group:</strong> {detailTarget.blood_group} (
                {detailTarget.component})
              </div>
              <div>
                <strong>Units:</strong> {detailTarget.units_requested}
              </div>
              <div>
                <strong>Urgency:</strong> {detailTarget.urgency}
              </div>
              <div>
                <strong>Location:</strong> {detailTarget.patient_location}
              </div>
            </div>

            {detailTarget.additional_notes ? (
              <p className="font-body text-body-sm text-on-surface">
                <strong>Notes:</strong> {detailTarget.additional_notes}
              </p>
            ) : null}

            {detailTarget.reservations.length > 0 ? (
              <div className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-sm text-secondary-text uppercase">
                  Reservations
                </span>
                {detailTarget.reservations.map((res) => (
                  <div
                    key={res.id}
                    className="px-gutter-sm py-1 border border-outline rounded-sm font-mono text-mono-sm flex justify-between"
                  >
                    <span>
                      Batch #{res.inventory_id} • {res.units_reserved} units
                    </span>
                    <span>{res.status}</span>
                  </div>
                ))}
              </div>
            ) : null}

            <div className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-sm text-secondary-text uppercase">
                Status History
              </span>
              <ol className="divide-y divide-outline border border-outline rounded-sm">
                {detailTarget.status_history.map((h) => (
                  <li key={h.id} className="p-gutter-sm text-body-sm">
                    <div className="flex justify-between">
                      <span className="font-label text-label-md">
                        {h.to_status}
                      </span>
                      <span className="font-mono text-mono-sm text-secondary-text">
                        {formatDateTime(h.created_at)}
                      </span>
                    </div>
                    {h.reason ? (
                      <p className="text-secondary-text">{h.reason}</p>
                    ) : null}
                  </li>
                ))}
              </ol>
            </div>
          </div>
        ) : null}
      </Modal>
    </section>
  );
}
