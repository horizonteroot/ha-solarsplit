/** The SolarSplit card: how well the surplus is used, in the sections the user picks. */

import { LitElement, html, nothing, type PropertyValues, type TemplateResult } from "lit";

import { drawable, resolve, type Resolved } from "./config";
import { fetchDay } from "./data";
import type { Context, Probe } from "./context";
import { hour12, profileLanguage, resolveLanguage, t } from "./i18n";
import { buildLine } from "./line";
import { buildModel, type Model } from "./model";
import { RENDERERS } from "./sections";
import { NARROW, cardStyles } from "./styles";
import type { CardConfig, DayData, HomeAssistant } from "./types";

const RETRY_MS = 30000;
/** The line of the day is asked again this often. */
const REFRESH_MS = 5 * 60000;
/** "12 min ago" moves on by itself. */
const TICK_MS = 30000;
/** How long a load that has just changed is marked. */
const PULSE_MS = 3200;

const CONTAINER_QUERIES =
  typeof CSS !== "undefined" &&
  typeof CSS.supports === "function" &&
  CSS.supports("container-type", "inline-size");

export class SolarSplitCard extends LitElement {
  static properties = {
    hass: { attribute: false },
    _config: { state: true },
    _day: { state: true },
    _failed: { state: true },
    _tick: { state: true },
    _probe: { state: true },
  };

  static styles = cardStyles;

  hass?: HomeAssistant;
  /** How often the line of the day is asked again, in ms. */
  refreshMs = REFRESH_MS;
  protected _config?: CardConfig;
  protected _resolved?: Resolved;
  protected _day?: DayData;
  protected _failed = false;
  protected _tick = 0;
  /** The time of a chart being read with the pointer or the keyboard. */
  protected _probe: Probe | null = null;

  private _loading = false;
  /** State of every load at the last drawing, and when each one changed. */
  private _states?: Record<string, string>;
  private _changed: Record<string, number> = {};
  private _loadedEntry?: string | null;
  private _retryAt = 0;
  private _sizer?: ResizeObserver;
  private _lastError?: string;
  private _refresh?: number;
  private _ticker?: number;

  static getConfigElement(): HTMLElement {
    return document.createElement("solarsplit-card-editor");
  }

  static getStubConfig(): Partial<CardConfig> {
    return {};
  }

  /** Never throws for a key it does not know: the editor reports it instead. */
  setConfig(config: CardConfig): void {
    if (!config || typeof config !== "object") throw new Error("Invalid configuration");
    this._config = { ...config };
    this._resolved = resolve(this._config);
  }

  getCardSize(): number {
    return 8;
  }

  getGridOptions(): Record<string, number | string> {
    return { columns: 12, min_columns: 6, rows: "auto", min_rows: 3 };
  }

  private get _lang(): string {
    return resolveLanguage(this.hass, this._config ? this._config.language : undefined);
  }

  connectedCallback(): void {
    super.connectedCallback();
    // Without container queries the card measures itself and says so with a
    // class that the styles understand.
    if (!CONTAINER_QUERIES && "ResizeObserver" in window && !this._sizer) {
      this._sizer = new ResizeObserver((entries) => {
        const width = entries[0].contentRect.width;
        if (width) this.classList.toggle("ss-narrow", width <= NARROW);
      });
      this._sizer.observe(this);
    }
    this._refresh = window.setInterval(() => this._load(true), this.refreshMs);
    this._ticker = window.setInterval(() => (this._tick += 1), TICK_MS);
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    if (this._sizer) {
      this._sizer.disconnect();
      this._sizer = undefined;
    }
    window.clearInterval(this._refresh);
    window.clearInterval(this._ticker);
  }

  protected willUpdate(changed: PropertyValues): void {
    if (changed.has("_config")) {
      const config = this._config;
      const theme = config && config.theme === "auto" ? "auto" : "glass";
      if (this.getAttribute("theme") !== theme) this.setAttribute("theme", theme);
      this.classList.toggle("ss-still", Boolean(config && config.animations === false));
    }
    this._load(false);
  }

  protected shouldUpdate(changed: PropertyValues): boolean {
    const dark = Boolean(this.hass && this.hass.themes && this.hass.themes.darkMode === true);
    if (this.hasAttribute("dark") !== dark) this.toggleAttribute("dark", dark);
    if (changed.size > 1 || !changed.has("hass")) return true;
    const previous = changed.get("hass") as HomeAssistant | undefined;
    if (!previous || !this.hass || !this._day) return true;
    const option = this._config ? this._config.language : undefined;
    if (
      resolveLanguage(previous, option) !== resolveLanguage(this.hass, option) ||
      profileLanguage(previous) !== profileLanguage(this.hass)
    ) {
      return true;
    }
    const ids: string[] = Object.values(this._day.entities);
    for (const load of this._day.managed_loads || []) ids.push(...Object.values(load.entities));
    for (const id of ids) {
      if (previous.states[id] !== this.hass.states[id]) return true;
    }
    return false;
  }

