"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import {
  Badge,
  Button,
  ButtonLink,
  PublicFooter,
  PublicHeader,
} from "@/components";
import { SearchIcon } from "@/components/ui/Icons";

const BLOOD_GROUPS = ["O-", "O+", "A+", "A-", "B+", "B-", "AB+", "AB-"] as const;

const BLOOD_COMPONENTS = [
  { value: "PRBC", label: "Packed Red Blood Cells (PRBC)", short: "PRBC" },
  { value: "PLATELETS", label: "Single Donor Platelets (SDP)", short: "Platelets" },
  { value: "FFP", label: "Fresh Frozen Plasma (FFP)", short: "FFP" },
  { value: "WHOLE_BLOOD", label: "Whole Blood", short: "Whole Blood" },
] as const;

const HOW_IT_WORKS_STEPS = [
  {
    step: "STEP 1",
    title: "Search verified availability",
    description:
      "Filter licensed hospital blood banks by blood group, component, and PIN code.",
  },
  {
    step: "STEP 2",
    title: "Submit a blood request",
    description:
      "Send a structured request with patient contact and required-by urgency.",
  },
  {
    step: "STEP 3",
    title: "Hospital reviews & confirms",
    description:
      "Authorized blood-bank staff verify physical stock and cross-matching directly.",
  },
  {
    step: "STEP 4",
    title: "Track request status",
    description:
      "Follow clear timestamps from Pending and Under Review to Confirmed or Fulfilled.",
  },
] as const;

const TRUST_STANDARDS = [
  {
    title: "Hospital Verification",
    description:
      "Blood-bank staff accounts cannot be self-registered and require facility license verification.",
    accent: true,
  },
  {
    title: "Inventory Timestamps",
    description:
      "Every reported stock count displays its last-updated IST timestamp and facility source.",
    accent: false,
  },
  {
    title: "Patient Privacy",
    description:
      "Patient identities are never exposed in donor outreach, and staff views mask phone numbers by default.",
    accent: false,
  },
  {
    title: "Medical Authority",
    description:
      "BLOODLINK never automates transfusion compatibility or donor eligibility; clinical decisions remain with medical staff.",
    accent: false,
  },
] as const;

