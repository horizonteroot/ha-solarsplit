/** The options of the card: sections, styles, presets, and how a config is read and written. */

import type {
  CardConfig,
  FigureKey,
  Metric,
  Preset,
  SectionConfig,
  SectionType,
} from "./types";

export const SECTION_TYPES: SectionType[] = [
  "header",
  "hero",
  "split_now",
  "loads",
  "figures",
  "timeline",
  "footer",
];

/** Styles of every section; the first one is its default. */
export const STYLES: Record<SectionType, string[]> = {
  header: ["full", "minimal"],
  hero: ["rings", "gauge", "curve", "number"],
  split_now: ["bar", "flow"],
  loads: ["bars", "priorities", "rings"],
  figures: ["tiles", "row", "inline"],
  timeline: ["strip", "curve"],
  footer: ["sentence", "last_decision"],
};

/** Styles this version can draw. The others are offered as "coming soon". */
export const READY: Record<SectionType, string[]> = {
  header: ["full", "minimal"],
  hero: ["rings", "gauge"],
  split_now: ["bar"],
  loads: ["bars", "priorities"],
  figures: ["tiles", "row"],
  timeline: [],
  footer: ["sentence", "last_decision"],
};

export const METRICS: Metric[] = ["day_score", "solar_use", "objectives_met"];
export const FIGURES: FigureKey[] = [
  "savings",
  "avoidable_spill",
  "grid_with_sun",
  "budget",
  "solar_used",
  "production",
];
/** Figures of a style when the section does not list them. */
export const DEFAULT_FIGURES: Record<string, FigureKey[]> = {
  tiles: ["savings", "avoidable_spill", "grid_with_sun", "budget"],
  row: ["savings", "avoidable_spill", "grid_with_sun"],
  inline: ["savings", "avoidable_spill", "grid_with_sun"],
};
export const PRESET_NAMES: Preset[] = ["rings", "cockpit", "river", "custom"];
export const THEMES = ["glass", "auto"];
export const PERIODS = ["today", "7d"];
export const LANGUAGES = ["auto", "en", "es"];

/** Options of the card and the value they have when they are left out of the YAML. */
export const DEFAULTS: Record<string, unknown> = {
  preset: "rings",
  theme: "glass",
  period: "today",
  language: "auto",
  animations: true,
};

export const PRESETS: Record<Exclude<Preset, "custom">, SectionConfig[]> = {
  rings: [
    { type: "header", style: "full" },
    { type: "hero", style: "rings" },
    { type: "split_now", style: "bar" },
    { type: "loads", style: "bars" },
    { type: "figures", style: "row" },
    { type: "footer", style: "sentence" },
  ],
  cockpit: [
    { type: "header", style: "full" },
    { type: "hero", style: "gauge" },
    { type: "figures", style: "tiles" },
    { type: "loads", style: "priorities" },
    { type: "timeline", style: "strip" },
    { type: "footer", style: "last_decision" },
  ],
  river: [
    { type: "header", style: "full" },
    { type: "hero", style: "curve" },
    { type: "loads", style: "rings" },
    { type: "split_now", style: "flow" },
    { type: "figures", style: "inline" },
    { type: "footer", style: "sentence" },
  ],
};

/** Whether every section of a preset can be drawn by this version. */
export function presetReady(preset: Preset): boolean {
  if (preset === "custom") return true;
  // A preset is offered when at most its timeline is still missing: the
  // card leaves that section out meanwhile.
  return PRESETS[preset].every(
    (section) => section.type === "timeline" || READY[section.type].includes(section.style),
  );
}

export type WarningCode =
  | "unknown_key"
  | "unknown_section"
  | "duplicate_section"
  | "unknown_style"
  | "unknown_value"
  | "curve_twice"
  | "coming_soon";

export interface ConfigWarning {
  code: WarningCode;
  /** Where: the key, or `section.key`. */
  where: string;
}

export interface Resolved {
  preset: Preset;
  /** Every section type once, in order; the ones not shown are `hidden`. */
  sections: SectionConfig[];
  warnings: ConfigWarning[];
}

const CARD_KEYS = new Set([
  "type",
  "entry_id",
  "title",
  "preset",
  "theme",
  "period",
  "language",
  "animations",
  "sections",
  // Set by Home Assistant itself on any card.
  "view_layout",
  "grid_options",
  "layout_options",
  "visibility",
]);
const SECTION_KEYS: Record<SectionType, string[]> = {
  header: [],
  hero: ["metric"],
  split_now: [],
  loads: ["loads"],
  figures: ["figures"],
  timeline: [],
  footer: [],
};

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readSection(raw: Record<string, unknown>, warnings: ConfigWarning[]): SectionConfig {
  const type = raw.type as SectionType;
  const section: SectionConfig = { type, style: STYLES[type][0] };
  if (typeof raw.style === "string" && STYLES[type].includes(raw.style)) section.style = raw.style;
  else if (raw.style !== undefined) warnings.push({ code: "unknown_style", where: `${type}.style` });
  if (raw.hidden === true) section.hidden = true;
  for (const key of Object.keys(raw)) {
    if (key === "type" || key === "style" || key === "hidden") continue;
    if (!SECTION_KEYS[type].includes(key)) warnings.push({ code: "unknown_key", where: `${type}.${key}` });
  }
  if (type === "hero" && raw.metric !== undefined) {
    if (METRICS.includes(raw.metric as Metric)) section.metric = raw.metric as Metric;
    else warnings.push({ code: "unknown_value", where: "hero.metric" });
  }
  if (type === "loads" && raw.loads !== undefined) {
    if (Array.isArray(raw.loads)) section.loads = raw.loads.filter((item) => typeof item === "string");
    else warnings.push({ code: "unknown_value", where: "loads.loads" });
  }
  if (type === "figures" && raw.figures !== undefined) {
    if (Array.isArray(raw.figures)) {
      const figures: FigureKey[] = [];
      for (const item of raw.figures) {
        if (FIGURES.includes(item as FigureKey)) {
          if (!figures.includes(item as FigureKey)) figures.push(item as FigureKey);
        } else warnings.push({ code: "unknown_value", where: `figures.${String(item)}` });
      }
      section.figures = figures;
    } else warnings.push({ code: "unknown_value", where: "figures.figures" });
  }
  return section;
}

