/** What every section draws from, and the block that opens an entity. */

import { html, nothing, type TemplateResult } from "lit";

import type { Line } from "./line";
import type { Model } from "./model";
import type { SectionConfig } from "./types";

/** The time of a chart the pointer or the keyboard is on. */
export interface Probe {
  /** The section that holds the chart: `hero` or `timeline`. */
  key: string;
  /** Index of the bucket of the line. */
  index: number;
}

export interface Context {
  lang: string;
  model: Model;
  title: string;
  /** Now, in ms. */
  now: number;
  /** The line of the day; null when nothing was measured in the hours it draws. */
  line: Line | null;
  /** Hours with AM and PM. */
  hour12: boolean;
  probe: Probe | null;
  setProbe: (probe: Probe | null) => void;
  /** IDs of the loads whose state has just changed. */
  pulsing: Set<string>;
  /** Open the more-info dialog of an entity. */
  open: (entityId?: string) => void;
}

export type Drawn = TemplateResult | typeof nothing;
export type Renderer = (ctx: Context, section: SectionConfig) => Drawn;

/** Enter and space press an element that stands in for a button. */
export function activate(event: KeyboardEvent): void {
  if (event.key !== "Enter" && event.key !== " ") return;
  event.preventDefault();
  (event.currentTarget as HTMLElement).click();
}

/** A block that opens an entity when it has one; a plain block otherwise. */
export function tap(
  ctx: Context,
  entity: string | undefined,
  classes: string,
  name: string,
  content: TemplateResult,
): TemplateResult {
  if (!entity) return html`<div class=${classes}>${content}</div>`;
  return html`<div
    class=${classes}
    role="button"
    tabindex="0"
    aria-label=${name}
    @click=${() => ctx.open(entity)}
    @keydown=${activate}
  >
    ${content}
  </div>`;
}
