/** The sections of the card: one function per style, each drawing from the model. */

import { html, nothing, svg, type TemplateResult } from "lit";

import { curve, legend, strip } from "./charts";
import { figuresOf } from "./config";
import { tap, type Context, type Drawn, type Renderer } from "./context";
import { clamp } from "./data";
import { ago, known, label, num, percent, t, watts, type TextKey } from "./i18n";
import { pickLoads, type LoadModel, type MetricKey, type Model } from "./model";
import type { FigureKey, Metric, SectionConfig } from "./types";

const ICONS = {
  // The sun over the split: the mark of SolarSplit.
  mark: html`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="9" r="3.6" fill="currentColor" stroke="none"></circle>
    <path d="M12 2.2v1.6M5.6 4.6l1.1 1.1M18.4 4.6l-1.1 1.1M3.2 10h1.6M19.2 10h1.6"></path>
    <path d="M12 15v6.3M12 15c0 2.6-2 3.7-5 3.7V21.3M12 15c0 2.6 2 3.7 5 3.7V21.3" stroke-linejoin="round"></path>
  </svg>`,
  info: html`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="12" r="9"></circle>
    <path d="M12 11v5.5M12 7.6v.1"></path>
  </svg>`,
  sun: html`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="12" r="4.2" fill="currentColor" stroke="none"></circle>
    <path d="M12 2.5v2.2M12 19.300v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.300l1.5 1.500M17.2 17.200l1.5 1.500M5.3 18.700l1.5-1.500M17.2 6.800l1.5-1.5"></path>
  </svg>`,
  arrow: html`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M4 12h15M13.5 6.500L19 12l-5.5 5.5"></path>
  </svg>`,
  clock: html`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="12" r="9"></circle>
    <path d="M12 7v5l3.2 2"></path>
  </svg>`,
};

// ----------------------------------------------------------------------
// Header
// ----------------------------------------------------------------------

function modeTone(model: Model): string {
  if (model.mode === "normal") return "ok";
  if (model.mode === "no_solar") return "";
  if (model.mode === null) return "";
  return "sun";
}

function modeText(ctx: Context): string {
  const { model, lang } = ctx;
  const name = label(lang, "mode", model.mode);
  return model.shadow ? `${name} · ${t(lang, "shadow")}` : name;
}

/** Why the export is limited, or "" when the reason is not known. */
function limitReason(ctx: Context): string {
  const { model, lang } = ctx;
  const key = `export_reason_${model.exportReason}`;
  return model.exportReason && known(key) ? t(lang, key) : "";
}

/** The chip of the header while the export is limited: it says why, and opens its entity. */
function limitChip(ctx: Context): TemplateResult | null {
  const { model, lang } = ctx;
  if (!model.exportLimited || model.mode !== "zero_injection") return null;
  const reason = limitReason(ctx);
  let text = reason ? t(lang, "export_chip", { reason }) : t(lang, "mode_zero_injection");
  if (model.shadow) text = `${text} · ${t(lang, "shadow")}`;
  return tap(
    ctx,
    model.exportEntity || model.modeEntity,
    "pill sun limit",
    text,
    html`<span data-export-chip>${text}</span>`,
  );
}

const headerFull: Renderer = (ctx) => {
  const { model, lang } = ctx;
  const line =
    model.assigned === null && model.free === null
      ? ""
      : model.free === null
        ? t(lang, "header_assigned", { assigned: watts(lang, model.assigned) })
        : t(lang, "header_line", { budget: watts(lang, model.free), assigned: watts(lang, model.assigned) });
  return html`<div class="header full">
    <div class="mark">${ICONS.mark}</div>
    ${tap(
      ctx,
      model.budgetEntity,
      "head",
      ctx.title,
      html`<div class="title ellipsis">${ctx.title}</div>
        ${line ? html`<div class="sub ellipsis">${line}</div>` : nothing}`,
    )}
    ${limitChip(ctx) ||
    tap(ctx, model.modeEntity, `pill ${modeTone(model)}`, modeText(ctx), html`${modeText(ctx)}`)}
  </div>`;
};

