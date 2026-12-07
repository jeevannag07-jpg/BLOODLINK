"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { AlertBanner, AuthShell, Button } from "@/components";
import { EyeIcon, EyeOffIcon } from "@/components/ui/Icons";
import { ApiClientError } from "@/lib/api";
import { getHomeRouteForRole, useAuth } from "@/lib/auth-context";

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const [emailError, setEmailError] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    setEmailError(null);
    setPasswordError(null);

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !trimmedEmail.includes("@")) {
      setEmailError("Enter a valid email address.");
      return;
    }
    if (!password) {
      setPasswordError("Password is required.");
      return;
    }

    setSubmitting(true);
    try {
      const result = await login({ email: trimmedEmail, password });
      const target = getHomeRouteForRole(result.user.role);
      router.push(target);
    } catch (err: unknown) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Invalid email or password. Please verify your credentials and try again.";
      setFormError(message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell
      maxWidthClass="max-w-md"
      rightLink={{ label: "Hospital Staff Login", href: "/staff/login" }}
    >
      <div className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-lg">
        <div className="flex flex-col gap-gutter-xs border-b border-outline pb-gutter-md">
          <h1 className="font-headline text-headline-md text-on-surface">
            Sign in to BLOODLINK
          </h1>
          <p className="font-body text-body-sm text-secondary-text">
            Access your patient request tracker or voluntary donor portal.
          </p>
        </div>

        {formError ? (
          <AlertBanner variant="error">{formError}</AlertBanner>
        ) : null}

        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Email address
            </span>
            <input
              id="login-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              placeholder="you@example.in"
              aria-invalid={emailError ? true : undefined}
              className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
            {emailError ? (
              <span role="alert" className="font-body text-body-sm text-error">
                {emailError}
              </span>
            ) : null}
          </label>

          <div className="flex flex-col gap-gutter-xs">
            <div className="flex items-center justify-between">
              <label
                htmlFor="login-password"
                className="font-label text-label-md text-on-surface"
              >
                Password
              </label>
              <Link
                href="/forgot-password"
                className="font-label text-label-sm text-primary hover:text-primary-dark"
              >
                Forgot password?
              </Link>
            </div>

            <div className="relative flex items-center">
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                aria-invalid={passwordError ? true : undefined}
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
            {passwordError ? (
              <span role="alert" className="font-body text-body-sm text-error">
                {passwordError}
              </span>
            ) : null}
          </div>

          <div className="pt-gutter-xs">
            <Button
              type="submit"
              variant="primary"
              size="md"
              fullWidth
              disabled={submitting}
            >
              {submitting ? "Signing In..." : "Sign In"}
            </Button>
          </div>
        </form>

        <div className="border-t border-outline pt-gutter-md flex flex-col gap-gutter-xs text-center">
          <p className="font-body text-body-sm text-secondary-text">
            New to BLOODLINK?{" "}
            <Link
              href="/register/patient"
              className="font-label text-label-md text-primary hover:text-primary-dark"
            >
              Register as Patient
            </Link>{" "}
            or{" "}
            <Link
              href="/register/donor"
              className="font-label text-label-md text-primary hover:text-primary-dark"
            >
              Register as Donor
            </Link>
          </p>
          <p className="font-body text-body-sm text-secondary-text">
            Hospital staff accounts cannot be self-registered and require
            facility verification.
          </p>
        </div>
      </div>
    </AuthShell>
  );
}
