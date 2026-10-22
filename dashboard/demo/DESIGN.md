---
name: Brave Like Me — Grant workspace
description: Calm teal workspace where a terracotta accent marks the one thing that needs attention.
source:
  - styles.css
  - index.template.html
generatedAt: "2026-10-21"
colors:
  sidebar: "#193f3c"
  sidebar-active: "#2a5751"
  sidebar-text: "#abc6bd"
  canvas: "#f4f5f0"
  surface: "#fffefa"
  surface-row-hl: "#f2f7f1"
  surface-quiet: "#ecefe8"
  line: "#dfe4dc"
  ink: "#203d3b"
  muted: "#6e7b76"
  primary: "#247d73"
  primary-tint: "#e3efeb"
  sage: "#a3bba5"
  accent: "#ca765f"
  accent-tint: "#faede5"
  heat-high: "#cfe1d7"
  heat-mid: "#edf2e9"
  heat-none: "#f6f6f1"
typography:
  display:    { fontFamily: "Lora", fontSize: "34px", fontWeight: 400 }
  section:    { fontFamily: "Lora", fontSize: "28px", fontWeight: 400 }
  quote:      { fontFamily: "Lora", fontSize: "18px", fontWeight: 400 }
  title-lg:   { fontFamily: "Inter", fontSize: "19px", fontWeight: 400 }
  title:      { fontFamily: "Inter", fontSize: "16px", fontWeight: 400 }
  body:       { fontFamily: "Inter", fontSize: "13px", fontWeight: 400 }
  small:      { fontFamily: "Inter", fontSize: "11px", fontWeight: 400 }
  micro:      { fontFamily: "Inter", fontSize: "10px", fontWeight: 400 }
  num-xl:     { fontFamily: "IBM Plex Mono", fontSize: "42px", fontWeight: 400 }
  num-lg:     { fontFamily: "IBM Plex Mono", fontSize: "34px", fontWeight: 400 }
  num-md:     { fontFamily: "IBM Plex Mono", fontSize: "27px", fontWeight: 400 }
  overline:   { fontFamily: "IBM Plex Mono", fontSize: "10px", fontWeight: 400 }
radius:
  card: "14px"
  control: "8px"
  chip: "6px"
spacing:
  card-gap: "18px"
  section-gap: "28px"
  card-padding: "22px"
  sidebar-width: "216px"
breakpoints:
  compact: "860px"
  medium: "1180px"
icons:
  set: "lucide"
  source: "index.template.html"
  sizes: [12, 14, 15, 17, 18, 20, 23]
components:
  metric-card:   { source: "styles.css (.metric)", radius: "{radius.card}" }
  data-card:     { source: "styles.css (.card)", radius: "{radius.card}" }
  button-primary: { source: "styles.css (.btn-primary)", radius: "{radius.control}" }
  status-chip:   { source: "styles.css (.status)", radius: "{radius.chip}" }
---

## Overview

A grant-monitoring workspace for a small nonprofit: quiet, legible and numerate. Teal carries structure and positive progress; terracotta appears only where something needs a human decision. Serif headings give the page a human voice, and monospace keeps every number scannable.

Upstream intent is not yet written down. No North Star or anti-references are recorded here — see the open questions at the end.

## Colors

- **Deep Pine** (`sidebar`, #193f3c) — the navigation rail only.
- **Workspace Teal** (`primary`, #247d73) — progress, applied work, the hero metric, primary actions.
- **Mist Teal** (`primary-tint`) — quiet positive fills: status chips, the community strip, ghost buttons.
- **Sage** (`sage`) — secondary data series (available, useful-not-applied).
- **Terracotta** (`accent`, #ca765f) with **Blush** (`accent-tint`) — attention only: low match scores, current-period bar, "check eligibility", public/government, volunteer figures, suggested actions.
- **Paper** (`surface`) cards on **Canvas** (`canvas`); `line` for every border; `muted` for secondary text.

**The One Warm Voice Rule.** Terracotta marks what needs attention or a contrasting series. It is never a background for navigation and never decorates.

## Typography

Lora for page and section headings and the sidebar quote. Inter for all interface text. IBM Plex Mono for every figure, score, overline and code-like label. Sizes are fixed by the text styles above; apply them by class (`ts-*`), never by literal font-size in a component.

**The Numbers Are Mono Rule.** Any quantity, score, count or currency value is set in IBM Plex Mono.

## Elevation

Flat. Depth comes from a 1px `line` border on `surface` over `canvas`. There are no shadows.

**The Flat-By-Default Rule.** No box-shadow anywhere; hover states change fill, not elevation.

## Motion

Only 150ms background-color transitions on interactive controls. No entrance animation. `prefers-reduced-motion` disables transitions.

## Responsive / Layout

Designed at 1600px: 216px fixed sidebar, content padded 36px, 28px between sections, 18px between cards, two-column card grids. Below 1180px grids collapse to one column and the funding matrix scrolls horizontally; below 860px the sidebar becomes a top block and metrics stack. The table keeps a 1260px minimum and scrolls inside its card.

## Components

### Cards

- **Shape:** 14px radius, `surface`, 1px `line`, 22px padding. Metric cards stack label, figure with sparkline, and a one-line context.
- **Hero metric:** the single card filled with `primary`; only one per row.

### Buttons

- **Primary:** `primary` fill, white 600 text, 8px radius. **Outline / ghost:** `surface` with `line`, or `primary-tint` fill. Hover darkens or tints; focus shows a 2px `primary` outline.

### Status chips

- 6px radius. `primary-tint` + `primary` for "Review"; `accent-tint` + `accent` for "Check eligibility".

### Data tables and bars

- Header row on `surface-quiet`; top-ranked row on `surface-row-hl`. Heat cells: ≥ $40k `heat-high`, other values `heat-mid`, none `heat-none`, totals `primary-tint`.

## Icons

**Set:** Lucide, mapped by name from the Figma layer names, drawn at 2px stroke. Implementation is the inline sprite in `index.template.html`.
**Color:** `currentColor`, inherited from the text color.

**The One Set Rule.** One icon set only.

## Do's and Don'ts

### Do

- **Do** use `{colors.primary}` for progress and `{colors.accent}` only for attention.
- **Do** set every figure in IBM Plex Mono.
- **Do** mark fictional data as demo data in the interface.

### Don't

- **Don't** add shadows or gradients.
- **Don't** use a color outside `colors`; add a token first.
- **Don't** hardcode a font-size in a component; use a `ts-*` text style.

## Known Deviations（規範外・要監査）

- **Canvas color is sampled, not read** (規範: `{colors.canvas}` / 実際: #f4f5f0 read from the screenshot / 箇所: `styles.css` `--color-canvas` / 出現: 1箇所 / 区分: 是正 — confirm against the Figma page fill)
- **Icon stroke width unverified** (規範: Figma icon stroke / 実際: Lucide default 2px / 箇所: sprite / 出現: all icons / 区分: 是正 — confirm in Figma)
- **Ring and bar scales derived from pixel widths in the design** (規範: data-driven scale / 実際: fixed divisors 36.45 and 70.14 and precomputed `bar` percentages / 箇所: `styles.css`, `fixtures.js` / 出現: 3箇所 / 区分: 許容例外 until real data and scales exist)
- **Responsive rules are extrapolated** (規範: none in Figma / 実際: 860px and 1180px breakpoints / 区分: 許容例外 pending a mobile design)
