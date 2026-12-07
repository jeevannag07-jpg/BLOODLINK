import type { ReactNode } from "react";

export type BadgeVariant = "success" | "warning" | "error" | "neutral" | "numeric";

interface BadgeProps {
  variant?: BadgeVariant;
  dot?: boolean;
  className?: string;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  success: "bg-success-container text-on-success-container border border-outline",
  warning: "bg-warning-container text-on-warning-container border border-outline",
  error: "bg-error-container text-on-error-container border border-outline",
  neutral: "bg-surface-container text-on-surface-container border border-outline",
  numeric: "bg-primary text-on-primary font-mono tabular-nums min-w-5 h-5 justify-center px-1.5",
};

const DOT_CLASSES: Record<Exclude<BadgeVariant, "numeric">, string> = {
  success: "bg-success",
  warning: "bg-warning",
  error: "bg-error",
  neutral: "bg-secondary-text",
};

export function Badge({
  variant = "neutral",
  dot = false,
  className = "",
  children,
}: BadgeProps) {
  const isNumeric = variant === "numeric";

  return (
    <span
      role="status"
      className={[
        "inline-flex items-center gap-1.5 rounded-sm whitespace-nowrap font-label text-label-sm",
        isNumeric ? "" : "px-2 py-0.5",
        VARIANT_CLASSES[variant],
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      {!isNumeric && dot ? (
        <span
          className={["w-1.5 h-1.5 rounded-full shrink-0", DOT_CLASSES[variant]].join(" ")}
          aria-hidden="true"
        />
      ) : null}
      {children}
    </span>
  );
}
