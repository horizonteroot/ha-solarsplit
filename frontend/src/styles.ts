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
    --ss-tip: #0d1730;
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
    --ss-tip: var(--ha-card-background, var(--card-background-color, #fff));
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
    display: flex;
    height: 14px;
    border-radius: 7px;
    overflow: hidden;
    background: var(--ss-track);
  }
  .bar i {
    display: block;
    flex: 1 1 0;
    min-width: 3px;
    transition: flex-grow 0.7s cubic-bezier(0.2, 0.7, 0.2, 1);
  }
  .bar i + i {
    margin-left: 2px;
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
  .v.bad {
    color: var(--ss-bad);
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

  /* Hero: curve and number */
  .hero-curve .top {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: start;
    gap: 12px;
    margin-bottom: 10px;
  }
  .gridnow {
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 650;
    line-height: 1.2;
    white-space: nowrap;
    color: var(--ss-muted);
    background: var(--ss-grey-soft);
  }
  .gridnow.in {
    color: var(--ss-grid);
    background: var(--ss-grid-soft);
  }
  .hero-number {
    padding: 8px 0 4px;
    text-align: center;
  }
  .hero-number .big {
    font-size: 68px;
  }
  .hero-number .big.none {
    font-size: 40px;
  }
  .hero-number .compare {
    margin-top: 8px;
  }

  /* The line of the day: curve and strip */
  .plot {
    position: relative;
    border-radius: 8px;
    cursor: crosshair;
    touch-action: pan-y;
    -webkit-tap-highlight-color: transparent;
  }
  .plot:focus {
    outline: none;
  }
  .plot:focus-visible {
    outline: 2px solid var(--ss-blue-2);
    outline-offset: 3px;
  }
  .plot.curve {
    height: 150px;
  }
  .plot.curve.small {
    height: 92px;
  }
  .plot svg {
    display: block;
    width: 100%;
    height: 100%;
    animation: ss-reveal 1.3s cubic-bezier(0.3, 0.6, 0.3, 1) both;
  }
  @keyframes ss-reveal {
    from {
      -webkit-clip-path: inset(0 100% 0 0);
      clip-path: inset(0 100% 0 0);
    }
    to {
      -webkit-clip-path: inset(0 0 0 0);
      clip-path: inset(0 0 0 0);
    }
  }
  .area {
    stroke: none;
    opacity: 0.92;
  }
  .area.c0 {
    fill: var(--ss-blue);
  }
  .area.c1 {
    fill: var(--ss-blue-2);
  }
  .area.c2 {
    fill: var(--ss-blue-3);
  }
  .area.c3 {
    fill: var(--ss-blue-4);
  }
  .area.spill {
    fill: var(--ss-sun);
    opacity: 0.14;
  }
  .area.avoid {
    fill: var(--ss-sun);
    opacity: 0.2;
  }
  .hatch-ink {
    fill: var(--ss-sun);
  }
  .area.gridc {
    fill: var(--ss-grid);
    opacity: 0.8;
  }
  .limit-band {
    fill: var(--ss-bad);
    opacity: 0.1;
  }
  .area.curtail {
    fill: var(--ss-bad);
    opacity: 0.16;
  }
  .curtail-line {
    fill: none;
    stroke: var(--ss-bad);
    stroke-width: 1.5;
    stroke-dasharray: 5 4;
    stroke-linecap: round;
    vector-effect: non-scaling-stroke;
  }
  .axis {
    fill: none;
    stroke: var(--ss-muted);
    stroke-width: 1;
    opacity: 0.45;
    vector-effect: non-scaling-stroke;
  }
  .surplus {
    fill: none;
    stroke: var(--ss-sun);
    stroke-width: 2;
    stroke-linejoin: round;
    stroke-linecap: round;
    vector-effect: non-scaling-stroke;
  }
  .plot.strip {
    height: 26px;
    margin-top: 16px;
  }
  .strip-bar {
    position: absolute;
    left: 0;
    right: 0;
    top: 4px;
    bottom: 4px;
    border-radius: 7px;
    overflow: hidden;
    background: var(--ss-track);
  }
  .strip-bar i {
    display: block;
    position: absolute;
  }
  .hatch {
    background: repeating-linear-gradient(
      135deg,
      var(--ss-sun) 0,
      var(--ss-sun) 2px,
      var(--ss-sun-soft) 2px,
      var(--ss-sun-soft) 5px
    );
  }
  .gridc {
    background: var(--ss-grid);
  }
  .spill {
    background: var(--ss-sun);
    opacity: 0.3;
  }
  .sunline {
    background: var(--ss-sun);
  }
  .strip-bar i.limit-band {
    background: var(--ss-bad-soft);
    box-shadow: inset 0 3px 0 var(--ss-bad);
    pointer-events: none;
  }
  .limited {
    background: var(--ss-bad-soft);
    box-shadow: inset 0 0 0 1px var(--ss-bad);
  }
  .curtail {
    background: var(--ss-bad);
    opacity: 0.55;
  }
  .now {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 0;
    border-left: 1.5px dashed var(--ss-text);
    opacity: 0.85;
    pointer-events: none;
  }
  .now span {
    position: absolute;
    top: -1px;
    left: 5px;
    font-size: 10.5px;
    font-weight: 650;
    line-height: 1;
    white-space: nowrap;
  }
  .now.flip span {
    left: auto;
    right: 5px;
  }
  .plot.strip .now span {
    top: -14px;
    left: 0;
    transform: translateX(-50%);
  }
  .plot.strip .now.flip span {
    right: 0;
    transform: none;
  }
  .cursor {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 0;
    border-left: 1px solid var(--ss-text);
    pointer-events: none;
  }
  .tip {
    position: absolute;
    top: 6px;
    z-index: 2;
    box-sizing: border-box;
    min-width: 168px;
    max-width: 230px;
    padding: 8px 10px;
    border-radius: 10px;
    font-size: 12px;
    line-height: 1.3;
    color: var(--ss-text);
    background: var(--ss-tip);
    border: 1px solid var(--ss-panel-border);
    box-shadow: 0 6px 22px rgba(0, 0, 0, 0.35);
    pointer-events: none;
    visibility: hidden;
    opacity: 0;
    transform: translateX(10px);
    transition: opacity 0.15s;
  }
  .tip.left {
    transform: translateX(-100%) translateX(-10px);
  }
  .tip.shown {
    visibility: visible;
    opacity: 1;
  }
  .plot.strip .tip {
    top: auto;
    bottom: 34px;
  }
  .tip b {
    font-family: var(--ss-figures);
    font-weight: 600;
  }
  .trow {
    display: grid;
    grid-template-columns: 8px minmax(0, 1fr) auto;
    align-items: center;
    gap: 7px;
    margin-top: 4px;
  }
  .trow i {
    display: block;
    width: 8px;
    height: 8px;
    border-radius: 2px;
  }
  .trow span {
    color: var(--ss-muted);
  }
  .trow .w {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    color: var(--ss-text);
    white-space: nowrap;
  }
  .hours {
    position: relative;
    height: 15px;
    margin-top: 5px;
    font-size: 10.5px;
    color: var(--ss-muted);
  }
  .hours span {
    position: absolute;
    top: 0;
    white-space: nowrap;
    transform: translateX(-50%);
  }
  .hours span.first {
    transform: none;
  }
  .hours span.last {
    transform: translateX(-100%);
  }
  .chart-keys .key {
    grid-template-columns: auto auto;
    margin: 6px 14px 0 0;
    font-size: 12px;
    color: var(--ss-muted);
  }
  .dot.sq {
    border-radius: 3px;
  }
  .timeline .cap {
    margin-bottom: 4px;
  }

  /* Surplus now: flow */
  .flow {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    margin: -6px 0 0 -6px;
  }
  .node {
    display: inline-grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 7px;
    box-sizing: border-box;
    max-width: calc(100% - 6px);
    min-height: 36px;
    margin: 6px 0 0 6px;
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 13px;
    background: var(--ss-panel);
    border: 1px solid var(--ss-panel-border);
  }
  .node b {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-weight: 600;
    white-space: nowrap;
  }
  .node.source {
    color: var(--ss-text);
    background: var(--ss-sun-soft);
    border-color: transparent;
  }
  .node.source svg {
    display: block;
    width: 17px;
    height: 17px;
    color: var(--ss-sun);
  }
  .node.left {
    border-style: dashed;
  }
  /* The arrow goes with what it points at when the line wraps. */
  .hop {
    display: inline-flex;
    align-items: center;
    max-width: 100%;
  }
  .hop .node {
    flex: 0 1 auto;
    min-width: 0;
  }
  .arrow {
    display: block;
    flex: none;
    margin: 6px 0 0 6px;
    color: var(--ss-muted);
  }
  .arrow svg {
    display: block;
    width: 16px;
    height: 16px;
    animation: ss-nudge 1.8s ease-in-out infinite;
  }
  @keyframes ss-nudge {
    0%,
    100% {
      transform: translateX(-1px);
      opacity: 0.55;
    }
    50% {
      transform: translateX(2px);
      opacity: 1;
    }
  }
  .split-flow .empty {
    margin-top: 8px;
  }

  /* Loads: rings */
  .loads-rings {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(86px, 1fr));
    gap: 8px;
  }
  .lring {
    min-width: 0;
    padding: 6px 2px;
    text-align: center;
  }
  .lring-dial {
    position: relative;
    width: 64px;
    height: 64px;
    margin: 0 auto 6px;
  }
  .lring-dial svg {
    display: block;
    width: 100%;
    height: 100%;
  }
  .pct {
    position: absolute;
    left: 0;
    right: 0;
    top: 50%;
    transform: translateY(-50%);
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 15px;
    font-weight: 600;
    line-height: 1;
  }
  .lring .name {
    font-size: 13px;
    font-weight: 600;
  }
  .lring .goal {
    margin-top: 1px;
    font-size: 12px;
    text-align: center;
    white-space: normal;
    color: var(--ss-muted);
  }
  .lring .goal.met {
    color: var(--ss-ok);
  }
  .lring .goal em {
    display: block;
    margin: 0;
  }
  .ring.bad {
    stroke: var(--ss-bad);
  }

  /* Figures: inline */
  .figinline {
    display: grid;
    text-align: center;
  }
  .figinline .cell {
    padding: 2px 6px;
    border-left: 1px solid var(--ss-faint);
    border-radius: 0;
  }
  .figinline .cell:first-child {
    border-left: 0;
  }
  .figinline .v {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 22px;
    font-weight: 600;
    letter-spacing: -0.02em;
  }
  .figinline .v small {
    font-size: 0.52em;
    font-weight: 500;
    letter-spacing: 0;
    margin-left: 4px;
    color: var(--ss-muted);
  }
  .figinline .k {
    margin-top: 2px;
  }

  /* Motion: the card comes in, the rings and the gauge are drawn, and a load
     that has just changed is marked for a moment. */
  .sections > * {
    animation: ss-in 0.55s cubic-bezier(0.2, 0.7, 0.2, 1) both;
  }
  .sections > *:nth-child(2) {
    animation-delay: 0.05s;
  }
  .sections > *:nth-child(3) {
    animation-delay: 0.1s;
  }
  .sections > *:nth-child(4) {
    animation-delay: 0.15s;
  }
  .sections > *:nth-child(5) {
    animation-delay: 0.2s;
  }
  .sections > *:nth-child(6) {
    animation-delay: 0.25s;
  }
  .sections > *:nth-child(7) {
    animation-delay: 0.3s;
  }
  @keyframes ss-in {
    from {
      opacity: 0;
      transform: translateY(8px);
    }
    to {
      opacity: 1;
      transform: none;
    }
  }
  .ring,
  .gauge-value {
    animation: ss-draw 1.1s cubic-bezier(0.2, 0.7, 0.2, 1) both;
  }
  @keyframes ss-draw {
    from {
      stroke-dasharray: 0 999;
    }
  }
  .pulse {
    animation: ss-flash 1.5s ease-out 2;
  }
  @keyframes ss-flash {
    0% {
      background-color: var(--ss-blue-soft);
      box-shadow: 0 0 0 0 rgba(61, 139, 255, 0.55);
    }
    100% {
      box-shadow: 0 0 0 9px rgba(61, 139, 255, 0);
    }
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
    [".hero-curve .top", "grid-template-columns:minmax(0,1fr)"],
    [".gridnow", "justify-self:start"],
    [".plot.curve", "height:128px"],
    [".hero-number .big", "font-size:56px"],
    [".figinline .v", "font-size:18px"],
    [".figinline .cell", "padding:2px 3px"],
    [".tip", "min-width:150px"],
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
