// 0.7.2 in a real browser (mock hass): System health's two new rows. An integration logging far more errors than usual
// ("Tuya · 312 errors in the last hour · Usually about 4 — check its logs") and an app (Home Assistant 2026's add-on)
// that should run but is stopped ("Mosquitto broker · Stopped · It should start at boot — start it in Settings ›
// Apps"). Their own words in the headline, the tiles and the dialog; Open app goes to the app's page inside Home
// Assistant; Ignore (until it calms down / runs again, or for good) from the mouse and the keyboard, each with Undo;
// Ignored & paused lists them with their way back; users who aren't admins get neither button. EN, LT and DE at
// 1440/1280/768/390: nothing cut off, nothing sticking out.
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";
import { heroVsBlock } from "./hero-075.mjs";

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
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=allok&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 Needs attention (0.7.5: with the incidents), 2 Home health
const text = async (loc) => ((await loc.textContent()) ?? "").replace(/\s+/g, " ").trim();
// ?zh072=1's garage bridge: when it went, as the card says it (its date too when that isn't today).
const garageWent = (pg, lang, h12) =>
  pg.evaluate(
    ([lang, h12]) => {
      const went = new Date(globalThis.__zh072Went);
      const day = (d) => new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit" }).format(d);
      // A 12-hour clock has no leading zero ("1:54 AM"), as the card and Home Assistant write it.
      const opts = { hour: h12 ? "numeric" : "2-digit", minute: "2-digit", hour12: h12 };
      if (day(went) !== day(new Date())) Object.assign(opts, { month: "short", day: "numeric" });
      return new Intl.DateTimeFormat(lang, opts).format(went).replace(/\s+/gu, " ");
    },
    [lang, h12],
  );
const sent = (pg) => pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
const sysRow = (pg) => card(pg, 1).locator("li.na-row", { hasText: /System health|Sistemos būklė|Systemzustand/ }).first();
// 0.7.5: an incident's reason (what happened, with its time) on its row: wherever the row says it.
const whyOf = (row) => row.locator(".na-text span").filter({ hasText: /\((since|nuo) [^)]*\)$/u }).last();
const openDialog = async (pg) => {
  await card(pg, 2).locator('button.wtile[data-watch="system_health"]').click();
  await pg.waitForTimeout(400);
  return card(pg, 2).locator("watchfor-detail");
};
const deepActive = (pg) =>
  pg.evaluate(() => {
    let a = document.activeElement;
    while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
    return a ? { cls: String(a.className), label: a.getAttribute("aria-label"), text: a.textContent?.trim() ?? "", visible: a.matches(":focus-visible") } : null;
  });

