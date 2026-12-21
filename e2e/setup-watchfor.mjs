// Set up WatchFor in the end-to-end Home Assistant, the way a person does it: the config flow (against the
// mock: http://127.0.0.1:18080 inside the pod), then the suggested watches from the integration's own catalog.
import { MOCK_IN_POD, check, group, login, mockRequests, rest, sleep, until, ws } from "./lib.mjs";

const API_KEY = "wf_live_e2e000000000000000000000000000"; // the mock takes any key
const log = (s) => console.log(`[e2e setup] ${s}`);

const { access_token: token } = await login();
const api = rest(token);

/**
 * The last step of the setup, "Here's what's watched": where alerts go. Everything that works offline:
 * a test alert, the WatchFor app (its link and QR code), Telegram (paired while it waits), then Finish.
 * Each is checked on screen (the step's text) and at WatchFor (the mock's request log).
 */
async function alertRoute(menu) {
  group("Setup › where alerts go (config flow)");
  const post = (data) => api("POST", `/api/config/config_entries/flow/${menu.flow_id}`, data);
  const options = () => (Array.isArray(menu.menu_options) ? menu.menu_options : Object.keys(menu.menu_options ?? {}));
  check("the menu offers a test alert, the app and Telegram (an API key: no email)", ["finish", "test_alert", "telegram", "app"].every((o) => options().includes(o)) && !options().includes("email"), options().join(", "));
  check("…and says who is told now (the masked address WatchFor gave)", /o\\?\*\\?\*\\?\*\\?@example\.com/.test(menu.description_placeholders?.recipient ?? ""), menu.description_placeholders?.recipient);
  let since = (await mockRequests()).next;
  menu = await post({ next_step_id: "test_alert" });
  const sent = (await mockRequests(since)).requests.filter((r) => r.method === "POST" && /\/homes\/[^/]+\/test-alert$/.test(r.path));
  check("Send a test alert: WatchFor is asked once (POST …/test-alert)", sent.length === 1, JSON.stringify(sent.map((r) => r.path)));
  check("…and the step says where it went", /Test alert sent: Email \\?\(o\\?\*\\?\*\\?\*\\?@example\.com\\?\)/.test(menu.description_placeholders?.result ?? ""), menu.description_placeholders?.result);

  since = (await mockRequests()).next;
  const app = await post({ next_step_id: "app" });
  const asked = (await mockRequests(since)).requests;
  check("The WatchFor app: a form with the Play link", app.type === "form" && app.step_id === "app" && /play\.google\.com\/store\/apps\/details\?id=io\.watchfor\.android/.test(app.description_placeholders?.play_url ?? ""), `${app.type} ${app.step_id}`);
  // The QR code is read (with this connection's key) only from an https WatchFor; the mock is http, so none
  // is read or shown here (the inline QR is covered by pytest: tests/test_onboarding.py, tests/test_v070_qa1.py).
  check("…no QR code from a plain-http WatchFor (none read, none shown)", !asked.some((r) => r.path.endsWith("/alert-route/app-qr.png")) && !(app.description_placeholders?.qr ?? "").includes("data:image"), (app.description_placeholders?.qr ?? "").slice(0, 60));
  check("…WatchFor was asked for the app route (POST …/alert-route kind app)", asked.some((r) => r.method === "POST" && r.path.endsWith("/alert-route") && r.body?.kind === "app"));
  menu = await post({});
  check("…Done goes back to the menu", menu.type === "menu" && menu.step_id === "watched", `${menu.type} ${menu.step_id}`);

  since = (await mockRequests()).next;
  let tg = await post({ next_step_id: "telegram" });
  check("Telegram: it waits for the pairing, with the bot's link", tg.type === "progress" && /^https:\/\/t\.me\//.test(tg.description_placeholders?.link ?? ""), `${tg.type} ${tg.description_placeholders?.link}`);
  for (let i = 0; i < 40 && tg.type === "progress"; i++) {
    await sleep(1500);
    tg = await api("GET", `/api/config/config_entries/flow/${menu.flow_id}`);
  }
  if (tg.type === "progress_done" || tg.type === "show_progress_done") tg = await post({});
  const log = (await mockRequests(since)).requests;
  check("…paired (the mock adds Telegram after 10 s): back at the menu, 'Telegram is connected'", tg.type === "menu" && /Telegram is connected/.test(tg.description_placeholders?.result ?? ""), `${tg.type} ${tg.description_placeholders?.result}`);
  check("…WatchFor was asked to start it, then polled until it was there", log.some((r) => r.method === "POST" && r.body?.kind === "telegram") && log.filter((r) => r.method === "GET" && r.path.endsWith("/alert-route")).length >= 1);
  check("…the menu now names Telegram among who is told", /telegram|@mock/i.test(tg.description_placeholders?.recipient ?? ""), tg.description_placeholders?.recipient);
  return post({ next_step_id: "finish" });
}

let step = await api("POST", "/api/config/config_entries/flow", { handler: "watchfor", show_advanced_options: true });
for (let i = 0; i < 40 && step; i++) {
  if (step.type === "progress") {
    await new Promise((r) => setTimeout(r, 1500));
    step = await api("GET", `/api/config/config_entries/flow/${step.flow_id}`);
    continue;
  }
  if (step.type === "menu" && step.step_id === "watched") {
    step = await alertRoute(step);
    continue;
  }
  if (step.type === "menu") {
    const options = Array.isArray(step.menu_options) ? step.menu_options : Object.keys(step.menu_options ?? {});
    const choice = options.includes("api_key") ? "api_key" : options[0];
    log(`menu ${step.step_id} -> ${choice}`);
    step = await api("POST", `/api/config/config_entries/flow/${step.flow_id}`, { next_step_id: choice });
    continue;
  }
  if (step.type !== "form") break;
  if (step.errors && Object.keys(step.errors).length) throw new Error(`setup: ${step.step_id} refused: ${JSON.stringify(step.errors)}`);
  const data = {};
  for (const f of step.data_schema ?? []) {
    if (f.name === "api_key") data.api_key = API_KEY;
    if (["server", "url", "base_url", "server_url"].includes(f.name)) data[f.name] = MOCK_IN_POD;
    if (f.type === "expandable") {
      for (const g of f.schema ?? []) if (["server", "url", "base_url", "server_url"].includes(g.name)) data[f.name] = { ...(data[f.name] ?? {}), [g.name]: MOCK_IN_POD };
    }
  }
  log(`form ${step.step_id} -> ${Object.keys(data).join(", ") || "(defaults)"}`);
  step = await api("POST", `/api/config/config_entries/flow/${step.flow_id}`, data);
}
if (step?.type !== "create_entry") throw new Error(`setup ended with ${step?.type} ${step?.reason ?? ""}`);
log(`entry created: ${step.title}`);

const sock = await ws(token);
const loaded = () => sock.call({ type: "watchfor/status" }).then((s) => s.entries?.length > 0 && s.entries[0]).catch(() => false);
const entry = await until(loaded, { timeout: 60000, every: 1000 });
if (!entry) throw new Error("WatchFor didn't load");

// The suggested watches (the fake Zigbee2MQTT devices: water leak, freezer, door) and the built-in ones.
const catalog = await sock.call({ type: "watchfor/watches/catalog" });
for (const s of catalog.found ?? []) {
  const added = await sock.call({ type: "watchfor/watches/add", suggestion: s.key });
  log(`watch added: ${added.added}`);
  await until(loaded, { timeout: 30000, every: 500 });
}
for (const b of catalog.builtin ?? []) {
  const added = await sock.call({ type: "watchfor/watches/add", preset: b.key });
  log(`built-in check on: ${added.added}`);
  await until(loaded, { timeout: 30000, every: 500 });
}
const status = await until(async () => {
  const s = await loaded();
  return s && s.watches.some((w) => w.kind === "custom") && s;
}, { timeout: 30000 });
log(`watches: ${(status?.watches ?? []).map((w) => w.id).join(", ")}`);

// 0.7.3: WatchFor no longer adds a dashboard of its own; added the supported way, as Settings › Dashboards › Add
// dashboard › WatchFor does (a dashboard whose config is the custom:watchfor strategy), at /dashboard-watchfor.
const boards = await sock.call({ type: "lovelace/dashboards/list" });
if (!boards.some((d) => d.url_path === "dashboard-watchfor")) {
  await sock.call({ type: "lovelace/dashboards/create", url_path: "dashboard-watchfor", title: "WatchFor", icon: "mdi:shield-check", show_in_sidebar: true, require_admin: false, mode: "storage" });
  await sock.call({ type: "lovelace/config/save", url_path: "dashboard-watchfor", config: { strategy: { type: "custom:watchfor" } } });
  log("dashboard added: /dashboard-watchfor");
}
sock.close();
