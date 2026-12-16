/** The line of the day as the curve and the strip draw it: 15-minute means over the hours with sun. */

import type { DayData, DaySlot } from "./types";

/** Minutes of a bucket: three 5-minute slots. */
export const BUCKET_MINUTES = 15;
/** The hours always shown, in minutes after midnight: 06:00 to 20:00. */
const FROM = 6 * 60;
const TO = 20 * 60;
/** Below this many W a bucket of the strip shows nothing. */
const STRIP_FLOOR = 30;

export interface Bucket {
  /** Minutes after local midnight at which it starts. */
  start: number;
  /** Something was measured in it. */
  known: boolean;
  production: number | null;
  export: number;
  import: number;
  /** W of every load that drew power, by ID. */
  loads: Record<string, number>;
  /** W exported that a managed load could have taken. */
  avoidable: number;
  /** W left for the managed loads: what they took plus what was exported, less the import. */
  surplus: number;
  /** W of the surplus every load took, by ID: its power, scaled down when part of it came from the grid. */
  taken: Record<string, number>;
  /** The inverter's export was limited for at least half of it. */
  limited: boolean;
  /** W the inverter is estimated to have held back. */
  curtailed: number;
}

export interface Line {
  buckets: Bucket[];
  /** The hours drawn, in minutes after midnight. */
  from: number;
  to: number;
  /** Now, in minutes after midnight; null when it is outside the hours drawn. */
  now: number | null;
  /** The highest surplus and the highest import, in W. */
  peak: number;
  importPeak: number;
  /** IDs of the loads that took something, in the order of `order`. */
  loads: string[];
  names: Record<string, string>;
  /** Whether any bucket has avoidable spill, other export or import. */
  avoidable: boolean;
  exported: boolean;
  grid: boolean;
  /** Whether the export was limited in any bucket, and whether any shows what was held back. */
  limited: boolean;
  curtailed: boolean;
}

function weighted(slots: DaySlot[], value: (slot: DaySlot) => number): number {
  const seconds = slots.reduce((sum, slot) => sum + slot.seconds, 0);
  if (seconds <= 0) return 0;
  return slots.reduce((sum, slot) => sum + value(slot) * slot.seconds, 0) / seconds;
}

/**
 * The line between 06:00 and 20:00, widened to the whole hours with solar
 * production. Null when nothing was measured in those hours. `order` is the
 * IDs of the loads by priority, for the stacking.
 */
