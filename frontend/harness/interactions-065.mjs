// 0.6.5 in a real browser (mock hass): failing integrations (the row, Open device, Ignore), the long-offline nudge,
// Ignored & paused for integrations, System health's own settings, the Watches dialog, a home watch's incidents,
// never a bare "Unknown", the header without repeats, and every action's destination. An action that leaves the
// panel must leave a history entry that names the panel (`from`), so Home Assistant's back arrow and the browser's
// Back both return to it.
import { readFileSync } from "node:fs";
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

// 0.6.7: the blueprint a tip imports is this release's file (its tag), never main.
const VERSION = JSON.parse(readFileSync(new URL("../../custom_components/watchfor/manifest.json", import.meta.url), "utf8")).version;

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};

const open = async (q, viewport = { width: 1440, height: 1000 }) => {
  const pg = await browser.newPage({ viewport });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  await pg.evaluate(() => {
    window.__events = [];
    for (const t of ["hass-more-info", "hass-automation-editor"]) document.addEventListener(t, (e) => window.__events.push({ t, d: e.detail }));
  });
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 incidents, 2 attention+health, 3 monitors, 4 servers+certs
const sent = (pg, type = "watchfor/settings/set") =>
  pg.evaluate((ty) => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === ty).map((m) => m.changes), type);
const state = (pg) => pg.evaluate(() => [...window.__wf.hassCache.values()][0].state);
const PANEL = "/harness/index.html";
/** An element's own text, shadow root included. */
const shadowText = async (loc) => ((await loc.evaluate((el) => el.shadowRoot?.textContent ?? el.textContent)) ?? "").replace(/\s+/g, " ");

/** The action left the panel for `path`, with a history entry that names the panel; Back returns to it. */
async function leaves(pg, name, path) {
  const where = await pg.evaluate(() => ({ path: location.pathname + location.search + location.hash, from: history.state?.from ?? null }));
  check(`${name} → ${path}`, where.path === path, where.path);
  check(`${name}: the history entry names the panel (HA's back arrow returns)`, where.from === PANEL, String(where.from));
  await pg.goBack();
  await pg.waitForTimeout(150);
  check(`${name}: browser Back returns to the panel`, (await pg.evaluate(() => location.pathname)) === PANEL);
}

