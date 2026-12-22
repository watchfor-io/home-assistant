// 0.7 in a real browser (mock hass): watches that can't check (seen on a real home: "All good" while Water leak,
// Door/window and the freezer showed "Sensor unavailable"). Never "All good" then: the headline says how many, Home
// health counts them apart, Needs attention has one calm line (Safety watches first, amber; the others grey) with
// Choose sensors (the watch's picker). Not while Home Assistant starts, and not for a sensor that dropped a minute ago.
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";
import { heroVsBlock } from "./hero-075.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
// 0.7.5 (owner): where the hero said "Degraded" (or "1 problem"), it says "Needs attention" with the block's own badge.
const heroTone = async (pg, tone) => {
  const hv = await heroVsBlock(pg);
  return hv.same && hv.tone === tone;
};
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};
const open = async (q, viewport = { width: 1440, height: 1000 }) => {
  const pg = await browser.newPage({ viewport });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 needs attention (0.7.5: incidents in it), 2 Home health
const text = async (loc) => ((await loc.textContent()) ?? "").replace(/\s+/g, " ").trim();
/** An element's own text, shadow root included. */
const shadowText = async (loc) => ((await loc.evaluate((el) => el.shadowRoot?.textContent ?? el.textContent)) ?? "").replace(/\s+/g, " ").trim();
const healthKpi = (pg) => card(pg, 0).locator(".kpi", { hasText: /Home health|Namų būklė|Hausstatus/ });
const cantRow = (pg) => card(pg, 1).locator("li.cant-row");
// A clock time, with the day when it isn't today ("Dec 18, 23:53").
const TIME = "(?:[^,]+, )?\\d{1,2}:\\d{2}";

// ---------------------------------------------------------------- three watches can't check
{
  const pg = await open("variant=cantcheck");
  // 0.7.5 (owner): a check that can't run: "Needs attention" with the block's badge, never All good; names only in Needs attention.
  check("the headline: 'Needs attention' with the block's amber badge (never All good), no names", (await heroTone(pg, "warning")) && (await card(pg, 0).locator(".subline").count()) === 0, await text(card(pg, 0).locator(".headline")));
  check("…Needs attention names the Safety watch first, why and since when", (await text(cantRow(pg).locator(".att-name"))).startsWith("Water leak"), await text(cantRow(pg).locator(".att-name")));
  check("…a calm amber dot (a Safety watch), no ping", (await card(pg, 0).locator(".pulse.s-warning").count()) === 1 && (await card(pg, 0).locator(".pulse.ping").count()) === 0);
  check("Home health: 6 of 9 OK · 3 can't check", (await text(healthKpi(pg).locator(".k-value"))) === "6 of 9 OK" && (await text(healthKpi(pg).locator(".k-sub"))) === "3 can't check", `${await text(healthKpi(pg).locator(".k-value"))} · ${await text(healthKpi(pg).locator(".k-sub"))}`);
  check("…amber, not red", ((await healthKpi(pg).getAttribute("class")) ?? "").includes("tone-warning"));
  check("…no 'sensor unavailable: …' beside it (counted once)", !/sensor unavailable/i.test(await text(healthKpi(pg).locator(".k-sub"))));
  const row = cantRow(pg);
  check("Needs attention: one grouped line", (await row.count()) === 1 && (await card(pg, 1).locator(".att-panel ul.na > li").count()) === 1);
  check("…'Water leak, Door or window left open +1 can't check' (Safety first, then the longest out)", (await text(row.locator(".att-name"))) === "Water leak, Door or window left open +1 can't check", await text(row.locator(".att-name")));
  check("…'their sensors are unavailable'", (await text(row.locator(".att-sum"))) === "their sensors are unavailable");
  check("…amber (Safety watches among them)", ((await row.getAttribute("class")) ?? "").includes("tone-warning"));
  // QA: the badge counts what the hero and Home health count (3 can't check), not lines.
  check("…the badge counts the watches (3), as Home health and the hero", (await text(card(pg, 1).locator(".att-panel .count"))) === "3", await text(card(pg, 1).locator(".att-panel .count")));
  check("…the panel header is calm too (amber, not red)", ((await card(pg, 1).locator(".att-panel .ph").getAttribute("class")) ?? "").includes("tone-warning"));
  const items = row.locator(".cant-list li");
  check("…three watches below, in the same order", (await items.count()) === 3 && (await text(items.first().locator("button.link"))) === "Water leak" && (await text(items.nth(1).locator("button.link"))) === "Door or window left open" && (await text(items.nth(2).locator("button.link"))) === "Freezer too warm");
  check("…each since when", new RegExp(`^since ${TIME}$`).test(await text(items.first().locator(".ds"))), await text(items.first().locator(".ds")));
  check("…each with Choose sensors (a name a screen reader can tell apart)", (await row.getByRole("button", { name: "Choose sensors: Water leak" }).count()) === 1);
  // Collapsing and opening the list.
  await row.locator("button.att-hit").click();
  await pg.waitForTimeout(150);
  check("the line folds", (await items.count()) === 0 && (await row.locator("button.att-hit").getAttribute("aria-expanded")) === "false");
  await row.locator("button.att-hit").click();
  await pg.waitForTimeout(150);
  check("…and opens again", (await items.count()) === 3);
  // Home health's tiles: never "OK" for a watch that can't check, also one still holding what WatchFor was told.
  const door = card(pg, 2).locator("button.wtile", { hasText: "Door or window left open" });
  check("Home health: the door watch (held OK) says it can't check", new RegExp(`^Can't check · since ${TIME}$`).test(await text(door.locator(".ws"))), await text(door.locator(".ws")));
  check("…amber for a Safety watch", ((await door.getAttribute("class")) ?? "").includes("tone-warning"));
  const freezer = card(pg, 2).locator("button.wtile", { hasText: "Freezer too warm" });
  // 0.7.2 QA final: amber for every watch that can't check (WatchFor opens its incident at once), not only Safety.
  check("…amber for the freezer too", ((await freezer.getAttribute("class")) ?? "").includes("tone-warning"));
  const order = await card(pg, 2).locator("button.wtile .wn").allTextContents();
  check("…they come first in Home health, in the same order", order.slice(0, 3).map((x) => x.trim()).join("|") === "Water leak|Door or window left open|Freezer too warm", order.slice(0, 3).join("|"));
  // Choose sensors: the watch's own dialog, the picker open on its unavailable sensor.
  await row.getByRole("button", { name: "Choose sensors: Water leak" }).click();
  await pg.waitForTimeout(700);
  const d = card(pg, 1).locator("watchfor-detail");
  check("Choose sensors opens Water leak's dialog", ((await d.locator("h2").first().textContent()) ?? "").trim() === "Water leak");
  const gone = d.locator("watchfor-gone");
  check("…saying which sensor and since when", new RegExp(`Bathroom leak sensor is unavailable since ${TIME}`).test(await shadowText(gone)), await shadowText(gone));
  check("…with the picker open on it", (await gone.locator(".pick").count()) === 1 && (await text(gone.locator(".pick"))).includes("Water leak 2"));
  await gone.locator(".pick button.cand").first().click();
  await pg.waitForTimeout(400);
  const fixes = await pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.callWS);
  check("…a pick replaces the sensor", fixes > 0 && ((await shadowText(gone)).includes("Saved") || (await gone.locator(".pick").count()) === 0), await shadowText(gone));
  await pg.keyboard.press("Escape");
  await pg.close();
}

