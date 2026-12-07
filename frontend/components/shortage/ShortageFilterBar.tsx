"use client";

import type { FormEvent } from "react";
import { Button } from "@/components";
import type {
  BloodComponent,
  BloodGroup,
  HospitalPublicResponse,
} from "@/lib/api";
import type { RiskFilterValue } from "./ShortageOverviewCards";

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

interface ShortageFilterBarProps {
  isAdmin: boolean;
  hospitals: HospitalPublicResponse[];
  hospitalId: string;
  city: string;
  bloodGroup: string;
  component: string;
  includeDemo: boolean;
  riskFilter: RiskFilterValue;
  loading: boolean;
  onHospitalIdChange: (val: string) => void;
  onCityChange: (val: string) => void;
  onBloodGroupChange: (val: string) => void;
  onComponentChange: (val: string) => void;
  onIncludeDemoChange: (val: boolean) => void;
  onRiskFilterChange: (val: RiskFilterValue) => void;
  onApply: (e: FormEvent<HTMLFormElement>) => void;
  onReset: () => void;
}

export function ShortageFilterBar({
  isAdmin,
  hospitals,
  hospitalId,
  city,
  bloodGroup,
  component,
  includeDemo,
  riskFilter,
  loading,
  onHospitalIdChange,
  onCityChange,
  onBloodGroupChange,
  onComponentChange,
  onIncludeDemoChange,
  onRiskFilterChange,
  onApply,
  onReset,
}: ShortageFilterBarProps) {
  return (
    <section
      aria-label="Shortage intelligence filters"
      className="bg-surface border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-sm"
    >
      <form
        onSubmit={onApply}
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-gutter-sm items-end"
      >
        {isAdmin ? (
          <>
            <label className="lg:col-span-3 flex flex-col gap-1">
              <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
                Hospital
              </span>
              <select
                value={hospitalId}
                onChange={(e) => onHospitalIdChange(e.target.value)}
                className="h-10 px-3 bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-sm"
              >
                <option value="">All Verified Hospitals</option>
                {hospitals.map((h) => (
                  <option key={h.id} value={String(h.id)}>
                    {h.name} ({h.city})
                  </option>
                ))}
              </select>
            </label>

            <label className="lg:col-span-2 flex flex-col gap-1">
              <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
                City / Region
              </span>
              <input
                type="text"
                value={city}
                onChange={(e) => onCityChange(e.target.value)}
                placeholder="e.g. Davanagere"
                className="h-10 px-3 bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-sm"
              />
            </label>
          </>
        ) : null}

        <label
          className={`${isAdmin ? "lg:col-span-2" : "lg:col-span-3"} flex flex-col gap-1`}
        >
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

        <label
          className={`${isAdmin ? "lg:col-span-2" : "lg:col-span-4"} flex flex-col gap-1`}
        >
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

        <label
          className={`${isAdmin ? "lg:col-span-2" : "lg:col-span-3"} flex flex-col gap-1`}
        >
          <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Risk Level
          </span>
          <select
            value={riskFilter}
            onChange={(e) => onRiskFilterChange(e.target.value as RiskFilterValue)}
            className="h-10 px-3 bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-sm"
          >
            <option value="ALL">All Risk Levels</option>
            <option value="HIGH">HIGH</option>
            <option value="MODERATE">MODERATE</option>
            <option value="LOW">LOW</option>
            <option value="INSUFFICIENT_DATA">INSUFFICIENT_DATA</option>
          </select>
        </label>

        <div
          className={`${isAdmin ? "lg:col-span-1" : "lg:col-span-2"} flex items-center gap-2`}
        >
          <Button
            type="submit"
            variant="primary"
            size="md"
            fullWidth
            disabled={loading}
          >
            {loading ? "Loading..." : "Refresh"}
          </Button>
        </div>
      </form>

      <div className="flex flex-wrap items-center justify-between gap-gutter-sm pt-2 border-t border-outline">
        {isAdmin ? (
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={includeDemo}
              onChange={(e) => onIncludeDemoChange(e.target.checked)}
              className="w-4 h-4 accent-primary"
            />
            <span className="font-body text-body-sm text-on-surface">
              Include simulated demonstration facilities (explicitly labelled)
            </span>
          </label>
        ) : (
          <span className="font-body text-body-sm text-secondary-text">
            Scoped to your assigned hospital facility.
          </span>
        )}

        <button
          type="button"
          onClick={onReset}
          className="px-2.5 py-1 rounded-sm border border-outline text-label-sm font-label text-secondary-text hover:text-on-surface cursor-pointer"
        >
          Reset Filters
        </button>
      </div>
    </section>
  );
}
