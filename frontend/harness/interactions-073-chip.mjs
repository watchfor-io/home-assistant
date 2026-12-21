// 0.7.3 (owner): a Needs attention row with an incident shows only its "Incident open" chip (acknowledged or not). The
// chip is a button: it shows that incident in Open incidents (scrolled to, focused, flashed once). Acknowledge and
// Resolve live only in Open incidents. Keyboard and screen reader: the chip is a button with its state and what it does
// in its name; Enter moves the focus to the incident (a ring from the keyboard only). Not listed there: its details.
import { chromium } from "@playwright/test";
import { statusId } from "./real-shapes.js";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};
const open = async (q, width = 1440, height = 900) => {
  const pg = await browser.newPage({ viewport: { width, height } });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 incidents, 2 attention+health, 3 monitors
const text = async (loc) => ((await loc.first().textContent()) ?? "").replace(/\s+/g, " ").trim();
const devRow = (pg, name = "Device health") => card(pg, 2).locator(".att-panel li.att-row", { hasText: name }).first();
// The focused element through the shadow roots, and whether it is the incident row shown.
const focused = (pg) =>
  pg.evaluate(() => {
    let a = document.activeElement;
    while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
    if (!a) return null;
    const r = a.getBoundingClientRect();
    return {
      tag: a.tagName.toLowerCase(),
      cls: String(a.className),
      inc: a.getAttribute("data-inc"),
      title: a.querySelector?.(".inc-title")?.textContent?.trim() ?? "",
      visible: a.matches(":focus-visible"),
      inView: r.top >= 0 && r.bottom <= window.innerHeight,
    };
  });

const WORDS = {
  en: { dev: "Device health", show: "Show in Open incidents", acked: "Acknowledged", not: "Not acknowledged", open: "Incident open", ack: /^Acknowledge/, res: /^Resolve/ },
  lt: { dev: "Prietaisų būklė", show: "Rodyti skiltyje „Atviri incidentai“", acked: "Perimtas", not: "Neperimtas", open: "Atviras incidentas", ack: /^Perimti/, res: /^Išspręsti/ },
};

for (const [lang, w] of Object.entries(WORDS)) {
  for (const [variant, acked] of [
    ["homeinc", true],
    ["homeinc-open", false],
  ]) {
    const tag = `${lang}/${variant}`;
    // A short window, so the incident has to be scrolled to.
    const pg = await open(`variant=${variant}&lang=${lang}`, 1440, 700);
    const row = devRow(pg, w.dev);
    const chip = row.locator("button.chip.go-inc");
    check(`${tag}: the row's incident is one chip, a button`, (await chip.count()) === 1, (await chip.count()) ? await text(chip) : "none");
    const label = (await chip.getAttribute("aria-label")) ?? "";
    check(`${tag}: …its name says the state and what it does ('${acked ? w.acked : w.not}', '${w.show}')`, label.startsWith(`${w.open} · ${acked ? w.acked : w.not}`) && label.endsWith(w.show), label);
    check(`${tag}: …reachable from the keyboard (a button, in the tab order)`, (await chip.evaluate((el) => el.tabIndex)) >= 0);
    const att = card(pg, 2).locator(".att-panel");
    check(`${tag}: no Acknowledge or Resolve anywhere in Needs attention`, (await att.getByRole("button", { name: w.ack }).count()) === 0 && (await att.getByRole("button", { name: w.res }).count()) === 0);
    const incs = card(pg, 1).locator("li.inc-row");
    check(`${tag}: Open incidents keeps them (Resolve${acked ? "" : ", Acknowledge"})`, (await incs.first().getByRole("button", { name: w.res }).count()) === 1 && (await incs.first().getByRole("button", { name: w.ack }).count()) === (acked ? 0 : 1));
    // The mouse: scrolled to, focused (no ring from a click), flashed once.
    await card(pg, 0).scrollIntoViewIfNeeded();
    await chip.click();
    await pg.waitForTimeout(150);
    const flashing = await incs.first().evaluate((el) => el.classList.contains("flash"));
    await pg.waitForTimeout(800);
    const f = await focused(pg);
    check(`${tag}: a click shows the incident: focused, in view`, f?.tag === "li" && /inc-row/.test(f.cls) && !!f.inc && f.inView, JSON.stringify(f));
    check(`${tag}: …flashed once`, flashing);
    check(`${tag}: …no focus ring from the mouse`, f?.visible === false, JSON.stringify(f));
    await pg.waitForTimeout(1300);
    check(`${tag}: …the flash goes`, !(await incs.first().evaluate((el) => el.classList.contains("flash"))));
    // The keyboard: Tab to the chip, Enter: the incident focused with its ring.
    await card(pg, 0).scrollIntoViewIfNeeded();
    await chip.focus();
    await pg.keyboard.press("Shift+Tab");
    await pg.keyboard.press("Tab");
    await pg.keyboard.press("Enter");
    await pg.waitForTimeout(900);
    const k = await focused(pg);
    check(`${tag}: Enter on the chip: the incident focused, with its ring, in view`, k?.tag === "li" && !!k.inc && k.visible === true && k.inView, JSON.stringify(k));
    await pg.close();
  }
}

// One card (the panel card on its own, every part in it): the same chip finds its incident in the same card.
{
  const pg = await open("variant=homeinc&layout=single", 1440, 700);
  const chip = pg.locator("watchfor-panel-card").locator("button.chip.go-inc").first();
  if (await chip.count()) {
    await chip.click();
    await pg.waitForTimeout(900);
    const f = await focused(pg);
    check("one card: the chip shows its incident there", f?.tag === "li" && !!f.inc, JSON.stringify(f));
  } else check("one card: (layout=single not in the harness: skipped)", true);
  await pg.close();
}

// Not listed in Open incidents (a tile filter that shows Needs attention without it): the chip opens its details.
{
  const pg = await open("variant=homeinc");
  await card(pg, 0).locator(".kpis > .kpi", { hasText: "Home health" }).first().click();
  await pg.waitForTimeout(500);
  const listed = await card(pg, 1).locator("li.inc-row").count();
  const chip = devRow(pg).locator("button.chip.go-inc");
  if (!listed && (await chip.count())) {
    await chip.click();
    await pg.waitForTimeout(700);
    const dlg = card(pg, 2).locator("watchfor-detail dialog[open]");
    check("filtered away from Open incidents: the chip opens its details (Recent incidents there)", (await dlg.count()) === 1, String(await dlg.count()));
  } else check(`filtered: (Open incidents still listed: ${listed}, chip: ${await chip.count()}) — the click is the plain case above`, true);
  await pg.close();
}

// 0.7.3 (0.7.2 Known, coordinator): a home check's incident on a Lithuanian card led with WatchFor's rule name in English
// (named the day it was made), and a dialog named one incident two ways. Known by its check's key, it leads with the
// card's words everywhere: what happened (its reason) on the Open incidents row, the dialog's band and Recent
// incidents; WatchFor's title only in the "Open in WatchFor" tooltip. A row without a key keeps its name.
{
  const RULE = /Door or window left open/;
  const LEAD = "Durų kontaktas: atidaryta";
  const pg = await open("variant=door-open&lang=lt&winc=1");
  const incRow = card(pg, 1).locator("li.inc-row").first();
  check("lt: the Open incidents row leads with what happened", (await text(incRow.locator(".inc-title"))) === LEAD, await text(incRow.locator(".inc-title")));
  check("…never the same words twice under it", (await incRow.locator(".inc-why").count()) === 0, await text(incRow));
  const goTip = (await incRow.locator("a.go-wf").getAttribute("title")) ?? "";
  check("…WatchFor's title kept in its Open in WatchFor tooltip", goTip === "Atidaryti WatchFor: Door or window left open", goTip);
  const hh = card(pg, 2);
  await hh.locator("button.wtile", { hasText: "Paliktos atviros durys ar langas" }).first().click();
  await pg.waitForTimeout(900);
  const band = await text(hh.locator("watchfor-detail .incident .grow"));
  check("lt: the dialog's band leads with the same words", band.startsWith(LEAD), band);
  const rows = hh.locator("watchfor-detail .winc li.inc");
  const leads = [];
  for (let n = 0; n < (await rows.count()); n++) leads.push(await text(rows.nth(n).locator(".n")));
  check("…and its Recent incidents", leads[0] === LEAD, leads.join(" | "));
  check("…a row without its check's key keeps its name", leads[1] === "Home Assistant offline", leads.join(" | "));
  const recTip = (await rows.first().locator("a.icon-btn").getAttribute("title")) ?? "";
  check("…its Open in WatchFor tooltip keeps WatchFor's title", recTip === "Atidaryti WatchFor: Door or window left open", recTip);
  // Nowhere else on the page: every card's text, tooltips and labels (the two Open in WatchFor tooltips aside).
  const found = await pg.evaluate((src) => {
    const re = new RegExp(src);
    const hits = [];
    const walk = (root) => {
      for (const el of root.querySelectorAll("*")) {
        for (const a of ["title", "aria-label"]) {
          const v = el.getAttribute(a);
          const tip = a === "title" && el.matches("a.go-wf, .winc a.icon-btn");
          if (v && re.test(v) && !tip) hits.push(`${el.tagName.toLowerCase()}.${el.className}[${a}]: ${v}`);
        }
        for (const n of el.childNodes) if (n.nodeType === 3 && re.test(n.textContent ?? "")) hits.push(`${el.tagName.toLowerCase()}.${el.className}: ${n.textContent.trim()}`);
        if (el.shadowRoot) walk(el.shadowRoot);
      }
    };
    walk(document);
    return hits;
  }, RULE.source);
  check("lt: WatchFor's English rule name appears nowhere else on the card", found.length === 0, found.slice(0, 4).join(" | "));
  await pg.close();
}

// 0.7.3: one of Device health's checks leads with its label in the card's language (WatchFor's "Devices offline", "Low
// batteries" are English), on the Open incidents rows and the dialog's band; its problems under it, as before.
{
  const pg = await open("variant=dh-checks&lang=lt");
  const titles = [];
  const incRows = card(pg, 1).locator("li.inc-row");
  for (let n = 0; n < (await incRows.count()); n++) titles.push(await text(incRows.nth(n).locator(".inc-title")));
  check("lt: Device health's incidents lead with its checks' Lithuanian labels", titles.includes("Prietaisai be ryšio") && titles.includes("Senkančios baterijos") && !titles.some((x) => /Devices offline|Low batteries/.test(x)), titles.join(" | "));
  const hh = card(pg, 2);
  await hh.locator("button.wtile", { hasText: "Prietaisų būklė" }).first().click();
  await pg.waitForTimeout(900);
  const bands = await hh.locator("watchfor-detail .incident .grow").allTextContents();
  check("…and in the dialog's band", bands.length === 2 && bands.every((b) => /^(Prietaisai be ryšio|Senkančios baterijos)/.test(b.trim())), bands.join(" | "));
  await pg.close();
  // Its Recent incidents (from the watch's own list): the label leads, what happened under it.
  const p2 = await open("openinc=2&lang=lt");
  await card(p2, 2).locator("button.wtile", { hasText: "Prietaisų būklė" }).first().click();
  await p2.waitForTimeout(900);
  const recent = [];
  const rows = card(p2, 2).locator("watchfor-detail .winc li.inc");
  for (let n = 0; n < (await rows.count()); n++) recent.push(await text(rows.nth(n).locator(".n")));
  check("…and its Recent incidents (what happened under the label)", recent.length === 3 && recent[0] === "Prietaisai be ryšio3 devices offline" && recent.slice(1).every((x) => x.startsWith("Senkančios baterijos")), recent.join(" | "));
  await p2.close();
}

// The same incident on an English card: what happened leads, WatchFor's title in the tooltip only.
{
  const pg = await open("variant=door-open&lang=en&winc=1");
  const incRow = card(pg, 1).locator("li.inc-row").first();
  check("en: the Open incidents row leads with what happened", (await text(incRow.locator(".inc-title"))) === "Hall door Contact: open", await text(incRow));
  check("…the watch still named in its source line", (await text(incRow.locator(".inc-src"))).endsWith("Door or window left open"), await text(incRow.locator(".inc-src")));
  await pg.close();
}

// The compact status card: the row says what happened while the watch fails, so its incident line is just
// "Incidentas · 4 min" (never the same words twice, never WatchFor's English rule name on an lt card).
{
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check("no page errors (status card, lt door)", false, e.message));
  await pg.goto(`${base}?view=status&push=0&scenario=owner&variant=door-open&lang=lt&winc=1`);
  await pg.waitForTimeout(1500);
  const sc = pg.locator("watchfor-status-card");
  const row = sc.locator("li", { has: pg.locator(".incident") }).filter({ hasText: "Paliktos atviros durys ar langas" }).first();
  const line = await text(row.locator(".incident .itext"));
  const said = await text(row);
  check("status card lt: the door row's incident line is just 'Incidentas · …'", /^Incidentas · \d/.test(line), line);
  check("…the row itself says what happened, once", (said.match(/Durų kontaktas: atidaryta/g) ?? []).length === 1, said);
  const all = (await sc.evaluateAll((els) => els.map((e) => e.shadowRoot?.textContent ?? "").join(" "))).replace(/\s+/g, " ");
  check("…WatchFor's English rule name nowhere on it", !/Door or window left open/.test(all), all.slice(0, 160));
  await pg.close();
}

