"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { ErrorState, LoadingState } from "@/components";
import { getHomeRouteForRole, useAuth } from "@/lib/auth-context";

interface ProtectedRouteProps {
  allowedRoles?: string[];
  loginHref?: string;
  children: ReactNode;
}

export function ProtectedRoute({
  allowedRoles,
  loginHref = "/login",
  children,
}: ProtectedRouteProps) {
  const router = useRouter();
  const { user, loading } = useAuth();

  useEffect(() => {
    if (!loading && !user) {
      router.replace(loginHref);
    }
  }, [loading, user, loginHref, router]);

  if (loading || !user) {
    return (
      <div className="max-w-4xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-xl">
        <LoadingState message="Verifying authenticated session..." rows={2} />
      </div>
    );
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="max-w-4xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-xl flex flex-col gap-gutter-md">
        <ErrorState
          title="Access restricted"
          message={`Your account role (${user.role}) does not have permission to access this view.`}
        />
        <div>
          <Link
            href={getHomeRouteForRole(user.role)}
            className="font-label text-label-md text-primary hover:text-primary-dark"
          >
            Return to your portal
          </Link>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
