"use client";

import { useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertBanner,
  Badge,
  Button,
  DataTable,
  EmptyState,
  LoadingState,
  Modal,
  type DataTableColumn,
} from "@/components";
import {
  ApiClientError,
  archiveInventoryBatch,
  createInventoryBatch,
  getInventoryAuditTrail,
  updateInventoryBatch,
  type BloodComponent,
  type BloodGroup,
  type InventoryAuditLogResponse,
  type InventoryResponse,
} from "@/lib/api";

const BLOOD_GROUPS: BloodGroup[] = [
  "A+",
  "A-",
  "B+",
  "B-",
  "O+",
  "O-",
  "AB+",
  "AB-",
];

const BLOOD_COMPONENTS: Array<{ value: BloodComponent; label: string }> = [
  { value: "PRBC", label: "Packed Red Blood Cells (PRBC)" },
  { value: "WHOLE_BLOOD", label: "Whole Blood" },
  { value: "PLATELETS", label: "Single Donor Platelets (SDP)" },
  { value: "FFP", label: "Fresh Frozen Plasma (FFP)" },
];

const COMPONENT_SHORT: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "PRBC",
  PLATELETS: "Platelets",
  FFP: "FFP",
};

function formatDate(isoString: string): string {
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return isoString;
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(parsed);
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

function toLocalDateTimeInput(isoString?: string): string {
  const d = isoString
    ? new Date(isoString)
    : new Date(Date.now() + 14 * 24 * 60 * 60 * 1000);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(
    d.getDate()
  )}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function isExpiringWithin72h(batch: InventoryResponse): boolean {
  if (batch.is_expired) return false;
  const diff = new Date(batch.expires_at).getTime() - Date.now();
  return diff > 0 && diff <= 72 * 60 * 60 * 1000;
}

interface InventorySectionProps {
  token: string;
  batches: InventoryResponse[];
  includeExpired: boolean;
  onIncludeExpiredChange: (value: boolean) => void;
  onRefresh: () => void;
  addModalOpen: boolean;
  onCloseAddModal: () => void;
}

export function InventorySection({
  token,
  batches,
  includeExpired,
  onIncludeExpiredChange,
  onRefresh,
  addModalOpen,
  onCloseAddModal,
}: InventorySectionProps) {
  const [groupFilter, setGroupFilter] = useState<string>("ALL");
  const [componentFilter, setComponentFilter] = useState<string>("ALL");
  const [expiryFilter, setExpiryFilter] = useState<string>("ALL");
  const [availabilityFilter, setAvailabilityFilter] = useState<string>("ALL");
  const [sortBy, setSortBy] = useState<string>("FEFO");
  const [nowMs] = useState<number>(() => Date.now());
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  // Add batch form state
  const [addGroup, setAddGroup] = useState<BloodGroup>("O-");
  const [addComponent, setAddComponent] = useState<BloodComponent>("PRBC");
  const [addUnitsTotal, setAddUnitsTotal] = useState<number>(4);
  const [addUnitsExpired, setAddUnitsExpired] = useState<number>(0);
  const [addExpiresAt, setAddExpiresAt] = useState<string>(() =>
    toLocalDateTimeInput()
  );
  const [addReason, setAddReason] = useState<string>("Initial stock entry");
  const [addSubmitting, setAddSubmitting] = useState(false);

  // Edit batch state
  const [editBatch, setEditBatch] = useState<InventoryResponse | null>(null);
  const [editUnitsTotal, setEditUnitsTotal] = useState<number>(0);
  const [editUnitsExpired, setEditUnitsExpired] = useState<number>(0);
  const [editExpiresAt, setEditExpiresAt] = useState<string>("");
  const [editReason, setEditReason] = useState<string>("");
  const [editSubmitting, setEditSubmitting] = useState(false);

  // Archive confirm state
  const [archiveTarget, setArchiveTarget] = useState<InventoryResponse | null>(
    null
  );
  const [archiveSubmitting, setArchiveSubmitting] = useState(false);

  // Audit modal state
  const [auditTarget, setAuditTarget] = useState<InventoryResponse | null>(
    null
  );
  const [auditLogs, setAuditLogs] = useState<InventoryAuditLogResponse[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditError, setAuditError] = useState<string | null>(null);

  const matrix = useMemo(() => {
    return BLOOD_GROUPS.map((group) => {
      const groupBatches = batches.filter((b) => b.blood_group === group);
      const available = groupBatches.reduce(
        (sum, b) => sum + (b.is_expired ? 0 : b.available_units),
        0
      );
      const reserved = groupBatches.reduce((sum, b) => sum + b.units_reserved, 0);
      const expired = groupBatches.reduce((sum, b) => sum + b.units_expired, 0);
      return { group, available, reserved, expired };
    });
  }, [batches]);

  const filteredBatches = useMemo(() => {
    const list = batches.filter((b) => {
      if (groupFilter !== "ALL" && b.blood_group !== groupFilter) return false;
      if (componentFilter !== "ALL" && b.component !== componentFilter)
        return false;

      const daysLeft = (new Date(b.expires_at).getTime() - nowMs) / (24 * 60 * 60 * 1000);
      if (expiryFilter === "EXPIRING_7D" && (b.is_expired || daysLeft < 0 || daysLeft > 7))
        return false;
      if (expiryFilter === "EXPIRING_8_15D" && (b.is_expired || daysLeft <= 7 || daysLeft > 15))
        return false;
      if (expiryFilter === "EXPIRING_16_25D" && (b.is_expired || daysLeft <= 15 || daysLeft > 25))
        return false;
      if (expiryFilter === "OVER_25D" && (b.is_expired || daysLeft <= 25))
        return false;
      if (expiryFilter === "EXPIRED" && !b.is_expired) return false;

      if (availabilityFilter === "AVAILABLE" && (b.is_expired || b.available_units <= 0))
        return false;
      if (availabilityFilter === "LOW_STOCK" && (b.is_expired || b.available_units <= 0 || b.available_units > 3))
        return false;
      if (availabilityFilter === "UNAVAILABLE" && (!b.is_expired && b.available_units > 0))
        return false;

      return true;
    });

    return [...list].sort((a, b) => {
      if (sortBy === "HIGHEST_QTY") {
        return b.available_units - a.available_units;
      }
      if (sortBy === "LOWEST_QTY") {
        return a.available_units - b.available_units;
      }
      if (sortBy === "BLOOD_GROUP") {
        return a.blood_group.localeCompare(b.blood_group) || (new Date(a.expires_at).getTime() - new Date(b.expires_at).getTime());
      }
      // Default FEFO: earliest expiry first
      return new Date(a.expires_at).getTime() - new Date(b.expires_at).getTime();
    });
  }, [batches, groupFilter, componentFilter, expiryFilter, availabilityFilter, sortBy, nowMs]);

  async function handleAddSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setActionError(null);
    setActionSuccess(null);

    const parsedExpiry = new Date(addExpiresAt);
    if (!addExpiresAt || Number.isNaN(parsedExpiry.getTime())) {
      setActionError("Enter a valid expiry date and time.");
      return;
    }
    if (addUnitsExpired > addUnitsTotal) {
      setActionError("Expired units cannot exceed total units.");
      return;
    }

    setAddSubmitting(true);
    try {
      await createInventoryBatch(token, {
        blood_group: addGroup,
        component: addComponent,
        units_total: addUnitsTotal,
        units_expired: addUnitsExpired,
        expires_at: parsedExpiry.toISOString(),
        reason: addReason.trim() || undefined,
      });
      setActionSuccess(`Added ${addGroup} ${addComponent} batch.`);
      onCloseAddModal();
      onRefresh();
    } catch (err: unknown) {
      setActionError(
        err instanceof ApiClientError ? err.message : "Failed to add stock."
      );
    } finally {
      setAddSubmitting(false);
    }
  }

  function openEdit(batch: InventoryResponse) {
    setEditBatch(batch);
    setEditUnitsTotal(batch.units_total);
    setEditUnitsExpired(batch.units_expired);
    setEditExpiresAt(toLocalDateTimeInput(batch.expires_at));
    setEditReason("");
    setActionError(null);
  }

  async function handleEditSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editBatch) return;
    setActionError(null);
    setActionSuccess(null);

    const parsedExpiry = new Date(editExpiresAt);
    if (!editExpiresAt || Number.isNaN(parsedExpiry.getTime())) {
      setActionError("Enter a valid expiry date and time.");
      return;
    }

    setEditSubmitting(true);
    try {
      await updateInventoryBatch(token, editBatch.id, {
        units_total: editUnitsTotal,
        units_expired: editUnitsExpired,
        expires_at: parsedExpiry.toISOString(),
        reason: editReason.trim() || undefined,
      });
      setActionSuccess(`Updated batch #${editBatch.id}.`);
      setEditBatch(null);
      onRefresh();
    } catch (err: unknown) {
      setActionError(
        err instanceof ApiClientError ? err.message : "Failed to update batch."
      );
    } finally {
      setEditSubmitting(false);
    }
  }

  async function handleArchiveConfirm() {
    if (!archiveTarget) return;
    setActionError(null);
    setActionSuccess(null);
    setArchiveSubmitting(true);
    try {
      await archiveInventoryBatch(token, archiveTarget.id);
      setActionSuccess(`Archived batch #${archiveTarget.id}.`);
      setArchiveTarget(null);
      onRefresh();
    } catch (err: unknown) {
      setActionError(
        err instanceof ApiClientError ? err.message : "Failed to archive batch."
      );
    } finally {
      setArchiveSubmitting(false);
    }
  }

  async function openAudit(batch: InventoryResponse) {
    setAuditTarget(batch);
    setAuditLoading(true);
    setAuditError(null);
    try {
      const res = await getInventoryAuditTrail(token, batch.id);
      setAuditLogs(res.items);
    } catch (err: unknown) {
      setAuditError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to load batch audit logs."
      );
    } finally {
      setAuditLoading(false);
    }
  }

  const columns: DataTableColumn<InventoryResponse>[] = [
    {
      key: "id",
      header: "Batch ID",
      className:
        "font-mono text-mono-sm text-secondary-text tabular-nums whitespace-nowrap",
      render: (b) => `#${b.id}`,
    },
    {
      key: "group",
      header: "Group",
      className: "font-headline text-title-md text-primary whitespace-nowrap",
      render: (b) => b.blood_group,
    },
    {
      key: "component",
      header: "Component",
      className: "font-body text-body-md text-on-surface",
      render: (b) => COMPONENT_SHORT[b.component] ?? b.component,
    },
    {
      key: "avail",
      header: "Avail",
      align: "right",
      className:
        "font-mono text-mono-md text-on-surface tabular-nums whitespace-nowrap",
      render: (b) => b.available_units,
    },
    {
      key: "res",
      header: "Res",
      align: "right",
      className:
        "font-mono text-mono-md text-secondary-text tabular-nums whitespace-nowrap",
      render: (b) => b.units_reserved,
    },
    {
      key: "exp",
      header: "Exp",
      align: "right",
      className:
        "font-mono text-mono-md text-secondary-text tabular-nums whitespace-nowrap",
      render: (b) => b.units_expired,
    },
    {
      key: "expiry",
      header: "Expiry",
      className: "font-mono text-mono-sm tabular-nums whitespace-nowrap",
      render: (b) => (
        <span
          className={
            b.is_expired
              ? "text-error"
              : isExpiringWithin72h(b)
              ? "text-warning"
              : "text-secondary-text"
          }
        >
          {formatDate(b.expires_at)}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      className: "whitespace-nowrap",
      render: (b) =>
        b.is_expired ? (
          <Badge variant="error" dot>
            Expired
          </Badge>
        ) : isExpiringWithin72h(b) ? (
          <Badge variant="warning" dot>
            Expiring &lt;72h
          </Badge>
        ) : b.available_units === 0 && b.units_reserved > 0 ? (
          <Badge variant="neutral">All Reserved</Badge>
        ) : (
          <Badge variant="success" dot>
            Available
          </Badge>
        ),
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      className: "whitespace-nowrap",
      render: (b) => (
        <div className="inline-flex items-center gap-gutter-sm">
          <button
            type="button"
            onClick={() => openEdit(b)}
            className="font-label text-label-md text-primary hover:text-primary-dark cursor-pointer"
          >
            Edit
          </button>
          <button
            type="button"
            onClick={() => openAudit(b)}
            className="font-label text-label-md text-secondary-text hover:text-on-surface cursor-pointer"
          >
            Audit
          </button>
          <Link
            href={`/staff/inventory/${b.id}/journey`}
            className="font-label text-label-md text-secondary-text hover:text-primary"
          >
            Journey
          </Link>
          <button
            type="button"
            onClick={() => setArchiveTarget(b)}
            className="font-label text-label-md text-error hover:underline cursor-pointer"
          >
            Archive
          </button>
        </div>
      ),
    },
  ];

  return (
    <section
      id="inventory"
      aria-labelledby="inventory-heading"
      className="flex flex-col gap-gutter-lg"
    >
      {/* 8-Group Matrix */}
      <div className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <div>
            <h2
              id="inventory-heading"
              className="font-headline text-title-md text-on-surface"
            >
              Inventory by Blood Group
            </h2>
            <p className="font-body text-body-sm text-secondary-text">
              Available units shown prominently; reserved and expired units are
              tracked separately and never included in available counts.
            </p>
          </div>
          <span className="font-label text-label-sm text-secondary-text uppercase">
            All Components
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-gutter-md">
          {matrix.map((item) => (
            <div
              key={item.group}
              className="border border-outline rounded-sm p-gutter-md bg-surface-container-low flex flex-col gap-gutter-xs"
            >
              <div className="flex items-center justify-between">
                <span className="font-headline text-headline-sm text-on-surface">
                  {item.group}
                </span>
                <span
                  className={[
                    "w-2 h-2 rounded-full",
                    item.available === 0
                      ? "bg-error"
                      : item.available <= 5
                      ? "bg-warning"
                      : "bg-success",
                  ].join(" ")}
                />
              </div>
              <p className="font-headline text-headline-md text-on-surface font-mono tabular-nums">
                {item.available}{" "}
                <span className="font-body text-body-sm text-secondary-text-on-bg">
                  avail
                </span>
              </p>
              <p className="font-mono text-mono-sm text-secondary-text-on-bg tabular-nums">
                {item.reserved} res • {item.expired} exp
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Filters + Batch Table */}
      <div className="flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-md">
          <div>
            <h3 className="font-headline text-headline-sm text-on-surface">
              Batch Inventory Ledger
            </h3>
            <p className="font-body text-body-sm text-secondary-text-on-bg">
              Manage non-expired batches, reserved units, and audit trails.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-gutter-sm">
            <select
              value={groupFilter}
              onChange={(e) => setGroupFilter(e.target.value)}
              aria-label="Filter by blood group"
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-sm border border-outline-strong rounded-sm"
            >
              <option value="ALL">All Blood Groups</option>
              {BLOOD_GROUPS.map((g) => (
                <option key={g} value={g}>
                  {g}
                </option>
              ))}
            </select>

            <select
              value={componentFilter}
              onChange={(e) => setComponentFilter(e.target.value)}
              aria-label="Filter by component"
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-sm border border-outline-strong rounded-sm"
            >
              <option value="ALL">All Components</option>
              {BLOOD_COMPONENTS.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>

            <select
              value={expiryFilter}
              onChange={(e) => {
                const val = e.target.value;
                setExpiryFilter(val);
                if (val === "EXPIRED" && !includeExpired) {
                  onIncludeExpiredChange(true);
                }
              }}
              aria-label="Filter by expiry status"
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-sm border border-outline-strong rounded-sm"
            >
              <option value="ALL">All Expiry Windows</option>
              <option value="EXPIRING_7D">Expiring ≤ 7 days</option>
              <option value="EXPIRING_8_15D">Expiring 8–15 days</option>
              <option value="EXPIRING_16_25D">Expiring 16–25 days</option>
              <option value="OVER_25D">Over 25 days left</option>
              <option value="EXPIRED">Expired</option>
            </select>

            <select
              value={availabilityFilter}
              onChange={(e) => setAvailabilityFilter(e.target.value)}
              aria-label="Filter by availability status"
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-sm border border-outline-strong rounded-sm"
            >
              <option value="ALL">All Availability</option>
              <option value="AVAILABLE">Available (&gt; 0 units)</option>
              <option value="LOW_STOCK">Low Stock (1–3 units)</option>
              <option value="UNAVAILABLE">Exhausted / Expired</option>
            </select>

            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              aria-label="Sort inventory batches"
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-sm border border-outline-strong rounded-sm"
            >
              <option value="FEFO">Sort: Earliest Expiry (FEFO)</option>
              <option value="HIGHEST_QTY">Sort: Highest Quantity</option>
              <option value="LOWEST_QTY">Sort: Lowest Quantity</option>
              <option value="BLOOD_GROUP">Sort: Blood Group</option>
            </select>

            <label className="inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-sm bg-surface border border-outline-strong rounded-sm cursor-pointer">
              <input
                type="checkbox"
                checked={includeExpired}
                onChange={(e) => onIncludeExpiredChange(e.target.checked)}
                className="rounded-sm text-primary"
              />
              <span className="font-body text-body-sm text-on-surface">
                Include expired
              </span>
            </label>
          </div>
        </div>

        {actionError ? (
          <AlertBanner variant="error">{actionError}</AlertBanner>
        ) : null}
        {actionSuccess ? (
          <AlertBanner variant="success">{actionSuccess}</AlertBanner>
        ) : null}

        {filteredBatches.length === 0 ? (
          <EmptyState
            title="No inventory batches found"
            description="No batches match your current filters. Use Add Stock to record tested inventory."
          />
        ) : (
          <DataTable
            columns={columns}
            rows={filteredBatches}
            getRowKey={(b) => b.id}
            caption="Hospital blood inventory batches"
            renderMobileRow={(b) => (
              <div className="p-gutter-md flex flex-col gap-gutter-xs">
                <div className="flex items-center justify-between gap-gutter-sm">
                  <span className="font-mono text-mono-sm text-on-surface">
                    #{b.id} • {b.blood_group}{" "}
                    {COMPONENT_SHORT[b.component] ?? b.component}
                  </span>
                  <Badge variant={b.is_expired ? "error" : "success"} dot>
                    {b.is_expired ? "Expired" : `${b.available_units} avail`}
                  </Badge>
                </div>
                <p className="font-mono text-mono-sm text-secondary-text tabular-nums">
                  Total {b.units_total} • Res {b.units_reserved} • Exp{" "}
                  {b.units_expired} • Expiry {formatDate(b.expires_at)}
                </p>
                <div className="flex items-center gap-gutter-md pt-gutter-xs">
                  <button
                    type="button"
                    onClick={() => openEdit(b)}
                    className="font-label text-label-md text-primary"
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => openAudit(b)}
                    className="font-label text-label-md text-secondary-text"
                  >
                    Audit
                  </button>
                  <button
                    type="button"
                    onClick={() => setArchiveTarget(b)}
                    className="font-label text-label-md text-error"
                  >
                    Archive
                  </button>
                </div>
              </div>
            )}
          />
        )}
      </div>

      {/* ADD STOCK MODAL */}
      <Modal
        open={addModalOpen}
        onClose={onCloseAddModal}
        title="Add Verified Blood Stock"
        subtitle="Creates a new inventory batch via POST /inventory/."
      >
        <form onSubmit={handleAddSubmit} className="flex flex-col gap-gutter-md">
          <div className="grid grid-cols-2 gap-gutter-md">
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Blood Group
              </span>
              <select
                value={addGroup}
                onChange={(e) => setAddGroup(e.target.value as BloodGroup)}
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
              >
                {BLOOD_GROUPS.map((g) => (
                  <option key={g} value={g}>
                    {g}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Blood Component
              </span>
              <select
                value={addComponent}
                onChange={(e) =>
                  setAddComponent(e.target.value as BloodComponent)
                }
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
              >
                {BLOOD_COMPONENTS.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="grid grid-cols-2 gap-gutter-md">
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Total Units
              </span>
              <input
                type="number"
                min={1}
                max={10000}
                required
                value={addUnitsTotal}
                onChange={(e) => setAddUnitsTotal(Number(e.target.value) || 1)}
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
              />
            </label>

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Expired Units
              </span>
              <input
                type="number"
                min={0}
                max={10000}
                value={addUnitsExpired}
                onChange={(e) => setAddUnitsExpired(Number(e.target.value) || 0)}
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
              />
            </label>
          </div>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Expiry Date &amp; Time
            </span>
            <input
              type="datetime-local"
              required
              value={addExpiresAt}
              onChange={(e) => setAddExpiresAt(e.target.value)}
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Reason
            </span>
            <input
              type="text"
              maxLength={300}
              value={addReason}
              onChange={(e) => setAddReason(e.target.value)}
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
            />
          </label>

          <div className="flex items-center justify-end gap-gutter-sm pt-gutter-md border-t border-outline">
            <Button variant="secondary" size="md" onClick={onCloseAddModal}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="md"
              disabled={addSubmitting}
            >
              {addSubmitting ? "Saving..." : "Save Stock Entry"}
            </Button>
          </div>
        </form>
      </Modal>

      {/* EDIT STOCK MODAL */}
      <Modal
        open={editBatch !== null}
        onClose={() => setEditBatch(null)}
        title="Edit Batch Stock"
        subtitle={
          editBatch
            ? `Batch #${editBatch.id} • ${editBatch.blood_group} • ${editBatch.component} (${editBatch.units_reserved} reserved)`
            : undefined
        }
      >
        <form onSubmit={handleEditSubmit} className="flex flex-col gap-gutter-md">
          <div className="grid grid-cols-2 gap-gutter-md">
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Total Units
              </span>
              <input
                type="number"
                min={0}
                max={10000}
                required
                value={editUnitsTotal}
                onChange={(e) => setEditUnitsTotal(Number(e.target.value) || 0)}
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
              />
            </label>

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Expired Units
              </span>
              <input
                type="number"
                min={0}
                max={10000}
                required
                value={editUnitsExpired}
                onChange={(e) =>
                  setEditUnitsExpired(Number(e.target.value) || 0)
                }
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
              />
            </label>
          </div>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Expiry Date &amp; Time
            </span>
            <input
              type="datetime-local"
              required
              value={editExpiresAt}
              onChange={(e) => setEditExpiresAt(e.target.value)}
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Update Reason
            </span>
            <input
              type="text"
              maxLength={300}
              value={editReason}
              onChange={(e) => setEditReason(e.target.value)}
              placeholder="e.g. Routine quality inspection"
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
            />
          </label>

          <div className="flex items-center justify-end gap-gutter-sm pt-gutter-md border-t border-outline">
            <Button
              variant="secondary"
              size="md"
              onClick={() => setEditBatch(null)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="md"
              disabled={editSubmitting}
            >
              {editSubmitting ? "Updating..." : "Update Batch"}
            </Button>
          </div>
        </form>
      </Modal>

      {/* ARCHIVE CONFIRMATION MODAL */}
      <Modal
        open={archiveTarget !== null}
        onClose={() => setArchiveTarget(null)}
        title="Archive Inventory Batch"
        subtitle={
          archiveTarget
            ? `Batch #${archiveTarget.id} • ${archiveTarget.blood_group} ${archiveTarget.component}`
            : undefined
        }
      >
        <div className="flex flex-col gap-gutter-md">
          <p className="font-body text-body-md text-on-surface">
            Archiving hides this batch from active discovery while preserving
            audit history. Batches with active reservations cannot be archived.
          </p>
          <div className="flex items-center justify-end gap-gutter-sm pt-gutter-md border-t border-outline">
            <Button
              variant="secondary"
              size="md"
              onClick={() => setArchiveTarget(null)}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              size="md"
              disabled={archiveSubmitting}
              onClick={handleArchiveConfirm}
            >
              {archiveSubmitting ? "Archiving..." : "Archive Batch"}
            </Button>
          </div>
        </div>
      </Modal>

      {/* AUDIT TRAIL MODAL */}
      <Modal
        open={auditTarget !== null}
        onClose={() => setAuditTarget(null)}
        title="Inventory Batch Audit Trail"
        subtitle={
          auditTarget
            ? `Batch #${auditTarget.id} • ${auditTarget.blood_group} ${auditTarget.component}`
            : undefined
        }
        maxWidthClass="max-w-2xl"
      >
        {auditLoading ? (
          <LoadingState message="Loading audit history..." rows={3} />
        ) : auditError ? (
          <AlertBanner variant="error">{auditError}</AlertBanner>
        ) : auditLogs.length === 0 ? (
          <p className="font-body text-body-sm text-secondary-text">
            No audit logs recorded for this batch.
          </p>
        ) : (
          <div className="divide-y divide-outline border border-outline rounded-sm max-h-96 overflow-y-auto">
            {auditLogs.map((log) => (
              <div
                key={log.id}
                className="p-gutter-sm flex flex-col gap-gutter-xs"
              >
                <div className="flex items-center justify-between gap-gutter-sm">
                  <span className="font-label text-label-md text-on-surface">
                    {log.action}
                  </span>
                  <span className="font-mono text-mono-sm text-secondary-text tabular-nums">
                    {formatDateTime(log.created_at)}
                  </span>
                </div>
                <p className="font-mono text-mono-sm text-secondary-text tabular-nums">
                  After: Total {log.units_total_after} • Res{" "}
                  {log.units_reserved_after} • Exp {log.units_expired_after}
                </p>
                {log.reason ? (
                  <p className="font-body text-body-sm text-on-surface">
                    {log.reason}
                  </p>
                ) : null}
              </div>
            ))}
          </div>
        )}
      </Modal>
    </section>
  );
}
