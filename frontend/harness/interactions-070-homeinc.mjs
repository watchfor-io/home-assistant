// 0.7 in a real browser (mock hass), home mode: a watch's incidents are the home monitor's (one rule per check, named
// after it). The watch shows its incident and whether someone acknowledged it, with Acknowledge, as with a monitor of
// its own; a rule no watch has changes no watch. The home's own monitor is Home health, never a monitor tile: not
// counted, not found by search, its incidents read "<home> · <watch>".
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
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 incidents, 2 attention+health, 3 monitors
const text = async (loc) => ((await loc.textContent()) ?? "").replace(/\s+/g, " ").trim();
const kpi = (pg, name) => card(pg, 0).locator(".kpi", { hasText: name });
const devRow = (pg) => card(pg, 2).locator(".att-panel li.att-row", { hasText: "Device health" }).first();

// ---------------------------------------------------------------- acknowledged
{
  const pg = await open("variant=homeinc");
  const row = devRow(pg);
  check("Device health shows its incident on the home's monitor: 'Incident open · Acknowledged'", /Incident open\s·\sAcknowledged/.test(await text(row)), (await text(row)).slice(0, 120));
  check("…no Acknowledge on it (someone is on it)", (await row.getByRole("button", { name: /^Acknowledge/ }).count()) === 0);
  // 0.7.3 (owner, variant A1): the hero a status only; the incident's state is on its row (above).
  check("…the hero a status, no names", !/Device health/.test(await text(card(pg, 0).locator(".headline"))) && (await card(pg, 0).locator(".subline").count()) === 0, await text(card(pg, 0).locator(".headline")));
  const pulse = (await card(pg, 0).locator(".pulse").getAttribute("class")) ?? "";
  check("…the pulse is calm (no ping): nothing nobody's on", !pulse.includes("ping"), pulse);
  // 0.7.3 (variant A1): the tile counts, never names.
  check("Open incidents: '1 open · all acknowledged'", /1 open/.test(await text(kpi(pg, "Open incidents"))) && /all acknowledged/.test(await text(kpi(pg, "Open incidents"))) && !/Device health/.test(await text(kpi(pg, "Open incidents"))), await text(kpi(pg, "Open incidents")));
  const inc = card(pg, 1).locator(".inc-row").first();
  check("the incident reads 'Linden Cottage · Device health' (the home, then the watch), never 'Monitors › …'", (await text(inc.locator(".inc-src"))) === "Linden Cottage · Device health" && !/Monitors ›/.test(await text(inc)), await text(inc.locator(".inc-src")));
  await pg.close();
}

// ---------------------------------------------------------------- nobody acknowledged: Acknowledge, then it is
{
  const pg = await open("variant=homeinc-open");
  const row = devRow(pg);
  check("not acknowledged: 'Incident open · Not acknowledged'", /Incident open\s·\sNot acknowledged/.test(await text(row)));
  check("…the pulse pings", ((await card(pg, 0).locator(".pulse").getAttribute("class")) ?? "").includes("ping"));
  // 0.7.3 (owner): Acknowledge lives only in Open incidents; the row has its chip.
  check("…no Acknowledge on the row (it is in Open incidents)", (await row.getByRole("button", { name: /^Acknowledge/ }).count()) === 0);
  const ack = card(pg, 1).locator(".inc-row").first().getByRole("button", { name: /^Acknowledge/ });
  check("…Acknowledge in Open incidents", (await ack.count()) === 1);
  await ack.click();
  await pg.waitForTimeout(1000);
  const sent = await pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.services.filter((s) => s.service === "acknowledge_incident").map((s) => s.data.incident_id));
  check("Acknowledge acts on the home's incident", JSON.stringify(sent) === "[5101]", JSON.stringify(sent));
  check("…then 'Acknowledged', and the pulse calms down", /Incident open\s·\sAcknowledged/.test(await text(devRow(pg))) && !((await card(pg, 0).locator(".pulse").getAttribute("class")) ?? "").includes("ping"));
  await pg.close();
}

// ---------------------------------------------------------------- in Lithuanian: shown in Lithuanian, matched by WatchFor's name
{
  const pg = await open("variant=homeinc-open&lang=lt");
  const row = card(pg, 2).locator(".att-panel li.att-row", { hasText: "Prietaisų būklė" }).first();
  const ack = card(pg, 1).locator(".inc-row").first().getByRole("button", { name: /^Perimti/ });
  check("lt: 'Prietaisų būklė' (its check: 'Devices offline') keeps its incident chip; Acknowledge in Open incidents", (await row.count()) === 1 && (await row.locator("button.chip.go-inc").count()) === 1 && (await ack.count()) === 1, (await text(row)).slice(0, 120));
  await ack.click();
  await pg.waitForTimeout(1000);
  const sent = await pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.services.filter((s) => s.service === "acknowledge_incident").map((s) => s.data.incident_id));
  check("lt: …and acknowledging it acts on that incident", JSON.stringify(sent) === "[5101]", JSON.stringify(sent));
  check("lt: …the incident names the watch as shown ('Linden Cottage · Prietaisų būklė')", (await text(card(pg, 1).locator(".inc-row").first().locator(".inc-src"))) === "Linden Cottage · Prietaisų būklė", await text(card(pg, 1).locator(".inc-row").first().locator(".inc-src")));
  await pg.close();
}

// ---------------------------------------------------------------- a rule no watch has: no watch changes
{
  const pg = await open("variant=homeinc-nomatch");
  const row = devRow(pg);
  check("no match: Device health shows no incident", !/Incident open/.test(await text(row)), (await text(row)).slice(0, 120));
  const inc = card(pg, 1).locator(".inc-row").first();
  check("…the incident still shows, as '<home> · <its check>'", (await text(inc.locator(".inc-src"))) === "Linden Cottage · Garage door left open", await text(inc.locator(".inc-src")));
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
  check("…this home's own incident still names its watch", (await text(card(pg, 1).locator(".inc-row").first().locator(".inc-src"))) === "Linden Cottage · Device health");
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
