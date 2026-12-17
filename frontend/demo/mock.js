// A stand-in for Home Assistant: the states of a SolarSplit entry at a few
// moments of a day, and its websocket commands. Example data, generic loads.
// Kept to ES2019: the smoke test loads it in an old Chromium.

const ENTRY = "demo_entry";
const IDS = {
  solar_used_today: "sensor.solarsplit_solar_used_today",
  avoidable_spill_today: "sensor.solarsplit_avoidable_spill_today",
  grid_with_sun_today: "sensor.solarsplit_grid_with_sun_today",
  solar_use: "sensor.solarsplit_solar_use",
  objectives_met: "sensor.solarsplit_objectives_met",
  day_score: "sensor.solarsplit_day_score",
  savings_today: "sensor.solarsplit_savings_today",
  budget: "sensor.solarsplit_available_budget",
  assigned_power: "sensor.solarsplit_assigned_power",
  mode: "sensor.solarsplit_mode",
  last_decision: "sensor.solarsplit_last_decision",
  active: "switch.solarsplit_surplus_management",
  export: "select.solarsplit_export",
  export_limited: "binary_sensor.solarsplit_export_limited",
  export_reason: "sensor.solarsplit_export_limit_reason",
  curtailment: "sensor.solarsplit_estimated_curtailment",
  curtailed_today: "sensor.solarsplit_curtailed_energy_today",
};

const LOADS = [
  { id: "load_heater", name: "Water heater", slug: "water_heater", watts: 1030 },
  { id: "load_pump", name: "Pool pump", slug: "pool_pump", watts: 530, minimum: 4 },
  { id: "load_ac", name: "Living room A/C", slug: "living_room_a_c", watts: 900 },
  { id: "load_rail", name: "Towel rail", slug: "towel_rail", watts: 300 },
];

function loadIds(load) {
  const ids = {
    load_state: `sensor.${load.slug}_state`,
    load_reason: `sensor.${load.slug}_reason`,
    on_today: `sensor.${load.slug}_time_on_today`,
    managed: `switch.${load.slug}_manage`,
    priority: `number.${load.slug}_priority`,
  };
  if (load.minimum) {
    ids.objective_pending = `sensor.${load.slug}_pending_hours`;
    ids.objective_deadline = `sensor.${load.slug}_deadline`;
  }
  return ids;
}

// The last 7 days, oldest first, as the day score sensor keeps them.
const HISTORY = [
  [5.9, 0.62, 0.21, 13.1, 4.4, 1.02, 90.5, 74.0, 83.9],
  [7.1, 0.18, 0.08, 15.4, 3.1, 1.31, 97.5, 100.0, 98.5],
  [2.2, 0.05, 0.42, 5.6, 0.4, 0.38, 97.8, 71.0, 87.1],
  [6.4, 1.1, 0.15, 14.2, 5.0, 1.15, 85.3, 80.0, 83.2],
  [6.8, 0.33, 0.1, 14.9, 3.6, 1.24, 95.4, 91.0, 93.6],
  [4.1, 0.9, 0.3, 9.8, 2.9, 0.71, 82.0, 76.0, 79.6],
  [6.6, 0.48, 0.11, 14.6, 3.8, 1.2, 93.2, 95.0, 93.9],
].map((day, index) => ({
  date: `2026-06-${String(8 + index).padStart(2, "0")}`,
  solar_used: day[0],
  spill_avoidable: day[1],
  grid_with_sun: day[2],
  production: day[3],
  spill_total: day[4],
  savings: day[5],
  solar_use: day[6],
  objectives_met: day[7],
  day_score: day[8],
  curtailed: [0, 1.4, 0, 2.1, 0.6, 0, 1.2][index],
}));

function average(key) {
  const values = HISTORY.map((day) => day[key]);
  return Math.round((values.reduce((sum, value) => sum + value, 0) / values.length) * 10) / 10;
}