const headerMinimal: Renderer = (ctx) =>
  html`<div class="header minimal">
    <div class="title ellipsis">${ctx.title}</div>
    ${tap(
      ctx,
      ctx.model.modeEntity,
      "status",
      modeText(ctx),
      html`<span class="dot ${modeTone(ctx.model)}"></span><span>${modeText(ctx)}</span>`,
    )}
  </div>`;

// ----------------------------------------------------------------------
// Hero
// ----------------------------------------------------------------------

const METRIC_NAME: Record<MetricKey, TextKey> = {
  day_score: "metric_day_score",
  solar_use: "metric_solar_use",
  objectives_met: "metric_objectives_met",
  no_grid: "metric_no_grid",
};
/** The three values of the hero: colour and name. */
const TRIO: Array<[MetricKey, string]> = [
  ["solar_use", "sun"],
  ["objectives_met", "blue"],
  ["no_grid", "ok"],
];

function chosen(section: SectionConfig): Metric {
  return section.metric || "day_score";
}

/** The big figure: the value, or "no data yet" when it is unknown (never 0 %). */
function bigFigure(ctx: Context, metric: MetricKey): TemplateResult {
  const { model, lang } = ctx;
  const value = model.metrics[metric].value;
  const name =
    model.period === "7d"
      ? `${t(lang, METRIC_NAME[metric])} · ${t(lang, "period_7d")}`
      : t(lang, METRIC_NAME[metric]);
  if (value === null) {
    return html`<div class="big none">—</div>
      <div class="caption">${t(lang, "no_data_yet")}</div>`;
  }
  return html`<div class="big">${num(lang, Math.round(value))}<small>%</small></div>
    <div class="caption">${name}</div>`;
}

function ring(radius: number, value: number | null, tone: string): TemplateResult {
  const length = 2 * Math.PI * radius;
  const share = value === null ? 0 : clamp(value, 0, 100) / 100;
  return svg`<circle class="ring-track" cx="100" cy="100" r=${radius} stroke-width="11"></circle>
    ${
      share > 0.004
        ? svg`<circle
            class="ring ${tone}"
            cx="100"
            cy="100"
            r=${radius}
            stroke-width="11"
            stroke-dasharray="${(length * share).toFixed(1)} ${length.toFixed(1)}"
            transform="rotate(-90 100 100)"
          ></circle>`
        : nothing
    }`;
}

const heroRings: Renderer = (ctx, section) => {
  const { model, lang } = ctx;
  const metric = chosen(section);
  const radii = [88, 72, 56];
  return html`<div class="hero hero-rings" data-metric=${metric}>
    ${tap(
      ctx,
      model.metrics[metric].entity,
      "dial",
      t(lang, METRIC_NAME[metric]),
      html`<svg viewBox="0 0 200 200" aria-hidden="true">
          ${TRIO.map(([key, tone], index) => ring(radii[index], model.metrics[key].value, tone))}
        </svg>
        <div class="centre">${bigFigure(ctx, metric)}</div>`,
    )}
    <div class="legend">
      ${TRIO.map(([key, tone]) =>
        tap(
          ctx,
          model.metrics[key].entity,
          `item ${key === metric ? "chosen" : ""}`,
          t(lang, METRIC_NAME[key]),
          html`<span class="dot ${tone === "blue" ? "c1" : tone}"></span>
            <span class="name ellipsis">${t(lang, METRIC_NAME[key])}</span>
            <span class="value" data-value=${key}>${percent(lang, model.metrics[key].value)}</span>`,
        ),
      )}
    </div>
  </div>`;
};

/** The chosen figure against the mean of 7 days (or today under the mean, when the mean is shown). */
function comparison(ctx: Context, metric: MetricKey): Drawn {
  const { model, lang } = ctx;
  const { today, average } = model.metrics[metric];
  if (model.period === "7d") {
    if (today === null) return nothing;
    return html`<div class="compare">${t(lang, "today_value", { value: percent(lang, today) })}</div>`;
  }
  if (today === null || average === null) return nothing;
  const points = Math.round(today - average);
  if (points === 0) return html`<div class="compare">${t(lang, "same_as_average")}</div>`;
  return html`<div class="compare ${points > 0 ? "up" : "down"}">
    ${t(lang, Math.abs(points) === 1 ? "vs_average_one" : "vs_average", {
      arrow: points > 0 ? "▲" : "▼",
      points: num(lang, Math.abs(points)),
    })}
  </div>`;
}

