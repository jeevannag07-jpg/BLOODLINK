"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AlertBanner, AuthShell, Button, ButtonLink } from "@/components";
import { ApiClientError, registerUser } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function PatientRegisterPage() {
  const { login } = useAuth();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [consent, setConsent] = useState(false);

  const [formError, setFormError] = useState<string | null>(null);
  const [pwError, setPwError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [createdEmail, setCreatedEmail] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    setPwError(null);

    if (fullName.trim().length < 2) {
      setFormError("Full name must be at least 2 characters.");
      return;
    }
    if (!email.trim().includes("@")) {
      setFormError("Enter a valid email address.");
      return;
    }
    const cleanPhone = phone.trim();
    if (cleanPhone.length < 10) {
      setFormError("Enter a valid phone number (at least 10 digits).");
      return;
    }
    if (password.length < 8 || password !== confirmPassword) {
      setPwError("Passwords must match and be at least 8 characters.");
      return;
    }
    if (!consent) {
      setFormError("Please accept the Terms of Use and Privacy Policy to continue.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await registerUser({
        full_name: fullName.trim(),
        email: email.trim().toLowerCase(),
        phone: cleanPhone,
        password,
        role: "PATIENT",
      });
      await login({ email: created.email, password });
      setCreatedEmail(created.email);
    } catch (err: unknown) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Unable to create patient account. Please try again.";
      setFormError(message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell maxWidthClass="max-w-lg">
      <div className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-lg">
        <div className="flex flex-col gap-gutter-xs border-b border-outline pb-gutter-md">
          <h1 className="font-headline text-headline-md text-on-surface">
            Create Patient Account
          </h1>
          <p className="font-body text-body-sm text-secondary-text">
            Search verified hospital blood stock and track blood requests in
            real time.
          </p>
        </div>

        {createdEmail ? (
          <div className="flex flex-col gap-gutter-md">
            <AlertBanner variant="success" title="Account created:">
              Patient account ({createdEmail}) is active and signed in. You may
              now search hospital stock and submit blood requests.
            </AlertBanner>
            <div className="flex flex-wrap gap-gutter-sm">
              <ButtonLink href="/search" variant="primary" size="md">
                Search Hospital Stock
              </ButtonLink>
              <ButtonLink href="/account/security" variant="secondary" size="md">
                Account Security
              </ButtonLink>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-gutter-md">
            {formError ? (
              <AlertBanner variant="error">{formError}</AlertBanner>
            ) : null}

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-on-surface">
                Full name <span className="text-primary">*</span>
              </span>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g. Ananya Deshmukh"
                className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </label>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Email address <span className="text-primary">*</span>
                </span>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="ananya@example.in"
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </label>

              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Phone number (+91) <span className="text-primary">*</span>
                </span>
                <input
                  type="tel"
                  inputMode="numeric"
                  required
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="9900239104"
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-mono text-mono-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </label>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Password <span className="text-primary">*</span>
                </span>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Min. 8 characters"
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </label>

              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Confirm password <span className="text-primary">*</span>
                </span>
                <input
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Re-enter password"
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </label>
            </div>

            {pwError ? (
              <span role="alert" className="font-body text-body-sm text-error">
                {pwError}
              </span>
            ) : null}

            <label className="flex items-start gap-gutter-sm pt-gutter-xs cursor-pointer">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                required
                className="mt-1 rounded-sm text-primary focus:ring-primary"
              />
              <span className="font-body text-body-sm text-secondary-text">
                I agree to the BLOODLINK Terms of Use and Privacy Policy. My
                contact details are shared only with the hospital blood bank I
                submit a request to.
              </span>
            </label>

            <Button
              type="submit"
              variant="primary"
              size="md"
              fullWidth
              disabled={submitting}
            >
              {submitting ? "Creating Account..." : "Create Patient Account"}
            </Button>
          </form>
        )}

        <div className="border-t border-outline pt-gutter-md text-center">
          <p className="font-body text-body-sm text-secondary-text">
            Already registered?{" "}
            <Link
              href="/login"
              className="font-label text-label-md text-primary hover:text-primary-dark"
            >
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </AuthShell>
  );
}