/** What every case sets: time of day and the state of the loop and of each load. */
const CASES = {
  // A sunny early afternoon: two loads share the surplus and a third one waits.
  day: {
    time: "13:40",
    mode: "normal",
    budget: 1840,
    assigned: 1560,
    solar_used: 6.42,
    spill: [0.41, 3.9],
    grid: 0.12,
    production: 14.8,
    savings: 1.18,
    percents: [94.0, 83.3, 89.7],
    loads: {
      load_heater: ["on", "limited", 1030, 1, { type: "urgency", value: 100, counted: true }, 3.9],
      load_pump: ["on", "fits", 530, 2, { type: "hours", value: 65, counted: true }, 1.9, [2.6, 4]],
      load_ac: ["blocked", "waiting_request", 0, 3, null, 0],
      load_rail: ["waiting", "on_delay", 0, 4, null, 0.62],
    },
    last: ["turn_on", "Pool pump", "fits", 12],
  },
  // Before the first sun: nothing to judge yet.
  night: {
    time: "06:30",
    mode: "no_solar",
    budget: -420,
    assigned: 0,
    solar_used: 0,
    spill: [0, 0],
    grid: 0,
    production: null,
    savings: null,
    percents: [null, null, null],
    loads: {
      load_heater: ["off", "no_solar", 0, 1, { type: "urgency", value: null, counted: false }, 0],
      load_pump: ["off", "no_solar", 0, 2, { type: "hours", value: 0, counted: true }, 0, [0, 4]],
      load_ac: ["blocked", "waiting_request", 0, 3, null, 0],
      load_rail: ["off", "no_solar", 0, 4, null, 0],
    },
    last: ["turn_off", "Pool pump", "no_budget", 760],
  },
  // The pump was switched off by something else: SolarSplit will not switch it back on.
  blocked: {
    time: "12:10",
    mode: "normal",
    budget: 1620,
    assigned: 1030,
    solar_used: 2.1,
    spill: [1.74, 3.2],
    grid: 0.05,
    production: 8.9,
    savings: 0.39,
    percents: [54.7, 55.0, 54.8],
    loads: {
      load_heater: ["on", "full_power", 1030, 1, { type: "urgency", value: 100, counted: true }, 2.1],
      load_pump: [
        "blocked",
        "switched_off",
        0,
        2,
        { type: "hours", value: 10, counted: true, blocked: true },
        0,
        [0.4, 4],
      ],
      load_ac: ["blocked", "waiting_request", 0, 3, null, 0],
      load_rail: ["off", "no_budget", 0, 4, null, 0],
    },
    last: ["turn_on", "Pool pump", "fits", 190],
  },
  // The end of a good day: every objective met.
  evening: {
    time: "18:20",
    mode: "normal",
    budget: 90,
    assigned: 0,
    solar_used: 9.86,
    spill: [0.22, 4.6],
    grid: 0.07,
    production: 19.4,
    savings: 1.83,
    percents: [97.8, 100.0, 98.7],
    loads: {
      load_heater: ["off", "no_budget", 0, 1, { type: "urgency", value: 100, counted: true }, 5.2],
      load_pump: [
        "blocked",
        "target_reached",
        0,
        2,
        { type: "hours", value: 100, counted: true, final: true },
        3.1,
        [4.6, 4],
      ],
      load_ac: ["off", "no_budget", 0, 3, { type: "request", value: 100, counted: true }, 1.1],
      load_rail: ["off", "no_budget", 0, 4, null, 0.46],
    },
    last: ["turn_off", "Living room A/C", "no_budget", 48],
  },
};
// The sell price fell below the threshold before noon: SolarSplit limits the
// export of the inverter and keeps sharing what the loads can take.
CASES.limited = Object.assign({}, CASES.day, {
  mode: "zero_injection",
  budget: 1560,
  spill: [0.41, 2.3],
  export: { reason: "price", phase: "limited", curtailment: 1240, curtailed: 1.86, from: 11.5 },
});
// A long summer day, seen after dusk: the sun was up before 06:00 and after 20:00.
CASES.summer = Object.assign({}, CASES.evening, { time: "21:50", sun: [5.6, 16], budget: -380 });

