import type { Metadata } from "next";
import { Suspense } from "react";
import { LoadingState, PublicFooter, PublicHeader } from "@/components";
import { BloodRadarClient } from "./BloodRadarClient";

export const metadata: Metadata = {
  title: "Intelligent Blood Radar — BLOODLINK",
  description:
    "Explore verified blood bank availability on an interactive 2D geographic radar with confidence ratings and straight-line distance.",
};

function RadarFallback() {
  return (
    <div className="max-w-7xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg">
      <LoadingState message="Loading Blood Radar..." rows={4} />
    </div>
  );
}

export default function RadarPage() {
  return (
    <div className="min-h-screen flex flex-col bg-background text-on-background">
      <PublicHeader
        navItems={[
          { label: "Find Blood", href: "/search" },
          { label: "Blood Radar", href: "/radar", active: true },
          { label: "Become a Donor", href: "/register/donor" },
          { label: "For Hospitals", href: "/staff/login" },
          { label: "About", href: "/#trust-safety" },
        ]}
        loginHref="/login"
        loginLabel="Patient Login"
      />

      <main id="main-content" className="flex-1 flex flex-col">
        <Suspense fallback={<RadarFallback />}>
          <BloodRadarClient />
        </Suspense>
      </main>

      <PublicFooter />
    </div>
  );
}
