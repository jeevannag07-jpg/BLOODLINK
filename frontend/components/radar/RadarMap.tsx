"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import type { BloodSearchResult } from "@/lib/api";

export interface RadarOrigin {
  lat: number;
  lon: number;
  label: string;
  isApproximate?: boolean;
}

interface RadarMapProps {
  results: BloodSearchResult[];
  origin: RadarOrigin | null;
  radiusKm: number | null;
  selectedRowKey: string | null;
  onSelectResult: (result: BloodSearchResult) => void;
}

interface MappableHospitalMarker {
  hospitalId: number;
  hospitalName: string;
  lat: number;
  lon: number;
  totalUnits: number;
  primaryResult: BloodSearchResult;
  isDemo: boolean;
}

const DEFAULT_STYLE_URL =
  process.env.NEXT_PUBLIC_MAP_STYLE_URL ||
  "https://tiles.openfreemap.org/styles/positron";

// Default Karnataka regional center (Davanagere corridor)
const DEFAULT_CENTER: [number, number] = [75.85, 14.65];
const DEFAULT_ZOOM = 7.4;

function confidenceColor(level: string): {
  bg: string;
  border: string;
  text: string;
} {
  switch (level) {
    case "HIGH CONFIDENCE":
      return { bg: "#166534", border: "#14532d", text: "#ffffff" };
    case "MODERATE CONFIDENCE":
      return { bg: "#b45309", border: "#78350f", text: "#ffffff" };
    case "LOW CONFIDENCE":
    case "UNVERIFIED":
    default:
      return { bg: "#991b1b", border: "#7f1d1d", text: "#ffffff" };
  }
}

function createCircleGeoJson(
  lon: number,
  lat: number,
  radiusKm: number,
  steps = 64
): GeoJSON.FeatureCollection<GeoJSON.Polygon> {
  const coords: [number, number][] = [];
  const earthRadiusKm = 6371.0;
  const latRad = (lat * Math.PI) / 180;
  const lonRad = (lon * Math.PI) / 180;
  const angularDist = radiusKm / earthRadiusKm;

  for (let i = 0; i <= steps; i++) {
    const bearing = (i * 2 * Math.PI) / steps;
    const pLat = Math.asin(
      Math.sin(latRad) * Math.cos(angularDist) +
        Math.cos(latRad) * Math.sin(angularDist) * Math.cos(bearing)
    );
    const pLon =
      lonRad +
      Math.atan2(
        Math.sin(bearing) * Math.sin(angularDist) * Math.cos(latRad),
        Math.cos(angularDist) - Math.sin(latRad) * Math.sin(pLat)
      );
    coords.push([(pLon * 180) / Math.PI, (pLat * 180) / Math.PI]);
  }

  return {
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: {},
        geometry: {
          type: "Polygon",
          coordinates: [coords],
        },
      },
    ],
  };
}

