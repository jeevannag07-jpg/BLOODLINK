"use client";

import type { ShortageRiskItem } from "@/lib/api";

export type RiskFilterValue =
  | "ALL"
  | "HIGH"
  | "MODERATE"
  | "LOW"
  | "INSUFFICIENT_DATA";

interface ShortageOverviewCardsProps {
  items: ShortageRiskItem[];
  activeRiskFilter: RiskFilterValue;
  onSelectRiskFilter: (value: RiskFilterValue) => void;
}

const CARD_CONFIG: Array<{
  key: Exclude<RiskFilterValue, "ALL">;
  label: string;
  description: string;
  accentClass: string;
  activeBorder: string;
}> = [
  {
    key: "HIGH",
    label: "High Risk",
    description: "Current shortage or imminent <=24h / <=2d supply",
    accentClass: "text-error",
    activeBorder: "border-error ring-1 ring-error bg-error-container/25",
  },
  {
    key: "MODERATE",
    label: "Moderate Risk",
    description: "Low buffer, 72h expiry exposure, or <=5d supply",
    accentClass: "text-warning",
    activeBorder: "border-warning ring-1 ring-warning bg-warning-container/25",
  },
  {
    key: "LOW",
    label: "Low Risk",
    description: "Usable stock exceeds buffer and open demand",
    accentClass: "text-success",
    activeBorder: "border-success ring-1 ring-success bg-success-container/25",
  },
  {
    key: "INSUFFICIENT_DATA",
    label: "Insufficient Data",
    description: "No active stock, open demand, or baseline history",
    accentClass: "text-secondary-text-on-bg",
    activeBorder: "border-outline-strong ring-1 ring-outline-strong bg-surface-container",
  },
];

export function ShortageOverviewCards({
  items,
  activeRiskFilter,
  onSelectRiskFilter,
}: ShortageOverviewCardsProps) {
  const counts: Record<Exclude<RiskFilterValue, "ALL">, number> = {
    HIGH: 0,
    MODERATE: 0,
    LOW: 0,
    INSUFFICIENT_DATA: 0,
  };

  for (const item of items) {
    if (item.risk_level in counts) {
      counts[item.risk_level as Exclude<RiskFilterValue, "ALL">] += 1;
    }
  }

  return (
    <section
      aria-label="Shortage risk overview counts"
      className="grid grid-cols-2 lg:grid-cols-4 gap-gutter-sm"
    >
      {CARD_CONFIG.map((cfg) => {
        const isActive = activeRiskFilter === cfg.key;
        const count = counts[cfg.key];
        return (
          <button
            key={cfg.key}
            type="button"
            aria-pressed={isActive}
            onClick={() => onSelectRiskFilter(isActive ? "ALL" : cfg.key)}
            className={`text-left bg-surface border rounded-sm p-gutter-md transition-colors cursor-pointer flex flex-col gap-1 ${
              isActive
                ? cfg.activeBorder
                : "border-outline hover:border-outline-strong"
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
                {cfg.label}
              </span>
              {isActive ? (
                <span className="font-label text-label-sm text-primary">
                  Filtered
                </span>
              ) : null}
            </div>
            <span
              className={`font-headline text-headline-md tabular-nums ${cfg.accentClass}`}
            >
              {count}
            </span>
            <span className="font-body text-body-sm text-secondary-text">
              {cfg.description}
            </span>
          </button>
        );
      })}
    </section>
  );
}
