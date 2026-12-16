/** The two drawings of the line of the day: the curve and the strip, with their tooltip. */

import { html, nothing, svg, type TemplateResult } from "lit";

import type { Context, Drawn } from "./context";
import { clamp } from "./data";
import { clock, hourTick, t, watts } from "./i18n";
import { bucketAt, limitedRuns, runs, type Bucket, type Line } from "./line";

const WIDTH = 1000;
const HEIGHT = 300;
/** The curve never fills less than this many W of height: a dull day stays low. */
const FLOOR_W = 300;

type Point = [x: number, y: number];

function fixed(value: number): string {
  return value.toFixed(1);
}

/** A smooth line through the points, flat at each of them: it never overshoots. */
function along(points: Point[], move: boolean): string {
  let path = `${move ? "M" : "L"}${fixed(points[0][0])} ${fixed(points[0][1])}`;
  for (let i = 1; i < points.length; i += 1) {
    const [x0, y0] = points[i - 1];
    const [x1, y1] = points[i];
    const middle = fixed((x0 + x1) / 2);
    path += `C${middle} ${fixed(y0)} ${middle} ${fixed(y1)} ${fixed(x1)} ${fixed(y1)}`;
  }
  return path;
}

function area(top: Point[], bottom: Point[]): string {
  return `${along(top, true)}${along(bottom.slice().reverse(), false)}Z`;
}

function toneOf(ctx: Context, id: string): string {
  const load = ctx.model.loads.find((item) => item.id === id);
  return load ? load.tone : "c3";
}

function nameOf(ctx: Context, line: Line, id: string): string {
  const load = ctx.model.loads.find((item) => item.id === id);
  return load ? load.name : line.names[id] || id;
}

/** Where a minute of the day is along the chart, in %. */
function place(line: Line, minute: number): number {
  return clamp(((minute - line.from) / (line.to - line.from)) * 100, 0, 100);
}

/** The hours under a chart: every three. */
function hours(ctx: Context, line: Line): TemplateResult {
  const ticks: number[] = [];
  for (let hour = Math.ceil(line.from / 60); hour * 60 <= line.to; hour += 1) {
    if (hour % 3 === 0) ticks.push(hour);
  }
  return html`<div class="hours" aria-hidden="true">
    ${ticks.map((hour) => {
      const left = place(line, hour * 60);
      const edge = left < 4 ? "first" : left > 96 ? "last" : "";
      return html`<span class=${edge} style="left:${left.toFixed(2)}%">${hourTick(ctx.hour12, hour)}</span>`;
    })}
  </div>`;
}

/** The lines of the tooltip of a bucket: what the screen reader is told too. */
export function tipLines(ctx: Context, line: Line, bucket: Bucket): Array<{ tone: string; name: string; value: string }> {
  const { lang } = ctx;
  if (!bucket.known) return [{ tone: "", name: t(lang, "tip_none"), value: "" }];
  const rows = [
    { tone: "sunline", name: t(lang, "tip_production"), value: watts(lang, bucket.production) },
    bucket.export > bucket.import
      ? { tone: "", name: t(lang, "tip_to_grid"), value: watts(lang, bucket.export) }
      : { tone: "gridc", name: t(lang, "tip_from_grid"), value: watts(lang, bucket.import) },
  ];
  for (const id of line.loads) {
    if (bucket.loads[id] >= 1) {
      rows.push({ tone: toneOf(ctx, id), name: nameOf(ctx, line, id), value: watts(lang, bucket.loads[id]) });
    }
  }
  if (bucket.avoidable >= 1) {
    rows.push({ tone: "hatch", name: t(lang, "legend_avoidable"), value: watts(lang, bucket.avoidable) });
  }
  if (bucket.limited) {
    rows.push({
      tone: "limited",
      name: t(lang, bucket.curtailed >= 1 ? "tip_curtailed" : "legend_limited"),
      value: bucket.curtailed >= 1 ? watts(lang, bucket.curtailed) : "",
    });
  }
  return rows;
}

