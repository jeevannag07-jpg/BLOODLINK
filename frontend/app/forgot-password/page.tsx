"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AlertBanner, AuthShell, Button } from "@/components";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitted, setSubmitted] = useState(false);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!email.trim().includes("@")) {
      return;
    }
    setSubmitted(true);
  }

  return (
    <AuthShell
      maxWidthClass="max-w-md"
      rightLink={{ label: "Back to Sign In", href: "/login" }}
    >
      <div className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md">
        <div className="flex flex-col gap-gutter-xs border-b border-outline pb-gutter-md">
          <h1 className="font-headline text-headline-md text-on-surface">
            Reset your password
          </h1>
          <p className="font-body text-body-sm text-secondary-text">
            Enter the email associated with your BLOODLINK account to request
            password recovery.
          </p>
        </div>

        <AlertBanner variant="warning" title="Service Notice:">
          Automated email password recovery is not yet enabled on the BLOODLINK
          backend. Do not rely on this form to reset live credentials; contact
          your BLOODLINK administrator or hospital blood-bank officer for
          account assistance.
        </AlertBanner>

        {submitted ? (
          <AlertBanner variant="error" title="Unavailable:">
            Password recovery email dispatch could not be completed because no
            backend password-reset endpoint is configured.
          </AlertBanner>
        ) : null}

        <form onSubmit={handleSubmit} className="flex flex-col gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-on-surface">
              Email address
            </span>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                setSubmitted(false);
              }}
              placeholder="you@example.in"
              className="w-full px-gutter-md py-gutter-sm bg-surface text-on-surface font-body text-body-md border border-outline-strong rounded-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </label>

          <Button type="submit" variant="primary" size="md" fullWidth>
            Request Recovery Link
          </Button>
        </form>

        <div className="border-t border-outline pt-gutter-md text-center">
          <Link
            href="/login"
            className="font-label text-label-md text-primary hover:text-primary-dark"
          >
            Return to Sign In
          </Link>
        </div>
      </div>
    </AuthShell>
  );
}
