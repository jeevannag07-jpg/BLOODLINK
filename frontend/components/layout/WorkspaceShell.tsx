"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/Badge";
import { Drawer } from "@/components/ui/Modal";
import { MenuIcon } from "@/components/ui/Icons";

export interface WorkspaceNavItem {
  label: string;
  href?: string;
  onClick?: () => void;
  active?: boolean;
  badgeCount?: number;
  icon?: ReactNode;
}

interface WorkspaceShellProps {
  title: string;
  subtitle?: string;
  badgeText?: string;
  identityCard: ReactNode;
  sidebarFooter?: ReactNode;
  navItems: WorkspaceNavItem[];
  headerActions?: ReactNode;
  children: ReactNode;
}

export function WorkspaceShell({
  title,
  subtitle,
  badgeText,
  identityCard,
  sidebarFooter,
  navItems,
  headerActions,
  children,
}: WorkspaceShellProps) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const renderNavItem = (item: WorkspaceNavItem, closeOnTap: boolean) => {
    const baseCls = item.active
      ? "flex items-center justify-between px-gutter-sm py-gutter-sm rounded-sm bg-primary-container text-on-primary-container border border-outline"
      : "flex items-center justify-between px-gutter-sm py-gutter-sm rounded-sm text-on-surface hover:bg-surface-container-low transition-colors duration-state-change";

    const content = (
      <>
        <span className="flex items-center gap-gutter-sm">
          {item.icon}
          <span className={item.active ? "font-label text-label-lg" : "font-body text-body-md"}>
            {item.label}
          </span>
        </span>
        {typeof item.badgeCount === "number" && item.badgeCount > 0 ? (
          <Badge variant="numeric">{item.badgeCount}</Badge>
        ) : null}
      </>
    );

    if (item.onClick) {
      return (
        <button
          key={item.label}
          type="button"
          onClick={() => {
            if (closeOnTap) setMobileNavOpen(false);
            item.onClick?.();
          }}
          className={["w-full text-left cursor-pointer", baseCls].join(" ")}
        >
          {content}
        </button>
      );
    }

    return (
      <Link
        key={item.label}
        href={item.href ?? "#"}
        onClick={() => {
          if (closeOnTap) setMobileNavOpen(false);
        }}
        className={baseCls}
      >
        {content}
      </Link>
    );
  };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-background text-on-background">
      {/* Persistent Desktop Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-56 lg:shrink-0 min-h-screen bg-surface border-r border-outline justify-between">
        <div className="flex flex-col">
          <div className="px-gutter-md py-gutter-lg border-b border-outline">
            <Link href="/" className="flex items-center gap-gutter-sm">
              <span className="w-2.5 h-2.5 rounded-sm bg-primary shrink-0" aria-hidden="true" />
              <span className="font-headline text-headline-sm text-on-surface tracking-tight">
                BLOODLINK
              </span>
            </Link>
            <p className="font-label text-label-sm text-secondary-text mt-gutter-xs uppercase">
              Every Drop Matters.
            </p>
          </div>

          <div className="px-gutter-md py-gutter-md bg-surface-container-low border-b border-outline">
            {identityCard}
          </div>

          <nav aria-label="Workspace navigation" className="px-gutter-sm py-gutter-md flex flex-col gap-gutter-xs">
            {navItems.map((item) => renderNavItem(item, false))}
          </nav>
        </div>

        {sidebarFooter ? (
          <div className="px-gutter-md py-gutter-md border-t border-outline bg-surface-container-low">
            {sidebarFooter}
          </div>
        ) : null}
      </aside>

      {/* Main Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-surface border-b border-outline px-gutter-md lg:px-gutter-lg py-gutter-md flex flex-wrap items-center justify-between gap-gutter-md sticky top-0 z-20">
          <div className="flex items-center gap-gutter-md">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden inline-flex items-center justify-center w-9 h-9 bg-surface text-on-surface rounded-sm border border-outline hover:bg-surface-container-low cursor-pointer"
            >
              <MenuIcon className="w-4 h-4" />
            </button>

            <div className="flex flex-col">
              <div className="flex items-center gap-gutter-sm">
                <h1 className="font-headline text-headline-md text-on-surface">
                  {title}
                </h1>
                {badgeText ? <Badge variant="warning">{badgeText}</Badge> : null}
              </div>
              {subtitle ? (
                <p className="font-body text-body-sm text-secondary-text">
                  {subtitle}
                </p>
              ) : null}
            </div>
          </div>

          {headerActions ? (
            <div className="flex items-center gap-gutter-sm">{headerActions}</div>
          ) : null}
        </header>

        <main className="flex-1 px-gutter-md lg:px-gutter-lg py-gutter-lg max-w-7xl w-full mx-auto flex flex-col gap-gutter-xl">
          {children}
        </main>
      </div>

      {/* Mobile Navigation Drawer */}
      <Drawer open={mobileNavOpen} onClose={() => setMobileNavOpen(false)} title="BLOODLINK">
        <div className="mb-gutter-md pb-gutter-md border-b border-outline">
          {identityCard}
        </div>
        <nav aria-label="Mobile workspace navigation" className="flex flex-col gap-gutter-xs">
          {navItems.map((item) => renderNavItem(item, true))}
        </nav>
      </Drawer>
    </div>
  );
}
