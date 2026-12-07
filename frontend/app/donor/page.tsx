"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import {
  AlertBanner,
  Badge,
  Button,
  DataTable,
  EmptyState,
  ErrorState,
  LoadingState,
  ProtectedRoute,
  WorkspaceShell,
  type BadgeVariant,
  type DataTableColumn,
  type WorkspaceNavItem,
} from "@/components";
import {
  ApiClientError,
  getMyDonorProfile,
  listMyDonations,
  listMyNotifications,
  markNotificationRead,
  updateMyDonorAvailability,
  updateMyDonorProfile,
  type BloodGroup,
  type DonationResponse,
  type DonorResponse,
  type NotificationResponse,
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

function formatDate(isoString?: string | null): string {
  if (!isoString) return "Not recorded";
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return isoString;
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(parsed);
}

function formatDateTime(isoString: string): string {
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return isoString;
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(parsed);
}

function donationStatusVariant(status: string): BadgeVariant {
  switch (status) {
    case "VERIFIED":
      return "success";
    case "REJECTED":
      return "error";
    case "PENDING_VERIFICATION":
    default:
      return "warning";
  }
}

function DonorPortalContent() {
  const router = useRouter();
  const { user, token, logout } = useAuth();

  const [donor, setDonor] = useState<DonorResponse | null>(null);
  const [donations, setDonations] = useState<DonationResponse[]>([]);
  const [donationsTotal, setDonationsTotal] = useState<number>(0);
  const [notifications, setNotifications] = useState<NotificationResponse[]>(
    []
  );
  const [unreadCount, setUnreadCount] = useState<number>(0);

  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState<number>(0);

  const [availabilitySaving, setAvailabilitySaving] = useState<boolean>(false);
  const [availabilityError, setAvailabilityError] = useState<string | null>(
    null
  );

  // Profile edit form state
  const [editGroup, setEditGroup] = useState<BloodGroup>("O-");
  const [editCity, setEditCity] = useState<string>("");
  const [editState, setEditState] = useState<string>("");
  const [editPincode, setEditPincode] = useState<string>("");
  const [editAddress, setEditAddress] = useState<string>("");
  const [editLastDonation, setEditLastDonation] = useState<string>("");

  const [profileSaving, setProfileSaving] = useState<boolean>(false);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [profileSuccess, setProfileSuccess] = useState<string | null>(null);
  const [markingId, setMarkingId] = useState<number | null>(null);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();

    Promise.all([
      getMyDonorProfile(token, controller.signal),
      listMyDonations(token, { skip: 0, limit: 20 }, controller.signal),
      listMyNotifications(token, { skip: 0, limit: 20 }, controller.signal),
    ])
      .then(([donorData, donationsData, notifData]) => {
        setDonor(donorData);
        setEditGroup(
          BLOOD_GROUPS.includes(donorData.blood_group as BloodGroup)
            ? (donorData.blood_group as BloodGroup)
            : "O-"
        );
        setEditCity(donorData.city);
        setEditState(donorData.state);
        setEditPincode(donorData.pincode);
        setEditAddress(donorData.address ?? "");
        setEditLastDonation(donorData.last_donation_date ?? "");

        setDonations(donationsData.items);
        setDonationsTotal(donationsData.total);

        setNotifications(notifData.items);
        setUnreadCount(notifData.unread_count);
        setErrorMessage(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        const message =
          err instanceof ApiClientError
            ? err.message
            : "Unable to load donor portal data.";
        setErrorMessage(message);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [token, reloadTick]);

  async function handleToggleAvailability() {
    if (!token || !donor) return;
    setAvailabilityError(null);
    setAvailabilitySaving(true);
    try {
      const updated = await updateMyDonorAvailability(
        token,
        !donor.is_available
      );
      setDonor(updated);
    } catch (err: unknown) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Unable to update availability status.";
      setAvailabilityError(message);
    } finally {
      setAvailabilitySaving(false);
    }
  }

  async function handleMarkRead(notificationId: number) {
    if (!token) return;
    setMarkingId(notificationId);
    try {
      const updated = await markNotificationRead(token, notificationId);
      setNotifications((prev) =>
        prev.map((n) => (n.id === notificationId ? updated : n))
      );
      setUnreadCount((prev) => Math.max(0, prev - 1));
    } catch {
      // Keep existing state if mark-as-read fails
    } finally {
      setMarkingId(null);
    }
  }

  async function handleProfileSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setProfileError(null);
    setProfileSuccess(null);

    if (editCity.trim().length < 2 || editState.trim().length < 2) {
      setProfileError("City and state must be at least 2 characters.");
      return;
    }
    if (editPincode.trim().length < 4 || editPincode.trim().length > 10) {
      setProfileError("PIN code must be 4 to 10 characters.");
      return;
    }
    if (editLastDonation) {
      const today = new Date().toISOString().slice(0, 10);
      if (editLastDonation > today) {
        setProfileError("Last donation date cannot be in the future.");
        return;
      }
    }

    setProfileSaving(true);
    try {
      const updated = await updateMyDonorProfile(token, {
        blood_group: editGroup,
        city: editCity.trim(),
        state: editState.trim(),
        pincode: editPincode.trim(),
        address: editAddress.trim() || undefined,
        last_donation_date: editLastDonation || undefined,
      });
      setDonor(updated);
      setProfileSuccess("Donor profile updated.");
    } catch (err: unknown) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Unable to update donor profile.";
      setProfileError(message);
    } finally {
      setProfileSaving(false);
    }
  }

  const navItems: WorkspaceNavItem[] = [
    { label: "Overview", href: "#overview", active: true },
    {
      label: "Notifications",
      href: "#notifications",
      badgeCount: unreadCount,
    },
    { label: "Donation History", href: "#donation-history" },
    { label: "Profile Settings", href: "#profile-settings" },
    { label: "Account Security", href: "/account/security" },
  ];

  const donationColumns: DataTableColumn<DonationResponse>[] = [
    {
      key: "date",
      header: "Date",
      className:
        "font-mono text-mono-sm text-on-surface tabular-nums whitespace-nowrap",
      render: (d) => formatDate(d.donation_date),
    },
    {
      key: "id",
      header: "Record ID",
      className:
        "font-mono text-mono-sm text-secondary-text tabular-nums whitespace-nowrap",
      render: (d) => `DON-${d.id}`,
    },
    {
      key: "hospital",
      header: "Hospital",
      className: "font-body text-body-md text-on-surface whitespace-nowrap",
      render: (d) => `Hospital #${d.hospital_id}`,
    },
    {
      key: "details",
      header: "Group / Comp",
      className: "whitespace-nowrap",
      render: (d) => (
        <span>
          <span className="font-headline text-title-md text-primary">
            {d.blood_group}
          </span>{" "}
          <span className="font-body text-body-sm text-secondary-text">
            {d.component} • {d.units_donated}{" "}
            {d.units_donated === 1 ? "unit" : "units"}
          </span>
        </span>
      ),
    },
    {
      key: "status",
      header: "Verification",
      className: "whitespace-nowrap",
      render: (d) => (
        <Badge variant={donationStatusVariant(d.status)} dot>
          {d.status}
        </Badge>
      ),
    },
  ];

  const identityCard = (
    <div className="flex flex-col gap-gutter-xs">
      <div className="flex items-center justify-between gap-gutter-xs">
        <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
          Voluntary Donor
        </span>
        <span className="font-headline text-label-md text-primary">
          {donor?.blood_group ?? "—"}
        </span>
      </div>
      <p className="font-headline text-title-md text-on-surface">
        {user?.full_name ?? "Donor"}
      </p>
      <p className="font-mono text-mono-sm text-secondary-text-on-bg tabular-nums">
        {donor ? `${donor.city} • ${donor.pincode}` : "Profile loading"}
      </p>
    </div>
  );

  const sidebarFooter = (
    <div className="flex flex-col gap-gutter-sm">
      <div className="flex flex-col gap-gutter-xs">
        <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
          Donor Reference
        </span>
        <p className="font-mono text-mono-sm text-on-surface tabular-nums">
          {donor ? `BL-DNR-${donor.id}` : "—"}
        </p>
      </div>
      <Button
        variant="secondary"
        size="sm"
        fullWidth
        onClick={() => {
          logout();
          router.push("/login");
        }}
      >
        Sign Out
      </Button>
    </div>
  );

  return (
    <WorkspaceShell
      title="Donor Portal"
      subtitle="Voluntary donor coordination • Separate from verified hospital blood inventory"
      identityCard={identityCard}
      sidebarFooter={sidebarFooter}
      navItems={navItems}
      headerActions={
        donor ? (
          <button
            type="button"
            disabled={availabilitySaving}
            onClick={handleToggleAvailability}
            className={[
              "inline-flex items-center gap-1.5 px-gutter-md py-gutter-sm border border-outline rounded-sm font-label text-label-md whitespace-nowrap cursor-pointer disabled:opacity-50",
              donor.is_available
                ? "bg-success-container text-on-success-container"
                : "bg-surface-container text-on-surface-container",
            ].join(" ")}
          >
            <span
              className={[
                "w-2 h-2 rounded-full shrink-0",
                donor.is_available ? "bg-success" : "bg-secondary-text",
              ].join(" ")}
              aria-hidden="true"
            />
            <span>
              {availabilitySaving
                ? "Updating..."
                : donor.is_available
                ? "Available"
                : "Unavailable"}
            </span>
          </button>
        ) : null
      }
    >
      {loading ? (
        <LoadingState
          message="Loading donor profile, donations, and notifications..."
          rows={4}
        />
      ) : errorMessage || !donor ? (
        <ErrorState
          title="Could not load donor portal"
          message={errorMessage ?? "Donor profile not found."}
          onRetry={() => {
            setLoading(true);
            setErrorMessage(null);
            setReloadTick((t) => t + 1);
          }}
        />
      ) : (
        <>
          {/* Mandatory Clinical Safeguard Banner */}
          <AlertBanner variant="info" title="Clinical Safeguard:">
            {donor.eligibility_notice}
          </AlertBanner>

          {availabilityError ? (
            <AlertBanner variant="error">{availabilityError}</AlertBanner>
          ) : null}

          {/* SECTION 1: OVERVIEW */}
          <section
            id="overview"
            aria-labelledby="overview-heading"
            className="flex flex-col gap-gutter-lg"
          >
            <h2
              id="overview-heading"
              className="font-headline text-headline-sm text-on-surface"
            >
              Donor Overview
            </h2>

            {/* 4-Column Metric Strip */}
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 bg-surface border border-outline rounded divide-y sm:divide-y-0 sm:divide-x divide-outline">
              <div className="p-gutter-lg flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-secondary-text uppercase">
                  Blood Group
                </span>
                <span className="font-headline text-headline-lg-mobile lg:text-headline-lg text-primary">
                  {donor.blood_group}
                </span>
                <span className="font-body text-body-sm text-secondary-text">
                  {donor.city}, {donor.state} ({donor.pincode})
                </span>
              </div>

              <div className="p-gutter-lg flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-secondary-text uppercase">
                  Outreach Availability
                </span>
                <span
                  className={[
                    "font-headline text-headline-md",
                    donor.is_available ? "text-success" : "text-secondary-text",
                  ].join(" ")}
                >
                  {donor.is_available ? "Available" : "Unavailable"}
                </span>
                <span className="font-body text-body-sm text-secondary-text">
                  Willingness to be contacted only
                </span>
              </div>

              <div className="p-gutter-lg flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-secondary-text uppercase">
                  Medical Eligibility
                </span>
                <span
                  className={[
                    "font-headline text-headline-md",
                    donor.medically_eligible
                      ? "text-success"
                      : "text-secondary-text",
                  ].join(" ")}
                >
                  {donor.medically_eligible
                    ? "Verified Eligible"
                    : "Pending Clinical Review"}
                </span>
                <span className="font-body text-body-sm text-secondary-text">
                  Verified by hospital staff only
                </span>
              </div>

              <div className="p-gutter-lg flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-secondary-text uppercase">
                  Recorded Donations
                </span>
                <span className="font-headline text-headline-lg-mobile lg:text-headline-lg text-on-surface font-mono tabular-nums">
                  {donationsTotal}
                </span>
                <span className="font-body text-body-sm text-secondary-text">
                  Last donation: {formatDate(donor.last_donation_date)}
                </span>
              </div>
            </div>

            {/* Availability Management + Quick Notification Summary */}
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-lg items-stretch">
              <div className="xl:col-span-6 bg-surface border border-outline rounded p-gutter-lg flex flex-col justify-between gap-gutter-md">
                <div className="flex flex-col gap-gutter-sm">
                  <div className="flex items-center justify-between gap-gutter-sm">
                    <h3 className="font-headline text-title-md text-on-surface">
                      Availability Management
                    </h3>
                    <Badge
                      variant={donor.is_available ? "success" : "neutral"}
                      dot
                    >
                      {donor.is_available ? "Available" : "Unavailable"}
                    </Badge>
                  </div>
                  <p className="font-body text-body-md text-secondary-text">
                    Setting your status to Available indicates willingness to
                    receive outreach from verified hospitals in {donor.city}. It
                    does not establish medical eligibility—qualified blood-bank
                    personnel assess suitability on-site.
                  </p>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-gutter-md pt-gutter-md border-t border-outline">
                  <span className="font-mono text-mono-sm text-secondary-text tabular-nums">
                    Updated: {formatDate(donor.updated_at)}
                  </span>
                  <Button
                    variant="secondary"
                    size="md"
                    disabled={availabilitySaving}
                    onClick={handleToggleAvailability}
                  >
                    {availabilitySaving
                      ? "Saving..."
                      : donor.is_available
                      ? "Pause Availability"
                      : "Mark Available"}
                  </Button>
                </div>
              </div>

              <div className="xl:col-span-6 bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
                <div className="flex items-center justify-between">
                  <h3 className="font-headline text-title-md text-on-surface">
                    Recent Notifications
                  </h3>
                  <Badge variant={unreadCount > 0 ? "warning" : "neutral"}>
                    {unreadCount} unread
                  </Badge>
                </div>

                {notifications.length === 0 ? (
                  <p className="font-body text-body-sm text-secondary-text">
                    No notifications received yet.
                  </p>
                ) : (
                  <ul className="divide-y divide-outline">
                    {notifications.slice(0, 3).map((n) => (
                      <li
                        key={n.id}
                        className="py-gutter-sm flex items-start justify-between gap-gutter-md"
                      >
                        <div className="flex flex-col gap-gutter-xs">
                          <span className="font-label text-label-md text-on-surface">
                            {n.title}
                          </span>
                          <span className="font-body text-body-sm text-secondary-text">
                            {n.message}
                          </span>
                        </div>
                        <span className="font-mono text-mono-sm text-secondary-text tabular-nums whitespace-nowrap">
                          {formatDateTime(n.created_at)}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </section>

          {/* SECTION 2: NOTIFICATIONS INBOX */}
          <section
            id="notifications"
            aria-labelledby="notifications-heading"
            className="flex flex-col gap-gutter-md"
          >
            <div className="flex flex-wrap items-center justify-between gap-gutter-md">
              <div>
                <h2
                  id="notifications-heading"
                  className="font-headline text-headline-sm text-on-surface"
                >
                  Notifications &amp; Hospital Outreach
                </h2>
                <p className="font-body text-body-sm text-secondary-text-on-bg">
                  Alerts and verification updates sent to your donor account.
                </p>
              </div>
            </div>

            {notifications.length === 0 ? (
              <EmptyState
                title="No notifications yet"
                description="Hospital outreach alerts and donation verification updates will appear here."
              />
            ) : (
              <div className="bg-surface border border-outline rounded divide-y divide-outline">
                {notifications.map((n) => (
                  <div
                    key={n.id}
                    className={[
                      "p-gutter-md flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-md",
                      !n.is_read ? "bg-surface-container-low" : "",
                    ]
                      .filter(Boolean)
                      .join(" ")}
                  >
                    <div className="flex flex-col gap-gutter-xs">
                      <div className="flex flex-wrap items-center gap-gutter-sm">
                        <span className="font-label text-label-lg text-on-surface">
                          {n.title}
                        </span>
                        <Badge variant={n.is_read ? "neutral" : "warning"} dot>
                          {n.is_read ? "Read" : "Unread"}
                        </Badge>
                      </div>
                      <p className="font-body text-body-sm text-secondary-text-on-bg">
                        {n.message}
                      </p>
                      <span className="font-mono text-mono-sm text-secondary-text tabular-nums">
                        {formatDateTime(n.created_at)}
                      </span>
                    </div>

                    {!n.is_read ? (
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={markingId === n.id}
                        onClick={() => handleMarkRead(n.id)}
                      >
                        {markingId === n.id ? "Marking..." : "Mark as Read"}
                      </Button>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* SECTION 3: DONATION HISTORY */}
          <section
            id="donation-history"
            aria-labelledby="history-heading"
            className="flex flex-col gap-gutter-md"
          >
            <div>
              <h2
                id="history-heading"
                className="font-headline text-headline-sm text-on-surface"
              >
                Donation History
              </h2>
              <p className="font-body text-body-sm text-secondary-text-on-bg">
                Donations recorded and verified by authorized hospital blood-bank
                staff.
              </p>
            </div>

            {donations.length === 0 ? (
              <EmptyState
                title="No recorded donations yet"
                description="Donations recorded by verified hospital blood banks will appear here with their verification status."
              />
            ) : (
              <DataTable
                columns={donationColumns}
                rows={donations}
                getRowKey={(d) => d.id}
                caption="Donor donation history"
                renderMobileRow={(d) => (
                  <div className="p-gutter-md flex flex-col gap-gutter-xs">
                    <div className="flex items-center justify-between gap-gutter-sm">
                      <span className="font-mono text-mono-sm text-on-surface tabular-nums">
                        {formatDate(d.donation_date)} • DON-{d.id}
                      </span>
                      <Badge variant={donationStatusVariant(d.status)} dot>
                        {d.status}
                      </Badge>
                    </div>
                    <p className="font-body text-body-sm text-secondary-text">
                      Hospital #{d.hospital_id} • {d.blood_group} {d.component} (
                      {d.units_donated}{" "}
                      {d.units_donated === 1 ? "unit" : "units"})
                    </p>
                  </div>
                )}
              />
            )}
          </section>

          {/* SECTION 4: DONOR PROFILE SETTINGS */}
          <section
            id="profile-settings"
            aria-labelledby="profile-heading"
            className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-lg items-start"
          >
            <form
              onSubmit={handleProfileSave}
              className="xl:col-span-7 bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md"
            >
              <h2
                id="profile-heading"
                className="font-headline text-headline-sm text-on-surface"
              >
                Donor Profile
              </h2>

              {profileError ? (
                <AlertBanner variant="error">{profileError}</AlertBanner>
              ) : null}
              {profileSuccess ? (
                <AlertBanner variant="success">{profileSuccess}</AlertBanner>
              ) : null}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
                <label className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-md text-on-surface">
                    Blood group
                  </span>
                  <select
                    value={editGroup}
                    onChange={(e) => setEditGroup(e.target.value as BloodGroup)}
                    className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-headline text-title-md"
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
                    PIN code
                  </span>
                  <input
                    type="text"
                    required
                    maxLength={10}
                    value={editPincode}
                    onChange={(e) => setEditPincode(e.target.value)}
                    className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
                  />
                </label>

                <label className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-md text-on-surface">
                    City
                  </span>
                  <input
                    type="text"
                    required
                    value={editCity}
                    onChange={(e) => setEditCity(e.target.value)}
                    className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
                  />
                </label>

                <label className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-md text-on-surface">
                    State
                  </span>
                  <input
                    type="text"
                    required
                    value={editState}
                    onChange={(e) => setEditState(e.target.value)}
                    className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
                  />
                </label>

                <label className="flex flex-col gap-gutter-xs sm:col-span-2">
                  <span className="font-label text-label-md text-on-surface">
                    Address (optional)
                  </span>
                  <input
                    type="text"
                    maxLength={300}
                    value={editAddress}
                    onChange={(e) => setEditAddress(e.target.value)}
                    placeholder="Street or locality"
                    className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
                  />
                </label>

                <label className="flex flex-col gap-gutter-xs sm:col-span-2">
                  <span className="font-label text-label-md text-on-surface">
                    Last donation date (optional)
                  </span>
                  <input
                    type="date"
                    value={editLastDonation}
                    onChange={(e) => setEditLastDonation(e.target.value)}
                    className="px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-mono text-mono-md"
                  />
                </label>
              </div>

              <div className="flex justify-end pt-gutter-sm border-t border-outline">
                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  disabled={profileSaving}
                >
                  {profileSaving ? "Saving..." : "Save Profile"}
                </Button>
              </div>
            </form>

            {/* Read-only Medical Eligibility & Privacy Governance */}
            <div className="xl:col-span-5 bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
              <h3 className="font-headline text-headline-sm text-on-surface">
                Medical Eligibility &amp; Privacy
              </h3>
              <div className="flex flex-col divide-y divide-outline">
                <div className="py-gutter-sm flex items-center justify-between gap-gutter-md">
                  <span className="font-label text-label-md text-on-surface">
                    Eligibility Status
                  </span>
                  <Badge
                    variant={donor.medically_eligible ? "success" : "warning"}
                    dot
                  >
                    {donor.medically_eligible
                      ? "Verified Eligible"
                      : "Not Yet Verified"}
                  </Badge>
                </div>
                <p className="py-gutter-sm font-body text-body-sm text-secondary-text">
                  Medical eligibility can only be updated by verified hospital
                  blood-bank staff after clinical screening.
                </p>
                <p className="py-gutter-sm font-body text-body-sm text-secondary-text">
                  Public views never expose your phone number or street address.
                </p>
              </div>
            </div>
          </section>
        </>
      )}
    </WorkspaceShell>
  );
}

export default function DonorPortalPage() {
  return (
    <ProtectedRoute allowedRoles={["DONOR"]} loginHref="/login">
      <DonorPortalContent />
    </ProtectedRoute>
  );
}
