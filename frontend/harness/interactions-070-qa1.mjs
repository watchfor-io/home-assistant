// 0.7 QA batch 1 (stage containers), in a real browser (mock hass). Never "All good" unless WatchFor watches the home
// and every watch can check; a home waiting for a slot says so with where to act. A Safety watch that can't check
// leads before warnings, and Home health keeps "· N can't check". Ignore names the sensor; a 24-hour mute is listed
// on its own. The hero names each item with its reason and its incident's state.
import { chromium } from "@playwright/test";
import { statusId } from "./real-shapes.js";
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
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 needs attention (0.7.5: incidents in it), 2 Home health
const text = async (loc) => ((await loc.first().textContent()) ?? "").replace(/\s+/g, " ").trim();
const head = async (pg) => (await text(card(pg, 0).locator(".headline"))).replace(/^[^:]+: /, "");
// 0.7.5 (owner): where the hero said "Degraded" or "1 problem", it now says "Needs attention" with the block's own
// badge (amber / red); its calm words ("All good", "Waiting for a home slot") stay.
const heroIs = async (pg, old) => {
  const hv = await heroVsBlock(pg);
  if (/^(Degraded|Veikia su trikdžiais|Eingeschränkt)$/.test(old)) return hv.same && hv.tone === "warning";
  if (/^\d+ problems?$/.test(old)) return hv.same && hv.tone === "error";
  return (await head(pg)) === old;
};
// 0.7.3 (owner, variant A1): the hero has no line under it any more ("" when none).
const sub = async (pg) => ((await card(pg, 0).locator(".subline").count()) ? text(card(pg, 0).locator(".subline")) : "");
const kpi = (pg, name) => card(pg, 0).locator(".kpi", { hasText: name });
const pulse = async (pg) => (await card(pg, 0).locator(".pulse").getAttribute("class")) ?? "";
const attPanel = (pg) => pg.locator("watchfor-panel-card").locator(".att-panel");
/** 0.7.5: Needs attention's rows by name: an incident's or a problem's thing, or a can't-check/host line's name. */
const rowNames = (pg) => attPanel(pg).locator("ul.na > li").evaluateAll((els) => els.map((e) => (e.querySelector(".na-thing, .att-name")?.textContent ?? "").replace(/\s+/g, " ").trim()));
const rowTitles = (pg) => attPanel(pg).locator("ul.na > li").evaluateAll((els) => els.map((e) => (e.querySelector(".na-title, .att-name")?.textContent ?? "").replace(/\s+/g, " ").trim()));

// ---------------------------------------------------------------- P1: waiting for a home slot
{
  const pg = await open("variant=allok&slot=1");
  // 0.7.5 (owner): Needs attention counts the waiting home (its row says what to do), so the hero says "Needs attention"
  // with the block's badge (amber), never "All good".
  const wv = await heroVsBlock(pg);
  check("waiting for a slot: never 'All good' — 'Needs attention' with the block's amber badge", wv.same && wv.tone === "warning" && wv.count === "1", wv.text);
  check("…nothing under it: what to do is in Needs attention (0.7.3)", (await sub(pg)) === "", await sub(pg));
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
  const lv = await heroVsBlock(lt);
  check("lt: 'Reikia dėmesio' with the block's badge", lv.same && lv.words === "Reikia dėmesio" && lv.count === "1", lv.text);
  await lt.close();
}

