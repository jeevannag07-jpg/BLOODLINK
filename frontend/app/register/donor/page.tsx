"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AlertBanner, AuthShell, Button, ButtonLink } from "@/components";
import {
  ApiClientError,
  createDonorProfile,
  registerUser,
  type BloodGroup,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

const BLOOD_GROUPS: BloodGroup[] = [
  "O-",
  "O+",
  "A+",
  "A-",
  "B+",
  "B-",
  "AB+",
  "AB-",
];

export default function DonorRegisterPage() {
  const { login } = useAuth();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [bloodGroup, setBloodGroup] = useState<BloodGroup>("O-");
  const [city, setCity] = useState("");
  const [stateName, setStateName] = useState("");
  const [pincode, setPincode] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [consent, setConsent] = useState(false);

  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [createdEmail, setCreatedEmail] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    if (fullName.trim().length < 2) {
      setFormError("Full name must be at least 2 characters.");
      return;
    }
    if (!email.trim().includes("@")) {
      setFormError("Enter a valid email address.");
      return;
    }
    if (phone.trim().length < 10) {
      setFormError("Enter a valid phone number (at least 10 digits).");
      return;
    }
    if (city.trim().length < 2 || stateName.trim().length < 2) {
      setFormError("City and state are required (at least 2 characters each).");
      return;
    }
    if (pincode.trim().length < 4 || pincode.trim().length > 10) {
      setFormError("Enter a valid PIN code (4 to 10 characters).");
      return;
    }
    if (password.length < 8 || password !== confirmPassword) {
      setFormError("Passwords must match and be at least 8 characters.");
      return;
    }
    if (!consent) {
      setFormError("Please confirm outreach consent to register as a donor.");
      return;
    }

    setSubmitting(true);
    try {
      const normalizedEmail = email.trim().toLowerCase();
      await registerUser({
        full_name: fullName.trim(),
        email: normalizedEmail,
        phone: phone.trim(),
        password,
        role: "DONOR",
      });

      const tokenRes = await login({ email: normalizedEmail, password });

      await createDonorProfile(tokenRes.access_token, {
        blood_group: bloodGroup,
        city: city.trim(),
        state: stateName.trim(),
        pincode: pincode.trim(),
        is_available: false,
      });

      setCreatedEmail(normalizedEmail);
    } catch (err: unknown) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Unable to complete donor registration. Please try again.";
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
            Register as a Voluntary Donor
          </h1>
          <p className="font-body text-body-sm text-secondary-text">
            Receive anonymized outreach alerts from licensed blood banks in your
            city.
          </p>
        </div>

        <AlertBanner variant="info" title="Clinical Notice:">
          Registration does not establish medical eligibility or suitability to
          donate. Qualified blood-bank personnel must perform health screening at
          the time of donation.
        </AlertBanner>

        {createdEmail ? (
          <div className="flex flex-col gap-gutter-md">
            <AlertBanner variant="success" title="Donor account & profile created:">
              Your donor account ({createdEmail}) and {bloodGroup} profile are
              registered and signed in.
            </AlertBanner>
            <div className="flex flex-wrap gap-gutter-sm">
              <ButtonLink href="/account/security" variant="primary" size="md">
                Account Security
              </ButtonLink>
              <ButtonLink href="/search" variant="secondary" size="md">
                Search Hospital Stock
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
                placeholder="e.g. Vikram Joshi"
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
                  placeholder="vikram@example.in"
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
                  placeholder="9845077112"
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-mono text-mono-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </label>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  Blood group <span className="text-primary">*</span>
                </span>
                <select
                  required
                  value={bloodGroup}
                  onChange={(e) => setBloodGroup(e.target.value as BloodGroup)}
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-headline text-title-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  {BLOOD_GROUPS.map((g) => (
                    <option key={g} value={g}>
                      {g}
                    </option>
                  ))}
                </select>
              </label>

              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  PIN code <span className="text-primary">*</span>
                </span>
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={10}
                  required
                  value={pincode}
                  onChange={(e) => setPincode(e.target.value)}
                  placeholder="560038"
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-mono text-mono-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </label>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  City <span className="text-primary">*</span>
                </span>
                <input
                  type="text"
                  required
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="Bengaluru"
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </label>

              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-on-surface">
                  State <span className="text-primary">*</span>
                </span>
                <input
                  type="text"
                  required
                  value={stateName}
                  onChange={(e) => setStateName(e.target.value)}
                  placeholder="Karnataka"
                  className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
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

            <label className="flex items-start gap-gutter-sm pt-gutter-xs cursor-pointer">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                required
                className="mt-1 rounded-sm text-primary focus:ring-primary"
              />
              <span className="font-body text-body-sm text-secondary-text">
                I consent to be contacted by verified hospital blood banks in my
                city when matching blood outreach is needed. I understand I can
                pause availability at any time.
              </span>
            </label>

            <Button
              type="submit"
              variant="primary"
              size="md"
              fullWidth
              disabled={submitting}
            >
              {submitting ? "Creating Donor Account..." : "Create Donor Account"}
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
