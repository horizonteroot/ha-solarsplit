/** What the card shows, worked out from the states of the entities of SolarSplit. */

import { finite, instant, mean, numeric, usable } from "./data";
import type { DayData, HomeAssistant, Metric, Period } from "./types";

export type MetricKey = Metric | "no_grid";

export interface Objective {
  type: "hours" | "urgency" | "request";
  /** 0..100, null when it cannot be told yet. */
  value: number | null;
  counted: boolean;
  excluded: string | null;
  blocked: boolean;
  final: boolean;
  /** hours: done and minimum, in h. */
  done: number | null;
  minimum: number | null;
}

export interface LoadModel {
  id: string;
  name: string;
  /** on, off, waiting, blocked, manual, unmanaged, unavailable, external, starting; null: unknown. */
  state: string | null;
  reason: string | null;
  power: number | null;
  priority: number | null;
  objective: Objective | null;
  /** kWh of surplus it took today. */
  solar: number | null;
  /** Entity opened by a tap. */
  entity?: string;
  /** SolarSplit decides for it now. */
  managed: boolean;
  /** It draws power that SolarSplit put there. */
  running: boolean;
  /** Its colour, the same in every section: `c0` to `c3`, by priority. */
  tone: string;
}

export interface Percentage {
  /** The value of the period chosen, 0..100; null: unknown. */
  value: number | null;
  today: number | null;
  average: number | null;
  entity?: string;
}

export interface Energy {
  /** The value of the period chosen; null: unknown. */
  value: number | null;
  /** The entity exists: without it the figure is not offered at all. */
  available: boolean;
  entity?: string;
}

export interface LastSwitch {
  action: string;
  load: string | null;
  reason: string | null;
  time: number | null;
  shadow: boolean;
}

export interface Model {
  period: Period;
  mode: string | null;
  shadow: boolean;
  budget: number | null;
  assigned: number | null;
  /** Budget left after what the loads already take; null: unknown. */
  free: number | null;
  /** W taken from the grid now; negative: exported. Null: unknown. */
  grid: number | null;
  metrics: Record<MetricKey, Percentage>;
  solarUsed: Energy;
  avoidableSpill: Energy;
  gridWithSun: Energy;
  production: Energy;
  savings: Energy;
  /** Solar energy the inverter held back while its export was limited (estimated). */
  curtailed: Energy;
  /** The inverter's export is limited now, why (`price`, `manual`, `follow`, `releasing`), and W it holds back. */
  exportLimited: boolean;
  exportReason: string | null;
  curtailment: number | null;
  /** The limit is released for a moment, to measure the real surplus. */
  measuring: boolean;
  exportEntity?: string;
  spillTotal: number | null;
  currency: string;
  loads: LoadModel[];
  last: LastSwitch | null;
  lastEntity?: string;
  budgetEntity?: string;
  modeEntity?: string;
}

// A load that is starting stays in the lists: it was SolarSplit's a moment ago, most likely.
const OWN_STATES = new Set(["on", "off", "waiting", "blocked", "starting"]);

function noGrid(solar: number | null, grid: number | null): number | null {
  if (solar === null || grid === null || solar + grid <= 0) return null;
  return (1 - grid / (solar + grid)) * 100;
}