// A 270° arc, open at the bottom.
const GAUGE_ARC = "M43.43 156.57 A80 80 0 1 1 156.57 156.57";

const heroGauge: Renderer = (ctx, section) => {
  const { model, lang } = ctx;
  const metric = chosen(section);
  const { value } = model.metrics[metric];
  const compare = comparison(ctx, metric);
  const share = value === null ? 0 : clamp(value, 0, 100);
  return html`<div class="hero hero-gauge" data-metric=${metric}>
    ${tap(
      ctx,
      model.metrics[metric].entity,
      "gauge",
      t(lang, METRIC_NAME[metric]),
      html`<svg viewBox="0 0 200 172" aria-hidden="true">
          <defs>
            <linearGradient id="ss-gauge" gradientUnits="userSpaceOnUse" x1="24" y1="0" x2="176" y2="0">
              <stop offset="0" stop-color="#006FFF"></stop>
              <stop offset="0.55" stop-color="#3D8BFF"></stop>
              <stop offset="1" stop-color="#FFB547"></stop>
            </linearGradient>
          </defs>
          <path class="ring-track" d=${GAUGE_ARC} stroke-width="14" stroke-linecap="round"></path>
          ${share > 0.4
            ? svg`<path
                class="gauge-value"
                d=${GAUGE_ARC}
                stroke="url(#ss-gauge)"
                stroke-width="14"
                pathLength="100"
                stroke-dasharray="${share.toFixed(1)} 100"
              ></path>`
            : nothing}
        </svg>
        <div class="centre">${bigFigure(ctx, metric)}</div>`,
    )}
    ${compare}
    <div class="trio">
      ${TRIO.map(([key, tone]) =>
        tap(
          ctx,
          model.metrics[key].entity,
          "cell",
          t(lang, METRIC_NAME[key]),
          html`<div class="v" data-value=${key}>${percent(lang, model.metrics[key].value)}</div>
            <div class="k ellipsis">
              <i class=${tone === "blue" ? "c1" : `dot ${tone}`}></i>${t(
                lang,
                key === "objectives_met"
                  ? "metric_objectives_short"
                  : key === "solar_use"
                    ? "metric_solar_use_short"
                    : METRIC_NAME[key],
              )}
            </div>`,
        ),
      )}
    </div>
  </div>`;
};

/** What the grid gives or takes now; nothing when it is not known. */
function gridNow(ctx: Context): Drawn {
  const { model, lang } = ctx;
  if (model.grid === null) return nothing;
  const exporting = model.grid < 0;
  return tap(
    ctx,
    model.budgetEntity,
    `gridnow ${exporting ? "" : "in"}`,
    t(lang, exporting ? "grid_to_now" : "grid_from_now", { power: watts(lang, Math.abs(model.grid)) }),
    html`<span data-value="grid_now"
      >${t(lang, exporting ? "grid_to_now" : "grid_from_now", { power: watts(lang, Math.abs(model.grid)) })}</span
    >`,
  );
}

const heroCurve: Renderer = (ctx, section) => {
  const { model, lang, line } = ctx;
  const metric = chosen(section);
  return html`<div class="hero hero-curve" data-metric=${metric}>
    <div class="top">
      ${tap(
        ctx,
        model.metrics[metric].entity,
        "figure-block",
        t(lang, METRIC_NAME[metric]),
        html`${bigFigure(ctx, metric)}`,
      )}
      ${gridNow(ctx)}
    </div>
    ${line ? html`${curve(ctx, line, "hero", "")} ${legend(ctx, line, true)}` : nothing}
  </div>`;
};

const heroNumber: Renderer = (ctx, section) => {
  const { model, lang } = ctx;
  const metric = chosen(section);
  return html`<div class="hero hero-number" data-metric=${metric}>
    ${tap(
      ctx,
      model.metrics[metric].entity,
      "figure-block",
      t(lang, METRIC_NAME[metric]),
      html`${bigFigure(ctx, metric)}`,
    )}
    ${comparison(ctx, metric)}
  </div>`;
};

// ----------------------------------------------------------------------
// Surplus now
// ----------------------------------------------------------------------

