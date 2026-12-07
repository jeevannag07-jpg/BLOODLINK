import type { ReactNode } from "react";
import { Button } from "./Button";
import { InfoIcon, WarningIcon } from "./Icons";

interface LoadingStateProps {
  message?: string;
  meta?: string;
  rows?: number;
}

export function LoadingState({
  message = "Loading verified records...",
  meta,
  rows = 3,
}: LoadingStateProps) {
  return (
    <section
      role="status"
      aria-live="polite"
      className="bg-surface border border-outline rounded p-gutter-lg flex flex-col gap-gutter-md"
    >
      <div className="flex items-center justify-between gap-gutter-md">
        <span className="font-label text-label-md text-secondary-text">
          {message}
        </span>
        {meta ? (
          <span className="font-mono text-mono-sm text-secondary-text tabular-nums">
            {meta}
          </span>
        ) : null}
      </div>
      <div className="flex flex-col gap-gutter-sm animate-pulse">
        {Array.from({ length: rows }).map((_, index) => (
          <div key={index} className="h-12 bg-surface-container rounded-sm" />
        ))}
      </div>
    </section>
  );
}

interface EmptyStateProps {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: ReactNode;
}

export function EmptyState({
  title,
  description,
  action,
  icon,
}: EmptyStateProps) {
  return (
    <section className="bg-surface border border-outline rounded p-gutter-xl text-center flex flex-col items-center gap-gutter-md">
      {icon ?? <InfoIcon className="w-8 h-8 text-secondary-text" />}
      <div className="flex flex-col gap-gutter-xs max-w-md">
        <h2 className="font-headline text-headline-sm text-on-surface">
          {title}
        </h2>
        <p className="font-body text-body-md text-secondary-text">
          {description}
        </p>
      </div>
      {action ? <div>{action}</div> : null}
    </section>
  );
}

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
}

export function ErrorState({
  title = "Unable to load data",
  message,
  onRetry,
  retryLabel = "Retry",
}: ErrorStateProps) {
  return (
    <section
      role="alert"
      className="bg-error-container border border-error rounded p-gutter-lg flex flex-col gap-gutter-sm"
    >
      <div className="flex items-center gap-gutter-sm text-on-error-container">
        <WarningIcon className="w-5 h-5 shrink-0" />
        <h2 className="font-headline text-headline-sm">{title}</h2>
      </div>
      <p className="font-body text-body-md text-on-error-container">
        {message}
      </p>
      {onRetry ? (
        <div className="pt-gutter-xs">
          <Button variant="primary" size="sm" onClick={onRetry}>
            {retryLabel}
          </Button>
        </div>
      ) : null}
    </section>
  );
}
