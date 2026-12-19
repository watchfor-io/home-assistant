// Shared helpers of the end-to-end suite: Home Assistant over REST and websocket, the mock's request log,
// Playwright (from frontend/node_modules), and PASS/FAIL steps with a summary.
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

export const E2E_DIR = dirname(fileURLToPath(import.meta.url));
export const REPO_DIR = join(E2E_DIR, "..");
export const RUN_DIR = process.env.E2E_RUN_DIR ?? join(E2E_DIR, ".run");
export const BASE = `http://127.0.0.1:${process.env.E2E_PORT ?? "18392"}`;
export const MOCK = `http://127.0.0.1:${process.env.E2E_MOCK_PORT ?? "18393"}`;
/** The WatchFor server as Home Assistant sees it (inside the pod). */
export const MOCK_IN_POD = "http://127.0.0.1:18080";
export const CONFIG_DIR = join(RUN_DIR, "ha-config");

const requireFrontend = createRequire(join(REPO_DIR, "frontend", "package.json"));
export const { chromium } = requireFrontend("@playwright/test");

/** The throwaway credentials scripts/ha_onboard.py wrote (never printed). */
export function credentials() {
  const out = {};
  for (const line of readFileSync(join(RUN_DIR, "ha-test.env"), "utf8").split("\n")) {
    const m = /^(?:export\s+)?([A-Z_]+)=(.*)$/.exec(line.trim());
    if (m) out[m[1]] = m[2].replace(/^['"]|['"]$/g, "");
  }
  return out;
}

async function http(method, url, body, headers = {}) {
  const res = await fetch(url, {
    method,
    headers: { ...(body && !(body instanceof URLSearchParams) ? { "Content-Type": "application/json" } : {}), ...headers },
    body: body === undefined ? undefined : body instanceof URLSearchParams ? body : JSON.stringify(body),
  });
  const text = await res.text();
  const data = text ? (() => { try { return JSON.parse(text); } catch { return text; } })() : null;
  if (!res.ok) throw Object.assign(new Error(`${method} ${url.replace(/\?.*/, "")}: HTTP ${res.status}`), { status: res.status, data });
  return data;
}

/** Tokens for the onboarded owner (Home Assistant's own login flow). */
export async function login() {
  const { HA_USER, HA_PASSWORD } = credentials();
  const client_id = `${BASE}/`;
  const flow = await http("POST", `${BASE}/auth/login_flow`, { client_id, handler: ["homeassistant", null], redirect_uri: client_id });
  const done = await http("POST", `${BASE}/auth/login_flow/${flow.flow_id}`, { username: HA_USER, password: HA_PASSWORD, client_id });
  const tokens = await http("POST", `${BASE}/auth/token`, new URLSearchParams({ grant_type: "authorization_code", code: done.result, client_id }));
  return { ...tokens, client_id };
}

export const rest = (token) => (method, path, body) => http(method, `${BASE}${path}`, body, { Authorization: `Bearer ${token}` });

/** A websocket to Home Assistant: call(msg) answers the result, or throws {code, message}. */
export async function ws(token) {
  const sock = new WebSocket(`${BASE.replace("http", "ws")}/api/websocket`);
  const pending = new Map();
  const events = [];
  let id = 0;
  await new Promise((resolve, reject) => {
    sock.onerror = reject;
    sock.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.type === "auth_required") sock.send(JSON.stringify({ type: "auth", access_token: token }));
      else if (msg.type === "auth_ok") resolve();
      else if (msg.type === "auth_invalid") reject(new Error("auth_invalid"));
      else if (msg.type === "result" && pending.has(msg.id)) {
        const { ok, fail } = pending.get(msg.id);
        pending.delete(msg.id);
        msg.success ? ok(msg.result) : fail(msg.error);
      } else if (msg.type === "event") events.push(msg);
    };
  });
  return {
    events,
    call(msg) {
      id += 1;
      const n = id;
      return new Promise((ok, fail) => {
        pending.set(n, { ok, fail });
        sock.send(JSON.stringify({ ...msg, id: n }));
      });
    },
    close: () => sock.close(),
  };
}

/** The mock's request log since `since` (method, path, query, body). */
export async function mockRequests(since = 0) {
  return http("GET", `${MOCK}/e2e/requests?since=${since}`);
}

