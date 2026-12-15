/** Visual editor of the card: preset, sections in order, the style of each, and the appearance. */

import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { repeat } from "lit/directives/repeat.js";

import {
  DEFAULTS,
  FIGURES,
  LANGUAGES,
  METRICS,
  PERIODS,
  PRESETS,
  PRESET_NAMES,
  READY,
  STYLES,
  THEMES,
  compose,
  figuresOf,
  presetReady,
  resolve,
  type Resolved,
} from "./config";
import { fetchDay, fetchEntries } from "./data";
import { resolveLanguage, t, type TextKey } from "./i18n";
import { THUMBS } from "./thumbs";
import type {
  DayData,
  EntryInfo,
  FigureKey,
  HomeAssistant,
  Metric,
  Preset,
  SectionConfig,
  SectionType,
} from "./types";

type AnyConfig = Record<string, any>;

const ICONS = {
  grip: html`<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <circle cx="9" cy="6" r="1.7"></circle>
    <circle cx="15" cy="6" r="1.7"></circle>
    <circle cx="9" cy="12" r="1.7"></circle>
    <circle cx="15" cy="12" r="1.7"></circle>
    <circle cx="9" cy="18" r="1.7"></circle>
    <circle cx="15" cy="18" r="1.7"></circle>
  </svg>`,
  hide: html`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
    <path d="M3 3l18 18M10.6 6.2A9.6 9.6 0 0 1 12 6c5 0 8.5 4 9.5 6a13 13 0 0 1-2.6 3.4M6.4 7.6A13 13 0 0 0 2.5 12c1 2 4.5 6 9.5 6a9.6 9.6 0 0 0 3.6-.700"></path>
    <path d="M9.9 10a3 3 0 0 0 4.1 4.1"></path>
  </svg>`,
  chevron: html`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M6 9l6 6 6-6"></path>
  </svg>`,
};

export class SolarSplitCardEditor extends LitElement {
  static properties = {
    hass: { attribute: false },
    _config: { state: true },
    _entries: { state: true },
    _day: { state: true },
    _open: { state: true },
    _dragging: { state: true },
    _order: { state: true },
  };

  hass?: HomeAssistant;
  protected _config: AnyConfig = {};
  protected _entries?: EntryInfo[];
  protected _day?: DayData;
  /** Section whose options are unfolded. */
  protected _open: SectionType | null = null;
  protected _dragging: SectionType | null = null;
  /** Order of the shown sections while one is dragged. */
  protected _order: SectionType[] | null = null;

  private _asked = false;
  private _askedEntry?: string | null;

  setConfig(config: AnyConfig): void {
    this._config = { ...config };
  }

  protected willUpdate(): void {
    if (!this.hass) return;
    if (!this._asked) {
      this._asked = true;
      fetchEntries(this.hass)
        .then((entries) => (this._entries = entries))
        .catch(() => (this._entries = []));
    }
    // The loads of the entry, for the option of the loads section.
    const entry = this._config.entry_id || null;
    if (this._askedEntry !== entry) {
      this._askedEntry = entry;
      fetchDay(this.hass, entry || undefined)
        .then((day) => (this._day = day))
        .catch(() => (this._day = undefined));
    }
  }

  /** The editor speaks the language of the card it edits. */
  private get _lang(): string {
    return resolveLanguage(this.hass, this._config.language);
  }

  private get _resolved(): Resolved {
    return resolve(this._config);
  }

