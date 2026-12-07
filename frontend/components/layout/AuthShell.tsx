import Link from "next/link";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/Badge";

interface AuthShellProps {
  children: ReactNode;
  maxWidthClass?: string;
  badgeText?: string;
  rightLink?: { label: string; href: string };
}

export function AuthShell({
  children,
  maxWidthClass = "max-w-md",
  badgeText,
  rightLink,
}: AuthShellProps) {
  return (
    <div className="min-h-screen flex flex-col bg-background text-on-background">
      <header className="bg-surface border-b border-outline">
        <div className="max-w-5xl mx-auto px-gutter-md lg:px-gutter-lg h-16 flex items-center justify-between gap-gutter-md">
          <Link href="/" className="flex items-center gap-gutter-sm">
            <span className="w-2.5 h-2.5 rounded-sm bg-primary shrink-0" aria-hidden="true" />
            <span className="font-headline text-headline-sm text-on-surface tracking-tight">
              BLOODLINK
            </span>
          </Link>

          <div className="flex items-center gap-gutter-md">
            {badgeText ? <Badge variant="warning">{badgeText}</Badge> : null}
            {rightLink ? (
              <Link
                href={rightLink.href}
                className="font-label text-label-md text-secondary-text hover:text-on-surface whitespace-nowrap"
              >
                {rightLink.label}
              </Link>
            ) : null}
          </div>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center px-gutter-md py-gutter-xl">
        <div className={["w-full flex flex-col gap-gutter-md", maxWidthClass].join(" ")}>
          {children}
        </div>
      </main>
    </div>
  );
}
