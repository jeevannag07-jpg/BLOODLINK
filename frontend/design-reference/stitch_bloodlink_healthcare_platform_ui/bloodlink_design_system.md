---
name: "BLOODLINK"
description: "Swiss editorial and enterprise-grade healthcare infrastructure design system for verified blood inventory and request coordination across India."
---

## Overview

BLOODLINK is built for high-trust, time-critical healthcare coordination connecting patients, voluntary blood donors, and verified hospital blood banks across India. The visual language merges **Swiss editorial precision** with **enterprise operational software**: structured grids, crisp typographic hierarchy, intentional whitespace, and functional restraint.

Every surface communicates clinical accountability rather than consumer-app novelty. Information density is calibrated per experience—calm and reassuring for patients and donors, compact and high-precision for hospital blood-bank staff.

## Colors

The palette is anchored in a warm paper-white canvas (`#F8F8F6`) and pure white operational surfaces (`#FFFFFF`), paired with high-contrast charcoal ink (`#171717`) and clinical crimson (`#C62828` / `#991B1B`). Semantic status colors—restrained green for verified/fulfilled states and muted amber for pending/low-stock states—are used strictly to encode operational status, never decoratively.

- **Primary (`#C62828`):** Clinical crimson reserved for primary actions, active navigation indicators, and critical blood-group emphasis.
- **Primary Dark (`#991B1B`):** Hover/pressed crimson and critical/expired alert emphasis.
- **Background (`#F8F8F6`) & Surface (`#FFFFFF`):** Warm off-white page canvas with crisp white data cards and tables separated by `1px` `#E5E5E5` borders.
- **Ink (`#171717` / `#737373`):** High-contrast primary text and muted secondary metadata.

```yaml
colors:
  primary: "#C62828"
  on-primary: "#FFFFFF"
  primary-dark: "#991B1B"
  on-primary-dark: "#FFFFFF"
  primary-container: "#FFEDEA"
  on-primary-container: "#410003"
  background: "#F8F8F6"
  on-background: "#171717"
  surface: "#FFFFFF"
  on-surface: "#171717"
  surface-container-low: "#FAFAF8"
  on-surface-container-low: "#171717"
  surface-container: "#F2F0F0"
  on-surface-container: "#171717"
  secondary-text: "#737373"
  secondary-text-on-bg: "#595959"
  outline: "#E5E5E5"
  outline-strong: "#C7C6C6"
  success: "#166534"
  on-success: "#FFFFFF"
  success-container: "#DCFCE7"
  on-success-container: "#14532D"
  warning: "#B45309"
  on-warning: "#FFFFFF"
  warning-container: "#FEF3C7"
  on-warning-container: "#78350F"
  error: "#991B1B"
  on-error: "#FFFFFF"
  error-container: "#FEE2E2"
  on-error-container: "#7F1D1D"
```

## Typography

A three-role typographic system establishes clear separation between editorial headings, operational body copy, and tabular clinical data:

- **Archivo (`headline`):** Grotesque sans-serif for page titles, section headers, and KPI figures. Tight tracking reinforces Swiss editorial structure.
- **Lato (`body`):** Humanist sans-serif for form labels, table cells, navigation, and instructional copy.
- **Source Code Pro (`mono`):** Monospace for blood unit counts, expiry dates, batch/request IDs, PIN codes, and last-updated timestamps (`tabular-nums`).