// ---------------------------------------------------------------- the words, everywhere
{
  const pg = await open("sys072=1");
  const head = await text(card(pg, 0).locator(".headline"));
  // 0.7.3 (owner, variant A1): the hero a status, no names; the words are on the tile and in Needs attention.
  const hv = await heroVsBlock(pg);
  check("the headline: 'Needs attention' with the block's amber badge (0.7.5), no names", hv.same && hv.tone === "warning" && !/System health|error spikes/.test(head), hv.text);
  const tile = await text(card(pg, 2).locator('button.wtile[data-watch="system_health"] .ws'));
  check("System health's tile: 2 error spikes · 2 apps stopped (never '4 problems')", tile === "2 error spikes · 2 apps stopped", tile);
  const kpi = await text(card(pg, 0).locator(".kpis > .kpi", { hasText: "Home health" }).locator(".k-sub"));
  // 0.7.3 (owner, variant A1): the tile counts, never names.
  check("the Home health tile counts: '8 watches', no names", kpi === "8 watches", kpi);
  const att = sysRow(pg);
  check("Needs attention: the same words", (await text(att.locator(".na-status"))) === "2 error spikes · 2 apps stopped", await text(att.locator(".na-title")));
  const list = att.locator(".dev-list li.said");
  check("…four rows, each what and what to do under its name", (await list.count()) === 4, String(await list.count()));
  const first = await text(list.first());
  check("…'Tuya · 312 errors in the last hour · Usually about 4 — check its logs'", first === "Tuya312 errors in the last hour · Usually about 4 — check its logs", first);
  const app = await text(list.nth(2));
  check("…'Mosquitto broker · Stopped · It should start at boot — start it in Settings › Apps'", app === "Mosquitto broker" + "Stopped · It should start at boot — start it in Settings › Apps", app);

  // The dialog.
  const det = await openDialog(pg);
  const heading = await text(det.locator("h3").first());
  check("the dialog: What's wrong · 2 error spikes · 2 apps stopped", heading === "What's wrong · 2 error spikes · 2 apps stopped", heading);
  const rows = det.locator("ul.items li.said");
  const flat = (await rows.allTextContents()).map((r) => r.replace(/\s+/g, " ").trim());
  check("…Tuya: 312 errors in the last hour, usually about 4", flat[0] === "Tuya 312 errors in the last hour Usually about 4 — check its logs", flat[0]);
  check("…Integration setup: usually none", flat[1] === "Integration setup 40 errors in the last hour Usually none — check its logs", flat[1]);
  check("…Grandma's tracker: Stopped with an error (its own name stays in Home Assistant)", flat[3] === "Grandma's location tracker Stopped with an error It should start at boot — start it in Settings › Apps", flat[3]);
  check("…each an Ignore (admins)", (await det.locator("li.said watchfor-ignore button.ign").count()) === 4);
  const openApp = det.locator("li.said a.icon-btn");
  check("…the apps an Open app, by name for a screen reader", (await openApp.count()) === 2 && (await det.getByRole("link", { name: "Open app: Mosquitto broker" }).count()) === 1);
  check("…to the app's own page in Settings › Apps", (await openApp.first().getAttribute("href")) === "/config/app/core_mosquitto/info", await openApp.first().getAttribute("href"));
  await openApp.first().click();
  await pg.waitForTimeout(200);
  check("…inside Home Assistant (no new tab), the dialog closed", (await pg.evaluate(() => location.pathname)) === "/config/app/core_mosquitto/info" && (await card(pg, 2).locator("watchfor-detail dialog[open]").count()) === 0, await pg.evaluate(() => location.pathname));
  await pg.close();
}

// ---------------------------------------------------------------- Ignore from the dialog, by keyboard, and Undo
{
  const pg = await open("sys072=1");
  const det = await openDialog(pg);
  const ign = det.locator("li.said").first().locator("watchfor-ignore button.ign");
  check("Ignore is named for its row", (await ign.getAttribute("aria-label")) === "Ignore: Tuya" && (await ign.getAttribute("aria-haspopup")) === "menu");
  // Keyboard: Tab until Tuya's Ignore has focus (a visible focus ring: from the keyboard).
  let reached = false;
  for (let i = 0; i < 40 && !reached; i++) {
    await pg.keyboard.press("Tab");
    const a = await deepActive(pg);
    reached = a?.label === "Ignore: Tuya";
    if (reached) check("…reached with Tab, the ring from the keyboard (focus-visible)", a.visible === true, JSON.stringify(a));
  }
  check("…Tab reaches it", reached);
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(250);
  const menu = det.locator("li.said").first().locator("watchfor-ignore .menu");
  const items = (await menu.locator("[role=menuitem]").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  check(
    "…its menu: until it calms down, for good",
    items[0] === "Until it calms downCounts again once its errors are back to normal" && items[1] === "For goodCount it again from Ignored & paused",
    items.join(" | "),
  );
  const active = await deepActive(pg);
  check("…the first choice has focus", active?.text?.startsWith("Until it calms down"), JSON.stringify(active));
  await pg.keyboard.press("ArrowDown");
  await pg.keyboard.press("ArrowUp");
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(500);
  const changes = await sent(pg);
  check("…sends 'until it calms down' for Tuya's error log", JSON.stringify(changes.at(-1)) === JSON.stringify({ snooze_error_log: "tuya" }), JSON.stringify(changes));
  await pg.waitForTimeout(800);
  const ghost = det.locator("li.ghost");
  check("…the line says so, with Undo", (await ghost.count()) === 1 && (await text(ghost.locator(".ghost-t"))) === "Tuya — ignored until it calms down", await text(ghost));
  check("…the heading counts one spike now", (await text(det.locator("h3").first())) === "What's wrong · 1 error spike · 2 apps stopped", await text(det.locator("h3").first()));
  await ghost.getByRole("button", { name: "Undo" }).click();
  await pg.waitForTimeout(1000);
  check("Undo: sent back", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ unsnooze_error_log: "tuya" }), JSON.stringify(await sent(pg)));
  check("…and the row is back", (await det.locator("li.said", { hasText: "Tuya" }).count()) === 1);
  await pg.close();
}

