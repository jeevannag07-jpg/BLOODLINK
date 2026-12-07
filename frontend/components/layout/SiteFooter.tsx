import Link from "next/link";

export function SiteFooter() {
  return (
    <footer
      id="about"
      className="mt-auto border-t border-border bg-footer text-white"
    >
      <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8">
        <div className="flex flex-col justify-between gap-8 sm:flex-row sm:items-start">
          <div className="max-w-md space-y-2">
            <p className="text-lg font-bold tracking-tight">
              <span className="text-white">BLOODLINK</span>
              <span className="text-crimson">.</span>
            </p>
            <p className="text-sm leading-relaxed text-footer-muted">
              Connecting people. Supporting lives.
            </p>
            <p className="pt-1 text-xs leading-relaxed text-footer-muted">
              Verified hospital blood inventory and donor outreach are separate
              processes. All blood suitability and transfusion decisions remain
              with qualified medical personnel.
            </p>
          </div>

          <nav
            aria-label="Footer navigation"
            className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-footer-muted"
          >
            <Link href="/search" className="transition-colors hover:text-white">
              Find Blood
            </Link>
            <Link href="/#how" className="transition-colors hover:text-white">
              How it works
            </Link>
            <Link href="/#donate" className="transition-colors hover:text-white">
              Become a Donor
            </Link>
          </nav>
        </div>
      </div>
    </footer>
  );
}