```yaml
typography:
  display-lg:
    fontFamily: "Archivo"
    fontSize: 48px
    fontWeight: 700
    lineHeight: 54px
    letterSpacing: -0.75px
  display-lg-mobile:
    fontFamily: "Archivo"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 38px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Archivo"
    fontSize: 36px
    fontWeight: 600
    lineHeight: 42px
    letterSpacing: -0.5px
  headline-lg-mobile:
    fontFamily: "Archivo"
    fontSize: 26px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Archivo"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-sm:
    fontFamily: "Archivo"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: -0.1px
  title-md:
    fontFamily: "Archivo"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Lato"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Lato"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Lato"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Lato"
    fontSize: 14px
    fontWeight: 700
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Lato"
    fontSize: 12px
    fontWeight: 700
    lineHeight: 16px
    letterSpacing: 0.4px
  label-sm:
    fontFamily: "Lato"
    fontSize: 11px
    fontWeight: 700
    lineHeight: 14px
    letterSpacing: 0.5px
  mono-md:
    fontFamily: "Source Code Pro"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "Source Code Pro"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop operational dashboards use a fixed `240px` left navigation rail paired with a fluid main workspace (`max-width: 1280px` content container) and a 12-column CSS Grid with `16px` or `24px` gutters. Public pages use a `1200px` max-width editorial grid. On tablet (`< 1024px`) and mobile (`< 768px`), the persistent sidebar collapses behind a top bar toggle, multi-column grids collapse to single-column stacks, and dense tables convert to structured summary rows. All spacing follows a strict `4px` / `8px` base scale.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy is established through **flat tonal layering and crisp 1px borders (`#E5E5E5`)** rather than drop shadows. The `#F8F8F6` page canvas frames `#FFFFFF` operational surfaces; secondary recessed regions (table headers, filter bars, summary strips) use `#FAFAF8` or `#F2F0F0`. Shadows are strictly omitted on cards and tables, and used only as a subtle, restrained `0 4px 16px rgba(23, 23, 23, 0.08)` elevation on modal dialogs and dropdown menus.

## Shapes

Corner radii are restrained and architectural. Buttons, inputs, tables, and operational panels use `4px` (`sm`) or `6px` (`DEFAULT`) radii to maintain crisp grid alignment. Full pill shapes (`9999px`) are reserved exclusively for small status dots or user avatars—never for large cards or primary containers.

```yaml
rounded:
  none: 0px
  sm: 4px
  DEFAULT: 6px
  md: 8px
  full: 9999px
```

## Motion & Micro-interaction

Motion is immediate, functional, and understated. Hover and focus transitions on buttons, table rows, and inputs complete within `100ms`. Modal dialogs and slide-over drawers enter over `180ms` with a crisp deceleration curve. Nothing loops, pulses decoratively, or animates layout geometry, and `prefers-reduced-motion` is respected across all views.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 180ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 120ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

Copy is direct, clinical, and reassuring—free of marketing buzzwords.

- **Capitalisation:** Sentence case for headings, table headers, and form labels; concise verb-noun phrases for action buttons (`Add Stock`, `Approve Request`, `Record Donation`).
- **Clinical Realism & Disclaimers:** All sample hospital names, Indian cities/PIN codes, and inventory counts must be clearly labeled `DEMO DATA`. Hospital availability is always framed as subject to direct confirmation by authorized blood-bank staff; donor availability never implies medical eligibility.
- **Formatting:** Dates use `DD MMM YYYY` (e.g., `02 Dec 2026`), timestamps use 24-hour IST (`14:20 IST`), and units are always explicit (`12 units`, `450 mL`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Alert** → `@components/alert.html` — `alert-info`
- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Modal** → `@components/modal.html` — `modal-standard`, `modal-alert`, `modal-drawer`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`

## Do's and Don'ts

- **Do** use `1px` `#E5E5E5` borders, tabular monospace numbers, and generous whitespace to separate operational sections.
- **Do** distinguish `Available`, `Reserved`, and `Expired` blood units explicitly in every hospital inventory view.
- **Don't** use purple, pink, or blue gradients, glassmorphism (`backdrop-blur`), glowing effects, or decorative floating shapes.
- **Don't** use emojis as icons—use crisp Material Symbols Outlined icons.
- **Don't** use excessive rounded cards (`rounded-xl`, `rounded-2xl`, `rounded-3xl`) or repetitive three-card marketing grids.