/** Marks the load whose state has just changed. */
function pulse(ctx: Context, load: LoadModel): string {
  return ctx.pulsing.has(load.id) ? "pulse" : "";
}

const splitFlow: Renderer = (ctx) => {
  const { model, lang } = ctx;
  const running = model.loads.filter((load) => load.running);
  const free = model.free || 0;
  const total = running.reduce((sum, load) => sum + (load.power || 0), 0) + free;
  const known = model.budget !== null || running.length > 0;
  const arrow = html`<span class="arrow" aria-hidden="true">${ICONS.arrow}</span>`;
  return html`<div class="split split-flow">
    <div class="flow">
      <div class="node source">
        ${ICONS.sun}
        <span class="ellipsis">${t(lang, "flow_sun")}</span>
        <b data-value="split_total">${known ? watts(lang, total) : "—"}</b>
      </div>
      ${running.map(
        (load, index) =>
          html`<span class="hop"
            >${index === 0 ? arrow : nothing}${tap(
              ctx,
              load.entity,
              `node chip ${pulse(ctx, load)}`,
              `${load.name} ${watts(lang, load.power)}`,
              html`<span class="dot ${load.tone}"></span>
                <span class="ellipsis">${load.name}</span>
                <b>${watts(lang, load.power)}</b>`,
            )}</span
          >`,
      )}
      ${free > 0
        ? html`<span class="hop"
            >${arrow}${tap(
              ctx,
              model.budgetEntity,
              "node chip left",
              `${t(lang, "split_free")} ${watts(lang, free)}`,
              html`<span class="dot cfree"></span>
                <span class="ellipsis">${t(lang, "split_free")}</span>
                <b>${watts(lang, free)}</b>`,
            )}</span
          >`
        : nothing}
    </div>
    ${running.length || free > 0 ? nothing : html`<div class="empty">${t(lang, "split_none")}</div>`}
  </div>`;
};

const splitBar: Renderer = (ctx) => {
  const { model, lang } = ctx;
  const running = model.loads.filter((load) => load.running);
  const free = model.free || 0;
  const parts: Array<{ name: string; power: number; tone: string; entity?: string; pulse: string }> =
    running.map((load) => ({
      name: load.name,
      power: load.power || 0,
      tone: load.tone,
      entity: load.entity,
      pulse: pulse(ctx, load),
    }));
  if (free > 0) {
    parts.push({ name: t(lang, "split_free"), power: free, tone: "cfree", entity: model.budgetEntity, pulse: "" });
  }
  const total = parts.reduce((sum, part) => sum + part.power, 0);
  return html`<div class="split split-bar">
    <div class="cap">
      <span>${t(lang, "split_title")}</span>
      <b data-value="split_total">${model.budget === null && !running.length ? "—" : watts(lang, total)}</b>
    </div>
    <div class="bar">
      ${parts.map((part) => html`<i class=${part.tone} style="flex-grow:${Math.max(Math.round(part.power), 1)}"></i>`)}
    </div>
    ${parts.length
      ? html`<div class="keys">
          ${parts.map((part) =>
            tap(
              ctx,
              part.entity,
              `key ${part.pulse}`,
              `${part.name} ${watts(lang, part.power)}`,
              html`<span class="dot ${part.tone}"></span>
                <span class="ellipsis">${part.name}</span>
                <span class="w">${watts(lang, part.power)}</span>`,
            ),
          )}
        </div>`
      : html`<div class="empty" style="margin-top:8px">${t(lang, "split_none")}</div>`}
  </div>`;
};

// ----------------------------------------------------------------------
// Loads
// ----------------------------------------------------------------------

