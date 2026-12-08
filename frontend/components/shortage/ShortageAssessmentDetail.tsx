"use client";

import { Badge } from "@/components";
import type { ShortageRiskItem } from "@/lib/api";
import {
  historyConfidenceVariant,
  riskBadgeVariant,
} from "./ShortageAssessmentList";

const COMPONENT_LABELS: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "Packed Red Blood Cells (PRBC)",
  PLATELETS: "Single Donor Platelets (SDP)",
  FFP: "Fresh Frozen Plasma (FFP)",
};

const SHORTAGE_TYPE_DESCRIPTIONS: Record<
  string,
  { title: string; summary: string }
> = {
  CURRENT_SHORTAGE: {
    title: "Current Shortage",
    summary: "Existing usable stock cannot cover current open unreserved demand.",
  },
  PROJECTED_SHORTAGE: {
    title: "Projected Shortage",
    summary:
      "Risk arises from urgent demand, near-term inventory expiry exposure, or estimated burn-rate days of supply.",
  },
  ADEQUATE: {
    title: "Adequate",
    summary:
      "Current deterministic rule-based assessment indicates sufficient stock relative to open demand.",
  },
  INSUFFICIENT_DATA: {
    title: "Insufficient Data",
    summary:
      "Available evidence is not sufficient to establish a reliable shortage assessment.",
  },
};

interface ShortageAssessmentDetailProps {
  item: ShortageRiskItem | null;
}