// ---------------------------------------------------------------- the failing integration row
{
  const pg = await open("scenario=owner&variant=sysint");
  const att = card(pg, 2).locator(".att-panel");
  const sys = att.locator("li.att-row", { hasText: "System health" });
  const row = sys.locator("watchfor-entry-row");
  // Only the first problem opens by itself (Device health here); a click opens System health's.
  await sys.locator("button.att-hit").click();
  await pg.waitForTimeout(200);
  check("System health's row opens and lists the integration", (await row.count()) === 1);
  const text = await shadowText(row);
  check("…its name: title · integration", text.includes("Hue Bridge · Philips Hue"), text);
  check("…what is wrong in plain words", text.includes("Failed to set up — it won't retry by itself."), text);
  check("…no jargon (setup_error, config entry)", !/setup_error|setup_retry|config entry/i.test(text));
  const ha = row.locator("button.ha");
  const clipped = await ha.evaluate((b) => getComputedStyle(b).whiteSpace === "nowrap" && b.scrollWidth > b.clientWidth);
  check("…Home Assistant's words: one muted line, cut with …", clipped);
  check("…the whole text on hover", ((await ha.getAttribute("title")) ?? "").startsWith("Error communicating with the bridge"));
  await ha.click();
  check("…and on tap", (await ha.getAttribute("aria-expanded")) === "true" && (await ha.evaluate((b) => getComputedStyle(b).whiteSpace)) === "normal");
  const btn = row.getByRole("link", { name: "Open device: Hue Bridge · Philips Hue" });
  check("…one primary action: Open device (its one device)", (await btn.count()) === 1);
  check("…the rest in Ignore", (await row.locator("watchfor-ignore button.ign").count()) === 1);
  await btn.click();
  await pg.waitForTimeout(150);
  await leaves(pg, "Open device (failing integration)", "/config/devices/device/dev-hue");
  await row.locator("a.nm").click();
  await pg.waitForTimeout(150);
  await leaves(pg, "the integration's name", "/config/devices/device/dev-hue");

  // Ignore: until it's back / 24 h / for good, each with an Undo.
  await row.locator("watchfor-ignore button.ign").click();
  await pg.waitForTimeout(200);
  const labels = await row.locator("watchfor-ignore .mi .mt").allTextContents();
  check("Ignore offers until it's back / 24 hours / for good", labels.join("|") === "Until it's back|For 24 hours|For good", labels.join("|"));
  await row.locator("watchfor-ignore .mi[data-choice=entry_back]").click();
  await pg.waitForTimeout(500);
  check("…Until it's back mutes this integration", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ snooze_config_entry: "ent-hue" }), JSON.stringify((await sent(pg)).at(-1)));
  const ghost = sys.locator("li.ghost");
  check("…the line says so, with Undo", /Hue Bridge · Philips Hue — ignored until it's back/.test((await ghost.textContent()) ?? "") && (await ghost.getByRole("button", { name: "Undo" }).count()) === 1);
  await ghost.getByRole("button", { name: "Undo" }).click();
  await pg.waitForTimeout(400);
  check("…Undo counts it again", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ unsnooze_config_entry: "ent-hue" }), JSON.stringify((await sent(pg)).at(-1)));

  // Device health: the plug it can't reach (Home Assistant retries): "the device seems off".
  const dev = att.locator("li.att-row", { hasText: "Device health" });
  const plug = dev.locator("watchfor-entry-row");
  if (!(await plug.count())) await dev.locator("button.att-hit").click();
  await pg.waitForTimeout(150);
  check("Device health lists the plug it can't reach", /Can't connect — the device seems off\. Home Assistant retries on its own\./.test(await shadowText(plug)), await shadowText(plug));
  await plug.getByRole("link", { name: /^Open device/ }).click();
  await pg.waitForTimeout(150);
  await leaves(pg, "Open device (unreachable plug)", "/config/devices/device/dev-shelly");

  // The long-offline nudge: one calm line, never an alert.
  const lo = att.locator(".xtip.lo");
  const loText = ((await lo.textContent()) ?? "").replace(/\s+/g, " ");
  check("Long offline: a calm line in Needs attention", /Philips TAM6805 \(Frontier Silicon\)/.test(loText) && /Still offline after 12 days: remove it or fix it\?/.test(loText), loText);
  check("…not counted as needing attention", ((await att.locator(".ph .count").textContent()) ?? "").trim() === String(await att.locator("li.att-row").count()), (await att.locator(".ph .count").textContent()) ?? "");
  await lo.getByRole("link", { name: /^Open device/ }).click();
  await pg.waitForTimeout(150);
  await leaves(pg, "Open device (long offline)", "/config/devices/device/dev-tam");
  await lo.getByRole("button", { name: /^Ignore for good/ }).click();
  await pg.waitForTimeout(500);
  check("…Ignore for good leaves it out", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ exclude_config_entry: "ent-radio" }));
  check("…with an Undo in place", /not counted any more/.test((await att.locator(".xtip.lo.done").textContent()) ?? "") && (await att.locator(".xtip.lo.done").getByRole("button", { name: "Undo" }).count()) === 1);
  await att.locator(".xtip.lo.done").getByRole("button", { name: "Undo" }).click();
  await pg.waitForTimeout(400);
  check("…Undo counts it again", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ include_config_entry: "ent-radio" }));

  // The header: every fact once.
  const kpi = (name) => card(pg, 0).getByRole("button", { name });
  check("Open incidents: None, no 'All clear' under it", ((await kpi(/^Open incidents/).locator(".k-sub").textContent()) ?? "").trim() === "");
  check("Home Assistant: no green dot beside 'Online'", (await kpi(/^Home Assistant/).locator(".pulse").count()) === 0);
  check("…the source stays (checked from outside)", /checked from outside/.test((await kpi(/^Home Assistant/).locator(".k-sub").textContent()) ?? ""));
  check("Servers: 'All online' over the count, no 'all 2 servers online'", ((await kpi(/^Servers/).locator(".k-value").textContent()) ?? "").trim() === "All online" && !/all \d+ servers online/i.test((await kpi(/^Servers/).locator(".k-sub").textContent()) ?? ""));
  check("Monitors: no 'all N monitors up'", !/all \d+ monitors up/.test((await kpi(/^Monitors/).locator(".k-sub").textContent()) ?? ""));
  check("tiles keep one height with or without a line", new Set(await card(pg, 0).locator("button.kpi").evaluateAll((els) => els.map((e) => Math.round(e.getBoundingClientRect().height)))).size === 1);
  check("panel headers leave the counts to the tiles", ((await card(pg, 3).locator(".ph .ph-meta").first().textContent()) ?? "").trim() === "" && ((await card(pg, 2).locator("section:not(.att-panel) .ph .ph-meta").first().textContent()) ?? "").trim() === "");
  await pg.close();
}