/** The marks over a chart: now, the time being read and its tooltip. */
function overlay(ctx: Context, line: Line, key: string): TemplateResult {
  const probe = ctx.probe && ctx.probe.key === key ? ctx.probe : null;
  const bucket = probe ? line.buckets[probe.index] : undefined;
  const centre = probe ? ((probe.index + 0.5) / line.buckets.length) * 100 : 0;
  return html`${line.now === null
      ? nothing
      : html`<div
          class="now ${place(line, line.now) > 86 ? "flip" : ""}"
          style="left:${place(line, line.now).toFixed(2)}%"
          data-now
        >
          <span>${t(ctx.lang, "now")}</span>
        </div>`}
    ${bucket ? html`<div class="cursor" style="left:${centre.toFixed(2)}%"></div>` : nothing}
    <div
      class="tip ${bucket ? "shown" : ""} ${centre > 50 ? "left" : ""}"
      style="left:${centre.toFixed(2)}%"
      role="status"
      aria-live="polite"
      data-tip
    >
      ${bucket
        ? html`<b>${clock(ctx.hour12, bucket.start)}</b>
            ${tipLines(ctx, line, bucket).map(
              (row) =>
                html`<div class="trow">
                  <i class=${row.tone}></i> <span>${row.name}</span> <span class="w">${row.value}</span>
                </div>`,
            )}`
        : nothing}
    </div>`;
}

/** Pointer and keyboard on a chart: they pick the time the tooltip tells. */
function reading(ctx: Context, line: Line, key: string) {
  const count = line.buckets.length;
  const current = (): number => (ctx.probe && ctx.probe.key === key ? ctx.probe.index : -1);
  const start = (): number => {
    const now = bucketAt(line, line.now);
    if (now >= 0) return now;
    for (let i = count - 1; i >= 0; i -= 1) if (line.buckets[i].known) return i;
    return 0;
  };
  return {
    pointer: (event: PointerEvent): void => {
      const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
      if (!box.width) return;
      const index = clamp(Math.floor(((event.clientX - box.left) / box.width) * count), 0, count - 1);
      ctx.setProbe({ key, index });
    },
    leave: (): void => ctx.setProbe(null),
    focus: (): void => {
      if (current() < 0) ctx.setProbe({ key, index: start() });
    },
    keydown: (event: KeyboardEvent): void => {
      const index = current() < 0 ? start() : current();
      let next = index;
      if (event.key === "ArrowLeft") next = index - 1;
      else if (event.key === "ArrowRight") next = index + 1;
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = count - 1;
      else if (event.key === "Escape") {
        ctx.setProbe(null);
        return;
      } else return;
      event.preventDefault();
      ctx.setProbe({ key, index: clamp(next, 0, count - 1) });
    },
  };
}

/** The frame of a chart: what is drawn, the marks over it and the hours under it. */
function plot(ctx: Context, line: Line, key: string, classes: string, drawing: TemplateResult): TemplateResult {
  const on = reading(ctx, line, key);
  return html`<div class="chart">
    <div
      class="plot ${classes}"
      role="group"
      tabindex="0"
      aria-label=${t(ctx.lang, "chart_label")}
      data-plot=${key}
      @pointerdown=${on.pointer}
      @pointermove=${on.pointer}
      @pointerleave=${on.leave}
      @focus=${on.focus}
      @blur=${on.leave}
      @keydown=${on.keydown}
    >
      ${drawing} ${overlay(ctx, line, key)}
    </div>
    ${hours(ctx, line)}
  </div>`;
}