/** The objective of a load in a few words, and whether it is met. */
function goal(ctx: Context, load: LoadModel): TemplateResult {
  const { lang } = ctx;
  const objective = load.objective;
  if (!objective) {
    if (load.reason === "waiting_request") {
      return html`<div class="goal muted">${t(lang, "objective_none_request")}</div>`;
    }
    return load.solar !== null && load.solar > 0
      ? html`<div class="goal muted">${num(lang, load.solar, 1)} kWh</div>`
      : html`<div class="goal muted">—</div>`;
  }
  const met = objective.value !== null && objective.value >= 99.95;
  let text: string;
  if (objective.type === "hours") {
    text =
      objective.done === null || objective.minimum === null
        ? percent(lang, objective.value)
        : t(lang, "objective_hours", {
            done: num(lang, Math.min(objective.done, 99), 1),
            minimum: num(lang, objective.minimum, objective.minimum % 1 ? 1 : 0),
          });
  } else if (objective.value === null) {
    text = objective.type === "request" ? t(lang, "objective_none_request") : "—";
  } else {
    text = t(lang, objective.type === "urgency" ? "objective_urgency" : "objective_request", {
      value: percent(lang, objective.value),
    });
  }
  const note = objective.blocked
    ? html`<em class="bad">${t(lang, "objective_blocked")}</em>`
    : objective.final
      ? html`<em>${t(lang, "objective_final")}</em>`
      : nothing;
  return html`<div class="goal ${met ? "met" : objective.value === null ? "muted" : ""}">${text}${note}</div>`;
}

function stateLine(ctx: Context, load: LoadModel): string {
  const { lang } = ctx;
  const name = label(lang, "state", load.state);
  return load.running ? `${name} · ${watts(lang, load.power)}` : name;
}

function priority(load: LoadModel): string {
  return load.priority === null ? "·" : String(load.priority);
}

const loadsBars: Renderer = (ctx, section) => {
  const loads = pickLoads(ctx.model, section.loads);
  if (!loads.length) return nothing;
  return html`<div class="loads loads-bars rows">
    ${loads.map((load) => {
      const objective = load.objective;
      const value = objective && objective.value !== null ? clamp(objective.value, 0, 100) : null;
      return tap(
        ctx,
        load.entity,
        `load ${pulse(ctx, load)}`,
        load.name,
        html`<span class="prio" title=${t(ctx.lang, "priority", { priority: priority(load) })}
            >${priority(load)}</span
          >
          <div class="name ellipsis" data-load=${load.name}>
            ${load.name}<small class="ellipsis">${stateLine(ctx, load)}</small>
          </div>
          ${goal(ctx, load)}
          ${objective
            ? html`<div class="track">
                <i class=${value !== null && value >= 99.95 ? "met" : ""} style="width:${value || 0}%"></i>
              </div>`
            : nothing}`,
      );
    })}
  </div>`;
};

/** The dot of a load: running, waiting, blocked, nobody asked, or just off. */
function dot(load: LoadModel): { tone: string; key: TextKey } {
  // Just started: nothing is known of the load yet, not even whether it is blocked.
  if (load.state === "starting") return { tone: "idle", key: "dot_starting" };
  if (load.running) return { tone: "ok live", key: "dot_running" };
  if (load.state === "waiting") return { tone: "sun", key: "dot_waiting" };
  if (load.state === "blocked" && load.reason === "waiting_request") return { tone: "idle", key: "dot_idle" };
  // Done for today is not a block: the load is just off.
  if (load.state === "blocked" && load.reason !== "target_reached") return { tone: "bad", key: "dot_blocked" };
  return { tone: "", key: "dot_off" };
}

const loadsPriorities: Renderer = (ctx, section) => {
  const loads = pickLoads(ctx.model, section.loads, true);
  if (!loads.length) return nothing;
  const { lang } = ctx;
  return html`<div class="loads loads-priorities prows">
    ${loads.map((load) => {
      const mark = dot(load);
      return tap(
        ctx,
        load.entity,
        `prow ${pulse(ctx, load)}`,
        load.name,
        html`<span class="n">${priority(load)}</span>
          <span class="dot ${mark.tone}" title=${t(lang, mark.key)} data-dot=${mark.key}></span>
          <div class="name ellipsis" data-load=${load.name}>
            ${load.name}<small class="ellipsis">${label(lang, "reason", load.reason)}</small>
          </div>
          <span class="w">${load.running ? watts(lang, load.power) : ""}</span>
          ${goal(ctx, load)}`,
      );
    })}
  </div>`;
};