function local(time, minutesAgo) {
  const [hours, minutes] = time.split(":").map(Number);
  const date = new Date();
  date.setHours(hours, minutes, 0, 0);
  return new Date(date.getTime() - (minutesAgo || 0) * 60000);
}

/** The line of the day: a bell of production, the loads over it and the grid at the ends. */
function line(scene) {
  const [rise, span] = scene.sun || [7, 12.5];
  const [hours, minutes] = scene.time.split(":").map(Number);
  const last = Math.floor((hours * 60 + minutes) / 5);
  const slots = [];
  for (let index = 0; index < 288; index += 1) {
    if (index > last) {
      slots.push(null);
      continue;
    }
    const hour = index / 12;
    const sun = Math.max(0, Math.sin(((hour - rise) / span) * Math.PI));
    // A few clouds around noon, the same every time.
    const cloud = hour > 11.7 && hour < 13 ? 1 - 0.24 * Math.abs(Math.sin((hour - 11.7) * 4.9)) : 1;
    const production = hour > rise && hour < rise + span ? Math.round(3600 * sun * sun * cloud) : 0;
    const loads = {};
    if (production > 1500 && hour < 15.5) loads.load_heater = 1030;
    if (production > 900 && hour > 10.5 && hour < 16.75) loads.load_pump = 530;
    if (production > 2000 && hour > 14.2 && hour < 15.4) loads.load_ac = 900;
    // The pool pump finishes its hours from the grid in the evening.
    if (hour > 18.75 && hour < 19.5) loads.load_pump = 530;
    const used = Object.values(loads).reduce((sum, value) => sum + value, 0);
    const net = production - 420 - used;
    const avoidable = net > 700 && hour > 9 && hour < 10.5;
    // While the export is limited the inverter produces what is consumed, no more.
    const limited = Boolean(scene.export) && hour >= scene.export.from && net > 0;
    slots.push({
      seconds: 300,
      production: limited ? production - net : production,
      export: limited ? 0 : Math.max(net, 0),
      import: Math.max(-net, 0),
      loads,
      avoidable,
      avoidable_spill: avoidable ? Math.min(net, 530) : 0,
      export_limited: limited,
      curtailed: limited ? net : 0,
    });
  }
  return slots;
}

/**
 * Build the mock. Options: `scene` (a key of CASES), `savings` (false: no
 * price sensor, so no savings entity), `shadow`, `paused`, `starting`, `unknown` (every
 * sensor unknown, as right after a restart), `fail` (an answer the card cannot
 * draw), `noEntry` (the websocket command fails), `empty` (a day without a
 * line), `language`, `server`, `timeFormat` (`12` or `24`), `dark`.
 */