// ---------------------------------------------------------------- an app ignored for good from Needs attention
{
  const pg = await open("sys072=1");
  const row = sysRow(pg).locator(".dev-list li.said", { hasText: "Grandma" });
  await row.hover();
  await row.getByRole("button", { name: "Ignore: Grandma's location tracker" }).click();
  await pg.waitForTimeout(250);
  const items = (await row.locator("[role=menuitem]").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  check("an app's menu: until it runs again, for good", items[0] === "Until it runs againCounts again once it's running" && items[1]?.startsWith("For good"), items.join(" | "));
  await row.locator('[data-choice="addon_good"]').click();
  await pg.waitForTimeout(500);
  check("…sends 'for good' for the app's slug", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ ignore_addon: "local_grandma_tracker" }));
  await pg.waitForTimeout(800);
  const ghost = sysRow(pg).locator(".dev-list li.ghost");
  check("…'— not counted any more', with Undo", (await text(ghost.locator(".ghost-t"))) === "Grandma's location tracker — not counted any more" && (await ghost.getByRole("button", { name: "Undo" }).count()) === 1, await text(ghost));
  check("…the summary counts one app now", (await text(sysRow(pg).locator(".na-status"))) === "2 error spikes · 1 app stopped", await text(sysRow(pg).locator(".na-title")));
  // Open app here too (admins), inside Home Assistant.
  const link = sysRow(pg).getByRole("link", { name: "Open app: Mosquitto broker" });
  check("…Open app beside the app in the list", (await link.getAttribute("href")) === "/config/app/core_mosquitto/info");
  await link.click();
  await pg.waitForTimeout(150);
  check("…inside Home Assistant", (await pg.evaluate(() => location.pathname)) === "/config/app/core_mosquitto/info");
  await pg.close();
}

// ---------------------------------------------------------------- Ignored & paused
{
  const pg = await open("sys072=1");
  await card(pg, 2).locator(".pf-sil").getByRole("button", { name: "Review" }).click();
  await pg.waitForTimeout(400);
  const dlg = card(pg, 2).locator("dialog[open]").last();
  const zha = dlg.locator("li.sil-row", { hasText: "Zigbee Home Automation" });
  check("an error log muted: 'until it calms down'", /^until it calms down · /.test(await text(zha.locator(".sil-side"))), await text(zha.locator(".sil-side")));
  const frigate = dlg.locator("li.sil-row", { hasText: "Frigate" });
  check("an app ignored for good: by whom", (await text(frigate.locator(".sil-side"))).endsWith("by Anna"), await text(frigate.locator(".sil-side")));
  await zha.getByRole("button", { name: "Stop ignoring" }).click();
  await pg.waitForTimeout(400);
  check("…Stop ignoring sends its way back", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ unsnooze_error_log: "zha" }), JSON.stringify(await sent(pg)));
  await frigate.getByRole("button", { name: "Count it again" }).click();
  await pg.waitForTimeout(400);
  check("…Count it again too", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ unignore_addon: "local_frigate" }), JSON.stringify(await sent(pg)));
  await pg.close();
}

// ---------------------------------------------------------------- not an admin: neither button
{
  const pg = await open("sys072=1&admin=0");
  const det = await openDialog(pg);
  check("a user who isn't an admin reads the rows", (await det.locator("li.said").count()) === 4);
  check("…without Ignore or Open app", (await det.locator("li.said watchfor-ignore button.ign, li.said a.icon-btn").count()) === 0);
  await pg.close();
}

