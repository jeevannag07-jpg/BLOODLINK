"use client";

import { useEffect, useState, type FormEvent } from "react";
import { AlertBanner, Badge, Button, Modal } from "@/components";
import {
  ApiClientError,
  getDonorById,
  listHospitalDonations,
  listHospitalDonors,
  recordVerifiedDonation,
  sendDonorOutreach,
  updateDonorEligibility,
  verifyDonationRecord,
  type BloodComponent,
  type BloodGroup,
  type DonationResponse,
  type DonorStaffResponse,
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
  { value: "WHOLE_BLOOD", label: "Whole Blood" },
  { value: "PRBC", label: "Packed Red Blood Cells (PRBC)" },
  { value: "PLATELETS", label: "Single Donor Platelets (SDP)" },
  { value: "FFP", label: "Fresh Frozen Plasma (FFP)" },
];

function getDefaultDonationDateTime(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(
    d.getDate()
  )}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

interface DonorOperationsSectionProps {
  token: string;
  donationModalOpen: boolean;
  onCloseDonationModal: () => void;
}

export function DonorOperationsSection({
  token,
  donationModalOpen,
  onCloseDonationModal,
}: DonorOperationsSectionProps) {
  // Record donation state
  const [donDonorId, setDonDonorId] = useState<string>("");
  const [donDate, setDonDate] = useState<string>(() =>
    getDefaultDonationDateTime()
  );
  const [donGroup, setDonGroup] = useState<BloodGroup>("O+");
  const [donComponent, setDonComponent] =
    useState<BloodComponent>("WHOLE_BLOOD");
  const [donUnits, setDonUnits] = useState<number>(1);
  const [donNotes, setDonNotes] = useState<string>("");
  const [donSubmitting, setDonSubmitting] = useState(false);
  const [donError, setDonError] = useState<string | null>(null);
  const [lastDonation, setLastDonation] = useState<DonationResponse | null>(
    null
  );

  // Verify existing donation state
  const [verifyDonationId, setVerifyDonationId] = useState<string>("");
  const [verifyStatus, setVerifyStatus] = useState<
    "VERIFIED" | "REJECTED" | "PENDING_VERIFICATION"
  >("VERIFIED");
  const [verifyNotes, setVerifyNotes] = useState<string>("");
  const [verifySubmitting, setVerifySubmitting] = useState(false);
  const [verifyError, setVerifyError] = useState<string | null>(null);
  const [verifySuccess, setVerifySuccess] = useState<string | null>(null);

  // Donor lookup / eligibility / outreach state
  const [lookupId, setLookupId] = useState<string>("");
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupError, setLookupError] = useState<string | null>(null);
  const [donorInfo, setDonorInfo] = useState<DonorStaffResponse | null>(null);

  const [eligNotes, setEligNotes] = useState<string>("");
  const [eligSaving, setEligSaving] = useState(false);
  const [outreachMsg, setOutreachMsg] = useState<string>(
    "A verified hospital has an urgent need for blood donation."
  );
  const [outreachSending, setOutreachSending] = useState(false);
  const [opSuccess, setOpSuccess] = useState<string | null>(null);
  const [opError, setOpError] = useState<string | null>(null);

  const [donorDirectory, setDonorDirectory] = useState<DonorStaffResponse[]>([]);
  const [hospitalDonations, setHospitalDonations] = useState<DonationResponse[]>([]);
  const [directoryGroupFilter, setDirectoryGroupFilter] = useState<string>("");
  const [directoryLoading, setDirectoryLoading] = useState<boolean>(true);
  const [donorReloadTick, setDonorReloadTick] = useState<number>(0);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      listHospitalDonors(
        token,
        {
          blood_group: directoryGroupFilter
            ? (directoryGroupFilter as BloodGroup)
            : undefined,
          limit: 25,
        },
        controller.signal
      ),
      listHospitalDonations(token, { limit: 25 }, controller.signal),
    ])
      .then(([donorsRes, donationsRes]) => {
        setDonorDirectory(donorsRes.items);
        setHospitalDonations(donationsRes.items);
      })
      .catch(() => {
        // Non-blocking: manual lookup/verify forms remain usable
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setDirectoryLoading(false);
        }
      });
    return () => controller.abort();
  }, [token, directoryGroupFilter, donorReloadTick]);

  async function handleRecordDonation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setDonError(null);
    const idNum = Number(donDonorId);
    if (!Number.isInteger(idNum) || idNum <= 0) {
      setDonError("Enter a valid positive Donor ID.");
      return;
    }
    const parsedDate = new Date(donDate);
    if (!donDate || Number.isNaN(parsedDate.getTime())) {
      setDonError("Enter a valid donation date and time.");
      return;
    }

    setDonSubmitting(true);
    try {
      const created = await recordVerifiedDonation(token, {
        donor_id: idNum,
        donation_date: parsedDate.toISOString(),
        blood_group: donGroup,
        component: donComponent,
        units_donated: donUnits,
        notes: donNotes.trim() || undefined,
      });
      setLastDonation(created);
      setDonorReloadTick((t) => t + 1);
      onCloseDonationModal();
    } catch (err: unknown) {
      setDonError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to record donation."
      );
    } finally {
      setDonSubmitting(false);
    }
  }

  async function handleVerifyDonation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setVerifyError(null);
    setVerifySuccess(null);
    const idNum = Number(verifyDonationId);
    if (!Number.isInteger(idNum) || idNum <= 0) {
      setVerifyError("Enter a valid Donation ID.");
      return;
    }

    setVerifySubmitting(true);
    try {
      const updated = await verifyDonationRecord(token, idNum, {
        status: verifyStatus,
        notes: verifyNotes.trim() || undefined,
      });
      setVerifySuccess(`Donation DON-${updated.id} marked ${updated.status}.`);
      setLastDonation(updated);
      setDonorReloadTick((t) => t + 1);
    } catch (err: unknown) {
      setVerifyError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to verify donation record."
      );
    } finally {
      setVerifySubmitting(false);
    }
  }

  async function handleDonorLookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLookupError(null);
    setOpSuccess(null);
    setOpError(null);
    const idNum = Number(lookupId);
    if (!Number.isInteger(idNum) || idNum <= 0) {
      setLookupError("Enter a valid Donor ID.");
      return;
    }

    setLookupLoading(true);
    try {
      const data = await getDonorById(token, idNum);
      setDonorInfo(data);
    } catch (err: unknown) {
      setDonorInfo(null);
      setLookupError(
        err instanceof ApiClientError ? err.message : "Donor not found."
      );
    } finally {
      setLookupLoading(false);
    }
  }

  async function handleToggleEligibility(nextEligible: boolean) {
    if (!donorInfo) return;
    setOpError(null);
    setOpSuccess(null);
    setEligSaving(true);
    try {
      const updated = await updateDonorEligibility(token, donorInfo.id, {
        medically_eligible: nextEligible,
        notes: eligNotes.trim() || undefined,
      });
      setDonorInfo((prev) =>
        prev ? { ...prev, medically_eligible: updated.medically_eligible } : null
      );
      setOpSuccess(
        `Donor #${donorInfo.id} medical eligibility set to ${
          updated.medically_eligible ? "Eligible" : "Not Eligible"
        }.`
      );
    } catch (err: unknown) {
      setOpError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to update donor eligibility."
      );
    } finally {
      setEligSaving(false);
    }
  }

  async function handleSendOutreach(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!donorInfo) return;
    setOpError(null);
    setOpSuccess(null);
    if (outreachMsg.trim().length < 5) {
      setOpError("Outreach message must be at least 5 characters.");
      return;
    }

    setOutreachSending(true);
    try {
      const res = await sendDonorOutreach(token, donorInfo.id, {
        blood_group: BLOOD_GROUPS.includes(donorInfo.blood_group as BloodGroup)
          ? (donorInfo.blood_group as BloodGroup)
          : undefined,
        message: outreachMsg.trim(),
      });
      setOpSuccess(res.message);
    } catch (err: unknown) {
      setOpError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to send donor outreach."
      );
    } finally {
      setOutreachSending(false);
    }
  }

  return (
    <section
      id="donors"
      aria-labelledby="donor-ops-heading"
      className="flex flex-col gap-gutter-lg"
    >
      {/* Live Registered Donors & Hospital Donations Directory */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-lg items-start">
        <div className="xl:col-span-6 bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
          <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
            <div>
              <h2 className="font-headline text-headline-sm text-on-surface">
                Registered Donors Directory
              </h2>
              <p className="font-body text-body-sm text-secondary-text">
                Privacy-scoped donor list. Contact details appear only when the
                donor opted in as available.
              </p>
            </div>
            <select
              value={directoryGroupFilter}
              onChange={(e) => {
                setDirectoryLoading(true);
                setDirectoryGroupFilter(e.target.value);
              }}
              aria-label="Filter donor directory by blood group"
              className="px-gutter-sm py-1 bg-surface-container-low text-on-surface border border-outline rounded-sm font-body text-body-sm"
            >
              <option value="">All Groups</option>
              {BLOOD_GROUPS.map((g) => (
                <option key={g} value={g}>
                  {g}
                </option>
              ))}
            </select>
          </div>

          {directoryLoading ? (
            <p className="font-body text-body-sm text-secondary-text">
              Loading donor directory...
            </p>
          ) : donorDirectory.length === 0 ? (
            <p className="font-body text-body-sm text-secondary-text">
              No registered donors match the current filter.
            </p>
          ) : (
            <div className="overflow-x-auto border border-outline rounded-sm max-h-64 overflow-y-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-surface-container-low border-b border-outline font-label text-label-sm text-secondary-text uppercase">
                    <th className="py-2 px-3">ID</th>
                    <th className="py-2 px-3">Group</th>
                    <th className="py-2 px-3">City</th>
                    <th className="py-2 px-3">Status</th>
                    <th className="py-2 px-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline font-body text-body-sm">
                  {donorDirectory.map((d) => (
                    <tr key={d.id}>
                      <td className="py-2 px-3 font-mono tabular-nums">
                        D-{d.id}
                      </td>
                      <td className="py-2 px-3 font-medium text-primary">
                        {d.blood_group}
                      </td>
                      <td className="py-2 px-3">{d.city}</td>
                      <td className="py-2 px-3">
                        <Badge
                          variant={d.medically_eligible ? "success" : "warning"}
                        >
                          {d.medically_eligible ? "Eligible" : "Unverified"}
                        </Badge>
                      </td>
                      <td className="py-2 px-3 text-right">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => {
                            setLookupId(String(d.id));
                            setDonDonorId(String(d.id));
                            setDonorInfo(d);
                          }}
                        >
                          Select
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="xl:col-span-6 bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
          <div>
            <h2 className="font-headline text-headline-sm text-on-surface">
              Hospital Donation Records
            </h2>
            <p className="font-body text-body-sm text-secondary-text">
              Donations recorded for your hospital. Verified donations can be
              linked to inventory batches for traceability.
            </p>
          </div>

          {hospitalDonations.length === 0 ? (
            <p className="font-body text-body-sm text-secondary-text">
              No donation records logged for this hospital yet.
            </p>
          ) : (
            <div className="overflow-x-auto border border-outline rounded-sm max-h-64 overflow-y-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-surface-container-low border-b border-outline font-label text-label-sm text-secondary-text uppercase">
                    <th className="py-2 px-3">Donation</th>
                    <th className="py-2 px-3">Donor</th>
                    <th className="py-2 px-3">Group / Comp</th>
                    <th className="py-2 px-3">Status</th>
                    <th className="py-2 px-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline font-body text-body-sm">
                  {hospitalDonations.map((don) => (
                    <tr key={don.id}>
                      <td className="py-2 px-3 font-mono tabular-nums">
                        DON-{don.id}
                      </td>
                      <td className="py-2 px-3 font-mono tabular-nums">
                        D-{don.donor_id}
                      </td>
                      <td className="py-2 px-3 whitespace-nowrap">
                        {don.blood_group} • {don.component} ({don.units_donated}u)
                      </td>
                      <td className="py-2 px-3">
                        <Badge
                          variant={
                            don.status === "VERIFIED"
                              ? "success"
                              : don.status === "REJECTED"
                              ? "error"
                              : "warning"
                          }
                        >
                          {don.status}
                        </Badge>
                      </td>
                      <td className="py-2 px-3 text-right">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => setVerifyDonationId(String(don.id))}
                        >
                          Review
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-lg items-start">
      {/* Left: Privacy-Scoped Donor Lookup, Eligibility & Outreach */}
      <div className="xl:col-span-7 bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
        <div>
          <h2
            id="donor-ops-heading"
            className="font-headline text-headline-sm text-on-surface"
          >
            Donor Eligibility &amp; Outreach (By Donor ID)
          </h2>
          <p className="font-body text-body-sm text-secondary-text">
            Look up a specific donor by ID (`GET /donors/{"{donor_id}"}`).
            Contact details are shown only when the donor has opted in as
            available.
          </p>
        </div>

        <form onSubmit={handleDonorLookup} className="flex flex-wrap gap-gutter-sm">
          <input
            type="number"
            min={1}
            value={lookupId}
            onChange={(e) => setLookupId(e.target.value)}
            placeholder="Enter Donor ID (e.g. 1)"
            className="flex-1 min-w-44 px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
          />
          <Button type="submit" variant="secondary" size="md" disabled={lookupLoading}>
            {lookupLoading ? "Loading..." : "Lookup Donor"}
          </Button>
        </form>

        {lookupError ? (
          <AlertBanner variant="error">{lookupError}</AlertBanner>
        ) : null}
        {opError ? <AlertBanner variant="error">{opError}</AlertBanner> : null}
        {opSuccess ? (
          <AlertBanner variant="success">{opSuccess}</AlertBanner>
        ) : null}

        {donorInfo ? (
          <div className="border border-outline rounded-sm p-gutter-md bg-surface-container-low flex flex-col gap-gutter-md">
            <div className="flex flex-wrap items-center justify-between gap-gutter-sm border-b border-outline pb-gutter-sm">
              <div>
                <p className="font-headline text-title-md text-on-surface">
                  Donor #{donorInfo.id} • {donorInfo.blood_group}
                </p>
                <p className="font-body text-body-sm text-secondary-text">
                  {donorInfo.city}, {donorInfo.state}
                </p>
              </div>
              <div className="flex items-center gap-gutter-xs">
                <Badge variant={donorInfo.is_available ? "success" : "neutral"} dot>
                  {donorInfo.is_available ? "Available" : "Unavailable"}
                </Badge>
                <Badge
                  variant={donorInfo.medically_eligible ? "success" : "warning"}
                  dot
                >
                  {donorInfo.medically_eligible ? "Eligible" : "Not Verified"}
                </Badge>
              </div>
            </div>

            {donorInfo.full_name || donorInfo.phone ? (
              <p className="font-mono text-mono-sm text-on-surface">
                Contact (Opted In): {donorInfo.full_name ?? "Donor"} •{" "}
                {donorInfo.phone ?? "No phone"}
              </p>
            ) : (
              <p className="font-body text-body-sm text-secondary-text">
                Personal contact details are hidden because donor availability is
                off.
              </p>
            )}

            {/* Eligibility Controls */}
            <div className="flex flex-col gap-gutter-xs pt-gutter-sm border-t border-outline">
              <span className="font-label text-label-md text-on-surface">
                Clinical Eligibility Assessment
              </span>
              <input
                type="text"
                maxLength={300}
                value={eligNotes}
                onChange={(e) => setEligNotes(e.target.value)}
                placeholder="Screening notes (optional)"
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-sm"
              />
              <div className="flex flex-wrap gap-gutter-sm pt-gutter-xs">
                <Button
                  variant="primary"
                  size="sm"
                  disabled={eligSaving}
                  onClick={() => handleToggleEligibility(true)}
                >
                  Mark Eligible
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={eligSaving}
                  onClick={() => handleToggleEligibility(false)}
                >
                  Mark Not Eligible
                </Button>
              </div>
            </div>

            {/* Outreach Form */}
            <form
              onSubmit={handleSendOutreach}
              className="flex flex-col gap-gutter-xs pt-gutter-sm border-t border-outline"
            >
              <span className="font-label text-label-md text-on-surface">
                Send Outreach Notification
              </span>
              <textarea
                rows={2}
                minLength={5}
                maxLength={400}
                value={outreachMsg}
                onChange={(e) => setOutreachMsg(e.target.value)}
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-sm"
              />
              <div>
                <Button
                  type="submit"
                  variant="secondary"
                  size="sm"
                  disabled={outreachSending}
                >
                  {outreachSending ? "Sending..." : "Queue Outreach Alert"}
                </Button>
              </div>
            </form>
          </div>
        ) : null}
      </div>

      {/* Right: Verify Existing Donation */}
      <div className="xl:col-span-5 bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
        <div>
          <h3 className="font-headline text-headline-sm text-on-surface">
            Verify Donation Record
          </h3>
          <p className="font-body text-body-sm text-secondary-text">
            Update verification status for an existing donation (`PATCH
            /donors/donations/{"{id}"}/verify`).
          </p>
        </div>

        {lastDonation ? (
          <AlertBanner variant="success" title={`Donation DON-${lastDonation.id}:`}>
            {lastDonation.blood_group} ({lastDonation.component}) •{" "}
            {lastDonation.units_donated} unit(s) • Status: {lastDonation.status}
          </AlertBanner>
        ) : null}

        {verifyError ? (
          <AlertBanner variant="error">{verifyError}</AlertBanner>
        ) : null}
        {verifySuccess ? (
          <AlertBanner variant="success">{verifySuccess}</AlertBanner>
        ) : null}

        <form onSubmit={handleVerifyDonation} className="flex flex-col gap-gutter-md">
          <div className="grid grid-cols-2 gap-gutter-md">
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Donation ID
              </span>
              <input
                type="number"
                min={1}
                required
                value={verifyDonationId}
                onChange={(e) => setVerifyDonationId(e.target.value)}
                placeholder="e.g. 1"
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
              />
            </label>

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Verification Status
              </span>
              <select
                value={verifyStatus}
                onChange={(e) =>
                  setVerifyStatus(
                    e.target.value as
                      | "VERIFIED"
                      | "REJECTED"
                      | "PENDING_VERIFICATION"
                  )
                }
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-sm"
              >
                <option value="VERIFIED">VERIFIED</option>
                <option value="REJECTED">REJECTED</option>
                <option value="PENDING_VERIFICATION">
                  PENDING_VERIFICATION
                </option>
              </select>
            </label>
          </div>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Verification Notes
            </span>
            <input
              type="text"
              maxLength={500}
              value={verifyNotes}
              onChange={(e) => setVerifyNotes(e.target.value)}
              placeholder="Optional screening notes"
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
            />
          </label>

          <Button
            type="submit"
            variant="primary"
            size="md"
            disabled={verifySubmitting}
          >
            {verifySubmitting ? "Updating..." : "Update Verification"}
          </Button>
        </form>
      </div>
      </div>

      {/* RECORD DONATION MODAL */}
      <Modal
        open={donationModalOpen}
        onClose={onCloseDonationModal}
        title="Record Incoming Donation"
        subtitle="Creates a verified donation record via POST /donors/donations."
      >
        <form onSubmit={handleRecordDonation} className="flex flex-col gap-gutter-md">
          {donError ? <AlertBanner variant="error">{donError}</AlertBanner> : null}

          <div className="grid grid-cols-2 gap-gutter-md">
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Donor ID
              </span>
              <input
                type="number"
                min={1}
                required
                value={donDonorId}
                onChange={(e) => setDonDonorId(e.target.value)}
                placeholder="e.g. 1"
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
              />
            </label>

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Units Donated
              </span>
              <input
                type="number"
                min={1}
                max={10}
                required
                value={donUnits}
                onChange={(e) => setDonUnits(Number(e.target.value) || 1)}
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
              />
            </label>
          </div>

          <div className="grid grid-cols-2 gap-gutter-md">
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Blood Group
              </span>
              <select
                value={donGroup}
                onChange={(e) => setDonGroup(e.target.value as BloodGroup)}
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
              >
                {BLOOD_GROUPS.map((g) => (
                  <option key={g} value={g}>
                    {g}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Component
              </span>
              <select
                value={donComponent}
                onChange={(e) =>
                  setDonComponent(e.target.value as BloodComponent)
                }
                className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
              >
                {BLOOD_COMPONENTS.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Donation Date &amp; Time
            </span>
            <input
              type="datetime-local"
              required
              value={donDate}
              onChange={(e) => setDonDate(e.target.value)}
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Clinical Notes (optional)
            </span>
            <input
              type="text"
              maxLength={500}
              value={donNotes}
              onChange={(e) => setDonNotes(e.target.value)}
              className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
            />
          </label>

          <div className="flex items-center justify-end gap-gutter-sm pt-gutter-md border-t border-outline">
            <Button
              variant="secondary"
              size="md"
              onClick={onCloseDonationModal}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="md"
              disabled={donSubmitting}
            >
              {donSubmitting ? "Recording..." : "Log Donation"}
            </Button>
          </div>
        </form>
      </Modal>
    </section>
  );
}
