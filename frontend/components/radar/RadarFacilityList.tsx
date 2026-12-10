"use client";

import { Badge, type BadgeVariant } from "@/components";
import type { BloodSearchResult } from "@/lib/api";

const COMPONENT_SHORT: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "PRBC",
  PLATELETS: "Platelets",
  FFP: "FFP",
};

function confidenceBadgeVariant(level: string): BadgeVariant {
  switch (level) {
    case "HIGH CONFIDENCE":
      return "success";
    case "MODERATE CONFIDENCE":
      return "warning";
    case "LOW CONFIDENCE":
    case "UNVERIFIED":
    default:
      return "error";
  }
}

function freshnessVariant(status: string): BadgeVariant {
  if (status === "FRESH") return "success";
  if (status === "AGING") return "warning";
  return "error";
}

export function getRadarRowKey(item: BloodSearchResult): string {
  return `${item.hospital_id}-${item.blood_group}-${item.component}`;
}

interface RadarFacilityListProps {
  results: BloodSearchResult[];
  selectedRowKey: string | null;
  onSelectResult: (result: BloodSearchResult) => void;
}

export function RadarFacilityList({
  results,
  selectedRowKey,
  onSelectResult,
}: RadarFacilityListProps) {
  return (
    <div
      className="flex flex-col gap-gutter-sm max-h-[540px] overflow-y-auto pr-1"
      aria-label="Matching blood bank facilities"
    >
      {results.map((item) => {
        const key = getRadarRowKey(item);
        const isSelected = key === selectedRowKey;
        const hasCoords =
          typeof item.latitude === "number" &&
          typeof item.longitude === "number" &&
          Number.isFinite(item.latitude) &&
          Number.isFinite(item.longitude);

        return (
          <button
            key={key}
            type="button"
            onClick={() => onSelectResult(item)}
            className={`w-full text-left bg-surface border rounded-sm p-gutter-md transition-colors cursor-pointer flex flex-col gap-2 ${
              isSelected
                ? "border-primary ring-1 ring-primary bg-primary-container/20"
                : "border-outline hover:border-outline-strong"
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex flex-col gap-1">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-headline text-title-sm text-on-surface">
                    #{item.rank_position} {item.hospital_name}
                  </span>
                  {item.is_demo ? <Badge variant="warning">SIMULATED DEMO DATA</Badge> : null}
                </div>
                <span className="font-body text-body-sm text-secondary-text">
                  {item.city}, {item.state} • PIN {item.pincode}
                  {item.stock_id ? ` • ${item.stock_id}` : ""}
                </span>
              </div>

              <div className="text-right shrink-0">
                <div
                  className={`font-headline text-title-md tabular-nums ${
                    item.available_units <= 0 ? "text-secondary-text" : "text-primary"
                  }`}
                >
                  {item.available_units}{" "}
                  <span className="font-body text-body-sm text-secondary-text">
                    {item.available_units === 1 ? "unit" : "units"}
                  </span>
                </div>
                <div className="font-label text-label-sm text-on-surface">
                  {item.blood_group} • {COMPONENT_SHORT[item.component] ?? item.component}
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {item.available_units <= 0 ? (
                <Badge variant="neutral" dot>
                  Temporarily Unavailable
                </Badge>
              ) : item.availability_status === "LOW_STOCK" ? (
                <Badge variant="warning" dot>
                  Limited Stock
                </Badge>
              ) : null}
              <Badge variant={confidenceBadgeVariant(item.confidence_level)} dot>
                {item.confidence_level}
              </Badge>
              <Badge variant={freshnessVariant(item.freshness_status)}>
                {item.freshness_status}
              </Badge>
              {item.expiring_soon_units > 0 ? (
                <Badge variant="warning">
                  {item.expiring_soon_units} expiring &lt;72h
                </Badge>
              ) : null}
              {!item.fulfills_requested_quantity ? (
                <Badge variant="warning">Partial Stock</Badge>
              ) : null}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 text-body-sm font-body text-secondary-text-on-bg">
              {item.distance_km !== null && item.distance_km !== undefined ? (
                <span>
                  <strong className="text-on-surface font-mono">
                    {item.distance_km} km
                  </strong>{" "}
                  • {item.distance_label || "Straight-line distance"}
                </span>
              ) : (
                <span>
                  {hasCoords
                    ? "Select a town or PIN to compute distance"
                    : "Coordinates unavailable (listed without map pin)"}
                </span>
              )}
            </div>

            {item.recommendation_reasons.length > 0 ? (
              <p className="text-body-sm font-body text-secondary-text line-clamp-2">
                {item.recommendation_reasons.slice(0, 2).join(" ")}
              </p>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
