// 0.7.1, the owner's rule: everything is understood at the first glance. A good state is green with a check mark and a
// plain word; a bad one names the problem; no data says so in grey words. Never a bare 0, 1 or "—" where a status
// belongs. Every surface (KPI tiles, Home health tiles, Monitors group headers, Servers rows, Certificates & domains,
// the Batteries view, the host and server dialogs, the status card), good / bad / no data, in English, Lithuanian and
// German. And (QA on real HA) every built-in check's and suggested watch's name in the user's language.
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";
import { statusId } from "./real-shapes.js";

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
  await pg.goto(`${base}?push=0&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(900);
  return pg;
};

// Status positions, and the good states that must carry a green check mark.
const STATUS = [".k-value", ".ws", ".gs", ".h-sub", ".b-state .chip", ".c-summary", ".headline", ".fold .label", ".mv", ".row .secondary"];
const GOOD = [".kpi.tone-success .k-value", ".wtile.tone-success .ws", ".gs.tone-success", ".hrow.tone-success .h-sub", ".c-summary.tone-success", ".b-state .chip.tone-success", ".row.tone-success .secondary"];

/** Every status text and good state on the page (through every shadow root). */
const audit = (pg) =>
  pg.evaluate(
    ({ STATUS, GOOD }) => {
      const roots = [];
      const walk = (root) => {
        roots.push(root);
        for (const el of root.querySelectorAll("*")) if (el.shadowRoot) walk(el.shadowRoot);
      };
      walk(document);
      const bad = [];
      let statuses = 0;
      let goods = 0;
      const greenish = (el) => {
        const c = getComputedStyle(el).color.match(/\d+/g)?.map(Number) ?? [0, 0, 0];
        return c[1] > c[0] && c[1] >= c[2];
      };
      for (const root of roots) {
        for (const sel of STATUS) {
          for (const el of root.querySelectorAll(sel)) {
            if (!el.getClientRects().length) continue;
            const text = el.textContent.replace(/\s+/g, " ").trim();
            statuses++;
            // A bare 0, 1 or dash, or a zero count ("0 online").
            // (A dash between words, "Device health — 23 devices offline", is punctuation, not a placeholder.)
            if (/^(0|1|—|–|-)$/.test(text) || /^0\s/.test(text) || /[:·]\s*[—–-]\s*$/.test(text)) bad.push(`${sel}: "${text}"`);
          }
        }
        for (const sel of GOOD) {
          for (const el of root.querySelectorAll(sel)) {
            if (!el.getClientRects().length) continue;
            goods++;
            const mark = el.querySelector("svg.okmark");
            if (!mark) bad.push(`no check mark: ${sel} "${el.textContent.replace(/\s+/g, " ").trim().slice(0, 40)}"`);
            else if (!greenish(mark)) bad.push(`check mark not green: ${sel}`);
          }
        }
        // A filter with nothing in it never shows "0".
        for (const n of root.querySelectorAll(".bat-filter .n")) if (n.textContent.trim() === "0") bad.push("battery filter shows 0");
      }
      return { bad: [...new Set(bad)].slice(0, 8), statuses, goods };
    },
    { STATUS, GOOD },
  );

const SCENES = [
  // [name, query, what to open first]
  ["good", "view=v2&scenario=owner&variant=allok", "batteries"],
  ["bad", "view=v2&scenario=owner", "batteries"],
  ["bad (problems open)", "view=v2&scenario=owner&variant=unack", null],
  ["no data (servers, host's first reading)", "view=v2&scenario=owner&variant=allok&servers=nodata&host=first", "host"],
  ["no data (no home)", "view=v2&scenario=owner&homesoff=1", null],
  ["status card, good", "view=status&scenario=owner&variant=allok", null],
  ["status card, bad", "view=status&scenario=owner", null],
  ["status card, no data", "view=status&scenario=owner&variant=allok&servers=nodata", null],
];
for (const lang of ["en", "lt", "de"]) {
  for (const [name, q, first] of SCENES) {
    const pg = await open(`${q}&lang=${lang}`);
    if (first === "batteries") {
      await pg.locator("watchfor-panel-card").nth(2).locator("button.wlink").click();
      await pg.waitForTimeout(400);
    }
    if (first === "host") {
      await pg.locator("watchfor-panel-card").first().locator("button.host-tile").click();
      await pg.waitForTimeout(600);
    }
    const a = await audit(pg);
    check(`${lang}/${name}: ${a.statuses} statuses in words, ${a.goods} good ones green with a check mark`, !a.bad.length && a.statuses > 3, a.bad.join("; "));
    await pg.close();
  }
}

// The words themselves, as the owner reads them.
{
  const pg = await open("view=v2&scenario=owner&variant=allok");
  const tiles = await pg.locator("watchfor-panel-card").first().locator(".kpi .k-value").allTextContents();
  check("good tiles: Online · All OK · All up · All online · None", tiles.map((x) => x.trim()).join(" · ") === "Online · All OK · All up · All online · None", tiles.join(" · "));
  await pg.close();
  const bad = await open("view=v2&scenario=owner");
  const badTiles = (await bad.locator("watchfor-panel-card").first().locator(".kpi .k-value").allTextContents()).map((x) => x.trim());
  // The owner's Freezer: WatchFor alerts on it as a warning (its incident), so the tiles say "needs attention".
  check("bad tiles name it: '1 needs attention', '1 open' (never a bare '1')", badTiles.includes("1 needs attention") && badTiles.includes("1 open") && !badTiles.some((x) => /^\d+$/.test(x)), badTiles.join(" · "));
  await bad.close();
  // A critical one (a wet leak sensor, its incident critical) says "problem".
  const crit = await open("view=v2&scenario=owner&variant=severity-one-leak");
  const critTiles = (await crit.locator("watchfor-panel-card").first().locator(".kpi .k-value").allTextContents()).map((x) => x.trim());
  check("a critical one names it: '1 problem' (never a bare '1')", critTiles.includes("1 problem") && !critTiles.some((x) => /^\d+$/.test(x)), critTiles.join(" · "));
  await crit.close();
  const none = await open("view=v2&scenario=owner&variant=allok&servers=nodata&host=first");
  const noTiles = (await none.locator("watchfor-panel-card").first().locator(".kpi .k-value").allTextContents()).map((x) => x.trim());
  check("no data: 'No report yet' (Servers, Host), never '0 online' or '—'", noTiles.filter((x) => x === "No report yet").length === 2, noTiles.join(" · "));
  await none.close();
  const lt = await open("view=v2&scenario=owner&variant=allok&lang=lt");
  const ltTiles = (await lt.locator("watchfor-panel-card").first().locator(".kpi .k-value").allTextContents()).map((x) => x.trim());
  check("lt: 'Viskas gerai', 'Visi veikia', 'Visi prisijungę'", ltTiles.includes("Viskas gerai") && ltTiles.includes("Visi veikia") && ltTiles.includes("Visi prisijungę"), ltTiles.join(" · "));
  await lt.close();
}

// 0.7.1 (owner): one source of truth. Home health never says "All OK" while the headline names something under it:
// the hero's word, amber ("1 needs attention · Host: Disk 92% full — over your 90% limit"), also for a host that is only local
// information (not one of the home's checks in WatchFor), and its section header the same colour.
for (const [kind, lang, word, host] of [
  ["disk-local", "en", "1 needs attention", "Host: Disk 92% full — over your 90% limit"],
  ["disk", "en", "1 needs attention", "Host: Disk 92% full — over your 90% limit"],
  ["disk-local", "lt", null, null],
]) {
  const pg = await open(`view=v2&scenario=owner&variant=allok&host=${kind}&lang=${lang}`);
  const top = pg.locator("watchfor-panel-card").first();
  const head = ((await top.locator(".headline").textContent()) ?? "").trim();
  const tile = top.locator(".kpi").nth(1);
  const value = ((await tile.locator(".k-value").textContent()) ?? "").trim();
  const sub = ((await tile.locator(".k-sub").textContent()) ?? "").trim();
  const cls = (await tile.getAttribute("class")) ?? "";
  const sw = lang === "lt" ? "Viskas gerai" : "All OK";
  check(`${lang}/${kind}: the headline names the disk`, /Disk 92%|Diskas|disko|92 %/i.test(head), head);
  check(
    `${lang}/${kind}: Home health says the hero's word in amber, never '${sw}'`,
    value !== sw && (word ? value === word && sub === host : /\d/.test(value)) && cls.includes("tone-warning") && (await tile.locator("svg.okmark").count()) === 0,
    `${value} | ${sub} | ${cls}`,
  );
  const section = await pg.locator("watchfor-panel-card").nth(2).locator(".ph").first().getAttribute("class");
  check(`${lang}/${kind}: …and its section header is amber too`, (section ?? "").includes("tone-warning"), section ?? "");
  await pg.close();
}