export default function HomePage() {
  const router = useRouter();
  const [bloodGroup, setBloodGroup] = useState<string>("O-");
  const [component, setComponent] = useState<string>("PRBC");
  const [location, setLocation] = useState<string>("");

  const selectedComponentShort =
    BLOOD_COMPONENTS.find((c) => c.value === component)?.short ?? "PRBC";

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const params = new URLSearchParams();
    if (bloodGroup) params.set("blood_group", bloodGroup);
    if (component) params.set("component", component);
    if (location.trim()) params.set("location", location.trim());
    router.push(`/search?${params.toString()}`);
  }

  return (
    <div className="min-h-screen flex flex-col bg-background text-on-background">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-sm focus:bg-surface focus:px-4 focus:py-2 focus:text-label-md focus:text-on-surface focus:border focus:border-outline-strong"
      >
        Skip to main content
      </a>

      <PublicHeader
        navItems={[
          { label: "Find Blood", href: "/search" },
          { label: "Blood Radar", href: "/radar" },
          { label: "Become a Donor", href: "/#for-donors" },
          { label: "For Hospitals", href: "/#for-hospitals" },
          { label: "About", href: "/#trust-safety" },
        ]}
        loginHref="/login"
        loginLabel="Login"
      />

      <main id="main-content" className="flex-1 flex flex-col">
        {/* HERO SECTION */}
        <section className="bg-surface border-b border-outline">
          <div className="max-w-7xl mx-auto px-gutter-md lg:px-gutter-lg py-gutter-xl lg:py-section grid grid-cols-1 lg:grid-cols-12 gap-gutter-xl items-center">
            <div className="lg:col-span-7 flex flex-col gap-gutter-lg">
              <div className="flex items-center gap-gutter-sm">
                <span className="font-label text-label-sm text-primary uppercase">
                  Every Drop Matters.
                </span>
                <span className="text-outline-strong" aria-hidden="true">
                  •
                </span>
                <span className="font-label text-label-sm text-secondary-text uppercase">
                  Healthcare Infrastructure
                </span>
              </div>

              <h1 className="font-headline text-display-lg-mobile lg:text-display-lg text-on-surface text-balance">
                When Every Second Matters, Availability Matters.
              </h1>

              <p className="font-body text-body-lg text-secondary-text max-w-prose text-pretty">
                BLOODLINK connects patients with verified hospital blood-bank
                inventory and coordinates voluntary donor outreach across
                India—replacing unverified directories with time-stamped
                clinical accountability.
              </p>

              <div className="flex flex-wrap items-center gap-gutter-md">
                <ButtonLink href="/search" variant="primary" size="lg">
                  <span>Find Blood</span>
                  <span aria-hidden="true">-&gt;</span>
                </ButtonLink>
                <ButtonLink href="/register/donor" variant="secondary" size="lg">
                  Become a Donor
                </ButtonLink>
              </div>
            </div>

            {/* Platform Architecture Box */}
            <div className="lg:col-span-5 bg-surface-container-low border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
              <div className="flex items-center justify-between border-b border-outline pb-gutter-sm">
                <span className="font-label text-label-md text-on-surface uppercase">
                  Platform Architecture
                </span>
                <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
                  Three-Party Model
                </span>
              </div>

              <ul className="divide-y divide-outline">
                <li className="py-gutter-sm flex items-start gap-gutter-sm">
                  <span
                    className="w-2 h-2 rounded-sm bg-primary mt-2 shrink-0"
                    aria-hidden="true"
                  />
                  <div className="flex flex-col">
                    <span className="font-label text-label-md text-on-surface">
                      Verified Hospital Blood Banks
                    </span>
                    <span className="font-body text-body-sm text-secondary-text-on-bg">
                      Manage batch-level stock, expiry dates, and direct patient
                      request approvals.
                    </span>
                  </div>
                </li>
                <li className="py-gutter-sm flex items-start gap-gutter-sm">
                  <span
                    className="w-2 h-2 rounded-sm bg-primary mt-2 shrink-0"
                    aria-hidden="true"
                  />
                  <div className="flex flex-col">
                    <span className="font-label text-label-md text-on-surface">
                      Patients &amp; Caregivers
                    </span>
                    <span className="font-body text-body-sm text-secondary-text-on-bg">
                      Discover reported stock by blood group and PIN code, then
                      track request status.
                    </span>
                  </div>
                </li>
                <li className="py-gutter-sm flex items-start gap-gutter-sm">
                  <span
                    className="w-2 h-2 rounded-sm bg-primary mt-2 shrink-0"
                    aria-hidden="true"
                  />
                  <div className="flex flex-col">
                    <span className="font-label text-label-md text-on-surface">
                      Voluntary Blood Donors
                    </span>
                    <span className="font-body text-body-sm text-secondary-text-on-bg">
                      Set outreach availability without exposing personal
                      contact until you respond.
                    </span>
                  </div>
                </li>
              </ul>
            </div>
          </div>
        </section>

        {/* BLOOD DISCOVERY SEARCH SECTION */}
        <section
          id="blood-discovery"
          aria-labelledby="discovery-heading"
          className="max-w-7xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-xl flex flex-col gap-gutter-lg"
        >
          <div className="flex flex-wrap items-end justify-between gap-gutter-md">
            <div className="flex flex-col gap-gutter-xs max-w-2xl">
              <h2
                id="discovery-heading"
                className="font-headline text-headline-lg-mobile lg:text-headline-lg text-on-surface"
              >
                Search Hospital Blood Inventory
              </h2>
              <p className="font-body text-body-md text-secondary-text-on-bg">
                Displayed inventory is hospital-reported and time-stamped.
                Actual unit allocation and cross-matching require direct
                confirmation by blood-bank staff.
              </p>
            </div>
            <Badge variant="warning">DEMO DATA PREVIEW</Badge>
          </div>

          <div className="bg-surface border border-outline rounded p-gutter-md lg:p-gutter-lg flex flex-col gap-gutter-lg">
            <form
              onSubmit={handleSearchSubmit}
              className="grid grid-cols-1 md:grid-cols-12 gap-gutter-md items-end"
            >
              <label className="md:col-span-2 flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Blood group
                </span>
                <select
                  value={bloodGroup}
                  onChange={(e) => setBloodGroup(e.target.value)}
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-headline text-title-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  {BLOOD_GROUPS.map((group) => (
                    <option key={group} value={group}>
                      {group}
                    </option>
                  ))}
                </select>
              </label>

              <label className="md:col-span-4 flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Blood component
                </span>
                <select
                  value={component}
                  onChange={(e) => setComponent(e.target.value)}
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  {BLOOD_COMPONENTS.map((comp) => (
                    <option key={comp.value} value={comp.value}>
                      {comp.label}
                    </option>
                  ))}
                </select>
              </label>

              <label className="md:col-span-4 flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  City or PIN code
                </span>
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g. Bengaluru or 560001"
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm placeholder:text-secondary-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </label>

              <div className="md:col-span-2">
                <Button type="submit" variant="primary" size="md" fullWidth>
                  <SearchIcon className="w-4 h-4" />
                  <span>Search Stock</span>
                </Button>
              </div>
            </form>

            {/* Sample Demonstration Ledger Preview */}
            <div className="border border-outline rounded-sm overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead className="bg-surface-container-low border-b border-outline">
                  <tr>
                    <th
                      scope="col"
                      className="px-gutter-md py-gutter-sm text-secondary-text-on-bg whitespace-nowrap font-label text-label-md uppercase"
                    >
                      Hospital (DEMO DATA)
                    </th>
                    <th
                      scope="col"
                      className="px-gutter-md py-gutter-sm text-secondary-text-on-bg whitespace-nowrap font-label text-label-md uppercase"
                    >
                      Location
                    </th>
                    <th
                      scope="col"
                      className="px-gutter-md py-gutter-sm text-secondary-text-on-bg whitespace-nowrap font-label text-label-md uppercase"
                    >
                      Reported Stock
                    </th>
                    <th
                      scope="col"
                      className="px-gutter-md py-gutter-sm text-secondary-text-on-bg whitespace-nowrap font-label text-label-md uppercase"
                    >
                      Last Timestamp
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline">
                  <tr>
                    <td className="px-gutter-md py-gutter-sm font-headline text-title-md text-on-surface">
                      St. Martha&apos;s Blood Bank
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-body text-body-sm text-secondary-text">
                      Bengaluru • 560001
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-md text-primary tabular-nums">
                      {bloodGroup} {selectedComponentShort} • 4 units
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm text-secondary-text tabular-nums">
                      02 Dec, 14:15 IST
                    </td>
                  </tr>
                  <tr>
                    <td className="px-gutter-md py-gutter-sm font-headline text-title-md text-on-surface">
                      Victoria Hospital Blood Centre
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-body text-body-sm text-secondary-text">
                      Bengaluru • 560002
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-md text-on-surface tabular-nums">
                      {bloodGroup} {selectedComponentShort} • 9 units
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm text-secondary-text tabular-nums">
                      02 Dec, 13:50 IST
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </section>

        {/* HOW BLOODLINK WORKS */}
        <section
          aria-labelledby="how-heading"
          className="bg-surface border-y border-outline"
        >
          <div className="max-w-7xl mx-auto px-gutter-md lg:px-gutter-lg py-gutter-xl flex flex-col gap-gutter-lg">
            <h2
              id="how-heading"
              className="font-headline text-headline-md text-on-surface"
            >
              How BLOODLINK Works
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border border-outline rounded divide-y sm:divide-y-0 sm:divide-x divide-outline">
              {HOW_IT_WORKS_STEPS.map((item) => (
                <div
                  key={item.step}
                  className="p-gutter-lg flex flex-col gap-gutter-xs"
                >
                  <span className="font-mono text-mono-sm text-primary">
                    {item.step}
                  </span>
                  <h3 className="font-headline text-title-md text-on-surface">
                    {item.title}
                  </h3>
                  <p className="font-body text-body-sm text-secondary-text">
                    {item.description}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* FOR DONORS & FOR HOSPITALS */}
        <section className="max-w-7xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-xl grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg">
          <div
            id="for-donors"
            className="bg-surface border border-outline rounded p-gutter-lg flex flex-col justify-between gap-gutter-lg"
          >
            <div className="flex flex-col gap-gutter-sm">
              <span className="font-label text-label-sm text-primary uppercase">
                For Voluntary Donors
              </span>
              <h2 className="font-headline text-headline-md text-on-surface">
                Coordinate outreach without exposing your phone number
              </h2>
              <p className="font-body text-body-md text-secondary-text">
                Register your blood group, city, and availability preference.
                Hospitals send anonymized outreach requests—your contact details
                are shared only if you choose to express interest. Medical
                eligibility is always assessed by qualified blood-bank
                personnel.
              </p>
            </div>
            <div>
              <Link
                href="/register/donor"
                className="inline-flex items-center justify-center px-gutter-lg py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm hover:bg-surface-container-low font-label text-label-lg whitespace-nowrap"
              >
                Register as a Donor
              </Link>
            </div>
          </div>

          <div
            id="for-hospitals"
            className="bg-surface border border-outline rounded p-gutter-lg flex flex-col justify-between gap-gutter-lg"
          >
            <div className="flex flex-col gap-gutter-sm">
              <span className="font-label text-label-sm text-primary uppercase">
                For Hospitals &amp; Blood Banks
              </span>
              <h2 className="font-headline text-headline-md text-on-surface">
                Operational inventory, expiry tracking, and request control
              </h2>
              <p className="font-body text-body-md text-secondary-text">
                Manage available, reserved, and expired units across components
                in a structured ledger. Process incoming patient requests with
                privacy-masked contact controls and audit trails. Staff access
                requires institutional verification.
              </p>
            </div>
            <div>
              <Link
                href="/staff/login"
                className="inline-flex items-center justify-center px-gutter-lg py-gutter-sm bg-primary text-on-primary border border-primary rounded-sm hover:bg-primary-dark font-label text-label-lg whitespace-nowrap"
              >
                Hospital Staff Login
              </Link>
            </div>
          </div>
        </section>

        {/* TRUST & SAFETY */}
        <section
          id="trust-safety"
          aria-labelledby="trust-heading"
          className="bg-surface border-t border-outline"
        >
          <div className="max-w-7xl mx-auto px-gutter-md lg:px-gutter-lg py-gutter-xl flex flex-col gap-gutter-lg">
            <div className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-sm text-secondary-text uppercase">
                Clinical Governance
              </span>
              <h2
                id="trust-heading"
                className="font-headline text-headline-md text-on-surface"
              >
                Trust &amp; Safety Standards
              </h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-lg">
              {TRUST_STANDARDS.map((item) => (
                <div
                  key={item.title}
                  className={[
                    "flex flex-col gap-gutter-xs border-t-2 pt-gutter-md",
                    item.accent ? "border-primary" : "border-outline-strong",
                  ].join(" ")}
                >
                  <h3 className="font-headline text-title-md text-on-surface">
                    {item.title}
                  </h3>
                  <p className="font-body text-body-sm text-secondary-text">
                    {item.description}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      <PublicFooter />
    </div>
  );
}