// ---------------------------------------------------------------- not an administrator: read, don't act
{
  const pg = await open("scenario=owner&variant=sysint&admin=0");
  const att = card(pg, 2).locator(".att-panel");
  const sys = att.locator("li.att-row", { hasText: "System health" });
  await sys.locator("button.att-hit").click();
  await pg.waitForTimeout(200);
  const row = sys.locator("watchfor-entry-row");
  check("non-admins: the row says what's wrong", /Failed to set up/.test(await shadowText(row)));
  check("…without Home Assistant's admin pages or Ignore", (await row.getByRole("link").count()) === 0 && (await row.locator("watchfor-ignore").count()) === 0);
  check("…the nudge too", (await att.locator(".xtip.lo").getByRole("link").count()) === 0 && (await att.locator(".xtip.lo").getByRole("button").count()) === 0);
  await pg.close();
}

// ---------------------------------------------------------------- System health: its settings, its incidents
{
  const pg = await open("scenario=owner&variant=sysint");
  const hh = card(pg, 2);
  await hh.locator("button.wtile", { hasText: "System health" }).first().click();
  await pg.waitForTimeout(700);
  const det = hh.locator("watchfor-detail");
  const inc = ((await det.locator("li.inc").allTextContents()) ?? []).join("|");
  check("a home's watch lists its own incidents (warnings too)", /1 integration failing/.test(inc) && /1 update waiting/.test(inc), inc);
  check("…not another check's", !/Bathroom leak/.test(inc), inc);
  check("…no home-wide uptime bar under the watch", (await det.locator(".bar, .ubar, h3", { hasText: "Uptime" }).count()) === 0);
  check("…each links to its WatchFor incident", (await det.locator("li.inc a[href$='/6256']").count()) === 1);
  await det.getByRole("button", { name: "Edit this watch" }).click();
  await pg.waitForTimeout(400);
  const s = det.locator("watchfor-settings dialog");
  check("Edit this watch (System health) → its own settings here", ((await s.locator("h2").textContent()) ?? "").trim() === "System health: what's counted" && (await pg.evaluate(() => location.pathname)) === PANEL);
  check("…after how many days an update counts", (await s.locator("input[type=number]").inputValue()) === "7");
  check("…and the integrations it leaves out", /Bedroom speaker \(Sonos\) · excluded by you/.test((await s.textContent()) ?? "") && /Tado \(tado°\) · until it's back/.test((await s.textContent()) ?? ""));
  await s.getByRole("button", { name: "Count it again" }).click();
  await pg.waitForTimeout(400);
  check("…Count it again", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ include_config_entry: "ent-sonos" }));
  await s.getByRole("button", { name: "Undo" }).click();
  await pg.waitForTimeout(400);
  check("…with Undo", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ exclude_config_entry: "ent-sonos" }));
  await s.locator("input[type=number]").fill("14");
  await s.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(400);
  check("…Save sends the days", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ update_days: 14 }));

  // Ignored & paused: integrations have their buttons now.
  await pg.keyboard.press("Escape");
  await hh.locator(".pfoot").getByRole("button", { name: "Review" }).click();
  await pg.waitForTimeout(300);
  const dlg = hh.locator("dialog.sil-dlg");
  const sonos = dlg.locator("li", { hasText: "Bedroom speaker (Sonos)" });
  const tado = dlg.locator("li", { hasText: "Tado (tado°)" });
  check("Ignored & paused: an integration ignored for good → Count it again", (await sonos.getByRole("button", { name: "Count it again" }).count()) === 1);
  check("…one muted until it's back says so → Stop ignoring", /until it's back/.test((await tado.textContent()) ?? "") && (await tado.getByRole("button", { name: "Stop ignoring" }).count()) === 1);
  await tado.getByRole("button", { name: "Stop ignoring" }).click();
  await pg.waitForTimeout(400);
  check("…Stop ignoring sends it", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ unsnooze_config_entry: "ent-tado" }));
  await pg.close();
}