// 0.7.1 QA (real HA, Home Assistant in English, the user in Lithuanian): what the card can word itself reads in the
// user's language. A watch whose sensor isn't in Home Assistant right now (its incident still open) and a held alarm
// ("Paskutinį kartą: šlapias", Home Assistant's own state word, never "closed" or "wet").
for (const [lang, notSeen, held, english] of [
  ["lt", "Šiuo metu nėra Home Assistant (1): Freezer thermometer", "paskutinį kartą: šlapias", /Not in Home Assistant right now|when last seen|: wet\b|: closed\b/],
  ["de", "Gerade nicht in Home Assistant (1): Freezer thermometer", "zuletzt: nass", /Not in Home Assistant right now|when last seen|: wet\b/],
  ["en", "Not in Home Assistant right now (1): Freezer thermometer", "wet when last seen", null],
]) {
  const pg = await open(`view=v2&scenario=owner&variant=allok&notseen=1&lang=${lang}`);
  const top = pg.locator("watchfor-panel-card").first();
  const head = ((await top.locator(".headline").textContent()) ?? "").replace(/\s+/g, " ").trim();
  const row = ((await pg.locator("watchfor-panel-card").nth(2).locator(".att-panel li.att-row").first().textContent()) ?? "").replace(/\s+/g, " ").trim();
  check(`${lang}: not in Home Assistant right now, in the user's words (hero and Needs attention)`, head.includes(notSeen) && row.includes(notSeen) && !(english && (english.test(head) || english.test(row))), `${head} | ${row.slice(0, 160)}`);
  // Its dialog says it the same way.
  await pg.locator("watchfor-panel-card").nth(2).locator(`button.wtile[data-watch="${statusId("freezer")}"]`).click();
  await pg.waitForTimeout(500);
  const dlg = ((await pg.locator("watchfor-panel-card").nth(2).locator("watchfor-detail dialog").textContent()) ?? "").replace(/\s+/g, " ");
  check(`${lang}: …and its dialog`, dlg.includes(notSeen), dlg.slice(0, 200));
  await pg.close();
  const hp = await open(`view=v2&scenario=owner&variant=cantcheck-held&lang=${lang}`);
  const hhead = ((await hp.locator("watchfor-panel-card").first().locator(".headline").textContent()) ?? "").replace(/\s+/g, " ").trim();
  const tile = ((await hp.locator("watchfor-panel-card").nth(2).locator(`button.wtile[data-watch="${statusId("water")}"] .ws`).textContent()) ?? "").replace(/\s+/g, " ").trim();
  check(`${lang}: a held alarm in Home Assistant's own word for the user ('${held}')`, hhead.toLowerCase().includes(held) && tile.toLowerCase().includes(held) && !(english && (english.test(hhead) || english.test(tile))), `${hhead} | ${tile}`);
  await hp.close();
}