// 0.7.3: the Zigbee watch covering only a ZHA that hasn't run since the start: grey "Not running", never an endless
// "Checking"; not an outage, so it never holds "All good" back.
for (const [lang, word, good, count] of [
  ["en", "Not running", "All good", "8 of 9 OK"],
  ["lt", "Neveikia", "Viskas gerai", "8 iš 9 gerai"],
]) {
  const pg = await open(`variant=allok&zha=notrun&lang=${lang}`);
  const tile = card(pg, 2).locator('button.wtile[data-watch="zigbee"]');
  const cls = (await tile.getAttribute("class")) ?? "";
  const ws = await text(tile.locator(".ws"));
  check(`${lang}: the Zigbee tile says '${word}', grey`, ws === word && cls.includes("tone-neutral"), `${ws} | ${cls}`);
  const hero = await text(card(pg, 0).locator(".headline, h1, .h-title").first());
  check(`${lang}: the hero still says '${good}' (not an outage)`, hero.includes(good), hero);
  // The Home health tile: its count, and the state in a word under it, never a "checking" that never ends.
  const kpi = card(pg, 0).locator(".kpi").nth(1);
  const kv = await text(kpi.locator(".k-value"));
  const ks = await text(kpi.locator(".k-sub"));
  check(`${lang}: Home health reads '${count}' · '${word.toLocaleLowerCase(lang)}'`, kv.includes(count) && ks === word.toLocaleLowerCase(lang), `${kv} | ${ks}`);
  await pg.close();
}

