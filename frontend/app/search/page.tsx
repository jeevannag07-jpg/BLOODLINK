import type { Metadata } from "next";
import { Suspense } from "react";
import { LoadingState, PublicFooter, PublicHeader } from "@/components";
import { BloodSearchClient } from "./BloodSearchClient";

export const metadata: Metadata = {
  title: "Blood Discovery & Search — BLOODLINK",
  description:
    "Search verified hospital blood availability by blood group, component, city, or PIN code.",
};

function SearchFallback() {
  return (
    <div className="max-w-7xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg">
      <LoadingState message="Loading blood discovery search..." rows={3} />
    </div>
  );
}

export default function SearchPage() {
  return (
    <div className="min-h-screen flex flex-col bg-background text-on-background">
      <PublicHeader
        navItems={[
          { label: "Find Blood", href: "/search", active: true },
          { label: "Blood Radar", href: "/radar" },
          { label: "Become a Donor", href: "/register/donor" },
          { label: "For Hospitals", href: "/staff/login" },
          { label: "About", href: "/#trust-safety" },
        ]}
        loginHref="/login"
        loginLabel="Patient Login"
      />

      <main id="main-content" className="flex-1 flex flex-col">
        <Suspense fallback={<SearchFallback />}>
          <BloodSearchClient />
        </Suspense>
      </main>

      <PublicFooter />
    </div>
  );
}