// 0.7.1 QA (real HA): Home Assistant in English, the user in Lithuanian. Every built-in check and every watch still
// under a suggestion's default name reads in Lithuanian, like the host tile; a watch the person renamed keeps its name.
{
  const LT = {
    alive: "Home Assistant veikia",
    backups: "Atsarginės kopijos",
    device_health: "Prietaisų būklė",
    system_health: "Sistemos būklė",
    [statusId("water")]: "Vandens nuotėkis",
    [statusId("smoke")]: "Dūmų, dujų ar CO aliarmas",
    [statusId("door")]: "Paliktos atviros durys ar langas",
    [statusId("appliance")]: "Prietaisas praneša apie gedimą",
  };
  const EN = ["Backups", "Device health", "System health", "Water leak", "Smoke, gas or CO alarm", "Door or window left open", "Appliance reports a problem", "Zigbee coordinator", "Freezer too warm"];
  for (const renamed of [false, true]) {
    const tag = renamed ? "lt, one renamed" : "lt";
    const pg = await open(`view=v2&scenario=owner&variant=allok&host=ok&lang=lt${renamed ? "&renamed=1" : ""}`);
    const hh = pg.locator("watchfor-panel-card").nth(2);
    const tiles = Object.fromEntries(await hh.locator("button.wtile[data-watch]").evaluateAll((els) => els.map((e) => [e.dataset.watch, e.querySelector(".wn")?.textContent.trim()])));
    const want = { ...LT, ...(renamed ? { [statusId("smoke")]: "Upstairs smoke alarm" } : {}) };
    const wrong = Object.entries(want).filter(([id, name]) => tiles[id] !== name);
    check(`${tag}: every preset tile in Lithuanian${renamed ? ", the renamed one as typed" : ""}`, !wrong.length && Object.keys(tiles).length === Object.keys(want).length, JSON.stringify(tiles));
    check(`${tag}: …beside the host tile's own Lithuanian name`, ((await hh.locator("button.host-wtile .wn").textContent()) ?? "").trim() === "Home Assistant kompiuteris");
    // The Watches dialog: "Your watches" and what can be added, in Lithuanian too (Home Assistant sends English).
    await hh.locator(".pfoot").getByRole("button", { name: "Keisti patikras" }).click();
    await pg.waitForTimeout(500);
    const dlg = hh.locator("watchfor-settings dialog");
    const yours = (await dlg.locator("fieldset", { hasText: "Jūsų patikros" }).locator(".xn").allTextContents()).map((x) => x.trim());
    const wantRows = [...Object.values(want)];
    check(`${tag}: Your watches in Lithuanian${renamed ? ", the renamed one as typed" : ""}`, wantRows.every((n) => yours.includes(n)), yours.join(" | "));
    const add = ((await dlg.locator("fieldset", { hasText: "Rasta jūsų namuose" }).textContent()) ?? "") + ((await dlg.locator("fieldset", { hasText: "Įtaisytosios patikros" }).textContent()) ?? "");
    check(`${tag}: found sensors and built-in checks in Lithuanian`, /Vandens nuotėkis · nuotėkio jutiklių: 3/.test(add) && /Šaldiklis per šiltas · šaldiklio termometrų: 1/.test(add) && /Zigbee koordinatorius/.test(add), add.replace(/\s+/g, " ").slice(0, 300));
    const english = EN.filter((n) => [...Object.values(tiles), ...yours].includes(n) || add.includes(n));
    check(`${tag}: no English preset name left beside the Lithuanian ones`, !english.length, english.join(", "));
    await pg.close();
  }
  // English stays English, German is German (the server's names translated the same way).
  const en = await open("view=v2&scenario=owner&variant=allok&lang=en");
  const enTiles = (await en.locator("watchfor-panel-card").nth(2).locator("button.wtile[data-watch] .wn").allTextContents()).map((x) => x.trim());
  check("en: the names as Home Assistant sends them", ["Backups", "Device health", "System health", "Water leak"].every((n) => enTiles.includes(n)), enTiles.join(" | "));
  await en.close();
  const de = await open("view=v2&scenario=owner&variant=allok&lang=de");
  const deTiles = (await de.locator("watchfor-panel-card").nth(2).locator("button.wtile[data-watch] .wn").allTextContents()).map((x) => x.trim());
  check("de: Gerätezustand, Systemzustand, Wasserleck", ["Gerätezustand", "Systemzustand", "Wasserleck"].every((n) => deTiles.includes(n)), deTiles.join(" | "));
  await de.close();
}