// ---------------------------------------------------------------- Ignore: the failing integration's menu, with Undo
{
  const pg = await open("variant=cantcheck");
  const row = cantRow(pg);
  const sentSet = () => pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
  // QA: Ignore names the sensor (its watch is the context in the menu).
  const ign = row.getByRole("button", { name: "Ignore: Bathroom leak sensor" });
  check("each watch has Ignore, naming its sensor (a name a screen reader can tell apart)", (await ign.count()) === 1 && (await row.getByRole("button", { name: "Ignore: Garage freezer temperature" }).count()) === 1);
  await ign.click();
  await pg.waitForTimeout(200);
  const menu = row.locator("watchfor-ignore").first().locator(".menu");
  const labels = (await menu.locator("[role=menuitem] .mt").allTextContents()).map((x) => x.trim());
  check("…the same three choices as a failing integration's", labels.join("|") === "Until it's back|For 24 hours|For good", labels.join("|"));
  // Another watch checks the leak sensor too: ignoring it is for both, and the menu says so.
  check("…a sensor two watches check: 'Ignore this sensor in all watches (2)'", (await text(menu.locator(".mcap"))) === "Ignore this sensor in all watches (2)" && /^Ignore this sensor in all watches \(2\): Bathroom leak sensor$/.test((await menu.getAttribute("aria-label")) ?? ""), await menu.getAttribute("aria-label"));
  await menu.getByRole("menuitem", { name: /Until it's back/ }).click();
  await pg.waitForTimeout(300);
  check("Until it's back: its unavailable sensors aren't counted until they report", JSON.stringify((await sentSet()).at(-1)) === JSON.stringify({ snooze_sensor: ["binary_sensor.bathroom_leak_water_leak"] }), JSON.stringify((await sentSet()).at(-1)));
  const ghost = row.locator("li.ghost");
  check("…the line says so, with Undo", (await ghost.count()) === 1 && (await text(ghost.locator(".ghost-t"))) === "Bathroom leak sensor ignored until it's back" && (await ghost.getByRole("button", { name: "Undo" }).count()) === 1, await text(ghost));
  await pg.waitForTimeout(700);
  check("…and once Home Assistant has it: two left", (await text(cantRow(pg).locator(".att-name"))).startsWith("Door or window left open") && (await heroTone(pg, "warning")), await text(cantRow(pg).locator(".att-name")));
  check("…its Undo shows once, in this line (no row of its own for Water leak)", (await card(pg, 1).locator(".att-panel li.ghost").count()) === 1 && (await card(pg, 1).locator(".att-panel ul.na > li", { hasText: "No sensors left to check" }).count()) === 0, String(await card(pg, 1).locator(".att-panel li.ghost").count()));
  await ghost.getByRole("button", { name: "Undo" }).click();
  await pg.waitForTimeout(900);
  check("Undo counts it again", JSON.stringify((await sentSet()).at(-1)) === JSON.stringify({ unsnooze_sensor: ["binary_sensor.bathroom_leak_water_leak"] }) && (await text(cantRow(pg).locator(".att-name"))).startsWith("Water leak"), JSON.stringify((await sentSet()).at(-1)));
  await row.getByRole("button", { name: "Ignore: Front door, Back door" }).click();
  await pg.waitForTimeout(200);
  await row.locator("watchfor-ignore").nth(1).getByRole("menuitem", { name: /For 24 hours/ }).click();
  await pg.waitForTimeout(300);
  check("For 24 hours: both its sensors, for a day", JSON.stringify((await sentSet()).at(-1)) === JSON.stringify({ snooze_sensor: ["binary_sensor.front_door_contact", "binary_sensor.back_door_contact"], snooze_hours: 24 }), JSON.stringify((await sentSet()).at(-1)));
  await pg.waitForTimeout(900);
  await row.getByRole("button", { name: "Ignore: Garage freezer temperature" }).click();
  await pg.waitForTimeout(200);
  check("…a sensor only its own watch checks: the sensor in its watch", (await text(row.locator("watchfor-ignore").last().locator(".menu .mcap"))) === "Garage freezer temperature in Freezer too warm", await text(row.locator("watchfor-ignore").last().locator(".menu .mcap")));
  await row.locator("watchfor-ignore").last().getByRole("menuitem", { name: /For good/ }).click();
  await pg.waitForTimeout(300);
  check("For good: not counted any more (Ignored & paused brings it back)", JSON.stringify((await sentSet()).at(-1)) === JSON.stringify({ ignore_sensor: ["sensor.garage_freezer_temperature"] }), JSON.stringify((await sentSet()).at(-1)));
  await pg.close();
}
{
  // Ignored & paused: each sensor with its way back.
  const pg = await open("variant=cantcheck");
  const hh = card(pg, 2);
  await hh.locator(".pfoot").getByRole("button", { name: "Review" }).click();
  await pg.waitForTimeout(300);
  const dlg = hh.locator("dialog.sil-dlg");
  const attic = dlg.locator("li", { hasText: "Attic smoke sensor" });
  const fridge = dlg.locator("li", { hasText: "Old fridge temperature" });
  check("Ignored & paused: a sensor ignored until it's back says so → Stop ignoring", /until it's back/.test((await attic.textContent()) ?? "") && (await attic.getByRole("button", { name: "Stop ignoring" }).count()) === 1, await attic.textContent());
  check("…one ignored for good → Count it again", (await fridge.getByRole("button", { name: "Count it again" }).count()) === 1);
  const sentSet = () => pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
  await fridge.getByRole("button", { name: "Count it again" }).click();
  await pg.waitForTimeout(300);
  check("…Count it again sends it", JSON.stringify((await sentSet()).at(-1)) === JSON.stringify({ unignore_sensor: "sensor.old_fridge_temperature" }), JSON.stringify((await sentSet()).at(-1)));
  await pg.close();
}
{
  const pg = await open("variant=cantcheck-one");
  check("one watch: Ignore beside Choose sensors", (await cantRow(pg).locator(".att-actions").getByRole("button", { name: "Ignore: Garage freezer temperature" }).count()) === 1);
  await pg.close();
}

// ---------------------------------------------------------------- one rule for tone and order, everywhere
for (const [variant, tone, first] of [
  ["cantcheck", "warning", "Water leak"],
  ["cantcheck-one", "warning", "Freezer too warm"],
]) {
  const pg = await open(`variant=${variant}`);
  const pulse = (await card(pg, 0).locator(".pulse").getAttribute("class")) ?? "";
  const lineTone = ((await cantRow(pg).getAttribute("class")) ?? "").match(/tone-(\w+)/)?.[1];
  const kpiTone = ((await healthKpi(pg).getAttribute("class")) ?? "").match(/tone-(\w+)/)?.[1];
  const head = await text(card(pg, 0).locator(".headline"));
  const lineFirst = (await text(cantRow(pg).locator(".att-name"))).split(/[,+]| can't/)[0].trim();
  const tileFirst = (await text(card(pg, 2).locator("button.wtile .wn").first())).trim();
  check(
    `${variant}: the hero, Home health and Needs attention agree on tone (${tone}) and order (${first} first)`,
    // 0.7.5 (owner): the hero says "Needs attention" with the block's badge, in its tone (no names); the order is
    // Needs attention's and the tiles'.
    pulse.includes("s-warning") && lineTone === tone && kpiTone === tone && (await heroTone(pg, tone)) && !/Water|Door|Freezer/.test(head) && lineFirst === first && tileFirst === first,
    JSON.stringify({ pulse, lineTone, kpiTone, head, lineFirst, tileFirst }),
  );
  await pg.close();
}

// ---------------------------------------------------------------- nothing cut: every tile's line, whole
for (const [variant, lang] of ["en", "lt", "de"].flatMap((l) => [["cantcheck", l], ["cantcheck-old", l]])) {
  for (const width of [1440, 1280, 768, 390]) {
    const pg = await open(`variant=${variant}&lang=${lang}`, { width, height: 1000 });
    const cut = await pg.evaluate(() => {
      const out = [];
      for (const card of document.querySelectorAll("watchfor-panel-card")) {
        for (const el of card.shadowRoot?.querySelectorAll(".wtile .ws, .kpi .k-sub, .cant-row .att-name, .cant-row .att-sum, .cant-list .ds") ?? []) {
          if (!el.getBoundingClientRect().width) continue;
          if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) out.push(el.textContent?.trim());
        }
      }
      return out;
    });
    if (variant === "cantcheck-old" && lang === "en" && width === 1280) {
      const ws = await card(pg, 2).locator("button.wtile .ws").first().textContent();
      check("(since yesterday: the tile's time comes with its date)", /·\s(since\s)?\S+\s\d{1,2},\s\d{1,2}:\d{2}$|·\ssince\s.+,\s\d{1,2}:\d{2}$/.test((ws ?? "").replace(/\s+/g, " ").trim()), ws ?? "");
    }
    check(`${variant}/${lang}/${width}: no tile line is cut`, cut.length === 0, cut.join(" | "));
    await pg.close();
  }
}

// ---------------------------------------------------------------- not while Home Assistant starts, not for a blip
{
  const pg = await open("variant=cantcheck-start");
  // QA 0.7.1 (a fresh install on stage): never "All good" while Home health isn't; the hero says what the tile says, calm.
  const head = await text(card(pg, 0).locator(".headline"));
  // 0.7.3 (variant A1): not judged yet: a status word, never All good, never Degraded; no names.
  check("Home Assistant just started: no 'can't check' yet, never 'All good' — 'Checking'", head.endsWith("Checking") && (await card(pg, 0).locator(".subline").count()) === 0, head);
  check("…a calm grey dot (nothing wrong yet, nothing known fine either)", ((await card(pg, 0).locator(".hero .pulse").getAttribute("class")) ?? "").includes("s-none"));
  check("…no grouped line", (await cantRow(pg).count()) === 0);
  check("…Home health counts them, no names (0.7.3)", (await text(healthKpi(pg).locator(".k-sub"))) === "2 sensors unavailable", await text(healthKpi(pg).locator(".k-sub")));
  await pg.close();
}
{
  const pg = await open("variant=cantcheck-blip");
  const head = await text(card(pg, 0).locator(".headline"));
  check("a sensor unavailable for 2 minutes: no nudge yet, and no 'All good' either — 'Checking'", head.endsWith("Checking") && (await cantRow(pg).count()) === 0, head);
  await pg.close();
}

// ---------------------------------------------------------------- one watch, not a Safety one: amber (0.7.2 QA final)
{
  const pg = await open("variant=cantcheck-one");
  // 0.7.5 (owner): "Needs attention" with the block's badge; "Freezer too warm can't check" with why and since when in Needs attention.
  check("one watch: 'Needs attention' with the block's amber badge, the watch in Needs attention", (await heroTone(pg, "warning")) && (await text(cantRow(pg).locator(".att-name"))).startsWith("Freezer too warm"), await text(card(pg, 0).locator(".headline")));
  check("…an amber dot (any watch that can't check)", (await card(pg, 0).locator(".pulse.s-warning").count()) === 1);
  check("Home health: 8 of 9 OK · 1 can't check, amber", (await text(healthKpi(pg).locator(".k-value"))) === "8 of 9 OK" && (await text(healthKpi(pg).locator(".k-sub"))) === "1 can't check" && ((await healthKpi(pg).getAttribute("class")) ?? "").includes("tone-warning"));
  const row = cantRow(pg);
  check("the line is amber, Choose sensors beside it", ((await row.getAttribute("class")) ?? "").includes("tone-warning") && (await row.getByRole("button", { name: "Choose sensors: Freezer too warm" }).count()) === 1);
  check("…the header is amber too", ((await card(pg, 1).locator(".att-panel .ph").getAttribute("class")) ?? "").includes("tone-warning"));
  await row.locator("button.att-hit").click();
  await pg.waitForTimeout(600);
  check("the line opens the watch's dialog", ((await card(pg, 1).locator("watchfor-detail h2").first().textContent()) ?? "").trim() === "Freezer too warm");
  await pg.close();
}

// ---------------------------------------------------------------- beside a real problem
{
  const pg = await open("variant=cantcheck-problem");
  const head = await text(card(pg, 0).locator(".headline"));
  // QA 0.7.1 (real shapes): Device health is always a warning; the problem is a critical watch of your own.
  // 0.7.3 (variant A1): the problem counted, never named; nothing under it (the tile counts the 3 that can't check).
  check("a problem leads the headline: 'Needs attention' with the block's red badge", (await heroTone(pg, "error")) && !/Water|Door|Freezer/.test(head) && (await card(pg, 0).locator(".subline").count()) === 0, head);
  check("…'3 can't check' on the Home health tile", (await text(healthKpi(pg).locator(".k-sub"))).includes("3 can't check"), await text(healthKpi(pg).locator(".k-sub")));
  const rows = await card(pg, 1).locator(".att-panel ul.na > li").evaluateAll((els) => els.map((e) => (e.classList.contains("cant-row") ? "cant" : "row")));
  check("Needs attention: the problem first, then the Safety nudge", rows[0] === "row" && rows.includes("cant"), rows.join(","));
  check("…the header stays red (a problem)", ((await card(pg, 1).locator(".att-panel .ph").getAttribute("class")) ?? "").includes("tone-error"));
  await pg.close();
}

// ---------------------------------------------------------------- not an administrator; other languages; a search
{
  const pg = await open("variant=cantcheck&admin=0");
  check("not an administrator: no Choose sensors", (await cantRow(pg).getByRole("button", { name: /^Choose sensors/ }).count()) === 0);
  await pg.close();
}
{
  const pg = await open("variant=cantcheck&lang=lt");
  // Batch 3: a suggestion's name is shown in Home Assistant's language ("Vandens nuotėkis").
  check("Lithuanian: 'Reikia dėmesio' with the block's badge; 'Vandens nuotėkis +2' in Needs attention", (await heroTone(pg, "warning")) && (await text(cantRow(pg).locator(".att-name"))).startsWith("Vandens nuotėkis"), await text(card(pg, 0).locator(".headline")));
  await pg.close();
}
{
  const pg = await open("variant=cantcheck&lang=de");
  check("German: 'Zu beachten' with the block's badge; 'Wasserleck +2' in Needs attention", (await heroTone(pg, "warning")) && (await text(cantRow(pg).locator(".att-name"))).startsWith("Wasserleck"), await text(card(pg, 0).locator(".headline")));
  check("…Hausstatus: 6 von 9 OK · 3 können nicht prüfen", (await text(healthKpi(pg).locator(".k-sub"))) === "3 können nicht prüfen", await text(healthKpi(pg).locator(".k-sub")));
  await pg.close();
}
{
  const pg = await open("variant=cantcheck");
  await card(pg, 0).locator("input[type=search]").fill("freezer");
  await pg.waitForTimeout(300);
  check("a search keeps only the matching watch in the line", (await text(cantRow(pg).locator(".att-name"))) === "Freezer too warm can't check");
  await card(pg, 0).locator("input[type=search]").fill("");
  await card(pg, 0).locator(".kpi", { hasText: "Monitors" }).click();
  await pg.waitForTimeout(200);
  check("a Monitors filter hides it", (await cantRow(pg).count()) === 0);
  await pg.close();
}

// ---------------------------------------------------------------- nothing cut, any language, any width
for (const lang of (process.env.LANGS || "en,lt,de,nl,fr,pl,es,pt,pt-BR").split(",")) {
  for (const width of [390, 768, 1440]) {
    const pg = await open(`variant=cantcheck&lang=${lang}`, { width, height: 1000 });
    const cut = await cantRow(pg).evaluate((row) => {
      const r = row.getBoundingClientRect();
      return [...row.querySelectorAll("*")].filter((el) => {
        const e = el.getBoundingClientRect();
        return e.width && (e.right > r.right + 1 || e.left < r.left - 1);
      }).length;
    });
    check(`${lang}/${width}: the line fits`, cut === 0, String(cut));
    await pg.close();
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