export function createHass(options) {
  const scene = CASES[options.scene] || CASES.day;
  const now = local(scene.time);
  const states = {};
  const set = (entityId, state, attributes) => {
    states[entityId] = {
      entity_id: entityId,
      state: options.unknown && !entityId.startsWith("switch.") ? "unknown" : String(state),
      attributes: options.unknown ? {} : attributes || {},
      last_changed: now.toISOString(),
      last_updated: now.toISOString(),
    };
  };
  const value = (number) => (number === null || number === undefined ? "unknown" : number);
  const starting = options.starting === true;
  const breakdown = {};
  const managed = LOADS.map((load) => {
    const [state, reason, power, priority, objective, solar, hours] = scene.loads[load.id];
    const ids = loadIds(load);
    breakdown[load.name] = {
      solar_kwh: solar,
      objective: objective
        ? {
            type: objective.type,
            value: objective.value,
            counted: objective.counted === true,
            excluded: null,
            blocked: objective.blocked === true,
            final: objective.final === true,
          }
        : null,
    };
    set(ids.load_state, starting ? "starting" : state, { power: starting ? 0 : power, effective_priority: priority });
    set(ids.load_reason, starting ? "starting" : reason);
    set(ids.on_today, hours ? hours[0] : 0);
    set(ids.managed, "on");
    set(ids.priority, priority);
    if (ids.objective_pending) {
      set(ids.objective_pending, Math.max(hours[1] - hours[0], 0), { done: hours[0], minimum: hours[1] });
      set(ids.objective_deadline, local("17:00").toISOString());
    }
    return { id: load.id, name: load.name, entities: ids };
  });

  const paused = options.paused === true;
  const [use, objectives, score] = scene.percents;
  set(IDS.mode, starting ? "starting" : paused ? "paused" : scene.mode);
  const gridNow = scene.budget === null ? null : scene.budget - scene.assigned;
  set(IDS.budget, value(scene.budget), {
    grid_import: gridNow === null ? null : Math.max(-gridNow, 0),
    grid_export: gridNow === null ? null : Math.max(gridNow, 0),
  });
  set(IDS.assigned_power, value(scene.assigned));
  set(IDS.solar_used_today, scene.solar_used, { production: scene.production, loads: breakdown });
  set(IDS.avoidable_spill_today, scene.spill[0], { spill_total: scene.spill[1], spill_while_blocked: 0 });
  set(IDS.grid_with_sun_today, scene.grid);
  set(IDS.solar_use, value(use), { average_7d: average("solar_use") });
  set(IDS.objectives_met, value(objectives), { average_7d: average("objectives_met"), loads: breakdown });
  set(IDS.day_score, value(score), {
    average_7d: average("day_score"),
    use_weight: 60,
    objectives_weight: 40,
    history: HISTORY,
  });
  if (options.savings !== false) set(IDS.savings_today, value(scene.savings), { unit_of_measurement: "EUR" });
  const [action, load, reason, minutesAgo] = scene.last;
  set(IDS.last_decision, "none", {
    load: null,
    reason: "steady",
    budget: scene.budget,
    shadow: options.shadow === true,
    maintenance: null,
    last_action: action,
    last_load: load,
    last_reason: reason,
    last_time: local(scene.time, minutesAgo).toISOString(),
    last_shadow: options.shadow === true,
  });
  set(IDS.active, paused ? "off" : "on");
  // The entities of the export control exist only when a mode is chosen.
  if (scene.export) {
    const limit = scene.export;
    set(IDS.export, "auto");
    set(IDS.export_limited, "on", { reason: limit.reason, phase: limit.phase, would_limit: true });
    set(IDS.export_reason, limit.reason);
    set(IDS.curtailment, value(limit.curtailment), { possible: 3210, forecast_factor: 0.94 });
    set(IDS.curtailed_today, value(limit.curtailed), { average_7d: average("curtailed") });
  }

  const entities = {};
  for (const key of Object.keys(IDS)) if (states[IDS[key]]) entities[key] = IDS[key];
  const day = {
    entry_id: ENTRY,
    title: "SolarSplit",
    date: now.toISOString().slice(0, 10),
    start: local("00:00").toISOString(),
    slot_minutes: 5,
    slots_per_day: 288,
    loads: { load_heater: "Water heater", load_pump: "Pool pump", load_ac: "Living room A/C" },
    slots: options.empty ? [] : line(scene),
    summary: { date: now.toISOString().slice(0, 10), solar_used: scene.solar_used },
    entities,
    managed_loads: options.fail ? "not a list" : managed,
  };

  const calls = [];
  const hass = {
    states,
    language: options.language || "en",
    locale: { language: options.language || "en", time_format: options.timeFormat || "language" },
    config: { language: options.server || options.language || "en", currency: "EUR" },
    themes: { darkMode: options.dark !== false },
    callWS(message) {
      calls.push(message);
      if (message.type === "solarsplit/entries") {
        return Promise.resolve(options.noEntry ? [] : [{ entry_id: ENTRY, title: "SolarSplit" }]);
      }
      if (message.type === "solarsplit/day") {
        if (options.noEntry) return Promise.reject({ code: "not_found" });
        return Promise.resolve(day);
      }
      return Promise.reject({ code: "unknown_command" });
    },
    formatEntityState(state) {
      return state.state;
    },
  };
  return { hass, calls, now, ids: IDS };
}

export const SCENES = Object.keys(CASES);
