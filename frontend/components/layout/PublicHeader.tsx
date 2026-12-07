"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/Badge";
import { Drawer } from "@/components/ui/Modal";
import { MenuIcon } from "@/components/ui/Icons";

export interface PublicNavItem {
  label: string;
  href: string;
  active?: boolean;
}

const DEFAULT_NAV_ITEMS: PublicNavItem[] = [
  { label: "Find Blood", href: "/search" },
  { label: "Blood Radar", href: "/radar" },
  { label: "Become a Donor", href: "/#for-donors" },
  { label: "For Hospitals", href: "/#for-hospitals" },
  { label: "About", href: "/#trust-safety" },
];

interface PublicHeaderProps {
  navItems?: PublicNavItem[];
  badgeText?: string;
  loginHref?: string;
  loginLabel?: string;
  rightSlot?: ReactNode;
  theme?: "light" | "dark";
}

export function PublicHeader({
  navItems = DEFAULT_NAV_ITEMS,
  badgeText,
  loginHref = "/login",
  loginLabel = "Login",
  rightSlot,
  theme = "light",
}: PublicHeaderProps) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const isDark = theme === "dark";

  return (
    <>
      <header
        className={
          isDark
            ? "bg-[#080808]/95 backdrop-blur-sm border-b border-[#C8102E]/25 sticky top-0 z-20"
            : "bg-surface border-b border-outline sticky top-0 z-20"
        }
      >
        <div className="max-w-7xl mx-auto px-gutter-md lg:px-gutter-lg h-16 flex items-center justify-between gap-gutter-md">
          <div className="flex items-center gap-gutter-lg">
            <Link href="/" className="flex items-center gap-gutter-sm">
              <span
                className={
                  isDark
                    ? "w-2.5 h-2.5 rounded-sm bg-[#C8102E] shrink-0"
                    : "w-2.5 h-2.5 rounded-sm bg-primary shrink-0"
                }
                aria-hidden="true"
              />
              <span
                className={
                  isDark
                    ? "font-headline text-headline-sm tracking-tight"
                    : "font-headline text-headline-sm text-on-surface tracking-tight"
                }
              >
                {isDark ? (
                  <>
                    <span className="text-white">BLOOD</span>
                    <span className="text-[#C8102E]">LINK</span>
                  </>
                ) : (
                  "BLOODLINK"
                )}
              </span>
            </Link>

            <nav aria-label="Public site navigation" className="hidden md:flex items-center gap-gutter-lg">
              {navItems.map((item) => (
                <Link
                  key={item.href + item.label}
                  href={item.href}
                  className={
                    item.active
                      ? isDark
                        ? "font-label text-label-lg text-[#C8102E] border-b-2 border-[#C8102E] py-5"
                        : "font-label text-label-lg text-primary border-b-2 border-primary py-5"
                      : isDark
                      ? "font-body text-body-md text-neutral-300 hover:text-white transition-colors duration-state-change py-5"
                      : "font-body text-body-md text-secondary-text hover:text-on-surface transition-colors duration-state-change py-5"
                  }
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-gutter-sm">
            {badgeText ? <Badge variant="warning">{badgeText}</Badge> : null}
            {rightSlot ?? (
              <Link
                href={loginHref}
                className={
                  isDark
                    ? "hidden sm:inline-flex items-center justify-center px-gutter-md py-gutter-sm bg-[#111111] text-white rounded-sm border border-[#C8102E]/40 hover:border-[#C8102E] hover:bg-[#191919] font-label text-label-md whitespace-nowrap transition-colors"
                    : "hidden sm:inline-flex items-center justify-center px-gutter-md py-gutter-sm bg-surface text-on-surface rounded-sm border border-outline-strong hover:bg-surface-container-low font-label text-label-md whitespace-nowrap"
                }
              >
                {loginLabel}
              </Link>
            )}
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open menu"
              className={
                isDark
                  ? "md:hidden inline-flex items-center justify-center w-9 h-9 bg-[#111111] text-white rounded-sm border border-[#C8102E]/40 cursor-pointer"
                  : "md:hidden inline-flex items-center justify-center w-9 h-9 bg-surface text-on-surface rounded-sm border border-outline cursor-pointer"
              }
            >
              <MenuIcon className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)} title="BLOODLINK">
        <nav aria-label="Mobile navigation" className="flex flex-col gap-gutter-xs">
          {navItems.map((item) => (
            <Link
              key={item.href + item.label}
              href={item.href}
              onClick={() => setDrawerOpen(false)}
              className={
                item.active
                  ? "px-gutter-md py-gutter-sm rounded-sm bg-primary-container text-on-primary-container font-label text-label-lg"
                  : "px-gutter-md py-gutter-sm rounded-sm text-on-surface font-body text-body-md hover:bg-surface-container-low"
              }
            >
              {item.label}
            </Link>
          ))}
          <Link
            href={loginHref}
            onClick={() => setDrawerOpen(false)}
            className="px-gutter-md py-gutter-sm rounded-sm bg-primary text-on-primary font-label text-label-lg mt-gutter-sm text-center"
          >
            {loginLabel}
          </Link>
        </nav>
      </Drawer>
    </>
  );
}
