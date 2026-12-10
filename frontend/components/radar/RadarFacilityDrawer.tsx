"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Badge, Button, type BadgeVariant } from "@/components";
import {
  getHospitalById,
  type BloodSearchResult,
  type HospitalPublicResponse,
} from "@/lib/api";

const COMPONENT_LABELS: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "Packed Red Blood Cells (PRBC)",
  PLATELETS: "Single Donor Platelets (SDP)",
  FFP: "Fresh Frozen Plasma (FFP)",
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

function formatDateTime(iso?: string | null): string {
  if (!iso) return "Unavailable";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(parsed);
}

interface RadarFacilityDrawerProps {
  selectedResult: BloodSearchResult | null;
  allHospitalResults: BloodSearchResult[];
  onClose: () => void;
}

export function RadarFacilityDrawer({
  selectedResult,
  allHospitalResults,
  onClose,
}: RadarFacilityDrawerProps) {
  const router = useRouter();
  const [hospitalDetail, setHospitalDetail] =
    useState<HospitalPublicResponse | null>(null);
  const [loadedHospitalId, setLoadedHospitalId] = useState<number | null>(null);
  const [requestUnits, setRequestUnits] = useState(1);

  const selectedHospitalId = selectedResult?.hospital_id ?? null;

  useEffect(() => {
    if (selectedHospitalId === null) return;
    const controller = new AbortController();

    getHospitalById(selectedHospitalId, controller.signal)
      .then((res) => {
        setHospitalDetail(res);
        setLoadedHospitalId(selectedHospitalId);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setHospitalDetail(null);
          setLoadedHospitalId(selectedHospitalId);
        }
      });

    return () => controller.abort();
  }, [selectedHospitalId]);

  const loadingDetail =
    selectedHospitalId !== null && loadedHospitalId !== selectedHospitalId;
  const activeHospitalDetail =
    selectedHospitalId !== null && hospitalDetail?.id === selectedHospitalId
      ? hospitalDetail
      : null;

  if (!selectedResult) {
    return (
      <aside className="bg-surface border border-outline rounded-sm p-gutter-md text-body-sm font-body text-secondary-text">
        Select a facility marker on the map or a card from the results list to inspect confidence details, expiry warnings, contact details, and initiate a blood request.
      </aside>
    );
  }

  function handleRequestBlood() {
    if (!selectedResult) return;
    const params = new URLSearchParams({
      hospital_id: String(selectedResult.hospital_id),
      hospital_name: selectedResult.hospital_name,
      city: selectedResult.city,
      pincode: selectedResult.pincode,
      blood_group: selectedResult.blood_group,
      component: selectedResult.component,
      units: String(requestUnits),
    });
    router.push(`/request?${params.toString()}`);
  }

  return (
    <aside
      aria-label="Selected facility details"
      className="bg-surface border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-md"
    >
      <div className="flex items-start justify-between gap-gutter-sm border-b border-outline pb-gutter-sm">
        <div className="flex flex-col gap-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <h2 className="font-headline text-title-md text-on-surface">
              {selectedResult.hospital_name}
            </h2>
            {selectedResult.is_verified_hospital ? (
              <Badge variant="success" dot>
                Verified Facility
              </Badge>
            ) : (
              <Badge variant="error">Unverified</Badge>
            )}
            {selectedResult.is_demo ? (
              <Badge variant="warning">SIMULATED DEMO DATA</Badge>
            ) : null}
            {selectedResult.available_units <= 0 ? (
              <Badge variant="neutral" dot>
                Temporarily Unavailable
              </Badge>
            ) : selectedResult.availability_status === "LOW_STOCK" ? (
              <Badge variant="warning" dot>
                Limited Stock
              </Badge>
            ) : null}
          </div>
          <p className="font-body text-body-sm text-secondary-text">
            {activeHospitalDetail?.address
              ? `${activeHospitalDetail.address}, `
              : ""}
            {selectedResult.city}, {selectedResult.state} • PIN{" "}
            {selectedResult.pincode}
            {selectedResult.stock_id ? ` • ID ${selectedResult.stock_id}` : ""}
          </p>
          {loadingDetail ? (
            <span className="font-body text-body-sm text-secondary-text">
              Loading facility contact details...
            </span>
          ) : activeHospitalDetail?.phone ? (
            <p className="font-mono text-mono-sm text-on-surface">
              Phone: {activeHospitalDetail.phone}
            </p>
          ) : null}
        </div>

        <button
          type="button"
          onClick={onClose}
          className="px-2 py-1 text-label-sm font-label text-secondary-text hover:text-on-surface border border-outline rounded-sm cursor-pointer"
        >
          Clear
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-gutter-sm">
        <div className="bg-surface-container-low border border-outline rounded-sm p-3">
          <span className="font-label text-label-sm text-secondary-text uppercase block">
            Selected Stock
          </span>
          <span className="font-headline text-title-md text-primary tabular-nums">
            {selectedResult.blood_group} • {selectedResult.available_units}u
          </span>
          <span className="font-body text-body-sm text-secondary-text block">
            {COMPONENT_LABELS[selectedResult.component] ?? selectedResult.component}
          </span>
        </div>

        <div className="bg-surface-container-low border border-outline rounded-sm p-3">
          <span className="font-label text-label-sm text-secondary-text uppercase block">
            Confidence
          </span>
          <div className="mt-1">
            <Badge
              variant={confidenceBadgeVariant(selectedResult.confidence_level)}
              dot
            >
              {selectedResult.confidence_level}
            </Badge>
          </div>
        </div>

        <div className="bg-surface-container-low border border-outline rounded-sm p-3">
          <span className="font-label text-label-sm text-secondary-text uppercase block">
            Freshness
          </span>
          <span className="font-label text-label-md text-on-surface block mt-1">
            {selectedResult.freshness_status}
          </span>
          <span className="font-body text-body-sm text-secondary-text block">
            Updated {formatDateTime(selectedResult.last_inventory_update)}
          </span>
        </div>

        <div className="bg-surface-container-low border border-outline rounded-sm p-3">
          <span className="font-label text-label-sm text-secondary-text uppercase block">
            Distance
          </span>
          <span className="font-mono text-mono-md text-on-surface block mt-1">
            {selectedResult.distance_km !== null &&
            selectedResult.distance_km !== undefined
              ? `${selectedResult.distance_km} km`
              : "N/A"}
          </span>
          <span className="font-body text-body-sm text-secondary-text block">
            {selectedResult.distance_label || "Select origin to measure"}
          </span>
        </div>
      </div>

      {selectedResult.expiring_soon_units > 0 || selectedResult.earliest_expiry_at ? (
        <div className="bg-warning-container/60 border border-warning rounded-sm px-3 py-2 text-body-sm font-body text-on-warning-container">
          <strong>Expiry Notice:</strong>{" "}
          {selectedResult.expiring_soon_units > 0
            ? `${selectedResult.expiring_soon_units} unit(s) expire within 72h. `
            : ""}
          {selectedResult.earliest_expiry_at
            ? `Earliest batch expiry: ${formatDateTime(selectedResult.earliest_expiry_at)}.`
            : ""}
        </div>
      ) : null}

      {selectedResult.confidence_reasons.length > 0 ? (
        <div className="flex flex-col gap-1">
          <h3 className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Rule-Based Confidence Assessment
          </h3>
          <ul className="list-disc pl-5 text-body-sm font-body text-on-surface space-y-0.5">
            {selectedResult.confidence_reasons.map((reason, idx) => (
              <li key={idx}>{reason}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {allHospitalResults.length > 1 ? (
        <div className="flex flex-col gap-1">
          <h3 className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Other Matching Inventory at This Facility
          </h3>
          <div className="divide-y divide-outline border border-outline rounded-sm">
            {allHospitalResults.map((entry) => (
              <div
                key={`${entry.hospital_id}-${entry.blood_group}-${entry.component}`}
                className="px-3 py-1.5 flex items-center justify-between text-body-sm font-body"
              >
                <span>
                  {entry.blood_group} •{" "}
                  {COMPONENT_LABELS[entry.component] ?? entry.component}
                </span>
                <span className="font-mono text-mono-sm tabular-nums">
                  {entry.available_units}u
                </span>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap items-end justify-between gap-gutter-sm pt-gutter-sm border-t border-outline">
        <label className="flex flex-col gap-1">
          <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
            Units to Request
          </span>
          <input
            type="number"
            min={1}
            max={Math.max(1, Math.min(10, selectedResult.available_units))}
            value={requestUnits}
            onChange={(e) => {
              const val = Number(e.target.value);
              setRequestUnits(Number.isFinite(val) && val >= 1 ? val : 1);
            }}
            className="w-24 h-10 px-3 bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-sm"
          />
        </label>

        <div className="flex flex-col items-end gap-1">
          <Button
            variant="primary"
            size="md"
            disabled={selectedResult.available_units <= 0}
            onClick={handleRequestBlood}
          >
            {selectedResult.available_units <= 0
              ? "Temporarily Unavailable"
              : "Request Blood"}
          </Button>
          <span className="font-body text-body-sm text-secondary-text">
            {selectedResult.available_units <= 0
              ? "0 units currently unreserved at this facility."
              : "Redirects to the authenticated patient request workflow (`/request`)."}
          </span>
        </div>
      </div>
    </aside>
  );
}