  private _emit(config: AnyConfig): void {
    this._config = config;
    this.dispatchEvent(
      new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }),
    );
  }

  private _set(key: string, value: unknown): void {
    const config: AnyConfig = { ...this._config };
    // The defaults are left out: the YAML stays short.
    if (value === "" || value === undefined || value === null || value === DEFAULTS[key]) {
      delete config[key];
    } else config[key] = value;
    this._emit(config);
  }

  /** Save the sections. Any change to those of a preset makes it custom, keeping everything. */
  private _saveSections(sections: SectionConfig[], preset: Preset = this._resolved.preset): void {
    this._emit(compose(this._config, preset, sections));
  }

  private _pickPreset(preset: Preset): void {
    if (!presetReady(preset)) return;
    const sections =
      preset === "custom" ? this._resolved.sections : PRESETS[preset].map((section) => ({ ...section }));
    this._emit(compose(this._config, preset, sections));
  }

  private _change(type: SectionType, change: (section: SectionConfig) => void): void {
    const sections = this._resolved.sections.map((section) => ({ ...section }));
    const section = sections.find((item) => item.type === type);
    if (!section) return;
    change(section);
    this._saveSections(sections);
  }

  private _hide(type: SectionType): void {
    if (this._open === type) this._open = null;
    this._change(type, (section) => (section.hidden = true));
  }

  /** A hidden section comes back at the end of the shown ones. */
  private _add(type: SectionType): void {
    const sections = this._resolved.sections.map((section) => ({ ...section }));
    const section = sections.find((item) => item.type === type);
    if (!section) return;
    delete section.hidden;
    if (!READY[type].includes(section.style)) section.style = READY[type][0] || section.style;
    const rest = sections.filter((item) => item !== section);
    const shown = rest.filter((item) => !item.hidden);
    this._saveSections([...shown, section, ...rest.filter((item) => item.hidden)]);
  }

  private _reorder(order: SectionType[]): void {
    const sections = this._resolved.sections;
    const byType = (type: SectionType): SectionConfig => sections.find((item) => item.type === type)!;
    this._saveSections([...order.map(byType), ...sections.filter((item) => item.hidden)]);
  }

  private _shownOrder(): SectionType[] {
    return this._resolved.sections.filter((section) => !section.hidden).map((section) => section.type);
  }

  /** The arrow keys on the handle move the section one place. */
  private _handleKey(event: KeyboardEvent, type: SectionType): void {
    const step = event.key === "ArrowUp" ? -1 : event.key === "ArrowDown" ? 1 : 0;
    if (!step) return;
    event.preventDefault();
    const order = this._shownOrder();
    const from = order.indexOf(type);
    const to = from + step;
    if (from < 0 || to < 0 || to >= order.length) return;
    order.splice(to, 0, order.splice(from, 1)[0]);
    this._reorder(order);
  }

  private _dragStart(event: PointerEvent, type: SectionType): void {
    if (event.pointerType === "mouse" && event.button !== 0) return;
    event.preventDefault();
    this._dragStop();
    this._dragging = type;
    this._order = this._shownOrder();
    // Followed on the window: the row is moved in the page while it is
    // dragged, and a moved element loses the pointer it had captured.
    window.addEventListener("pointermove", this._dragMove);
    window.addEventListener("pointerup", this._dragEnd);
    window.addEventListener("pointercancel", this._dragEnd);
  }

  private _dragStop(): void {
    window.removeEventListener("pointermove", this._dragMove);
    window.removeEventListener("pointerup", this._dragEnd);
    window.removeEventListener("pointercancel", this._dragEnd);
  }

  private _dragMove = (event: PointerEvent): void => {
    if (!this._dragging || !this._order) return;
    const rows = Array.from(this.renderRoot.querySelectorAll<HTMLElement>(".row"));
    // The place of the pointer among the rows, by their middles.
    let index = rows.length - 1;
    for (let i = 0; i < rows.length; i += 1) {
      const box = rows[i].getBoundingClientRect();
      if (event.clientY < box.top + box.height / 2) {
        index = i;
        break;
      }
    }
    const from = this._order.indexOf(this._dragging);
    if (from < 0 || from === index) return;
    const order = [...this._order];
    order.splice(index, 0, order.splice(from, 1)[0]);
    this._order = order;
  };

  private _dragEnd = (): void => {
    this._dragStop();
    const order = this._order;
    const changed = order && order.join() !== this._shownOrder().join();
    this._dragging = null;
    this._order = null;
    if (order && changed) this._reorder(order);
  };

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this._dragStop();
    this._dragging = null;
    this._order = null;
  }

  // ------------------------------------------------------------------
  // Pieces
  // ------------------------------------------------------------------

  private _entrySelector(): TemplateResult {
    const lang = this._lang;
    const name = t(lang, "ed_entry");
    if (customElements.get("ha-selector")) {
      return html`<ha-selector
        .hass=${this.hass}
        .selector=${{ config_entry: { integration: "solarsplit" } }}
        .value=${this._config.entry_id}
        .label=${name}
        .required=${false}
        @value-changed=${(event: CustomEvent) => {
          event.stopPropagation();
          this._set("entry_id", event.detail.value);
        }}
      ></ha-selector>`;
    }
    const entries = this._entries || [];
    return html`<label class="field">
      <span>${name}</span>
      <select
        data-key="entry_id"
        @change=${(event: Event) => this._set("entry_id", (event.target as HTMLSelectElement).value)}
      >
        <option value="" ?selected=${!this._config.entry_id}>
          ${entries.length === 1 ? `${entries[0].title} ${t(lang, "ed_only_entry")}` : "—"}
        </option>
        ${entries.map(
          (entry) =>
            html`<option value=${entry.entry_id} ?selected=${entry.entry_id === this._config.entry_id}>
              ${entry.title}
            </option>`,
        )}
      </select>
    </label>`;
  }

  /** A button of a group of choices. Its content sits in a span: old browsers do not lay out a button as a grid. */
  private _choice(
    key: string,
    name: string,
    pressed: boolean,
    pick: () => void,
    options: { thumb?: TemplateResult; soon?: boolean } = {},
  ): TemplateResult {
    const lang = this._lang;
    return html`<button
      type="button"
      class="choice ${pressed ? "on" : ""} ${options.thumb ? "pic" : ""}"
      data-choice=${key}
      aria-pressed=${pressed ? "true" : "false"}
      aria-label=${options.soon ? `${name} (${t(lang, "ed_soon")})` : name}
      ?disabled=${options.soon === true}
      @click=${pick}
    >
      <span class="in">
        ${options.thumb || nothing}
        <span class="txt">${name}</span>
        ${options.soon ? html`<span class="soon">${t(lang, "ed_soon")}</span>` : nothing}
      </span>
    </button>`;
  }

  private _summary(section: SectionConfig): string {
    const lang = this._lang;
    const style = t(lang, `style_${section.style}` as TextKey);
    if (!READY[section.type].includes(section.style)) return `${style} · ${t(lang, "ed_soon")}`;
    if (section.type === "hero") {
      return `${style} · ${t(lang, `metric_${section.metric || "day_score"}` as TextKey)}`;
    }
    if (section.type === "figures") {
      return `${style} · ${t(lang, "ed_count", { count: figuresOf(section).length, total: FIGURES.length })}`;
    }
    if (section.type === "loads" && section.loads) {
      const total = this._day && this._day.managed_loads ? this._day.managed_loads.length : section.loads.length;
      return `${style} · ${t(lang, "ed_count", { count: section.loads.length, total })}`;
    }
    return style;
  }

  private _options(section: SectionConfig): TemplateResult {
    const lang = this._lang;
    const type = section.type;
    const hero = this._resolved.sections.find((item) => item.type === "hero");
    return html`<div class="body">
      <div class="label">${t(lang, "ed_style")}</div>
      <div class="choices styles" role="group" aria-label=${t(lang, "ed_style")}>
        ${STYLES[type].map((style) => {
          // The curve is drawn once: with the curve as hero, the timeline does not offer it.
          if (type === "timeline" && style === "curve" && hero && hero.style === "curve" && !hero.hidden) {
            return nothing;
          }
          return this._choice(
            `${type}.${style}`,
            t(lang, `style_${style}` as TextKey),
            section.style === style,
            () => this._change(type, (item) => (item.style = style)),
            { thumb: THUMBS[`${type}.${style}`], soon: !READY[type].includes(style) },
          );
        })}
      </div>
      ${type === "hero"
        ? html`<div class="label">${t(lang, "ed_metric")}</div>
            <div class="choices" role="group" aria-label=${t(lang, "ed_metric")}>
              ${METRICS.map((metric: Metric) =>
                this._choice(
                  `metric.${metric}`,
                  t(lang, `metric_${metric}` as TextKey),
                  (section.metric || "day_score") === metric,
                  () => this._change(type, (item) => (item.metric = metric)),
                ),
              )}
            </div>`
        : nothing}
      ${type === "loads" ? this._loadOptions(section) : nothing}
      ${type === "figures" ? this._figureOptions(section) : nothing}
    </div>`;
  }

  private _loadOptions(section: SectionConfig): TemplateResult {
    const lang = this._lang;
    const loads = (this._day && this._day.managed_loads) || [];
    const wanted = section.loads;
    const toggle = (id: string, name: string): void =>
      this._change("loads", (item) => {
        const current = (item.loads || []).filter((entry) => entry !== id && entry !== name);
        const had = (item.loads || []).length !== current.length;
        if (!had) current.push(id);
        // With none picked the section goes back to all of them.
        if (current.length) item.loads = current;
        else delete item.loads;
      });
    return html`<div class="label">${t(lang, "ed_loads")}</div>
      <div class="choices" role="group" aria-label=${t(lang, "ed_loads")}>
        ${this._choice("loads.all", t(lang, "ed_loads_all"), !wanted, () =>
          this._change("loads", (item) => delete item.loads),
        )}
        ${loads.map((load) =>
          this._choice(
            `loads.${load.name}`,
            load.name,
            Boolean(wanted && (wanted.includes(load.id) || wanted.includes(load.name))),
            () => toggle(load.id, load.name),
          ),
        )}
      </div>
      ${loads.length ? nothing : html`<p class="hint">${t(lang, "ed_loads_none")}</p>`}`;
  }

  private _figureOptions(section: SectionConfig): TemplateResult {
    const lang = this._lang;
    const current = figuresOf(section);
    const toggle = (key: FigureKey): void =>
      this._change("figures", (item) => {
        const list = figuresOf(item);
        const next = list.includes(key) ? list.filter((entry) => entry !== key) : [...list, key];
        // The last one stays: a section without figures draws nothing.
        if (next.length) item.figures = next;
      });
    return html`<div class="label">${t(lang, "ed_figures")}</div>
      <div class="choices" role="group" aria-label=${t(lang, "ed_figures")}>
        ${FIGURES.map((key) =>
          this._choice(`figures.${key}`, t(lang, `figure_${key}` as TextKey), current.includes(key), () =>
            toggle(key),
          ),
        )}
      </div>`;
  }

  private _row(section: SectionConfig): TemplateResult {
    const lang = this._lang;
    const type = section.type;
    const name = t(lang, `section_${type}` as TextKey);
    const open = this._open === type;
    const toggle = (): void => {
      this._open = open ? null : type;
    };
    return html`<div
      class="row ${open ? "open" : ""} ${this._dragging === type ? "dragging" : ""}"
      role="listitem"
      data-section=${type}
    >
      <div class="line">
        <button
          type="button"
          class="icon handle"
          aria-label=${t(lang, "ed_move", { name })}
          title=${t(lang, "ed_move", { name })}
          @pointerdown=${(event: PointerEvent) => this._dragStart(event, type)}
          @keydown=${(event: KeyboardEvent) => this._handleKey(event, type)}
        >
          <span class="in">${ICONS.grip}</span>
        </button>
        <div class="what" @click=${toggle}>
          <div class="name">${name}</div>
          <div class="sum" data-summary=${type}>${this._summary(section)}</div>
        </div>
        <button
          type="button"
          class="icon hide"
          aria-label=${t(lang, "ed_hide", { name })}
          title=${t(lang, "ed_hide", { name })}
          @click=${() => this._hide(type)}
        >
          <span class="in">${ICONS.hide}</span>
        </button>
        <button
          type="button"
          class="icon expand"
          aria-expanded=${open ? "true" : "false"}
          aria-label=${t(lang, open ? "ed_collapse" : "ed_expand", { name })}
          title=${t(lang, open ? "ed_collapse" : "ed_expand", { name })}
          @click=${toggle}
        >
          <span class="in">${ICONS.chevron}</span>
        </button>
      </div>
      ${open ? this._options(section) : nothing}
    </div>`;
  }

  private _segment(key: string, name: TextKey, values: string[]): TemplateResult {
    const lang = this._lang;
    const current = this._config[key] === undefined ? DEFAULTS[key] : this._config[key];
    return html`<div class="label">${t(lang, name)}</div>
      <div class="choices" role="group" aria-label=${t(lang, name)}>
        ${values.map((value) =>
          this._choice(`${key}.${value}`, t(lang, `ed_${key}_${value}` as TextKey), current === value, () =>
            this._set(key, value),
          ),
        )}
      </div>`;
  }

  protected render(): TemplateResult {
    if (!this.hass) return html``;
    const lang = this._lang;
    const config = this._config;
    const resolved = this._resolved;
    const shown = resolved.sections.filter((section) => !section.hidden);
    const ordered = this._order
      ? this._order.map((type) => shown.find((section) => section.type === type)!).filter(Boolean)
      : shown;
    const hidden = resolved.sections.filter((section) => section.hidden);
    const animations = config.animations !== false;
    return html`<div class="form">
      ${this._entrySelector()}
      <label class="field">
        <span>${t(lang, "ed_title")}</span>
        <input
          type="text"
          data-key="title"
          placeholder=${t(lang, "title")}
          .value=${config.title || ""}
          @change=${(event: Event) => this._set("title", (event.target as HTMLInputElement).value.trim())}
        />
      </label>

      <div class="group">
        <div class="label">${t(lang, "ed_preset")}</div>
        <div class="choices presets" role="group" aria-label=${t(lang, "ed_preset")}>
          ${PRESET_NAMES.map((preset) =>
            this._choice(
              `preset.${preset}`,
              t(lang, `ed_preset_${preset}` as TextKey),
              resolved.preset === preset,
              () => this._pickPreset(preset),
              { thumb: THUMBS[`preset.${preset}`], soon: !presetReady(preset) },
            ),
          )}
        </div>
      </div>

      <div class="group">
        <div class="label">${t(lang, "ed_sections")}</div>
        <p class="hint">${t(lang, "ed_sections_hint")}</p>
        <div class="list" role="list">
          ${repeat(
            ordered,
            (section) => section.type,
            (section) => this._row(section),
          )}
        </div>
        ${hidden.length
          ? html`<div class="label minor">${t(lang, "ed_hidden")}</div>
              <div class="choices adds">
                ${hidden.map((section) => {
                  const name = t(lang, `section_${section.type}` as TextKey);
                  const soon = !READY[section.type].length;
                  return html`<button
                    type="button"
                    class="choice add"
                    data-add=${section.type}
                    aria-label=${soon
                      ? `${name} (${t(lang, "ed_soon")})`
                      : t(lang, "ed_add", { name })}
                    ?disabled=${soon}
                    @click=${() => this._add(section.type)}
                  >
                    <span class="in">
                      <span class="txt">+ ${name}</span>
                      ${soon ? html`<span class="soon">${t(lang, "ed_soon")}</span>` : nothing}
                    </span>
                  </button>`;
                })}
              </div>`
          : nothing}
      </div>

      <details class="group appearance">
        <summary>${t(lang, "ed_appearance")}</summary>
        ${this._segment("theme", "ed_theme", THEMES)} ${this._segment("period", "ed_period", PERIODS)}
        ${this._segment("language", "ed_language", LANGUAGES)}
        <div class="label">${t(lang, "ed_animations")}</div>
        <div class="choices" role="group" aria-label=${t(lang, "ed_animations")}>
          ${this._choice("animations.on", t(lang, "ed_on"), animations, () => this._set("animations", true))}
          ${this._choice("animations.off", t(lang, "ed_off"), !animations, () =>
            this._set("animations", false),
          )}
        </div>
      </details>

      ${resolved.warnings.length
        ? html`<div class="warnings" role="status">
            <b>${t(lang, "ed_warnings")}</b>
            <ul>
              ${resolved.warnings.map(
                (warning) =>
                  html`<li data-warning=${warning.code}>
                    ${t(lang, `warn_${warning.code}` as TextKey, { where: warning.where })}
                  </li>`,
              )}
            </ul>
          </div>`
        : nothing}
    </div>`;
  }

  // Every control is a real button of 44 px at least, reachable with the keyboard.
  static styles = css`
    .form {
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 18px;
      color: var(--primary-text-color);
    }
    .field {
      display: grid;
      gap: 6px;
      font-size: 13px;
    }
    .field > span,
    .label,
    .hint {
      color: var(--secondary-text-color);
      font-size: 12px;
    }
    .label {
      margin: 0 0 8px;
      font-weight: 600;
      letter-spacing: 0.02em;
    }
    .label.minor {
      margin-top: 14px;
    }
    .body .label {
      margin-top: 14px;
    }
    .body .label:first-child {
      margin-top: 0;
    }
    .hint {
      margin: -4px 0 10px;
    }
    input[type="text"],
    select {
      font: inherit;
      font-size: 14px;
      color: var(--primary-text-color);
      background: var(--input-fill-color, var(--secondary-background-color, transparent));
      border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.4));
      border-radius: 8px;
      padding: 10px 12px;
      min-height: 44px;
      box-sizing: border-box;
      width: 100%;
    }
    button {
      font: inherit;
      color: inherit;
      margin: 0;
      padding: 0;
      background: none;
      border: 0;
      cursor: pointer;
      -webkit-tap-highlight-color: transparent;
    }
    button:disabled {
      cursor: default;
    }
    input[type="text"]:focus,
    select:focus,
    button:focus {
      outline: 2px solid var(--primary-color, #006fff);
      outline-offset: 1px;
    }
    button:focus:not(:focus-visible) {
      outline: none;
    }
    .choices {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(118px, 1fr));
      gap: 8px;
    }
    .choices.presets {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
    .choice {
      min-height: 44px;
      min-width: 44px;
      box-sizing: border-box;
      border-radius: 10px;
      border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.4));
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.06));
      font-size: 13px;
    }
    .choice .in {
      display: grid;
      justify-items: center;
      align-content: center;
      gap: 4px;
      min-height: 42px;
      padding: 6px 8px;
      box-sizing: border-box;
      text-align: center;
    }
    .choice.pic .in {
      padding: 8px 6px;
    }
    .choice.on {
      border-color: var(--primary-color, #006fff);
      box-shadow: inset 0 0 0 1px var(--primary-color, #006fff);
      background: rgba(0, 111, 255, 0.1);
      font-weight: 600;
    }
    .choice:disabled {
      opacity: 0.55;
    }
    .thumb {
      display: block;
      width: 48px;
      height: 30px;
    }
    .soon {
      font-size: 10.5px;
      font-weight: 600;
      letter-spacing: 0.02em;
      text-transform: uppercase;
      color: var(--secondary-text-color);
    }
    .list {
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 8px;
    }
    .row {
      border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.4));
      border-radius: 12px;
      background: var(--card-background-color, transparent);
    }
    .row.dragging {
      border-color: var(--primary-color, #006fff);
      box-shadow: 0 6px 18px rgba(0, 0, 0, 0.25);
    }
    .line {
      display: grid;
      grid-template-columns: 44px minmax(0, 1fr) 44px 44px;
      align-items: center;
      min-height: 52px;
    }
    .icon {
      width: 44px;
      height: 44px;
      border-radius: 10px;
      color: var(--secondary-text-color);
    }
    .icon .in {
      display: grid;
      place-items: center;
      width: 44px;
      height: 44px;
    }
    .icon svg {
      width: 20px;
      height: 20px;
    }
    .handle {
      cursor: grab;
      touch-action: none;
    }
    .row.dragging .handle {
      cursor: grabbing;
    }
    .expand svg {
      transition: transform 0.2s;
    }
    .row.open .expand svg {
      transform: rotate(180deg);
    }
    .what {
      min-width: 0;
      padding: 6px 4px;
      cursor: pointer;
    }
    .name {
      font-size: 14px;
      font-weight: 600;
    }
    .sum {
      font-size: 12px;
      color: var(--secondary-text-color);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .body {
      padding: 4px 12px 14px;
      border-top: 1px solid var(--divider-color, rgba(127, 127, 127, 0.25));
      padding-top: 12px;
    }
    details {
      border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.4));
      border-radius: 12px;
      padding: 0 12px;
    }
    details[open] {
      padding-bottom: 14px;
    }
    summary {
      cursor: pointer;
      font-size: 14px;
      font-weight: 600;
      min-height: 44px;
      line-height: 44px;
    }
    details .label {
      margin-top: 12px;
    }
    .warnings {
      border: 1px solid var(--warning-color, #e59a00);
      border-radius: 12px;
      padding: 10px 12px;
      font-size: 13px;
    }
    .warnings ul {
      margin: 6px 0 0;
      padding-left: 18px;
    }
    @media (prefers-reduced-motion: reduce) {
      .expand svg {
        transition: none;
      }
    }
  `;
}