// ---------------------------------------------------------------- the Watches dialog
{
  const pg = await open("scenario=owner&variant=sysint");
  const hh = card(pg, 2);
  await hh.locator(".pfoot").getByRole("button", { name: "Edit watches" }).click();
  await pg.waitForTimeout(400);
  const s = hh.locator("watchfor-settings dialog");
  check("Edit watches → the card's own list (stays in the panel)", ((await s.locator("h2").textContent()) ?? "").trim() === "Watches" && (await pg.evaluate(() => location.pathname)) === PANEL);
  const yours = s.locator("fieldset", { hasText: "Your watches" });
  check("…every watch, with its state in words", (await yours.locator(".ex").count()) === 8 && !/Unknown/.test((await yours.textContent()) ?? ""));
  await yours.getByRole("button", { name: "Change: System health" }).click();
  await pg.waitForTimeout(200);
  check("…a built-in check's Change opens its section", ((await s.locator("h2").textContent()) ?? "").trim() === "System health: what's counted");
  await s.getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(150);
  // 0.6.6: back where it came from (the Watches list), not the settings menu.
  check("…Back returns to the Watches list", ((await s.locator("h2").first().textContent()) ?? "").trim() === "Watches");
  await pg.keyboard.press("Escape");
  await hh.locator(".pfoot").getByRole("button", { name: "Add a watch" }).click();
  await pg.waitForTimeout(400);
  check("Add a watch → found sensors and built-in checks, in one click", ((await s.locator("h2").textContent()) ?? "").trim() === "Add a watch" && /Water leak · leak sensors: 3/.test((await s.textContent()) ?? "") && /Zigbee coordinator/.test((await s.textContent()) ?? ""));
  check("…without the list of your watches", (await s.locator("fieldset", { hasText: "Your watches" }).count()) === 0);
  await s.getByRole("button", { name: "Add: Water leak" }).click();
  await pg.waitForTimeout(400);
  check("…Add sends it", JSON.stringify(((await state(pg)).watchesAdd ?? []).at(-1)) === JSON.stringify({ type: "watchfor/watches/add", entry_id: "entry_owner", suggestion: "leak" }), JSON.stringify(((await state(pg)).watchesAdd ?? []).at(-1)));
  check("…and the row says it's added", /Water leak added/.test((await s.textContent()) ?? ""));
  await s.getByRole("button", { name: "Turn on: Zigbee coordinator" }).click();
  await pg.waitForTimeout(400);
  check("…Turn on a built-in check", JSON.stringify(((await state(pg)).watchesAdd ?? []).at(-1)) === JSON.stringify({ type: "watchfor/watches/add", entry_id: "entry_owner", preset: "zigbee" }));
  await s.locator(".ex.else").getByRole("link").click();
  await pg.waitForTimeout(200);
  await leaves(pg, "Something else", "/config/integrations/integration/watchfor#config_entry=entry_owner");
  await pg.close();

  const ro = await open("scenario=owner&variant=sysint&readonly=1");
  await card(ro, 2).locator(".pfoot").getByRole("button", { name: "Add a watch" }).click();
  await ro.waitForTimeout(400);
  const s2 = card(ro, 2).locator("watchfor-settings dialog");
  check("read-only connection: says so, nothing to press", /read-only/.test((await s2.textContent()) ?? "") && (await s2.getByRole("button", { name: "Add: Water leak" }).isDisabled()));
  await ro.close();
}