// ---------------------------------------------------------------- Lithuanian and German
for (const [lang, head, first, app] of [
  ["lt", "Reikia dėmesio 1", "Tuya 312 klaidų per paskutinę valandą Paprastai apie 4 – patikrinkite žurnalą", "Mosquitto broker Sustabdyta Ji turėtų pasileisti kartu su sistema – paleiskite ją skiltyje Nustatymai › Programėlės"],
  ["de", "Zu beachten 1", "Tuya 312 Fehler in der letzten Stunde Sonst etwa 4 – prüfe die Protokolle", "Mosquitto broker Gestoppt Sollte beim Systemstart starten – starte sie unter Einstellungen › Apps"],
]) {
  const pg = await open(`sys072=1&lang=${lang}`);
  const h = await text(card(pg, 0).locator(".headline"));
  check(`${lang}: the headline in its language`, h.endsWith(head), h);
  const det = await openDialog(pg);
  const flat = (await det.locator("ul.items li.said").allTextContents()).map((r) => r.replace(/\s+/g, " ").trim());
  check(`${lang}: an error spike in Home Assistant's words`, flat[0] === first, flat[0]);
  check(`${lang}: an app too`, flat[2] === app, flat[2]);
  await det.locator("li.said").first().hover();
  await det.locator("li.said").first().locator("watchfor-ignore button.ign").click();
  await pg.waitForTimeout(250);
  const menu = (await det.locator("li.said").first().locator("[role=menuitem] .mt").allTextContents()).join(" | ");
  check(`${lang}: Ignore's choices in its language`, menu === (lang === "lt" ? "Kol nurims | Visam laikui" : "Bis es sich beruhigt | Dauerhaft"), menu);
  await pg.close();
}

// ---------------------------------------------------------------- nothing cut off, nothing sticking out
for (const lang of ["en", "lt", "de"]) {
  for (const width of [1440, 1280, 768, 390]) {
    for (const where of ["list", "dialog"]) {
      const pg = await open(`sys072=long&lang=${lang}`, { width, height: 1000 });
      if (where === "dialog") await openDialog(pg);
      const bad = await pg.evaluate((dialog) => {
        const all = [];
        const walk = (root) => {
          for (const el of root.querySelectorAll("*")) {
            all.push(el);
            if (el.shadowRoot) walk(el.shadowRoot);
          }
        };
        walk(document);
        const rows = all.filter((el) => el.matches(dialog ? "watchfor-detail li.said, ul.items > li.said" : ".dev-list > li.said") && el.getBoundingClientRect().width);
        const out = [];
        for (const row of rows) {
          const r = row.getBoundingClientRect();
          for (const el of row.querySelectorAll(".n, .s, .d, .dn, .dsub, a.icon-btn, watchfor-ignore")) {
            const e = el.getBoundingClientRect();
            if (!e.width) continue;
            const cs = getComputedStyle(el);
            const cut =
              cs.textOverflow === "ellipsis" ||
              (cs.webkitLineClamp && cs.webkitLineClamp !== "none") ||
              (el.scrollWidth > el.clientWidth + 1 && cs.overflowX !== "visible") ||
              e.right > r.right + 1 ||
              e.left < r.left - 1;
            if (cut) out.push(`${el.className || el.tagName}: ${Math.round(e.right - r.right)} px`);
          }
        }
        return { rows: rows.length, out };
      }, where === "dialog");
      check(`${lang}/${width}/${where}: the rows fit, nothing cut off`, bad.rows === 4 && bad.out.length === 0, `${bad.rows} rows; ${bad.out.slice(0, 4).join("; ")}`);
      await pg.close();
    }
  }
}