export function buildModel(hass: HomeAssistant, day: DayData, period: Period): Model {
  const ids = day.entities || {};
  const state = (key: string) => usable(hass, ids[key]);
  const exists = (key: string): boolean => Boolean(ids[key] && hass.states[ids[key]]);
  const history: Array<Record<string, any>> =
    (hass.states[ids.day_score] && hass.states[ids.day_score].attributes.history) || [];
  const averaged = period === "7d";

  const percentage = (key: Metric): Percentage => {
    const entity = hass.states[ids[key]];
    const today = numeric(hass, ids[key]);
    const average = entity ? finite(entity.attributes.average_7d) : null;
    return { value: averaged ? average : today, today, average, entity: ids[key] };
  };
  const energy = (key: string, field: string, today: number | null, available = exists(key)): Energy => ({
    value: averaged ? mean(history.map((item) => finite(item[field]))) : today,
    available,
    entity: ids[key],
  });

  const used = state("solar_used_today");
  const spill = state("avoidable_spill_today");
  const solarUsed = numeric(hass, ids.solar_used_today);
  const gridWithSun = numeric(hass, ids.grid_with_sun_today);
  const production = used ? finite(used.attributes.production) : null;
  const gridToday = noGrid(solarUsed, gridWithSun);
  const gridAverage = mean(
    history.map((item) => noGrid(finite(item.solar_used), finite(item.grid_with_sun))),
  );
  const savings = hass.states[ids.savings_today];

  const breakdown: Record<string, any> =
    (hass.states[ids.objectives_met] && hass.states[ids.objectives_met].attributes.loads) ||
    (used && used.attributes.loads) ||
    {};
  const loads: LoadModel[] = (day.managed_loads || []).map((load) => {
    const view = usable(hass, load.entities.load_state);
    const reason = usable(hass, load.entities.load_reason);
    const pending = usable(hass, load.entities.objective_pending);
    const detail = breakdown[load.name] || {};
    const raw = detail.objective;
    const objective: Objective | null = raw
      ? {
          type: raw.type,
          value: finite(raw.value),
          counted: raw.counted === true,
          excluded: raw.excluded || null,
          blocked: raw.blocked === true,
          final: raw.final === true,
          done: pending ? finite(pending.attributes.done) : null,
          minimum: pending ? finite(pending.attributes.minimum) : null,
        }
      : null;
    const power = view ? finite(view.attributes.power) : null;
    const shown = view ? view.state : null;
    return {
      id: load.id,
      name: load.name,
      state: shown,
      reason: reason ? reason.state : null,
      power,
      priority: view ? finite(view.attributes.effective_priority) : null,
      objective,
      solar: finite(detail.solar_kwh),
      entity: load.entities.load_state,
      managed: shown !== null && OWN_STATES.has(shown),
      running: (shown === "on" || shown === "waiting") && power !== null && power > 0,
      tone: "c3",
    };
  });
  loads.sort((a, b) => (a.priority === null ? 999 : a.priority) - (b.priority === null ? 999 : b.priority));
  loads.forEach((load, index) => (load.tone = `c${Math.min(index, 3)}`));

  const decision = hass.states[ids.last_decision];
  const attributes = decision ? decision.attributes : {};
  const last: LastSwitch | null = attributes.last_action
    ? {
        action: String(attributes.last_action),
        load: attributes.last_load || null,
        reason: attributes.last_reason || null,
        time: instant(attributes.last_time),
        shadow: attributes.last_shadow === true,
      }
    : null;
  const budget = numeric(hass, ids.budget);
  const assigned = numeric(hass, ids.assigned_power);
  const mode = state("mode");
  const reading = state("budget");
  const limited = state("export_limited");
  const limitReason = state("export_reason");
  const gridImport = reading ? finite(reading.attributes.grid_import) : null;
  const gridExport = reading ? finite(reading.attributes.grid_export) : null;
  return {
    period,
    mode: mode ? mode.state : null,
    shadow: attributes.shadow === true,
    budget,
    assigned,
    free: budget === null ? null : Math.max(budget - (assigned || 0), 0),
    grid: gridImport === null && gridExport === null ? null : (gridImport || 0) - (gridExport || 0),
    metrics: {
      day_score: percentage("day_score"),
      solar_use: percentage("solar_use"),
      objectives_met: percentage("objectives_met"),
      no_grid: {
        value: averaged ? gridAverage : gridToday,
        today: gridToday,
        average: gridAverage,
        entity: ids.grid_with_sun_today,
      },
    },
    solarUsed: energy("solar_used_today", "solar_used", solarUsed),
    avoidableSpill: energy("avoidable_spill_today", "spill_avoidable", numeric(hass, ids.avoidable_spill_today)),
    gridWithSun: energy("grid_with_sun_today", "grid_with_sun", gridWithSun),
    production: energy(
      "solar_used_today",
      "production",
      production,
      production !== null || history.some((item) => finite(item.production) !== null),
    ),
    savings: energy("savings_today", "savings", numeric(hass, ids.savings_today)),
    curtailed: energy("curtailed_today", "curtailed", numeric(hass, ids.curtailed_today)),
    exportLimited: Boolean(limited && limited.state === "on"),
    exportReason: limitReason && limitReason.state !== "none" ? limitReason.state : null,
    curtailment: numeric(hass, ids.curtailment),
    measuring: Boolean(limited && limited.attributes.phase === "measuring"),
    exportEntity: ids.export_limited,
    spillTotal: averaged
      ? mean(history.map((item) => finite(item.spill_total)))
      : spill
        ? finite(spill.attributes.spill_total)
        : null,
    currency:
      (savings && savings.attributes.unit_of_measurement) || (hass.config && hass.config.currency) || "",
    loads,
    last,
    lastEntity: ids.last_decision,
    budgetEntity: ids.budget,
    modeEntity: ids.mode,
  };
}

/** Whether a load has something to show: SolarSplit decides for it and it has an objective, power or energy. */
export function worthShowing(load: LoadModel): boolean {
  if (!load.managed) return false;
  return load.objective !== null || load.running || (load.solar !== null && load.solar > 0);
}

/**
 * The loads of a section: the ones it lists (by ID or name). Without a list,
 * all the loads SolarSplit decides for (`everyManaged`, for the list by
 * priority, where a load nobody asked for has its own mark) or only those
 * with something to show.
 */
export function pickLoads(model: Model, wanted: string[] | undefined, everyManaged = false): LoadModel[] {
  if (wanted) return model.loads.filter((load) => wanted.includes(load.id) || wanted.includes(load.name));
  return model.loads.filter(everyManaged ? (load) => load.managed : worthShowing);
}