/** What the colours of a chart mean: the loads it shows, the avoidable spill and the grid. */
export function legend(ctx: Context, line: Line, exported: boolean): Drawn {
  const { lang } = ctx;
  const keys: Array<[tone: string, name: string]> = line.loads.map((id): [string, string] => [
    toneOf(ctx, id),
    nameOf(ctx, line, id),
  ]);
  if (line.avoidable) keys.push(["hatch", t(lang, "legend_avoidable")]);
  if (exported && line.exported) keys.push(["spill", t(lang, "legend_exported")]);
  if (line.grid) keys.push(["gridc", t(lang, "legend_grid")]);
  if (line.limited) keys.push(["limited", t(lang, "legend_limited")]);
  if (exported && line.curtailed) keys.push(["curtail", t(lang, "legend_curtailed")]);
  if (!keys.length) return nothing;
  return html`<div class="keys chart-keys">
    ${keys.map(
      ([tone, name]) =>
        html`<div class="key" data-key=${name}><span class="dot sq ${tone}"></span><span class="ellipsis">${name}</span></div>`,
    )}
  </div>`;
}

/**
 * The curve of the surplus of the day: filled with what every load took, the
 * avoidable spill hatched, the rest of the export under the line, and the
 * grid below the axis.
 */
export function curve(ctx: Context, line: Line, key: string, classes: string): TemplateResult {
  const count = line.buckets.length;
  const base = line.grid ? HEIGHT * 0.8 : HEIGHT - 6;
  const scale = (base - 14) / Math.max(line.peak, FLOOR_W);
  const below = HEIGHT - base - 4;
  const now = line.now === null ? null : (place(line, line.now) / 100) * WIDTH;
  const ids = line.loads;
  const layers: TemplateResult[] = [];
  const tops: string[] = [];
  const held: string[] = [];
  // The stretches with the export limited, shaded behind everything else.
  const bands = limitedRuns(line).map((run) => {
    const left = (run.first / count) * WIDTH;
    let right = ((run.first + run.count) / count) * WIDTH;
    if (now !== null && now < right) right = Math.max(now, left + 2);
    return svg`<rect class="limit-band" x=${fixed(left)} y="0" width=${fixed(right - left)} height=${fixed(
      base,
    )}></rect>`;
  });

  // Stretches of consecutive buckets with data: a gap breaks the curve.
  let i = 0;
  while (i < count) {
    if (!line.buckets[i].known) {
      i += 1;
      continue;
    }
    let end = i;
    while (end + 1 < count && line.buckets[end + 1].known) end += 1;
    const stretch = line.buckets.slice(i, end + 1);
    const centre = (index: number): number => ((i + index + 0.5) / count) * WIDTH;
    const left = (i / count) * WIDTH;
    let right = ((end + 1) / count) * WIDTH;
    // The bucket that is not over yet ends at now.
    if (now !== null && now < right) right = Math.max(now, centre(stretch.length - 1));
    const xs = [left, ...stretch.map((_, index) => centre(index)), right];
    const padded = [stretch[0], ...stretch, stretch[stretch.length - 1]];
    const level = (value: (bucket: Bucket) => number): Point[] =>
      padded.map((bucket, index): Point => [xs[index], base - value(bucket) * scale]);
    const stacked = (upTo: number) => (bucket: Bucket): number =>
      ids.slice(0, upTo).reduce((sum, id) => sum + (bucket.taken[id] || 0), 0);
    const taken = stacked(ids.length);
    let lower = level(() => 0);
    ids.forEach((id, index) => {
      const upper = level(stacked(index + 1));
      layers.push(svg`<path class="area ${toneOf(ctx, id)}" d=${area(upper, lower)}></path>`);
      lower = upper;
    });
    const avoidable = level((bucket) => taken(bucket) + bucket.avoidable);
    const top = level((bucket) => Math.max(bucket.surplus, taken(bucket) + bucket.avoidable));
    if (line.exported) layers.push(svg`<path class="area spill" d=${area(top, avoidable)}></path>`);
    if (line.avoidable) {
      layers.push(svg`<path class="area avoid" d=${area(avoidable, lower)}></path>
        <path d=${area(avoidable, lower)} fill="url(#ss-hatch-${key})"></path>`);
    }
    if (line.curtailed) {
      // What the inverter held back, estimated: over the surplus that was measured.
      const possible = level(
        (bucket) => Math.max(bucket.surplus, taken(bucket) + bucket.avoidable) + bucket.curtailed,
      );
      layers.push(svg`<path class="area curtail" d=${area(possible, top)}></path>`);
      const any = padded.map((bucket) => bucket.curtailed >= 1);
      const from = any.indexOf(true);
      if (from >= 0) held.push(along(possible.slice(Math.max(from - 1, 0), any.lastIndexOf(true) + 2), true));
    }
    if (line.grid) {
      const grid = level(() => 0).map(
        ([x], index): Point => [x, base + Math.min(padded[index].import * scale, below)],
      );
      layers.push(svg`<path class="area gridc" d=${area(level(() => 0), grid)}></path>`);
    }
    // The line of the surplus, without the hours in which there was none.
    const sunny = top.map(([, y]) => y < base - 0.5);
    const first = sunny.indexOf(true);
    if (first >= 0) tops.push(along(top.slice(Math.max(first - 1, 0), sunny.lastIndexOf(true) + 2), true));
    i = end + 1;
  }
  return plot(
    ctx,
    line,
    key,
    `curve ${classes}`,
    html`<svg viewBox="0 0 ${WIDTH} ${HEIGHT}" preserveAspectRatio="none" aria-hidden="true">
      <defs>
        <pattern
          id="ss-hatch-${key}"
          width="14"
          height="14"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(40)"
        >
          <rect class="hatch-ink" width="6" height="14"></rect>
        </pattern>
      </defs>
      ${bands} ${layers}
      <path class="axis" d="M0 ${fixed(base)}H${WIDTH}"></path>
      ${held.map((d) => svg`<path class="curtail-line" d=${d}></path>`)}
      ${tops.map((d) => svg`<path class="surplus" d=${d}></path>`)}
    </svg>`,
  );
}

