"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { PublicFooter, PublicHeader } from "@/components";
import { SearchIcon } from "@/components/ui/Icons";

const BLOOD_GROUPS = ["O-", "O+", "A+", "A-", "B+", "B-", "AB+", "AB-"] as const;

const BLOOD_COMPONENTS = [
  { value: "PRBC", label: "Packed Red Blood Cells (PRBC)", short: "PRBC" },
  { value: "PLATELETS", label: "Single Donor Platelets (SDP)", short: "Platelets" },
  { value: "FFP", label: "Fresh Frozen Plasma (FFP)", short: "FFP" },
  { value: "WHOLE_BLOOD", label: "Whole Blood", short: "Whole Blood" },
] as const;

const CAPABILITIES = [
  {
    title: "FIND DONORS & HOSPITALS",
    href: "/search",
    icon: "search",
  },
  {
    title: "TRACK AVAILABILITY",
    href: "/search",
    icon: "pulse",
  },
  {
    title: "INTELLIGENT BLOOD RADAR",
    href: "/radar",
    icon: "radar",
  },
  {
    title: "TRACEABLE & TRANSPARENT",
    href: "/#trust-safety",
    icon: "shield",
  },
  {
    title: "A STRONGER COMMUNITY",
    href: "/register/donor",
    icon: "heart",
  },
] as const;

