/** Minimal types of what the card uses from Home Assistant and SolarSplit. */

export interface HassEntity {
  entity_id: string;
  state: string;
  attributes: Record<string, any>;
  last_changed?: string;
  last_updated?: string;
}

export interface HomeAssistant {
  states: Record<string, HassEntity>;
  language?: string;
  locale?: { language: string; time_format?: string };
  config?: { language?: string; currency?: string };
  themes?: { darkMode?: boolean };
  callWS<T>(message: Record<string, unknown>): Promise<T>;
  formatEntityState?(stateObj: HassEntity, state?: string): string;
}

export interface EntryInfo {
  entry_id: string;
  title: string;
}

/** One 5-minute slot of the day's line. Powers in W, the mean over `seconds`. */
export interface DaySlot {
  seconds: number;
  production: number | null;
  export: number;
  import: number;
  loads: Record<string, number>;
  avoidable: boolean;
  avoidable_spill: number;
  /** The inverter's export was limited for at least half of the slot (0.12.0 on). */
  export_limited?: boolean;
  /** W the inverter is estimated to have held back. */
  curtailed?: number;
}

/** A load of the entry and the entity ID of each of its entities, by key. */
export interface ManagedLoad {
  id: string;
  name: string;
  entities: Record<string, string>;
}

/** Answer of the `solarsplit/day` command. */
export interface DayData {
  entry_id: string;
  title?: string;
  date: string;
  start: string;
  slot_minutes: number;
  slots_per_day: number;
  /** Loads that drew power in the day: ID and name. */
  loads: Record<string, string>;
  slots: Array<DaySlot | null>;
  summary: Record<string, any> | null;
  /** Entity ID of every entity of the loop the card reads, by key. */
  entities: Record<string, string>;
  managed_loads?: ManagedLoad[];
}

export type Theme = "glass" | "auto";
export type LanguageOption = "auto" | "es" | "en";
export type Preset = "rings" | "cockpit" | "river" | "custom";
export type Period = "today" | "7d";
export type SectionType =
  | "header"
  | "hero"
  | "split_now"
  | "loads"
  | "figures"
  | "timeline"
  | "footer";
export type Metric = "day_score" | "solar_use" | "objectives_met";
export type FigureKey =
  | "savings"
  | "avoidable_spill"
  | "grid_with_sun"
  | "budget"
  | "solar_used"
  | "production"
  | "curtailed";

export interface SectionConfig {
  type: SectionType;
  style: string;
  hidden?: boolean;
  /** hero: the figure in the centre. */
  metric?: Metric;
  /** loads: the loads shown, by ID or name; all with something to show when missing. */
  loads?: string[];
  /** figures: the figures shown, in order. */
  figures?: FigureKey[];
}

export interface CardConfig {
  type: string;
  entry_id?: string;
  title?: string;
  preset?: Preset;
  theme?: Theme;
  period?: Period;
  language?: LanguageOption;
  animations?: boolean;
  sections?: SectionConfig[];
}