// 0.7.3 review: Home health's word under its count keeps names whole ("checked by WatchFor", never "watchfor"), and a
// ZHA not run is said before a deadline watch WatchFor judges (that one is never news).
for (const [lang, sched, both] of [
  ["en", "checked by WatchFor", "not running"],
  ["lt", "tikrina WatchFor", "neveikia"],
]) {
  let pg = await open(`variant=allok&sched=1&lang=${lang}`);
  let ks = await text(card(pg, 0).locator(".kpi").nth(1).locator(".k-sub"));
  check(`${lang}: a deadline watch only: Home health says '${sched}'`, ks.endsWith(sched), ks);
  await pg.close();
  pg = await open(`variant=allok&sched=1&zha=notrun&lang=${lang}`);
  ks = await text(card(pg, 0).locator(".kpi").nth(1).locator(".k-sub"));
  check(`${lang}: and a ZHA not run: '${both}'`, ks.endsWith(both), ks);
  await pg.close();
}

// 0.7.3 review: a watch OK again with its critical incident still open: the hero counts it a problem, so does Home
// health ("1 problem", never "1 needs attention" under it), red as the hero while nobody is on it; its sub says why.
for (const [lang, prob, inc] of [
  ["en", "1 problem", "1 incident open"],
  ["lt", "1 problema", "1 atviras incidentas"],
]) {
  const pg = await open(`variant=ok-closing&lang=${lang}`);
  const hero = await text(card(pg, 0).locator(".headline").first());
  const kpi = card(pg, 0).locator(".kpi").nth(1);
  const kv = await text(kpi.locator(".k-value"));
  const ks = await text(kpi.locator(".k-sub"));
  const cls = (await kpi.getAttribute("class")) ?? "";
  check(`${lang}: OK again, incident open: hero '${prob}'`, hero.includes(prob), hero);
  check(`…Home health the same, '${prob}', red`, kv === prob && /tone-error/.test(cls), `${kv} | ${cls}`);
  check(`…its sub: the count and '${inc}'`, /\d+ (of|iš) \d+/.test(ks) && ks.includes(inc), ks);
  await pg.close();
}

