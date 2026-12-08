"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  AlertBanner,
  Badge,
  Button,
  EmptyState,
  ErrorState,
  LoadingState,
  ProtectedRoute,
  WorkspaceShell,
  type WorkspaceNavItem,
} from "@/components";
import {
  ApiClientError,
  getMyHospital,
  getShortageRisk,
  listVerifiedHospitals,
  type BloodComponent,
  type BloodGroup,
  type HospitalPublicResponse,
  type HospitalResponse,
  type ShortageRiskItem,
  type ShortageRiskResponse,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import {
  ShortageOverviewCards,
  type RiskFilterValue,
} from "@/components/shortage/ShortageOverviewCards";
import { ShortageFilterBar } from "@/components/shortage/ShortageFilterBar";
import {
  ShortageAssessmentList,
  getShortageRowKey,
} from "@/components/shortage/ShortageAssessmentList";
import { ShortageAssessmentDetail } from "@/components/shortage/ShortageAssessmentDetail";

function formatTimestamp(iso?: string | null): string {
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

function ShortageIntelligenceContent() {
  const router = useRouter();
  const { user, token, logout } = useAuth();
  const isAdmin = user?.role === "ADMIN";

  const [myHospital, setMyHospital] = useState<HospitalResponse | null>(null);
  const [hospitals, setHospitals] = useState<HospitalPublicResponse[]>([]);

  // Filter inputs
  const [hospitalId, setHospitalId] = useState<string>("");
  const [city, setCity] = useState<string>("");
  const [bloodGroup, setBloodGroup] = useState<string>("");
  const [component, setComponent] = useState<string>("");
  const [includeDemo, setIncludeDemo] = useState<boolean>(true);
  const [riskFilter, setRiskFilter] = useState<RiskFilterValue>("ALL");

  // Active API query params
  const [activeQuery, setActiveQuery] = useState<{
    hospitalId: string;
    city: string;
    bloodGroup: string;
    component: string;
    includeDemo: boolean;
    attempt: number;
  }>({
    hospitalId: "",
    city: "",
    bloodGroup: "",
    component: "",
    includeDemo: true,
    attempt: 0,
  });

  const [data, setData] = useState<ShortageRiskResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);

  // Load role-specific context (own hospital for staff; verified hospitals list for admin)
  useEffect(() => {
    if (!token || !user) return;
    const controller = new AbortController();

    if (user.role === "ADMIN") {
      listVerifiedHospitals(controller.signal)
        .then((res) => setHospitals(res.items))
        .catch(() => {
          if (!controller.signal.aborted) setHospitals([]);
        });
    } else if (user.role === "HOSPITAL_STAFF") {
      getMyHospital(token)
        .then((res) => setMyHospital(res))
        .catch(() => {
          if (!controller.signal.aborted) setMyHospital(null);
        });
    }

    return () => controller.abort();
  }, [token, user]);

  // Fetch shortage risk from GET /shortage/risk
  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();

    getShortageRisk(
      token,
      {
        hospital_id:
          isAdmin && activeQuery.hospitalId
            ? Number(activeQuery.hospitalId)
            : undefined,
        city: isAdmin && activeQuery.city.trim() ? activeQuery.city.trim() : undefined,
        blood_group: activeQuery.bloodGroup
          ? (activeQuery.bloodGroup as BloodGroup)
          : undefined,
        component: activeQuery.component
          ? (activeQuery.component as BloodComponent)
          : undefined,
        include_demo: isAdmin ? activeQuery.includeDemo : true,
      },
      controller.signal
    )
      .then((res) => {
        setData(res);
        setErrorMessage(null);
        if (res.items.length > 0) {
          setSelectedKey((prev) => {
            if (prev && res.items.some((i) => getShortageRowKey(i) === prev)) {
              return prev;
            }
            return getShortageRowKey(res.items[0]);
          });
        } else {
          setSelectedKey(null);
        }
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (err instanceof ApiClientError && err.status === 401) {
          logout();
          router.replace("/staff/login");
          return;
        }
        const msg =
          err instanceof ApiClientError
            ? err.message
            : "Unable to load shortage intelligence right now.";
        setErrorMessage(msg);
        setData(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [token, isAdmin, activeQuery, logout, router]);

  function triggerRefresh(next: {
    hospitalId: string;
    city: string;
    bloodGroup: string;
    component: string;
    includeDemo: boolean;
  }) {
    setLoading(true);
    setErrorMessage(null);
    setActiveQuery((prev) => ({
      ...next,
      attempt: prev.attempt + 1,
    }));
  }

  function handleApply(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    triggerRefresh({
      hospitalId,
      city,
      bloodGroup,
      component,
      includeDemo,
    });
  }

  function handleReset() {
    setHospitalId("");
    setCity("");
    setBloodGroup("");
    setComponent("");
    setIncludeDemo(true);
    setRiskFilter("ALL");
    triggerRefresh({
      hospitalId: "",
      city: "",
      bloodGroup: "",
      component: "",
      includeDemo: true,
    });
  }

  const allItems = useMemo(() => data?.items ?? [], [data]);

  const visibleItems = useMemo(() => {
    if (riskFilter === "ALL") return allItems;
    return allItems.filter((item) => item.risk_level === riskFilter);
  }, [allItems, riskFilter]);

  const selectedItem = useMemo<ShortageRiskItem | null>(() => {
    if (visibleItems.length === 0) return null;
    if (selectedKey) {
      const match = visibleItems.find((i) => getShortageRowKey(i) === selectedKey);
      if (match) return match;
    }
    return visibleItems[0];
  }, [visibleItems, selectedKey]);

  const navItems: WorkspaceNavItem[] = isAdmin
    ? [
        { label: "Shortage Intelligence", href: "/shortage", active: true },
        { label: "Blood Radar", href: "/radar" },
        { label: "Account Security", href: "/account/security" },
      ]
    : [
        { label: "Staff Dashboard", href: "/staff/dashboard" },
        { label: "Shortage Intelligence", href: "/shortage", active: true },
        { label: "Account Security", href: "/account/security" },
      ];

  const identityCard = isAdmin ? (
    <div className="flex flex-col gap-gutter-xs">
      <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
        Network Administration
      </span>
      <p className="font-headline text-title-md text-on-surface">
        BLOODLINK Admin
      </p>
      <p className="font-body text-body-sm text-secondary-text-on-bg">
        Network-wide verified hospital oversight
      </p>
    </div>
  ) : (
    <div className="flex flex-col gap-gutter-xs">
      <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
        Hospital Facility
      </span>
      <p className="font-headline text-title-md text-on-surface">
        {myHospital?.name ?? "Authorized Hospital"}
      </p>
      <p className="font-mono text-mono-sm text-secondary-text-on-bg">
        {myHospital ? `${myHospital.city} • ${myHospital.pincode}` : ""}
      </p>
    </div>
  );

  const sidebarFooter = (
    <div className="flex flex-col gap-gutter-sm">
      <div className="flex flex-col gap-gutter-xs">
        <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
          {isAdmin ? "Administrator" : "Authorized Staff"}
        </span>
        <p className="font-label text-label-lg text-on-surface">
          {user?.full_name ?? "User"}
        </p>
        <p className="font-body text-body-sm text-secondary-text-on-bg">
          {user?.email ?? ""}
        </p>
      </div>
      <Button
        variant="secondary"
        size="sm"
        fullWidth
        onClick={() => {
          logout();
          router.push("/staff/login");
        }}
      >
        Sign Out
      </Button>
    </div>
  );

  return (
    <WorkspaceShell
      title="Shortage Intelligence"
      subtitle="Monitor blood availability, demand pressure and upcoming inventory expiry."
      badgeText={isAdmin ? "Network View" : "Hospital Scoped"}
      identityCard={identityCard}
      sidebarFooter={sidebarFooter}
      navItems={navItems}
      headerActions={
        data ? (
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="neutral">
              Evaluated {formatTimestamp(data.evaluated_at)}
            </Badge>
            {data.demo_count > 0 ? (
              <Badge variant="warning">
                Includes {data.demo_count} SIMULATED / DEMO
              </Badge>
            ) : null}
          </div>
        ) : null
      }
    >
      <div className="flex flex-col gap-gutter-md">
        {data && data.demo_count > 0 ? (
          <AlertBanner
            variant="warning"
            title="DEMO ANALYTICS — HISTORICAL DATA IS SIMULATED FOR PROJECT DEMONSTRATION."
          >
            {data.demo_count} assessment(s) belong to fictional demonstration
            facilities marked SIMULATED / DEMO. Operational and demonstration
            historical statistics remain strictly isolated.
          </AlertBanner>
        ) : null}

        {data?.disclaimer ? (
          <AlertBanner variant="info" title="Deterministic Assessment Notice">
            {data.disclaimer}
          </AlertBanner>
        ) : null}

        <ShortageFilterBar
          isAdmin={isAdmin}
          hospitals={hospitals}
          hospitalId={hospitalId}
          city={city}
          bloodGroup={bloodGroup}
          component={component}
          includeDemo={includeDemo}
          riskFilter={riskFilter}
          loading={loading}
          onHospitalIdChange={setHospitalId}
          onCityChange={setCity}
          onBloodGroupChange={setBloodGroup}
          onComponentChange={setComponent}
          onIncludeDemoChange={setIncludeDemo}
          onRiskFilterChange={setRiskFilter}
          onApply={handleApply}
          onReset={handleReset}
        />

        <ShortageOverviewCards
          items={allItems}
          activeRiskFilter={riskFilter}
          onSelectRiskFilter={setRiskFilter}
        />

        {loading ? (
          <LoadingState message="Evaluating shortage risk assessments..." rows={4} />
        ) : errorMessage ? (
          <ErrorState
            title="Unable to load shortage intelligence"
            message={errorMessage}
            onRetry={() =>
              triggerRefresh({
                hospitalId,
                city,
                bloodGroup,
                component,
                includeDemo,
              })
            }
          />
        ) : visibleItems.length === 0 ? (
          <EmptyState
            title="No matching shortage assessments"
            description="No verified hospital inventory or open demand records matched the selected filters."
          />
        ) : (
          <div className="flex flex-col gap-gutter-md">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-headline text-title-sm text-on-surface">
                Shortage Assessments ({visibleItems.length})
              </h2>
              {data ? (
                <span className="font-body text-body-sm text-secondary-text">
                  Operational: {data.operational_count} • Simulated/Demo:{" "}
                  {data.demo_count}
                </span>
              ) : null}
            </div>

            <ShortageAssessmentList
              items={visibleItems}
              selectedKey={selectedItem ? getShortageRowKey(selectedItem) : null}
              onSelect={(item) => setSelectedKey(getShortageRowKey(item))}
            />

            <ShortageAssessmentDetail item={selectedItem} />
          </div>
        )}
      </div>
    </WorkspaceShell>
  );
}

export default function ShortagePage() {
  return (
    <ProtectedRoute
      allowedRoles={["HOSPITAL_STAFF", "ADMIN"]}
      loginHref="/staff/login"
    >
      <ShortageIntelligenceContent />
    </ProtectedRoute>
  );
}
