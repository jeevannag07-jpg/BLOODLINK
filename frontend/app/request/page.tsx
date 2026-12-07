import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { LoadingState, ProtectedRoute, TaskFlowHeader } from "@/components";
import { BloodRequestFormClient } from "./BloodRequestFormClient";

export const metadata: Metadata = {
  title: "Submit Blood Request — BLOODLINK",
  description:
    "Submit a structured patient blood request to a verified hospital blood bank.",
};

function FormFallback() {
  return (
    <div className="max-w-5xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg">
      <LoadingState message="Loading blood request form..." rows={4} />
    </div>
  );
}

export default function RequestPage() {
  return (
    <ProtectedRoute allowedRoles={["PATIENT"]} loginHref="/login">
      <div className="min-h-screen flex flex-col bg-background text-on-background">
        <TaskFlowHeader
          backHref="/search"
          backLabel="Find Blood"
          rightSlot={
            <Link
              href="/requests"
              className="font-label text-label-md text-secondary-text hover:text-on-surface whitespace-nowrap"
            >
              My Requests
            </Link>
          }
        />

        <main id="main-content" className="flex-1">
          <Suspense fallback={<FormFallback />}>
            <BloodRequestFormClient />
          </Suspense>
        </main>
      </div>
    </ProtectedRoute>
  );
}