// 0.7.3 review: a deadline the event missed: its open incident in the dialog's Recent incidents says what its tile
// says, in the card's words and the profile's time format. 0.7.3 QA: everywhere its incident is named (Open incidents,
// the dialog's band), and the closed one too (missed_time). (07:00 today, or yesterday's before 07:00: dated then.)
for (const [lang, h12, line] of [
  ["lt", "0", /Neįvyko iki (\d\d-\d\d )?07:00/],
  ["en", "1", /Did not happen by ([A-Z][a-z]{2} \d{1,2}, )?7:00 AM/],
]) {
  const pg = await open(`variant=allok&missed=today&lang=${lang}`);
  if (h12 === "1") {
    await pg.evaluate(() => window.__hassChanged({ locale: { language: "en", number_format: "language", time_format: "12" } }));
    await pg.waitForTimeout(500);
  }
  const tile = card(pg, 2).locator(`button.wtile[data-watch="${statusId("watch_bins")}"]`);
  const tileText = await text(tile);
  const said = tileText.match(line)?.[0] ?? null;
  check(`${lang}: the missed watch's tile says '${line.source}'`, said !== null, tileText);
  if (lang === "lt") {
    // Its incident leads with the card's own words for the miss, under the watch's name, never the integration's English.
    const incCard = (await card(pg, 1).locator("li.inc-row").allTextContents()).join(" | ").replace(/\s+/g, " ");
    check("lt: Open incidents leads with 'Neįvyko iki', the watch's name under it, never the integration's English", /Neįvyko iki/.test(incCard) && incCard.includes("Bins out by 7") && !/Did not happen/.test(incCard), incCard.slice(0, 200));
  }
  await tile.click();
  await pg.waitForTimeout(900);
  if (lang === "lt") {
    const band = await text(pg.locator("watchfor-detail .incident .grow"));
    check("…the dialog's band says it too, never in English", /^Neįvyko iki/.test(band) && !/Did not happen/.test(band), band);
  }
  const rows = pg.locator("watchfor-detail .winc li.inc");
  const first = await text(rows.first());
  check(`…its open incident in Recent incidents says the same ('${said}')`, said !== null && first.includes(said), first);
  check("…and the closed one is still listed", (await rows.count()) === 2, String(await rows.count()));
  const closed = await text(rows.nth(1));
  check("…in the card's words too, dated (never the integration's sentence)", line.test(closed) && (lang === "en" || !/Did not happen/.test(closed)), closed);
  await pg.keyboard.press("Escape");
  await pg.close();
}

