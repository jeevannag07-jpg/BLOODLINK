"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import {
  AlertBanner,
  Badge,
  Button,
  ProtectedRoute,
  TaskFlowHeader,
} from "@/components";
import { getHomeRouteForRole, useAuth } from "@/lib/auth-context";

function AccountSecurityContent() {
  const router = useRouter();
  const { user, logout } = useAuth();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [pwNotice, setPwNotice] = useState(false);

  function handleSignOut() {
    logout();
    router.push("/login");
  }

  function handlePasswordSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPwNotice(true);
  }

  const portalHref = user ? getHomeRouteForRole(user.role) : "/search";

  return (
    <div className="min-h-screen flex flex-col bg-background text-on-background">
      <TaskFlowHeader
        backHref={portalHref}
        backLabel="Portal"
        maxWidthClass="max-w-4xl"
        rightSlot={
          <Button variant="danger" size="sm" onClick={handleSignOut}>
            Sign Out
          </Button>
        }
      />

      <main className="flex-1 max-w-4xl w-full mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg flex flex-col gap-gutter-lg">
        <div className="flex flex-col gap-gutter-xs border-b border-outline pb-gutter-md">
          <h1 className="font-headline text-headline-lg-mobile lg:text-headline-lg text-on-surface">
            Account Security
          </h1>
          <p className="font-body text-body-md text-secondary-text-on-bg">
            Review your authenticated account status, password settings, and
            current session.
          </p>
        </div>

        {/* Authenticated Profile Summary */}
        {user ? (
          <section className="bg-surface border border-outline rounded p-gutter-lg grid grid-cols-1 sm:grid-cols-3 gap-gutter-md">
            <div className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-sm text-secondary-text uppercase">
                Account Holder
              </span>
              <span className="font-headline text-title-md text-on-surface">
                {user.full_name}
              </span>
              <span className="font-body text-body-sm text-secondary-text">
                {user.email}
              </span>
            </div>
            <div className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-sm text-secondary-text uppercase">
                Role
              </span>
              <span className="font-mono text-mono-md text-on-surface">
                {user.role}
              </span>
            </div>
            <div className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-sm text-secondary-text uppercase">
                Status
              </span>
              <div className="flex items-center gap-gutter-xs">
                <Badge variant={user.is_active ? "success" : "error"} dot>
                  {user.is_active ? "Active" : "Inactive"}
                </Badge>
              </div>
            </div>
          </section>
        ) : null}

        {/* Password Update */}
        <section className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
          <h2 className="font-headline text-headline-sm text-on-surface">
            Update Password
          </h2>

          <AlertBanner variant="warning" title="Not Yet Available:">
            Self-service password updates are not yet supported by the backend
            API. Your password has not been changed.
          </AlertBanner>

          <form
            onSubmit={handlePasswordSubmit}
            className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-md items-end"
          >
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Current password
              </span>
              <input
                type="password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                required
                className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
              />
            </label>
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                New password
              </span>
              <input
                type="password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
                minLength={8}
                className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface border border-outline-strong rounded-sm font-body text-body-md"
              />
            </label>
            <Button type="submit" variant="primary" size="md">
              Update Password
            </Button>
          </form>

          {pwNotice ? (
            <AlertBanner variant="error">
              Password update failed: no backend password-change endpoint is
              available yet.
            </AlertBanner>
          ) : null}
        </section>

        {/* Active Sessions */}
        <section className="bg-surface border border-outline rounded overflow-hidden">
          <div className="px-gutter-lg py-gutter-md border-b border-outline flex flex-wrap items-center justify-between gap-gutter-md">
            <div>
              <h2 className="font-headline text-headline-sm text-on-surface">
                Active Session
              </h2>
              <p className="font-body text-body-sm text-secondary-text">
                Multi-device session listing and remote revocation are not yet
                available on the backend.
              </p>
            </div>
            <Button variant="danger" size="sm" onClick={handleSignOut}>
              Sign Out Current Browser
            </Button>
          </div>

          <ul className="divide-y divide-outline">
            <li className="px-gutter-lg py-gutter-md flex flex-wrap items-center justify-between gap-gutter-md">
              <div className="flex flex-col gap-gutter-xs">
                <div className="flex items-center gap-gutter-sm">
                  <span className="font-label text-label-lg text-on-surface">
                    Current Browser Session
                  </span>
                  <Badge variant="success" dot>
                    Authenticated
                  </Badge>
                </div>
                <span className="font-mono text-mono-sm text-secondary-text">
                  JWT Bearer session active in this browser
                </span>
              </div>
            </li>
          </ul>
        </section>
      </main>
    </div>
  );
}

export default function AccountSecurityPage() {
  return (
    <ProtectedRoute loginHref="/login">
      <AccountSecurityContent />
    </ProtectedRoute>
  );
}