// ---------------------------------------------------------------- QA: a Zigbee bridge away, and an incident's time
{
  const pg = await open("zh072=1");
  const row = card(pg, 1).locator("li.na-row.prob", { hasText: "Device health" }).first();
  const line = "Zigbee2MQTT Bridge offline: 5 devices not checked";
  check("Needs attention: Device health's row says its verdict is held, muted, under its words", (await text(row.locator(".na-held"))) === line, await text(row.locator(".na-held")));
  const colors = await row.evaluate((el) => {
    const held = el.querySelector(".na-held");
    const title = el.querySelector(".na-title");
    return held && title ? [getComputedStyle(held).color, getComputedStyle(title).color, held.getBoundingClientRect().top >= title.getBoundingClientRect().bottom - 1] : null;
  });
  check("…muted (not the title's colour), on its own line below it", !!colors && colors[0] !== colors[1] && colors[2] === true, JSON.stringify(colors));
  await row.locator("button.na-hit").first().click();
  await pg.waitForTimeout(400);
  const dlg = card(pg, 1).locator("watchfor-detail");
  check("its dialog says it too", (await text(dlg.locator(".note.zigbee-held"))) === line, await text(dlg.locator(".note.zigbee-held")));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(300);
  check("…no other row says it", (await card(pg, 1).locator("li.na-row .na-held").count()) === 1);
  // An incident WatchFor keeps with the integration's 24-hour time: as stored on a 24-hour profile (dated when it
  // isn't today, QA final), …
  const inc = card(pg, 1).locator("li.na-row.inc", { hasText: "Garage bridge" }).first();
  const went = await garageWent(pg, "en", false);
  const why = whyOf(inc);
  const whyText = async () => ((await why.count()) ? await text(why) : `(no reason on the row: ${await text(inc.locator(".na-text"))})`);
  check(`24-hour profile: the incident's reason on its row ('offline (since ${went})')`, (await whyText()).endsWith(`offline (since ${went})`), await whyText());
  // … and in the user's 12-hour format once the profile says so.
  await pg.evaluate(() => window.__hassChanged({ locale: { language: "en", number_format: "language", time_format: "12" } }));
  await pg.waitForTimeout(500);
  const twelve = await whyText();
  const went12 = await garageWent(pg, "en", true);
  check(`12-hour profile: 'since ${went12}'`, twelve.endsWith(`offline (since ${went12})`), twelve);
  // 0.7.2 QA: the time and its AM/PM never part where the line wraps (a no-break space), at any width.
  // Read in the page: Playwright's textContent() hands a no-break space back as a plain one.
  const raw = (await why.count()) ? await why.evaluate((el) => el.textContent ?? "") : "";
  check("…the time and its AM/PM joined by a no-break space", /\d\u00a0[AP]M\)$/u.test(raw), JSON.stringify(raw));
  for (const width of [390, 320]) {
    await pg.setViewportSize({ width, height: 1000 });
    await pg.waitForTimeout(300);
    const oneLine = !(await why.count()) ? false : await why.evaluate((el) => {
      const node = [...el.childNodes].find((n) => n.nodeType === 3 && /\d\u00a0[AP]M/u.test(n.textContent));
      if (!node) return false;
      const m = /\d{1,2}:\d\d\u00a0[AP]M/u.exec(node.textContent);
      if (!m) return false;
      const r = document.createRange();
      r.setStart(node, m.index);
      r.setEnd(node, m.index + m[0].length);
      return r.getClientRects().length === 1;
    });
    check(`${width}: "${went12.replace(/^.*, /u, "")}" on one line`, oneLine);
  }
  await pg.close();
}
// 0.7.2 review (round 3): an incident's time without its date, written in Home Assistant's zone, shown in the browser's
// ("local" profile) on the day it was written: never a later day, never after now. Open incidents and the hero.
{
  const pg = await open("zh072=tz");
  const server = "Pacific/Kiritimati";
  await pg.evaluate((zone) => window.__hassChanged({ config: { language: "en", time_zone: zone }, locale: { language: "en", number_format: "language", time_format: "24", time_zone: "local" } }), server);
  await pg.waitForTimeout(600);
  const expected = await pg.evaluate(() => {
    const started = globalThis.__zh072Started;
    const at = new Date(Math.floor((started - 10 * 60_000) / 60_000) * 60_000);
    const day = (d) => new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit" }).format(d);
    const opts = { hour: "2-digit", minute: "2-digit", hour12: false };
    if (day(at) !== day(new Date())) Object.assign(opts, { month: "short", day: "numeric" });
    return { text: `Garage bridge offline (since ${new Intl.DateTimeFormat("en", opts).format(at)})`, future: at.getTime() > Date.now() };
  });
  const inc = card(pg, 1).locator("li.na-row.inc", { hasText: "Garage bridge" }).first();
  const whyEl = whyOf(inc);
  const whyNow = async () => ((await whyEl.count()) ? await text(whyEl) : `(no reason on the row: ${await text(inc.locator(".na-text"))})`);
  const why = await whyNow();
  const tail = (x) => x.replace(/\s+/gu, " ").replace(/^Garage bridge /u, "");
  check("Needs attention: the incident's time on the day it was written, in the browser's zone", why.endsWith(tail(expected.text)) && !expected.future, `${why} | expected ${expected.text}`);
  // 0.7.3 (owner, variant A1): nothing under the hero any more (the incident's words are on its row, above).
  check("…and nothing under the hero", (await card(pg, 0).locator(".subline").count()) === 0);
  // QA final: never a second "since" on the row. 0.7.4 (owner, item 4 B): how long it has been open, as the watch's
  // dialog says it; when it opened on hover.
  const side = await text(inc.locator(".since").first());
  const hover = await inc.locator(".since").first().getAttribute("title");
  check("…its row says how long it has been open ('open for …'), one 'since' on the row", /^open for \d/u.test(side) && ((await text(inc)).match(/\bsince\b/gu) ?? []).length === 1, `${side} | ${await text(inc)}`);
  check("…when it opened on hover", /\d{1,2}:\d{2}/u.test(hover ?? ""), hover ?? "");
  // QA final: a "server" profile (Home Assistant's zone shown): its day too when it isn't today there, as "What's
  // wrong" says it ("Dec 19, 23:01"), never a bare "23:01".
  await pg.evaluate((zone) => window.__hassChanged({ config: { language: "en", time_zone: zone }, locale: { language: "en", number_format: "language", time_format: "24", time_zone: "server" } }), server);
  await pg.waitForTimeout(600);
  const there = await pg.evaluate((zone) => {
    const started = globalThis.__zh072Started;
    const at = new Date(Math.floor((started - 10 * 60_000) / 60_000) * 60_000);
    const day = (d) => new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", timeZone: zone }).format(d);
    const opts = { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: zone };
    const dated = day(at) !== day(new Date());
    if (dated) Object.assign(opts, { month: "short", day: "numeric" });
    return { text: `Garage bridge offline (since ${new Intl.DateTimeFormat("en", opts).format(at)})`, dated };
  }, server);
  const whyThere = await whyNow();
  check(`'server' profile: the time in Home Assistant's zone${there.dated ? ", with its day" : ""}`, whyThere.endsWith(tail(there.text)), `${whyThere} | expected ${there.text}`);
  await pg.close();
}
// 0.7.2 QA: a watch otherwise fine while some of it is held: never a green "OK ✓". The Zigbee watch reports the bridge
// (&zigbee=offline): Device health only says what it can't check.
{
  const pg = await open("zh072=partly&zigbee=offline");
  const head = await text(card(pg, 0).locator(".headline"));
  check("…the hero a status, never the bridge's name, never 'All good' (0.7.3)", !/Zigbee/u.test(head) && !/All good/u.test(head), head);
  const tile = card(pg, 2).locator('button.wtile[data-watch="device_health"]').first();
  const ws = tile.locator(".ws");
  check("Device health partly held: 'Not checked: 5 of 7 (Zigbee2MQTT Bridge offline)'", (await text(ws)) === "Not checked: 5 of 7 (Zigbee2MQTT Bridge offline)", await text(ws));
  check("…grey, without the green tick", (await ws.evaluate((el) => el.classList.contains("pend"))) && (await ws.locator("svg, .ok-mark").count()) === 0);
  // 0.7.2 QA final: its dialog the same (neutral, no tick), and it says what isn't checked once: in Status.
  await tile.click();
  await pg.waitForTimeout(600);
  const dlg = card(pg, 2).locator("watchfor-detail");
  const status = dlg.locator(".stat").first();
  const said = await dlg.evaluate((el) => {
    const root = el.shadowRoot ?? el;
    const wrap = root.querySelector(".wrap");
    const body = root.querySelector(".body")?.textContent ?? "";
    return { wrap: wrap?.className ?? "", text: body.replace(/\s+/gu, " "), held: root.querySelectorAll(".zigbee-held").length, reason: root.querySelector(".note.reason")?.textContent?.trim() ?? "" };
  });
  check("Device health dialog: Status 'Not checked: 5 of 7 (…)', grey, no tick", (await text(status.locator(".v"))) === "Not checked: 5 of 7 (Zigbee2MQTT Bridge offline)" && ((await status.getAttribute("class")) ?? "").includes("tone-neutral") && (await status.locator(".ok-mark, svg").count()) === 0, `${await text(status.locator(".v"))} · ${await status.getAttribute("class")}`);
  check("…the dialog's colour neutral, as its tile", said.wrap.includes("tone-neutral"), said.wrap);
  check("…What's checked: only what it checked", said.reason === "2 devices online, no low batteries", said.reason);
  check("…'not checked' said once (no held line, nothing in the reason)", said.held === 0 && (said.text.match(/not checked/giu) ?? []).length === 1, said.text);
  await pg.close();
}
// 0.7.2 QA final: no Zigbee watch, Device health alone reports the bridge away. Counting down to its line: "Checking
// Zigbee2MQTT Bridge — offline, waiting …", grey; the hero and Home health never "All good" / "All OK". Past its time:
// its problem, amber, named by the hero.
// 0.7.2 review (round 4): also when all it checks is behind the bridge (alone-held); the Needs attention line says
// "Checking" once.
for (const [q, want] of [["zh072=alone", "grace"], ["zh072=alone-held", "grace"], ["zh072=alone-over", "problem"]]) {
  const pg = await open(q);
  const head = await text(card(pg, 0).locator(".headline"));
  const pulse = (await card(pg, 0).locator(".pulse").first().getAttribute("class")) ?? "";
  const kpi = card(pg, 0).locator(".kpi", { hasText: "Home health" }).first();
  const kpiValue = await text(kpi.locator(".k-value"));
  const tile = card(pg, 2).locator('button.wtile[data-watch="device_health"]').first();
  const ws = await text(tile.locator(".ws"));
  const tileTone = ((await tile.getAttribute("class")) ?? "").match(/tone-(\w+)/u)?.[1];
  const zigbeeTile = await card(pg, 2).locator('button.wtile[data-watch="zigbee"]').count();
  check(`${q}: no Zigbee watch here`, zigbeeTile === 0);
  check(`${q}: the hero never 'All good', its dot never green`, !/All good/u.test(head) && !pulse.includes("s-ok"), `${head} · ${pulse}`);
  check(`${q}: Home health never 'All OK'`, kpiValue !== "All OK", kpiValue);
  if (want === "grace") {
    check(`${q}: Device health 'Checking Zigbee2MQTT Bridge — offline, waiting …', grey, never 'Not checked'`, /^Checking Zigbee2MQTT Bridge — offline, waiting \d+ min$/u.test(ws) && tileTone === "neutral", `${ws} · ${tileTone}`);
    const att = card(pg, 1).locator(".att-checking");
    const said = await att.evaluate((el) => ({ et: el.querySelector(".et")?.textContent?.trim() ?? "", eb: el.querySelectorAll(".eb").length, text: el.textContent ?? "" })).catch(() => null);
    check(
      `${q}: Needs attention says it once ('Checking Zigbee2MQTT Bridge — offline, waiting …', no 'Checking' over it)`,
      !!said && said.et.replace(/\s+/gu, " ") === ws.replace(/\s+/gu, " ") && said.eb === 0 && (said.text.match(/checking/giu) ?? []).length === 1,
      JSON.stringify(said),
    );
  } else {
    check(`${q}: Device health reports the bridge, amber`, /Zigbee2MQTT Bridge/u.test(ws) && tileTone === "warning", `${ws} · ${tileTone}`);
    const hv = await heroVsBlock(pg);
    check(`${q}: …and the hero says 'Needs attention' with the block's amber badge, no names (0.7.5)`, hv.same && hv.tone === "warning" && !/Device health|Zigbee2MQTT Bridge/u.test(head), hv.text);
  }
  await pg.close();
}
// 0.7.2 QA final: a watch that can't check is amber on every tile and in its dialog, whatever its own severity.
{
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check("no page errors (cantcheck)", false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=cantcheck`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  const tones = await card(pg, 2).locator("button.wtile").evaluateAll((els) =>
    els.filter((el) => /^Can't check/u.test(el.querySelector(".ws")?.textContent?.trim() ?? "")).map((el) => [el.querySelector(".wn")?.textContent?.trim(), (el.className.match(/tone-(\w+)/u) ?? [])[1]]),
  );
  check("every can't-check tile amber (Freezer as Door and Leak)", tones.length >= 3 && tones.every(([, tone]) => tone === "warning"), JSON.stringify(tones));
  await card(pg, 2).locator("button.wtile", { hasText: "Freezer too warm" }).first().click();
  await pg.waitForTimeout(600);
  const dlg = card(pg, 2).locator("watchfor-detail");
  const tone = await dlg.evaluate((el) => (el.shadowRoot ?? el).querySelector(".wrap")?.className ?? "");
  const box = await dlg.locator("watchfor-gone .box").first().getAttribute("class");
  check("…its dialog amber, its sensor's box amber", tone.includes("tone-warning") && (box ?? "").includes("tone-warning"), `${tone} · ${box}`);
  await pg.close();
}
// 0.7.2 QA: a sensor that can't report because its integration isn't running: the cause named, no "Replace…" (the
// sensor isn't the problem); one whose cause isn't known keeps "Replace…".
for (const [variant, cause] of [["cantcheck-cause", true], ["cantcheck", false]]) {
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check(`no page errors (${variant})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=${variant}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  await card(pg, 2).locator("button.wtile", { hasText: "Freezer too warm" }).first().click();
  await pg.waitForTimeout(600);
  const box = card(pg, 2).locator("watchfor-detail watchfor-gone .box", { hasText: "Garage freezer temperature" }).first();
  const note = await text(box.locator(".note").first());
  const replace = await box.locator("button", { hasText: /^Replace/u }).count();
  if (cause) check("can't report, its integration down: named, no 'Replace…'", /^Garage freezer temperature is unavailable since .+: Zigbee2MQTT isn't running$/u.test(note) && replace === 0, `${note} · replace ${replace}`);
  if (cause) {
    const all = await card(pg, 2).locator("watchfor-detail watchfor-gone").first().evaluate((el) => (el.shadowRoot ?? el).textContent ?? "");
    check("…the cause said once (no 'Zigbee2MQTT isn't running, so 1 sensor can't report' as well)", (all.match(/isn't running/gu) ?? []).length === 1, all.replace(/\s+/gu, " ").slice(0, 240));
  }
  else check("…cause not known: 'Replace…' stays", !note.includes("isn't running") && replace === 1, `${note} · replace ${replace}`);
  await pg.close();
}
// 0.7.2 QA: the Zigbee coordinator watch with every coordinator left out: says so, settled, no incident.
{
  const pg = await open("zh072=none");
  const tile = card(pg, 2).locator('button.wtile[data-watch="zigbee"]').first();
  const word = await text(tile.locator(".ws"));
  check("Zigbee watch, nothing selected: 'No coordinator selected'", word === "No coordinator selected", word);
  check("…never 'Checking' nor 'No Zigbee coordinator found'", !/Checking|found/u.test(await text(tile)), await text(tile));
  await pg.close();
}
// QA (0.7.2): the Zigbee dialog's grey advice line says its time in the profile's format too, as the line above it.
{
  const pg = await open("zigbee=not_loaded");
  await pg.evaluate(() => window.__hassChanged({ locale: { language: "en", number_format: "language", time_format: "12" } }));
  await pg.waitForTimeout(500);
  await card(pg, 2).locator('button.wtile[data-watch="zigbee"]').first().click();
  await pg.waitForTimeout(500);
  const note = await text(pg.locator("watchfor-detail dialog[open] .note.advice").first());
  check("12-hour profile: the Zigbee dialog's advice line in 12 hours ('since … AM/PM'), never the integration's 24-hour time", /^ZHA isn't running — is the Zigbee radio plugged in\? \(since \d{1,2}:\d\d\s[AP]M\)$/u.test(note), note);
  await pg.close();
}
{
  const pg = await open("zh072=1&lang=lt");
  const row = card(pg, 1).locator("li.na-row.prob", { hasText: /Prietaisų būklė|Device health/ }).first();
  const held = await text(row.locator(".na-held"));
  check("LT: the held line in Lithuanian", held === "Zigbee2MQTT Bridge – nėra ryšio: 5 prietaisai netikrinami", held);
  const incRow = card(pg, 1).locator("li.na-row.inc", { hasText: "Garage bridge" }).first();
  const incWhy = whyOf(incRow);
  const inc = (await incWhy.count()) ? await text(incWhy) : `(no reason on the row: ${await text(incRow.locator(".na-text"))})`;
  const wentLt = await garageWent(pg, "lt", false);
  check(`LT, 24 hours: 'nuo ${wentLt}' stays`, inc.endsWith(`nėra ryšio (nuo ${wentLt})`), inc);
  for (const width of [1280, 390]) {
    await pg.setViewportSize({ width, height: 1000 });
    await pg.waitForTimeout(300);
    const fit = await row.evaluate((el) => {
      const r = el.getBoundingClientRect();
      const h = el.querySelector(".na-held")?.getBoundingClientRect();
      return h ? h.right <= r.right + 1 && h.left >= r.left - 1 && h.width > 0 : false;
    });
    check(`LT/${width}: the held line fits its row`, fit);
  }
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
