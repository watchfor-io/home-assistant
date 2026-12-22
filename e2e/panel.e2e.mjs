// The WatchFor panel in a real Home Assistant, clicked through (e2e/run.sh starts everything first).
//
// Every step checks what you see AND what happened behind it: the config entry's options as Home Assistant
// stored them (.storage/core.config_entries), the integration's websocket answer, or the request WatchFor
// (the mock) received. A step that throws fails alone; the suite goes on and prints a summary.
import { execFileSync } from "node:child_process";
import {
  BASE,
  chromium,
  check,
  freshResults,
  group,
  login,
  mockRequests,
  screenshotEachStep,
  sleep,
  step,
  storedEntry,
  summary,
  until,
  ws,
} from "./lib.mjs";

const MOSQ = `${process.env.E2E_POD ?? "wf-e2e"}-mosq`;
freshResults((r) => String(r.section ?? "").startsWith("Setup"));
const tokens = await login();
const sock = await ws(tokens.access_token);
const status = async () => (await sock.call({ type: "watchfor/status" })).entries[0];
const options = () => storedEntry()?.options ?? {};
const watchOpt = (name) => (options().watches ?? []).find((w) => w.name === name);
const text = async (loc) => ((await loc.first().textContent({ timeout: 5000 })) ?? "").replace(/\s+/g, " ").trim();
// A card's own text (its shadow root; textContent on the host element is empty).
const cardText = async (loc) => ((await loc.first().evaluate((e) => e.shadowRoot?.textContent ?? "")) ?? "").replace(/\s+/g, " ").trim();
const isOpen = async (loc) => (await loc.count()) > 0 && (await loc.first().evaluate((d) => d.open));
const mqtt = (topic, payload, retain = false) =>
  execFileSync("podman", ["exec", MOSQ, "mosquitto_pub", "-h", "127.0.0.1", ...(retain ? ["-r"] : []), "-t", topic, "-m", payload]);

/* ------------------------------------------------------------------ */
/* Things that take a while start first. */

// A watched sensor leaves Home Assistant (its MQTT discovery removed): after 15 minutes the integration raises
// "Water leak: sensors gone" in Repairs (checked at the end).
const goneAt = Date.now();
execFileSync("python3", ["-I", "-c", [
  "import sys; sys.path.insert(0, 'scripts'); import fake_z2m as z",
  "d = z.need_device('Kitchen leak sensor')",
  "z.publish([(t, '') for t, _ in z.device_messages(d)])",
].join("\n")], { cwd: new URL("..", import.meta.url).pathname, env: { ...process.env, WATCHFOR_MOSQ_CONTAINER: MOSQ } });
// Zigbee2MQTT with its Availability off (bridge/info), and a responder that answers its requests the way
// Zigbee2MQTT does (each request logged in the broker's /tmp/z2m-requests.log).
const RESPONDER = `
mosquitto_sub -h 127.0.0.1 -v -t 'zigbee2mqtt/bridge/request/+' | while read -r topic payload; do
  echo "$topic $payload" >> /tmp/z2m-requests.log
  tr=$(echo "$payload" | sed -n 's/.*"transaction": *"\\([^"]*\\)".*/\\1/p')
  case "\${topic##*/}" in
    options) mosquitto_pub -h 127.0.0.1 -t zigbee2mqtt/bridge/response/options -m "{\\"status\\": \\"ok\\", \\"data\\": {\\"restart_required\\": true}, \\"transaction\\": \\"$tr\\"}"
      mosquitto_pub -h 127.0.0.1 -r -t zigbee2mqtt/bridge/info -m '{"version": "2.1.0", "config": {"availability": {"enabled": true}}, "restart_required": true}' ;;
    restart) mosquitto_pub -h 127.0.0.1 -t zigbee2mqtt/bridge/response/restart -m "{\\"status\\": \\"ok\\", \\"data\\": {}, \\"transaction\\": \\"$tr\\"}"
      mosquitto_pub -h 127.0.0.1 -r -t zigbee2mqtt/bridge/info -m '{"version": "2.1.0", "config": {"availability": {"enabled": true}}, "restart_required": false}' ;;
  esac
done`;
execFileSync("podman", ["exec", "-d", MOSQ, "sh", "-c", RESPONDER]);
mqtt("zigbee2mqtt/bridge/info", JSON.stringify({ version: "2.1.0", config: { availability: { enabled: false } }, restart_required: false }), true);
const z2mRequests = () => {
  try {
    return execFileSync("podman", ["exec", MOSQ, "cat", "/tmp/z2m-requests.log"], { encoding: "utf8" }).split("\n").filter(Boolean);
  } catch {
    return [];
  }
};

/* ------------------------------------------------------------------ */
/* The browser, logged in as the owner. */

