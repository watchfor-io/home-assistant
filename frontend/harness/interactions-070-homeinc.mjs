// 0.7 in a real browser (mock hass), home mode: a watch's incidents are the home monitor's (one rule per check, named
// after it). The watch shows its incident and whether someone acknowledged it, with Acknowledge, as with a monitor of
// its own; a rule no watch has changes no watch. The home's own monitor is Home health, never a monitor tile: not
// counted, not found by search, its incidents read "<home> · <watch>". 0.7.5: the incident is the watch's row in Needs
// attention (one block with the incidents), its source the watch alone (no home name).
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};
const open = async (q) => {
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 needs attention (0.7.5: incidents in it), 2 Home health, 3 monitors
const text = async (loc) => ((await loc.textContent()) ?? "").replace(/\s+/g, " ").trim();
const kpi = (pg, name) => card(pg, 0).locator(".kpi", { hasText: name });
// 0.7.5: Device health's offline devices are the incident's row (its source "Device health · open for …").
const devRow = (pg) => card(pg, 1).locator(".att-panel li.na-row", { hasText: "devices offline" }).first();
const src = async (row) => text(row.locator(".na-src"));

// ---------------------------------------------------------------- acknowledged
{
  const pg = await open("variant=homeinc");
  const row = devRow(pg);
  check("Device health's row is its incident on the home's monitor: 'Incident · Warning', ✓ Acknowledged", ((await row.getAttribute("class")) ?? "").includes("acked") && /Incident · Warning/i.test(await text(row.locator(".pill"))) && (await row.locator(".na-acts .done", { hasText: "Acknowledged" }).count()) === 1, (await text(row)).slice(0, 120));
  check("…no Acknowledge on it (someone is on it)", (await row.getByRole("button", { name: /^Acknowledge/ }).count()) === 0);
  // 0.7.3 (owner, variant A1): the hero a status only; the incident's state is on its row (above).
  check("…the hero a status, no names", !/Device health/.test(await text(card(pg, 0).locator(".headline"))) && (await card(pg, 0).locator(".subline").count()) === 0, await text(card(pg, 0).locator(".headline")));
  const pulse = (await card(pg, 0).locator(".pulse").getAttribute("class")) ?? "";
  check("…the pulse is calm (no ping): nothing nobody's on", !pulse.includes("ping"), pulse);
  // 0.7.3 (variant A1): the tile counts, never names.
  check("Open incidents: '1 open · all acknowledged'", /1 open/.test(await text(kpi(pg, "Open incidents"))) && /all acknowledged/.test(await text(kpi(pg, "Open incidents"))) && !/Device health/.test(await text(kpi(pg, "Open incidents"))), await text(kpi(pg, "Open incidents")));
  check("the incident reads 'Device health · open for …' (its watch, no home name), never 'Monitors › …'", /^Device health · open for /.test(await src(row)) && !/Linden Cottage|Monitors ›/.test(await text(row)), await src(row));
  await pg.close();
}

// ---------------------------------------------------------------- nobody acknowledged: Acknowledge, then it is
{
  const pg = await open("variant=homeinc-open");
  const row = devRow(pg);
  // 0.7.5 (owner): never the words "Not acknowledged": the filled pill and the Acknowledge button say it.
  check("not acknowledged: a filled 'Incident · Warning' pill, no 'Not acknowledged'", (await row.locator(".pill.fill").count()) === 1 && !/Not acknowledged/i.test(await card(pg, 1).evaluate((e) => e.shadowRoot?.textContent ?? "")));
  check("…the pulse pings", ((await card(pg, 0).locator(".pulse").getAttribute("class")) ?? "").includes("ping"));
  const ack = row.getByRole("button", { name: /^Acknowledge/ });
  check("…Acknowledge on its row", (await ack.count()) === 1);
  await ack.click();
  await pg.waitForTimeout(1000);
  const sent = await pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.services.filter((s) => s.service === "acknowledge_incident").map((s) => s.data.incident_id));
  check("Acknowledge acts on the home's incident", JSON.stringify(sent) === "[5101]", JSON.stringify(sent));
  check("…then '✓ Acknowledged', and the pulse calms down", (await devRow(pg).locator(".na-acts .done", { hasText: "Acknowledged" }).count()) === 1 && !((await card(pg, 0).locator(".pulse").getAttribute("class")) ?? "").includes("ping"));
  await pg.close();
}

// ---------------------------------------------------------------- in Lithuanian: shown in Lithuanian, matched by WatchFor's name
{
  const pg = await open("variant=homeinc-open&lang=lt");
  const row = card(pg, 1).locator(".att-panel li.na-row.inc", { hasText: "Prietaisų būklė" }).first();
  const ack = row.getByRole("button", { name: /^Perimti/ });
  check("lt: 'Prietaisų būklė' (its check: 'Devices offline') is its incident's row, with Acknowledge on it", (await row.count()) === 1 && (await row.locator(".pill.fill").count()) === 1 && (await ack.count()) === 1, (await text(row)).slice(0, 120));
  await ack.click();
  await pg.waitForTimeout(1000);
  const sent = await pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.services.filter((s) => s.service === "acknowledge_incident").map((s) => s.data.incident_id));
  check("lt: …and acknowledging it acts on that incident", JSON.stringify(sent) === "[5101]", JSON.stringify(sent));
  check("lt: …the incident names the watch as shown ('Prietaisų būklė · …', no home name)", /^Prietaisų būklė · /.test(await src(row)) && !/Linden Cottage/.test(await src(row)), await src(row));
  await pg.close();
}

