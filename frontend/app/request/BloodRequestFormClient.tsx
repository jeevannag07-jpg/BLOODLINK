"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertBanner,
  Badge,
  Button,
  ButtonLink,
  ErrorState,
  LoadingState,
} from "@/components";
import {
  ApiClientError,
  createBloodRequest,
  listVerifiedHospitals,
  type BloodComponent,
  type BloodGroup,
  type HospitalPublicResponse,
  type UrgencyLevel,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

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

const URGENCY_OPTIONS: Array<{ value: UrgencyLevel; label: string }> = [
  { value: "NORMAL", label: "Normal" },
  { value: "HIGH", label: "High (Urgent)" },
  { value: "CRITICAL", label: "Critical (Immediate)" },
  { value: "LOW", label: "Low (Scheduled)" },
];

function getDefaultRequiredByLocal(): string {
  const date = new Date(Date.now() + 24 * 60 * 60 * 1000);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
    date.getDate()
  )}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function BloodRequestFormClient() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user, token } = useAuth();

  const qpHospitalId = Number(searchParams.get("hospital_id") ?? "0") || 0;
  const qpBloodGroup = searchParams.get("blood_group") ?? "";
  const qpComponent = searchParams.get("component") ?? "";
  const qpUnits = Number(searchParams.get("units") ?? "1") || 1;
  const qpCity = searchParams.get("city") ?? "";
  const qpPincode = searchParams.get("pincode") ?? "";

  const initialLocation = [qpCity, qpPincode].filter(Boolean).join(" • ");

  const [hospitals, setHospitals] = useState<HospitalPublicResponse[]>([]);
  const [hospitalsLoading, setHospitalsLoading] = useState<boolean>(true);
  const [hospitalsError, setHospitalsError] = useState<string | null>(null);

  const [hospitalId, setHospitalId] = useState<number>(qpHospitalId);
  const [bloodGroup, setBloodGroup] = useState<BloodGroup>(
    BLOOD_GROUPS.includes(qpBloodGroup as BloodGroup)
      ? (qpBloodGroup as BloodGroup)
      : "O-"
  );
  const [component, setComponent] = useState<BloodComponent>(
    BLOOD_COMPONENTS.some((c) => c.value === qpComponent)
      ? (qpComponent as BloodComponent)
      : "PRBC"
  );
  const [unitsRequested, setUnitsRequested] = useState<number>(
    Math.min(100, Math.max(1, qpUnits))
  );
  const [urgency, setUrgency] = useState<UrgencyLevel>("NORMAL");
  const [patientLocation, setPatientLocation] = useState<string>(initialLocation);
  const [requiredBy, setRequiredBy] = useState<string>(() =>
    getDefaultRequiredByLocal()
  );
  const [additionalNotes, setAdditionalNotes] = useState<string>("");

  const [locationError, setLocationError] = useState<string | null>(null);
  const [unitsError, setUnitsError] = useState<string | null>(null);
  const [requiredByError, setRequiredByError] = useState<string | null>(null);
  const [hospitalError, setHospitalError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState<boolean>(false);

  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    listVerifiedHospitals(controller.signal)
      .then((res) => {
        setHospitals(res.items);
        setHospitalsError(null);
        setHospitalId((prev) => {
          if (prev > 0 && res.items.some((h) => h.id === prev)) {
            return prev;
          }
          return res.items[0]?.id ?? 0;
        });
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        const message =
          err instanceof ApiClientError
            ? err.message
            : "Unable to load verified hospitals.";
        setHospitalsError(message);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setHospitalsLoading(false);
        }
      });

    return () => controller.abort();
  }, [reloadTick]);

  const selectedHospital = useMemo(() => {
    return hospitals.find((h) => h.id === hospitalId) ?? null;
  }, [hospitals, hospitalId]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLocationError(null);
    setUnitsError(null);
    setRequiredByError(null);
    setHospitalError(null);
    setSubmitError(null);

    let valid = true;

    const trimmedLocation = patientLocation.trim();
    if (trimmedLocation.length < 2 || trimmedLocation.length > 200) {
      setLocationError(
        "Enter the patient's city, ward, or PIN code (2–200 characters)."
      );
      valid = false;
    }

    if (
      !Number.isInteger(unitsRequested) ||
      unitsRequested < 1 ||
      unitsRequested > 100
    ) {
      setUnitsError("Request between 1 and 100 units per submission.");
      valid = false;
    }

    if (!hospitalId || !selectedHospital) {
      setHospitalError("Select an active, verified target hospital.");
      valid = false;
    }

    const parsedDate = new Date(requiredBy);
    if (!requiredBy || Number.isNaN(parsedDate.getTime())) {
      setRequiredByError("Enter a valid required-by date and time.");
      valid = false;
    } else if (parsedDate.getTime() <= Date.now()) {
      setRequiredByError("Required-by date and time must be in the future.");
      valid = false;
    }

    if (additionalNotes.length > 1000) {
      setSubmitError("Additional notes must be 1000 characters or fewer.");
      valid = false;
    }

    if (!valid || !token) {
      return;
    }

    setSubmitting(true);
    try {
      const created = await createBloodRequest(token, {
        hospital_id: hospitalId,
        blood_group: bloodGroup,
        component,
        units_requested: unitsRequested,
        urgency,
        patient_location: trimmedLocation,
        required_by: parsedDate.toISOString(),
        additional_notes: additionalNotes.trim() || undefined,
      });

      router.push(`/requests/${created.id}`);
    } catch (err: unknown) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Unable to submit blood request. Please check your details and try again.";
      setSubmitError(message);
    } finally {
      setSubmitting(false);
    }
  }

  if (hospitalsLoading) {
    return (
      <div className="max-w-5xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg">
        <LoadingState message="Loading verified hospital blood banks..." rows={3} />
      </div>
    );
  }

  if (hospitalsError) {
    return (
      <div className="max-w-5xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg">
        <ErrorState
          title="Could not load verified hospitals"
          message={hospitalsError}
          onRetry={() => {
            setHospitalsLoading(true);
            setReloadTick((t) => t + 1);
          }}
        />
      </div>
    );
  }

  return (
    <div className="max-w-5xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg flex flex-col gap-gutter-lg">
      {/* Page Heading */}
      <div className="flex flex-wrap items-end justify-between gap-gutter-md border-b border-outline pb-gutter-md">
        <div className="flex flex-col gap-gutter-xs">
          <h1 className="font-headline text-headline-lg-mobile lg:text-headline-lg text-on-surface">
            Submit Blood Request
          </h1>
          <p className="font-body text-body-md text-secondary-text-on-bg">
            Request units from a verified hospital blood bank. Fields marked
            with <span className="text-primary font-bold">*</span> are required.
          </p>
        </div>
        <ButtonLink href="/requests" variant="secondary" size="sm">
          View My Requests
        </ButtonLink>
      </div>

      {hospitals.length === 0 ? (
        <AlertBanner variant="warning" title="No verified hospitals available:">
          There are currently no active, verified hospitals available to receive
          blood requests.
        </AlertBanner>
      ) : null}

      {submitError ? (
        <AlertBanner variant="error" title="Submission failed:">
          {submitError}
        </AlertBanner>
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-start">
        {/* Main Request Form */}
        <form
          onSubmit={handleSubmit}
          noValidate
          className="lg:col-span-8 bg-surface border border-outline rounded divide-y divide-outline"
        >
          {/* Section 1: Patient & Location */}
          <section className="p-gutter-lg flex flex-col gap-gutter-md">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-title-md text-on-surface">
                1. Patient &amp; Location Information
              </h2>
              <span className="font-label text-label-sm text-secondary-text uppercase">
                Required
              </span>
            </div>

            {user ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md bg-surface-container-low border border-outline rounded-sm p-gutter-md">
                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text uppercase">
                    Authenticated Patient
                  </span>
                  <span className="font-body text-body-md text-on-surface">
                    {user.full_name}
                  </span>
                </div>
                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-sm text-secondary-text uppercase">
                    Registered Phone
                  </span>
                  <span className="font-mono text-mono-md text-on-surface tabular-nums">
                    {user.phone}
                  </span>
                </div>
              </div>
            ) : null}

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Patient city, admitting hospital, or PIN code{" "}
                <span className="text-primary">*</span>
              </span>
              <input
                type="text"
                required
                maxLength={200}
                value={patientLocation}
                onChange={(e) => setPatientLocation(e.target.value)}
                placeholder="e.g. Bengaluru • 560001 or Manipal Hospital Ward 4B"
                aria-invalid={locationError ? true : undefined}
                className={[
                  "w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border rounded-sm placeholder:text-secondary-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary",
                  locationError ? "border-error" : "border-outline-strong",
                ].join(" ")}
              />
              {locationError ? (
                <span role="alert" className="font-body text-body-sm text-error">
                  {locationError}
                </span>
              ) : null}
            </label>
          </section>

          {/* Section 2: Blood Requirement & Hospital */}
          <section className="p-gutter-lg flex flex-col gap-gutter-md">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-title-md text-on-surface">
                2. Blood Requirement &amp; Hospital
              </h2>
              <span className="font-label text-label-sm text-secondary-text uppercase">
                Required
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-md">
              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Blood group <span className="text-primary">*</span>
                </span>
                <select
                  value={bloodGroup}
                  onChange={(e) => setBloodGroup(e.target.value as BloodGroup)}
                  required
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-headline text-title-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  {BLOOD_GROUPS.map((g) => (
                    <option key={g} value={g}>
                      {g}
                    </option>
                  ))}
                </select>
              </label>

              <label className="flex flex-col gap-gutter-xs sm:col-span-2">
                <span className="font-label text-label-md text-on-surface">
                  Blood component <span className="text-primary">*</span>
                </span>
                <select
                  value={component}
                  onChange={(e) =>
                    setComponent(e.target.value as BloodComponent)
                  }
                  required
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  {BLOOD_COMPONENTS.map((c) => (
                    <option key={c.value} value={c.value}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </label>

              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Units requested <span className="text-primary">*</span>
                </span>
                <input
                  type="number"
                  min={1}
                  max={100}
                  required
                  value={unitsRequested}
                  onChange={(e) => {
                    const val = Number(e.target.value);
                    setUnitsRequested(Number.isFinite(val) ? val : 1);
                  }}
                  aria-invalid={unitsError ? true : undefined}
                  className={[
                    "w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-mono text-mono-md border rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary",
                    unitsError ? "border-error" : "border-outline-strong",
                  ].join(" ")}
                />
                {unitsError ? (
                  <span role="alert" className="font-body text-body-sm text-error">
                    {unitsError}
                  </span>
                ) : null}
              </label>

              <label className="flex flex-col gap-gutter-xs sm:col-span-2">
                <span className="font-label text-label-md text-on-surface">
                  Target hospital blood bank{" "}
                  <span className="text-primary">*</span>
                </span>
                <select
                  value={hospitalId}
                  onChange={(e) => setHospitalId(Number(e.target.value))}
                  required
                  aria-invalid={hospitalError ? true : undefined}
                  className={[
                    "w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary",
                    hospitalError ? "border-error" : "border-outline-strong",
                  ].join(" ")}
                >
                  {hospitals.map((h) => (
                    <option key={h.id} value={h.id}>
                      {h.name}, {h.city} ({h.pincode})
                    </option>
                  ))}
                </select>
                {hospitalError ? (
                  <span role="alert" className="font-body text-body-sm text-error">
                    {hospitalError}
                  </span>
                ) : null}
              </label>

              <label className="flex flex-col gap-gutter-xs sm:col-span-2">
                <span className="font-label text-label-md text-on-surface">
                  Required-by date &amp; time{" "}
                  <span className="text-primary">*</span>
                </span>
                <input
                  type="datetime-local"
                  required
                  value={requiredBy}
                  onChange={(e) => setRequiredBy(e.target.value)}
                  aria-invalid={requiredByError ? true : undefined}
                  className={[
                    "w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-mono text-mono-md border rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary",
                    requiredByError ? "border-error" : "border-outline-strong",
                  ].join(" ")}
                />
                {requiredByError ? (
                  <span role="alert" className="font-body text-body-sm text-error">
                    {requiredByError}
                  </span>
                ) : (
                  <span className="font-body text-body-sm text-secondary-text">
                    Converted to UTC on submission; must be in the future.
                  </span>
                )}
              </label>

              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Urgency level <span className="text-primary">*</span>
                </span>
                <select
                  value={urgency}
                  onChange={(e) => setUrgency(e.target.value as UrgencyLevel)}
                  required
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  {URGENCY_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </section>

          {/* Section 3: Additional Notes */}
          <section className="p-gutter-lg flex flex-col gap-gutter-md">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-title-md text-on-surface">
                3. Additional Notes
              </h2>
              <span className="font-label text-label-sm text-secondary-text uppercase">
                Optional
              </span>
            </div>

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Notes for hospital blood bank
              </span>
              <textarea
                rows={3}
                maxLength={1000}
                value={additionalNotes}
                onChange={(e) => setAdditionalNotes(e.target.value)}
                placeholder="Any logistical, ward, or requisition reference notes (do not include sensitive diagnostic history)."
                className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm placeholder:text-secondary-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              />
              <span className="font-mono text-mono-sm text-secondary-text text-right tabular-nums">
                {additionalNotes.length}/1000
              </span>
            </label>
          </section>

          {/* Form Footer */}
          <footer className="px-gutter-lg py-gutter-md bg-surface-container-low flex flex-wrap items-center justify-between gap-gutter-md">
            <span className="font-body text-body-sm text-secondary-text">
              Creates a PENDING request; stock is not reserved until confirmed
              by hospital staff.
            </span>
            <Button
              type="submit"
              variant="primary"
              size="md"
              disabled={submitting || hospitals.length === 0}
            >
              {submitting ? "Submitting Request..." : "Submit Blood Request"}
            </Button>
          </footer>
        </form>

        {/* Right Clinical Summary & Safeguards Rail */}
        <aside className="lg:col-span-4 flex flex-col gap-gutter-md">
          <div className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
            <div className="flex items-center justify-between border-b border-outline pb-gutter-sm">
              <span className="font-label text-label-md text-on-surface uppercase">
                Selected Facility
              </span>
              {selectedHospital ? (
                <Badge variant="success" dot>
                  Verified
                </Badge>
              ) : null}
            </div>

            {selectedHospital ? (
              <div className="flex flex-col gap-gutter-xs">
                <p className="font-headline text-title-md text-on-surface">
                  {selectedHospital.name}
                </p>
                <p className="font-body text-body-sm text-secondary-text">
                  {selectedHospital.address}
                </p>
                <p className="font-mono text-mono-sm text-secondary-text tabular-nums">
                  {selectedHospital.city}, {selectedHospital.state} •{" "}
                  {selectedHospital.pincode}
                </p>
              </div>
            ) : (
              <p className="font-body text-body-sm text-secondary-text">
                Select a verified hospital from the form.
              </p>
            )}

            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs">
              <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
                Important Safeguards
              </span>
              <ul className="list-disc pl-4 flex flex-col gap-gutter-xs font-body text-body-sm text-secondary-text-on-bg">
                <li>
                  Submitting a request creates a PENDING entry and does not
                  reserve blood stock or guarantee availability.
                </li>
                <li>
                  Hospital blood-bank staff must confirm availability and
                  perform cross-matching directly.
                </li>
                <li>
                  BLOODLINK does not make automated transfusion compatibility
                  decisions.
                </li>
              </ul>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