  /** Ask for the day: at the start, when the entry changes, and every five minutes. */
  private _load(again: boolean): void {
    if (!this.hass || !this._config || this._loading) return;
    const wanted = this._config.entry_id || null;
    if (!again) {
      if (this._day && this._loadedEntry === wanted) return;
      if (this._failed && this._loadedEntry === wanted && Date.now() < this._retryAt) return;
    }
    this._loading = true;
    this._loadedEntry = wanted;
    fetchDay(this.hass, wanted || undefined)
      .then((day) => {
        this._day = day;
        this._failed = false;
      })
      .catch(() => {
        // A refresh that fails keeps what the card already shows.
        if (again && this._day) return;
        this._day = undefined;
        this._failed = true;
        this._retryAt = Date.now() + RETRY_MS;
        window.setTimeout(() => this.requestUpdate(), RETRY_MS + 100);
      })
      .then(() => {
        this._loading = false;
      });
  }

  private _setProbe = (probe: Probe | null): void => {
    const current = this._probe;
    if (probe === current) return;
    if (probe && current && probe.key === current.key && probe.index === current.index) return;
    this._probe = probe;
  };

  /**
   * The loads whose state changed since the last drawing, marked for a
   * moment. Nothing is marked at the first drawing.
   */
  private _pulsing(model: Model): Set<string> {
    const now = Date.now();
    const states: Record<string, string> = {};
    for (const load of model.loads) states[load.id] = `${load.state}/${load.running}`;
    const before = this._states;
    this._states = states;
    if (before) {
      for (const id of Object.keys(states)) {
        // A state that was unknown has not changed: it has arrived.
        if (before[id] === undefined || before[id] === states[id]) continue;
        if (before[id].indexOf("null/") === 0 || states[id].indexOf("null/") === 0) continue;
        this._changed[id] = now;
        window.setTimeout(() => this.requestUpdate(), PULSE_MS + 50);
      }
    }
    const pulsing = new Set<string>();
    for (const id of Object.keys(this._changed)) {
      if (now - this._changed[id] < PULSE_MS) pulsing.add(id);
      else delete this._changed[id];
    }
    return pulsing;
  }

  private _open = (entityId?: string): void => {
    if (!entityId) return;
    this.dispatchEvent(
      new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }),
    );
  };

  /** Never an empty space: what cannot be drawn is said inside the card and in the console. */
  protected render(): TemplateResult {
    try {
      const result = this._renderCard();
      this._lastError = undefined;
      return result;
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      if (detail !== this._lastError) {
        this._lastError = detail;
        console.error("SolarSplit: the card could not be drawn", error);
      }
      return html`<ha-card>
        <div class="message">
          <b>${t(this._lang, "render_error")}</b>
          <code>${detail}</code>
        </div>
      </ha-card>`;
    }
  }

  private _renderCard(): TemplateResult {
    const lang = this._lang;
    const config = this._config;
    if (!this.hass || !config || !this._resolved) return html``;
    if (!this._day) {
      return html`<ha-card>
        <div class="message">
          ${this._failed
            ? html`<b>${t(lang, "error")}</b>${t(lang, "error_hint")}`
            : t(lang, "loading")}
        </div>
      </ha-card>`;
    }
    const model = buildModel(this.hass, this._day, config.period === "7d" ? "7d" : "today");
    const now = Date.now();
    const line = buildLine(
      this._day,
      now,
      model.loads.map((load) => load.id),
    );
    // A day that was asked again may have fewer buckets than the one being read.
    const probe = this._probe && line && this._probe.index < line.buckets.length ? this._probe : null;
    const ctx: Context = {
      lang,
      model,
      title: config.title || t(lang, "title"),
      now,
      line,
      hour12: hour12(this.hass, lang),
      probe,
      setProbe: this._setProbe,
      pulsing: this._pulsing(model),
      open: this._open,
    };
    const drawn = this._resolved.sections
      .filter(drawable)
      .map((section) => RENDERERS[section.type][section.style](ctx, section))
      .filter((result) => result !== nothing);
    return html`<ha-card>
      ${drawn.length
        ? html`<div class="sections">${drawn}</div>`
        : html`<div class="message">${t(lang, "nothing")}</div>`}
    </ha-card>`;
  }
}
