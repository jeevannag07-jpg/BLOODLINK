import Link from "next/link";

interface FooterLink {
  label: string;
  href: string;
  emphasis?: "default" | "strong" | "primary";
}

const DEFAULT_FOOTER_LINKS: FooterLink[] = [
  { label: "About", href: "/#trust-safety" },
  { label: "Find Blood", href: "/search" },
  { label: "Login", href: "/login", emphasis: "strong" },
  { label: "Hospital Staff Access", href: "/staff/login", emphasis: "primary" },
];

interface PublicFooterProps {
  links?: FooterLink[];
  disclaimer?: string;
}

export function PublicFooter({
  links = DEFAULT_FOOTER_LINKS,
  disclaimer = "Verified hospital blood inventory and donor outreach are separate processes. All blood suitability and transfusion decisions remain with qualified medical personnel.",
}: PublicFooterProps) {
  return (
    <footer id="about" className="mt-auto bg-surface-container-low border-t border-outline">
      <div className="max-w-7xl mx-auto px-gutter-md lg:px-gutter-lg py-gutter-lg flex flex-col md:flex-row items-start md:items-center justify-between gap-gutter-md">
        <div className="flex flex-col gap-gutter-xs max-w-xl">
          <div className="flex items-center gap-gutter-sm">
            <span className="w-2 h-2 rounded-sm bg-primary shrink-0" aria-hidden="true" />
            <span className="font-headline text-label-lg text-on-surface">BLOODLINK</span>
            <span className="font-label text-label-sm text-secondary-text-on-bg uppercase">
              Every Drop Matters.
            </span>
          </div>
          <p className="font-body text-body-sm text-secondary-text-on-bg">
            {disclaimer}
          </p>
        </div>

        <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-gutter-md">
          {links.map((link) => {
            const cls =
              link.emphasis === "primary"
                ? "font-label text-label-md text-primary hover:text-primary-dark"
                : link.emphasis === "strong"
                ? "font-label text-label-md text-on-surface hover:text-primary"
                : "font-body text-body-sm text-secondary-text-on-bg hover:text-on-surface";

            return (
              <Link key={link.href + link.label} href={link.href} className={cls}>
                {link.label}
              </Link>
            );
          })}
        </nav>
      </div>
    </footer>
  );
}