// ---------------------------------------------------------------- P2: no home (404 / 403): not watched from outside
for (const [q, why] of [
  ["variant=allok&homesoff=1", "WatchFor isn't watching this home"],
  ["variant=allok&homeblocked=1", "This WatchFor connection can't add this home. Reconnect it in Settings › Repairs."],
]) {
  const pg = await open(q);
  // 0.7.3 (variant A1): the status word only (why: in Home health's note, ${why.length} characters).
  check(`${q}: 'Not watched from outside', never 'All good'`, (await head(pg)) === "Not watched from outside" && (await sub(pg)) === "" && (await pulse(pg)).includes("s-warning"), `${await head(pg)} | ${await sub(pg)}`);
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
  // 0.7.3 (variant A1): Degraded, no names; the order is Needs attention's (below).
  check("a Safety watch that can't check and a warning: 'Degraded', no names", (await heroIs(pg, "Degraded")) && (await sub(pg)) === "", await head(pg));
  // 0.7.5: Device health is a row per check; its first (devices offline) right after the can't-check line.
  const rows = await rowTitles(pg);
  const second = attPanel(pg).locator("ul.na > li").nth(1);
  check("Needs attention in the same order (the can't-check line first)", /can't check$/.test(rows[0] ?? "") && /devices offline$/.test(rows[1] ?? "") && /^Device health/.test(await text(second.locator(".na-src"))), rows.join(" | "));
  const hh = kpi(pg, "Home health");
  check("Home health keeps '· 3 can't check' beside the warning", /· 3 can't check$/.test(await text(hh.locator(".k-sub"))), await text(hh.locator(".k-sub")));
  await pg.close();
}
{
  const pg = await open("variant=cantcheck-problem");
  // QA 0.7.1 (real shapes): Device health is always a warning; the critical problem is a watch of your own.
  check("a critical problem leads: '1 problem', no names (0.7.3)", (await heroIs(pg, "1 problem")) && (await sub(pg)) === "", `${await head(pg)} | ${await sub(pg)}`);
  check("…and Home health keeps it: '· 3 can't check'", /· 3 can't check$/.test(await text(kpi(pg, "Home health").locator(".k-sub"))), await text(kpi(pg, "Home health").locator(".k-sub")));
  await pg.close();
}

// ---------------------------------------------------------------- P2: Ignore names the sensor; a 24-hour mute on its own
{
  const pg = await open("variant=cantcheck");
  const row = card(pg, 1).locator("li.cant-row");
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
  const groups = await dlg.locator(".sil-group").evaluateAll((els) => els.map((g) => ({ title: g.querySelector(".xh")?.textContent?.replace(/\s+/g, " ").trim(), names: [...g.querySelectorAll("li")].map((li) => li.textContent.replace(/\s+/g, " ").trim()) })));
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

// 0.7 (contract v3.2): a leak sensor that reported wet, then went silent: the alarm stands, in its own words
// (QA safety: "Wet when last seen · offline since 07:07", never "1 offline" as if it were just an offline sensor).
{
  const HELD = /wet when last seen · offline since \d{1,2}:\d{2}/i;
  const pg = await open("variant=cantcheck-held");
  const tile = card(pg, 2).locator(`button.wtile[data-watch="${statusId("water")}"]`);
  const tileText = await text(tile);
  check("held alarm: the Water leak tile is the alarm (red): 'Wet when last seen · offline since …' — never '1 offline' or 'Can't check'", ((await tile.getAttribute("class")) ?? "").includes("tone-error") && /Wet when last seen · offline since \d{1,2}:\d{2}/.test(tileText) && !/1 offline|can't check/i.test(tileText), `${await tile.getAttribute("class")} | ${tileText}`);
  const row = card(pg, 1).locator("li.na-row", { hasText: "Water leak" }).first();
  const rowText = await text(row);
  check("…Needs attention: the alarm in the same words, with its incident", ((await row.getAttribute("class")) ?? "").includes("tone-error") && HELD.test(rowText) && /Incident · Critical/i.test(await text(row.locator(".pill"))) && !/1 device offline/.test(rowText), `${await row.getAttribute("class")} | ${rowText}`);
  const h = `${await head(pg)} | ${await sub(pg)}`;
  // 0.7.3 (owner, variant A1): the alarm counted, never named (its words are on its row, above).
  check("…the hero: 'Needs attention' with the block's red badge, no names", (await heroIs(pg, "1 problem")) && (await sub(pg)) === "", h);
  const cantRows = await card(pg, 1).locator("li.cant-row").allTextContents();
  check("…and it is not on the can't-check line", cantRows.every((r) => !/Water leak|Bathroom leak/.test(r)), cantRows.join(" | "));
  await tile.click();
  await pg.waitForTimeout(400);
  const dlg = await text(card(pg, 2).locator("watchfor-detail dialog"));
  check("…its dialog: 'Failing · sensor offline', 'What's wrong · wet when last seen · offline since …'", /Status\s*Failing · sensor offline/.test(dlg) && /What's wrong · wet when last seen · offline since/.test(dlg) && !/Can't check/.test(dlg), dlg.slice(0, 220));
  await pg.close();
  // The same words in Lithuanian (the reading as Home Assistant said it).
  const lt = await open("variant=cantcheck-held&lang=lt");
  const ltTile = await text(card(lt, 2).locator(`button.wtile[data-watch="${statusId("water")}"]`));
  // 0.7.1 QA: Home Assistant's own word for the user ("šlapias"), never the English "wet" beside Lithuanian.
  check("…lt: 'Paskutinį kartą: šlapias · be ryšio nuo …'", /Paskutinį kartą: šlapias · be ryšio nuo \d{1,2}:\d{2}/.test(ltTile) && !/\bwet\b/.test(ltTile), ltTile);
  await lt.close();
}

// The compact status card says it too: "Water leak: wet when last seen · offline since …", never "Water leak failing".
{
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check("no page errors (status card, held)", false, e.message));
  await pg.goto(`${base}?view=status&push=0&scenario=owner&variant=cantcheck-held`);
  await pg.waitForTimeout(1500);
  const cardEl = pg.locator("watchfor-status-card").first();
  const subline = await text(cardEl.locator(".subline"));
  check("status card: its line under the headline: 'Water leak: wet when last seen · offline since …'", /Water leak: wet when last seen · offline since \d{1,2}:\d{2}/.test(subline) && !/Water leak failing/.test(subline), subline);
  const row = await text(pg.locator("watchfor-status-card").nth(1).locator("li", { hasText: "Water leak" }).first());
  check("…and the watch's row: 'Wet when last seen · offline since …' (the reason not twice)", /Wet when last seen · offline since \d{1,2}:\d{2}/.test(row) && !/Bathroom leak sensor: wet/.test(row), row);
  await pg.close();
}

// ---------------------------------------------------------------- the hero: a status and a count (0.7.3, owner A1)
{
  // Only warnings (Device health, a certificate soon): "Degraded", no number, no names, nothing under it; what and
  // where is in Needs attention, each row with its incident's state.
  for (const q of ["variant=homeinc", "variant=", "variant=&certonly=1", "variant=homeinc-open"]) {
    const pg = await open(q);
    check(`${q}: 'Degraded', nothing under it`, (await heroIs(pg, "Degraded")) && (await sub(pg)) === "", `${await head(pg)} | ${await sub(pg)}`);
    await pg.close();
  }
  const open2 = await open("variant=homeinc-open");
  // 0.7.5 (owner): never the words "Not acknowledged": the filled pill and Acknowledge on the row say it.
  const ackRow = attPanel(open2).locator("li.na-row.inc", { hasText: "Device health" }).first();
  check("not acknowledged: a filled 'Incident · Warning' pill and Acknowledge on its row, never 'Not acknowledged'", (await ackRow.locator(".pill.fill").count()) === 1 && (await ackRow.getByRole("button", { name: /^Acknowledge/ }).count()) === 1 && !/Not acknowledged/i.test(await attPanel(open2).evaluate((e) => e.getRootNode().textContent ?? "")), await text(ackRow.locator(".na-ctx")));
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
  // 0.7.3 (owner, variant A1): the hero says "Degraded"; Needs attention says which limit.
  const hostRow = await text(attPanel(pg));
  check("…and Needs attention says which limit it crossed (the hero 'Degraded')", /Database 1\.2 GB — over your 1 GB limit/.test(hostRow) && (await heroIs(pg, "Degraded")), `${await head(pg)} | ${hh} | ${hostRow}`);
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
  // 0.7.3 (variant A1): its "sensors gone" incident is a warning here: "Degraded", never named (a critical one counts).
  check("its 'sensors gone' incident (a warning): 'Degraded', never named", (await heroIs(pg, "Degraded")), await head(pg));
  // 0.7.5: the watch with an incident is that incident's row ("Water leak — can't check", amber, never the alarm);
  // the can't-check line names the others.
  const rows = await rowTitles(pg);
  const wl = card(pg, 1).locator("li.na-row.inc", { hasText: "Water leak" }).first();
  check("…one row for it in Needs attention: its incident, 'can't check' (no alarm)", rows.filter((r) => /Water leak/.test(r)).length === 1 && (await text(wl.locator(".na-title"))) === "Water leak — can't check" && ((await wl.getAttribute("class")) ?? "").includes("tone-warning"), rows.join(" | "));
  check("…not again on the can't-check line", (await card(pg, 1).locator("li.cant-row", { hasText: "Water leak" }).count()) === 0 && (await card(pg, 1).locator("li.cant-row").count()) === 1);
  check("…its tile: 'Can't check', amber (Safety)", /Can't check/.test(await text(card(pg, 2).locator("button.wtile", { hasText: "Water leak" }))) && ((await card(pg, 2).locator("button.wtile", { hasText: "Water leak" }).first().getAttribute("class")) ?? "").includes("tone-warning"));
  check("…the incident's row says where it comes from (Home health, no home name) and how long", /^Home health · open for /.test(await text(wl.locator(".na-src"))) && /Incident · Warning/i.test(await text(wl.locator(".pill"))), await text(wl.locator(".na-src")));
  await pg.close();
}

// ---------------------------------------------------------------- QA final: wording
{
  const pg = await open("variant=allok&host=disk");
  check("one thing over a limit: 'Degraded' (0.7.3), the disk in Needs attention", (await heroIs(pg, "Degraded")), await head(pg));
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
  check("…two are counted too, never named (0.7.3)", /\b2 sensors unavailable\b/.test(await text(kpi(two, "Home health").locator(".k-sub"))) && !/Smoke/.test(await text(kpi(two, "Home health").locator(".k-sub"))), await text(kpi(two, "Home health").locator(".k-sub")));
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

// ---------------------------------------------------------------- QA 2: the hero and Home health agree (0.7.3, A1)
{
  // The hero counts problems only ("1 problem"), else "Degraded"; the Home health tile counts each kind.
  for (const [q, hero, value, sub] of [
    ["variant=cantcheck", "Degraded", "6 of 9 OK", /3 can't check$/],
    ["variant=cantcheck-problem", "1 problem", "1 problem", /3 can't check$/],
    ["variant=cantcheck-warn", "Degraded", "1 needs attention", /3 can't check$/],
    ["variant=allok&host=disk", "Degraded", "1 needs attention", /^9 watches$/],
  ]) {
    const pg = await open(q);
    const kv = await text(kpi(pg, "Home health").locator(".k-value"));
    const ks = await text(kpi(pg, "Home health").locator(".k-sub"));
    check(`${q}: the hero '${hero}', Home health '${value}'`, (await heroIs(pg, hero)) && kv === value && sub.test(ks), `${await head(pg)} | ${kv} | ${ks}`);
    await pg.close();
  }
  // Ignored for good: one fewer on the tile; the hero still Degraded.
  const pg = await open("variant=cantcheck");
  const row = card(pg, 1).locator("li.cant-row");
  await row.getByRole("button", { name: "Ignore: Garage freezer temperature" }).click();
  await pg.waitForTimeout(250);
  await row.locator("watchfor-ignore").last().getByRole("menuitem", { name: /For good/ }).click();
  await pg.waitForTimeout(1100);
  const ks = await text(kpi(pg, "Home health").locator(".k-sub"));
  check("ignored for good: the tile counts one fewer (2 can't check), the hero still Degraded", /\b2 can't check\b/.test(ks) && (await heroIs(pg, "Degraded")), `${await head(pg)} | ${ks}`);
  await pg.close();
}

// ---------------------------------------------------------------- QA: hero = badge = tiles (one certificate counts once)
{
  // How many things each says: the hero (its number, "Also needs attention: …" items, can't check), the Needs
  // attention badge, and the tiles (Home health's problems, can't check and host; the Monitors tile's down and
  // "need attention").
  // 0.7.3 (owner, variant A1): the hero says problems only ("1 problem" beside a list of 5 is fine), else "Degraded";
  // never "All good" while the badge counts something.
  const things = async (pg) => {
    const hero = await head(pg);
    const badge = Number((await text(card(pg, 1).locator(".att-panel .ph .count, .att-panel .count").first()).catch(() => "0")) || 0);
    const hv = await text(kpi(pg, "Home health").locator(".k-value"));
    const hsub = await text(kpi(pg, "Home health").locator(".k-sub"));
    const monitors = kpi(pg, "Monitors");
    const mv = (await monitors.count()) ? await text(monitors.locator(".k-value")) : "";
    const ms = (await monitors.count()) ? await text(monitors.locator(".k-sub")) : "";
    const tiles =
      // 0.7.1 (owner): Home health's word is the hero's, the host counted in it ("1 needs attention · Host: …").
      Number(/^(\d+) (?:problems?|needs? attention)$/.exec(hv)?.[1] ?? 0) +
      Number(/(\d+) needs? attention/.exec(hsub)?.[1] ?? 0) +
      Number(/(\d+) can't check/.exec(hsub)?.[1] ?? 0) +
      Number(/^(\d+) down$/.exec(mv)?.[1] ?? 0) +
      Number(/(\d+) needs? attention/.exec(`${mv} · ${ms}`)?.[1] ?? 0); // the value when nothing is down, else the line
    // 0.7.5 (RULES.md §1): the badge counts the block's rows that still need someone (Device health a row per check),
    // the host over a limit, each watch that can't check and a home waiting for a slot.
    const rows = await card(pg, 1)
      .locator(".att-panel")
      .evaluate((p) => {
        let n = 0;
        for (const li of p.querySelector("ul.na")?.children ?? []) {
          if (li.matches(".na-row")) n += li.classList.contains("healed") ? 0 : 1;
          else if (li.matches(".cant-row")) {
            const m = /^(.*?)(?: \+(\d+))? can't check$/.exec((li.querySelector(".att-name")?.textContent ?? "").replace(/\s+/g, " ").trim());
            n += m ? m[1].split(",").length + Number(m[2] ?? 0) : 1;
          } else if (li.matches(".host-row, .slot-row")) n += 1;
        }
        return n;
      });
    return { hero, badge, rows, tiles, hv, hsub, mv, ms };
  };
  const scenarios = [
    ["variant=homeinc", 2, "Degraded"], // Device health, Shop (its certificate once)
    ["variant=homeinc-open", 2, "Degraded"],
    ["variant=unack", 2, "Degraded"],
    ["variant=&certonly=1", 2, "Degraded"], // the certificate monitor alone: its own row, counted
    ["variant=cantcheck", 3, "Degraded"],
    ["variant=cantcheck-problem", 5, "1 problem"],
    ["variant=cantcheck-warn", 4, "Degraded"],
    ["variant=allok&host=disk", 1, "Degraded"],
  ];
  for (const [q, n, hero] of scenarios) {
    const pg = await open(q);
    const c = await things(pg);
    check(`${q}: the tiles count ${n} things, the badge the block's rows, the hero says '${hero}'`, (await heroIs(pg, hero)) && c.tiles === n && c.badge === c.rows && c.badge >= n, JSON.stringify(c));
    await pg.close();
  }
  // Folded, never lost: the certificate monitor is one row with its site, and still has its dialog under Monitors.
  const pg = await open("variant=homeinc");
  const rows = await rowNames(pg);
  check("hero-several: Needs attention lists Shop once, the certificate folded into it", rows.filter((r) => /Shop|shop\.maplestreet\.studio/.test(r)).length === 1 && rows.some((r) => r.trim() === "Shop"), rows.join(" | "));
  const certTile = pg.locator("watchfor-panel-card").locator("button.mtile", { hasText: "shop.maplestreet.studio certificate" }).first();
  check("…the certificate monitor is still in Monitors", (await certTile.count()) === 1);
  if (await certTile.count()) {
    await certTile.click();
    await pg.waitForTimeout(500);
    const dlg = await text(pg.locator("watchfor-panel-card").locator("watchfor-detail dialog[open]").first()).catch(() => "");
    check("…and opens its own dialog (details, Open in WatchFor)", /shop\.maplestreet\.studio certificate/.test(dlg) && /Open in WatchFor/.test(dlg), dlg.slice(0, 160));
  }
  await pg.close();
}

// ---------------------------------------------------------------- 0.7.1: the fold under the Monitors filter
{
  // The Monitors tile, its filter line and Needs attention count the folded certificate once, and the site's row
  // says which certificate monitor is in it (one click to its own dialog).
  const pg = await open("variant=homeinc");
  const tileM = kpi(pg, "Monitors");
  await tileM.first().click();
  await pg.waitForTimeout(500);
  const tileSub = `${await text(tileM.locator(".k-value"))} · ${await text(tileM.locator(".k-sub"))}`;
  const line = await text(card(pg, 0).locator(".active-filter .mc"));
  const badge = await text(card(pg, 1).locator(".att-panel .count"));
  check("Monitors filter: the tile, its line and the badge all say 1 (the certificate counted with its site)", /1 needs attention/.test(tileSub) && /1 needs attention/.test(line) && badge === "1", `${tileSub} | ${line} | ${badge}`);
  const fold = card(pg, 1).locator("li.na-row", { hasText: "Shop" }).first().locator(".att-fold");
  check("…the Shop row: 'Its certificate monitor: shop.maplestreet.studio certificate — SSL 9 d'", /^Its certificate monitor: shop\.maplestreet\.studio certificate — SSL 9 d$/.test(await text(fold)), await text(fold));
  await fold.getByRole("button", { name: /shop\.maplestreet\.studio certificate/ }).click();
  await pg.waitForTimeout(500);
  const dlg = await text(pg.locator("watchfor-panel-card").locator("watchfor-detail dialog[open]").first());
  check("…its name opens the certificate monitor's own dialog (Open in WatchFor there)", /shop\.maplestreet\.studio certificate/.test(dlg) && /Open in WatchFor/.test(dlg), dlg.slice(0, 140));
  await pg.close();
  // Its own incident: its own row, counted (nothing folded).
  const lt = await open("variant=homeinc&lang=lt");
  check("…lt: 'Jo sertifikato monitorius: …'", /^Jo sertifikato monitorius: shop\.maplestreet\.studio certificate/.test(await text(card(lt, 1).locator(".att-fold").first())), await text(card(lt, 1).locator(".att-fold").first()));
  await lt.close();
}

// ---------------------------------------------------------------- 0.7.1: the dot and the words never disagree
{
  // Everything fine but a certificate in 21 days (the many-items home, 2560 wide): a calm amber dot, and the
  // headline says what is coming up, never "All good". A home with nothing coming up: green, "All good".
  // 0.7.3 (owner, variant A1): a certificate soon is a warning: "Degraded" (the Expiring tile says the days).
  const WANT = { en: /^Degraded$/, lt: /^Veikia su trikdžiais$/, de: /^Eingeschränkt$/ };
  for (const [lang, want] of Object.entries(WANT)) {
    const pg = await open(`variant=allclear-many&lang=${lang}`, { width: 2560, height: 1400 });
    const h = await head(pg);
    const dot = await pulse(pg);
    check(`2560/${lang}: amber dot, and the words say why ('${h}')`, dot.includes("s-warning") && want.test(h) && !/All good|Viskas gerai|Alles gut/.test(h), `${dot} | ${h}`);
    await pg.close();
  }
  const ok = await open("variant=allok", { width: 2560, height: 1400 });
  check("2560: nothing coming up: green and 'All good'", (await pulse(ok)).includes("s-ok") && (await head(ok)) === "All good", `${await pulse(ok)} | ${await head(ok)}`);
  await ok.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
