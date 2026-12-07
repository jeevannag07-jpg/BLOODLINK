"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { AlertBanner, AuthShell, Badge, Button } from "@/components";
import { EyeIcon, EyeOffIcon } from "@/components/ui/Icons";
import { ApiClientError, getMyHospital, type HospitalResponse } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function HospitalStaffLoginPage() {
  const router = useRouter();
  const { login, logout } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [hospitalStatus, setHospitalStatus] = useState<HospitalResponse | null>(
    null
  );

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    if (!email.trim().includes("@")) {
      setFormError("Enter a valid official hospital email address.");
      return;
    }
    if (!password) {
      setFormError("Password is required.");
      return;
    }

    setSubmitting(true);
    try {
      const tokenRes = await login({
        email: email.trim().toLowerCase(),
        password,
      });

      if (tokenRes.user.role !== "HOSPITAL_STAFF") {
        logout();
        setFormError(
          `This portal is restricted to hospital staff accounts. Your account role is ${tokenRes.user.role}.`
        );
        return;
      }

      const hospital = await getMyHospital(tokenRes.access_token);
      if (hospital.is_verified && hospital.verification_status === "VERIFIED") {
        router.push("/staff/dashboard");
        return;
      }

      setHospitalStatus(hospital);
    } catch (err: unknown) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Unable to verify hospital staff credentials.";
      setFormError(message);
    } finally {
      setSubmitting(false);
    }
  }

  function handleResetToLogin() {
    logout();
    setHospitalStatus(null);
    setFormError(null);
  }

  return (
    <AuthShell
      maxWidthClass="max-w-md"
      rightLink={{ label: "Patient / Donor Login", href: "/login" }}
    >
      {hospitalStatus && hospitalStatus.verification_status === "PENDING" ? (
        <div className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
          <div className="flex items-center justify-between border-b border-outline pb-gutter-md">
            <h1 className="font-headline text-headline-sm text-on-surface">
              Account Verification Pending
            </h1>
            <Badge variant="warning" dot>
              Pending
            </Badge>
          </div>

          <p className="font-body text-body-md text-on-surface">
            Your credentials for <strong>{hospitalStatus.name}</strong> (
            <span className="font-mono text-mono-sm">
              {hospitalStatus.registration_number}
            </span>
            ) were authenticated, but facility verification is currently pending
            administrative review.
          </p>

          <p className="font-body text-body-sm text-secondary-text">
            Inventory editing and patient request approvals remain locked until
            facility verification is completed.
          </p>

          <Button
            variant="secondary"
            size="md"
            fullWidth
            onClick={handleResetToLogin}
          >
            Return to Staff Login
          </Button>
        </div>
      ) : hospitalStatus && hospitalStatus.verification_status === "REJECTED" ? (
        <div className="bg-surface border border-error rounded p-gutter-lg flex flex-col gap-gutter-md">
          <div className="flex items-center justify-between border-b border-outline pb-gutter-md">
            <h1 className="font-headline text-headline-sm text-error">
              Verification Rejected
            </h1>
            <Badge variant="error" dot>
              Rejected
            </Badge>
          </div>

          <p className="font-body text-body-md text-on-surface">
            Facility verification for <strong>{hospitalStatus.name}</strong> (
            <span className="font-mono text-mono-sm">
              {hospitalStatus.registration_number}
            </span>
            ) was declined.
          </p>

          {hospitalStatus.rejection_reason ? (
            <AlertBanner variant="error" title="Reason:">
              {hospitalStatus.rejection_reason}
            </AlertBanner>
          ) : null}

          <p className="font-body text-body-sm text-secondary-text">
            Contact your hospital blood-bank administrator or BLOODLINK
            institutional onboarding to re-verify your facility.
          </p>

          <Button
            variant="secondary"
            size="md"
            fullWidth
            onClick={handleResetToLogin}
          >
            Return to Staff Login
          </Button>
        </div>
      ) : (
        <div className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-lg">
          <div className="flex flex-col gap-gutter-xs border-b border-outline pb-gutter-md">
            <span className="font-label text-label-sm text-primary uppercase">
              Authorized Blood-Bank Access
            </span>
            <h1 className="font-headline text-headline-md text-on-surface">
              Hospital Staff Sign In
            </h1>
            <p className="font-body text-body-sm text-secondary-text">
              Restricted to licensed hospital blood-bank staff. Public
              registration is disabled.
            </p>
          </div>

          <AlertBanner variant="info">
            Authentication verifies your identity, but privileged inventory
            access requires prior hospital and administrative verification.
          </AlertBanner>

          {formError ? (
            <AlertBanner variant="error">{formError}</AlertBanner>
          ) : null}

          <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-gutter-md">
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Official hospital email
              </span>
              <input
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="staff@hospital.org.in"
                className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </label>

            <div className="flex flex-col gap-gutter-xs">
              <label
                htmlFor="staff-password"
                className="font-label text-label-md text-on-surface"
              >
                Password
              </label>
              <div className="relative flex items-center">
                <input
                  id="staff-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pr-10 pl-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-2.5 text-secondary-text hover:text-on-surface cursor-pointer"
                >
                  {showPassword ? (
                    <EyeOffIcon className="w-4 h-4" />
                  ) : (
                    <EyeIcon className="w-4 h-4" />
                  )}
                </button>
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="md"
              fullWidth
              disabled={submitting}
            >
              {submitting ? "Verifying..." : "Verify & Sign In"}
            </Button>
          </form>
        </div>
      )}
    </AuthShell>
  );
}