// ---------------------------------------------------------------- a rule no watch has: no watch changes
{
  const pg = await open("variant=homeinc-nomatch");
  const row = devRow(pg);
  check("no match: Device health shows no incident (a problem's row, an outlined 'Warning')", ((await row.getAttribute("class")) ?? "").includes("prob") && !/Incident/i.test(await text(row.locator(".pill"))), (await text(row)).slice(0, 120));
  const inc = card(pg, 1).locator("li.na-row.inc").first();
  check("…the incident still shows, as its check, with Acknowledge", (await text(inc.locator(".na-title"))) === "Garage door left open" && (await inc.getByRole("button", { name: /^Acknowledge/ }).count()) === 1 && !/Monitors ›/.test(await text(inc)), `${await text(inc.locator(".na-title"))} | ${await src(inc)}`);
  check("…and still counts (the pulse pings: nobody's on it)", ((await card(pg, 0).locator(".pulse").getAttribute("class")) ?? "").includes("ping"));
  await pg.close();
}

// ---------------------------------------------------------------- the home's own monitor is never a monitor tile
{
  const ref = await open("variant=");
  const refUp = await text(kpi(ref, "Monitors"));
  const refTiles = await card(ref, 3).locator("button.mtile").count();
  await card(ref, 0).locator("input[type=search]").fill("Shop");
  await ref.waitForTimeout(400);
  check("(control: a search for a monitor's name does show its tile)", (await ref.locator("watchfor-panel-card").locator("button.mtile", { hasText: "Shop" }).count()) > 0);
  await ref.close();
  for (const v of ["homeinc", "homeinc-open"]) {
    const pg = await open(`variant=${v}`);
    check(`${v}: no 'Linden Cottage' tile in Monitors`, (await card(pg, 3).locator("button.mtile", { hasText: "Linden Cottage" }).count()) === 0);
    check(`${v}: the Monitors count leaves it out (as before the home)`, (await text(kpi(pg, "Monitors"))) === refUp && (await card(pg, 3).locator("button.mtile").count()) === refTiles, `${await text(kpi(pg, "Monitors"))} vs ${refUp}`);
    await card(pg, 0).locator("input[type=search]").fill("Linden");
    await pg.waitForTimeout(400);
    check(`${v}: search doesn't find it as a monitor`, (await pg.locator("watchfor-panel-card").locator("button.mtile").count()) === 0);
    await pg.close();
  }
}

// ---------------------------------------------------------------- other homes: one quiet line, nothing else
{
  const pg = await open("variant=homeinc-others");
  const note = card(pg, 0).locator(".other-homes");
  check("other homes with a problem: one quiet line", (await note.count()) === 1 && (await text(note)) === "2 other homes in this organization have problems Open WatchFor", await text(note));
  const link = note.getByRole("link", { name: "Open WatchFor" });
  check("…linking to the Homes page in WatchFor, in a new tab", (await link.getAttribute("href")) === "https://watchfor.io/dashboard/organization/homes" && (await link.getAttribute("target")) === "_blank" && /noopener/.test((await link.getAttribute("rel")) ?? ""));
  check("…this home's own incident still names its watch", /^Device health · /.test(await src(card(pg, 1).locator("li.na-row.inc").first())), await src(card(pg, 1).locator("li.na-row.inc").first()));
  check("…and only this home's incident counts", /^Open incidents 1 open all acknowledged$/.test(await text(kpi(pg, "Open incidents"))), await text(kpi(pg, "Open incidents")));
  await pg.close();
  for (const [lang, want] of [
    ["lt", "2 kiti šios organizacijos namai turi problemų"],
    ["de", "2 andere Zuhause in dieser Organisation haben Probleme"],
  ]) {
    const p2 = await open(`variant=homeinc-others&lang=${lang}`);
    check(`${lang}: '${want}'`, (await text(card(p2, 0).locator(".other-homes .oh-t"))).startsWith(`${want} `), await text(card(p2, 0).locator(".other-homes")));
    await p2.close();
  }
  // At 390 the icon stays beside the text's first line.
  const narrow = await browser.newPage({ viewport: { width: 390, height: 1000 } });
  await narrow.goto(`${base}?view=v2&push=0&scenario=owner&variant=homeinc-others&lang=de`);
  await narrow.waitForFunction(() => window.__wf?.ready === true);
  await narrow.waitForTimeout(700);
  const box = (sel) => card(narrow, 0).locator(sel).first().boundingBox();
  const [ic, tx] = [await box(".other-homes .icon"), await box(".other-homes .oh-t")];
  check("390: the icon sits beside the text, not alone above it", !!ic && !!tx && Math.abs(ic.y - tx.y) < 6 && ic.x < tx.x, JSON.stringify({ ic, tx }));
  await narrow.close();
  const none = await open("variant=homeinc");
  check("no other home with a problem: no line", (await card(none, 0).locator(".other-homes").count()) === 0);
  await none.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