export function RadarMap({
  results,
  origin,
  radiusKm,
  selectedRowKey,
  onSelectResult,
}: RadarMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const facilityMarkersRef = useRef<maplibregl.Marker[]>([]);
  const originMarkerRef = useRef<maplibregl.Marker | null>(null);
  const onSelectRef = useRef(onSelectResult);

  useEffect(() => {
    onSelectRef.current = onSelectResult;
  }, [onSelectResult]);

  const [mapReady, setMapReady] = useState(false);
  const [tileError, setTileError] = useState<string | null>(null);

  const mappableMarkers = useMemo<MappableHospitalMarker[]>(() => {
    const byHospital = new Map<number, MappableHospitalMarker>();
    for (const item of results) {
      if (
        typeof item.latitude !== "number" ||
        typeof item.longitude !== "number" ||
        !Number.isFinite(item.latitude) ||
        !Number.isFinite(item.longitude)
      ) {
        continue;
      }
      const existing = byHospital.get(item.hospital_id);
      if (!existing) {
        byHospital.set(item.hospital_id, {
          hospitalId: item.hospital_id,
          hospitalName: item.hospital_name,
          lat: item.latitude,
          lon: item.longitude,
          totalUnits: item.available_units,
          primaryResult: item,
          isDemo: Boolean(item.is_demo),
        });
      } else {
        existing.totalUnits += item.available_units;
      }
    }
    return Array.from(byHospital.values());
  }, [results]);

  const selectedHospitalId = useMemo(() => {
    if (!selectedRowKey) return null;
    const prefix = selectedRowKey.split("-")[0];
    const parsed = Number(prefix);
    return Number.isFinite(parsed) ? parsed : null;
  }, [selectedRowKey]);

  // Initialize 2D MapLibre instance
  useEffect(() => {
    const container = containerRef.current;
    if (!container || mapRef.current) return;

    maplibregl.setWorkerUrl("/maplibre-gl-worker.mjs");

    const map = new maplibregl.Map({
      container,
      style: DEFAULT_STYLE_URL,
      center: DEFAULT_CENTER,
      zoom: DEFAULT_ZOOM,
      pitch: 0,
      maxPitch: 0,
      dragRotate: false,
      touchPitch: false,
      attributionControl: { compact: false },
    });

    map.addControl(
      new maplibregl.NavigationControl({ showCompass: false }),
      "top-right"
    );

    map.on("load", () => {
      setMapReady(true);
      setTileError(null);

      if (!map.getSource("radar-radius")) {
        map.addSource("radar-radius", {
          type: "geojson",
          data: { type: "FeatureCollection", features: [] },
        });
        map.addLayer({
          id: "radar-radius-fill",
          type: "fill",
          source: "radar-radius",
          paint: {
            "fill-color": "#c62828",
            "fill-opacity": 0.06,
          },
        });
        map.addLayer({
          id: "radar-radius-stroke",
          type: "line",
          source: "radar-radius",
          paint: {
            "line-color": "#c62828",
            "line-width": 1.75,
            "line-dasharray": [3, 2],
          },
        });
      }
    });

    map.on("error", (ev) => {
      const msg =
        ev && typeof ev === "object" && "error" in ev && ev.error instanceof Error
          ? ev.error.message
          : "";
      if (msg && /abort/i.test(msg)) {
        return;
      }
      setTileError(
        "Map basemap tiles could not be loaded. Facility markers, confidence data, and the request workflow remain active."
      );
    });

    mapRef.current = map;

    return () => {
      facilityMarkersRef.current.forEach((m) => m.remove());
      facilityMarkersRef.current = [];
      originMarkerRef.current?.remove();
      originMarkerRef.current = null;
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, []);

  // Update origin marker & radius ring
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    originMarkerRef.current?.remove();
    originMarkerRef.current = null;

    if (origin) {
      const el = document.createElement("div");
      el.className = "flex flex-col items-center";
      el.setAttribute("aria-label", `Search origin: ${origin.label}`);
      el.innerHTML = `
        <div style="width:16px;height:16px;border-radius:9999px;background:#171717;border:3px solid #ffffff;box-shadow:0 1px 4px rgba(0,0,0,0.35);"></div>
      `;
      originMarkerRef.current = new maplibregl.Marker({
        element: el,
        anchor: "center",
      })
        .setLngLat([origin.lon, origin.lat])
        .setPopup(
          new maplibregl.Popup({ offset: 12, closeButton: false }).setText(
            origin.label
          )
        )
        .addTo(map);
    }

    if (mapReady && map.getSource("radar-radius")) {
      const source = map.getSource("radar-radius") as maplibregl.GeoJSONSource;
      if (origin && radiusKm && radiusKm > 0) {
        source.setData(createCircleGeoJson(origin.lon, origin.lat, radiusKm));
      } else {
        source.setData({ type: "FeatureCollection", features: [] });
      }
    }
  }, [origin, radiusKm, mapReady]);

  // Update facility markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    facilityMarkersRef.current.forEach((m) => m.remove());
    facilityMarkersRef.current = [];

    for (const markerInfo of mappableMarkers) {
      const isSelected = markerInfo.hospitalId === selectedHospitalId;
      const isUnavailable = markerInfo.totalUnits <= 0;
      const palette = isUnavailable
        ? { bg: "#475569", border: "#334155", text: "#ffffff" }
        : confidenceColor(markerInfo.primaryResult.confidence_level);

      const el = document.createElement("button");
      el.type = "button";
      el.setAttribute(
        "aria-label",
        `${markerInfo.hospitalName}: ${markerInfo.totalUnits} units (${markerInfo.primaryResult.confidence_level})`
      );
      el.style.cssText = [
        "display:inline-flex",
        "align-items:center",
        "justify-content:center",
        "gap:4px",
        "padding:4px 8px",
        "border-radius:9999px",
        `background:${palette.bg}`,
        `color:${palette.text}`,
        `border:${isSelected ? "3px solid #171717" : `2px solid ${palette.border}`}`,
        "font-size:11px",
        "font-weight:700",
        "line-height:1",
        "cursor:pointer",
        `transform:${isSelected ? "scale(1.16)" : "scale(1)"}`,
        "box-shadow:0 2px 6px rgba(0,0,0,0.28)",
        "transition:transform 120ms ease",
        `z-index:${isSelected ? "10" : "1"}`,
      ].join(";");

      el.textContent = `${markerInfo.totalUnits}u`;
      el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        onSelectRef.current(markerInfo.primaryResult);
      });

      const marker = new maplibregl.Marker({ element: el, anchor: "center" })
        .setLngLat([markerInfo.lon, markerInfo.lat])
        .addTo(map);

      facilityMarkersRef.current.push(marker);
    }
  }, [mappableMarkers, selectedHospitalId]);

  // Fit bounds when result set or origin changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const bounds = new maplibregl.LngLatBounds();
    let pointCount = 0;

    if (origin) {
      bounds.extend([origin.lon, origin.lat]);
      pointCount += 1;
    }

    for (const m of mappableMarkers) {
      bounds.extend([m.lon, m.lat]);
      pointCount += 1;
    }

    if (pointCount >= 2) {
      map.fitBounds(bounds, { padding: 56, maxZoom: 12.5, duration: 500 });
    } else if (pointCount === 1) {
      const target: [number, number] = origin
        ? [origin.lon, origin.lat]
        : [mappableMarkers[0].lon, mappableMarkers[0].lat];
      map.easeTo({ center: target, zoom: 11.5, duration: 450 });
    }
  }, [mappableMarkers, origin]);

  // Pan gently when user selects a different facility in the list
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedHospitalId) return;
    const match = mappableMarkers.find(
      (m) => m.hospitalId === selectedHospitalId
    );
    if (!match) return;
    map.easeTo({
      center: [match.lon, match.lat],
      duration: 350,
    });
  }, [selectedHospitalId, mappableMarkers]);

  return (
    <div className="relative w-full h-full min-h-[360px] lg:min-h-[540px] bg-surface-container-low border border-outline rounded-sm overflow-hidden">
      <div
        ref={containerRef}
        className="w-full h-full min-h-[360px] lg:min-h-[540px]"
        aria-label="Interactive 2D Blood Radar map"
      />

      {/* Map legend */}
      <div className="absolute top-3 left-3 z-10 bg-surface/95 border border-outline rounded-sm px-3 py-2 shadow-xs flex flex-wrap items-center gap-3 text-label-sm font-label">
        <span className="inline-flex items-center gap-1.5 text-on-surface">
          <span className="w-2.5 h-2.5 rounded-full bg-success" aria-hidden="true" />
          High Confidence
        </span>
        <span className="inline-flex items-center gap-1.5 text-on-surface">
          <span className="w-2.5 h-2.5 rounded-full bg-warning" aria-hidden="true" />
          Moderate
        </span>
        <span className="inline-flex items-center gap-1.5 text-on-surface">
          <span className="w-2.5 h-2.5 rounded-full bg-error" aria-hidden="true" />
          Low
        </span>
        <span className="inline-flex items-center gap-1.5 text-on-surface">
          <span
            className="w-2.5 h-2.5 rounded-full"
            style={{ backgroundColor: "#475569" }}
            aria-hidden="true"
          />
          Unavailable (0u)
        </span>
        {origin ? (
          <span className="inline-flex items-center gap-1.5 text-on-surface border-l border-outline pl-3">
            <span className="w-2.5 h-2.5 rounded-full bg-on-surface" aria-hidden="true" />
            Origin
          </span>
        ) : null}
      </div>

      {tileError ? (
        <div
          role="status"
          className="absolute bottom-8 left-3 right-3 z-10 bg-warning-container text-on-warning-container border border-warning rounded-sm px-3 py-2 text-body-sm font-body"
        >
          {tileError}
        </div>
      ) : null}
    </div>
  );
}
