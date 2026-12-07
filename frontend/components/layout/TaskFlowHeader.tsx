import Link from "next/link";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/Badge";
import { ArrowBackIcon } from "@/components/ui/Icons";

interface TaskFlowHeaderProps {
  backHref: string;
  backLabel: string;
  badgeText?: string;
  rightSlot?: ReactNode;
  maxWidthClass?: string;
}

export function TaskFlowHeader({
  backHref,
  backLabel,
  badgeText,
  rightSlot,
  maxWidthClass = "max-w-5xl",
}: TaskFlowHeaderProps) {
  return (
    <header className="bg-surface border-b border-outline sticky top-0 z-20">
      <div
        className={[
          "mx-auto px-gutter-md lg:px-gutter-lg h-16 flex items-center justify-between gap-gutter-md",
          maxWidthClass,
        ].join(" ")}
      >
        <div className="flex items-center gap-gutter-md">
          <Link
            href={backHref}
            className="inline-flex items-center gap-gutter-xs text-secondary-text hover:text-on-surface font-label text-label-md whitespace-nowrap"
          >
            <ArrowBackIcon className="w-4 h-4" />
            <span>{backLabel}</span>
          </Link>
          <span className="text-outline-strong" aria-hidden="true">
            |
          </span>
          <Link href="/" className="flex items-center gap-gutter-sm">
            <span className="w-2.5 h-2.5 rounded-sm bg-primary shrink-0" aria-hidden="true" />
            <span className="font-headline text-headline-sm text-on-surface tracking-tight">
              BLOODLINK
            </span>
          </Link>
        </div>

        <div className="flex items-center gap-gutter-sm">
          {badgeText ? <Badge variant="warning">{badgeText}</Badge> : null}
          {rightSlot}
        </div>
      </div>
    </header>
  );
}