/**
 * The strip of the day: what each stretch went to, one colour per load. The
 * stretches with the export limited are marked over them, so a loaded stretch
 * does not hide it.
 */
export function strip(ctx: Context, line: Line, key: string): TemplateResult {
  const count = line.buckets.length;
  const end = line.now === null ? 100 : place(line, line.now);
  return plot(
    ctx,
    line,
    key,
    "strip",
    html`<div class="strip-bar" aria-hidden="true">
      ${runs(line).map((run) => {
        if (!run.kinds.length) return nothing;
        const left = (run.first / count) * 100;
        // The stretch that is not over yet ends at now.
        const width = Math.min(((run.first + run.count) / count) * 100, Math.max(end, left + 0.4)) - left;
        // What shared a stretch shares its height.
        const share = 100 / run.kinds.length;
        return run.kinds.map((kind, index) => {
          const id = kind.indexOf("load:") === 0 ? kind.slice(5) : null;
          const tone = id ? toneOf(ctx, id) : kind === "avoidable" ? "hatch" : "gridc";
          return html`<i
            class=${tone}
            data-run=${id ? nameOf(ctx, line, id) : kind}
            style="left:${left.toFixed(2)}%;width:${width.toFixed(2)}%;top:${(share * index).toFixed(
              2,
            )}%;height:${share.toFixed(2)}%"
          ></i>`;
        });
      })}
      ${limitedRuns(line).map((run) => {
        const left = (run.first / count) * 100;
        const width = Math.min(((run.first + run.count) / count) * 100, Math.max(end, left + 0.4)) - left;
        return html`<i class="limit-band" data-limited style="left:${left.toFixed(2)}%;width:${width.toFixed(
          2,
        )}%;top:0;height:100%"></i>`;
      })}
    </div>`,
  );
}
