"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertBanner,
  Badge,
  Button,
  DataTable,
  EmptyState,
  ErrorState,
  LoadingState,
  Modal,
  type BadgeVariant,
  type DataTableColumn,
} from "@/components";
import { SearchIcon } from "@/components/ui/Icons";
import {
  ApiClientError,
  searchBloodInventory,
  type BloodComponent,
  type BloodGroup,
  type BloodSearchResponse,
  type BloodSearchResult,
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

const BLOOD_COMPONENTS: Array<{ value: BloodComponent; label: string; short: string }> = [
  { value: "PRBC", label: "Packed Red Blood Cells (PRBC)", short: "PRBC" },
  { value: "PLATELETS", label: "Single Donor Platelets (SDP)", short: "Platelets" },
  { value: "FFP", label: "Fresh Frozen Plasma (FFP)", short: "FFP" },
  { value: "WHOLE_BLOOD", label: "Whole Blood", short: "Whole Blood" },
];

const COMPONENT_LABELS: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "Packed Red Blood Cells (PRBC)",
  PLATELETS: "Single Donor Platelets (SDP)",
  FFP: "Fresh Frozen Plasma (FFP)",
};

const COMPONENT_SHORT: Record<string, string> = {
  WHOLE_BLOOD: "Whole Blood",
  PRBC: "PRBC",
  PLATELETS: "Platelets",
  FFP: "FFP",
};

const PAGE_SIZE = 20;

const REFERENCE_POINTS: Record<string, { label: string; lat: number; lon: number }> = {
  DAVANAGERE: { label: "Davanagere", lat: 14.4666, lon: 75.9242 },
  HARIHAR: { label: "Harihar", lat: 14.5134, lon: 75.8039 },
  CHITRADURGA: { label: "Chitradurga", lat: 14.23, lon: 76.4 },
  RANEBENNUR: { label: "Ranebennur", lat: 14.6212, lon: 75.6346 },
  HONNALI: { label: "Honnali", lat: 14.2373, lon: 75.6496 },
  HUBBALLI: { label: "Hubballi", lat: 15.3478, lon: 75.1338 },
};

function formatUpdatedTimestamp(isoString?: string | null): string {
  if (!isoString) return "Timestamp unavailable";
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) {
    return isoString;
  }
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(parsed);
}

function parseLocationFilter(rawLocation: string): {
  city?: string;
  pincode?: string;
} {
  const cleaned = rawLocation.trim();
  if (!cleaned) {
    return {};
  }
  if (/^\d{4,10}$/.test(cleaned)) {
    return { pincode: cleaned };
  }
  return { city: cleaned };
}

function AvailabilityBadge({
  status,
  stockLevel,
}: {
  status: string;
  stockLevel?: string;
}) {
  if (status === "PARTIAL_STOCK") {
    return (
      <Badge variant="warning" dot>
        Partial Stock
      </Badge>
    );
  }
  if (status === "LOW_STOCK" || stockLevel === "LOW") {
    return (
      <Badge variant="warning" dot>
        Low Stock
      </Badge>
    );
  }
  if (stockLevel === "MODERATE") {
    return (
      <Badge variant="neutral" dot>
        Moderate Stock
      </Badge>
    );
  }
  return (
    <Badge variant="success" dot>
      Adequate Stock
    </Badge>
  );
}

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

function getRowId(item: BloodSearchResult): string {
  return `${item.hospital_id}-${item.blood_group}-${item.component}`;
}