const HOW_IT_WORKS_STEPS = [
  {
    step: "STEP 01",
    title: "Search verified availability",
    description:
      "Filter licensed hospital blood banks by blood group, component, and PIN code.",
  },
  {
    step: "STEP 02",
    title: "Submit a blood request",
    description:
      "Send a structured request with patient contact and required-by urgency.",
  },
  {
    step: "STEP 03",
    title: "Hospital reviews & confirms",
    description:
      "Authorized blood-bank staff verify physical stock and cross-matching directly.",
  },
  {
    step: "STEP 04",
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

function CapabilityIcon({ name }: { name: (typeof CAPABILITIES)[number]["icon"] }) {
  const cls = "w-4 h-4 text-[#C8102E] shrink-0";
  if (name === "search") {
    return (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" className={cls} aria-hidden="true">
        <circle cx="11" cy="11" r="7" />
        <path d="M20 20l-3.5-3.5" strokeLinecap="round" />
      </svg>
    );
  }
  if (name === "pulse") {
    return (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" className={cls} aria-hidden="true">
        <path d="M3 12h4l2.5-6 4 12 2.5-6H21" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  if (name === "radar") {
    return (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" className={cls} aria-hidden="true">
        <circle cx="12" cy="12" r="9" />
        <circle cx="12" cy="12" r="4.5" />
        <circle cx="12" cy="12" r="1" fill="currentColor" />
      </svg>
    );
  }
  if (name === "shield") {
    return (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" className={cls} aria-hidden="true">
        <path d="M12 3l7 3v6c0 4.5-3 7.8-7 9-4-1.2-7-4.5-7-9V6l7-3z" strokeLinejoin="round" />
        <path d="M9.5 12.2l1.8 1.8 3.5-3.8" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" className={cls} aria-hidden="true">
      <path d="M12 20s-7-4.6-7-9.8A4.2 4.2 0 0 1 12 7a4.2 4.2 0 0 1 7 3.2C19 15.4 12 20 12 20z" strokeLinejoin="round" />
    </svg>
  );
}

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
    <div className="min-h-screen flex flex-col bg-[#080808] text-white">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-sm focus:bg-[#111111] focus:px-4 focus:py-2 focus:text-label-md focus:text-white focus:border focus:border-[#C8102E]"
      >
        Skip to main content
      </a>

      <PublicHeader
        theme="dark"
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
        {/* CINEMATIC HERO SECTION */}
        <section className="relative overflow-hidden bg-[#080808] border-b border-[#C8102E]/25">
          {/* Subtle Crimson Ambient Lighting */}
          <div
            className="pointer-events-none absolute -top-24 right-0 w-[520px] h-[520px] rounded-full opacity-25 blur-3xl"
            style={{
              background:
                "radial-gradient(circle, rgba(200,16,46,0.45) 0%, rgba(8,8,8,0) 70%)",
            }}
            aria-hidden="true"
          />

          <div className="relative max-w-7xl mx-auto px-gutter-md lg:px-gutter-lg pt-12 pb-8 lg:pt-20 lg:pb-12 grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-8 items-center">
            {/* LEFT SIDE */}
            <div className="lg:col-span-6 flex flex-col gap-6 z-10">
              <div className="flex flex-col gap-1.5">
                <div className="flex items-center gap-2.5">
                  <span className="font-headline text-title-md tracking-[0.18em] uppercase">
                    <span className="text-white">BLOOD</span>
                    <span className="text-[#C8102E]">LINK</span>
                  </span>
                </div>
                <p className="font-label text-label-sm tracking-[0.24em] text-neutral-400 uppercase">
                  CONNECT • DONATE • SAVE LIVES
                </p>
              </div>

              <h1 className="font-headline text-4xl sm:text-5xl lg:text-6xl font-semibold tracking-tight leading-[1.06] text-white text-balance">
                Because every
                <br />
                drop <span className="text-[#C8102E]">COUNTS.</span>
              </h1>

              <p className="font-body text-base sm:text-lg text-neutral-300 max-w-xl leading-relaxed text-pretty">
                A smarter blood donation and management platform for a healthier
                tomorrow.
              </p>

              <div className="flex flex-wrap items-center gap-4 pt-2">
                <Link
                  href="/search"
                  className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-sm bg-[#C8102E] hover:bg-[#a60d25] text-white font-label text-label-lg tracking-wide transition-colors border border-[#C8102E]"
                >
                  <span>Find Blood</span>
                  <span aria-hidden="true">-&gt;</span>
                </Link>
                <Link
                  href="/register/donor"
                  className="inline-flex items-center justify-center px-6 py-3 rounded-sm bg-[#111111] hover:bg-[#1a1a1a] text-white font-label text-label-lg tracking-wide border border-[#C8102E]/45 hover:border-[#C8102E] transition-colors"
                >
                  Become a Donor
                </Link>
              </div>
            </div>

            {/* RIGHT SIDE — CINEMATIC HERO VISUAL */}
            <div className="lg:col-span-6 relative">
              <div className="relative mx-auto max-w-xl aspect-[4/3] sm:aspect-[16/11] rounded-sm overflow-hidden border border-[#C8102E]/25 bg-[#080808]">
                <Image
                  src="/hero-bloodlink.jpg"
                  alt="Extended human hand with a luminous crimson blood drop above the palm and a softly lit transfusion bag in the background"
                  fill
                  priority
                  sizes="(max-width: 1024px) 100vw, 50vw"
                  className="object-cover object-center"
                />
                {/* Edge Vignette Blending into #080808 */}
                <div
                  className="pointer-events-none absolute inset-0"
                  style={{
                    background:
                      "linear-gradient(90deg, #080808 0%, rgba(8,8,8,0.18) 22%, rgba(8,8,8,0) 55%, rgba(8,8,8,0.45) 100%), linear-gradient(180deg, rgba(8,8,8,0.2) 0%, rgba(8,8,8,0) 30%, rgba(8,8,8,0.75) 100%)",
                  }}
                  aria-hidden="true"
                />
              </div>
            </div>
          </div>

          {/* HEARTBEAT / EKG DIVIDER */}
          <div className="relative max-w-7xl mx-auto px-gutter-md lg:px-gutter-lg pb-8 pt-2 flex items-center gap-4">
            <div className="flex-1 h-px bg-[#C8102E]/30" aria-hidden="true" />
            <div className="flex items-center gap-3 shrink-0">
              <svg
                viewBox="0 0 120 24"
                fill="none"
                className="w-20 sm:w-28 h-5 text-[#C8102E]"
                aria-hidden="true"
              >
                <path
                  d="M0 13h32l6-9 7 18 6-12 4 3h65"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <span className="font-label text-[11px] sm:text-label-sm tracking-[0.22em] text-neutral-300 uppercase">
                TOGETHER, WE CAN SAVE MORE LIVES
              </span>
            </div>
            <div className="flex-1 h-px bg-[#C8102E]/30" aria-hidden="true" />
          </div>
        </section>

        {/* CAPABILITIES STRIP */}
        <section
          aria-label="Core platform capabilities"
          className="bg-[#111111] border-b border-neutral-800"
        >
          <div className="max-w-7xl mx-auto px-gutter-md lg:px-gutter-lg">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 divide-y sm:divide-y-0 sm:divide-x divide-neutral-800">
              {CAPABILITIES.map((cap) => (
                <Link
                  key={cap.title}
                  href={cap.href}
                  className="py-4 px-3 lg:px-4 flex items-center gap-2.5 text-neutral-300 hover:text-white hover:bg-[#161616] transition-colors"
                >
                  <CapabilityIcon name={cap.icon} />
                  <span className="font-label text-[11px] tracking-[0.14em] uppercase leading-snug">
                    {cap.title}
                  </span>
                </Link>
              ))}
            </div>
          </div>
        </section>

        {/* DARK BLOOD INVENTORY SEARCH SECTION */}
        <section
          id="blood-discovery"
          aria-labelledby="discovery-heading"
          className="max-w-7xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-12 lg:py-16 flex flex-col gap-gutter-lg"
        >
          <div className="flex flex-wrap items-end justify-between gap-gutter-md">
            <div className="flex flex-col gap-gutter-xs max-w-2xl">
              <span className="font-label text-label-sm tracking-[0.18em] text-[#C8102E] uppercase">
                Verified Network Lookup
              </span>
              <h2
                id="discovery-heading"
                className="font-headline text-headline-lg-mobile lg:text-headline-lg text-white"
              >
                Search Hospital Blood Inventory
              </h2>
              <p className="font-body text-body-md text-neutral-400">
                Displayed inventory is hospital-reported and time-stamped.
                Actual unit allocation and cross-matching require direct
                confirmation by blood-bank staff.
              </p>
            </div>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-sm bg-[#111111] border border-[#C8102E]/40 font-label text-label-sm text-amber-300 uppercase tracking-wider">
              DEMO DATA PREVIEW
            </span>
          </div>

          <div className="bg-[#111111] border border-[#C8102E]/25 rounded-sm p-gutter-md lg:p-gutter-lg flex flex-col gap-gutter-lg">
            <form
              onSubmit={handleSearchSubmit}
              className="grid grid-cols-1 md:grid-cols-12 gap-gutter-md items-end"
            >
              <label className="md:col-span-2 flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-neutral-200">
                  Blood group
                </span>
                <select
                  value={bloodGroup}
                  onChange={(e) => setBloodGroup(e.target.value)}
                  className="w-full px-gutter-md py-gutter-sm bg-[#080808] text-white font-headline text-title-md border border-neutral-700 rounded-sm focus:border-[#C8102E] focus:outline-none focus:ring-1 focus:ring-[#C8102E]"
                >
                  {BLOOD_GROUPS.map((group) => (
                    <option key={group} value={group}>
                      {group}
                    </option>
                  ))}
                </select>
              </label>

              <label className="md:col-span-4 flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-neutral-200">
                  Blood component
                </span>
                <select
                  value={component}
                  onChange={(e) => setComponent(e.target.value)}
                  className="w-full px-gutter-md py-gutter-sm bg-[#080808] text-white font-body text-body-md border border-neutral-700 rounded-sm focus:border-[#C8102E] focus:outline-none focus:ring-1 focus:ring-[#C8102E]"
                >
                  {BLOOD_COMPONENTS.map((comp) => (
                    <option key={comp.value} value={comp.value}>
                      {comp.label}
                    </option>
                  ))}
                </select>
              </label>

              <label className="md:col-span-4 flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-neutral-200">
                  City or PIN code
                </span>
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g. Bengaluru or 560001"
                  className="w-full px-gutter-md py-gutter-sm bg-[#080808] text-white font-body text-body-md border border-neutral-700 rounded-sm placeholder:text-neutral-500 focus:border-[#C8102E] focus:outline-none focus:ring-1 focus:ring-[#C8102E]"
                />
              </label>

              <div className="md:col-span-2">
                <button
                  type="submit"
                  className="w-full inline-flex items-center justify-center gap-2 px-gutter-md py-gutter-sm bg-[#C8102E] hover:bg-[#a60d25] text-white font-label text-label-lg rounded-sm border border-[#C8102E] transition-colors cursor-pointer"
                >
                  <SearchIcon className="w-4 h-4" />
                  <span>Search Stock</span>
                </button>
              </div>
            </form>

            {/* Sample Demonstration Ledger Preview */}
            <div className="border border-neutral-800 rounded-sm overflow-x-auto bg-[#080808]">
              <table className="w-full text-left border-collapse">
                <thead className="bg-[#111111] border-b border-neutral-800">
                  <tr>
                    <th
                      scope="col"
                      className="px-gutter-md py-gutter-sm text-neutral-400 whitespace-nowrap font-label text-label-md uppercase"
                    >
                      Hospital (DEMO DATA)
                    </th>
                    <th
                      scope="col"
                      className="px-gutter-md py-gutter-sm text-neutral-400 whitespace-nowrap font-label text-label-md uppercase"
                    >
                      Location
                    </th>
                    <th
                      scope="col"
                      className="px-gutter-md py-gutter-sm text-neutral-400 whitespace-nowrap font-label text-label-md uppercase"
                    >
                      Reported Stock
                    </th>
                    <th
                      scope="col"
                      className="px-gutter-md py-gutter-sm text-neutral-400 whitespace-nowrap font-label text-label-md uppercase"
                    >
                      Last Timestamp
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-800">
                  <tr>
                    <td className="px-gutter-md py-gutter-sm font-headline text-title-md text-white">
                      St. Martha&apos;s Blood Bank
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-body text-body-sm text-neutral-400">
                      Bengaluru • 560001
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-md text-[#C8102E] tabular-nums">
                      {bloodGroup} {selectedComponentShort} • 4 units
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm text-neutral-400 tabular-nums">
                      02 Dec, 14:15 IST
                    </td>
                  </tr>
                  <tr>
                    <td className="px-gutter-md py-gutter-sm font-headline text-title-md text-white">
                      Victoria Hospital Blood Centre
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-body text-body-sm text-neutral-400">
                      Bengaluru • 560002
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-md text-neutral-200 tabular-nums">
                      {bloodGroup} {selectedComponentShort} • 9 units
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm text-neutral-400 tabular-nums">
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
          className="bg-[#111111] border-y border-neutral-800"
        >
          <div className="max-w-7xl mx-auto px-gutter-md lg:px-gutter-lg py-gutter-xl flex flex-col gap-gutter-lg">
            <h2
              id="how-heading"
              className="font-headline text-headline-md text-white"
            >
              How BLOODLINK Works
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border border-neutral-800 rounded-sm divide-y sm:divide-y-0 sm:divide-x divide-neutral-800 bg-[#080808]">
              {HOW_IT_WORKS_STEPS.map((item) => (
                <div
                  key={item.step}
                  className="p-gutter-lg flex flex-col gap-gutter-xs"
                >
                  <span className="font-mono text-mono-sm text-[#C8102E]">
                    {item.step}
                  </span>
                  <h3 className="font-headline text-title-md text-white">
                    {item.title}
                  </h3>
                  <p className="font-body text-body-sm text-neutral-400">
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
            className="bg-[#111111] border border-neutral-800 rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-lg"
          >
            <div className="flex flex-col gap-gutter-sm">
              <span className="font-label text-label-sm text-[#C8102E] uppercase tracking-wider">
                For Voluntary Donors
              </span>
              <h2 className="font-headline text-headline-md text-white">
                Coordinate outreach without exposing your phone number
              </h2>
              <p className="font-body text-body-md text-neutral-400">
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
                className="inline-flex items-center justify-center px-gutter-lg py-gutter-sm bg-[#080808] text-white border border-neutral-700 rounded-sm hover:border-[#C8102E] font-label text-label-lg whitespace-nowrap transition-colors"
              >
                Register as a Donor
              </Link>
            </div>
          </div>

          <div
            id="for-hospitals"
            className="bg-[#111111] border border-[#C8102E]/30 rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-lg"
          >
            <div className="flex flex-col gap-gutter-sm">
              <span className="font-label text-label-sm text-[#C8102E] uppercase tracking-wider">
                For Hospitals &amp; Blood Banks
              </span>
              <h2 className="font-headline text-headline-md text-white">
                Operational inventory, expiry tracking, and request control
              </h2>
              <p className="font-body text-body-md text-neutral-400">
                Manage available, reserved, and expired units across components
                in a structured ledger. Process incoming patient requests with
                privacy-masked contact controls and audit trails. Staff access
                requires institutional verification.
              </p>
            </div>
            <div>
              <Link
                href="/staff/login"
                className="inline-flex items-center justify-center px-gutter-lg py-gutter-sm bg-[#C8102E] text-white border border-[#C8102E] rounded-sm hover:bg-[#a60d25] font-label text-label-lg whitespace-nowrap transition-colors"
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
          className="bg-[#111111] border-t border-neutral-800"
        >
          <div className="max-w-7xl mx-auto px-gutter-md lg:px-gutter-lg py-gutter-xl flex flex-col gap-gutter-lg">
            <div className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-sm text-neutral-400 uppercase tracking-wider">
                Clinical Governance
              </span>
              <h2
                id="trust-heading"
                className="font-headline text-headline-md text-white"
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
                    item.accent ? "border-[#C8102E]" : "border-neutral-700",
                  ].join(" ")}
                >
                  <h3 className="font-headline text-title-md text-white">
                    {item.title}
                  </h3>
                  <p className="font-body text-body-sm text-neutral-400">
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