const loadsRings: Renderer = (ctx, section) => {
  // A ring is the progress of an objective: the loads without one are left out.
  const loads = pickLoads(ctx.model, section.loads).filter((load) => load.objective !== null);
  if (!loads.length) return nothing;
  const { lang } = ctx;
  const radius = 26;
  const length = 2 * Math.PI * radius;
  return html`<div class="loads loads-rings">
    ${loads.map((load) => {
      const objective = load.objective!;
      const share = objective.value === null ? 0 : clamp(objective.value, 0, 100) / 100;
      const tone = objective.blocked ? "bad" : share >= 0.9995 ? "ok" : "blue";
      return tap(
        ctx,
        load.entity,
        `lring ${pulse(ctx, load)}`,
        load.name,
        html`<div class="lring-dial">
            <svg viewBox="0 0 64 64" aria-hidden="true">
              <circle class="ring-track" cx="32" cy="32" r=${radius} stroke-width="6"></circle>
              ${share > 0.004
                ? svg`<circle
                    class="ring ${tone}"
                    cx="32"
                    cy="32"
                    r=${radius}
                    stroke-width="6"
                    stroke-dasharray="${(length * share).toFixed(1)} ${length.toFixed(1)}"
                    transform="rotate(-90 32 32)"
                  ></circle>`
                : nothing}
            </svg>
            <span class="pct" data-ring=${load.name}
              >${objective.value === null ? "—" : num(lang, Math.round(objective.value))}</span
            >
          </div>
          <div class="name ellipsis" data-load=${load.name}>${load.name}</div>
          ${goal(ctx, load)}`,
      );
    })}
  </div>`;
};

// ----------------------------------------------------------------------
// Figures
// ----------------------------------------------------------------------

interface Figure {
  key: FigureKey;
  name: string;
  value: string;
  unit: string;
  detail: string;
  tone: string;
  entity?: string;
}

/** A figure, or null when its entity does not exist (savings without a price sensor). */
function figure(ctx: Context, key: FigureKey): Figure | null {
  const { model, lang } = ctx;
  const period = t(lang, model.period === "7d" ? "period_7d" : "period_today");
  const name = t(lang, `figure_${key}` as TextKey);
  const energy = (value: number | null): string => num(lang, value, value !== null && value >= 100 ? 0 : 2);
  switch (key) {
    case "savings":
      if (!model.savings.available) return null;
      return {
        key,
        name,
        value: num(lang, model.savings.value, 2),
        unit: model.currency,
        detail: period,
        tone: "ok",
        entity: model.savings.entity,
      };
    case "avoidable_spill":
      if (!model.avoidableSpill.available) return null;
      return {
        key,
        name,
        value: energy(model.avoidableSpill.value),
        unit: "kWh",
        detail:
          model.spillTotal === null
            ? period
            : t(lang, "detail_of_exported", { energy: num(lang, model.spillTotal, 1) }),
        tone: "sun",
        entity: model.avoidableSpill.entity,
      };
    case "grid_with_sun":
      if (!model.gridWithSun.available) return null;
      return {
        key,
        name,
        value: energy(model.gridWithSun.value),
        unit: "kWh",
        detail: t(lang, "detail_managed_loads"),
        tone: "grid",
        entity: model.gridWithSun.entity,
      };
    case "budget":
      if (!model.budgetEntity) return null;
      return {
        key,
        name,
        value: num(lang, model.budget === null ? null : Math.round(model.budget)),
        unit: "W",
        detail:
          model.assigned === null
            ? t(lang, "detail_now")
            : t(lang, "detail_assigned", { power: watts(lang, model.assigned) }),
        tone: "",
        entity: model.budgetEntity,
      };
    case "solar_used":
      if (!model.solarUsed.available) return null;
      return {
        key,
        name,
        value: energy(model.solarUsed.value),
        unit: "kWh",
        detail:
          model.production.value === null
            ? period
            : t(lang, "detail_of_produced", { energy: num(lang, model.production.value, 1) }),
        tone: "",
        entity: model.solarUsed.entity,
      };
    case "curtailed":
      if (!model.curtailed.available) return null;
      return {
        key,
        name,
        value: energy(model.curtailed.value),
        unit: "kWh",
        detail: t(lang, model.period === "7d" ? "detail_estimated_7d" : "detail_estimated"),
        tone: "bad",
        entity: model.curtailed.entity,
      };
    case "production":
      if (!model.production.available) return null;
      return {
        key,
        name,
        value: energy(model.production.value),
        unit: "kWh",
        detail: period,
        tone: "",
        entity: model.production.entity,
      };
    default:
      return null;
  }
}

