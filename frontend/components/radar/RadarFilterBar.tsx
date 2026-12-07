"use client";

import type { FormEvent } from "react";
import { AlertBanner, Button } from "@/components";
import type {
  BloodComponent,
  BloodGroup,
  LocationResolveResponse,
} from "@/lib/api";

const BLOOD_GROUPS: BloodGroup[] = [
  "O-",
  "O+",
  "A+",
  "A-",
  "B+",
  "B-",
  "AB+",
  "AB-",
];

const BLOOD_COMPONENTS: Array<{ value: BloodComponent; label: string }> = [
  { value: "PRBC", label: "Packed Red Blood Cells (PRBC)" },
  { value: "WHOLE_BLOOD", label: "Whole Blood" },
  { value: "PLATELETS", label: "Single Donor Platelets (SDP)" },
  { value: "FFP", label: "Fresh Frozen Plasma (FFP)" },
];

const RADIUS_OPTIONS = [5, 10, 20, 50, 100];

const QUICK_TOWNS = [
  "Davanagere",
  "Harihar",
  "Chitradurga",
  "Ranebennur",
  "Honnali",
  "Hubballi",
];

interface RadarFilterBarProps {
  bloodGroup: string;
  component: string;
  minUnits: number;
  includePartial: boolean;
  locationQuery: string;
  radiusKm: number;
  hasOrigin: boolean;
  resolvingLocation: boolean;
  geolocating: boolean;
  resolvedLocation: LocationResolveResponse | null;
  locationNotice: string | null;
  onBloodGroupChange: (val: string) => void;
  onComponentChange: (val: string) => void;
  onMinUnitsChange: (val: number) => void;
  onIncludePartialChange: (val: boolean) => void;
  onLocationQueryChange: (val: string) => void;
  onRadiusChange: (val: number) => void;
  onQuickTownSelect: (town: string) => void;
  onUseMyLocation: () => void;
  onClearLocation: () => void;
  onSubmit: (e: FormEvent<HTMLFormElement>) => void;
}

export function RadarFilterBar({
  bloodGroup,
  component,
  minUnits,
  includePartial,
  locationQuery,
  radiusKm,
  hasOrigin,
  resolvingLocation,
  geolocating,
  resolvedLocation,
  locationNotice,
  onBloodGroupChange,
  onComponentChange,
  onMinUnitsChange,
  onIncludePartialChange,
  onLocationQueryChange,
  onRadiusChange,
  onQuickTownSelect,
  onUseMyLocation,
  onClearLocation,
  onSubmit,
}: RadarFilterBarProps) {
  return (
    <section
      aria-label="Blood Radar search filters"
      className="bg-surface border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-md"
    >
      <form
        onSubmit={onSubmit}
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-gutter-sm items-end"
      >
        <label className="lg:col-span-2 flex flex-col gap-1">
          <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Blood Group
          </span>
          <select
            value={bloodGroup}
            onChange={(e) => onBloodGroupChange(e.target.value)}
            className="h-10 px-3 bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-sm"
          >
            <option value="">All Groups</option>
            {BLOOD_GROUPS.map((bg) => (
              <option key={bg} value={bg}>
                {bg}
              </option>
            ))}
          </select>
        </label>

        <label className="lg:col-span-2 flex flex-col gap-1">
          <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Component
          </span>
          <select
            value={component}
            onChange={(e) => onComponentChange(e.target.value)}
            className="h-10 px-3 bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-sm"
          >
            <option value="">All Components</option>
            {BLOOD_COMPONENTS.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </label>

        <label className="lg:col-span-3 flex flex-col gap-1">
          <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Town or PIN Code
          </span>
          <input
            type="text"
            value={locationQuery}
            onChange={(e) => onLocationQueryChange(e.target.value)}
            placeholder="e.g. Davanagere or 577001"
            className="h-10 px-3 bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-sm"
          />
        </label>

        <label className="lg:col-span-2 flex flex-col gap-1">
          <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Radius (km)
          </span>
          <select
            value={radiusKm}
            onChange={(e) => onRadiusChange(Number(e.target.value))}
            disabled={!hasOrigin && !locationQuery.trim()}
            className="h-10 px-3 bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-sm disabled:opacity-60"
          >
            {RADIUS_OPTIONS.map((r) => (
              <option key={r} value={r}>
                Within {r} km
              </option>
            ))}
          </select>
        </label>

        <label className="lg:col-span-1 flex flex-col gap-1">
          <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Min Units
          </span>
          <input
            type="number"
            min={1}
            max={100}
            value={minUnits}
            onChange={(e) => {
              const parsed = Number(e.target.value);
              onMinUnitsChange(Number.isFinite(parsed) && parsed >= 1 ? parsed : 1);
            }}
            className="h-10 px-3 bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-sm"
          />
        </label>

        <div className="lg:col-span-2 flex items-center gap-2">
          <Button
            type="submit"
            variant="primary"
            size="md"
            fullWidth
            disabled={resolvingLocation}
          >
            {resolvingLocation ? "Scanning..." : "Scan Radar"}
          </Button>
        </div>
      </form>

      <div className="flex flex-wrap items-center justify-between gap-gutter-sm pt-2 border-t border-outline">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-label text-label-sm text-secondary-text">
            Quick towns:
          </span>
          {QUICK_TOWNS.map((town) => (
            <button
              key={town}
              type="button"
              onClick={() => onQuickTownSelect(town)}
              className="px-2.5 py-1 rounded-sm border border-outline bg-surface-container-low hover:bg-surface-container text-label-sm font-label text-on-surface cursor-pointer"
            >
              {town}
            </button>
          ))}
          <button
            type="button"
            onClick={onUseMyLocation}
            disabled={geolocating}
            className="px-2.5 py-1 rounded-sm border border-primary/40 bg-primary-container text-on-primary-container hover:bg-primary/15 text-label-sm font-label cursor-pointer disabled:opacity-60"
          >
            {geolocating ? "Locating..." : "Use My Location"}
          </button>
          {hasOrigin || locationQuery.trim() ? (
            <button
              type="button"
              onClick={onClearLocation}
              className="px-2.5 py-1 rounded-sm border border-outline text-label-sm font-label text-secondary-text hover:text-on-surface cursor-pointer"
            >
              Clear Location
            </button>
          ) : null}
        </div>

        <label className="inline-flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={includePartial}
            onChange={(e) => onIncludePartialChange(e.target.checked)}
            className="w-4 h-4 accent-primary"
          />
          <span className="font-body text-body-sm text-on-surface">
            Include partial stock
          </span>
        </label>
      </div>

      {resolvedLocation && resolvedLocation.matched ? (
        <div className="text-body-sm font-body text-secondary-text-on-bg bg-surface-container-low border border-outline rounded-sm px-3 py-2 flex flex-wrap items-center justify-between gap-2">
          <span>
            Origin: <strong className="text-on-surface">{resolvedLocation.label}</strong>
          </span>
          {resolvedLocation.is_approximate ? (
            <span className="text-warning font-label text-label-sm">
              {resolvedLocation.message ||
                "Approximate regional reference; not an exact PIN centroid."}
            </span>
          ) : null}
        </div>
      ) : null}

      {locationNotice ? (
        <AlertBanner variant="warning" title="Location notice">
          {locationNotice}
        </AlertBanner>
      ) : null}
    </section>
  );
}
