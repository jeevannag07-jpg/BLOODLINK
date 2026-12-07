import type { ReactNode } from "react";

export type SectionSurface = "canvas" | "surface" | "muted";

interface SectionContainerProps {
  id?: string;
  surface?: SectionSurface;
  borderedTop?: boolean;
  borderedBottom?: boolean;
  ariaLabelledBy?: string;
  className?: string;
  children: ReactNode;
}

const SURFACE_CLASSES: Record<SectionSurface, string> = {
  canvas: "bg-canvas",
  surface: "bg-surface",
  muted: "bg-surface-muted",
};

export function SectionContainer({
  id,
  surface = "canvas",
  borderedTop = false,
  borderedBottom = false,
  ariaLabelledBy,
  className = "",
  children,
}: SectionContainerProps) {
  return (
    <section
      id={id}
      aria-labelledby={ariaLabelledBy}
      className={[
        SURFACE_CLASSES[surface],
        borderedTop ? "border-t border-border" : "",
        borderedBottom ? "border-b border-border" : "",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <div className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-20">
        {children}
      </div>
    </section>
  );
}
