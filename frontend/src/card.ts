/** The SolarSplit card: how well the surplus is used, in the sections the user picks. */

import { LitElement, html, nothing, type PropertyValues, type TemplateResult } from "lit";

import { drawable, resolve, type Resolved } from "./config";
import { fetchDay } from "./data";
import { profileLanguage, resolveLanguage, t } from "./i18n";
import { buildModel } from "./model";
import { RENDERERS, type Context } from "./sections";
import { NARROW, cardStyles } from "./styles";
import type { CardConfig, DayData, HomeAssistant } from "./types";

const RETRY_MS = 30000;
/** The line of the day is asked again this often. */
const REFRESH_MS = 5 * 60000;
/** "12 min ago" moves on by itself. */
const TICK_MS = 30000;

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

  private _loading = false;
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
    const ctx: Context = {
      lang,
      model: buildModel(this.hass, this._day, config.period === "7d" ? "7d" : "today"),
      title: config.title || t(lang, "title"),
      now: Date.now(),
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
