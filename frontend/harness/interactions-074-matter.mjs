// 0.7.4: Matter and Thread in Device health, System health checking an app that should start at boot. The payloads
// are the integration's (?v074=…: test/fixtures/v074-matter.json and v074-app-grace.json, written by
// tests/test_v074_matter.py and tests/test_v074_app_grace.py). English and Lithuanian, 1440 and 390 px:
// - a Thread / Matter network group: one row, its advice on a line of its own under the name (in the row and in
//   Device health's dialog), its devices listed as names when opened (never a letter column), nothing wider than
//   the screen;
// - the Matter Server unreachable / its app running again: the entry's row says so, in the dialog too;
// - an app inside its 20 minutes: System health's tile says it's checking, its dialog says when WatchFor alerts.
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

const ADVICE = {
  en: {
    thread: "Check your Thread border router, or Home Assistant's IPv6 network.",
    network: "The Matter Server runs but reaches none of them — check Home Assistant's network (Matter needs IPv6).",
    matter_down: "Can't reach the Matter Server",
    matter_back: "The Matter Server app runs again",
    app_not_started: "hasn't started yet (it should start at boot)",
    app_stopped: " is stopped",
    app_two: "haven't started yet",
    checking: "Checking",
  },
  lt: {
    thread: "Patikrinkite Thread maršrutizatorių (border router) arba Home Assistant IPv6 tinklą.",
    network: "Matter Server veikia, bet nepasiekia nė vieno — patikrinkite Home Assistant tinklą (Matter reikia IPv6).",
    matter_down: "Nepasiekiamas Matter Server",
    matter_back: "Matter Server programa vėl veikia",
    app_not_started: "dar nepasileido",
    app_stopped: "sustabdyta",
    app_two: "dar nepasileido",
    checking: "Tikrinama",
  },
};

const open = async (variant, lang, width) => {
  const pg = await browser.newPage({ viewport: { width, height: width < 600 ? 1400 : 1000 } });
  pg.on("pageerror", (e) => check(`${variant} ${lang} ${width}: no page errors`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&v074=${variant}&lang=${lang}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg) => pg.locator("watchfor-panel-card").nth(2); // Home health (its tiles)
// 0.7.5: Needs attention is a card of its own (the second), its rows li.na-row, their lines ul.na-lines (.dev-list).
const att = (pg) => pg.locator("watchfor-panel-card").nth(1);
const noOverflow = (pg) => pg.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
const dialog = (pg) => pg.locator("watchfor-detail dialog[open]");
const openTile = async (pg, watch) => {
  await card(pg).locator(`button.wtile[data-watch="${watch}"]`).click();
  await pg.waitForTimeout(600);
};
// The group's parts: where its name, count and advice are, and its devices' names once opened.
const groupLayout = (summary) =>
  summary.evaluate((s) => {
    const r = (el) => (el ? el.getBoundingClientRect() : null);
    const name = r(s.querySelector(".dn, .n"));
    const note = r(s.querySelector(".gnote"));
    // Its last two words are kept together (a no-break space): read as plain spaces.
    return { name, note, noteText: (s.querySelector(".gnote")?.textContent ?? "").replace(/\u00a0/g, " ") };
  });
const memberNames = (details) =>
  details.evaluate((d) =>
    [...d.querySelectorAll(":scope > ul > li > *")]
      .map((el) => ({ text: el.textContent.trim(), w: el.getBoundingClientRect().width, h: el.getBoundingClientRect().height }))
      .filter((m) => m.text),
  );

for (const lang of ["en", "lt"]) {
  const s = ADVICE[lang];
  for (const width of [1440, 390]) {
    for (const [variant, advice] of [["thread", s.thread], ["network", s.network]]) {
      const pg = await open(variant, lang, width);
      const tag = `${variant} ${lang} ${width}`;
      const summary = att(pg).locator(".dev-list li.grp summary").first();
      check(`${tag}: one group row in Needs attention`, (await att(pg).locator(".dev-list li.grp").count()) === 1);
      const g = await groupLayout(summary);
      check(`${tag}: the advice under the group`, g.noteText === advice, g.noteText);
      check(`${tag}: …on a line of its own, below the name`, !!g.note && !!g.name && g.note.top >= g.name.bottom - 1, JSON.stringify({ name: g.name?.bottom, note: g.note?.top }));
      await summary.click();
      await pg.waitForTimeout(400);
      const members = await memberNames(att(pg).locator(".dev-list li.grp details").first());
      check(`${tag}: its devices listed by name when opened`, members.length >= 3, JSON.stringify(members.map((m) => m.text)));
      check(`${tag}: …names, never a letter column`, members.every((m) => m.w >= 40 && m.h <= 44), JSON.stringify(members.filter((m) => m.w < 40 || m.h > 44)));
      check(`${tag}: nothing wider than the screen`, await noOverflow(pg));
      await openTile(pg, "device_health");
      const dsum = dialog(pg).locator(".grp summary").first();
      const dg = await groupLayout(dsum);
      check(`${tag}: the dialog's group says it too, below the name`, dg.noteText === advice && !!dg.note && !!dg.name && dg.note.top >= dg.name.bottom - 1, dg.noteText);
      check(`${tag}: …the dialog fits the screen`, await noOverflow(pg));
      await pg.close();
    }
    for (const variant of ["matter_down", "matter_back"]) {
      const pg = await open(variant, lang, width);
      const tag = `${variant} ${lang} ${width}`;
      const row = await att(pg).locator("li.na-row").filter({ hasText: s[variant] }).count();
      check(`${tag}: Needs attention says it`, row >= 1);
      check(`${tag}: no Matter device named alone`, (await att(pg).locator(".dev-list li.grp").count()) === 0);
      await openTile(pg, "device_health");
      // The entry's row is its own element (watchfor-entry-row): found by its text.
      check(`${tag}: …and Device health's dialog`, (await dialog(pg).getByText(s[variant]).count()) >= 1);
      check(`${tag}: nothing wider than the screen`, await noOverflow(pg));
      await pg.close();
    }
    for (const variant of ["app_not_started", "app_stopped", "app_two"]) {
      const pg = await open(variant, lang, width);
      const tag = `${variant} ${lang} ${width}`;
      const tile = await card(pg).locator('button.wtile[data-watch="system_health"]').innerText();
      check(`${tag}: System health's tile says it's checking, never OK`, tile.includes(s.checking) && !/\bOK\b|Gerai/.test(tile), tile.replace(/\s+/g, " "));
      await openTile(pg, "system_health");
      const text = await dialog(pg).innerText();
      check(`${tag}: the dialog says what it waits for`, text.includes(s[variant]), text.replace(/\s+/g, " ").slice(0, 300));
      check(`${tag}: …and when WatchFor alerts`, /WatchFor/.test(text) && /\d{1,2}:\d{2}/.test(text));
      check(`${tag}: nothing wider than the screen`, await noOverflow(pg));
      await pg.close();
    }
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exit(failed ? 1 : 0);