/** The WatchFor config entry as Home Assistant keeps it (its options: the backend effect). */
export function storedEntry() {
  const path = join(CONFIG_DIR, ".storage", "core.config_entries");
  if (!existsSync(path)) return null;
  return JSON.parse(readFileSync(path, "utf8")).data.entries.find((e) => e.domain === "watchfor") ?? null;
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** Wait until `fn()` gives something truthy (or the time is up: the last value). */
export async function until(fn, { timeout = 15000, every = 250 } = {}) {
  const end = Date.now() + timeout;
  let last;
  for (;;) {
    try {
      last = await fn();
    } catch (err) {
      last = undefined;
      if (Date.now() > end) throw err;
    }
    if (last || Date.now() > end) return last;
    await sleep(every);
  }
}

/* ------------------------------------------------------------------ */
/* steps and the summary */

const results = [];
let section = "";
export function group(name) {
  section = name;
  console.log(`\n== ${name}`);
}
export function check(name, ok, extra = "", more = {}) {
  const took = typeof more.ms === "number" ? ` (${(more.ms / 1000).toFixed(1)} s)` : "";
  const line = `${ok ? "PASS" : "FAIL"}  ${section ? `${section} › ` : ""}${name}${took}${extra && !ok ? ` — ${String(extra).slice(0, 300)}` : ""}`;
  console.log(line);
  const row = { section, name, ok: !!ok, extra: ok ? "" : String(extra).slice(0, 300), ...more };
  results.push(row);
  // Every script of the run adds its steps here; the summary counts them all.
  mkdirSync(RUN_DIR, { recursive: true });
  appendFileSync(join(RUN_DIR, "results.jsonl"), `${JSON.stringify(row)}\n`);
  return !!ok;
}
/** Run one step; an exception is its failure (the suite goes on). */
let shooter = null;
let shots = 0;
/** After each step: a screenshot of what it left on screen (`fn(path)`), saved as <RUN_DIR>/shots/NNN.png. */
export function screenshotEachStep(fn) {
  shooter = fn;
}
export async function step(name, fn) {
  // E2E_ONLY=<regex>: run only the groups it matches (the others are skipped, not counted).
  if (process.env.E2E_ONLY && !new RegExp(process.env.E2E_ONLY, "i").test(section)) return true;
  const t0 = Date.now();
  let out;
  try {
    out = await fn();
  } catch (err) {
    out = { ok: false, extra: err?.message ?? String(err) };
  }
  const more = { ms: Date.now() - t0 };
  if (shooter) {
    const shot = `shots/${String(++shots).padStart(3, "0")}.png`;
    mkdirSync(join(RUN_DIR, "shots"), { recursive: true });
    try {
      await shooter(join(RUN_DIR, shot));
      more.shot = shot;
    } catch {
      // No page to take (the step closed it): the row has no shot.
    }
  }
  if (out === undefined || out === true) return check(name, true, "", more);
  if (out === false) return check(name, false, "", more);
  return check(name, !!out.ok, out.extra ?? "", more);
}
/** Start this script's results afresh (keeps the rows other scripts wrote, e.g. the setup's). */
export function freshResults(keep) {
  const path = join(RUN_DIR, "results.jsonl");
  if (!existsSync(path)) return;
  const rows = readFileSync(path, "utf8").split("\n").filter(Boolean).filter((l) => keep(JSON.parse(l)));
  writeFileSync(path, rows.map((r) => `${r}\n`).join(""));
}
/** The run's summary (every script's steps): per section, then each failure. Returns the failures. */
export function summary(title) {
  const path = join(RUN_DIR, "results.jsonl");
  const all = existsSync(path) ? readFileSync(path, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)) : results;
  const failed = all.filter((r) => !r.ok);
  const sections = [...new Set(all.map((r) => r.section))];
  const lines = [
    "",
    `${title}: ${all.length - failed.length}/${all.length} steps passed${failed.length ? `, ${failed.length} failed` : ""}`,
    ...sections.map((s) => {
      const rows = all.filter((r) => r.section === s);
      const bad = rows.filter((r) => !r.ok).length;
      return `  ${bad ? "FAIL" : "ok  "}  ${s || "(setup)"}: ${rows.length - bad}/${rows.length}`;
    }),
    ...(failed.length ? ["", "Failed steps:"] : []),
    ...failed.map((r) => `  FAIL  ${r.section} › ${r.name}${r.extra ? ` — ${r.extra}` : ""}`),
  ];
  mkdirSync(RUN_DIR, { recursive: true });
  writeFileSync(join(RUN_DIR, "summary.txt"), `${lines.join("\n")}\n`);
  console.log(lines.join("\n"));
  return failed.length;
}
