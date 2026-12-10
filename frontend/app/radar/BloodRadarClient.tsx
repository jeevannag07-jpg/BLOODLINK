"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  AlertBanner,
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components";
import {
  ApiClientError,
  resolveSearchLocation,
  searchBloodInventory,
  type BloodComponent,
  type BloodGroup,
  type BloodSearchResponse,
  type BloodSearchResult,
  type LocationResolveResponse,
} from "@/lib/api";
import type { RadarOrigin } from "@/components/radar/RadarMap";
import { RadarFilterBar } from "@/components/radar/RadarFilterBar";
import {
  RadarFacilityList,
  getRadarRowKey,
} from "@/components/radar/RadarFacilityList";
import { RadarFacilityDrawer } from "@/components/radar/RadarFacilityDrawer";

const RadarMap = dynamic(
  () => import("@/components/radar/RadarMap").then((m) => m.RadarMap),
  {
    ssr: false,
    loading: () => (
      <div className="w-full h-full min-h-[360px] lg:min-h-[540px] bg-surface-container-low border border-outline rounded-sm flex items-center justify-center p-6">
        <LoadingState message="Loading interactive 2D map..." rows={2} />
      </div>
    ),
  }
);

export function BloodRadarClient() {
  const [bloodGroup, setBloodGroup] = useState<string>("");
  const [component, setComponent] = useState<string>("");
  const [minUnits, setMinUnits] = useState<number>(1);
  const [includePartial, setIncludePartial] = useState<boolean>(true);
  const [locationQuery, setLocationQuery] = useState<string>("");
  const [radiusKm, setRadiusKm] = useState<number>(50);

  const [origin, setOrigin] = useState<RadarOrigin | null>(null);
  const [resolvedLocation, setResolvedLocation] =
    useState<LocationResolveResponse | null>(null);
  const [resolvingLocation, setResolvingLocation] = useState(false);
  const [geolocating, setGeolocating] = useState(false);
  const [locationNotice, setLocationNotice] = useState<string | null>(null);

  const [data, setData] = useState<BloodSearchResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [selectedRowKey, setSelectedRowKey] = useState<string | null>(null);

  const [activeParams, setActiveParams] = useState<{
    bloodGroup: string;
    component: string;
    minUnits: number;
    includePartial: boolean;
    origin: RadarOrigin | null;
    radiusKm: number;
    attempt: number;
  }>({
    bloodGroup: "",
    component: "",
    minUnits: 1,
    includePartial: true,
    origin: null,
    radiusKm: 50,
    attempt: 0,
  });

  useEffect(() => {
    const controller = new AbortController();

    searchBloodInventory(
      {
        blood_group: activeParams.bloodGroup
          ? (activeParams.bloodGroup as BloodGroup)
          : undefined,
        component: activeParams.component
          ? (activeParams.component as BloodComponent)
          : undefined,
        min_units: activeParams.minUnits >= 1 ? activeParams.minUnits : 1,
        include_partial: activeParams.includePartial,
        user_lat: activeParams.origin?.lat,
        user_lon: activeParams.origin?.lon,
        radius_km: activeParams.origin ? activeParams.radiusKm : undefined,
        limit: 200,
        radar_mode: true,
      },
      controller.signal
    )
      .then((res) => {
        setData(res);
        setErrorMessage(null);
        if (res.results.length > 0) {
          setSelectedRowKey((prev) => {
            if (prev && res.results.some((r) => getRadarRowKey(r) === prev)) {
              return prev;
            }
            return getRadarRowKey(res.results[0]);
          });
        } else {
          setSelectedRowKey(null);
        }
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        const msg =
          err instanceof ApiClientError
            ? err.message
            : "Unable to load Blood Radar results right now.";
        setErrorMessage(msg);
        setData(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [activeParams]);

  async function executeScan(
    nextLocationText: string,
    overrideOrigin?: RadarOrigin | null
  ) {
    setLocationNotice(null);
    let nextOrigin = overrideOrigin !== undefined ? overrideOrigin : origin;

    if (overrideOrigin === undefined) {
      const trimmed = nextLocationText.trim();
      if (!trimmed) {
        nextOrigin = null;
        setOrigin(null);
        setResolvedLocation(null);
      } else {
        setResolvingLocation(true);
        try {
          const resolved = await resolveSearchLocation(trimmed);
          setResolvedLocation(resolved);
          if (
            resolved.matched &&
            typeof resolved.latitude === "number" &&
            typeof resolved.longitude === "number"
          ) {
            nextOrigin = {
              lat: resolved.latitude,
              lon: resolved.longitude,
              label: resolved.label || resolved.query,
              isApproximate: resolved.is_approximate,
            };
            setOrigin(nextOrigin);
          } else {
            setLocationNotice(
              resolved.message ||
                `Could not resolve '${trimmed}' to a supported Karnataka town or PIN reference.`
            );
            setResolvingLocation(false);
            return;
          }
        } catch (err: unknown) {
          const msg =
            err instanceof ApiClientError
              ? err.message
              : "Location query could not be resolved.";
          setLocationNotice(msg);
          setResolvingLocation(false);
          return;
        } finally {
          setResolvingLocation(false);
        }
      }
    }

    setLoading(true);
    setErrorMessage(null);
    setActiveParams((prev) => ({
      bloodGroup,
      component,
      minUnits,
      includePartial,
      origin: nextOrigin ?? null,
      radiusKm,
      attempt: prev.attempt + 1,
    }));
  }

  function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    void executeScan(locationQuery);
  }

  function handleQuickTownSelect(town: string) {
    setLocationQuery(town);
    void executeScan(town);
  }

  function handleClearLocation() {
    setLocationQuery("");
    setOrigin(null);
    setResolvedLocation(null);
    setLocationNotice(null);
    void executeScan("", null);
  }

  function handleUseMyLocation() {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setLocationNotice(
        "Browser geolocation is unavailable in this environment. Enter a supported Karnataka town or PIN code instead."
      );
      return;
    }

    setGeolocating(true);
    setLocationNotice(null);

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const browserOrigin: RadarOrigin = {
          lat: Number(pos.coords.latitude.toFixed(5)),
          lon: Number(pos.coords.longitude.toFixed(5)),
          label: "Current browser location",
          isApproximate: false,
        };
        setLocationQuery("");
        setResolvedLocation({
          matched: true,
          query: "Browser GPS",
          label: `Current browser location (${browserOrigin.lat}, ${browserOrigin.lon})`,
          latitude: browserOrigin.lat,
          longitude: browserOrigin.lon,
          source: "browser_geolocation",
          coordinate_precision: "device_location",
          is_approximate: false,
          message: "Using browser-provided coordinates.",
        });
        setOrigin(browserOrigin);
        setGeolocating(false);
        void executeScan("", browserOrigin);
      },
      (err) => {
        setGeolocating(false);
        setLocationNotice(
          err.code === err.PERMISSION_DENIED
            ? "Location permission was denied. Enter a supported Karnataka town or PIN code to scan."
            : "Unable to read device location. Enter a supported Karnataka town or PIN code."
        );
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 60000 }
    );
  }

  const results = useMemo(() => data?.results ?? [], [data]);

  const selectedResult = useMemo<BloodSearchResult | null>(() => {
    if (!selectedRowKey || results.length === 0) return null;
    return results.find((r) => getRadarRowKey(r) === selectedRowKey) ?? null;
  }, [results, selectedRowKey]);

  const allHospitalResults = useMemo(() => {
    if (!selectedResult) return [];
    return results.filter((r) => r.hospital_id === selectedResult.hospital_id);
  }, [results, selectedResult]);

  return (
    <div className="max-w-7xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg flex flex-col gap-gutter-md">
      <div className="flex flex-col gap-1">
        <span className="font-label text-label-sm text-primary uppercase">
          Intelligent Blood Radar
        </span>
        <h1 className="font-headline text-headline-md text-on-surface">
          Geographic Blood Availability Radar
        </h1>
        <p className="font-body text-body-md text-secondary-text max-w-3xl">
          Inspect verified hospital blood stock across Karnataka on a 2D map,
          compare straight-line distances, deterministic confidence levels, and
          expiry notices, and initiate requests through the patient workflow.
        </p>
      </div>

      <RadarFilterBar
        bloodGroup={bloodGroup}
        component={component}
        minUnits={minUnits}
        includePartial={includePartial}
        locationQuery={locationQuery}
        radiusKm={radiusKm}
        hasOrigin={Boolean(origin)}
        resolvingLocation={resolvingLocation}
        geolocating={geolocating}
        resolvedLocation={resolvedLocation}
        locationNotice={locationNotice}
        onBloodGroupChange={setBloodGroup}
        onComponentChange={setComponent}
        onMinUnitsChange={setMinUnits}
        onIncludePartialChange={setIncludePartial}
        onLocationQueryChange={setLocationQuery}
        onRadiusChange={setRadiusKm}
        onQuickTownSelect={handleQuickTownSelect}
        onUseMyLocation={handleUseMyLocation}
        onClearLocation={handleClearLocation}
        onSubmit={handleSubmit}
      />

      {data?.disclaimer ? (
        <AlertBanner variant="info" title="Prototype & Clinical Disclaimer">
          {data.disclaimer}
        </AlertBanner>
      ) : null}

      {results.some((r) => r.is_demo) ? (
        <AlertBanner variant="warning" title="SIMULATED DEMO DATA">
          Simulated blood-bank facilities and stock counts are displayed for
          demonstration only and do not represent verified real-world blood
          availability.
        </AlertBanner>
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md items-start">
        <div className="lg:col-span-7">
          <RadarMap
            results={results}
            origin={activeParams.origin}
            radiusKm={activeParams.origin ? activeParams.radiusKm : null}
            selectedRowKey={selectedRowKey}
            onSelectResult={(r) => setSelectedRowKey(getRadarRowKey(r))}
          />
        </div>

        <div className="lg:col-span-5 flex flex-col gap-gutter-sm">
          <div className="flex items-center justify-between">
            <h2 className="font-headline text-title-sm text-on-surface">
              Matching Facilities ({data?.total ?? 0})
            </h2>
            {activeParams.origin ? (
              <span className="font-label text-label-sm text-secondary-text">
                Within {activeParams.radiusKm} km
              </span>
            ) : null}
          </div>

          {loading ? (
            <LoadingState message="Scanning verified blood banks..." rows={4} />
          ) : errorMessage ? (
            <ErrorState
              title="Radar scan failed"
              message={errorMessage}
              onRetry={() => void executeScan(locationQuery)}
            />
          ) : results.length === 0 ? (
            <EmptyState
              title="No matching verified stock"
              description="Try increasing the search radius, enabling partial stock, or clearing blood group/component filters."
            />
          ) : (
            <RadarFacilityList
              results={results}
              selectedRowKey={selectedRowKey}
              onSelectResult={(r) => setSelectedRowKey(getRadarRowKey(r))}
            />
          )}
        </div>
      </div>

      <RadarFacilityDrawer
        key={selectedResult ? getRadarRowKey(selectedResult) : "none"}
        selectedResult={selectedResult}
        allHospitalResults={allHospitalResults}
        onClose={() => setSelectedRowKey(null)}
      />
    </div>
  );
}