export function BloodSearchClient() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const initialGroup = searchParams.get("blood_group") ?? "";
  const initialLocation =
    searchParams.get("location") ??
    searchParams.get("city") ??
    searchParams.get("pincode") ??
    "";
  const initialComponent = searchParams.get("component") ?? "";
  const initialMinUnits = Number(searchParams.get("min_units") ?? "1") || 1;

  const [bloodGroup, setBloodGroup] = useState<string>(
    BLOOD_GROUPS.includes(initialGroup as BloodGroup) ? initialGroup : ""
  );
  const [location, setLocation] = useState<string>(initialLocation);
  const [component, setComponent] = useState<string>(
    BLOOD_COMPONENTS.some((c) => c.value === initialComponent)
      ? initialComponent
      : ""
  );
  const [minUnits, setMinUnits] = useState<number>(
    initialMinUnits >= 1 ? initialMinUnits : 1
  );

  // Client-side secondary filter & sort controls over returned API page
  const [includePartial, setIncludePartial] = useState<boolean>(false);
  const [refPoint, setRefPoint] = useState<string>("");
  const [availabilityFilter, setAvailabilityFilter] = useState<string>("ALL");
  const [sortBy, setSortBy] = useState<
    "recommended" | "updated" | "units" | "name"
  >("recommended");
  const [pageSkip, setPageSkip] = useState<number>(0);

  const [activeQuery, setActiveQuery] = useState<{
    bloodGroup: string;
    location: string;
    component: string;
    minUnits: number;
    includePartial: boolean;
    refPoint: string;
    skip: number;
    attempt: number;
  }>({
    bloodGroup: BLOOD_GROUPS.includes(initialGroup as BloodGroup)
      ? initialGroup
      : "",
    location: initialLocation,
    component: BLOOD_COMPONENTS.some((c) => c.value === initialComponent)
      ? initialComponent
      : "",
    minUnits: initialMinUnits >= 1 ? initialMinUnits : 1,
    includePartial: false,
    refPoint: "",
    skip: 0,
    attempt: 0,
  });

  const [data, setData] = useState<BloodSearchResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [selectedRowKey, setSelectedRowKey] = useState<string | null>(null);

  // Request Blood Modal state (navigates to /request on confirm)
  const [requestModalOpen, setRequestModalOpen] = useState<boolean>(false);
  const [requestUnits, setRequestUnits] = useState<number>(1);

  useEffect(() => {
    const controller = new AbortController();
    const { city, pincode } = parseLocationFilter(activeQuery.location);
    const coords = activeQuery.refPoint
      ? REFERENCE_POINTS[activeQuery.refPoint]
      : undefined;

    searchBloodInventory(
      {
        blood_group: activeQuery.bloodGroup
          ? (activeQuery.bloodGroup as BloodGroup)
          : undefined,
        city,
        pincode,
        component: activeQuery.component
          ? (activeQuery.component as BloodComponent)
          : undefined,
        min_units: activeQuery.minUnits >= 1 ? activeQuery.minUnits : 1,
        include_partial: activeQuery.includePartial,
        user_lat: coords?.lat,
        user_lon: coords?.lon,
        skip: 0,
        limit: 100,
      },
      controller.signal
    )
      .then((response) => {
        setData(response);
        setErrorMessage(null);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") {
          return;
        }
        const message =
          error instanceof ApiClientError
            ? error.message
            : "Unable to load blood availability right now.";
        setErrorMessage(message);
        setData(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [activeQuery]);

  const filteredResults = useMemo(() => {
    const raw = data?.results ?? [];
    const filtered = raw.filter((item) => {
      const level =
        item.stock_level ??
        (item.available_units <= 3
          ? "LOW"
          : item.available_units <= 9
          ? "MODERATE"
          : "ADEQUATE");
      if (availabilityFilter === "ADEQUATE") {
        return level === "ADEQUATE" && item.availability_status !== "PARTIAL_STOCK";
      }
      if (availabilityFilter === "MODERATE") {
        return level === "MODERATE" && item.availability_status !== "PARTIAL_STOCK";
      }
      if (availabilityFilter === "LOW_STOCK") {
        return item.availability_status === "LOW_STOCK" || level === "LOW";
      }
      return true;
    });

    return [...filtered].sort((a, b) => {
      if (sortBy === "recommended") {
        return a.rank_position - b.rank_position;
      }
      if (sortBy === "units") {
        return b.available_units - a.available_units;
      }
      if (sortBy === "name") {
        return a.hospital_name.localeCompare(b.hospital_name);
      }
      const timeA = a.last_inventory_update
        ? new Date(a.last_inventory_update).getTime()
        : 0;
      const timeB = b.last_inventory_update
        ? new Date(b.last_inventory_update).getTime()
        : 0;
      return timeB - timeA;
    });
  }, [data, availabilityFilter, sortBy]);

  const paginatedResults = useMemo(
    () => filteredResults.slice(pageSkip, pageSkip + PAGE_SIZE),
    [filteredResults, pageSkip]
  );

  const selectedResult = useMemo(() => {
    if (paginatedResults.length === 0) return null;
    if (selectedRowKey) {
      const match = paginatedResults.find((r) => getRowId(r) === selectedRowKey);
      if (match) return match;
    }
    return paginatedResults[0];
  }, [paginatedResults, selectedRowKey]);

  const hospitalBreakdown = useMemo(() => {
    if (!selectedResult || !data?.results) return [];
    return data.results.filter(
      (r) => r.hospital_id === selectedResult.hospital_id
    );
  }, [selectedResult, data]);

  function runQuery(next: {
    bloodGroup: string;
    location: string;
    component: string;
    minUnits: number;
    includePartial: boolean;
    refPoint?: string;
    skip: number;
  }) {
    setLoading(true);
    setErrorMessage(null);
    setPageSkip(next.skip);
    setActiveQuery((prev) => ({
      ...next,
      refPoint: next.refPoint !== undefined ? next.refPoint : prev.refPoint,
      attempt: prev.attempt + 1,
    }));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    runQuery({
      bloodGroup,
      location,
      component,
      minUnits,
      includePartial,
      refPoint,
      skip: 0,
    });
  }

  function handleReset() {
    setBloodGroup("");
    setLocation("");
    setComponent("");
    setMinUnits(1);
    setIncludePartial(false);
    setRefPoint("");
    setAvailabilityFilter("ALL");
    setSortBy("recommended");
    setPageSkip(0);
    setSelectedRowKey(null);
    runQuery({
      bloodGroup: "",
      location: "",
      component: "",
      minUnits: 1,
      includePartial: false,
      refPoint: "",
      skip: 0,
    });
  }

  function handleRetry() {
    runQuery({
      bloodGroup: activeQuery.bloodGroup,
      location: activeQuery.location,
      component: activeQuery.component,
      minUnits: activeQuery.minUnits,
      includePartial: activeQuery.includePartial,
      skip: activeQuery.skip,
    });
  }

  function openRequestDialog(item: BloodSearchResult) {
    setSelectedRowKey(getRowId(item));
    setRequestUnits(1);
    setRequestModalOpen(true);
  }

  function handleContinueToRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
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

    setRequestModalOpen(false);
    router.push(`/request?${params.toString()}`);
  }

  const total = filteredResults.length;
  const skip = pageSkip;
  const hasNext = skip + PAGE_SIZE < total;
  const hasPrev = skip > 0;

  const columns: DataTableColumn<BloodSearchResult>[] = [
    {
      key: "hospital",
      header: "Hospital",
      render: (item) => (
        <div className="flex flex-col gap-0.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="font-headline text-title-md text-on-surface">
              {item.hospital_name}
            </span>
            {item.is_demo ? <Badge variant="warning">SIMULATED DEMO DATA</Badge> : null}
          </div>
          <span className="font-label text-label-sm text-success">
            {item.is_demo ? "Simulated Demo Facility" : "Verified Blood Bank"}
            {item.stock_id ? ` • ${item.stock_id}` : ""}
          </span>
        </div>
      ),
    },
    {
      key: "location",
      header: "Location",
      render: (item) => (
        <div className="flex flex-col">
          <span className="font-body text-body-sm text-on-surface">
            {item.city}, {item.state}
          </span>
          <span className="font-mono text-mono-sm text-secondary-text tabular-nums">
            PIN {item.pincode}
            {item.distance_km !== null ? ` • ~${item.distance_km} km` : ""}
          </span>
        </div>
      ),
    },
    {
      key: "group",
      header: "Group / Comp",
      className: "whitespace-nowrap",
      render: (item) => (
        <span className="whitespace-nowrap">
          <span className="font-headline text-title-md text-primary">
            {item.blood_group}
          </span>{" "}
          <span className="font-body text-body-sm text-secondary-text">
            {COMPONENT_SHORT[item.component] ?? item.component}
          </span>
        </span>
      ),
    },
    {
      key: "units",
      header: "Units",
      align: "right",
      className: "font-mono text-mono-md text-on-surface tabular-nums whitespace-nowrap",
      render: (item) =>
        `${item.available_units} ${item.available_units === 1 ? "unit" : "units"}`,
    },
    {
      key: "updated",
      header: "Updated",
      className: "font-mono text-mono-sm text-secondary-text tabular-nums whitespace-nowrap",
      render: (item) => formatUpdatedTimestamp(item.last_inventory_update),
    },
    {
      key: "status",
      header: "Status",
      className: "whitespace-nowrap",
      render: (item) => (
        <div className="flex flex-col gap-1 items-start">
          <AvailabilityBadge
            status={item.availability_status}
            stockLevel={item.stock_level}
          />
          <Badge variant={confidenceBadgeVariant(item.confidence_level)}>
            {item.confidence_level}
          </Badge>
          {item.expiring_soon_units > 0 ? (
            <span className="font-label text-label-sm text-warning">
              {item.expiring_soon_units} expiring &lt;72h
            </span>
          ) : null}
        </div>
      ),
    },
    {
      key: "action",
      header: "Action",
      align: "right",
      className: "whitespace-nowrap",
      render: (item) => (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            openRequestDialog(item);
          }}
          className="font-label text-label-md text-primary hover:text-primary-dark whitespace-nowrap cursor-pointer"
        >
          Request
        </button>
      ),
    },
  ];

  return (
    <div className="max-w-7xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg flex flex-col gap-gutter-lg">
      {/* Page Title + Clinical Disclaimer */}
      <section className="flex flex-col gap-gutter-md">
        <div className="flex flex-col gap-gutter-xs max-w-2xl">
          <h1 className="font-headline text-headline-lg-mobile lg:text-headline-lg text-on-surface">
            Search Verified Hospital Blood Stock
          </h1>
          <p className="font-body text-body-md text-secondary-text-on-bg">
            Discover reported blood-bank inventory across verified hospitals.
            Availability is subject to direct confirmation by hospital staff.
          </p>
        </div>

        <AlertBanner variant="info" title="Clinical Notice:">
          {data?.disclaimer ??
            "Results reflect hospital-reported non-expired blood inventory only and do not guarantee transfusion compatibility or clinical suitability. Final unit allocation requires direct confirmation from authorized blood-bank personnel."}
        </AlertBanner>
      </section>

      {/* Prominent Search Interface */}
      <section
        aria-label="Blood inventory search"
        className="bg-surface border border-outline rounded p-gutter-md lg:p-gutter-lg"
      >
        <form
          onSubmit={handleSubmit}
          className="grid grid-cols-1 md:grid-cols-12 gap-gutter-md items-end"
        >
          <label className="md:col-span-2 flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Blood Group
            </span>
            <select
              value={bloodGroup}
              onChange={(e) => setBloodGroup(e.target.value)}
              className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-headline text-title-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            >
              <option value="">All Groups</option>
              {BLOOD_GROUPS.map((group) => (
                <option key={group} value={group}>
                  {group}
                </option>
              ))}
            </select>
          </label>

          <label className="md:col-span-4 flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              City or PIN Code
            </span>
            <input
              type="text"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Enter city or 6-digit PIN code"
              maxLength={100}
              className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm placeholder:text-secondary-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </label>

          <label className="md:col-span-4 flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Blood Component
            </span>
            <select
              value={component}
              onChange={(e) => setComponent(e.target.value)}
              className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            >
              <option value="">All Components</option>
              {BLOOD_COMPONENTS.map((comp) => (
                <option key={comp.value} value={comp.value}>
                  {comp.label}
                </option>
              ))}
            </select>
          </label>

          <div className="md:col-span-2">
            <Button type="submit" variant="primary" size="md" fullWidth disabled={loading}>
              <SearchIcon className="w-4 h-4" />
              <span>{loading ? "Searching..." : "Search"}</span>
            </Button>
          </div>
        </form>

        {/* Secondary Filters & Sorting */}
        <div className="mt-gutter-md pt-gutter-md border-t border-outline flex flex-wrap items-center justify-between gap-gutter-md">
          <div className="flex flex-wrap items-center gap-gutter-sm">
            <span className="font-label text-label-sm text-secondary-text uppercase">
              Filters:
            </span>
            <label className="inline-flex items-center gap-gutter-xs">
              <span className="font-body text-body-sm text-secondary-text">
                Min units:
              </span>
              <input
                type="number"
                min={1}
                max={1000}
                value={minUnits}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  setMinUnits(Number.isFinite(val) && val >= 1 ? val : 1);
                }}
                aria-label="Minimum units"
                className="w-20 px-gutter-sm py-1 bg-surface-container-low text-on-surface font-mono text-mono-sm border border-outline rounded-sm"
              />
            </label>
            <select
              value={availabilityFilter}
              onChange={(e) => {
                setAvailabilityFilter(e.target.value);
                setPageSkip(0);
              }}
              aria-label="Filter by availability"
              className="px-gutter-sm py-1 bg-surface-container-low text-on-surface font-body text-body-sm border border-outline rounded-sm"
            >
              <option value="ALL">All Stock Levels</option>
              <option value="ADEQUATE">Adequate Stock (10+ units)</option>
              <option value="MODERATE">Moderate Stock (4–9 units)</option>
              <option value="LOW_STOCK">Low Stock (1–3 units)</option>
            </select>
            <label className="inline-flex items-center gap-gutter-xs px-gutter-sm py-1 bg-surface-container-low border border-outline rounded-sm cursor-pointer">
              <input
                type="checkbox"
                checked={includePartial}
                onChange={(e) => {
                  const checked = e.target.checked;
                  setIncludePartial(checked);
                  runQuery({
                    bloodGroup,
                    location,
                    component,
                    minUnits,
                    includePartial: checked,
                    skip: 0,
                  });
                }}
                className="rounded-sm text-primary"
              />
              <span className="font-body text-body-sm text-on-surface">
                Include partial stock
              </span>
            </label>
            <select
              value={refPoint}
              onChange={(e) => {
                const nextRef = e.target.value;
                setRefPoint(nextRef);
                runQuery({
                  bloodGroup,
                  location,
                  component,
                  minUnits,
                  includePartial,
                  refPoint: nextRef,
                  skip: 0,
                });
              }}
              aria-label="Distance reference city"
              className="px-gutter-sm py-1 bg-surface-container-low text-on-surface font-body text-body-sm border border-outline rounded-sm"
            >
              <option value="">Distance: None</option>
              {Object.entries(REFERENCE_POINTS).map(([key, pt]) => (
                <option key={key} value={key}>
                  From {pt.label}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={handleReset}
              disabled={loading}
              className="px-gutter-sm py-1 bg-surface text-secondary-text hover:text-on-surface font-label text-label-sm border border-outline rounded-sm cursor-pointer"
            >
              Reset
            </button>
          </div>

          <div className="flex items-center gap-gutter-sm">
            <span className="font-label text-label-sm text-secondary-text uppercase">
              Sort by:
            </span>
            <select
              value={sortBy}
              onChange={(e) => {
                setSortBy(
                  e.target.value as
                    | "recommended"
                    | "updated"
                    | "units"
                    | "name"
                );
                setPageSkip(0);
              }}
              aria-label="Sort results"
              className="px-gutter-sm py-1 bg-surface-container-low text-on-surface font-body text-body-sm border border-outline rounded-sm"
            >
              <option value="recommended">Recommended Ranking</option>
              <option value="updated">Latest Inventory Update</option>
              <option value="units">Available Units (Highest)</option>
              <option value="name">Facility Name (A–Z)</option>
            </select>
          </div>
        </div>
      </section>

      {/* Main Content Area: Loading / Error / Empty / Results + Detail */}
      {loading ? (
        <LoadingState
          message="Querying verified hospital blood banks..."
          meta={activeQuery.location || "All Locations"}
          rows={4}
        />
      ) : errorMessage ? (
        <ErrorState
          title="Could not load blood availability"
          message={errorMessage}
          onRetry={handleRetry}
          retryLabel="Retry Search"
        />
      ) : filteredResults.length === 0 ? (
        <EmptyState
          title="No matching hospital stock found"
          description="No verified hospitals currently report available, non-expired units matching your filters. Try expanding your location, lowering minimum units, or resetting filters."
          action={
            <Button variant="secondary" size="md" onClick={handleReset}>
              Reset Filters
            </Button>
          }
        />
      ) : (
        <section
          aria-label="Search results and selected hospital details"
          className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-lg items-start"
        >
          {/* Results Table (Desktop) / Summary Cards (Mobile) */}
          <div className="xl:col-span-8 flex flex-col gap-gutter-md">
            <DataTable
              columns={columns}
              rows={paginatedResults}
              getRowKey={getRowId}
              onRowClick={(item) => setSelectedRowKey(getRowId(item))}
              isRowSelected={(item) =>
                selectedResult ? getRowId(item) === getRowId(selectedResult) : false
              }
              caption="Verified hospital blood inventory search results"
              headerBar={
                <div className="flex items-center justify-between gap-gutter-md">
                  <span className="font-label text-label-md text-on-surface">
                    Showing {paginatedResults.length} of {total} eligible{" "}
                    {total === 1 ? "record" : "records"}
                  </span>
                  <span className="font-mono text-mono-sm text-secondary-text-on-bg tabular-nums">
                    {activeQuery.location || "All Locations"}
                  </span>
                </div>
              }
              renderMobileRow={(item) => {
                const isSelected = selectedResult
                  ? getRowId(item) === getRowId(selectedResult)
                  : false;
                return (
                  <div
                    onClick={() => setSelectedRowKey(getRowId(item))}
                    className={[
                      "p-gutter-md flex flex-col gap-gutter-sm cursor-pointer",
                      isSelected ? "bg-primary-container/30" : "",
                    ]
                      .filter(Boolean)
                      .join(" ")}
                  >
                    <div className="flex items-start justify-between gap-gutter-sm">
                      <div>
                        <p className="font-headline text-title-md text-on-surface">
                          {item.hospital_name}
                        </p>
                        <p className="font-body text-body-sm text-secondary-text">
                          {item.city}, {item.state} • PIN {item.pincode}
                        </p>
                      </div>
                      <AvailabilityBadge
                        status={item.availability_status}
                        stockLevel={item.stock_level}
                      />
                    </div>
                    <div className="flex items-center justify-between pt-gutter-xs">
                      <span className="font-mono text-mono-md text-primary tabular-nums">
                        {item.blood_group}{" "}
                        {COMPONENT_SHORT[item.component] ?? item.component} •{" "}
                        {item.available_units}{" "}
                        {item.available_units === 1 ? "unit" : "units"}
                      </span>
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          openRequestDialog(item);
                        }}
                      >
                        Request Blood
                      </Button>
                    </div>
                  </div>
                );
              }}
            />

            {total > PAGE_SIZE ? (
              <div className="bg-surface border border-outline rounded px-gutter-md py-gutter-sm flex items-center justify-between">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={!hasPrev}
                  onClick={() => setPageSkip(Math.max(0, skip - PAGE_SIZE))}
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
                  onClick={() => setPageSkip(skip + PAGE_SIZE)}
                >
                  Next
                </Button>
              </div>
            ) : null}
          </div>

          {/* Selected Hospital Detail Panel */}
          {selectedResult ? (
            <aside
              aria-label="Selected hospital inventory details"
              className="xl:col-span-4 bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md"
            >
              <div className="flex items-start justify-between gap-gutter-sm border-b border-outline pb-gutter-md">
                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-success uppercase">
                    Verified Hospital Blood Bank
                  </span>
                  <h2 className="font-headline text-headline-sm text-on-surface">
                    {selectedResult.hospital_name}
                  </h2>
                  <p className="font-body text-body-sm text-secondary-text">
                    {selectedResult.city}, {selectedResult.state} •{" "}
                    {selectedResult.pincode}
                  </p>
                </div>
                <AvailabilityBadge status={selectedResult.availability_status} />
              </div>

              <div className="grid grid-cols-2 gap-gutter-md bg-surface-container-low border border-outline rounded-sm p-gutter-md">
                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
                    Selected Match
                  </span>
                  <span className="font-headline text-headline-md text-primary font-mono tabular-nums">
                    {selectedResult.blood_group} • {selectedResult.available_units}{" "}
                    {selectedResult.available_units === 1 ? "unit" : "units"}
                  </span>
                </div>
                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
                    Last Updated
                  </span>
                  <span className="font-mono text-mono-sm text-on-surface tabular-nums">
                    {formatUpdatedTimestamp(selectedResult.last_inventory_update)}
                  </span>
                </div>
              </div>

              <div className="flex flex-col gap-gutter-xs bg-surface-container-low border border-outline rounded-sm p-gutter-md">
                <div className="flex items-center justify-between gap-gutter-sm">
                  <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
                    Availability Confidence
                  </span>
                  <Badge variant={confidenceBadgeVariant(selectedResult.confidence_level)}>
                    {selectedResult.confidence_level}
                  </Badge>
                </div>
                {selectedResult.expiring_soon_units > 0 ? (
                  <p className="font-label text-label-sm text-warning">
                    Expiry warning: {selectedResult.expiring_soon_units} unit(s)
                    expire within 72 hours.
                  </p>
                ) : null}
                {selectedResult.distance_km !== null ? (
                  <p className="font-mono text-mono-sm text-secondary-text">
                    {selectedResult.distance_label ?? "Straight-line distance"}:{" "}
                    {selectedResult.distance_km} km
                  </p>
                ) : null}
                {selectedResult.recommendation_reasons.length > 0 ? (
                  <div className="pt-gutter-xs border-t border-outline mt-gutter-xs">
                    <span className="font-label text-label-sm text-on-surface block mb-1">
                      Why this hospital is recommended
                    </span>
                    <ul className="list-disc pl-4 space-y-1 font-body text-body-sm text-secondary-text-on-bg">
                      {selectedResult.recommendation_reasons.map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {selectedResult.confidence_reasons.length > 0 ? (
                  <div className="pt-gutter-xs border-t border-outline mt-gutter-xs">
                    <span className="font-label text-label-sm text-on-surface block mb-1">
                      Confidence Assessment ({selectedResult.freshness_status})
                    </span>
                    <ul className="list-disc pl-4 space-y-1 font-body text-body-sm text-secondary-text-on-bg">
                      {selectedResult.confidence_reasons.map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </div>

              <div className="flex flex-col gap-gutter-sm">
                <h3 className="font-label text-label-md text-on-surface uppercase">
                  Reported Stock in Results
                </h3>
                <div className="divide-y divide-outline border border-outline rounded-sm">
                  {hospitalBreakdown.map((entry) => (
                    <div
                      key={getRowId(entry)}
                      className="px-gutter-md py-gutter-sm flex items-center justify-between gap-gutter-sm"
                    >
                      <span className="font-body text-body-sm text-on-surface">
                        {entry.blood_group} •{" "}
                        {COMPONENT_LABELS[entry.component] ?? entry.component}
                      </span>
                      <span className="font-mono text-mono-sm text-on-surface tabular-nums whitespace-nowrap">
                        {entry.available_units}{" "}
                        {entry.available_units === 1 ? "unit" : "units"}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <p className="font-body text-body-sm text-secondary-text border-t border-outline pt-gutter-md">
                Submission initiates a request with the hospital blood bank.
                Final unit allocation requires staff confirmation and
                cross-matching.
              </p>

              <Button
                variant="primary"
                size="md"
                fullWidth
                onClick={() => openRequestDialog(selectedResult)}
              >
                Request Blood
              </Button>
            </aside>
          ) : null}
        </section>
      )}

      {/* Request Blood Modal (Navigates to /request) */}
      <Modal
        open={requestModalOpen}
        onClose={() => setRequestModalOpen(false)}
        title="Confirm Blood Request Context"
        subtitle={
          selectedResult
            ? `${selectedResult.hospital_name} • PIN ${selectedResult.pincode}`
            : undefined
        }
      >
        {selectedResult ? (
          <form onSubmit={handleContinueToRequest} className="flex flex-col gap-gutter-md">
            <div className="grid grid-cols-2 gap-gutter-md">
              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Blood Group
                </span>
                <input
                  type="text"
                  readOnly
                  value={selectedResult.blood_group}
                  className="px-gutter-md py-gutter-sm bg-surface-container-low text-primary border border-outline rounded-sm font-headline text-title-md"
                />
              </label>

              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Units Needed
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
                  required
                  className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
                />
              </label>
            </div>

            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs">
              <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
                Component &amp; Availability
              </span>
              <p className="font-body text-body-sm text-on-surface">
                {COMPONENT_LABELS[selectedResult.component] ??
                  selectedResult.component}{" "}
                • {selectedResult.available_units} reported{" "}
                {selectedResult.available_units === 1 ? "unit" : "units"}
              </p>
            </div>

            <p className="font-body text-body-sm text-secondary-text">
              Continuing opens the Blood Request Form where you will provide
              patient and contact details. Blood suitability and stock
              reservation require confirmation by hospital staff.
            </p>

            <div className="flex items-center justify-end gap-gutter-sm pt-gutter-md border-t border-outline">
              <Button
                variant="secondary"
                size="md"
                onClick={() => setRequestModalOpen(false)}
              >
                Cancel
              </Button>
              <Button type="submit" variant="primary" size="md">
                Continue to Request Form
              </Button>
            </div>
          </form>
        ) : null}
      </Modal>
    </div>
  );
}