// ---------------------------------------------------------------- QA batch 8 (real HA, a66230b)
const tx = async (loc) => ((await loc.first().textContent()) ?? "").replace(/\s+/g, " ").trim();
// 1–2: names typed by the user stay whole; a certificate monitor with no expiry yet says so everywhere.
for (const [lang, noReport, allUp] of [
  ["en", "No report yet", "Up"],
  ["lt", "Dar nėra duomenų", "Veikia"],
  ["de", "Noch keine Daten", "Online"],
]) {
  const pg = await open(`view=v2&scenario=owner&qa8=1&lang=${lang}`);
  const hero = pg.locator("watchfor-panel-card").first();
  const head = (await hero.locator(".hl").first().textContent() ?? "").replace(/\s+/g, " ").trim();
  if (lang === "en") check("qa8/en: the hero never cuts a name ending in a status word ('qa071 down — Down')", /qa071 down — Down/.test(head) && /qa071 up — Down/.test(head), head);
  const mons = pg.locator("watchfor-panel-card").filter({ has: pg.locator("ul.mgrid") }).first();
  const tile = mons.locator("button.mtile", { hasText: "qa071 cert" });
  const meta = await tx(tile.locator(".mt-meta"));
  check(`qa8/${lang}: the new SSL monitor's tile says '${noReport}', never '0 ms · 100%'`, meta === noReport, meta);
  const certHead = mons.locator(".group").filter({ has: pg.locator("button.mtile", { hasText: "qa071 cert" }) }).locator(".gs");
  check(`qa8/${lang}: its group header reads '✓ ${allUp}' (never a lone lower-case 'up')`, (await tx(certHead)) === allUp && (await certHead.locator("svg.okmark").count()) === 1, await tx(certHead));
  const certs = pg.locator("watchfor-panel-card").filter({ has: pg.locator(".ctable, .empty .et") }).last();
  const row = certs.locator(".crow", { hasText: "qa071 cert" });
  check(`qa8/${lang}: Certificates & domains lists it with '${noReport}', not 'none yet'`, (await row.count()) === 1 && (await tx(row.locator(".badge"))) === noReport && !(await certs.locator(".empty .et").count()), await tx(certs));
  await pg.close();
}
// 3: the host's database under a gigabyte, in words.
for (const [lang, want] of [
  ["en", "database under 1 GB"],
  ["lt", "duomenų bazė mažesnė nei 1 GB"],
  ["de", "Datenbank unter 1 GB"],
]) {
  const pg = await open(`view=v2&scenario=owner&variant=allok&host=smalldb&lang=${lang}`);
  await pg.locator("watchfor-panel-card").first().locator("button.host-tile").click();
  await pg.waitForTimeout(500);
  const foot = (await pg.locator("watchfor-panel-card").first().locator("watchfor-host-dialog dialog .metric .mfoot").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  check(`host/${lang}: '${want}', never '0 GB'`, foot.some((x) => x.includes(want)) && !foot.some((x) => /(^|\s)0 GB/.test(x)), foot.join(" | "));
  await pg.close();
}
// 4: a good server's status carries its check mark; German says Datenträger in the row and the dialog.
for (const lang of ["en", "de"]) {
  const pg = await open(`view=v2&scenario=owner&variant=allok&servers=1&lang=${lang}`);
  const panel = pg.locator("watchfor-panel-card").filter({ has: pg.locator("ul.hlist") }).first();
  const srow = panel.locator("button.hrow").filter({ has: pg.locator(".tone-success, .okmark") }).first();
  const rowText = await tx(srow);
  if (lang === "de") check("de: the Servers row says Datenträger, never Disk", /Datenträger/.test(rowText) && !/\bDisk\b/.test(rowText), rowText);
  await srow.click();
  await pg.waitForTimeout(500);
  const stat = panel.locator("watchfor-detail dialog .stat").first();
  check(`server/${lang}: the dialog's good status has the check mark, as its row`, (await stat.locator("svg.okmark").count()) === 1, await tx(stat));
  if (lang === "de") {
    const dlg = await tx(panel.locator("watchfor-detail dialog"));
    check("de: the server dialog never says Disk", !/\bDisk\b/.test(dlg), dlg.slice(0, 200));
  }
  await pg.close();
}
// 5: Device health's recent incidents: a low battery is an "info" incident, called Info in the user's language (amber).
for (const [lang, word] of [
  ["en", "Info"],
  ["lt", "Informacija"],
  ["de", "Hinweis"],
]) {
  const pg = await open(`view=v2&scenario=owner&lang=${lang}`);
  const hh = pg.locator("watchfor-panel-card").nth(2);
  await hh.locator('button.wtile[data-watch="device_health"]').first().click();
  await pg.waitForTimeout(800);
  const inc = hh.locator("watchfor-detail .winc li.inc").first();
  const sev = inc.locator(".sev");
  check(`devhealth/${lang}: an info incident reads '${word}', amber, never Warning`, (await tx(sev.locator(".visually-hidden"))).startsWith(word) && (await sev.getAttribute("title")) === word && ((await sev.getAttribute("class")) ?? "").includes("tone-warning"), `${await sev.getAttribute("title")}`);
  await pg.close();
}
// 0.7.1 review: a capital at the start of a row or a tile changed a user's own name ("iPhone" → "IPhone"). A sensor
// called "eBike lock": the hero, its Needs attention row, its incident's row and its tile say "eBike lock: open".
for (const lang of ["en", "lt", "de"]) {
  const pg = await open(`view=v2&scenario=owner&variant=door-open&sensor=${encodeURIComponent("eBike lock")}&lang=${lang}`);
  const got = await pg.evaluate(() => {
    const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
    const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
    const all = (sel) => roots.flatMap((r) => [...r.querySelectorAll(sel)]);
    const tile = all(`.wtile[data-watch="${window.__wf.statusId("door")}"]`)[0];
    const name = txt(tile?.querySelector(".wn"));
    const li = all(".att > li").find((x) => txt(x.querySelector(".att-name")) === name);
    return {
      name,
      hero: txt(roots[0].querySelector(".headline")),
      row: txt(li?.querySelector(".att-sum")),
      why: all(".inc-row").filter((r) => txt(r.querySelector(".inc-src")).includes(name)).map((r) => txt(r.querySelector(".inc-why"))),
      tile: txt(tile?.querySelector(".ws")),
    };
  });
  const said = "eBike lock: open";
  check(`names/${lang}: the hero says the sensor's name as written`, got.hero.includes(said), got.hero);
  check(`names/${lang}: …its Needs attention row`, got.row.startsWith(said), got.row);
  check(`names/${lang}: …its incident's row`, got.why.length > 0 && got.why.every((w) => w.startsWith(said)), JSON.stringify(got.why));
  check(`names/${lang}: …its tile`, got.tile.startsWith(said), got.tile);
  check(`names/${lang}: never "EBike"`, !Object.values(got).some((v) => JSON.stringify(v).includes("EBike")));
  await pg.close();
}

// QA 0.7.1 (real HA, e2e shot 070): Backups said only "1 needs attention" everywhere; the integration knew why (its
// item's state code, watches.py). Each code in its own words, the same in the hero, on the Home health tile, in its
// Needs attention row, its incident's row and its own tile (a capital at a line's start). ?backup=<code> is the real
// payload's Backups (fixtures/real/status_after.json) with that code; &backupinc=1 its open incident.
const BACKUP_WORDS = {
  en: { not_set_up: "automatic backups not set up", never: "no backup yet", failed: "last backup failed", too_old: "last backup 3 d ago" },
  lt: { not_set_up: "automatinės atsarginės kopijos neįjungtos", never: "dar nėra nė vienos kopijos", failed: "paskutinė kopija nepavyko", too_old: "paskutinė kopija prieš 3 d." },
  de: { not_set_up: "automatische Backups nicht eingerichtet", never: "noch kein Backup", failed: "letztes Backup fehlgeschlagen", too_old: "letztes Backup vor 3 Tagen" },
};
const COUNT_ONLY = /needs? attention|Reikia dėmesio|zu beachten/i;
const backupSurfaces = (pg) =>
  pg.evaluate(() => {
    const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
    const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
    const all = (sel) => roots.flatMap((r) => [...r.querySelectorAll(sel)]);
    const tile = all('.wtile[data-watch="backups"]')[0];
    const name = txt(tile?.querySelector(".wn"));
    const kpi = [...roots[0].querySelectorAll(".kpi")][1];
    const li = all(".att > li").find((x) => txt(x.querySelector(".att-name")) === name);
    return {
      name,
      hero: txt(roots[0].querySelector(".headline")),
      kpiValue: txt(kpi?.querySelector(".k-value")),
      kpiSub: txt(kpi?.querySelector(".k-sub")),
      row: txt(li?.querySelector(".att-sum")),
      why: all(".inc-row").filter((r) => txt(r.querySelector(".inc-src")).includes(name)).map((r) => txt(r.querySelector(".inc-why"))),
      tile: txt(tile?.querySelector(".ws")),
    };
  });
for (const lang of ["en", "lt", "de"]) {
  for (const [code, words] of Object.entries(BACKUP_WORDS[lang])) {
    const pg = await open(`view=v2&scenario=owner&variant=allok&backup=${code}&backupinc=1&lang=${lang}`);
    const got = await backupSurfaces(pg);
    const upper = words.charAt(0).toLocaleUpperCase(lang) + words.slice(1);
    const line = `${got.name} — ${words}`;
    check(`backup/${lang}/${code}: the hero says why ('${line}')`, !!got.name && got.hero.includes(line), got.hero);
    check(`backup/${lang}/${code}: …the Home health tile the same words`, got.kpiSub === line, `${got.kpiValue} | ${got.kpiSub}`);
    check(`backup/${lang}/${code}: …its Needs attention row`, got.row === upper, got.row);
    check(`backup/${lang}/${code}: …its incident's row`, got.why.length === 1 && got.why[0] === upper, JSON.stringify(got.why));
    check(`backup/${lang}/${code}: …its own tile`, got.tile === upper, got.tile);
    check(`backup/${lang}/${code}: …never only a count ("1 needs attention")`, ![got.hero, got.kpiSub, got.row, ...got.why, got.tile].some((x) => COUNT_ONLY.test(x.replace(/^[^:]*: /, ""))), JSON.stringify(got));
    await pg.close();
  }
}
// The Home health tile under "2 need attention" named only the first ("Backups — 1 needs attention", on two lines):
// now both, by name ("Device health · Backups"), each name whole on its line, at 1440 px.
for (const [lang, two] of [
  ["en", "2 need attention"],
  ["lt", "Reikia dėmesio (2)"],
  ["de", "2 zu beachten"],
]) {
  const pg = await open(`view=v2&scenario=owner&backup=not_set_up&lang=${lang}`);
  const got = await pg.evaluate(() => {
    const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
    const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
    const kpi = [...roots[0].querySelectorAll(".kpi")][1];
    const sub = kpi?.querySelector(".k-sub");
    const lh = sub ? parseFloat(getComputedStyle(sub).lineHeight) : 0;
    const failing = roots.flatMap((r) => [...r.querySelectorAll(".wtile")]).filter((x) => /tone-(warning|error)/.test(x.className)).map((x) => txt(x.querySelector(".wn")));
    return {
      value: txt(kpi?.querySelector(".k-value")),
      sub: txt(sub),
      failing,
      // Each part on one line (never "Device / health"), the line inside the tile (never cut).
      parts: [...(sub?.querySelectorAll(".k-part") ?? [])].map((p) => ({ text: txt(p), lines: Math.round(p.getBoundingClientRect().height / lh) })),
      fits: !!sub && sub.scrollWidth <= sub.clientWidth + 1 && kpi.scrollWidth <= kpi.clientWidth + 1,
    };
  });
  const names = got.sub.split(" · ");
  check(`tile-two/${lang}: '${two}' names both ('${got.sub}')`, got.value === two && names.length === 2 && names.every((n) => got.failing.includes(n)) && new Set(names).size === 2, JSON.stringify(got));
  check(`tile-two/${lang}: …short: their names, no phrase or count`, !/ — /.test(got.sub) && !COUNT_ONLY.test(got.sub), got.sub);
  check(`tile-two/${lang}: …each name whole on its line, nothing cut`, got.parts.length === 2 && got.parts.every((p) => p.lines === 1) && got.fits, JSON.stringify(got.parts));
  await pg.close();
}

// QA 0.7.1 batch 10 (stage): the Zigbee coordinator said "1 needs attention". Its problem row's state code (zigbee.py)
// in words, with since when, the same in the hero, its Needs attention row, its incident's row and its own tile; the
// Home health tile the same words without the time. ?zigbee=<code> is the real watch with the row card_items sends.
// Every code zigbee.py puts on a problem row: the MQTT integration not running, the bridge's sensor gone, ZHA not
// running, ZHA's repair (no time kept) too, never "1 needs attention".
const ZIGBEE_WORDS = {
  en: {
    offline: "Zigbee2MQTT Bridge offline",
    unavailable: "Zigbee2MQTT Bridge: no status from Zigbee2MQTT",
    mqtt_not_loaded: "Zigbee2MQTT Bridge: MQTT integration not running",
    no_entity: "Zigbee2MQTT Bridge: Connection state sensor missing or disabled",
    not_loaded: "ZHA not running",
    repair: "ZHA reports a problem",
    since: "since",
  },
  lt: {
    offline: "Zigbee2MQTT Bridge be ryšio",
    unavailable: "Zigbee2MQTT Bridge: Zigbee2MQTT nepraneša būsenos",
    mqtt_not_loaded: "Zigbee2MQTT Bridge: neveikia MQTT integracija",
    no_entity: "Zigbee2MQTT Bridge: jutiklis „Connection state“ pašalintas ar išjungtas",
    not_loaded: "ZHA neveikia",
    repair: "ZHA praneša apie problemą",
    since: "nuo",
  },
  de: {
    offline: "Zigbee2MQTT Bridge offline",
    unavailable: "Zigbee2MQTT Bridge: kein Status von Zigbee2MQTT",
    mqtt_not_loaded: "Zigbee2MQTT Bridge: MQTT-Integration nicht aktiv",
    no_entity: "Zigbee2MQTT Bridge: Sensor „Connection state“ fehlend oder deaktiviert",
    not_loaded: "ZHA nicht aktiv",
    repair: "ZHA meldet ein Problem",
    since: "seit",
  },
};
const zigbeeSurfaces = (pg) =>
  pg.evaluate(() => {
    const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
    const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
    const all = (sel) => roots.flatMap((r) => [...r.querySelectorAll(sel)]);
    const tile = all('.wtile[data-watch="zigbee"]')[0];
    const name = txt(tile?.querySelector(".wn"));
    const kpi = [...roots[0].querySelectorAll(".kpi")][1];
    const li = all(".att > li").find((x) => txt(x.querySelector(".att-name")) === name);
    return {
      name,
      hero: txt(roots[0].querySelector(".headline")),
      kpiSub: txt(kpi?.querySelector(".k-sub")),
      row: txt(li?.querySelector(".att-sum")),
      rowSince: txt(li?.querySelector(".since")),
      why: all(".inc-row").filter((r) => txt(r.querySelector(".inc-src")).includes(name)).map((r) => txt(r.querySelector(".inc-why"))),
      tile: txt(tile?.querySelector(".ws")),
    };
  });
for (const lang of ["en", "lt", "de"]) {
  for (const code of ["offline", "unavailable", "mqtt_not_loaded", "no_entity", "not_loaded", "repair"]) {
    const pg = await open(`view=v2&scenario=owner&variant=allok&zigbee=${code}&zigbeeinc=1&lang=${lang}`);
    const got = await zigbeeSurfaces(pg);
    const words = ZIGBEE_WORDS[lang][code];
    // A repair keeps no time (zigbee.py): its words alone.
    const timed = code !== "repair";
    // Since when: a time, with its date when that was another day (just after midnight: "since Dec 19, 23:20").
    const long = new RegExp(`^${words.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}${timed ? ` ${ZIGBEE_WORDS[lang].since} (?:\\S+ ){0,2}\\d{1,2}:\\d{2}` : "$"}`);
    const after = got.hero.split(`${got.name} — `)[1]?.replace(/ \([^)]*\)$/, "") ?? "";
    check(`zigbee/${lang}/${code}: the hero says why${timed ? ", with since when" : ""} ('${words}${timed ? ` ${ZIGBEE_WORDS[lang].since} …` : ""}')`, !!got.name && long.test(after), got.hero);
    check(`zigbee/${lang}/${code}: …its incident's row and its own tile: the hero's words`, got.why.length === 1 && got.why[0] === after && got.tile === after, JSON.stringify(got));
    // 0.7.2 QA final: its Needs attention row says them once, its time in the row's own "since" column (never "…
    // offline since 08:18   since 08:18").
    const at = timed ? after.slice(words.length + 1) : "";
    check(
      `zigbee/${lang}/${code}: …its Needs attention row: the hero's words${timed ? `, its time in the row's column ('${at}')` : ""}`,
      timed ? got.row === words && got.rowSince.toLowerCase() === at.toLowerCase() : got.row === after,
      JSON.stringify(got),
    );
    check(`zigbee/${lang}/${code}: …the Home health tile the same words without the time`, got.kpiSub === `${got.name} — ${words}`, got.kpiSub);
    check(`zigbee/${lang}/${code}: …never only a count`, ![after, got.kpiSub, got.row, got.tile].some((x) => COUNT_ONLY.test(x)), JSON.stringify(got));
    await pg.close();
  }
}
// QA 0.7.1 batch 10: the card says the coordinator's status in its own words; the integration's advice (bc8abe5:
// "Settings › Repairs", "is the Zigbee radio plugged in?") stays: one muted line under "What's wrong" in its dialog,
// the reason as the integration wrote it, only when it says more than the words above.
const ADVICE = {
  en: { repair: "ZHA reports a problem (Settings › Repairs)", whats: "What's wrong" },
  lt: { repair: "ZHA praneša apie problemą (Nustatymai › Remontai)", whats: "Kas negerai" },
};
for (const [lang, want] of Object.entries(ADVICE)) {
  for (const code of ["repair", "mqtt_not_loaded"]) {
    const pg = await open(`view=v2&scenario=owner&variant=allok&zigbee=${code}&lang=${lang}`);
    await pg.locator('.wtile[data-watch="zigbee"]').first().click();
    await pg.waitForTimeout(500);
    const got = await pg.locator("watchfor-detail dialog[open]").first().evaluate((dlg) => {
      const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
      const h3 = [...dlg.querySelectorAll("h3")].find((h) => /·/.test(h.textContent ?? ""));
      const note = dlg.querySelector(".note.advice");
      const box = (el) => el?.getBoundingClientRect();
      const rows = dlg.querySelector("ul.items");
      return {
        h3: txt(h3),
        note: note ? txt(note) : null,
        next: note ? note.previousElementSibling === h3 && note.nextElementSibling === rows : false,
        left: note ? [Math.round(box(note).left), Math.round(box(h3).left), Math.round(box(rows).left)] : [],
        muted: note ? getComputedStyle(note).color === getComputedStyle(h3).color && getComputedStyle(note).fontSize === getComputedStyle(h3).fontSize : false,
        fits: note ? note.scrollWidth <= note.clientWidth && box(note).right <= box(dlg).right : false,
      };
    });
    if (code === "repair") {
      check(`advice/${lang}/repair: one muted line under '${want.whats}': the integration's reason ('${want.repair}')`, got.note === want.repair && got.next && got.muted && got.h3.startsWith(want.whats), JSON.stringify(got));
      check(`advice/${lang}/repair: …on the heading's line and the rows', wrapping inside the dialog`, got.left.length === 3 && new Set(got.left).size === 1 && got.fits, JSON.stringify(got));
    } else {
      check(`advice/${lang}/mqtt_not_loaded: no line (its reason only says the status again)`, got.note === null && got.h3.startsWith(want.whats), JSON.stringify(got));
    }
    await pg.close();
  }
}
// QA 0.7.1 batch 10 (stage): the hero said "1 open incidents, not acknowledged" (and "3 open incidents" beside three
// items that each said "(incident open)"). It counts only those it doesn't name: "1 other open incident".
for (const [lang, other] of [
  ["en", "1 other open incident, not acknowledged"],
  ["lt", "dar 1 atviras incidentas, neperimtas"],
  ["de", "1 weiterer offener Vorfall, nicht quittiert"],
]) {
  const subline = async (q) => {
    const pg = await open(`view=v2&scenario=owner&variant=allok&${q}&lang=${lang}`);
    const top = pg.locator("watchfor-panel-card").first();
    const sub = ((await top.locator(".subline").count()) ? ((await top.locator(".subline").textContent()) ?? "") : "").replace(/\s+/g, " ").trim();
    const head = ((await top.locator(".headline").textContent()) ?? "").replace(/\s+/g, " ").trim();
    await pg.close();
    return `${head} | ${sub}`;
  };
  // Two named with their incidents, one more (a warning) on a monitor the dashboard doesn't show.
  const two = await subline("backup=failed&backupinc=1&zigbee=offline&zigbeeinc=1&foreigninc=warning");
  check(`incidents/${lang}: several named, one more not: '${other}'`, two.endsWith(` · ${other}`), two);
  // One named with its incident, one more not.
  const one = await subline("backup=never&backupinc=1&foreigninc=warning");
  check(`incidents/${lang}: one named, one more not: '${other}'`, one.endsWith(other), one);
  // Every incident named in the hero: no count after them (it said "2 open incidents").
  const none = await subline("backup=failed&backupinc=1&zigbee=offline&zigbeeinc=1");
  check(`incidents/${lang}: every one named: no count of open incidents`, !/\b\d+ (other )?open incidents?\b|atvir\S* incident|offene Vorfälle|offener Vorfall/.test(none.split(" | ")[1] ?? ""), none);
}