const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
await ctx.addInitScript((tok) => {
  localStorage.setItem("hassTokens", JSON.stringify(tok));
  localStorage.setItem("selectedLanguage", '"en"');
}, { access_token: tokens.access_token, refresh_token: tokens.refresh_token, expires_in: tokens.expires_in, token_type: "Bearer", hassUrl: BASE, clientId: tokens.client_id, expires: Date.now() + tokens.expires_in * 1000 });
const errors = [];
const pg = await ctx.newPage();
pg.on("pageerror", (e) => errors.push(e.message));
// Every step leaves a screenshot of the page (e2e/.run/shots/NNN.png; its row in results.jsonl names it).
screenshotEachStep((path) => pg.screenshot({ path, timeout: 10000 }));
const card = (n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 Needs attention (0.7.5: with the incidents), 2 Home health, 3 monitors, 4 servers + certificates
const openPanel = async () => {
  await pg.goto(`${BASE}/dashboard-watchfor/0`);
  await pg.locator("watchfor-panel-card").nth(4).waitFor({ timeout: 30000 });
  await pg.waitForTimeout(1500);
};
// How long the panel takes to show a change (its subscription is pushed by the integration). Fails past `fast`,
// but keeps waiting up to `slow` to say how long it really took.
const shownWithin = async (fn, fast = 10000, slow = 90000) => {
  const t0 = Date.now();
  const ok = await until(fn, { timeout: slow, every: 500 });
  const took = Math.round((Date.now() - t0) / 1000);
  return { ok: ok && took * 1000 <= fast, said: ok ? `shown after ${took} s` : `not shown within ${slow / 1000} s` };
};
const detail = () => pg.locator("watchfor-detail dialog[open]");
const closeDialog = async (dlg) => {
  await dlg.getByRole("button", { name: "Close" }).first().click();
  await pg.waitForTimeout(300);
};

group("Panel");
await step("the WatchFor dashboard opens with its five cards", async () => {
  await openPanel();
  return { ok: (await pg.locator("watchfor-panel-card").count()) === 5, extra: await pg.locator("watchfor-panel-card").count() };
});
// 0.7.5 (owner): "Needs attention" and Needs attention's own badge (its count and colour), never a name.
await step("the hero says 'Needs attention' with the block's badge (the same count and colour), no names", async () => {
  const hero = await card(0)
    .locator(".headline")
    .evaluate((h) => {
      const c = h.querySelector(".count");
      const words = [...h.childNodes].filter((n) => n.nodeType !== 8 && n !== c && !n.classList?.contains("visually-hidden")).map((n) => n.textContent).join("").replace(/\s+/g, " ").trim();
      return { words, count: c?.textContent?.trim() ?? null, cls: c?.className ?? null };
    });
  const badge = card(1).locator("section.na-panel .na-ph .count");
  const block = { count: (await badge.textContent())?.trim() ?? null, cls: await badge.getAttribute("class") };
  return { ok: hero.words === "Needs attention" && !!hero.count && hero.count === block.count && hero.cls === block.cls, extra: JSON.stringify({ hero, block }) };
});
await step("…the same as the integration's status (a monitor down, an incident open)", async () => {
  const e = await status();
  return { ok: e.monitors.some((m) => m.name === "Mail server" && m.status === "down") && e.open_incidents >= 1, extra: JSON.stringify(e.monitors.map((m) => m.status)) };
});

/* ------------------------------------------------------------------ */
group("Tiles and their dialogs");
const e0 = await status();
for (const w of e0.watches) {
  await step(`watch tile "${w.name}" opens its dialog, Close closes it`, async () => {
    const tile = card(2).locator(`button.wtile[data-watch="${w.id}"]`);
    if ((await tile.count()) === 0) return { ok: false, extra: `no tile with data-watch=${w.id}` };
    await tile.first().click();
    await pg.waitForTimeout(500);
    const d = detail();
    const title = await text(d.locator("h2"));
    const ok = (await isOpen(d)) && title.includes(w.name.split(" ")[0]);
    await closeDialog(d);
    return { ok: ok && (await detail().count()) === 0, extra: title };
  });
}
await step("every watch of your own carries the status id (watch_<12 hex>) on its tile", async () => {
  const ids = await card(2).locator("button.wtile").evaluateAll((b) => b.map((x) => x.dataset.watch).filter(Boolean));
  const custom = e0.watches.filter((w) => w.kind === "custom").map((w) => w.id);
  return { ok: custom.length >= 2 && custom.every((id) => /^watch_[0-9a-f]{12}$/.test(id) && ids.includes(id)), extra: ids.join(",") };
});
const monitors = card(3).locator("button.mtile");
const monitorCount = await monitors.count();
for (let i = 0; i < monitorCount; i++) {
  await step(`monitor tile ${i + 1}/${monitorCount} opens its dialog with its history, Close closes it`, async () => {
    const since = (await mockRequests()).next;
    await monitors.nth(i).click();
    await pg.waitForTimeout(1500);
    const d = detail();
    const ok = await isOpen(d);
    const asked = (await mockRequests(since)).requests.map((r) => `${r.method} ${r.path}${r.query.period ? `?period=${r.query.period}` : ""}`);
    await closeDialog(d);
    // The history (uptime) and the latest check come from WatchFor when the dialog opens (or from the cache).
    return { ok: ok && (await detail().count()) === 0, extra: asked.join(" | ") };
  });
}
await step("a monitor's history: WatchFor was asked for its uptime (period=24h, series)", async () => {
  const log = (await mockRequests()).requests.filter((r) => r.path.endsWith("/uptime"));
  return { ok: log.some((r) => r.query.period === "24h" && r.query.series === "true"), extra: JSON.stringify(log.slice(-2).map((r) => r.query)) };
});
await step("a monitor's latest check: WatchFor was asked for the monitor (GET /monitors/{id})", async () => {
  const log = (await mockRequests()).requests.filter((r) => r.method === "GET" && /^\/api\/v1\/monitors\/[^/]+$/.test(r.path));
  return { ok: log.length > 0, extra: log.length };
});

/* ------------------------------------------------------------------ */
group("Servers: charts");
const servers = pg.locator("watchfor-panel-card").filter({ has: pg.locator("ul.hlist") }).first();
await step("a server's row opens its dialog with the charts (24 h)", async () => {
  await servers.locator("button.hrow", { hasText: "edge-1" }).first().click();
  await pg.waitForTimeout(2000);
  const charts = servers.locator("watchfor-detail dialog watchfor-server-charts");
  return { ok: (await charts.locator("section.metric").count()) >= 3 && (await text(charts.locator(".srv-head h3"))) === "Last 24 hours", extra: await text(charts.locator(".srv-head h3")) };
});
await step("…WatchFor was asked for 24 h (GET /hosts/{id}/metrics?range=24h, per_core=false)", async () => {
  const log = (await mockRequests()).requests.filter((r) => r.path.endsWith("/metrics") && r.path.includes("/hosts/"));
  return { ok: log.some((r) => r.query.range === "24h" && r.query.per_core === "false"), extra: JSON.stringify(log.map((r) => r.query.range)) };
});
await step("7 d: the heading follows and WatchFor is asked for 7 d", async () => {
  const charts = servers.locator("watchfor-detail dialog watchfor-server-charts");
  const since = (await mockRequests()).next;
  await charts.getByRole("button", { name: "7 d" }).click();
  await pg.waitForTimeout(2000);
  const asked = (await mockRequests(since)).requests.filter((r) => r.path.endsWith("/metrics"));
  return { ok: (await text(charts.locator(".srv-head h3"))) === "Last 7 days" && asked.some((r) => r.query.range === "7d"), extra: `${await text(charts.locator(".srv-head h3"))} ${JSON.stringify(asked.map((r) => r.query.range))}` };
});
await step("24 h again: the heading goes back (kept while open)", async () => {
  const charts = servers.locator("watchfor-detail dialog watchfor-server-charts");
  await charts.getByRole("button", { name: "24 h" }).click();
  await pg.waitForTimeout(800);
  return (await text(charts.locator(".srv-head h3"))) === "Last 24 hours";
});
await step("the charts' websocket answer has data (watchfor/host/metrics)", async () => {
  const host = (await status()).hosts.find((h) => h.name === "edge-1");
  const r = await sock.call({ type: "watchfor/host/metrics", host_id: host.id, range: "24h" });
  const series = r.series ?? {};
  return { ok: Array.isArray(series.cpu) && series.cpu.length > 0 && Array.isArray(series.disks) && series.disks.length === 2, extra: JSON.stringify(Object.keys(series)) };
});
await step("Close closes the server's dialog", async () => {
  await closeDialog(servers.locator("watchfor-detail dialog[open]"));
  return (await servers.locator("watchfor-detail dialog[open]").count()) === 0;
});

/* ------------------------------------------------------------------ */
group("Home Assistant host: dialog and limits");
const hostDialog = card(0).locator("watchfor-host-dialog dialog");
const settingsDialog = (n = 0) => card(n).locator("watchfor-settings dialog");
await step("the host tile opens its dialog (CPU, memory, disk)", async () => {
  await card(0).locator("button.host-tile").click();
  await pg.waitForTimeout(1500);
  return { ok: (await isOpen(hostDialog)) && (await text(hostDialog.locator("h2"))) === "Home Assistant host", extra: await text(hostDialog.locator("h2")) };
});
await step("× closes the host dialog (and the tile opens it again)", async () => {
  await hostDialog.getByRole("button", { name: "Close" }).first().click();
  await pg.waitForTimeout(300);
  const closed = !(await isOpen(hostDialog));
  await card(0).locator("button.host-tile").click();
  await pg.waitForTimeout(800);
  return { ok: closed && (await isOpen(hostDialog)), extra: `closed ${closed}` };
});
const cpuBefore = options().host_resources?.cpu_pct ?? 90;
await step("Change limits → Settings › Host limits; CPU 85 % → Save", async () => {
  await hostDialog.getByRole("button", { name: "Change limits" }).click();
  await pg.waitForTimeout(800);
  const s = settingsDialog();
  if ((await text(s.locator("h2"))) !== "Host limits") return { ok: false, extra: await text(s.locator("h2")) };
  await s.getByRole("spinbutton", { name: "CPU: Alert at (%)" }).fill("85");
  await s.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(1500);
  return true;
});
await step("…stored: the entry's host limits say CPU 85 %", async () => {
  const got = await until(() => options().host_resources?.cpu_pct === 85, { timeout: 10000 });
  return { ok: got, extra: JSON.stringify(options().host_resources) };
});
await step("…and the integration's status follows (host.limits.cpu_pct)", async () => {
  const ok = await until(async () => (await status())?.host?.limits?.cpu_pct === 85, { timeout: 15000 });
  return { ok, extra: JSON.stringify((await status().catch(() => null))?.host?.limits) };
});
await step("put back to what it was (Save again)", async () => {
  await openPanel();
  await card(0).locator("button.host-tile").click();
  await pg.waitForTimeout(1000);
  await hostDialog.getByRole("button", { name: "Change limits" }).click();
  await pg.waitForTimeout(800);
  const s = settingsDialog();
  await s.getByRole("spinbutton", { name: "CPU: Alert at (%)" }).fill(String(cpuBefore));
  await s.getByRole("button", { name: "Save" }).click();
  const ok = await until(() => options().host_resources?.cpu_pct === cpuBefore, { timeout: 10000 });
  await pg.keyboard.press("Escape");
  return { ok, extra: JSON.stringify(options().host_resources) };
});

/* ------------------------------------------------------------------ */
group("Edit this watch (0.7.1)");
const FREEZER = "Freezer too warm";
const freezerId = e0.watches.find((w) => w.name === FREEZER)?.id;
await step("the watch's dialog → Edit this watch opens its editor (not 'This watch no longer exists')", async () => {
  await openPanel();
  await card(2).locator(`button.wtile[data-watch="${freezerId}"]`).first().click();
  await pg.waitForTimeout(600);
  await card(2).locator("watchfor-detail").getByRole("button", { name: "Edit this watch" }).click();
  await pg.waitForTimeout(1500);
  const dlg = card(2).locator("watchfor-settings dialog");
  const body = await text(dlg);
  const name = await card(2).locator("watchfor-watch-editor #we-name").inputValue({ timeout: 3000 }).catch(() => null);
  return { ok: (await isOpen(dlg)) && name === FREEZER && !/no longer exists/i.test(body), extra: `name=${name} | ${body.slice(0, 160)}` };
});
await step("…the integration finds the watch by the id the card has (watchfor/watches/get, watch_<id>)", async () => {
  const r = await sock.call({ type: "watchfor/watches/get", watch_id: freezerId }).then(() => "found", (e) => `${e.code}: ${e.message}`);
  return { ok: r === "found", extra: r };
});
const ed = () => card(2).locator("watchfor-watch-editor");
const openEditor = async () => {
  if ((await ed().count()) > 0) return true;
  await openPanel();
  await card(2).locator(`button.wtile[data-watch="${freezerId}"]`).first().click();
  await pg.waitForTimeout(600);
  await card(2).locator("watchfor-detail").getByRole("button", { name: "Edit this watch" }).click();
  await pg.waitForTimeout(1500);
  return (await ed().locator("#we-name").count()) > 0;
};
// QA 0.7.1: how urgent a watch is, is WatchFor's (GET /v1/homes/{id}/alerting): the editor says it and links there,
// it has no choice of its own any more (a Freezer stored as critical was red on the card and amber in WatchFor).
await step("How urgent: WatchFor's words, no choice here; Open in WatchFor → the home's Alerting page (a new tab)", async () => {
  if ((await ed().count()) === 0) return { ok: false, extra: "the editor didn't open" };
  const line = ed().locator(".field.urgency");
  const words = await text(line.locator(".hint"));
  const select = await ed().locator("#we-severity").count();
  const link = line.getByRole("link", { name: /Open in WatchFor/ });
  const href = await link.getAttribute("href").catch(() => null);
  const want = (await status())?.home?.alerting_url ?? null;
  let opened = null;
  if ((await link.count()) === 1 && want) {
    // WatchFor's page is stubbed (offline): what counts is the address the new tab opens.
    await pg.context().route(want, (r) => r.fulfill({ status: 200, contentType: "text/html", body: "<title>Alerting</title>" }));
    const [tab] = await Promise.all([pg.context().waitForEvent("page", { timeout: 5000 }), link.click()]);
    await tab.waitForLoadState("domcontentloaded", { timeout: 5000 }).catch(() => {});
    opened = tab.url();
    await tab.close();
    await pg.context().unroute(want);
  }
  return {
    ok: /^Set in WatchFor: /.test(words) && select === 0 && !!want && href === want && opened === want && /[?&]tab=alerting\b/.test(want),
    extra: `'${words}', select ${select}, link ${href}, opened ${opened}, status ${want}`,
  };
});
await step("‹ goes back to the watch's dialog, Close closes it", async () => {
  if ((await ed().count()) === 0) return { ok: false, extra: "the editor didn't open" };
  await card(2).locator("watchfor-settings dialog").getByRole("button", { name: "Back", exact: true }).click();
  await pg.waitForTimeout(500);
  const back = await isOpen(card(2).locator("watchfor-detail dialog"));
  await closeDialog(card(2).locator("watchfor-detail dialog"));
  return back;
});
// A new name renames the watch's entity: Home Assistant's entity registry changes, and the WatchFor dashboard
// (a strategy with registryDependencies ["entities"]) is generated again, which re-creates every panel card.
const RENAMED = `${FREEZER} (e2e)`;
await step("a new name → Save: the dialog stays, with 'Saved' and Undo (the panel isn't rebuilt under it)", async () => {
  if (!(await openEditor())) return { ok: false, extra: "the editor didn't open" };
  await pg.evaluate(() => {
    const walk = (n, out) => { for (const c of n.querySelectorAll("*")) { if (c.tagName === "WATCHFOR-PANEL-CARD") out.push(c); if (c.shadowRoot) walk(c.shadowRoot, out); } return out; };
    for (const c of walk(document, [])) c.__e2e = true;
  });
  await ed().locator("#we-name").fill(RENAMED);
  await ed().getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(1500);
  const rebuilt = await pg.evaluate(() => {
    const walk = (n, out) => { for (const c of n.querySelectorAll("*")) { if (c.tagName === "WATCHFOR-PANEL-CARD") out.push(c); if (c.shadowRoot) walk(c.shadowRoot, out); } return out; };
    return walk(document, []).filter((c) => !c.__e2e).length;
  });
  const saved = (await ed().count()) ? await text(ed().locator(".saved")).catch(() => "") : "";
  return { ok: saved === "Saved" && (await ed().getByRole("button", { name: "Undo" }).count()) === 1, extra: `editor ${await ed().count()}, '${saved}', ${rebuilt} of 5 panel cards re-created` };
});
await step("…stored: the entry's watch has the new name; the tile follows", async () => {
  const stored = await until(() => !!watchOpt(RENAMED), { timeout: 10000 });
  const tile = await until(async () => (await card(2).locator("button.wtile", { hasText: RENAMED }).count()) > 0, { timeout: 15000 });
  return { ok: stored && tile, extra: `stored ${stored}, tile ${tile}` };
});
await step("Undo after the rename: 'Undone', the name before is stored back and the tile follows", async () => {
  const undo = (await ed().count()) ? ed().getByRole("button", { name: "Undo" }) : null;
  const had = !!undo && (await undo.count()) === 1;
  if (had) await undo.click();
  else {
    // No Undo to click (the step fails): put the name back through the editor, for the steps after it.
    if (!(await openEditor())) return { ok: false, extra: "no Undo, and the editor didn't open" };
    await ed().locator("#we-name").fill(FREEZER);
    await ed().getByRole("button", { name: "Save" }).click();
  }
  const stored = await until(() => !!watchOpt(FREEZER), { timeout: 10000 });
  const said = had ? await text(ed().locator(".saved")).catch(() => "") : "";
  const tile = await until(async () => (await card(2).locator("button.wtile", { hasText: RENAMED }).count()) === 0 && (await card(2).locator(`button.wtile[data-watch="${freezerId}"]`, { hasText: FREEZER }).count()) > 0, { timeout: 15000 });
  await pg.keyboard.press("Escape");
  return { ok: had && said === "Undone" && stored && tile, extra: `Undo ${had}, '${said}', stored ${stored}, tile ${tile}: ${(options().watches ?? []).map((w) => w.name).join(", ")}` };
});

/* ------------------------------------------------------------------ */
group("Ignore and Undo (Device health)");
const LOW = "Hallway motion";
// 0.7.5: Needs attention has a row per Device health check; one low battery is its row (the device is the title).
const att = () => card(1).locator("li.na-row", { hasText: LOW }).first();
await step(`Needs attention: the low battery "${LOW}" is a row of its own, a problem (digest: no Acknowledge, no Resolve)`, async () => {
  await openPanel();
  const shown = await until(async () => (await att().count()) === 1, { timeout: 60000, every: 1000 });
  const said = shown ? await text(att()) : "";
  const buttons = shown ? await att().locator(".na-acts").getByRole("button", { name: /^(Acknowledge|Resolve)$/ }).count() : -1;
  return { ok: shown && /battery low/.test(said) && /Low batteries/.test(said) && buttons === 0 && !/Not acknowledged/.test(said), extra: said };
});
// The Undo line lasts 8 seconds (UNDO_MS): the stored change is checked inside that window, then Undo.
// The options as stored, with empty lists and maps left out (an emptied {} means the same as no key).
const optionsNow = () => JSON.stringify(Object.fromEntries(Object.entries(storedEntry()?.options ?? {}).filter(([, v]) => !(v && typeof v === "object" && Object.keys(v).length === 0)).sort(([a], [b]) => a.localeCompare(b))));
const listed = async () => ((await status())?.watches.find((w) => w.id === "device_health")?.items ?? []).some((i) => i.name.startsWith(LOW));
const snoozedBatteries = () => JSON.stringify(options().snoozed_batteries ?? {});
let beforeIgnore = "";
let ignoredOk = false;
await step("Ignore → 'Until the battery is replaced': the line goes, with Undo; stored (snoozed_batteries)", async () => {
  beforeIgnore = optionsNow();
  // One device: Ignore is on the row (a line's when several).
  const ign = att().locator("watchfor-ignore[look=row], watchfor-ignore[look=line]").first();
  await ign.locator("button.ign").click();
  await pg.waitForTimeout(400);
  const items = (await ign.locator("[role=menuitem]").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  await ign.locator("[role=menuitem]", { hasText: /replaced/i }).first().click();
  const stored = await until(() => /hallway_motion/.test(snoozedBatteries()), { timeout: 5000, every: 250 });
  const ghost = att().locator(".na-lines li.ghost");
  ignoredOk = stored && (await ghost.count()) >= 1;
  return { ok: ignoredOk && (await ghost.getByRole("button", { name: "Undo" }).count()) >= 1, extra: `${items.join(" | ")} → ${snoozedBatteries()}` };
});
await step("…the integration's Device health no longer lists it", async () => {
  const gone = await until(async () => !(await listed()), { timeout: 3000, every: 250 });
  return gone;
});
await step("Undo (within its 8 s): the options are exactly as before, Device health lists it again", async () => {
  await att().locator(".na-lines li.ghost").getByRole("button", { name: "Undo" }).first().click({ timeout: 4000 });
  const same = await until(() => optionsNow() === beforeIgnore, { timeout: 10000 });
  const back = await until(listed, { timeout: 15000 });
  return { ok: same && back, extra: `options same: ${same}, listed: ${back}` };
});

/* ------------------------------------------------------------------ */
group("Batteries view");
const bat = card(2).locator("dialog.bat-dlg");
const openBatteries = async () => {
  if (await isOpen(bat)) return;
  await card(2).locator("button.wlink").first().click();
  await pg.waitForTimeout(600);
};
await step("Device health's 'N batteries · see all' opens the Batteries view", async () => {
  await openPanel();
  await card(2).locator("button.wlink").first().click();
  await pg.waitForTimeout(800);
  return { ok: (await isOpen(bat)) && (await text(bat.locator(".sd-head"))).startsWith("Batteries"), extra: await text(bat.locator(".sd-head")).catch(() => "") };
});
await step("…the batteries the integration lists, lowest first", async () => {
  const names = (await bat.locator(".brow .b-name").allTextContents()).map((x) => x.trim());
  const dh = (await status()).watches.find((w) => w.id === "device_health");
  const real = (dh.batteries ?? []).map((b) => b.name);
  return { ok: names.length === real.length && names[0] === LOW, extra: `${names.join("|")} vs ${real.join("|")}` };
});
const filters = bat.locator(".bat-filter button");
const filterCount = await filters.count().catch(() => 0);
for (let i = 0; i < filterCount; i++) {
  const label = (await filters.nth(i).textContent())?.replace(/\s+/g, " ").trim() ?? `filter ${i}`;
  await step(`filter "${label}": its count of rows`, async () => {
    await filters.nth(i).click();
    await pg.waitForTimeout(300);
    const n = await bat.locator(".brow").count();
    const said = Number((/(\d+)\s*$/.exec(label) ?? [])[1] ?? n);
    return { ok: n === said && (await filters.nth(i).getAttribute("aria-pressed")) !== "false", extra: `${n} rows, says ${said}` };
  });
}
await step("search 'freezer' → only the freezer's battery; clearing it shows all", async () => {
  await filters.first().click();
  await bat.locator("input.bat-search").fill("freezer");
  await pg.waitForTimeout(300);
  const names = (await bat.locator(".brow .b-name").allTextContents()).map((x) => x.trim());
  await bat.locator("input.bat-search").fill("");
  await pg.waitForTimeout(300);
  return { ok: names.length === 1 && /Freezer/i.test(names[0]) && (await bat.locator(".brow").count()) > 1, extra: names.join("|") };
});
await step("a battery's name opens its device page in Home Assistant; Back returns", async () => {
  const start = await pg.evaluate(() => location.pathname);
  await bat.locator(".brow .b-name").first().click();
  await pg.waitForTimeout(1500);
  const at = await pg.evaluate(() => location.pathname);
  await pg.goBack();
  await pg.waitForTimeout(2000);
  return { ok: /^\/config\/devices\/device\/[0-9a-f]{32}$/.test(at) && (await pg.evaluate(() => location.pathname)) === start, extra: at };
});
let beforeBattery = "";
await step("Ignore on the low battery → Until replaced → an Undo line; stored (snoozed_batteries)", async () => {
  beforeBattery = optionsNow();
  await openBatteries();
  const row = bat.locator(".brow", { hasText: LOW });
  await row.locator("watchfor-ignore button.ign:not(.more)").click();
  await pg.waitForTimeout(400);
  await row.locator("watchfor-ignore [role=menuitem]", { hasText: /replaced/i }).first().click();
  const stored = await until(() => /hallway_motion/.test(snoozedBatteries()), { timeout: 5000, every: 250 });
  return { ok: stored && (await bat.locator(".bat-ghosts li").count()) === 1, extra: snoozedBatteries() };
});
await step("…Undo on that line (within its 8 s): the options are exactly as before", async () => {
  await bat.locator(".bat-ghosts li").getByRole("button", { name: "Undo" }).first().click({ timeout: 4000 });
  const ok = await until(() => optionsNow() === beforeBattery, { timeout: 10000 });
  return { ok, extra: snoozedBatteries() };
});
// 0.7.4 (owner, B): every watched battery has a ⋯ with "Don't watch this battery", an OK one too; "Watch again"
// under the Ignored filter brings it back. Both are the existing exclude_entity / include_entity changes.
let beforeDontWatch = "";
let dwName = "";
await step("⋯ on an OK battery → Don't watch this battery → stored (exclude_entities), the row says Not checked", async () => {
  await openBatteries();
  await filters.first().click();
  await pg.waitForTimeout(300);
  beforeDontWatch = optionsNow();
  const before = (options().exclude_entities ?? []).length;
  const row = bat.locator(".brow").filter({ has: pg.locator(".b-state .chip.tone-success") }).first();
  dwName = await text(row.locator(".b-name"));
  await row.locator("watchfor-ignore[more] button.ign").click();
  await pg.waitForTimeout(300);
  await row.locator("watchfor-ignore [role=menuitem]", { hasText: "Don't watch this battery" }).click();
  const stored = await until(() => (options().exclude_entities ?? []).length === before + 1, { timeout: 5000, every: 250 });
  const said = await text(bat.locator(".brow", { hasText: dwName }).locator(".b-state"));
  return { ok: stored && /Not checked/i.test(said), extra: `${dwName}: ${said}; exclude_entities ${JSON.stringify(options().exclude_entities ?? [])}` };
});
await step("…Watch again under the Ignored filter: the options are exactly as before", async () => {
  await bat.locator(".bat-filter button", { hasText: /^Ignored/ }).click();
  await pg.waitForTimeout(300);
  await bat.locator(".brow", { hasText: dwName }).getByRole("button", { name: /Watch again/ }).click();
  const ok = await until(() => optionsNow() === beforeDontWatch, { timeout: 10000 });
  await filters.first().click();
  return { ok, extra: JSON.stringify(options().exclude_entities ?? []) };
});
await step("× closes the Batteries view", async () => {
  await openBatteries();
  await bat.getByRole("button", { name: "Close" }).first().click();
  await pg.waitForTimeout(300);
  return !(await isOpen(bat));
});
await step("a click outside closes it too", async () => {
  await openBatteries();
  const box = await bat.boundingBox();
  await pg.mouse.click(5, (box?.y ?? 0) + 5);
  await pg.waitForTimeout(300);
  return !(await isOpen(bat));
});

/* ------------------------------------------------------------------ */
group("How it works");
const helpBtn = () => card(0).locator("button.help-btn");
const helpDlg = () => card(0).locator("dialog.help-dlg");
const centreY = async (l) => {
  const r = await l.first().boundingBox();
  return r ? r.y + r.height / 2 : Number.NaN;
};
await step("How it works sits between the search and the gear on one centre line, with its first-visit ring", async () => {
  await openPanel();
  const ys = [await centreY(card(0).locator(".hero-tools .search")), await centreY(helpBtn()), await centreY(card(0).locator("button.gear"))];
  const ring = await helpBtn().evaluate((e) => e.classList.contains("ring"));
  return { ok: ring && Math.max(...ys) - Math.min(...ys) <= 1, extra: `centres ${ys.map((y) => y.toFixed(1)).join(" / ")}, ring ${ring}` };
});
await step("…opens How WatchFor works; Esc closes it and focus is back on the button", async () => {
  await helpBtn().click();
  await pg.waitForTimeout(500);
  const title = await text(helpDlg().locator("h2"));
  const opened = await isOpen(helpDlg());
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(300);
  const back = await card(0).evaluate((c) => c.shadowRoot?.activeElement?.classList.contains("help-btn") ?? false);
  return { ok: opened && title === "How WatchFor works" && !(await isOpen(helpDlg())) && back, extra: `${title}; focus back ${back}` };
});
await step("…seen is stored for this Home Assistant user (frontend user data): no ring after a reload", async () => {
  const stored = await until(async () => (await sock.call({ type: "frontend/get_user_data", key: "watchfor_help_seen" }))?.value === true, { timeout: 5000 });
  await openPanel();
  const ring = await helpBtn().evaluate((e) => e.classList.contains("ring"));
  return { ok: stored && !ring, extra: `stored ${stored}, ring ${ring}` };
});
await step("…its Edit watches opens the Watches settings", async () => {
  await helpBtn().click();
  await pg.waitForTimeout(500);
  await helpDlg().locator('[data-hw="edit"]').click();
  await pg.waitForTimeout(800);
  const head = await text(settingsDialog().locator("h2"));
  const ok = !(await isOpen(helpDlg())) && (await isOpen(settingsDialog())) && /Watches/.test(head);
  await settingsDialog().getByRole("button", { name: "Close" }).first().click();
  await pg.waitForTimeout(300);
  return { ok, extra: head };
});

/* ------------------------------------------------------------------ */
group("Settings dialog");
await step("the gear opens the settings menu (watches, device health, system health, monitors, host, all)", async () => {
  await openPanel();
  await card(0).getByRole("button", { name: "WatchFor settings" }).click();
  await pg.waitForTimeout(800);
  const n = await settingsDialog().locator(".mi").count();
  return { ok: (await isOpen(settingsDialog())) && n === 6, extra: `${n} items: ${(await settingsDialog().locator(".mi").allTextContents()).map((x) => x.trim().split("\n")[0]).join(" | ")}` };
});
await step("Add or edit watches: the watches list (every watch the integration has)", async () => {
  await settingsDialog().locator(".mi", { hasText: "Add or edit watches" }).click();
  await pg.waitForTimeout(800);
  const body = await text(settingsDialog());
  const names = (await status()).watches.map((w) => w.name);
  const missing = names.filter((n) => !body.includes(n));
  return { ok: missing.length === 0, extra: `missing: ${missing.join(", ")}` };
});
await step("Change: System health → its page; ‹ back to the list", async () => {
  await settingsDialog().getByRole("button", { name: "Change: System health" }).click();
  await pg.waitForTimeout(800);
  const page = await text(settingsDialog().locator("h2"));
  await settingsDialog().getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(500);
  return { ok: /System health/.test(page) && (await text(settingsDialog().locator("h2"))) === "Watches", extra: page };
});
const thresholdBefore = options().battery_threshold ?? 20;
await step("Device health: the low-battery threshold +5 → Save → stored", async () => {
  await settingsDialog().getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(400);
  await settingsDialog().locator(".mi", { hasText: "Device health" }).click();
  await pg.waitForTimeout(800);
  const field = settingsDialog().getByRole("spinbutton").first();
  await field.fill(String(thresholdBefore + 5));
  await settingsDialog().getByRole("button", { name: "Save" }).click();
  const ok = await until(() => options().battery_threshold === thresholdBefore + 5, { timeout: 10000 });
  return { ok, extra: `battery_threshold=${options().battery_threshold}` };
});
await step("…and back (Save) → stored as before", async () => {
  await openPanel();
  await card(0).getByRole("button", { name: "WatchFor settings" }).click();
  await pg.waitForTimeout(600);
  await settingsDialog().locator(".mi", { hasText: "Device health" }).click();
  await pg.waitForTimeout(800);
  await settingsDialog().getByRole("spinbutton").first().fill(String(thresholdBefore));
  await settingsDialog().getByRole("button", { name: "Save" }).click();
  const ok = await until(() => (options().battery_threshold ?? 20) === thresholdBefore, { timeout: 10000 });
  await pg.keyboard.press("Escape");
  return { ok, extra: `battery_threshold=${options().battery_threshold}` };
});

/* ------------------------------------------------------------------ */
group("Incidents");
// 0.7.5: the incidents are rows of Needs attention, their buttons on the row.
const mailRow = () => card(1).locator("li.na-row.inc", { hasText: "Mail server" }).first();
await step("Needs attention lists the open incident first, with its buttons (no 'Not acknowledged' anywhere)", async () => {
  await openPanel();
  const first = await text(card(1).locator("li.na-row").first());
  const shown = await cardText(card(1));
  const acts = (await mailRow().locator(".na-acts").getByRole("button").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  return { ok: /Mail server/.test(first) && /INCIDENT · CRITICAL|Incident · Critical/i.test(first) && acts.includes("Acknowledge") && acts.includes("Resolve") && !/Not acknowledged/.test(shown), extra: `${first} | ${acts.join(", ")}` };
});
await step("Acknowledge on the open incident → WatchFor is told (POST /incidents/{id}/acknowledge)", async () => {
  await openPanel();
  const since = (await mockRequests()).next;
  await mailRow().getByRole("button", { name: "Acknowledge" }).first().click();
  await pg.waitForTimeout(2500);
  const asked = (await mockRequests(since)).requests.filter((r) => r.method === "POST" && /\/incidents\/\d+\/acknowledge$/.test(r.path));
  return { ok: asked.length === 1, extra: JSON.stringify(asked.map((r) => r.path)) };
});
await step("…the row says someone's on it (after the next refresh): '✓ Acknowledged', calm, after the ones nobody acknowledged", async () => {
  const ok = await until(async () => (await status())?.incidents?.some((i) => i.id === 4242 && i.acknowledged), { timeout: 60000, every: 2000 });
  await openPanel();
  const row = card(1).locator("li.na-row.acked", { hasText: "Mail server" });
  const done = (await row.count()) === 1 ? await text(row.locator(".na-acts .done")) : "";
  const head = await text(card(1).locator(".na-ph .ph-x, .ph .ph-x").first()).catch(() => "");
  const order = await card(1).locator("li.na-row").evaluateAll((rows) => rows.map((r) => r.className));
  const firstAcked = order.findIndex((c) => /\backed\b/.test(c));
  const lastUnacked = order.reduce((n, c, i) => (/\binc\b/.test(c) && !/\backed\b/.test(c) ? i : n), -1);
  return {
    ok: ok && /Acknowledged/.test(done) && (await row.getByRole("button", { name: "Acknowledge" }).count()) === 0 && /acknowledged/.test(head) && (lastUnacked < firstAcked || lastUnacked === -1),
    extra: `'${done}' · '${head}' · ${order.join(" / ")}`,
  };
});

/* ------------------------------------------------------------------ */
group("Zigbee2MQTT availability (Repairs and the panel)");
let z2mIssue = null;
await step("Availability off: the integration raises it in Repairs", async () => {
  z2mIssue = await until(async () => (await sock.call({ type: "repairs/list_issues" })).issues.find((i) => i.domain === "watchfor" && /z2m/.test(i.issue_id)), { timeout: 30000 });
  return { ok: !!z2mIssue, extra: z2mIssue?.issue_id };
});
await step("…Home Assistant's Repairs page lists it", async () => {
  await pg.goto(`${BASE}/config/repairs`);
  await pg.waitForTimeout(3000);
  const body = await pg.evaluate(() => {
    const out = [];
    const walk = (n) => { for (const c of n.querySelectorAll("*")) { if (c.shadowRoot) walk(c.shadowRoot); } out.push(n.textContent ?? ""); };
    walk(document);
    return out.join(" ");
  });
  return { ok: /Zigbee2MQTT/.test(body), extra: body.replace(/\s+/g, " ").slice(0, 160) };
});
const fix = (path, body) => fetch(`${BASE}${path}`, { method: "POST", headers: { Authorization: `Bearer ${tokens.access_token}`, "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((r) => r.json());
await step("Fix: a menu (turn on, in Zigbee2MQTT, not now) → Turn on → Zigbee2MQTT is asked (bridge/request/options)", async () => {
  if (!z2mIssue) return { ok: false, extra: "no issue" };
  let flow = await fix("/api/repairs/issues/fix", { handler: "watchfor", issue_id: z2mIssue.issue_id });
  const menu = flow.menu_options ?? [];
  if (!["turn_on", "in_z2m", "not_now"].every((o) => menu.includes(o))) return { ok: false, extra: JSON.stringify(flow).slice(0, 200) };
  flow = await fix(`/api/repairs/issues/fix/${flow.flow_id}`, { next_step_id: "turn_on" });
  flow = await fix(`/api/repairs/issues/fix/${flow.flow_id}`, {});
  const asked = z2mRequests().filter((l) => l.startsWith("zigbee2mqtt/bridge/request/options") && /"availability"/.test(l));
  // It takes effect after Zigbee2MQTT restarts: now or later.
  // "Later" keeps the issue (it now says a restart is needed): the flow ends with an abort, by design.
  const later = flow.step_id === "restart" ? await fix(`/api/repairs/issues/fix/${flow.flow_id}`, { next_step_id: "later" }) : flow;
  return { ok: asked.length === 1 && flow.step_id === "restart" && later.type === "abort" && later.reason === "z2m_restart_later", extra: `${flow.type}/${flow.step_id} → ${later.type}/${later.reason}; ${asked.length} request(s)` };
});
await step("…the integration's status: restart pending; the panel's tip offers Restart now", async () => {
  const ok = await until(async () => (await status())?.z2m_availability?.state === "restart", { timeout: 15000 });
  await openPanel();
  const tip = pg.getByRole("button", { name: /Restart now/ });
  return { ok: ok && (await tip.count()) >= 1, extra: JSON.stringify((await status()).z2m_availability) };
});
await step("Restart now (the panel) → Zigbee2MQTT is asked to restart; Availability then reads on, the tip goes", async () => {
  await pg.getByRole("button", { name: /Restart now/ }).first().click();
  await pg.waitForTimeout(2000);
  const asked = z2mRequests().filter((l) => l.startsWith("zigbee2mqtt/bridge/request/restart"));
  // On: nothing left to offer, so the integration's z2m_availability is null (and the Repairs issue goes).
  const on = await until(async () => (await status())?.z2m_availability == null, { timeout: 15000 });
  const issueGone = !(await sock.call({ type: "repairs/list_issues" })).issues.some((i) => i.domain === "watchfor" && /z2m/.test(i.issue_id));
  // The panel hears it through its subscription: the tip should go within seconds.
  const tip = await shownWithin(async () => (await pg.getByRole("button", { name: /Restart now/ }).count()) === 0);
  return { ok: asked.length === 1 && on && issueGone && tip.ok, extra: `${asked.length} restart request(s), on: ${on}, issue gone: ${issueGone}, the tip's change ${tip.said}` };
});
const availabilityOff = async () => {
  mqtt("zigbee2mqtt/bridge/info", JSON.stringify({ version: "2.1.0", config: { availability: { enabled: false } }, restart_required: false }), true);
  return until(async () => (await status())?.z2m_availability?.state === "off", { timeout: 15000 });
};
await step("Availability off again: the panel's tip → Turn on → a confirm → Turn on → Zigbee2MQTT is asked", async () => {
  await availabilityOff();
  await openPanel();
  const before = z2mRequests().filter((l) => l.startsWith("zigbee2mqtt/bridge/request/options")).length;
  const turnOn = pg.getByRole("button", { name: "Turn on", exact: true });
  if ((await turnOn.count()) === 0) return { ok: false, extra: `no tip: ${JSON.stringify((await status()).z2m_availability)}` };
  await turnOn.first().click();
  await pg.waitForTimeout(500);
  const confirm = pg.locator("watchfor-confirm dialog[open]");
  const asked = (await confirm.count()) === 1;
  await confirm.getByRole("button", { name: "Turn on", exact: true }).click();
  const sent = await until(() => z2mRequests().filter((l) => l.startsWith("zigbee2mqtt/bridge/request/options")).length === before + 1, { timeout: 10000 });
  const restart = await until(async () => (await status())?.z2m_availability?.state === "restart", { timeout: 15000 });
  return { ok: asked && sent && restart, extra: `confirm ${asked}, request ${sent}, ${JSON.stringify((await status()).z2m_availability)}` };
});
await step("…Later: the tip closes (here), Zigbee2MQTT is not asked to restart", async () => {
  const restarts = z2mRequests().filter((l) => l.startsWith("zigbee2mqtt/bridge/request/restart")).length;
  const later = pg.getByRole("button", { name: "Later", exact: true });
  const shown = await shownWithin(async () => (await later.count()) > 0);
  if (!shown.ok) {
    if ((await later.count()) > 0) await later.first().click();
    return { ok: false, extra: `the tip's Restart now / Later ${shown.said}` };
  }
  await later.first().click();
  await pg.waitForTimeout(800);
  return { ok: (await pg.getByRole("button", { name: /Restart now/ }).count()) === 0 && z2mRequests().filter((l) => l.startsWith("zigbee2mqtt/bridge/request/restart")).length === restarts, extra: "" };
});
// QA 0.7.1: the tip followed Zigbee2MQTT 42-57 s late (bridge/info sent no status update). With the panel open,
// Availability turned off in Zigbee2MQTT: the tip comes through the panel's subscription, no reload.
await step("Availability turned off in Zigbee2MQTT, the panel open: its tip (Turn on / Not now) appears within seconds", async () => {
  await openPanel();
  const notNow = pg.getByRole("button", { name: /Not now/ });
  const before = await notNow.count();
  const off = await availabilityOff();
  const tip = await shownWithin(async () => (await notNow.count()) > 0 && (await pg.getByRole("button", { name: "Turn on", exact: true }).count()) > 0);
  return { ok: before === 0 && off && tip.ok, extra: `before: ${before} tip(s), integration off: ${off}, the tip ${tip.said}` };
});
await step("…Not now → dismissed (watchfor/z2m/availability), the tip goes", async () => {
  const notNow = pg.getByRole("button", { name: /Not now/ });
  if (!(await until(async () => (await notNow.count()) > 0, { timeout: 90000 }))) return { ok: false, extra: `no tip: ${JSON.stringify((await status()).z2m_availability)}` };
  await notNow.first().click();
  const ok = await until(async () => (await status())?.z2m_availability?.dismissed === true, { timeout: 10000 });
  return { ok: ok && (await pg.getByRole("button", { name: /Not now/ }).count()) === 0, extra: JSON.stringify((await status()).z2m_availability) };
});

/* ------------------------------------------------------------------ */
group("Repairs: a watched sensor gone (15 minutes)");
let goneIssue = null;
await step("'Water leak: sensors gone' is raised after the grace (up to 17 min after the sensor left)", async () => {
  const left = 17 * 60_000 - (Date.now() - goneAt);
  goneIssue = await until(async () => (await sock.call({ type: "repairs/list_issues" })).issues.find((i) => i.domain === "watchfor" && i.issue_id.startsWith("watch_missing_")), { timeout: Math.max(left, 1000), every: 10000 });
  return { ok: !!goneIssue, extra: goneIssue?.issue_id ?? `none after ${Math.round((Date.now() - goneAt) / 60000)} min` };
});
await step("…the panel shows the watch's gone sensor (Water leak)", async () => {
  await openPanel();
  const w = (await status()).watches.find((x) => x.name === "Water leak");
  return { ok: (w?.sensors_gone ?? []).length >= 1 || (w?.missing ?? []).length >= 1, extra: JSON.stringify({ gone: w?.sensors_gone, missing: w?.missing }) };
});
await step("Fix: the flow offers what to do; 'stop watching it' takes it out of the watch (stored)", async () => {
  if (!goneIssue) return { ok: false, extra: "no issue" };
  let flow = await fix("/api/repairs/issues/fix", { handler: "watchfor", issue_id: goneIssue.issue_id });
  const first = `${flow.type}/${flow.step_id} ${JSON.stringify(flow.menu_options ?? (flow.data_schema ?? []).map((f) => f.name))}`;
  const pick = (flow.menu_options ?? []).find((o) => /remove|drop|stop/.test(o));
  if (flow.type === "menu" && pick) flow = await fix(`/api/repairs/issues/fix/${flow.flow_id}`, { next_step_id: pick });
  for (let i = 0; i < 3 && flow.type === "form"; i++) flow = await fix(`/api/repairs/issues/fix/${flow.flow_id}`, {});
  const ok = await until(() => !JSON.stringify(watchOpt("Water leak")?.target ?? {}).includes("kitchen_leak"), { timeout: 10000 });
  return { ok: flow.type === "create_entry" && ok, extra: `${first} → ${flow.type}; target ${JSON.stringify(watchOpt("Water leak")?.target)}` };
});

/* ------------------------------------------------------------------ */
group("Panel");
check("no page errors in the panel", errors.length === 0, errors.slice(0, 3).join(" | "));

await browser.close();
sock.close();
const failed = summary("WatchFor e2e (real Home Assistant, offline)");
process.exit(failed ? 1 : 0);