function figures(ctx: Context, section: SectionConfig): Figure[] {
  return figuresOf(section)
    .map((key) => figure(ctx, key))
    .filter((item): item is Figure => item !== null);
}

const figuresTiles: Renderer = (ctx, section) => {
  const list = figures(ctx, section);
  if (!list.length) return nothing;
  return html`<div class="figures figures-tiles tiles">
    ${list.map((item) =>
      tap(
        ctx,
        item.entity,
        "tile",
        item.name,
        html`<div class="k ellipsis">${item.name}</div>
          <div class="v ${item.tone}" data-figure=${item.key}>${item.value}<small>${item.unit}</small></div>
          <div class="d ellipsis">${item.detail}</div>`,
      ),
    )}
  </div>`;
};

const figuresRow: Renderer = (ctx, section) => {
  // A row holds three at the most.
  const list = figures(ctx, section).slice(0, 3);
  if (!list.length) return nothing;
  return html`<div
    class="figures figures-row figrow"
    style="grid-template-columns:repeat(${list.length},minmax(0,1fr))"
  >
    ${list.map((item) =>
      tap(
        ctx,
        item.entity,
        "cell",
        item.name,
        html`<div class="k ellipsis">${item.name}</div>
          <div class="v ${item.tone}" data-figure=${item.key}>${item.value}<small>${item.unit}</small></div>`,
      ),
    )}
  </div>`;
};

const figuresInline: Renderer = (ctx, section) => {
  // Three at the most, like the row, without a box.
  const list = figures(ctx, section).slice(0, 3);
  if (!list.length) return nothing;
  return html`<div
    class="figures figures-inline figinline"
    style="grid-template-columns:repeat(${list.length},minmax(0,1fr))"
  >
    ${list.map((item) =>
      tap(
        ctx,
        item.entity,
        "cell",
        item.name,
        html`<div class="v ${item.tone}" data-figure=${item.key}>${item.value}<small>${item.unit}</small></div>
          <div class="k ellipsis">${item.name}</div>`,
      ),
    )}
  </div>`;
};

// ----------------------------------------------------------------------
// Timeline
// ----------------------------------------------------------------------

function timeline(ctx: Context, style: string): Drawn {
  const { line, lang } = ctx;
  // Nothing measured in the hours of the day: nothing to draw.
  if (!line) return nothing;
  return html`<div class="timeline timeline-${style}">
    <div class="cap"><span>${t(lang, "timeline_title")}</span></div>
    ${style === "curve" ? curve(ctx, line, "timeline", "small") : strip(ctx, line, "timeline")}
    ${legend(ctx, line, style === "curve")}
  </div>`;
}

const timelineStrip: Renderer = (ctx) => timeline(ctx, "strip");
const timelineCurve: Renderer = (ctx) => timeline(ctx, "curve");

// ----------------------------------------------------------------------
// Footer
// ----------------------------------------------------------------------

/** Reasons for which a load that is off is only waiting. */
const WAITING = new Set([
  "on_delay",
  "min_off_time",
  "settling",
  "waiting_higher",
  "no_budget",
  "source_change",
  "fits",
]);

function lowerFirst(text: string): string {
  return text.charAt(0).toLowerCase() + text.slice(1);
}

