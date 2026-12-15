/** Data access: the websocket commands of SolarSplit and the states of its entities. */

import type { DayData, EntryInfo, HassEntity, HomeAssistant } from "./types";

const UNUSABLE = new Set(["unknown", "unavailable", "", "none"]);

export function fetchEntries(hass: HomeAssistant): Promise<EntryInfo[]> {
  return hass.callWS<EntryInfo[]>({ type: "solarsplit/entries" });
}

/** The line of today, its summary and the entity IDs of the entry. */
export function fetchDay(hass: HomeAssistant, entryId?: string): Promise<DayData> {
  const message: Record<string, unknown> = { type: "solarsplit/day" };
  if (entryId) message.entry_id = entryId;
  return hass.callWS<DayData>(message);
}

/** State object of an entity, undefined when it does not exist or is not usable. */
export function usable(
  hass: HomeAssistant | undefined,
  entityId: string | null | undefined,
): HassEntity | undefined {
  if (!hass || !entityId) return undefined;
  const state = hass.states[entityId];
  if (!state || UNUSABLE.has(state.state)) return undefined;
  return state;
}

/** A finite number, or null: unknown is never 0. */
export function finite(value: unknown): number | null {
  if (value === null || value === undefined || value === "") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

export function numeric(
  hass: HomeAssistant | undefined,
  entityId: string | null | undefined,
): number | null {
  const state = usable(hass, entityId);
  return state ? finite(state.state) : null;
}

/** Milliseconds of an ISO time, or null. */
export function instant(value: unknown): number | null {
  if (typeof value !== "string" || !value) return null;
  const time = Date.parse(value);
  return Number.isFinite(time) ? time : null;
}

export function clamp(value: number, low: number, high: number): number {
  return Math.min(Math.max(value, low), high);
}

/** Mean of the values that are known; null when none is. */
export function mean(values: Array<number | null | undefined>): number | null {
  const known = values.filter((value): value is number => typeof value === "number" && Number.isFinite(value));
  return known.length ? known.reduce((sum, value) => sum + value, 0) / known.length : null;
}