// ---------------------------------------------------------------- never a bare "Unknown"
{
  const pg = await open("scenario=owner&variant=sysint-start");
  const hh = card(pg, 2);
  const tile = ((await hh.locator("button.wtile", { hasText: "System health" }).textContent()) ?? "").replace(/\s+/g, " ");
  check("start grace: the tile says when it checks again", /Checks again at \d{1,2}:\d{2}/.test(tile), tile);
  const sub = (await card(pg, 0).getByRole("button", { name: /^Home health/ }).locator(".k-sub").textContent()) ?? "";
  // 0.7.3 (variant A1): the tile in a word, no names (which one: its section).
  check("…the Home health tile says it, no names", /checking after restart/.test(sub) && !/System health/.test(sub), sub);
  check("…never 'waiting for first check' for it", !/waiting for first check/.test(sub));
  await hh.locator("button.wtile", { hasText: "System health" }).first().click();
  await pg.waitForTimeout(500);
  const det = hh.locator("watchfor-detail");
  const body = ((await det.locator("dialog").textContent()) ?? "").replace(/\s+/g, " ");
  check("…the dialog: Checking, and the sentence with the time", /Status\s*Checking/.test(body) && /Home Assistant just started\. System health is judged from \d{1,2}:\d{2}, so a restart can't raise a false alarm\./.test(body), body.slice(0, 300));
  await pg.close();

  const WORDS = /\b(Unknown|Nežinoma|Unbekannt|Onbekend|Inconnu|Nieznany|Desconocido|Desconhecido)\b/;
  for (const q of ["scenario=owner", "scenario=owner&variant=sysint", "scenario=owner&variant=sysint-start", "scenario=owner&variant=sysint-start&lang=lt", "scenario=owner&variant=sysint-start&lang=de", "scenario=owner&variant=gone050", "scenario=owner&variant=reading"]) {
    const p = await open(q);
    const all = await p.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot?.textContent ?? "").join(" "));
    check(`no bare "Unknown" (${q})`, !WORDS.test(all), all.match(WORDS)?.[0] ?? "");
    // Every watch's dialog too.
    const tiles = card(p, 2).locator("button.wtile");
    let bad = "";
    for (let i = 0; i < (await tiles.count()); i++) {
      await tiles.nth(i).click();
      await p.waitForTimeout(250);
      const t = (await card(p, 2).locator("watchfor-detail dialog").textContent()) ?? "";
      if (WORDS.test(t)) bad = `${bad} ${i}`;
      await p.keyboard.press("Escape");
      await p.waitForTimeout(120);
    }
    check(`…nor in any watch's dialog (${q})`, !bad, bad);
    await p.close();
  }
}