// QA 0.7.1 batch 10 (owner rule: the dot and the words never contradict). A critical incident nobody is on, on a monitor
// this dashboard doesn't show, turned the dot red while the words named only warnings ("Problem: 2 need attention").
// The hero leads with it as a critical item named ("1 problem: <title> — <why> (incident open)"); the warnings after it
// ("Also needs attention"), never counted again as "1 other open incident".
const LEAD = {
  en: { head: "1 problem: Payments API: Down — HTTP 503 from 3 locations (incident open)", also: "Also needs attention: ", other: "1 other open incident, not acknowledged", said: "Problem" },
  lt: { head: "1 problema: Payments API: Down — HTTP 503 from 3 locations (incidentas atviras)", also: "Taip pat reikia dėmesio: ", other: "dar 1 atviras incidentas, neperimtas", said: "Problema" },
  de: { head: "1 Problem: Payments API: Down – HTTP 503 from 3 locations (Vorfall offen)", also: "Ebenfalls zu beachten: ", other: "1 weiterer offener Vorfall, nicht quittiert", said: "Problem" },
};
for (const [lang, want] of Object.entries(LEAD)) {
  const hero = async (q) => {
    const pg = await open(`view=v2&scenario=owner&${q.includes("variant=") ? "" : "variant=allok&"}${q}&lang=${lang}`);
    const top = pg.locator("watchfor-panel-card").first();
    const flat = (s) => (s ?? "").replace(/\s+/g, " ").trim();
    const said = flat(await top.locator(".headline .visually-hidden").textContent()).replace(/:$/, "");
    const head = flat(await top.locator(".headline").textContent()).slice(said.length + 1).trim();
    const sub = (await top.locator(".subline").count()) ? flat(await top.locator(".subline").textContent()) : "";
    const dot = (await top.locator(".pulse").first().getAttribute("class")) ?? "";
    const block = (await top.locator(".headline-block").getAttribute("class")) ?? "";
    await pg.close();
    return { said, head, sub, red: /\bs-problem\b/.test(dot) && /\btone-error\b/.test(block), dot: `${dot} | ${block}` };
  };
  const one = await hero("backup=failed&backupinc=1&zigbee=offline&zigbeeinc=1&foreigninc=1");
  check(`lead/${lang}: warnings + a critical incident not shown: the dot red`, one.red, one.dot);
  check(`lead/${lang}: …and the headline starts with '${want.head.split(":")[0]}' ('${want.head}')`, one.head === want.head && one.head.startsWith(want.head.split(":")[0]), `${one.said}: ${one.head}`);
  check(`lead/${lang}: …the dot's word says it too ('${want.said}')`, one.said === want.said, one.said);
  check(`lead/${lang}: …the warnings after it ('${want.also}…'), every one with its incident's state`, one.sub.startsWith(want.also) && one.sub.split(" · ").length >= 2, one.sub);
  check(`lead/${lang}: …never counted again ('other open incident')`, !one.sub.includes(want.other) && !/\b\d+ (other )?open incidents?\b|atvir\S* incident|offene Vorfälle|offener Vorfall/.test(one.sub), one.sub);
  // Two critical ones not shown: the newest leads, the older counted.
  const two = await hero("backup=failed&backupinc=1&foreigninc=2");
  check(`lead/${lang}: two critical not shown: the newest leads, the older counted ('${want.other}')`, two.red && two.head === want.head && two.sub.endsWith(` · ${want.other}`), `${two.dot} | ${two.head} | ${two.sub}`);
  // Acknowledged: someone is on it, the dot isn't red because of it; the warnings lead, it is counted after them.
  const acked = await hero("backup=failed&backupinc=1&zigbee=offline&zigbeeinc=1&foreigninc=acked");
  check(`lead/${lang}: acknowledged: amber, the warnings lead, never '1 problem'`, !acked.red && /\bs-warning\b/.test(acked.dot) && !acked.head.startsWith(want.head.split(":")[0]), `${acked.dot} | ${acked.head} | ${acked.sub}`);
  // A shown critical item leads as before, the incident not shown counted after it.
  const shown = await hero("variant=severity-one-leak&foreigninc=1");
  check(`lead/${lang}: a shown critical item still leads ('Water')`, shown.red && shown.head.startsWith(want.head.split(":")[0]) && !shown.head.includes("Payments API"), `${shown.head} | ${shown.sub}`);
}

