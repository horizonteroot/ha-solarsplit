// Screenshots of the demo, into a directory (images/card/ by default).
//
// Usage: npm run build && node scripts/shots.mjs [--out=dir] [name ...]
//        CHROME_BIN=/path/to/chrome node scripts/shots.mjs
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { sleep, start } from "./cdp.mjs";

const PORT = Number(process.env.PORT || 8151);
const args = process.argv.slice(2);
const outArg = args.find((arg) => arg.startsWith("--out="));
const OUT = outArg
  ? resolve(outArg.slice(6))
  : fileURLToPath(new URL("../../images/card/", import.meta.url));

// The card is in English in them, with example data and generic loads.
const SHOTS = [
  { name: "card-rings", query: "preset=rings" },
  { name: "card-cockpit", query: "preset=cockpit" },
  { name: "card-rings-light", query: "preset=rings&theme=auto&mode=light" },
  { name: "card-cockpit-mobile", query: "preset=cockpit&width=360&pad=12", width: 384 },
  { name: "card-rings-mobile", query: "preset=rings&width=360&pad=12", width: 384 },
  { name: "card-night", query: "preset=rings&case=night" },
  { name: "card-blocked", query: "preset=cockpit&case=blocked" },
  { name: "card-evening-es", query: "preset=cockpit&case=evening&lang=es" },
  { name: "editor", query: "view=editor&width=520", tag: "solarsplit-card-editor", open: "hero" },
];

const RECT = (tag) => `(function () {
  var box = document.querySelector("${tag}").getBoundingClientRect();
  var pad = ${JSON.stringify(16)};
  return { x: Math.max(box.left - pad, 0), y: Math.max(box.top - pad, 0), width: box.width + pad * 2, height: box.height + pad * 2 };
})()`;

async function shoot(tab, shot) {
  const tag = shot.tag || "solarsplit-card";
  await tab.send("Emulation.setDeviceMetricsOverride", {
    width: shot.width || 1000,
    height: 2400,
    deviceScaleFactor: 2,
    mobile: false,
  });
  await tab.open(`${shot.query}&animations=0`);
  if (shot.open) {
    await tab.evaluate(
      `document.querySelector("${tag}").shadowRoot.querySelector('[data-section="${shot.open}"] .expand').click()`,
    );
  }
  await sleep(400);
  const clip = await tab.evaluate(RECT(tag));
  const { data } = await tab.send("Page.captureScreenshot", { format: "png", clip: { ...clip, scale: 1 } });
  writeFileSync(`${OUT}/${shot.name}.png`, Buffer.from(data, "base64"));
  console.log(`  ${shot.name}.png  ${Math.round(clip.width * 2)} × ${Math.round(clip.height * 2)}`);
}

const wanted = args.filter((arg) => !arg.startsWith("--"));
mkdirSync(OUT, { recursive: true });
const chrome = await start(PORT);
console.log(`Browser: ${chrome.browser}`);
try {
  for (const shot of SHOTS.filter((item) => !wanted.length || wanted.includes(item.name))) {
    const tab = await chrome.openTab();
    try {
      await shoot(tab, shot);
    } finally {
      await tab.close();
    }
  }
} finally {
  await chrome.stop();
}
