/** Look of the card: dark glass by default, or the Home Assistant theme. */

import { css, unsafeCSS, type CSSResult } from "lit";

/**
 * Rules for a range of card widths. Written once, emitted twice: inside a
 * container query, and under a class of the host for the browsers without
 * container queries, where the card measures itself and sets that class.
 */
function sized(
  query: string,
  hostClass: string,
  rules: Array<[selector: string, declarations: string]>,
): CSSResult {
  const scoped = (selector: string): string =>
    selector
      .split(",")
      .map((part) => `:host(.${hostClass}) ${part.trim()}`)
      .join(",");
  const inner = rules.map(([selector, body]) => `${selector}{${body}}`).join("");
  const fallback = rules.map(([selector, body]) => `${scoped(selector)}{${body}}`).join("");
  return unsafeCSS(`@container (${query}){${inner}}${fallback}`);
}

/** Card widths, in pixels: up to NARROW the tiles stack and the gauge shrinks. */
export const NARROW = 380;

// Written for old WebViews too (Chromium 80): no `inset`, no `aspect-ratio`,
// no `gap` in flex containers (grids and margins instead), no `color-mix()`
// (the tints are fixed values), and `:focus-visible` in rules of its own.
export const cardStyles = css`
  :host {
    display: block;
    container-type: inline-size;
    --ss-bg: linear-gradient(
      155deg,
      rgba(15, 26, 52, 0.8) 0%,
      rgba(8, 14, 32, 0.76) 58%,
      rgba(9, 22, 44, 0.8) 100%
    );
    --ss-border: rgba(61, 139, 255, 0.26);
    --ss-shadow:
      0 0 0 1px rgba(61, 139, 255, 0.05), 0 10px 40px rgba(0, 0, 0, 0.35),
      0 0 34px rgba(0, 111, 255, 0.1), inset 0 1px 0 rgba(255, 255, 255, 0.07);
    --ss-blur: blur(18px) saturate(140%);
    --ss-radius: 22px;
    --ss-text: #eef3ff;
    --ss-muted: rgba(222, 232, 255, 0.64);
    --ss-faint: rgba(222, 232, 255, 0.13);
    --ss-panel: rgba(255, 255, 255, 0.045);
    --ss-panel-border: rgba(255, 255, 255, 0.07);
    --ss-track: rgba(255, 255, 255, 0.09);
    /* Brand colours: blue for the loads, amber for the sun, teal for what is
       met or taken without grid, purple for the grid. */
    --ss-blue: #006fff;
    --ss-blue-2: #3d8bff;
    --ss-blue-3: #7fb2ff;
    --ss-blue-4: #b4d2ff;
    --ss-blue-text: #7fb2ff;
    --ss-sun: #ffb547;
    --ss-ok: #2dd4bf;
    --ss-grid: #a78bfa;
    --ss-bad: #fb7185;
    --ss-blue-soft: rgba(0, 111, 255, 0.18);
    --ss-sun-soft: rgba(255, 181, 71, 0.15);
    --ss-ok-soft: rgba(45, 212, 191, 0.14);
    --ss-grid-soft: rgba(167, 139, 250, 0.16);
    --ss-bad-soft: rgba(251, 113, 133, 0.14);
    --ss-grey-soft: rgba(222, 232, 255, 0.09);
    --ss-font: var(
      --paper-font-body1_-_font-family,
      var(--ha-font-family-body, Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif)
    );
    /* The figures use Space Grotesk only when the dashboard already has it. */
    --ss-figures: "Space Grotesk", var(--ss-font);
  }
  :host([theme="auto"]) {
    --ss-bg: var(--ha-card-background, var(--card-background-color, #fff));
    --ss-border: var(--ha-card-border-color, var(--divider-color, #e0e0e0));
    --ss-shadow: var(--ha-card-box-shadow, none);
    --ss-blur: none;
    --ss-radius: var(--ha-card-border-radius, 12px);
    --ss-text: var(--primary-text-color, #1c1c1c);
    --ss-muted: var(--secondary-text-color, #6b7280);
    --ss-faint: var(--divider-color, rgba(0, 0, 0, 0.12));
    --ss-panel: rgba(127, 127, 127, 0.08);
    --ss-panel-border: rgba(127, 127, 127, 0.14);
    --ss-track: rgba(127, 127, 127, 0.2);
    --ss-blue-text: #005fdb;
    --ss-sun: #e08c00;
    --ss-ok: #0f9f8f;
    --ss-grid: #7c5cd6;
    --ss-bad: #d9415d;
    --ss-blue-soft: rgba(0, 111, 255, 0.12);
    --ss-sun-soft: rgba(224, 140, 0, 0.14);
    --ss-ok-soft: rgba(15, 159, 143, 0.13);
    --ss-grid-soft: rgba(124, 92, 214, 0.13);
    --ss-bad-soft: rgba(217, 65, 93, 0.12);
    --ss-grey-soft: rgba(127, 127, 127, 0.12);
  }
  /* The Home Assistant theme is dark: the bright tones read well as text. */
  :host([theme="auto"][dark]) {
    --ss-blue-text: #7fb2ff;
    --ss-sun: #ffb547;
    --ss-ok: #2dd4bf;
    --ss-grid: #a78bfa;
    --ss-bad: #fb7185;
  }
  /* Without the blur behind the card, the glass needs to be more opaque. */
  @supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
    :host(:not([theme="auto"])) {
      --ss-bg: linear-gradient(155deg, #101b36 0%, #0a1124 58%, #0b182f 100%);
    }
  }
  ha-card {
    display: block;
    position: relative;
    overflow: hidden;
    box-sizing: border-box;
    height: 100%;
    padding: 18px;
    color: var(--ss-text);
    background: var(--ss-bg);
    border: 1px solid var(--ss-border);
    border-radius: var(--ss-radius);
    box-shadow: var(--ss-shadow);
    -webkit-backdrop-filter: var(--ss-blur);
    backdrop-filter: var(--ss-blur);
    font-family: var(--ss-font);
    font-size: 14px;
    line-height: 1.35;
    -webkit-font-smoothing: antialiased;
  }
  [role="button"] {
    cursor: pointer;
    border-radius: 10px;
    -webkit-tap-highlight-color: transparent;
  }
  [role="button"]:focus {
    outline: none;
  }
  [role="button"]:focus-visible {
    outline: 2px solid var(--ss-blue-2);
    outline-offset: 2px;
  }
  .message {
    padding: 28px 12px;
    text-align: center;
    color: var(--ss-muted);
  }
  .message b {
    display: block;
    color: var(--ss-text);
    margin-bottom: 4px;
  }
  .message code {
    display: block;
    margin-top: 8px;
    font-size: 12px;
    white-space: pre-wrap;
    word-break: break-word;
    color: var(--ss-bad);
  }
  .sections {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
  }
  .figure {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.01em;
  }
  .ellipsis {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Header */
  .header {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 12px;
  }
  .mark {
    width: 38px;
    height: 38px;
    border-radius: 12px;
    display: grid;
    place-items: center;
    color: var(--ss-sun);
    background: var(--ss-blue-soft);
  }
  .mark svg {
    width: 22px;
    height: 22px;
  }
  .title {
    font-size: 18px;
    font-weight: 650;
    letter-spacing: 0.01em;
  }
  .sub {
    margin-top: 1px;
    font-size: 12.5px;
    color: var(--ss-muted);
  }
  .header.minimal {
    grid-template-columns: minmax(0, 1fr) auto;
  }
  .header.minimal .title {
    font-size: 15px;
  }
  .pill {
    display: inline-block;
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 650;
    line-height: 1.2;
    white-space: nowrap;
    color: var(--ss-muted);
    background: var(--ss-grey-soft);
  }
  .pill.ok {
    color: var(--ss-ok);
    background: var(--ss-ok-soft);
  }
  .pill.sun {
    color: var(--ss-sun);
    background: var(--ss-sun-soft);
  }
  .pill.grid {
    color: var(--ss-grid);
    background: var(--ss-grid-soft);
  }
  .status {
    display: grid;
    grid-template-columns: auto auto;
    align-items: center;
    gap: 7px;
    font-size: 12.5px;
    color: var(--ss-muted);
  }
  .dot {
    display: block;
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--ss-muted);
  }
  .dot.ok {
    background: var(--ss-ok);
  }
  .dot.sun {
    background: var(--ss-sun);
  }
  .dot.bad {
    background: var(--ss-bad);
  }
  .dot.grid {
    background: var(--ss-grid);
  }
  .dot.idle {
    background: none;
    box-shadow: inset 0 0 0 2px var(--ss-muted);
    opacity: 0.7;
  }
  .dot.live {
    animation: ss-pulse 2.4s ease-in-out infinite;
  }
  @keyframes ss-pulse {
    0%,
    100% {
      box-shadow: 0 0 0 0 rgba(45, 212, 191, 0.5);
    }
    50% {
      box-shadow: 0 0 0 5px rgba(45, 212, 191, 0);
    }
  }

  /* Hero */
  .big {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 46px;
    font-weight: 600;
    line-height: 1;
    letter-spacing: -0.03em;
  }
  .big small {
    font-size: 0.42em;
    font-weight: 500;
    letter-spacing: 0;
    margin-left: 2px;
    color: var(--ss-muted);
  }
  .big.none {
    font-size: 34px;
    color: var(--ss-muted);
  }
  .caption {
    margin-top: 5px;
    font-size: 12.5px;
    color: var(--ss-muted);
  }
  .hero-rings {
    display: grid;
    grid-template-columns: minmax(0, 190px) minmax(0, 1fr);
    gap: 18px;
    align-items: center;
  }
  .dial {
    position: relative;
  }
  .dial svg {
    display: block;
    width: 100%;
    height: auto;
  }
  .dial .centre {
    position: absolute;
    left: 14%;
    right: 14%;
    top: 50%;
    transform: translateY(-50%);
    text-align: center;
  }
  .dial .big {
    font-size: 40px;
  }
  .dial .big.none {
    font-size: 28px;
  }
  .dial .caption {
    font-size: 11.5px;
    line-height: 1.2;
  }
  .ring-track {
    fill: none;
    stroke: var(--ss-track);
  }
  .ring {
    fill: none;
    stroke-linecap: round;
    transition: stroke-dasharray 0.9s cubic-bezier(0.2, 0.7, 0.2, 1);
  }
  .ring.sun {
    stroke: var(--ss-sun);
  }
  .ring.blue {
    stroke: var(--ss-blue-2);
  }
  .ring.ok {
    stroke: var(--ss-ok);
  }
  .legend {
    display: grid;
    gap: 4px;
  }
  .legend .item {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 10px;
    min-height: 36px;
    padding: 0 4px;
  }
  .legend .name {
    font-size: 13.5px;
    color: var(--ss-muted);
  }
  .legend .value {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 17px;
    font-weight: 600;
  }
  .legend .item.chosen .name {
    color: var(--ss-text);
  }
  .hero-gauge {
    text-align: center;
  }
  .gauge {
    position: relative;
    max-width: 250px;
    margin: 0 auto;
  }
  .gauge svg {
    display: block;
    width: 100%;
    height: auto;
  }
  .gauge .centre {
    position: absolute;
    left: 18%;
    right: 18%;
    top: 36%;
    text-align: center;
  }
  .gauge-value {
    fill: none;
    stroke-linecap: round;
    transition: stroke-dasharray 0.9s cubic-bezier(0.2, 0.7, 0.2, 1);
  }
  .compare {
    margin-top: -6px;
    font-size: 13px;
    color: var(--ss-muted);
  }
  .compare.up {
    color: var(--ss-ok);
  }
  .compare.down {
    color: var(--ss-sun);
  }
  .trio {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    margin-top: 14px;
  }
  .trio .cell {
    padding: 6px 2px;
  }
  .trio .v {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 18px;
    font-weight: 600;
  }
  .trio .k {
    margin-top: 1px;
    font-size: 11.5px;
    color: var(--ss-muted);
  }
  .trio .k i {
    display: inline-block;
    width: 7px;
    height: 7px;
    margin-right: 5px;
    border-radius: 50%;
    vertical-align: 1px;
  }

  /* Surplus now */
  .cap {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: baseline;
    gap: 10px;
    margin-bottom: 8px;
    font-size: 12.5px;
    color: var(--ss-muted);
  }
  .cap b {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 14px;
    font-weight: 600;
    color: var(--ss-text);
  }
  .bar {
    display: grid;
    grid-column-gap: 2px;
    column-gap: 2px;
    height: 14px;
    border-radius: 7px;
    overflow: hidden;
    background: var(--ss-track);
  }
  .bar i {
    display: block;
    min-width: 3px;
  }
  /* Margins, not a gap: old browsers only know it in grids. */
  .keys {
    display: flex;
    flex-wrap: wrap;
    margin-top: 4px;
  }
  .key {
    display: inline-grid;
    grid-template-columns: auto auto auto;
    align-items: center;
    gap: 7px;
    max-width: 100%;
    margin: 6px 18px 0 0;
    font-size: 13px;
  }
  .key .w {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    color: var(--ss-muted);
  }
  .c0 {
    background: var(--ss-blue);
  }
  .c1 {
    background: var(--ss-blue-2);
  }
  .c2 {
    background: var(--ss-blue-3);
  }
  .c3 {
    background: var(--ss-blue-4);
  }
  .cfree {
    background: var(--ss-sun);
    opacity: 0.55;
  }
  .empty {
    font-size: 13px;
    color: var(--ss-muted);
  }

  /* Loads */
  .rows {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .load {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 6px 10px;
  }
  .prio {
    width: 24px;
    height: 24px;
    border-radius: 8px;
    display: grid;
    place-items: center;
    font-family: var(--ss-figures);
    font-size: 13px;
    font-weight: 600;
    color: var(--ss-blue-text);
    background: var(--ss-blue-soft);
  }
  .load .name,
  .prow .name {
    font-size: 14px;
    font-weight: 600;
  }
  .load small,
  .prow small {
    display: block;
    font-size: 12px;
    font-weight: 400;
    color: var(--ss-muted);
  }
  .goal {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 13.5px;
    text-align: right;
    white-space: nowrap;
  }
  .goal.met {
    color: var(--ss-ok);
  }
  .goal.muted {
    color: var(--ss-muted);
  }
  .goal em {
    font-style: normal;
    font-size: 11.5px;
    color: var(--ss-muted);
    margin-left: 5px;
  }
  .goal em.bad {
    color: var(--ss-bad);
  }
  .track {
    grid-column: 1 / -1;
    height: 6px;
    border-radius: 3px;
    overflow: hidden;
    background: var(--ss-track);
  }
  .track i {
    display: block;
    height: 100%;
    border-radius: 3px;
    background: var(--ss-blue-2);
    transition: width 0.7s cubic-bezier(0.2, 0.7, 0.2, 1);
  }
  .track i.met {
    background: var(--ss-ok);
  }
  .prows {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
  }
  .prow {
    display: grid;
    grid-template-columns: 20px auto minmax(0, 1fr) auto auto;
    align-items: center;
    gap: 10px;
    min-height: 44px;
    padding: 4px 2px;
    border-top: 1px solid var(--ss-faint);
    border-radius: 0;
  }
  .prow:first-child {
    border-top: 0;
  }
  .prow .n {
    font-family: var(--ss-figures);
    font-size: 13px;
    font-weight: 600;
    text-align: center;
    color: var(--ss-muted);
  }
  .prow .w {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 13.5px;
    color: var(--ss-muted);
    white-space: nowrap;
  }

  /* Figures */
  .tiles {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }
  .tile {
    padding: 12px 14px;
    border-radius: 14px;
    background: var(--ss-panel);
    border: 1px solid var(--ss-panel-border);
  }
  .tile .k,
  .cell .k {
    font-size: 12px;
    color: var(--ss-muted);
  }
  .tile .v {
    margin-top: 4px;
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 25px;
    font-weight: 600;
    line-height: 1.1;
    letter-spacing: -0.02em;
  }
  .tile .v small,
  .figrow .v small {
    font-size: 0.52em;
    font-weight: 500;
    letter-spacing: 0;
    margin-left: 4px;
    color: var(--ss-muted);
  }
  .tile .d {
    margin-top: 3px;
    font-size: 12px;
    color: var(--ss-muted);
  }
  .figrow {
    display: grid;
    gap: 8px;
  }
  .figrow .cell {
    padding: 10px 12px;
    border-radius: 12px;
    background: var(--ss-panel);
    border: 1px solid var(--ss-panel-border);
  }
  .figrow .v {
    margin-top: 3px;
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 19px;
    font-weight: 600;
    letter-spacing: -0.02em;
  }
  .v.ok {
    color: var(--ss-ok);
  }
  .v.sun {
    color: var(--ss-sun);
  }
  .v.grid {
    color: var(--ss-grid);
  }

  /* Footer */
  .footer {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 10px;
    padding-top: 13px;
    border-top: 1px solid var(--ss-faint);
    font-size: 13px;
    line-height: 1.45;
    color: var(--ss-muted);
    border-radius: 0;
  }
  .footer svg {
    width: 16px;
    height: 16px;
    margin-top: 2px;
    color: var(--ss-blue-text);
  }
  .footer b {
    font-weight: 600;
    color: var(--ss-text);
  }

  ${sized(`max-width: ${NARROW}px`, "ss-narrow", [
    ["ha-card", "padding:14px"],
    [".hero-rings", "grid-template-columns:minmax(0,1fr);gap:10px"],
    [".dial", "max-width:180px;margin:0 auto"],
    [".legend", "grid-template-columns:repeat(3,minmax(0,1fr))"],
    [
      ".legend .item",
      "grid-template-columns:minmax(0,1fr);gap:2px;justify-items:center;text-align:center;padding:4px 0",
    ],
    [".legend .name", "font-size:11.5px"],
    [".gauge", "max-width:190px"],
    [".big", "font-size:38px"],
    [".tiles", "grid-template-columns:minmax(0,1fr)"],
    [".tile .v", "font-size:22px"],
    [".figrow .cell", "padding:8px 9px"],
    [".figrow .v", "font-size:16px"],
    [".prow", "gap:8px"],
  ])}

  /* No motion: the option of the card, or the browser asks for less. */
  :host(.ss-still) * {
    animation: none !important;
    transition: none !important;
  }
  @media (prefers-reduced-motion: reduce) {
    * {
      animation: none !important;
      transition: none !important;
    }
  }
`;
