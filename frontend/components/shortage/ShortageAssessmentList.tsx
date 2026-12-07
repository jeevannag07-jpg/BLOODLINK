"use client";

import { Badge, type BadgeVariant } from "@/components";
import type { ShortageRiskItem } from "@/lib/api";

const COMPONENT_SHORT: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "PRBC",
  PLATELETS: "Platelets",
  FFP: "FFP",
};

const SHORTAGE_TYPE_LABELS: Record<string, string> = {
  CURRENT_SHORTAGE: "Current Shortage",
  PROJECTED_SHORTAGE: "Projected Shortage",
  ADEQUATE: "Adequate",
  INSUFFICIENT_DATA: "Insufficient Data",
};

export function riskBadgeVariant(level: string): BadgeVariant {
  switch (level) {
    case "HIGH":
      return "error";
    case "MODERATE":
      return "warning";
    case "LOW":
      return "success";
    case "INSUFFICIENT_DATA":
    default:
      return "neutral";
  }
}

export function historyConfidenceVariant(conf: string): BadgeVariant {
  switch (conf) {
    case "HIGH_HISTORY":
      return "success";
    case "MODERATE_HISTORY":
    case "LOW_HISTORY":
      return "warning";
    case "INSUFFICIENT_HISTORY":
    default:
      return "neutral";
  }
}

export function getShortageRowKey(item: ShortageRiskItem): string {
  return `${item.hospital_id}-${item.blood_group}-${item.component}`;
}

interface ShortageAssessmentListProps {
  items: ShortageRiskItem[];
  selectedKey: string | null;
  onSelect: (item: ShortageRiskItem) => void;
}

export function ShortageAssessmentList({
  items,
  selectedKey,
  onSelect,
}: ShortageAssessmentListProps) {
  return (
    <div className="bg-surface border border-outline rounded-sm overflow-hidden">
      {/* Desktop Table */}
      <div className="hidden md:block overflow-x-auto">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="bg-surface-container-low border-b border-outline">
              <th className="px-3 py-2.5 font-label text-label-sm text-secondary-text-on-bg uppercase">
                Facility
              </th>
              <th className="px-3 py-2.5 font-label text-label-sm text-secondary-text-on-bg uppercase">
                Group / Comp
              </th>
              <th className="px-3 py-2.5 font-label text-label-sm text-secondary-text-on-bg uppercase text-right">
                Usable
              </th>
              <th className="px-3 py-2.5 font-label text-label-sm text-secondary-text-on-bg uppercase text-right">
                Reserved
              </th>
              <th className="px-3 py-2.5 font-label text-label-sm text-secondary-text-on-bg uppercase text-right">
                Open Demand
              </th>
              <th className="px-3 py-2.5 font-label text-label-sm text-secondary-text-on-bg uppercase">
                Risk &amp; Type
              </th>
              <th className="px-3 py-2.5 font-label text-label-sm text-secondary-text-on-bg uppercase">
                History
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-outline">
            {items.map((item) => {
              const key = getShortageRowKey(item);
              const isSelected = key === selectedKey;
              return (
                <tr
                  key={key}
                  tabIndex={0}
                  onClick={() => onSelect(item)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelect(item);
                    }
                  }}
                  aria-selected={isSelected}
                  className={`cursor-pointer transition-colors ${
                    isSelected
                      ? "bg-primary-container/25"
                      : "hover:bg-surface-container-low"
                  }`}
                >
                  <td className="px-3 py-2.5 align-top">
                    <div className="flex flex-col gap-0.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-label text-label-md text-on-surface">
                          {item.hospital_name}
                        </span>
                        {item.is_demo ? (
                          <Badge variant="warning">SIMULATED / DEMO</Badge>
                        ) : (
                          <Badge variant="neutral">OPERATIONAL</Badge>
                        )}
                      </div>
                      <span className="font-body text-body-sm text-secondary-text">
                        {item.city}, {item.state}
                      </span>
                    </div>
                  </td>

                  <td className="px-3 py-2.5 align-top whitespace-nowrap">
                    <span className="font-headline text-title-sm text-primary block">
                      {item.blood_group}
                    </span>
                    <span className="font-body text-body-sm text-secondary-text">
                      {COMPONENT_SHORT[item.component] ?? item.component}
                    </span>
                  </td>

                  <td className="px-3 py-2.5 align-top text-right font-mono text-mono-sm text-on-surface tabular-nums">
                    {item.available_units}u
                  </td>

                  <td className="px-3 py-2.5 align-top text-right font-mono text-mono-sm text-secondary-text tabular-nums">
                    {item.reserved_units}u
                  </td>

                  <td className="px-3 py-2.5 align-top text-right font-mono text-mono-sm text-on-surface tabular-nums">
                    {item.outstanding_demand_units}u
                  </td>

                  <td className="px-3 py-2.5 align-top">
                    <div className="flex flex-col items-start gap-1">
                      <Badge variant={riskBadgeVariant(item.risk_level)} dot>
                        {item.risk_level}
                      </Badge>
                      <span className="font-body text-body-sm text-secondary-text">
                        {SHORTAGE_TYPE_LABELS[item.shortage_type] ?? item.shortage_type}
                      </span>
                    </div>
                  </td>

                  <td className="px-3 py-2.5 align-top">
                    <Badge
                      variant={historyConfidenceVariant(item.historical_confidence)}
                    >
                      {item.historical_confidence}
                    </Badge>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Mobile Stacked Cards */}
      <div className="md:hidden divide-y divide-outline">
        {items.map((item) => {
          const key = getShortageRowKey(item);
          const isSelected = key === selectedKey;
          return (
            <button
              key={key}
              type="button"
              onClick={() => onSelect(item)}
              className={`w-full text-left p-gutter-md flex flex-col gap-2 cursor-pointer ${
                isSelected ? "bg-primary-container/25" : "bg-surface"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex flex-col gap-0.5">
                  <span className="font-label text-label-md text-on-surface">
                    {item.hospital_name}
                  </span>
                  <span className="font-body text-body-sm text-secondary-text">
                    {item.city}, {item.state}
                  </span>
                </div>
                <span className="font-headline text-title-md text-primary shrink-0">
                  {item.blood_group} • {COMPONENT_SHORT[item.component] ?? item.component}
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <Badge variant={riskBadgeVariant(item.risk_level)} dot>
                  {item.risk_level}
                </Badge>
                <Badge variant={historyConfidenceVariant(item.historical_confidence)}>
                  {item.historical_confidence}
                </Badge>
                {item.is_demo ? (
                  <Badge variant="warning">SIMULATED / DEMO</Badge>
                ) : (
                  <Badge variant="neutral">OPERATIONAL</Badge>
                )}
              </div>

              <div className="grid grid-cols-3 gap-2 pt-1 text-body-sm font-body text-secondary-text-on-bg">
                <span>
                  Usable: <strong className="font-mono text-on-surface">{item.available_units}u</strong>
                </span>
                <span>
                  Reserved: <strong className="font-mono text-on-surface">{item.reserved_units}u</strong>
                </span>
                <span>
                  Demand: <strong className="font-mono text-on-surface">{item.outstanding_demand_units}u</strong>
                </span>
              </div>

              {item.reasons.length > 0 ? (
                <p className="font-body text-body-sm text-secondary-text line-clamp-2">
                  {item.reasons[0]}
                </p>
              ) : null}
            </button>
          );
        })}
      </div>
    </div>
  );
}