// QA 0.7.1 (rc, P2-A): the watch's dialog printed the state code on its row ("too_old", "no_entity"), untranslated.
// In the real dialog: every Backups and Zigbee coordinator code, English and Lithuanian, says its words beside the
// row's name (Backups' in the card's language), never a code.
const ROW_WORDS = {
  en: {
    backups: "Backups",
    backup: { not_set_up: "Automatic backups not set up", never: "No backup yet", failed: "Last backup failed", too_old: "Last backup 3 d ago" },
    zigbee: { offline: "Offline since ", unavailable: "No status from Zigbee2MQTT since ", mqtt_not_loaded: "MQTT integration not running since ", no_entity: "Connection state sensor missing or disabled since ", not_loaded: "Not running since ", repair: "Reports a problem" },
  },
  lt: {
    backups: "Atsarginės kopijos",
    backup: { not_set_up: "Automatinės atsarginės kopijos neįjungtos", never: "Dar nėra nė vienos kopijos", failed: "Paskutinė kopija nepavyko", too_old: "Paskutinė kopija prieš 3 d." },
    zigbee: { offline: "Be ryšio nuo ", unavailable: "Zigbee2MQTT nepraneša būsenos nuo ", mqtt_not_loaded: "Neveikia MQTT integracija nuo ", no_entity: "Jutiklis „Connection state“ pašalintas ar išjungtas nuo ", not_loaded: "Neveikia nuo ", repair: "Praneša apie problemą" },
  },
};
const dialogRows = (pg) =>
  pg.locator("watchfor-detail dialog[open]").first().evaluate((dlg) => {
    const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
    return [...dlg.querySelectorAll("ul.items > li")].map((li) => ({ n: txt(li.querySelector(".n")), s: txt(li.querySelector(".s")), all: txt(li) }));
  });
