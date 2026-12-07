import type { ReactNode } from "react";
import { CheckCircleIcon, InfoIcon, WarningIcon } from "./Icons";

export type AlertVariant = "info" | "success" | "warning" | "error";

interface AlertBannerProps {
  variant?: AlertVariant;
  title?: string;
  className?: string;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<AlertVariant, string> = {
  info: "bg-surface border-outline text-secondary-text-on-bg",
  success: "bg-success-container border-outline text-on-success-container",
  warning: "bg-warning-container border-outline text-on-warning-container",
  error: "bg-error-container border-error text-on-error-container",
};

export function AlertBanner({
  variant = "info",
  title,
  className = "",
  children,
}: AlertBannerProps) {
  const Icon =
    variant === "success"
      ? CheckCircleIcon
      : variant === "warning" || variant === "error"
      ? WarningIcon
      : InfoIcon;

  const iconColor =
    variant === "info" ? "text-secondary-text" : "text-current";

  return (
    <div
      role={variant === "error" || variant === "warning" ? "alert" : "status"}
      className={[
        "flex items-start gap-gutter-sm px-gutter-md py-gutter-sm border rounded-sm font-body text-body-sm",
        VARIANT_CLASSES[variant],
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <Icon className={["w-4 h-4 mt-0.5 shrink-0", iconColor].join(" ")} />
      <div className="flex-1 min-w-0">
        {title ? (
          <strong className="font-label text-label-md text-on-surface mr-1">
            {title}
          </strong>
        ) : null}
        {children}
      </div>
    </div>
  );
}