/**
 * Read a config: the preset in force and its sections. Nothing here throws:
 * what is not understood is left out and reported in `warnings`, which the
 * editor shows.
 */
export function resolve(config: CardConfig | Record<string, unknown> | undefined): Resolved {
  const raw: Record<string, unknown> = isObject(config) ? config : {};
  const warnings: ConfigWarning[] = [];
  for (const key of Object.keys(raw)) {
    if (!CARD_KEYS.has(key)) warnings.push({ code: "unknown_key", where: key });
  }
  for (const [key, values] of [
    ["theme", THEMES],
    ["period", PERIODS],
    ["language", LANGUAGES],
    ["preset", PRESET_NAMES],
  ] as Array<[string, string[]]>) {
    if (raw[key] !== undefined && !values.includes(raw[key] as string)) {
      warnings.push({ code: "unknown_value", where: key });
    }
  }
  let preset: Preset = PRESET_NAMES.includes(raw.preset as Preset)
    ? (raw.preset as Preset)
    : Array.isArray(raw.sections)
      ? "custom"
      : "rings";
  // A preset this version cannot draw yet falls back to the default one.
  if (!presetReady(preset)) {
    warnings.push({ code: "coming_soon", where: `preset.${preset}` });
    preset = "rings";
  }
  let listed: SectionConfig[] = [];
  if (preset !== "custom") {
    listed = PRESETS[preset].map((section) => ({ ...section }));
  } else if (Array.isArray(raw.sections)) {
    for (const item of raw.sections) {
      if (!isObject(item) || !SECTION_TYPES.includes(item.type as SectionType)) {
        warnings.push({
          code: "unknown_section",
          where: isObject(item) ? String(item.type) : String(item),
        });
        continue;
      }
      if (listed.some((section) => section.type === item.type)) {
        warnings.push({ code: "duplicate_section", where: String(item.type) });
        continue;
      }
      listed.push(readSection(item, warnings));
    }
  }
  const hero = listed.find((section) => section.type === "hero");
  const timeline = listed.find((section) => section.type === "timeline");
  if (hero && timeline && hero.style === "curve" && !hero.hidden && timeline.style === "curve") {
    // The curve is drawn once: the timeline falls back to the strip.
    timeline.style = "strip";
    warnings.push({ code: "curve_twice", where: "timeline.style" });
  }
  const sections = [
    ...listed,
    ...SECTION_TYPES.filter((type) => !listed.some((section) => section.type === type)).map(
      (type): SectionConfig => ({ type, style: STYLES[type][0], hidden: true }),
    ),
  ];
  return { preset, sections, warnings };
}

/** Whether a section is drawn: shown, and in a style this version has. */
export function drawable(section: SectionConfig): boolean {
  return !section.hidden && READY[section.type].includes(section.style);
}

/** Figures of a section: the ones it lists, or the default ones of its style. */
export function figuresOf(section: SectionConfig): FigureKey[] {
  return section.figures || DEFAULT_FIGURES[section.style] || DEFAULT_FIGURES.row;
}

function writeSection(section: SectionConfig): SectionConfig {
  const out: SectionConfig = { type: section.type, style: section.style };
  if (section.hidden) out.hidden = true;
  if (section.type === "hero" && section.metric && section.metric !== "day_score") {
    out.metric = section.metric;
  }
  if (section.type === "loads" && section.loads) out.loads = [...section.loads];
  if (section.type === "figures" && section.figures) out.figures = [...section.figures];
  return out;
}

function sameSections(a: SectionConfig[], b: SectionConfig[]): boolean {
  const shown = (list: SectionConfig[]): string =>
    JSON.stringify(list.filter((section) => !section.hidden).map(writeSection));
  return shown(a) === shown(b);
}

/**
 * The config to save for a preset and its sections: the options that differ
 * from the defaults, and the list of sections only when the preset is custom.
 * Sections that differ from those of the preset make it custom.
 */
export function compose(
  base: Record<string, unknown>,
  preset: Preset,
  sections: SectionConfig[],
): Record<string, unknown> {
  const config: Record<string, unknown> = { ...base };
  let name = preset;
  if (name !== "custom" && !sameSections(sections, PRESETS[name])) name = "custom";
  delete config.sections;
  delete config.preset;
  if (name !== DEFAULTS.preset) config.preset = name;
  // A hidden section is only written when it keeps something of its own.
  if (name === "custom") {
    config.sections = sections
      .map(writeSection)
      .filter((section) => !section.hidden || Object.keys(section).length > 3 || section.style !== STYLES[section.type][0]);
  }
  return config;
}