/** What SolarSplit is doing and why, from the mode, the last switch and the loads. */
export function sentence(ctx: Context): string {
  const { model, lang } = ctx;
  if (model.mode === null) return t(lang, "footer_unknown");
  if (model.mode === "paused") return t(lang, "footer_paused");
  if (model.mode === "starting") return t(lang, "footer_starting");
  const parts: string[] = [];
  if (model.mode === "zero_injection") {
    const why = limitReason(ctx);
    parts.push(
      why ? t(lang, "footer_export_limited", { reason: lowerFirst(why) }) : t(lang, "footer_export_limited_plain"),
    );
    if (model.curtailment !== null && model.curtailment >= 1) {
      parts.push(t(lang, "footer_curtailment", { power: watts(lang, model.curtailment) }));
    }
    // Without export control SolarSplit only waits: every load is paused.
    if (!model.loads.length || model.loads.some((load) => load.reason === "paused")) {
      parts.push(t(lang, "footer_zero_injection"));
      if (model.shadow) parts.push(t(lang, "footer_shadow"));
      return parts.join(" ");
    }
  } else if (model.measuring) parts.push(t(lang, "footer_measuring"));
  const reason = (load: LoadModel): string => lowerFirst(label(lang, "reason", load.reason));
  if (model.mode === "no_solar") {
    const filling = model.loads.find(
      (load) => load.running && (load.reason || "").indexOf("grid_fill") === 0,
    );
    parts.push(
      filling ? t(lang, "footer_no_solar_fill", { load: filling.name }) : t(lang, "footer_no_solar"),
    );
  } else {
    const running = model.loads.filter((load) => load.running);
    if (running.length) {
      parts.push(
        t(lang, "footer_sharing", {
          power: watts(
            lang,
            running.reduce((sum, load) => sum + (load.power || 0), 0),
          ),
          loads: running
            .map((load) => t(lang, "load_power", { load: load.name, power: watts(lang, load.power) }))
            .join(", "),
        }),
      );
    } else if (model.free !== null && model.free > 0) {
      parts.push(t(lang, "footer_free", { power: watts(lang, model.free) }));
    } else parts.push(t(lang, "footer_no_surplus"));
    const blocked = model.loads.find((load) => load.state === "blocked" && load.reason === "switched_off");
    const waiting = model.loads.find(
      (load) => load.managed && !load.running && WAITING.has(load.reason || ""),
    );
    const objectives = model.loads.filter((load) => load.objective && load.objective.counted);
    if (blocked) parts.push(t(lang, "footer_blocked", { load: blocked.name, reason: reason(blocked) }));
    else if (waiting) parts.push(t(lang, "footer_waits", { load: waiting.name, reason: reason(waiting) }));
    else if (
      objectives.length &&
      objectives.every((load) => load.objective!.value !== null && load.objective!.value >= 99.95)
    ) {
      parts.push(t(lang, "footer_all_met"));
    }
  }
  const last = model.last;
  if (last && last.time !== null && last.load && ctx.now - last.time < 10 * 60000) {
    parts.push(
      t(lang, "footer_last", {
        ago: ago(lang, last.time, ctx.now),
        load: last.load,
        action: lowerFirst(label(lang, "action", last.action)),
      }),
    );
  }
  if (model.shadow) parts.push(t(lang, "footer_shadow"));
  return parts.join(" ");
}

const footerSentence: Renderer = (ctx) =>
  html`<div class="footer footer-sentence">
    ${ICONS.info}
    <div data-sentence>${sentence(ctx)}</div>
  </div>`;

const footerLastDecision: Renderer = (ctx) => {
  const { model, lang } = ctx;
  const last = model.last;
  const body = !last
    ? html`${t(lang, "last_none")}`
    : html`<b
          >${t(lang, "last_line", {
            action: label(lang, "action", last.action),
            load: last.load || "—",
          })}</b
        >${last.time !== null ? html` · ${ago(lang, last.time, ctx.now)}` : nothing}${last.shadow
          ? html` · ${t(lang, "simulated")}`
          : nothing}
        ${last.reason ? html`<div>${label(lang, "reason", last.reason)}</div>` : nothing}`;
  return tap(
    ctx,
    model.lastEntity,
    "footer footer-last",
    t(lang, "last_decision"),
    html`${ICONS.clock}
      <div data-last>
        <div>${t(lang, "last_decision")}</div>
        ${body}
      </div>`,
  );
};

// ----------------------------------------------------------------------

/** Every style, by section and style. */
export const RENDERERS: Record<string, Record<string, Renderer>> = {
  header: { full: headerFull, minimal: headerMinimal },
  hero: { rings: heroRings, gauge: heroGauge, curve: heroCurve, number: heroNumber },
  split_now: { bar: splitBar, flow: splitFlow },
  loads: { bars: loadsBars, priorities: loadsPriorities, rings: loadsRings },
  figures: { tiles: figuresTiles, row: figuresRow, inline: figuresInline },
  timeline: { strip: timelineStrip, curve: timelineCurve },
  footer: { sentence: footerSentence, last_decision: footerLastDecision },
};
