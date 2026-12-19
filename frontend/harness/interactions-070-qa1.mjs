// 0.7 QA batch 1 (stage containers), in a real browser (mock hass). Never "All good" unless WatchFor watches the home
// and every watch can check; a home waiting for a slot says so with where to act. A Safety watch that can't check
// leads before warnings, and Home health keeps "· N can't check". Ignore names the sensor; a 24-hour mute is listed
// on its own. The hero names each item with its reason and its incident's state.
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
const open = async (q, viewport = { width: 1440, height: 1000 }) => {
  const pg = await browser.newPage({ viewport });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 incidents, 2 attention+health
const text = async (loc) => ((await loc.first().textContent()) ?? "").replace(/\s+/g, " ").trim();
const head = async (pg) => (await text(card(pg, 0).locator(".headline"))).replace(/^[^:]+: /, "");
const sub = (pg) => text(card(pg, 0).locator(".subline"));
const kpi = (pg, name) => card(pg, 0).locator(".kpi", { hasText: name });
const pulse = async (pg) => (await card(pg, 0).locator(".pulse").getAttribute("class")) ?? "";
const attPanel = (pg) => pg.locator("watchfor-panel-card").locator(".att-panel");

// ---------------------------------------------------------------- P1: waiting for a home slot
{
  const pg = await open("variant=allok&slot=1");
  check("waiting for a slot: never 'All good' — 'Waiting for a home slot'", (await head(pg)) === "Waiting for a home slot", await head(pg));
  check("…why: 'WatchFor isn't watching this home yet'", (await sub(pg)) === "WatchFor isn't watching this home yet", await sub(pg));
  check("…amber, calm (no ping)", (await pulse(pg)).includes("s-warning") && !(await pulse(pg)).includes("ping"), await pulse(pg));
  const ha = kpi(pg, "Home Assistant");
  check("Home Assistant: 'Not watched from outside · waiting for a slot' (never 'Online · checked from outside')", (await text(ha.locator(".k-value"))) === "Not watched from outside" && (await text(ha.locator(".k-sub"))) === "waiting for a slot" && !/checked from outside/.test(await text(ha)), await text(ha));
  const row = attPanel(pg).locator("li.slot-row");
  check("Needs attention: one line with what to do (never 'All clear')", (await row.count()) === 1 && /Free a slot in WatchFor or change your plan/.test(await text(row)) && (await attPanel(pg).locator(".empty").count()) === 0, await text(attPanel(pg)));
  const free = row.getByRole("link", { name: "Free a slot" });
  const plans = row.getByRole("link", { name: "Plans" });
  check("…links built by the integration: the Homes page and the plans", (await free.getAttribute("href")) === "https://watchfor.io/dashboard/organization/homes" && (await plans.getAttribute("href")) === "https://watchfor.io/pricing" && (await free.getAttribute("target")) === "_blank");
  await pg.close();
  const lt = await open("variant=allok&slot=1&lang=lt");
  check("lt: 'Laukiama vietos namams'", (await head(lt)) === "Laukiama vietos namams", await head(lt));
  await lt.close();
}

// ---------------------------------------------------------------- P2: no home (404 / 403): not watched from outside
for (const [q, why] of [
  ["variant=allok&homesoff=1", "WatchFor isn't watching this home"],
  ["variant=allok&homeblocked=1", "This WatchFor connection can't add this home. Reconnect it in Settings › Repairs."],
]) {
  const pg = await open(q);
  check(`${q}: 'Not watched from outside', never 'All good'`, (await head(pg)) === "Not watched from outside" && (await sub(pg)) === why && (await pulse(pg)).includes("s-warning"), `${await head(pg)} | ${await sub(pg)}`);
  check(`${q}: the Home Assistant tile says so too`, (await text(kpi(pg, "Home Assistant").locator(".k-value"))) === "Not watched from outside");
  await pg.close();
}
{
  const pg = await open("variant=allok");
  check("(control: a watched home that's fine is 'All good')", (await head(pg)) === "All good", await head(pg));
  await pg.close();
}

// ---------------------------------------------------------------- P2: can't check, one order everywhere
{
  const pg = await open("variant=cantcheck-warn");
  check("a Safety watch that can't check leads before a warning: 'Water leak +2 can't check'", (await head(pg)) === "Water leak +2 can't check", await head(pg));
  check("…the warning follows, with its reason", /Also needs attention: Device health — 23 devices offline/.test(await sub(pg)), await sub(pg));
  const rows = (await attPanel(pg).locator("li.att-row .att-name").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  check("Needs attention in the same order (the can't-check line first)", /can't check$/.test(rows[0] ?? "") && rows[1] === "Device health", rows.join(" | "));
  const hh = kpi(pg, "Home health");
  check("Home health keeps '· 3 can't check' beside the warning", /· 3 can't check$/.test(await text(hh.locator(".k-sub"))), await text(hh.locator(".k-sub")));
  await pg.close();
}
{
  const pg = await open("variant=cantcheck-problem");
  check("a critical problem still leads; '3 can't check' under it", /^1 problem: Device health/.test(await head(pg)) && /3 can't check/.test(await sub(pg)), `${await head(pg)} | ${await sub(pg)}`);
  check("…and Home health keeps it: '· 3 can't check'", /· 3 can't check$/.test(await text(kpi(pg, "Home health").locator(".k-sub"))), await text(kpi(pg, "Home health").locator(".k-sub")));
  await pg.close();
}

// ---------------------------------------------------------------- P2: Ignore names the sensor; a 24-hour mute on its own
{
  const pg = await open("variant=cantcheck");
  const row = card(pg, 2).locator("li.cant-row");
  const freezer = row.getByRole("button", { name: "Ignore: Garage freezer temperature" });
  check("Ignore names the sensor ('Ignore: Garage freezer temperature')", (await freezer.count()) === 1);
  await freezer.click();
  await pg.waitForTimeout(250);
  const menu = row.locator("watchfor-ignore").last().locator(".menu");
  check("…with its watch as context: 'Garage freezer temperature in Freezer too warm'", (await text(menu.locator(".mcap"))) === "Garage freezer temperature in Freezer too warm", await text(menu.locator(".mcap")));
  await menu.getByRole("menuitem", { name: /For good/ }).click();
  await pg.waitForTimeout(300);
  const ghost = row.locator("li.ghost");
  check("after For good: 'Garage freezer temperature ignored — Freezer too warm has no sensors left to check' (never 'not counted any more')", (await text(ghost.locator(".ghost-t"))) === "Garage freezer temperature ignored — Freezer too warm has no sensors left to check", await text(ghost));
  await pg.waitForTimeout(800);
  const tile = card(pg, 2).locator("button.wtile", { hasText: "Freezer too warm" });
  check("…its tile: 'No sensors left to check' (never 'Nothing to check')", /No sensors left to check/.test(await text(tile)) && !/Nothing to check/.test(await text(tile)), await text(tile));
  await pg.close();
}
{
  const pg = await open("variant=cantcheck");
  const hh = card(pg, 2);
  await hh.locator(".pfoot").getByRole("button", { name: "Review" }).click();
  await pg.waitForTimeout(300);
  const dlg = hh.locator("dialog.sil-dlg");
  const groups = await dlg.locator(".sil-group").evaluateAll((els) => els.map((g) => ({ title: g.querySelector(".xh")?.textContent?.trim(), names: [...g.querySelectorAll("li")].map((li) => li.textContent.replace(/\s+/g, " ").trim()) })));
  // QA: one verb everywhere (the menu's): "Ignored until back online", "Ignored for 24 h", "Ignored for good".
  const until = groups.find((g) => g.title === "Ignored until back online");
  const day = groups.find((g) => g.title === "Ignored for 24 h");
  check("Ignored & paused: the 24-hour one under 'Ignored for 24 h', until its time", !!day && day.names.some((n) => /^Cellar leak sensor/.test(n) && /until /.test(n)), JSON.stringify(groups));
  check("…never under 'Ignored until back online' (that one keeps the sensor ignored until it's back)", !!until && until.names.every((n) => !/Cellar leak sensor/.test(n)) && until.names.some((n) => /Attic smoke sensor/.test(n)), JSON.stringify(until));
  await pg.close();
}

// QA: one verb in every language: Ignored & paused, its tooltip and the reminder never say "muted" / "silenced".
{
  const MUTE = /\bmuted\b|silenced|nutild|stummgeschalt|gedempt|sourdine|wycisz|silenciad/i;
  const REVIEW = { en: "Review", lt: "Peržiūrėti", de: "Ansehen", nl: "Bekijken", fr: "Voir", pl: "Przejrzyj", es: "Revisar", pt: "Rever", "pt-BR": "Revisar" };
  for (const [lang, review] of Object.entries(REVIEW)) {
    const pg = await open(`variant=cantcheck&lang=${lang}`);
    const hh = card(pg, 2);
    const words = [await text(hh.locator(".pfoot"))];
    await hh.locator(".pfoot").getByRole("button", { name: review }).first().click();
    await pg.waitForTimeout(300);
    const dlg = hh.locator("dialog.sil-dlg");
    words.push(await text(dlg), (await dlg.locator(".ph-icon").first().getAttribute("title")) ?? "");
    const all = words.join(" | ");
    check(`${lang}: Ignored & paused says "ignore", never "muted"`, !MUTE.test(all) && (await dlg.locator(".sil-group").count()) > 0, all.match(MUTE)?.[0] ?? all.slice(0, 120));
    await pg.close();
  }
}

// 0.7 (contract v3.2): a leak sensor that reported wet, then went silent: the alarm stands, "offline since" as context.
{
  const pg = await open("variant=cantcheck-held");
  const tile = card(pg, 2).locator('button.wtile[data-watch="water"]');
  const tileText = await text(tile);
  check("held alarm: the Water leak tile is the alarm (red): 'Failing · sensor offline since …' — never 'Can't check'", ((await tile.getAttribute("class")) ?? "").includes("tone-error") && /Failing · sensor offline since \d{1,2}:\d{2}/.test(tileText) && !/can't check/i.test(tileText), `${await tile.getAttribute("class")} | ${tileText}`);
  const row = card(pg, 2).locator(".att-row", { hasText: "Water leak" }).first();
  const rowText = await text(row);
  check("…Needs attention lists it as the alarm with its incident", ((await row.getAttribute("class")) ?? "").includes("tone-error") && /wet — offline since/.test(rowText) && /Incident open/.test(rowText), `${await row.getAttribute("class")} | ${rowText}`);
  const h = await head(pg);
  check("…the hero names it as a problem", /problem/i.test(h) && /Water leak/.test(`${h} ${await sub(pg)}`), `${h} | ${await sub(pg)}`);
  const cantRows = await card(pg, 2).locator("li.cant-row").allTextContents();
  check("…and it is not on the can't-check line", cantRows.every((r) => !/Water leak|Bathroom leak/.test(r)), cantRows.join(" | "));
  await tile.click();
  await pg.waitForTimeout(400);
  const dlg = await text(card(pg, 2).locator("watchfor-detail dialog"));
  check("…its dialog: 'Failing · sensor offline', the reason says since when", /Status\s*Failing · sensor offline/.test(dlg) && /wet — offline since/.test(dlg) && !/Can't check/.test(dlg), dlg.slice(0, 200));
  await pg.close();
}

// ---------------------------------------------------------------- the hero: each item with its reason and state
{
  const pg = await open("variant=homeinc");
  // The Shop's certificate is the certificate monitor's: said once (QA).
  check("several: how many in the headline ('2 need attention': one certificate said once)", (await head(pg)) === "2 need attention", await head(pg));
  check("…each with its reason, the incident's state on its own item", (await sub(pg)) === "Device health — 23 devices offline · 3 low batteries (someone's on it) · Shop — certificate expires in 9 days", await sub(pg));
  await pg.close();
  const one = await open("variant=");
  check("one: 'Device health — … (someone's on it)', the others with their reasons (the certificate once)", /^1 problem: Device health — 23 devices offline · 3 low batteries \(someone's on it\)$/.test(await head(one)) && (await sub(one)) === "Also needs attention: Shop — certificate expires in 9 days", `${await head(one)} | ${await sub(one)}`);
  await one.close();
  // A certificate monitor alone: its name without the repeated noun.
  const alone = await open("variant=&certonly=1");
  check("a certificate monitor alone: 'shop.maplestreet.studio — certificate expires in 9 days' (never '… certificate — certificate …')", (await sub(alone)) === "Also needs attention: shop.maplestreet.studio — certificate expires in 9 days", await sub(alone));
  await alone.close();
  const open2 = await open("variant=homeinc-open");
  check("not acknowledged: '(incident open)' on its item", /Device health — 23 devices offline · 3 low batteries \(incident open\)/.test(await sub(open2)), await sub(open2));
  await open2.close();
}

// ---------------------------------------------------------------- QA 2: the database over its limit, marked like the disk
{
  const pg = await open("variant=allok&host=db");
  await card(pg, 0).locator("button.host-tile").first().click();
  await pg.waitForTimeout(500);
  const dlg = pg.locator("watchfor-host-dialog");
  const db = dlg.locator(".db");
  check("host dialog: the database over its limit is amber with 'Over its limit'", (await db.count()) === 1 && (await db.getAttribute("class"))?.includes("over") && /Over its limit/.test(await text(db)), await text(db));
  const hh = await text(card(pg, 0).locator("button.host-tile"));
  check("…and says which limit it crossed", /Database 1\.2 GB — over your 1 GB limit/.test(`${hh} ${await sub(pg)} ${await head(pg)}`), `${await head(pg)} | ${hh}`);
  await pg.close();
}

// ---------------------------------------------------------------- QA 3: the watch's dialog, can't check
{
  const pg = await open("variant=cantcheck");
  await card(pg, 2).locator("button.wtile", { hasText: "Water leak" }).first().click();
  await pg.waitForTimeout(600);
  const dlg = card(pg, 2).locator("watchfor-detail");
  const body = await text(dlg.locator("dialog"));
  check("the dialog says 'Can't check · sensor offline' (never 'Failing')", /Can't check · sensor offline/.test(body) && !/Failing/.test(body), body.slice(0, 200));
  await pg.close();
}

// ---------------------------------------------------------------- QA: past the grace, "sensors gone" in WatchFor
{
  const pg = await open("variant=cantcheck-gone");
  check("its 'sensors gone' incident: still 'Water leak +2 can't check' (never the alarm)", (await head(pg)) === "Water leak +2 can't check", await head(pg));
  const rows = (await attPanel(pg).locator("li.att-row .att-name").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  check("…one line in Needs attention (no row of its own as if it were the alarm)", rows.length === 1 && /can't check$/.test(rows[0] ?? ""), rows.join(" | "));
  check("…its tile: 'Can't check', amber (Safety)", /Can't check/.test(await text(card(pg, 2).locator("button.wtile", { hasText: "Water leak" }))) && ((await card(pg, 2).locator("button.wtile", { hasText: "Water leak" }).first().getAttribute("class")) ?? "").includes("tone-warning"));
  check("…the incident in Open incidents: 'Maple Street · Water leak'", (await text(card(pg, 1).locator(".inc-row .inc-src"))) === "Maple Street · Water leak", await text(card(pg, 1).locator(".inc-row .inc-src")));
  await pg.close();
}

// ---------------------------------------------------------------- QA final: wording
{
  const pg = await open("variant=allok&host=disk");
  check("one thing: the hero names it ('Disk 92% full — …'), never '1 needs attention: …'", (await head(pg)) === "Disk 92% full — over your 90% limit (2.4 GB free)", await head(pg));
  await pg.close();
  const un = await open("variant=unavail&more=1");
  const unSub = await text(kpi(un, "Home health").locator(".k-sub"));
  check("Home health: '4 sensors unavailable' (never 'sensor unavailable: 4')", /\b4 sensors unavailable\b/.test(unSub) && !/sensor unavailable: \d/.test(unSub), unSub);
  await un.close();
  const lt = await open("variant=unavail&more=1&lang=lt");
  const ltSub = await text(kpi(lt, "Namų būklė").locator(".k-sub"));
  check("…in Lithuanian, the plural form: '4 jutikliai nepasiekiami'", /\b4 jutikliai nepasiekiami\b/.test(ltSub), ltSub);
  await lt.close();
  const two = await open("variant=unavail");
  check("…two are still named ('sensor unavailable: Smoke…, Door…')", /sensor unavailable: Smoke, gas or CO alarm, Door or window left open/.test(await text(kpi(two, "Home health").locator(".k-sub"))), await text(kpi(two, "Home health").locator(".k-sub")));
  await two.close();
  const over = await open("variant=allok&overlimit=5");
  const hh = kpi(over, "Home health");
  check("watches over the limit: Home health says '· 5 not sent', amber", /5 not sent/.test(await text(hh.locator(".k-sub"))) && ((await hh.first().getAttribute("class")) ?? "").includes("tone-warning"), `${await text(hh)} | ${await hh.first().getAttribute("class")}`);
  await over.close();
  const sys = await open("variant=allok&sysrows=1");
  await card(sys, 2).locator("button.wtile", { hasText: "System health" }).first().click();
  await sys.waitForTimeout(700);
  const dlgText = await text(card(sys, 2).locator("watchfor-detail dialog"));
  check("System health with a warning (restarts, the recorder): 'Warning', never 'Failing'", /Warning/.test(dlgText) && !/Failing/.test(dlgText), dlgText.slice(0, 160));
  await sys.close();
}

// ---------------------------------------------------------------- QA 2: one count model (hero = Home health)
{
  // How many can't check, have a problem, or are the host's, as the hero and the Home health tile each say.
  const counts = async (pg) => {
    const h = await head(pg);
    const sl = await sub(pg);
    const kv = await text(kpi(pg, "Home health").locator(".k-value"));
    const ks = await text(kpi(pg, "Home health").locator(".k-sub"));
    const plus = /\+(\d+) can't check/.exec(h);
    const heroCant = plus ? Number(plus[1]) + 1 : /can't check$/.test(h) ? 1 : Number(/(\d+) can't check/.exec(sl)?.[1] ?? 0);
    const tileCant = Number(/(\d+) can't check/.exec(ks)?.[1] ?? 0);
    const heroProblems = Number(/^(\d+) problems?/.exec(h)?.[1] ?? 0) + (/Also needs attention: Device health/.test(sl) ? 1 : 0);
    const tileProblems = Number(/^(\d+) problems?$/.exec(kv)?.[1] ?? 0);
    const heroHost = /Disk \d+% full/.test(`${h} ${sl}`) ? 1 : 0;
    const tileHost = /Host: /.test(ks) ? 1 : 0;
    return { heroCant, tileCant, heroProblems, tileProblems, heroHost, tileHost, h, sl, kv, ks };
  };
  for (const q of ["variant=cantcheck", "variant=cantcheck-problem", "variant=cantcheck-warn", "variant=allok&host=disk"]) {
    const pg = await open(q);
    const c = await counts(pg);
    check(`${q}: the hero and Home health count the same (can't check ${c.tileCant}, problems ${c.tileProblems}, host ${c.tileHost})`, c.heroCant === c.tileCant && c.heroProblems === c.tileProblems && c.heroHost === c.tileHost, JSON.stringify(c));
    await pg.close();
  }
  // Ignored for good: one fewer on both.
  const pg = await open("variant=cantcheck");
  const row = card(pg, 2).locator("li.cant-row");
  await row.getByRole("button", { name: "Ignore: Garage freezer temperature" }).click();
  await pg.waitForTimeout(250);
  await row.locator("watchfor-ignore").last().getByRole("menuitem", { name: /For good/ }).click();
  await pg.waitForTimeout(1100);
  const c = await counts(pg);
  check("ignored for good: both count one fewer (2 can't check)", c.heroCant === 2 && c.tileCant === 2, JSON.stringify(c));
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
