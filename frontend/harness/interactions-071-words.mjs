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

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