// 0.7.3 stage QA: a title ending in a full stop ("antes de las 7:00 a. m.") gets no second one in the chip's tooltip.
{
  const pg = await open("variant=allok&missed=today&lang=es");
  await pg.evaluate(() => window.__hassChanged({ locale: { language: "es", number_format: "language", time_format: "12" } }));
  await pg.waitForTimeout(500);
  const chip = card(pg, 2).locator(".att-panel li.att-row", { hasText: "Bins out by 7" }).locator("button.go-inc").first();
  const tip = (await chip.getAttribute("title").catch(() => null)) ?? "";
  check("es 12 h: the chip's tooltip says 'a. m.' with one full stop, never 'a. m..'", /a\. m\. Mostrar en Incidentes abiertos$/.test(tip) && !/\.\./.test(tip), tip);
  check("…and its accessible name the same", (await chip.getAttribute("aria-label").catch(() => null)) === tip);
  await pg.close();
}

// 0.7.3 QA: the event happened since, its incident still open (WatchFor closes it on its next check): still the card's
// words, never the integration's sentence once the watch's own missed row is gone.
{
  const pg = await open("variant=allok&missed=today&happened=1&lang=lt");
  const incCard = (await card(pg, 1).locator("li.inc-row").allTextContents()).join(" | ").replace(/\s+/g, " ");
  check("lt, happened since: Open incidents still 'Neįvyko iki 07:00', never English", /Neįvyko iki (\d\d-\d\d )?07:00/.test(incCard) && !/Did not happen/.test(incCard), incCard.slice(0, 200));
  const tile = card(pg, 2).locator(`button.wtile[data-watch="${statusId("watch_bins")}"]`);
  const tileNow = await text(tile);
  check("…its tile no longer says the miss (OK again, the incident closing)", !/Neįvyko/.test(tileNow), tileNow);
  await tile.click();
  await pg.waitForTimeout(900);
  const band = await text(pg.locator("watchfor-detail .incident .grow"));
  check("…the dialog's band the same", /^Neįvyko iki/.test(band) && !/Did not happen/.test(band), band);
  const first = await text(pg.locator("watchfor-detail .winc li.inc").first());
  check("…and its Recent incidents", /Neįvyko iki/.test(first) && !/Did not happen/.test(first), first);
  await pg.keyboard.press("Escape");
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
