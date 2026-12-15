// A headless Chrome driven through its DevTools protocol, with the demo
// server, for the scripts that look at the demo page (smoke.mjs, shots.mjs).
// No dependencies: the WebSocket of Node is enough.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const CANDIDATES = [
  process.env.CHROME_BIN,
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/Applications/Chromium.app/Contents/MacOS/Chromium",
  "/usr/bin/google-chrome",
  "/usr/bin/google-chrome-stable",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
].filter(Boolean);

export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function until(action, what, timeout = 30000) {
  const deadline = Date.now() + timeout;
  for (;;) {
    try {
      const result = await action();
      if (result) return result;
    } catch {
      // Not there yet.
    }
    if (Date.now() > deadline) throw new Error(`Timed out waiting for ${what}`);
    await sleep(200);
  }
}

/** Start the demo server and the browser; `stop()` ends both. */
export async function start(port, extraFlags = []) {
  const chrome = CANDIDATES.find((path) => existsSync(path));
  if (!chrome) throw new Error("No Chrome or Chromium found: set CHROME_BIN.");
  const debug = `http://127.0.0.1:${port + 1}`;
  const profile = mkdtempSync(join(tmpdir(), "solarsplit-cdp-"));
  const server = spawn(process.execPath, [fileURLToPath(new URL("../demo/serve.mjs", import.meta.url))], {
    env: { ...process.env, PORT: String(port) },
    stdio: "ignore",
  });
  const browser = spawn(
    chrome,
    [
      "--headless",
      "--disable-gpu",
      "--no-sandbox",
      "--hide-scrollbars",
      "--no-first-run",
      "--remote-allow-origins=*",
      `--remote-debugging-port=${port + 1}`,
      `--user-data-dir=${profile}`,
      ...(process.env.CHROME_FLAGS ? process.env.CHROME_FLAGS.split(" ").filter(Boolean) : []),
      ...extraFlags,
      "about:blank",
    ],
    { stdio: "ignore" },
  );
  const stop = async () => {
    server.kill();
    browser.kill();
    await sleep(300);
    rmSync(profile, { recursive: true, force: true });
  };
  try {
    await until(() => fetch(`${debug}/json/version`).then((response) => response.ok), "the browser");
    await until(
      () => fetch(`http://127.0.0.1:${port}/frontend/demo/`).then((response) => response.ok),
      "the demo server",
    );
  } catch (error) {
    await stop();
    throw error;
  }
  const version = await fetch(`${debug}/json/version`).then((response) => response.json());

  /** A new tab and its DevTools session. */
  async function openTab() {
    let response = await fetch(`${debug}/json/new?about:blank`, { method: "PUT" });
    if (!response.ok) response = await fetch(`${debug}/json/new?about:blank`);
    const target = await response.json();
    const socket = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      socket.addEventListener("open", resolve, { once: true });
      socket.addEventListener("error", () => reject(new Error("DevTools socket failed")), { once: true });
    });
    const pending = new Map();
    let next = 0;
    socket.addEventListener("message", (event) => {
      const message = JSON.parse(event.data);
      if (message.id && pending.has(message.id)) {
        pending.get(message.id)(message);
        pending.delete(message.id);
      }
    });
    const send = (method, params = {}) =>
      new Promise((resolve, reject) => {
        const id = ++next;
        const timer = setTimeout(() => reject(new Error(`${method} got no answer`)), 30000);
        pending.set(id, (message) => {
          clearTimeout(timer);
          if (message.error) reject(new Error(`${method}: ${message.error.message}`));
          else resolve(message.result);
        });
        socket.send(JSON.stringify({ id, method, params }));
      });
    const evaluate = async (expression) => {
      const result = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
      if (result.exceptionDetails) throw new Error(result.exceptionDetails.text);
      return result.result.value;
    };
    /** Open a demo page and wait until its card and editor have been drawn. */
    const open = async (query) => {
      await send("Page.enable");
      await send("Page.navigate", { url: `http://127.0.0.1:${port}/frontend/demo/?${query}` });
      await until(
        () => evaluate("(function () { return window.demo && window.demo.ready === true; })()"),
        `the demo page ${query}`,
      );
    };
    const close = async () => {
      socket.close();
      await fetch(`${debug}/json/close/${target.id}`).catch(() => undefined);
    };
    return { send, evaluate, open, close };
  }

  return { browser: `${version.Browser} (${chrome})`, openTab, stop };
}
