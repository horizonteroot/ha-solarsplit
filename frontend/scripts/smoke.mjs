// Smoke test of the card and its editor in a real browser, old ones included.
//
// Serves the repository, loads the demo page in a headless Chromium and reads
// what the card drew, with the mouse and the keyboard of the browser itself.
// No dependencies: the browser is driven through its DevTools protocol.
//
// Usage: node scripts/smoke.mjs            (looks for an installed Chrome)
//        CHROME_BIN=/path/to/chrome node scripts/smoke.mjs
import { readFileSync } from "node:fs";

import { createHass, SCENES } from "../demo/mock.js";
import { start } from "./cdp.mjs";

const PORT = Number(process.env.PORT || 8137);
const failures = [];
let checks = 0;

function check(what, ok, detail) {
  checks += 1;
  if (ok) return;
  failures.push(`${what}${detail === undefined ? "" : `: ${JSON.stringify(detail)}`}`);
  console.error(`  FAIL  ${what}`, detail === undefined ? "" : detail);
}

function same(what, got, wanted) {
  check(what, JSON.stringify(got) === JSON.stringify(wanted), { got, wanted });
}

// The demo answers `solarsplit/day` like the integration: the keys the real
// command returns are kept in demo/day-format.json by the tests of the
// integration (tests/test_frontend.py).
{
  const format = JSON.parse(readFileSync(new URL("../demo/day-format.json", import.meta.url), "utf8"));
  const keys = (items) => Array.from(new Set(items.reduce((all, item) => all.concat(Object.keys(item)), []))).sort();
  const within = (what, got, allowed) =>
    check(what, got.every((key) => allowed.includes(key)), got.filter((key) => !allowed.includes(key)));
  for (const scene of SCENES) {
    const { hass } = createHass({ scene });
    const day = await hass.callWS({ type: "solarsplit/day" });
    same(`format of the day (${scene})`, Object.keys(day).sort(), format.day);
    within(`format of the entities (${scene})`, Object.keys(day.entities), format.entities);
    same(`format of a load (${scene})`, keys(day.managed_loads), format.load);
    within(`format of the entities of a load (${scene})`, keys(day.managed_loads.map((load) => load.entities)), format.load_entities);
    same(`format of a slot (${scene})`, keys(day.slots.filter((slot) => slot !== null)), format.slot);
    same(`format of an entry (${scene})`, keys(await hass.callWS({ type: "solarsplit/entries" })), format.entry);
  }
}

const chrome = await start(PORT);
console.log(`Browser: ${chrome.browser}`);

// The pages are read with plain ES5: an old browser must be able to run it.
const SECTIONS = `window.demo.all(".sections > *").map(function (node) { return node.className.split(" ").slice(0, 2).join(" "); })`;
const ERRORS = "window.demo.errors";
const SETTLE = "window.demo.settle().then(function () { return true; })";
const enc = (value) => encodeURIComponent(JSON.stringify(value));

