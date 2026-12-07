"use client";

import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/Button";

interface NavItem {
  label: string;
  href: string;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Find Blood", href: "/search" },
  { label: "How it works", href: "/#how" },
  { label: "Become a Donor", href: "/#donate" },
  { label: "About", href: "/#about" },
];

export function SiteHeader() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur-xs">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
        <Link
          href="/"
          className="text-xl font-bold tracking-tight text-crimson sm:text-2xl"
        >
          BLOODLINK<span className="text-ink">.</span>
        </Link>

        <nav aria-label="Primary navigation" className="hidden items-center gap-7 md:flex">
          {NAV_ITEMS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="text-sm font-medium text-ink-muted transition-colors hover:text-ink"
            >
              {item.label}
            </Link>
          ))}
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              alert("Account login and role dashboards will be available in the next integration phase.");
            }}
          >
            Login
          </Button>
        </nav>

        <button
          type="button"
          className="inline-flex items-center justify-center rounded-lg border border-border-strong bg-surface px-3 py-2 text-sm font-medium text-ink hover:bg-surface-muted md:hidden"
          aria-expanded={menuOpen}
          aria-controls="mobile-navigation"
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          onClick={() => setMenuOpen((prev) => !prev)}
        >
          {menuOpen ? "Close" : "Menu"}
        </button>
      </div>

      {menuOpen ? (
        <nav
          id="mobile-navigation"
          aria-label="Mobile navigation"
          className="border-t border-border bg-surface px-5 py-4 md:hidden"
        >
          <div className="flex flex-col gap-3">
            {NAV_ITEMS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMenuOpen(false)}
                className="rounded-md px-2 py-1.5 text-sm font-medium text-ink-muted hover:bg-surface-muted hover:text-ink"
              >
                {item.label}
              </Link>
            ))}
            <div className="pt-2">
              <Button
                variant="primary"
                size="sm"
                fullWidth
                onClick={() => {
                  setMenuOpen(false);
                  alert("Account login and role dashboards will be available in the next integration phase.");
                }}
              >
                Login
              </Button>
            </div>
          </div>
        </nav>
      ) : null}
    </header>
  );
}
