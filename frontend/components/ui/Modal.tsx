"use client";

import { useEffect, useId, useRef, type ReactNode } from "react";
import { CloseIcon } from "./Icons";

interface BaseDialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: ReactNode;
  footer?: ReactNode;
}

export interface ModalProps extends BaseDialogProps {
  maxWidthClass?: string;
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  maxWidthClass = "max-w-lg",
  children,
  footer,
}: ModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) {
          onClose();
        }
      }}
      className={[
        "m-auto w-full bg-surface text-on-surface border border-outline-strong rounded p-0 shadow-md",
        maxWidthClass,
      ].join(" ")}
    >
      <header className="flex items-start justify-between gap-gutter-md px-gutter-lg py-gutter-md border-b border-outline">
        <div>
          <h2 id={titleId} className="font-headline text-headline-sm text-on-surface">
            {title}
          </h2>
          {subtitle ? (
            <p className="font-body text-body-sm text-secondary-text mt-0.5">
              {subtitle}
            </p>
          ) : null}
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close dialog"
          className="inline-flex items-center justify-center w-8 h-8 rounded-sm text-secondary-text hover:bg-surface-container hover:text-on-surface cursor-pointer"
        >
          <CloseIcon className="w-4 h-4" />
        </button>
      </header>

      <div className="px-gutter-lg py-gutter-lg">{children}</div>

      {footer ? (
        <footer className="flex items-center justify-end gap-gutter-sm px-gutter-lg py-gutter-md border-t border-outline bg-surface-container-low">
          {footer}
        </footer>
      ) : null}
    </dialog>
  );
}

export interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title?: string;
  children: ReactNode;
}

export function Drawer({
  open,
  onClose,
  title = "BLOODLINK",
  children,
}: DrawerProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) {
          onClose();
        }
      }}
      className="m-0 min-h-screen w-72 bg-surface text-on-surface border-r border-outline p-0"
    >
      <header className="flex items-center justify-between px-gutter-lg py-gutter-md border-b border-outline">
        <span id={titleId} className="font-headline text-headline-sm text-on-surface">
          {title}
        </span>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close menu"
          className="inline-flex items-center justify-center w-8 h-8 rounded-sm text-secondary-text hover:bg-surface-container cursor-pointer"
        >
          <CloseIcon className="w-4 h-4" />
        </button>
      </header>
      <div className="p-gutter-md">{children}</div>
    </dialog>
  );
}