async function page(query, run) {
  const tab = await chrome.openTab();
  try {
    await tab.send("Emulation.setDeviceMetricsOverride", {
      width: 1100,
      height: 2000,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await tab.open(query);
    const read = (expression) => tab.evaluate(expression);
    const settle = () => read(SETTLE);
    console.log(`  ${query || "(defaults)"}`);
    await run({ tab, read, settle });
  } catch (error) {
    check(`page ${query}`, false, String(error));
  } finally {
    await tab.close();
  }
}

try {
  // ----------------------------------------------------------------
  // The presets
  // ----------------------------------------------------------------
  await page("", async ({ read }) => {
    same("rings: sections in order", await read(SECTIONS), [
      "header full",
      "hero hero-rings",
      "split split-bar",
      "loads loads-bars",
      "figures figures-row",
      "footer footer-sentence",
    ]);
    same("rings: no errors", await read(ERRORS), []);
    same("rings: title", await read(`window.demo.text(".title")`), "Surplus");
    same("rings: header line", await read(`window.demo.text(".sub")`), "280 W free · 1,560 W assigned");
    same("rings: mode", await read(`window.demo.text(".pill")`), "Normal");
    same("rings: big figure", await read(`window.demo.text(".dial .big")`), "90%");
    same("rings: its name", await read(`window.demo.text(".dial .caption")`), "Day score");
    same("rings: three rings drawn", await read(`window.demo.all(".dial .ring").length`), 3);
    same("rings: legend", await read(`window.demo.texts(".legend .value")`), ["94 %", "83 %", "98 %"]);
    same("rings: split total", await read(`window.demo.text('[data-value="split_total"]')`), "1,840 W");
    same("rings: split segments", await read(`window.demo.all(".bar i").length`), 3);
    same("rings: split legend", await read(`window.demo.texts(".key")`), [
      "Water heater 1,030 W",
      "Pool pump 530 W",
      "Free 280 W",
    ]);
    // By default, the managed loads with something to show: not the air
    // conditioner nobody asked for.
    same("rings: loads", await read(`window.demo.all("[data-load]").map(function (n) { return n.getAttribute("data-load"); })`), [
      "Water heater",
      "Pool pump",
      "Towel rail",
    ]);
    same("rings: priorities", await read(`window.demo.texts(".prio")`), ["1", "2", "4"]);
    same("rings: objectives", await read(`window.demo.texts(".goal")`), ["No urgency 100 %", "2.6 / 4 h", "0.6 kWh"]);
    same("rings: progress bars", await read(`window.demo.all(".track i").map(function (n) { return n.style.width; })`), ["100%", "65%"]);
    same("rings: figures", await read(`window.demo.texts(".figrow .v")`), ["1.18EUR", "0.41kWh", "0.12kWh"]);
    same(
      "rings: sentence",
      await read(`window.demo.text("[data-sentence]")`),
      "Sharing 1,560 W of surplus: Water heater 1,030 W, Pool pump 530 W. Towel rail waits: switch-on delay.",
    );
    same("rings: the day was asked once", await read(`window.demo.calls.filter(function (c) { return c.type === "solarsplit/day"; }).length`), 1);
    same("rings: no entry ID sent", await read(`"entry_id" in window.demo.calls[0]`), false);
    // A tap opens the entity, and so does Enter.
    await read(`window.demo.one(".legend .item").click()`);
    await read(`(function () {
      var node = window.demo.all(".legend .item")[1];
      node.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    })()`);
    same("rings: more-info", await read("window.demo.opened"), [
      "sensor.solarsplit_solar_use",
      "sensor.solarsplit_objectives_met",
    ]);
  });

  await page("preset=cockpit", async ({ read }) => {
    // The timeline of the preset is left out until its styles exist.
    same("cockpit: sections in order", await read(SECTIONS), [
      "header full",
      "hero hero-gauge",
      "figures figures-tiles",
      "loads loads-priorities",
      "footer footer-last",
    ]);
    same("cockpit: no errors", await read(ERRORS), []);
    same("cockpit: big figure", await read(`window.demo.text(".gauge .big")`), "90%");
    same("cockpit: arc", await read(`window.demo.one(".gauge-value").getAttribute("stroke-dasharray")`), "89.7 100");
    same("cockpit: compared with the mean", await read(`window.demo.text(".compare")`), "▲ 1 pt vs 7-day mean");
    same("cockpit: three values", await read(`window.demo.texts(".trio .v")`), ["94 %", "83 %", "98 %"]);
    same("cockpit: tiles", await read(`window.demo.texts(".tile .k")`), [
      "Savings",
      "Avoidable spill",
      "Grid with sun",
      "Budget now",
    ]);
    same("cockpit: tile values", await read(`window.demo.texts(".tile .v")`), ["1.18EUR", "0.41kWh", "0.12kWh", "1,840W"]);
    same("cockpit: tile details", await read(`window.demo.texts(".tile .d")`), [
      "today",
      "of 3.9 kWh exported",
      "taken by managed loads",
      "1,560 W assigned",
    ]);
    same("cockpit: every managed load by priority", await read(`window.demo.texts(".prow .n")`), ["1", "2", "3", "4"]);
    same("cockpit: marks", await read(`window.demo.all("[data-dot]").map(function (n) { return n.getAttribute("data-dot"); })`), [
      "dot_running",
      "dot_running",
      "dot_idle",
      "dot_waiting",
    ]);
    same("cockpit: watts", await read(`window.demo.texts(".prow .w")`), ["1,030 W", "530 W", "", ""]);
    same("cockpit: last decision", await read(`window.demo.text("[data-last]")`), "Last decision Switch on · Pool pump · 12 min ago Fits in the surplus");
  });

  // ----------------------------------------------------------------
  // Unknown is never 0
  // ----------------------------------------------------------------
  await page("case=night", async ({ read }) => {
    same("night: no figure", await read(`window.demo.text(".dial .big")`), "—");
    same("night: says so", await read(`window.demo.text(".dial .caption")`), "No data yet");
    same("night: no rings", await read(`window.demo.all(".dial .ring").length`), 0);
    same("night: legend", await read(`window.demo.texts(".legend .value")`), ["—", "—", "—"]);
    same("night: mode", await read(`window.demo.text(".pill")`), "No solar production");
    same("night: savings unknown", await read(`window.demo.text('[data-figure="savings"]')`), "—EUR");
    same("night: nothing to share", await read(`window.demo.text(".split .empty")`), "No surplus to share now");
    same("night: sentence", await read(`window.demo.text("[data-sentence]")`), "No solar production: nothing to share until the sun is back.");
    same("night: no errors", await read(ERRORS), []);
  });
  await page("case=night&preset=cockpit", async ({ read }) => {
    same("night gauge: no figure", await read(`window.demo.texts(".gauge .big, .gauge .caption")`), ["—", "No data yet"]);
    same("night gauge: no arc", await read(`window.demo.all(".gauge-value").length`), 0);
    same("night gauge: no comparison", await read(`window.demo.all(".compare").length`), 0);
  });
  await page("unknown=1&preset=cockpit", async ({ read }) => {
    same("unknown: tiles", await read(`window.demo.texts(".tile .v")`), ["—EUR", "—kWh", "—kWh", "—W"]);
    same("unknown: three values", await read(`window.demo.texts(".trio .v")`), ["—", "—", "—"]);
    same("unknown: no load is shown as managed", await read(`window.demo.all(".prow").length`), 0);
    same("unknown: no errors", await read(ERRORS), []);
  });
  await page("unknown=1", async ({ read }) => {
    same("unknown: header", await read(`window.demo.texts(".sub").length`), 0);
    same("unknown: split", await read(`window.demo.text('[data-value="split_total"]')`), "—");
    same("unknown: sentence", await read(`window.demo.text("[data-sentence]")`), "Waiting for the first data from SolarSplit.");
  });

  // ----------------------------------------------------------------
  // A section without data is not drawn
  // ----------------------------------------------------------------
  await page("savings=0", async ({ read }) => {
    same("no price sensor: no savings", await read(`window.demo.texts(".figrow .k")`), ["Avoidable spill", "Grid with sun"]);
  });
  await page(`savings=0&sections=${enc([{ type: "header", style: "minimal" }, { type: "figures", style: "tiles", figures: ["savings"] }, { type: "loads", style: "bars", loads: ["Nobody"] }])}`, async ({ read }) => {
    same("nothing to show: only the header", await read(SECTIONS), ["header minimal"]);
    same("minimal header", await read(`window.demo.texts(".header .title, .status")`), ["Surplus", "Normal"]);
  });
  await page(`sections=${enc([{ type: "hero", style: "rings", hidden: true }])}`, async ({ read }) => {
    same("everything hidden: a message", await read(`window.demo.text(".message")`), "Every section is hidden. Add one in the editor.");
  });

  // ----------------------------------------------------------------
  // Options
  // ----------------------------------------------------------------
  await page(
    `title=Solar&sections=${enc([
      { type: "footer", style: "last_decision" },
      { type: "hero", style: "gauge", metric: "solar_use" },
      { type: "loads", style: "bars", loads: ["load_pump", "Living room A/C"] },
      { type: "figures", style: "row", figures: ["production", "solar_used", "budget", "savings"] },
      { type: "header", style: "full" },
    ])}`,
    async ({ read }) => {
      same("custom: order kept", await read(SECTIONS), [
        "footer footer-last",
        "hero hero-gauge",
        "loads loads-bars",
        "figures figures-row",
        "header full",
      ]);
      same("custom: title", await read(`window.demo.text(".title")`), "Solar");
      same("custom: metric", await read(`window.demo.texts(".gauge .big, .gauge .caption")`), ["94%", "Solar use"]);
      same("custom: loads by ID and by name", await read(`window.demo.all("[data-load]").map(function (n) { return n.getAttribute("data-load"); })`), ["Pool pump", "Living room A/C"]);
      same("custom: no request", await read(`window.demo.texts(".goal")`), ["2.6 / 4 h", "No request"]);
      same("custom: a row holds three", await read(`window.demo.texts(".figrow .k")`), ["Production", "Solar used", "Budget now"]);
      same("custom: values", await read(`window.demo.texts(".figrow .v")`), ["14.80kWh", "6.42kWh", "1,840W"]);
    },
  );
  await page("period=7d&preset=cockpit", async ({ read }) => {
    same("7 days: the mean", await read(`window.demo.texts(".gauge .big, .gauge .caption")`), ["89%", "Day score · 7-day mean"]);
    same("7 days: today under it", await read(`window.demo.text(".compare")`), "Today 90 %");
    same("7 days: tiles", await read(`window.demo.texts(".tile .v")`), ["1.00EUR", "0.52kWh", "0.20kWh", "1,840W"]);
    same("7 days: details", await read(`window.demo.texts(".tile .d")`), ["7-day mean", "of 3.3 kWh exported", "taken by managed loads", "1,560 W assigned"]);
  });
  await page("lang=es", async ({ read }) => {
    same("es: title", await read(`window.demo.text(".title")`), "Excedentes");
    same("es: header", await read(`window.demo.text(".sub")`), "280 W libres · 1560 W asignados");
    same("es: figures", await read(`window.demo.texts(".figrow .v")`), ["1,18EUR", "0,41kWh", "0,12kWh"]);
    same("es: caption", await read(`window.demo.text(".dial .caption")`), "Puntuación del día");
    same(
      "es: sentence",
      await read(`window.demo.text("[data-sentence]")`),
      "Repartiendo 1560 W de excedente: Water heater 1030 W, Pool pump 530 W. Towel rail espera: retardo de encendido.",
    );
  });
  await page("lang=es&language=en", async ({ read }) => {
    same("language option wins", await read(`window.demo.text(".title")`), "Surplus");
  });
  await page("lang=de&server=es", async ({ read }) => {
    same("server language when the profile has no texts", await read(`window.demo.text(".title")`), "Excedentes");
  });
  await page("lang=de", async ({ read }) => {
    same("English otherwise", await read(`window.demo.text(".title")`), "Surplus");
  });
  await page("theme=auto&mode=light&animations=0", async ({ read }) => {
    same("auto theme", await read(`window.demo.card.getAttribute("theme")`), "auto");
    same("auto theme: card background of the theme", await read(`getComputedStyle(window.demo.one("ha-card")).backgroundColor`), "rgb(255, 255, 255)");
    same("no animations", await read(`window.demo.card.classList.contains("ss-still")`), true);
    same("no animations: no transition", await read(`getComputedStyle(window.demo.one(".ring")).transitionDuration`), "0s");
  });
  await page("", async ({ read }) => {
    same("glass theme", await read(`window.demo.card.getAttribute("theme")`), "glass");
    same("animations by default", await read(`window.demo.card.classList.contains("ss-still")`), false);
  });

  // ----------------------------------------------------------------
  // Other moments
  // ----------------------------------------------------------------
  await page("case=blocked&preset=cockpit", async ({ read }) => {
    same("blocked: mark", await read(`window.demo.all("[data-dot]").map(function (n) { return n.getAttribute("data-dot"); })`), ["dot_running", "dot_blocked", "dot_idle", "dot_off"]);
    same("blocked: objective", await read(`window.demo.texts(".goal")[1]`), "0.4 / 4 hblocked");
    same("blocked: below the mean", await read(`window.demo.text(".compare")`), "▼ 34 pts vs 7-day mean");
  });
  await page("case=blocked", async ({ read }) => {
    same(
      "blocked: sentence",
      await read(`window.demo.text("[data-sentence]")`),
      "Sharing 1,030 W of surplus: Water heater 1,030 W. Pool pump is blocked: switched off externally.",
    );
  });
  await page("case=evening&preset=cockpit", async ({ read }) => {
    same("evening: objectives", await read(`window.demo.texts(".goal")`), ["No urgency 100 %", "4.6 / 4 hfinal", "Request met 100 %", "0.5 kWh"]);
    same("evening: done for today is not a block", await read(`window.demo.all("[data-dot]")[1].getAttribute("data-dot")`), "dot_off");
  });
  await page("case=evening", async ({ read }) => {
    same("evening: sentence", await read(`window.demo.text("[data-sentence]")`), "90 W of surplus is free. Water heater waits: not enough surplus.");
  });
  await page("paused=1&shadow=1", async ({ read }) => {
    same("paused: mode", await read(`window.demo.text(".pill")`), "Paused · Shadow mode");
    same("paused: sentence", await read(`window.demo.text("[data-sentence]")`), "Paused: the master switch is off and every load stays as it is.");
  });
  await page("shadow=1", async ({ read }) => {
    same("shadow: sentence ends with it", await read(`/Shadow mode: nothing is switched for real\\.$/.test(window.demo.text("[data-sentence]"))`), true);
  });

  // ----------------------------------------------------------------
  // Narrow screens
  // ----------------------------------------------------------------
  await page("preset=cockpit&width=360&pad=8", async ({ read }) => {
    same("narrow: tiles in one column", await read(`getComputedStyle(window.demo.one(".tiles")).gridTemplateColumns.split(" ").length`), 1);
    check("narrow: the gauge shrinks", (await read(`window.demo.one(".gauge").getBoundingClientRect().width`)) <= 190);
    check("narrow: nothing overflows", await read(`window.demo.card.scrollWidth <= window.demo.card.clientWidth`));
  });
  await page("preset=cockpit&width=440", async ({ read }) => {
    same("wide: tiles two by two", await read(`getComputedStyle(window.demo.one(".tiles")).gridTemplateColumns.split(" ").length`), 2);
  });
  await page("width=360&pad=8", async ({ read }) => {
    same("narrow: rings over the legend", await read(`getComputedStyle(window.demo.one(".hero-rings")).gridTemplateColumns.split(" ").length`), 1);
    check("narrow: nothing overflows", await read(`window.demo.card.scrollWidth <= window.demo.card.clientWidth`));
  });

  // ----------------------------------------------------------------
  // What is not understood is left out, and nothing is left empty
  // ----------------------------------------------------------------
  await page(
    `view=all&extra=${enc({ colour: "red", theme: "neon" })}&sections=${enc([
      { type: "header", style: "full", size: "xl" },
      { type: "hero", style: "pie", metric: "luck" },
      { type: "sparkles", style: "many" },
      { type: "hero", style: "gauge" },
      { type: "figures", style: "tiles", figures: ["budget", "karma"] },
    ])}`,
    async ({ read }) => {
      same("unknown keys: the card is drawn", await read(SECTIONS), ["header full", "hero hero-rings", "figures figures-tiles"]);
      same("unknown keys: no errors", await read(ERRORS), []);
      same("unknown keys: figures", await read(`window.demo.texts(".tile .k")`), ["Budget now"]);
      same("unknown keys: told in the editor", await read(`window.demo.all("[data-warning]", "editor").map(function (n) { return n.getAttribute("data-warning"); })`), [
        "unknown_key",
        "unknown_value",
        "unknown_key",
        "unknown_style",
        "unknown_value",
        "unknown_section",
        "duplicate_section",
        "unknown_value",
      ]);
      same("unknown keys: which", await read(`window.demo.texts("[data-warning]", "editor")[0]`), "Unknown option: colour");
    },
  );
  await page("preset=river", async ({ read }) => {
    same("a preset not available yet: the default one", await read(`window.demo.all(".hero-rings").length`), 1);
  });
  await page("fail=1", async ({ read }) => {
    same("cannot draw: says so", await read(`window.demo.text(".message b")`), "SolarSplit could not draw this card");
    check("cannot draw: the cause", (await read(`window.demo.text(".message code")`)).length > 3);
    check("cannot draw: in the console too", (await read(ERRORS)).some((text) => text.indexOf("SolarSplit: the card could not be drawn") === 0));
  });
  await page("noentry=1&lang=es", async ({ read }) => {
    same("no entry: says so", await read(`window.demo.text(".message b")`), "SolarSplit no está disponible");
  });

  // ----------------------------------------------------------------
  // Data
  // ----------------------------------------------------------------
  await page("refresh=300", async ({ read }) => {
    await read(`window.demo.update({ "sensor.pool_pump_state": { attributes: { power: 610, effective_priority: 2 } } })`);
    await read(SETTLE);
    same("states: the card follows them", await read(`window.demo.texts(".key")[1]`), "Pool pump 610 W");
    await new Promise((resolve) => setTimeout(resolve, 1000));
    check("the day is asked again", (await read(`window.demo.calls.filter(function (c) { return c.type === "solarsplit/day"; }).length`)) >= 3);
  });
  await page("entry_id=demo_entry", async ({ read }) => {
    same("entry ID sent", await read(`window.demo.calls[0].entry_id`), "demo_entry");
  });

  // ----------------------------------------------------------------
  // The editor
  // ----------------------------------------------------------------
  const LAST = "window.demo.configs[window.demo.configs.length - 1]";
  const click = (selector) => `window.demo.one('${selector}', "editor").click()`;
  const types = `${LAST}.sections.map(function (s) { return s.type + "." + s.style + (s.hidden ? ".hidden" : ""); })`;

  await page("view=all&width=520", async ({ tab, read, settle }) => {
    same("editor: presets", await read(`window.demo.all(".presets .choice", "editor").map(function (n) { return n.getAttribute("data-choice") + (n.disabled ? " soon" : "") + (n.getAttribute("aria-pressed") === "true" ? " on" : ""); })`), [
      "preset.rings on",
      "preset.cockpit",
      "preset.river soon",
      "preset.custom",
    ]);
    same("editor: rows", await read(`window.demo.all(".row", "editor").map(function (n) { return n.getAttribute("data-section"); })`), ["header", "hero", "split_now", "loads", "figures", "footer"]);
    same("editor: summaries", await read(`window.demo.texts(".sum", "editor")`), ["Full", "Rings · Day score", "Bar", "Bars", "Row · 3 of 6", "Sentence"]);
    same("editor: hidden", await read(`window.demo.texts(".add", "editor")`), ["+ Timeline Coming soon"]);
    same("editor: what is not there yet cannot be added", await read(`window.demo.one(".add", "editor").disabled`), true);

    // Every control is a real button, big enough and with a name. The folded
    // block is unfolded first: what it holds has no size while it is closed.
    same("editor: appearance folded at first", await read(`window.demo.one("details.appearance", "editor").open`), false);
    await read(`window.demo.one("details.appearance", "editor").open = true`);
    await settle();
    const buttons = await read(`window.demo.all("button", "editor").map(function (n) {
      var box = n.getBoundingClientRect();
      return { name: n.getAttribute("aria-label") || n.textContent.trim(), width: box.width, height: box.height };
    })`);
    check("editor: buttons of 44 px", buttons.every((button) => button.width >= 44 && button.height >= 44), buttons.filter((button) => button.width < 44 || button.height < 44));
    check("editor: buttons with a name", buttons.every((button) => button.name.length > 1));
    same("editor: handles named", await read(`window.demo.one('[data-section="hero"] .handle', "editor").getAttribute("aria-label")`), "Move Hero");

    // A preset.
    await read(click('[data-choice="preset.cockpit"]'));
    await settle();
    same("editor: cockpit is one line of YAML", await read(LAST), { type: "custom:solarsplit-card", preset: "cockpit" });
    same("editor: the preview follows", await read(SECTIONS + "[1]"), "hero hero-gauge");
    same("editor: summaries of cockpit", await read(`window.demo.texts(".sum", "editor")`), ["Full", "Gauge · Day score", "Tiles · 4 of 6", "Priorities", "Strip · Coming soon", "Last decision"]);
    await read(click('[data-choice="preset.rings"]'));
    await settle();
    same("editor: rings is the default", await read(LAST), { type: "custom:solarsplit-card" });

    // Unfolding a section: styles with a miniature, and its own options.
    await read(click('[data-section="hero"] .expand'));
    await settle();
    same("editor: unfolded", await read(`window.demo.one('[data-section="hero"] .expand', "editor").getAttribute("aria-expanded")`), "true");
    same("editor: styles", await read(`window.demo.all(".styles .choice", "editor").map(function (n) { return n.getAttribute("data-choice") + (n.disabled ? " soon" : "") + (n.querySelector("svg.thumb rect, svg.thumb circle, svg.thumb path") ? " drawn" : ""); })`), [
      "hero.rings drawn",
      "hero.gauge drawn",
      "hero.curve soon drawn",
      "hero.number soon drawn",
    ]);
    check("editor: the miniatures have a size", (await read(`window.demo.one(".styles svg.thumb rect, .styles svg.thumb circle", "editor").getBoundingClientRect().width`)) > 0);
    // Changing anything of a preset makes it custom, and keeps everything.
    await read(click('[data-choice="hero.gauge"]'));
    await settle();
    same("editor: custom keeps the sections", await read(LAST), {
      type: "custom:solarsplit-card",
      preset: "custom",
      sections: [
        { type: "header", style: "full" },
        { type: "hero", style: "gauge" },
        { type: "split_now", style: "bar" },
        { type: "loads", style: "bars" },
        { type: "figures", style: "row" },
        { type: "footer", style: "sentence" },
      ],
    });
    same("editor: custom is pressed", await read(`window.demo.one('[data-choice="preset.custom"]', "editor").getAttribute("aria-pressed")`), "true");
    await read(click('[data-choice="metric.objectives_met"]'));
    await settle();
    same("editor: metric", await read(`${LAST}.sections[1]`), { type: "hero", style: "gauge", metric: "objectives_met" });
    same("editor: summary of the hero", await read(`window.demo.text('[data-summary="hero"]', "editor")`), "Gauge · Objectives met");
    same("editor: the preview shows it", await read(`window.demo.texts(".gauge .big, .gauge .caption")`), ["83%", "Objectives met"]);
    await read(click('[data-choice="metric.day_score"]'));
    await settle();
    same("editor: the default metric is left out", await read(`${LAST}.sections[1]`), { type: "hero", style: "gauge" });

    // Hiding and adding back.
    await read(click('[data-section="split_now"] .hide'));
    await settle();
    same("editor: hidden section left out", await read(types), ["header.full", "hero.gauge", "loads.bars", "figures.row", "footer.sentence"]);
    same("editor: offered again", await read(`window.demo.texts(".add", "editor")`), ["+ Surplus now", "+ Timeline Coming soon"]);
    same("editor: add button named", await read(`window.demo.one('[data-add="split_now"]', "editor").getAttribute("aria-label")`), "Add Surplus now");
    same("editor: the preview drops it", await read(`window.demo.all(".split").length`), 0);
    await read(click('[data-add="split_now"]'));
    await settle();
    same("editor: added at the end", await read(types), ["header.full", "hero.gauge", "loads.bars", "figures.row", "footer.sentence", "split_now.bar"]);

    // A hidden section keeps what it had.
    await read(click('[data-section="figures"] .expand'));
    await settle();
    await read(click('[data-choice="figures.tiles"]'));
    await settle();
    await read(click('[data-choice="figures.production"]'));
    await settle();
    same("editor: figures", await read(`${LAST}.sections[3]`), { type: "figures", style: "tiles", figures: ["savings", "avoidable_spill", "grid_with_sun", "budget", "production"] });
    same("editor: summary of the figures", await read(`window.demo.text('[data-summary="figures"]', "editor")`), "Tiles · 5 of 6");
    await read(click('[data-section="figures"] .hide'));
    await settle();
    same("editor: hidden with its options", await read(`${LAST}.sections.filter(function (s) { return s.hidden; })`), [
      { type: "figures", style: "tiles", hidden: true, figures: ["savings", "avoidable_spill", "grid_with_sun", "budget", "production"] },
    ]);
    await read(click('[data-add="figures"]'));
    await settle();
    same("editor: back with its options", await read(`${LAST}.sections[5]`), { type: "figures", style: "tiles", figures: ["savings", "avoidable_spill", "grid_with_sun", "budget", "production"] });

    // The loads of the section.
    await read(click('[data-section="loads"] .expand'));
    await settle();
    same("editor: loads offered", await read(`window.demo.all('.choices:not(.styles) [data-choice^="loads."]', "editor").map(function (n) { return n.textContent.trim() + (n.getAttribute("aria-pressed") === "true" ? " on" : ""); })`), [
      "All with something to show on",
      "Water heater",
      "Pool pump",
      "Living room A/C",
      "Towel rail",
    ]);
    await read(click('[data-choice="loads.Pool pump"]'));
    await settle();
    await read(click('[data-choice="loads.Towel rail"]'));
    await settle();
    same("editor: loads by ID", await read(`${LAST}.sections.filter(function (s) { return s.type === "loads"; })[0]`), { type: "loads", style: "bars", loads: ["load_pump", "load_rail"] });
    same("editor: summary of the loads", await read(`window.demo.text('[data-summary="loads"]', "editor")`), "Bars · 2 of 4");
    same("editor: the preview shows them", await read(`window.demo.all("[data-load]").map(function (n) { return n.getAttribute("data-load"); })`), ["Pool pump", "Towel rail"]);
    await read(click('[data-choice="loads.all"]'));
    await settle();
    same("editor: all again", await read(`${LAST}.sections.filter(function (s) { return s.type === "loads"; })[0]`), { type: "loads", style: "bars" });

    // Reordering with the keyboard: the arrows on the handle.
    await read(`window.demo.one('[data-section="footer"] .handle', "editor").focus()`);
    for (let i = 0; i < 2; i += 1) {
      await tab.send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowUp", code: "ArrowUp", windowsVirtualKeyCode: 38 });
      await tab.send("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowUp", code: "ArrowUp", windowsVirtualKeyCode: 38 });
      await settle();
    }
    same("editor: moved up twice with the keyboard", await read(types), ["header.full", "footer.sentence", "hero.gauge", "loads.bars", "split_now.bar", "figures.tiles"]);
    same("editor: the handle keeps the focus", await read(`window.demo.editor.shadowRoot.activeElement === window.demo.one('[data-section="footer"] .handle', "editor")`), true);
    same("editor: the preview follows the order", await read(SECTIONS + "[1]"), "footer footer-sentence");

    // Reordering by dragging the handle with the mouse.
    const point = (selector) => read(`(function () {
      var box = window.demo.one('${selector}', "editor").getBoundingClientRect();
      return { x: box.left + box.width / 2, y: box.top + box.height / 2 };
    })()`);
    const from = await point('[data-section="header"] .handle');
    const to = await point('[data-section="figures"] .handle');
    await tab.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: from.x, y: from.y });
    await tab.send("Input.dispatchMouseEvent", { type: "mousePressed", x: from.x, y: from.y, button: "left", clickCount: 1 });
    for (let step = 1; step <= 8; step += 1) {
      await tab.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: from.x, y: from.y + ((to.y + 30 - from.y) * step) / 8, button: "left", buttons: 1 });
    }
    await settle();
    same("editor: marked while dragged", await read(`window.demo.one('[data-section="header"]', "editor").classList.contains("dragging")`), true);
    await tab.send("Input.dispatchMouseEvent", { type: "mouseReleased", x: to.x, y: to.y + 30, button: "left", clickCount: 1 });
    await settle();
    same("editor: dragged to the end", await read(types), ["footer.sentence", "hero.gauge", "loads.bars", "split_now.bar", "figures.tiles", "header.full"]);

    // Appearance.
    await read(click('[data-choice="theme.auto"]'));
    await settle();
    await read(click('[data-choice="period.7d"]'));
    await settle();
    await read(click('[data-choice="animations.off"]'));
    await settle();
    same("editor: appearance", await read(`(function () { var c = ${LAST}; return [c.theme, c.period, c.animations, c.preset]; })()`), ["auto", "7d", false, "custom"]);
    same("editor: the preview takes the theme", await read(`window.demo.card.getAttribute("theme")`), "auto");
    await read(click('[data-choice="theme.glass"]'));
    await settle();
    await read(click('[data-choice="animations.on"]'));
    await settle();
    same("editor: defaults are left out", await read(`(function () { var c = ${LAST}; return ["theme" in c, "animations" in c, c.period]; })()`), [false, false, "7d"]);
    await read(click('[data-choice="language.es"]'));
    await settle();
    same("editor: speaks the language of the card", await read(`window.demo.texts(".presets .txt", "editor")`), ["Anillos", "Cabina", "Río", "Personalizado"]);
    same("editor: and so does the preview", await read(`window.demo.texts(".tile .k")[0]`), "Ahorro");

    // The title.
    await read(`(function () {
      var input = window.demo.one('input[data-key="title"]', "editor");
      input.value = "  Sol  ";
      input.dispatchEvent(new Event("change", { bubbles: true }));
    })()`);
    await settle();
    same("editor: title", await read(`${LAST}.title`), "Sol");

    // Back to a preset: the sections are no longer listed.
    await read(click('[data-choice="preset.cockpit"]'));
    await settle();
    same("editor: back to a preset", await read(LAST), { type: "custom:solarsplit-card", period: "7d", language: "es", title: "Sol", preset: "cockpit" });
    await read(click('[data-choice="preset.custom"]'));
    await settle();
    same("editor: custom from a preset keeps its sections", await read(types), ["header.full", "hero.gauge", "figures.tiles", "loads.priorities", "timeline.strip", "footer.last_decision"]);
    same("editor: no errors", await read(ERRORS), []);
    check("editor: every config it wrote was drawn", (await read(`window.demo.all(".message").length`)) === 0);
  });
} finally {
  await chrome.stop();
}

console.log(`${checks - failures.length} of ${checks} checks passed`);
if (failures.length) {
  console.error(`${failures.length} failed:\n  ${failures.join("\n  ")}`);
  process.exit(1);
}