export function buildLine(day: DayData, now: number, order: string[]): Line | null {
  const minutes = day.slot_minutes || 5;
  const slots = Array.isArray(day.slots) ? day.slots : [];
  if (!slots.length) return null;
  let from = FROM;
  let to = TO;
  slots.forEach((slot, index) => {
    if (!slot || !(slot.production !== null && slot.production > 0)) return;
    from = Math.min(from, Math.floor((index * minutes) / 60) * 60);
    to = Math.max(to, Math.ceil(((index + 1) * minutes) / 60) * 60);
  });
  to = Math.min(to, slots.length * minutes);
  const per = Math.max(1, Math.round(BUCKET_MINUTES / minutes));
  const buckets: Bucket[] = [];
  const seen = new Set<string>();
  for (let start = from; start < to; start += per * minutes) {
    const first = Math.round(start / minutes);
    const measured = slots
      .slice(first, first + per)
      .filter((slot): slot is DaySlot => Boolean(slot) && slot!.seconds > 0);
    const bucket: Bucket = {
      start,
      known: measured.length > 0,
      production: null,
      export: 0,
      import: 0,
      loads: {},
      avoidable: 0,
      surplus: 0,
      taken: {},
      limited: false,
      curtailed: 0,
    };
    if (measured.length) {
      const withProduction = measured.filter((slot) => slot.production !== null);
      if (withProduction.length) bucket.production = weighted(withProduction, (slot) => slot.production || 0);
      bucket.export = weighted(measured, (slot) => slot.export || 0);
      bucket.import = weighted(measured, (slot) => slot.import || 0);
      const ids = new Set<string>();
      for (const slot of measured) for (const id of Object.keys(slot.loads || {})) ids.add(id);
      let drawn = 0;
      ids.forEach((id) => {
        const power = weighted(measured, (slot) => (slot.loads && slot.loads[id]) || 0);
        if (power <= 0) return;
        bucket.loads[id] = power;
        drawn += power;
      });
      bucket.surplus = Math.max(drawn + bucket.export - bucket.import, 0);
      bucket.limited = weighted(measured, (slot) => (slot.export_limited ? 1 : 0)) >= 0.5;
      bucket.curtailed = weighted(measured, (slot) => slot.curtailed || 0);
      // What a load could have taken of the export, or of what the inverter held back.
      bucket.avoidable = Math.min(
        weighted(measured, (slot) => slot.avoidable_spill || 0),
        bucket.export + bucket.curtailed,
      );
      const share = drawn > 0 ? Math.min(1, bucket.surplus / drawn) : 0;
      for (const id of Object.keys(bucket.loads)) {
        bucket.taken[id] = bucket.loads[id] * share;
        if (bucket.loads[id] >= STRIP_FLOOR) seen.add(id);
      }
    }
    buckets.push(bucket);
  }
  if (!buckets.some((bucket) => bucket.known)) return null;
  const started = Date.parse(day.start);
  const minute = Number.isFinite(started) ? (now - started) / 60000 : NaN;
  const ranked = (id: string): number => (order.indexOf(id) < 0 ? order.length : order.indexOf(id));
  return {
    buckets,
    from,
    to,
    now: minute >= from && minute <= to ? minute : null,
    peak: buckets.reduce((peak, bucket) => Math.max(peak, bucket.surplus + bucket.curtailed), 0),
    importPeak: buckets.reduce((peak, bucket) => Math.max(peak, bucket.import), 0),
    loads: Array.from(seen).sort((a, b) => ranked(a) - ranked(b) || (a < b ? -1 : 1)),
    names: day.loads || {},
    avoidable: buckets.some((bucket) => bucket.avoidable >= STRIP_FLOOR),
    exported: buckets.some((bucket) => bucket.export - bucket.avoidable >= STRIP_FLOOR),
    grid: buckets.some((bucket) => bucket.import >= STRIP_FLOOR),
    limited: buckets.some((bucket) => bucket.limited),
    curtailed: buckets.some((bucket) => bucket.curtailed >= STRIP_FLOOR),
  };
}

export interface Run {
  /** What the stretch shows, in order: `load:<id>`, `avoidable`, `grid`. Empty: nothing. */
  kinds: string[];
  /** Buckets it covers: first, and how many. */
  first: number;
  count: number;
}

/** What a bucket of the strip shows: the loads that ran, the avoidable spill and the grid. */
export function kindsOf(line: Line, bucket: Bucket): string[] {
  if (!bucket.known) return [];
  const kinds = line.loads.filter((id) => bucket.loads[id] >= STRIP_FLOOR).map((id) => `load:${id}`);
  if (bucket.avoidable >= STRIP_FLOOR) kinds.push("avoidable");
  if (bucket.import >= STRIP_FLOOR) kinds.push("grid");
  return kinds;
}

/** The strip: consecutive buckets that show the same things, joined. */
export function runs(line: Line): Run[] {
  const list: Run[] = [];
  line.buckets.forEach((bucket, index) => {
    const kinds = kindsOf(line, bucket);
    const last = list[list.length - 1];
    if (last && last.kinds.join() === kinds.join()) last.count += 1;
    else list.push({ kinds, first: index, count: 1 });
  });
  return list;
}

/** The stretches in which the export was limited: first bucket and how many. */
export function limitedRuns(line: Line): Array<{ first: number; count: number }> {
  const list: Array<{ first: number; count: number }> = [];
  line.buckets.forEach((bucket, index) => {
    if (!bucket.limited) return;
    const last = list[list.length - 1];
    if (last && last.first + last.count === index) last.count += 1;
    else list.push({ first: index, count: 1 });
  });
  return list;
}

/** Index of the bucket a minute of the day falls in; -1 outside the hours drawn. */
export function bucketAt(line: Line, minute: number | null): number {
  if (minute === null || minute < line.from || minute > line.to) return -1;
  return Math.min(Math.floor((minute - line.from) / BUCKET_MINUTES), line.buckets.length - 1);
}