// ---------------------------------------------------------------- other destinations from the link audit
{
  // A pinned monitor opens the same Details as its tile (it opened more-info).
  const pg = await open("scenario=owner");
  await card(pg, 3).locator("button.mtile", { hasText: "Website" }).first().click();
  await pg.waitForTimeout(400);
  await card(pg, 3).locator("watchfor-detail dialog").getByRole("button", { name: /Pin to dashboard/ }).click();
  await pg.waitForTimeout(300);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(500);
  await pg.evaluate(() => (window.__events = []));
  const pin = card(pg, 3).locator(".pins watchfor-monitor-card");
  if (await pin.count()) {
    await pin.first().locator(".top, ha-card").first().click();
    await pg.waitForTimeout(400);
    check("a pinned monitor opens its Details", await card(pg, 3).locator("watchfor-detail dialog").evaluate((d) => d.open).catch(() => false));
    check("…not Home Assistant's more-info", !(await pg.evaluate(() => window.__events.some((e) => e.t === "hass-more-info"))));
  } else check("a pinned monitor is shown", false, "no pin rendered");
  await pg.close();
}
{
  // "Choose sensors" lands on the sensor picker.
  const pg = await open("scenario=owner&variant=gone050");
  const hh = card(pg, 2);
  await hh.locator(".pfoot").getByRole("button", { name: "Review" }).click();
  await pg.waitForTimeout(300);
  await hh.locator("dialog.sil-dlg").getByRole("button", { name: "Choose sensors" }).click();
  await pg.waitForTimeout(700);
  const pick = hh.locator("watchfor-detail watchfor-gone .pick");
  check("Choose sensors → the watch's sensor picker, open", (await pick.count()) === 1 && (await pick.isVisible()));
  // 0.7, one mode: a watch is never "paused in WatchFor" on a monitor of its own, so there is no Resume.
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  await hh.locator("button.wtile", { hasText: "Appliance" }).first().click();
  await pg.waitForTimeout(500);
  check("no per-watch monitor to resume (one mode)", (await hh.locator("watchfor-detail").getByRole("button", { name: "Resume" }).count()) === 0);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  // The Repairs hint is a link.
  await hh.locator("button.wtile", { hasText: "Door or window" }).first().click();
  await pg.waitForTimeout(500);
  const hint = hh.locator("watchfor-detail watchfor-gone a.hint");
  check("'The same choices are in Settings › Repairs' is a link", (await hint.count()) === 1);
  await hint.click();
  await pg.waitForTimeout(200);
  await leaves(pg, "Repairs hint", "/config/repairs");
  check("…and the dialog closed on the way", !(await hh.locator("watchfor-detail dialog").evaluate((d) => d.open)));
  await pg.close();
}
{
  // Not set up yet: the panel offers Add integration (the status card always did).
  const pg = await open("scenario=notsetup");
  const add = card(pg, 0).getByRole("link", { name: "Add integration" });
  check("not set up: the panel offers Add integration", (await add.count()) === 1);
  await add.click();
  await pg.waitForTimeout(200);
  await leaves(pg, "Add integration", "/config/integrations/dashboard/add?domain=watchfor");
  await pg.close();
}
{
  // The automation tip: a blueprint already imported starts a new automation from it; else Home Assistant imports it.
  const pg = await open("scenario=owner&variant=allclear-tip&blueprints=1&noeditor=1");
  const tip = card(pg, 2).locator(".xtip", { hasText: "Flash your lights" }).first();
  if (await tip.getByRole("button", { name: "Automate…" }).count()) {
    await tip.getByRole("button", { name: "Automate…" }).click();
    await pg.waitForTimeout(300);
    const ev = await pg.evaluate(() => window.__events.find((e) => e.t === "hass-automation-editor")?.d ?? null);
    check("tip, blueprint imported: a new automation from it", ev?.data?.use_blueprint?.path === "watchfor-io/flash_lights.yaml", JSON.stringify(ev));
  } else check("the automation tip shows", false);
  await pg.close();
  const p2 = await open("scenario=owner&variant=allclear-tip&noeditor=1");
  const tip2 = card(p2, 2).locator(".xtip", { hasText: "Flash your lights" }).first();
  await tip2.getByRole("button", { name: "Automate…" }).click();
  await p2.waitForTimeout(300);
  check("tip, not imported: Home Assistant's import page", (await p2.evaluate(() => location.pathname)) === "/_my_redirect/blueprint_import");
  const imported = new URLSearchParams(await p2.evaluate(() => location.search)).get("blueprint_url") ?? "";
  check(
    "…of this release's blueprint (its tag, never main)",
    imported === `https://raw.githubusercontent.com/watchfor-io/home-assistant/v${VERSION}/blueprints/automation/watchfor/flash_lights.yaml`,
    imported,
  );
  check("…with a history entry that names the panel", (await p2.evaluate(() => history.state?.from)) === PANEL);
  await p2.close();
}
{
  // Leaving from a dialog: Open in Home Assistant on a device line, Edit this watch on a watch of your own.
  const pg = await open("scenario=owner");
  const hh = card(pg, 2);
  await hh.locator("button.wtile", { hasText: "Device health" }).first().click();
  await pg.waitForTimeout(500);
  const det = hh.locator("watchfor-detail");
  const link = det.getByRole("link", { name: /^Open in Home Assistant: / }).first();
  const href = await link.getAttribute("href");
  await link.click();
  await pg.waitForTimeout(200);
  await leaves(pg, "a device line's Open in Home Assistant", href);
  await hh.locator("button.wtile", { hasText: "Water leak" }).first().click();
  await pg.waitForTimeout(500);
  // 0.7.1: a watch of your own stays in the panel: its own editor (QA 0.7 had the Watches list, that watch highlighted).
  await det.getByRole("button", { name: "Edit this watch" }).click();
  await pg.waitForTimeout(500);
  const ws = hh.locator("watchfor-settings dialog");
  check(
    "Edit this watch (a watch of your own) → its editor here",
    ((await ws.locator("h2").first().textContent()) ?? "").trim() === "Water leak" &&
      (await pg.evaluate(() => location.pathname)) === PANEL &&
      (await ws.locator("watchfor-watch-editor").count()) === 1,
  );
  check("…in view, with its fields", (await ws.locator("watchfor-watch-editor #we-name").isVisible()) && (await ws.locator("watchfor-watch-editor #we-name").inputValue()) === "Water leak");
  // QA 0.7.1: its one link is WatchFor's Alerting (how urgent is set there), in a new tab.
  const links = await ws.locator("a").evaluateAll((as) => as.map((a) => `${a.getAttribute("href")}|${a.getAttribute("target")}`));
  check("…no way out to Home Assistant but All settings", links.length === 1 && /^https:\/\/watchfor\.io\/.*tab=alerting\|_blank$/.test(links[0]), JSON.stringify(links));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  // "Home Assistant online" has nothing to change: no Edit.
  await hh.locator("button.wtile", { hasText: "Home Assistant online" }).first().click();
  await pg.waitForTimeout(400);
  check("Home Assistant online: no Edit this watch (nothing to change)", (await det.getByText("Edit this watch").count()) === 0);
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} check(s) failed` : "all checks passed");
process.exit(failed ? 1 : 0);