for (const [lang, want] of Object.entries(ROW_WORDS)) {
  for (const [watch, codes] of [["backups", want.backup], ["zigbee", want.zigbee]]) {
    for (const [code, words] of Object.entries(codes)) {
      const q = watch === "backups" ? `backup=${code}` : `zigbee=${code}`;
      const pg = await open(`view=v2&scenario=owner&variant=allok&${q}&lang=${lang}`);
      await pg.locator(`.wtile[data-watch="${watch}"]`).first().click();
      await pg.waitForTimeout(500);
      const rows = await dialogRows(pg);
      const r = rows[0] ?? { n: "", s: "", all: "" };
      const name = watch === "backups" ? want.backups : code === "not_loaded" || code === "repair" ? "ZHA" : "Zigbee2MQTT Bridge";
      // Time or not: the zigbee words before "since" ("… since 22:29"), a repair's exactly; Backups' exactly.
      const says = words.endsWith(" ") ? r.s.startsWith(words) && /\d{1,2}:\d{2}/.test(r.s) : r.s === words;
      check(`rowcode/${lang}/${watch}/${code}: the dialog's row says '${words.trim()}${words.endsWith(" ") ? " …" : ""}' beside '${name}', never the code`, rows.length === 1 && r.n === name && says && r.s.toLowerCase() !== code && !/\b[a-z]+_[a-z_]+\b/.test(r.all), JSON.stringify(rows));
      await pg.close();
    }
  }
}
// P3 (the QA shot): Home Assistant in English, the card in Lithuanian. The integration names Backups' row "Backups"
// (its watch's name, in Home Assistant's language); the tile says "Atsarginės kopijos" and so do its rows, in the
// dialog and in Needs attention (they said "Backups").
{
  const pg = await open("view=v2&scenario=owner&variant=allok&backup=failed&lang=lt&halang=en");
  const tile = ((await pg.locator('.wtile[data-watch="backups"] .wn').first().textContent()) ?? "").trim();
  const names = await pg.locator(".dev-list li").evaluateAll((els) => els.map((li) => (li.querySelector(".dn, button.link")?.textContent ?? "").replace(/\s+/g, " ").trim()));
  await pg.locator('.wtile[data-watch="backups"]').first().click();
  await pg.waitForTimeout(500);
  const rows = await dialogRows(pg);
  check("rowcode/lt+ha en: Backups' row in Needs attention and in its dialog: 'Atsarginės kopijos' as its tile, never 'Backups'", tile === "Atsarginės kopijos" && names.includes("Atsarginės kopijos") && !names.includes("Backups") && rows[0]?.n === "Atsarginės kopijos", JSON.stringify({ tile, names, rows }));
  await pg.close();
}
// P3: a binary low battery says "Low" in Device health's dialog and its Needs attention list, as a numeric one its level.
for (const [lang, low] of [["en", "Low"], ["lt", "Senka"]]) {
  const pg = await open(`view=v2&scenario=owner&variant=allok&binarybattery=1&lang=${lang}`);
  const listed = await pg.locator(".dev-list li").evaluateAll((els) => els.map((li) => [(li.querySelector(".dn, button.link")?.textContent ?? "").trim(), (li.querySelector(".ds")?.textContent ?? "").replace(/\s+/g, " ").trim()]));
  const inList = listed.find(([n]) => n === "Hall door");
  await pg.locator('.wtile[data-watch="device_health"]').first().click();
  await pg.waitForTimeout(500);
  const row = (await dialogRows(pg)).find((r) => r.n === "Hall door");
  check(`battery/${lang}: a binary low battery says '${low}' in the dialog and in Needs attention`, row?.s === low && !!inList && inList[1] === low, JSON.stringify({ row, inList }));
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