export function ShortageAssessmentDetail({
  item,
}: ShortageAssessmentDetailProps) {
  if (!item) {
    return (
      <aside className="bg-surface border border-outline rounded-sm p-gutter-md text-body-sm font-body text-secondary-text">
        Select an assessment row to inspect expiry exposure, historical burn-rate baseline, and deterministic classification reasons.
      </aside>
    );
  }

  const shortageMeta = SHORTAGE_TYPE_DESCRIPTIONS[item.shortage_type] ?? {
    title: item.shortage_type,
    summary: "Rule-based assessment.",
  };

  const denom = Math.max(1, item.available_units);
  const pct = (units: number) =>
    item.available_units > 0
      ? Math.min(100, Math.round((units / denom) * 100))
      : 0;

  return (
    <aside
      aria-label="Shortage assessment detail"
      className="bg-surface border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-md"
    >
      <div className="border-b border-outline pb-gutter-sm flex flex-col gap-1">
        <div className="flex flex-wrap items-center gap-1.5">
          <h2 className="font-headline text-title-md text-on-surface">
            {item.hospital_name}
          </h2>
          <Badge variant={riskBadgeVariant(item.risk_level)} dot>
            {item.risk_level}
          </Badge>
          {item.is_demo ? (
            <Badge variant="warning">SIMULATED / DEMO</Badge>
          ) : (
            <Badge variant="neutral">OPERATIONAL</Badge>
          )}
        </div>
        <p className="font-body text-body-sm text-secondary-text">
          {item.city}, {item.state} • PIN {item.pincode} •{" "}
          <strong className="text-on-surface">
            {item.blood_group} ({COMPONENT_LABELS[item.component] ?? item.component})
          </strong>
        </p>
      </div>

      {/* Classification distinction */}
      <div className="bg-surface-container-low border border-outline rounded-sm p-3 flex flex-col gap-1">
        <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
          Classification: {shortageMeta.title}
        </span>
        <p className="font-body text-body-sm text-on-surface">
          {shortageMeta.summary}
        </p>
      </div>

      {/* Inventory & Demand metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-gutter-sm">
        <div className="border border-outline rounded-sm p-3">
          <span className="font-label text-label-sm text-secondary-text uppercase block">
            Usable Units
          </span>
          <span className="font-headline text-title-md text-primary tabular-nums">
            {item.available_units}
          </span>
        </div>
        <div className="border border-outline rounded-sm p-3">
          <span className="font-label text-label-sm text-secondary-text uppercase block">
            Reserved Units
          </span>
          <span className="font-headline text-title-md text-on-surface tabular-nums">
            {item.reserved_units}
          </span>
        </div>
        <div className="border border-outline rounded-sm p-3">
          <span className="font-label text-label-sm text-secondary-text uppercase block">
            Open Demand
          </span>
          <span className="font-headline text-title-md text-on-surface tabular-nums">
            {item.outstanding_demand_units}
          </span>
          <span className="font-body text-body-sm text-secondary-text block">
            {item.open_request_count} open request(s)
          </span>
        </div>
        <div className="border border-outline rounded-sm p-3">
          <span className="font-label text-label-sm text-secondary-text uppercase block">
            Urgent Demand
          </span>
          <span className="font-headline text-title-md text-on-surface tabular-nums">
            {item.urgent_demand_units}
          </span>
        </div>
      </div>

      {/* Expiry Exposure */}
      <div className="flex flex-col gap-2">
        <h3 className="font-label text-label-sm text-secondary-text-on-bg uppercase">
          Expiry Exposure (Usable Non-Reserved Stock)
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-sm">
          {[
            { label: "Within 24 hours", units: item.expiring_24h_units, bar: "bg-error" },
            { label: "Within 72 hours", units: item.expiring_72h_units, bar: "bg-warning" },
            { label: "Within 7 days", units: item.expiring_7d_units, bar: "bg-primary" },
          ].map((bucket) => (
            <div
              key={bucket.label}
              className="border border-outline rounded-sm p-3 flex flex-col gap-1.5"
            >
              <div className="flex items-center justify-between text-body-sm font-body">
                <span className="text-secondary-text">{bucket.label}</span>
                <span className="font-mono text-mono-sm text-on-surface tabular-nums">
                  {bucket.units}u
                </span>
              </div>
              <div className="h-1.5 w-full bg-surface-container rounded-sm overflow-hidden">
                <div
                  className={`h-full ${bucket.bar}`}
                  style={{ width: `${pct(bucket.units)}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Historical Confidence & Baseline */}
      <div className="border border-outline rounded-sm p-3 flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Historical Observation Confidence
          </span>
          <Badge variant={historyConfidenceVariant(item.historical_confidence)}>
            {item.historical_confidence} ({item.observed_history_days} days)
          </Badge>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-label-sm font-mono text-secondary-text-on-bg">
          <span>
            Last Snapshot: {item.last_snapshot_date ?? "None recorded"}
          </span>
          <span>•</span>
          <span>
            Sufficiency:{" "}
            {item.historical_confidence === "INSUFFICIENT_HISTORY"
              ? `Insufficient (${item.observed_history_days}/14 days)`
              : `Sufficient (${item.observed_history_days} days)`}
          </span>
        </div>
        <p className="font-body text-body-sm text-secondary-text">
          Historical confidence reflects the quantity of valid historical daily
          snapshot observations, not certainty that a shortage will or will not
          occur.
        </p>

        {item.avg_daily_burn_7d === null &&
        item.avg_daily_burn_30d === null &&
        item.days_of_supply === null ? (
          <p className="font-body text-body-sm text-on-surface bg-surface-container-low border border-outline rounded-sm px-3 py-2">
            Insufficient historical data to calculate a reliable estimate.
          </p>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-sm pt-1">
            <div className="bg-surface-container-low border border-outline rounded-sm p-2.5">
              <span className="font-label text-label-sm text-secondary-text block">
                7-Day Avg Burn
              </span>
              <span className="font-mono text-mono-sm text-on-surface">
                {item.avg_daily_burn_7d !== null
                  ? `${item.avg_daily_burn_7d} u/day`
                  : "Insufficient historical data to calculate a reliable estimate."}
              </span>
            </div>
            <div className="bg-surface-container-low border border-outline rounded-sm p-2.5">
              <span className="font-label text-label-sm text-secondary-text block">
                30-Day Avg Burn
              </span>
              <span className="font-mono text-mono-sm text-on-surface">
                {item.avg_daily_burn_30d !== null
                  ? `${item.avg_daily_burn_30d} u/day`
                  : "Insufficient historical data to calculate a reliable estimate."}
              </span>
            </div>
            <div className="bg-surface-container-low border border-outline rounded-sm p-2.5">
              <span className="font-label text-label-sm text-secondary-text block">
                Est. Days of Supply
              </span>
              <span className="font-mono text-mono-sm text-on-surface">
                {item.days_of_supply !== null
                  ? `${item.days_of_supply} days`
                  : "Insufficient historical data to calculate a reliable estimate."}
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Historical Trend Chart (connected to backend InventoryDailySnapshot points) */}
      {item.history_points && item.history_points.length > 0 ? (
        <div className="border border-outline rounded-sm p-3 flex flex-col gap-2">
          <div className="flex items-center justify-between gap-2">
            <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
              Historical Available Stock Trend ({item.history_points.length} snapshots)
            </span>
            <span className="font-mono text-mono-sm text-secondary-text">
              {item.history_points[0].snapshot_date} →{" "}
              {item.history_points[item.history_points.length - 1].snapshot_date}
            </span>
          </div>
          {(() => {
            const pts = item.history_points!;
            const maxVal = Math.max(1, ...pts.map((p) => p.available_units));
            const width = 360;
            const height = 84;
            const stepX = pts.length > 1 ? width / (pts.length - 1) : width / 2;
            const polyline = pts
              .map((p, idx) => {
                const x = pts.length > 1 ? idx * stepX : width / 2;
                const y = height - 8 - ((p.available_units / maxVal) * (height - 18));
                return `${x.toFixed(1)},${y.toFixed(1)}`;
              })
              .join(" ");
            return (
              <div className="w-full overflow-hidden">
                <svg
                  viewBox={`0 0 ${width} ${height}`}
                  className="w-full h-24 bg-surface-container-low rounded-sm border border-outline"
                  role="img"
                  aria-label={`Historical available units trend for ${item.blood_group}`}
                >
                  <polyline
                    fill="none"
                    stroke="#c62828"
                    strokeWidth="2.5"
                    strokeLinejoin="round"
                    strokeLinecap="round"
                    points={polyline}
                  />
                  {pts.map((p, idx) => {
                    const x = pts.length > 1 ? idx * stepX : width / 2;
                    const y = height - 8 - ((p.available_units / maxVal) * (height - 18));
                    return (
                      <circle key={p.snapshot_date} cx={x} cy={y} r="3" fill="#c62828">
                        <title>{`${p.snapshot_date}: ${p.available_units} avail, ${p.fulfilled_units_day} fulfilled`}</title>
                      </circle>
                    );
                  })}
                </svg>
                <div className="flex justify-between font-mono text-mono-sm text-secondary-text mt-1">
                  <span>Start: {pts[0].available_units} u</span>
                  <span>Peak: {maxVal} u</span>
                  <span>Latest: {pts[pts.length - 1].available_units} u</span>
                </div>
              </div>
            );
          })()}
        </div>
      ) : null}

      {/* Deterministic Reasons */}
      {item.reasons.length > 0 ? (
        <div className="flex flex-col gap-1">
          <h3 className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Rule-Based Assessment Reasons
          </h3>
          <ul className="list-disc pl-5 text-body-sm font-body text-on-surface space-y-0.5">
            {item.reasons.map((reason, idx) => (
              <li key={idx}>{reason}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </aside>
  );
}
