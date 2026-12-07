import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";

interface FormFieldProps {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  required?: boolean;
  className?: string;
  children: ReactNode;
}

export function FormField({
  id,
  label,
  hint,
  error,
  required = false,
  className = "",
  children,
}: FormFieldProps) {
  return (
    <div className={["flex flex-col gap-gutter-xs", className].filter(Boolean).join(" ")}>
      <label
        htmlFor={id}
        className="font-label text-label-md text-on-surface"
      >
        {label}
        {required ? (
          <span className="ml-1 text-primary" aria-hidden="true">
            *
          </span>
        ) : null}
      </label>
      {children}
      {error ? (
        <p id={`${id}-error`} className="font-body text-body-sm text-error" role="alert">
          {error}
        </p>
      ) : hint ? (
        <p id={`${id}-hint`} className="font-body text-body-sm text-secondary-text">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

const CONTROL_BASE_CLASSES =
  "w-full rounded-sm border border-outline-strong bg-surface px-gutter-md py-gutter-sm font-body text-body-md text-on-surface placeholder:text-secondary-text transition-colors duration-state-change focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary disabled:bg-surface-container-low disabled:text-secondary-text disabled:cursor-not-allowed";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  hasError?: boolean;
}

export function Input({ hasError = false, className = "", ...props }: InputProps) {
  return (
    <input
      aria-invalid={hasError || undefined}
      className={[
        CONTROL_BASE_CLASSES,
        hasError ? "border-error focus:border-error focus:ring-error" : "",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
      {...props}
    />
  );
}

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  hasError?: boolean;
  children: ReactNode;
}

export function Select({
  hasError = false,
  className = "",
  children,
  ...props
}: SelectProps) {
  return (
    <select
      aria-invalid={hasError || undefined}
      className={[
        CONTROL_BASE_CLASSES,
        hasError ? "border-error focus:border-error focus:ring-error" : "",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
      {...props}
    >
      {children}
    </select>
  );
}

export interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  hasError?: boolean;
}

export function Textarea({
  hasError = false,
  className = "",
  rows = 3,
  ...props
}: TextareaProps) {
  return (
    <textarea
      rows={rows}
      aria-invalid={hasError || undefined}
      className={[
        CONTROL_BASE_CLASSES,
        hasError ? "border-error focus:border-error focus:ring-error" : "",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
      {...props}
    />
  );
}
