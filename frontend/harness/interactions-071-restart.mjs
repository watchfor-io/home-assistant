// 0.7.1 in a real browser (mock hass): a faster check after a restart. A watch held after a restart counts what is back
// ("Checking after restart · 9 of 12 devices back"), never a fixed time: the hold ends as soon as everything that
// reported before is back. Its tile, Home health's line and its dialog in EN/LT/DE; a watch without a count (System
// health) keeps its time. Every line fits (wraps, never cut) at 1440/1280/768/390.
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
const tileLine = (pg, id) => text(card(pg, 2).locator(`.wtile[data-watch="${id}"] .ws`));

const LANGS = {
  en: {
    devices: "Checking after restart · 9 of 12 devices back",
    sensors: "Checking after restart · 0 of 1 sensor back",
    system: /^Checks again at \d{1,2}:\d{2}$/,
    hold: "checking after restart",
    health: ["Device health: checking after restart · 9 of 12 devices back", "Water leak: checking after restart · 0 of 1 sensor back"],
    dialog: /Home Assistant just restarted\. Device health is judged as soon as the devices that were online before are back \(9 of 12 so far\), at \d{1,2}:\d{2} at the latest\./,
    water: /Home Assistant just restarted\. Water leak is judged as soon as the sensors that reported before are back \(0 of 1 so far\), at \d{1,2}:\d{2} at the latest\./,
  },
  lt: {
    devices: "Tikrinama po paleidimo · grįžo 9 iš 12 prietaisų",
    sensors: "Tikrinama po paleidimo · grįžo 0 iš 1 jutiklio",
    system: /^Vėl tikrins \d{1,2}:\d{2}$/,
    hold: "tikrinama po paleidimo",
    health: ["Prietaisų būklė: tikrinama po paleidimo · grįžo 9 iš 12 prietaisų", "Vandens nuotėkis: tikrinama po paleidimo · grįžo 0 iš 1 jutiklio"],
    dialog: /Home Assistant ką tik paleistas iš naujo\. „Prietaisų būklė“ bus vertinama, kai grįš visi prieš tai veikę prietaisai \(kol kas 9 iš 12\), vėliausiai \d{1,2}:\d{2}\./,
    water: /„Vandens nuotėkis“ bus vertinama, kai grįš visi prieš tai veikę jutikliai \(kol kas 0 iš 1\), vėliausiai \d{1,2}:\d{2}\./,
  },
  de: {
    devices: "Prüfung nach Neustart · 9 von 12 Geräten zurück",
    sensors: "Prüfung nach Neustart · 0 von 1 Sensor zurück",
    system: /^Prüft wieder um \d{1,2}:\d{2}$/,
    hold: "Prüfung nach Neustart",
    health: ["Gerätezustand: Prüfung nach Neustart · 9 von 12 Geräten zurück", "Wasserleck: Prüfung nach Neustart · 0 von 1 Sensor zurück"],
    dialog: /Home Assistant wurde gerade neu gestartet\. Gerätezustand wird bewertet, sobald die Geräte, die vorher online waren, zurück sind \(bisher 9 von 12\), spätestens um \d{1,2}:\d{2}\./,
    water: /Wasserleck wird bewertet, sobald die Sensoren, die vorher gemeldet haben, zurück sind \(bisher 0 von 1\), spätestens um \d{1,2}:\d{2}\./,
  },
};

// ---------------------------------------------------------------- the count, EN/LT/DE
for (const [lang, want] of Object.entries(LANGS)) {
  const pg = await open(`variant=restart-back&lang=${lang}`);
  const dh = await tileLine(pg, "device_health");
  check(`${lang}: Device health's tile counts the devices back (never a fixed time)`, dh === want.devices, dh);
  const water = await tileLine(pg, statusId("water"));
  check(`${lang}: a held watch counts its sensors`, water === want.sensors, water);
  const sys = await tileLine(pg, "system_health");
  check(`${lang}: a watch without a count keeps its time`, want.system.test(sys), sys);
  const hh = await text(card(pg, 0).locator(".kpi").nth(1).locator(".k-sub"));
  // 0.7.3 (owner, variant A1): Home health's line says the state, never names (each watch's count is on its tile).
  check(`${lang}: Home health's line says the state, no names`, hh.includes(want.hold) && !want.health.some((line) => hh.includes(line.split(":")[0])), hh);
  // Its dialog: why, the count, the latest time.
  await card(pg, 2).locator('.wtile[data-watch="device_health"]').first().click();
  await pg.waitForTimeout(400);
  const body = await text(card(pg, 2).locator("watchfor-detail dialog"));
  check(`${lang}: the dialog says it is judged once they are back, the time the latest`, want.dialog.test(body), body.slice(0, 260));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  await card(pg, 2).locator(`.wtile[data-watch="${statusId("water")}"]`).first().click();
  await pg.waitForTimeout(400);
  const waterBody = await text(card(pg, 2).locator("watchfor-detail dialog"));
  check(`${lang}: …for sensors too`, want.water.test(waterBody), waterBody.slice(0, 260));
  await pg.close();
}

// ---------------------------------------------------------------- one rule during the start hold (QA 0.7.1, f1)
// The hero's dot was grey ("checking") while the Home health tile, its header icon and "Needs attention: All clear"
// were green. While Home health is still checking: grey everywhere, "Checking" in Needs attention (never "All clear"),
// WatchFor's monitors as they are; once the hold ends (the next report) green everywhere again.
const CHECKING = { en: "Checking", lt: "Tikrinama", de: "Wird geprüft", nl: "Bezig met controleren", fr: "Vérification", pl: "Sprawdzanie", es: "Comprobando", pt: "A verificar", "pt-BR": "Verificando" };
const CLEAR = { en: "All clear", lt: "Viskas tvarkoje", de: "Alles in Ordnung", nl: "Alles in orde", fr: "Tout va bien", pl: "Wszystko w porządku", es: "Todo en orden", pt: "Tudo em ordem", "pt-BR": "Tudo certo" };
const surfaces = (pg) =>
  pg.evaluate(() => {
    const cards = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
    const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
    const tone = (el) => (el?.className.match(/tone-(\w+)/) ?? [])[1] ?? null;
    const hero = cards[0];
    const kpis = [...hero.querySelectorAll(".kpi")];
    const healthTile = kpis.find((k) => k.querySelector(".k-value") && /Home health|Namų būklė|Gerätezustand|Hausstatus|Gezondheid|Santé|Stan|Salud|Saúde/.test(txt(k))) ?? kpis[1];
    const att = cards.map((c) => c.querySelector(".att-panel")).find(Boolean);
    const healthPanel = cards.flatMap((c) => [...c.querySelectorAll("section.panel")]).find((s) => s.querySelector(".wgrid"));
    // A watch judged OK keeps its own green tile (and its link, "11 batteries · see all"): it is OK. Everything that
    // sums up Home health doesn't.
    const green = (root) => (root ? [...root.querySelectorAll(".tone-success")].filter((el) => !el.closest(".wtile, .wcell")).length + (root.matches(".tone-success") ? 1 : 0) : -1);
    return {
      dot: tone(hero.querySelector(".headline-block")),
      said: hero.querySelector(".pulse")?.getAttribute("aria-label") ?? "",
      hidden: txt(hero.querySelector(".headline .visually-hidden")),
      tile: tone(healthTile),
      tileGreen: green(healthTile),
      header: tone(healthPanel?.querySelector(".ph")),
      healthGreen: green(healthPanel),
      attHeader: tone(att?.querySelector(".ph")),
      attGreen: green(att),
      attText: txt(att),
      checkingLine: txt(att?.querySelector(".att-checking .et")),
      checkingWhy: txt(att?.querySelector(".att-checking .eb")),
      cantLine: txt(att?.querySelector(".att-cant .et")),
      cantWhy: txt(att?.querySelector(".att-cant .eb")),
      headline: txt(hero.querySelector(".headline")).replace(txt(hero.querySelector(".headline .visually-hidden")), "").trim(),
      sub: txt(hero.querySelector(".headline-block .subline")),
      tileValue: txt(healthTile?.querySelector(".k-value")),
      monitorsTile: tone(kpis.find((k) => k.querySelector(".k-value") && /\bup\b|veikia/.test(txt(k)))),
    };
  });
for (const lang of Object.keys(CHECKING)) {
  for (const hold of lang === "en" || lang === "lt" ? ["fresh", "some", "all"] : ["fresh"]) {
    const pg = await open(`variant=allok&hold=${hold}&lang=${lang}`);
    const s = await surfaces(pg);
    const tag = `${lang} hold=${hold}`;
    check(`${tag}: the hero's dot is grey and says "${CHECKING[lang]}"`, s.dot === "neutral" && s.said === CHECKING[lang] && s.hidden.startsWith(CHECKING[lang]), `${s.dot} · ${s.said} · ${s.hidden}`);
    check(`${tag}: the Home health tile is grey, nothing green in it`, s.tile === "neutral" && s.tileGreen === 0, `${s.tile} · ${s.tileGreen}`);
    check(`${tag}: Home health's header is grey, nothing green outside its watches' own tiles`, s.header === "neutral" && s.healthGreen === 0, `${s.header} · ${s.healthGreen}`);
    check(`${tag}: Needs attention is grey, says "${CHECKING[lang]}" with what Home health waits for, never "${CLEAR[lang]}"`, s.attHeader === "neutral" && s.attGreen === 0 && s.checkingLine === CHECKING[lang] && s.checkingWhy.length > 0 && !s.attText.includes(CLEAR[lang]), `${s.attHeader} · ${s.checkingLine} · ${s.checkingWhy.slice(0, 80)}`);
    if (lang === "en") check(`${tag}: WatchFor's monitors aren't held (their real state)`, s.monitorsTile === "success", String(s.monitorsTile));
    if (hold === "fresh" && lang === "en") check(`${tag}: Needs attention says what the tile says`, s.checkingWhy === "3 sensors unavailable", s.checkingWhy);
    if (hold === "fresh" || lang === "en") {
      // The hold ends: the next report judges them, every surface green again, "All clear" back.
      await pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.endHold());
      await pg.waitForTimeout(500);
      const a = await surfaces(pg);
      check(
        `${tag}: after the hold green everywhere, "${CLEAR[lang]}" again`,
        a.dot === "success" && a.tile === "success" && a.header === "success" && a.attHeader === "success" && a.attText.includes(CLEAR[lang]) && !a.checkingLine,
        `${a.dot} · ${a.tile} · ${a.header} · ${a.attHeader} · ${a.attText.slice(0, 60)}`,
      );
    }
    await pg.close();
  }
}
// The host as one of Home health's checks, before its first reading: "checking", grey, never green or "can't read".
for (const lang of ["en", "lt"]) {
  const pg = await open(`variant=allok&host=first&lang=${lang}`);
  const s = await surfaces(pg);
  const hostTile = await text(card(pg, 2).locator(".host-wtile .ws"));
  const hostTone = await card(pg, 2).locator(".host-wtile").first().getAttribute("class");
  check(
    `${lang} host's first reading: grey everywhere, "${CHECKING[lang]}" in Needs attention and on its tile`,
    s.dot === "neutral" && s.tile === "neutral" && s.header === "neutral" && s.healthGreen === 0 && s.attHeader === "neutral" && s.checkingLine === CHECKING[lang] && !s.attText.includes(CLEAR[lang]) && hostTile === CHECKING[lang] && /tone-neutral/.test(hostTone ?? ""),
    `${s.dot} · ${s.tile} · ${s.header} · ${s.attHeader} · ${s.checkingWhy} · tile: ${hostTile}`,
  );
  await pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.endHold());
  await pg.waitForTimeout(500);
  const a = await surfaces(pg);
  check(`${lang} host read: green everywhere, "${CLEAR[lang]}"`, a.dot === "success" && a.tile === "success" && a.header === "success" && a.attText.includes(CLEAR[lang]), `${a.dot} · ${a.tile} · ${a.header} · ${a.attHeader}`);
  await pg.close();
}
// QA 0.7.1 (owner): a host the integration can't read (access refused) counted green in Home health and the hero said
// "All good". It can't check: grey everywhere (a system check, never Safety), "can't read" said, never "All good" or
// "All clear".
const CANT_READ = {
  en: { head: "Home Assistant host: can't read", said: "Can't read", why: "Access refused", allOk: "All OK", degraded: "Degraded" },
  lt: { head: "Home Assistant kompiuteris: nenuskaityta", said: "Nenuskaityta", why: "Prieiga atmesta", allOk: "Viskas gerai", degraded: "Veikia su trikdžiais" },
};
for (const lang of ["en", "lt"]) {
  const w = CANT_READ[lang];
  const pg = await open(`variant=allok&host=denied&lang=${lang}`);
  const s = await surfaces(pg);
  const hostTile = await text(card(pg, 2).locator(".host-wtile .ws"));
  const hostTone = await card(pg, 2).locator(".host-wtile").first().getAttribute("class");
  // 0.7.3 (owner, variant A1): a host that can't be read is a warning: "Degraded", amber, no names (what and why are
  // in Needs attention, below).
  check(`${lang} host can't read: the hero amber, says "${w.degraded}" and no more`, s.dot === "warning" && s.headline === w.degraded && s.sub === "", `${s.dot} · ${s.said} · ${s.headline} · ${s.sub}`);
  check(`${lang} host can't read: the Home health tile and header grey, nothing green, never "${w.allOk}"`, s.tile === "neutral" && s.tileGreen === 0 && s.header === "neutral" && s.healthGreen === 0 && s.tileValue !== w.allOk, `${s.tile} · ${s.tileGreen} · ${s.header} · ${s.healthGreen} · ${s.tileValue}`);
  check(`${lang} host can't read: Needs attention grey, says it, never "${CLEAR[lang]}"`, s.attHeader === "neutral" && s.attGreen === 0 && s.cantLine === w.head && s.cantWhy === w.why && !s.attText.includes(CLEAR[lang]), `${s.attHeader} · ${s.cantLine} · ${s.cantWhy}`);
  check(`${lang} host can't read: its tile in Home health grey, "${w.said}"`, hostTile === w.said && /tone-neutral/.test(hostTone ?? ""), `${hostTile} · ${hostTone}`);
  await pg.close();
}
// …with a real warning beside it: amber leads, the host still never green.
{
  const pg = await open("variant=severity-one&host=denied");
  const s = await surfaces(pg);
  check("host can't read beside a warning: amber leads (hero, Home health, Needs attention)", s.dot === "warning" && s.tile === "warning" && s.attHeader === "warning" && !s.cantLine, `${s.dot} · ${s.tile} · ${s.attHeader}`);
  await pg.close();
}
// The status card: the same rule during the hold (QA 0.7.1, owner): grey "Checking", never a green "All good"; after
// the hold "All good" again.
for (const lang of ["en", "lt"]) {
  const read = async (q) => {
    const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    pg.on("pageerror", (e) => check(`no page errors (status card ${q})`, false, e.message));
    await pg.goto(`${base}?view=states&push=0&lang=${lang}${q}`);
    await pg.waitForFunction(() => window.__wf?.ready === true);
    await pg.waitForTimeout(700);
    const got = await pg.evaluate(() => {
      const r = document.querySelector("watchfor-status-card")?.shadowRoot;
      const sum = r?.querySelector(".summary");
      return { tone: (sum?.className.match(/tone-(\w+)/) ?? [])[1] ?? null, headline: (r?.querySelector(".headline")?.textContent ?? "").replace(/\s+/g, " ").trim() };
    });
    await pg.close();
    return got;
  };
  const held = await read("&hold=all");
  check(`${lang} status card during the hold: grey "${CHECKING[lang]}", never "All good"`, held.tone === "neutral" && held.headline === CHECKING[lang], JSON.stringify(held));
  const after = await read("");
  check(`${lang} status card after the hold: green again`, after.tone === "success" && after.headline !== CHECKING[lang], JSON.stringify(after));
}

// Worse still wins during the hold: a slow site stays amber, Needs attention lists it (no "Checking" line then).
{
  const pg = await open("variant=unavail");
  const s = await surfaces(pg);
  check("hold with a real warning: the hero amber, Home health grey, Needs attention amber with its row", s.dot === "warning" && s.tile === "neutral" && s.attHeader === "warning" && !s.checkingLine && !s.attText.includes("All clear"), `${s.dot} · ${s.tile} · ${s.attHeader}`);
  await pg.close();
}

// ---------------------------------------------------------------- nothing cut off, nothing sticks out
// QA 0.7.1: and the start hold's "Checking" line in Needs attention (the whole list of what is held, hold=all).
const CUT = [".wtile .ws", ".wtile .wn", ".kpi .k-value", ".kpi .k-sub", ".hh-note .hh-title", ".hh-note .hh-sub", ".att-checking .et", ".att-checking .eb", ".headline", ".subline"];
for (const lang of Object.keys(LANGS)) {
  for (const [variant, width] of [1440, 1280, 768, 390].flatMap((w) => ["restart-back", "allok&hold=all", "allok&hold=fresh"].map((v) => [v, w]))) {
    const pg = await open(`variant=${variant}&lang=${lang}`, { width, height: 1000 });
    const found = await pg.evaluate((sels) => {
      const out = [];
      let seen = 0;
      for (const c of document.querySelectorAll("watchfor-panel-card")) {
        for (const el of c.shadowRoot?.querySelectorAll(sels.join(",")) ?? []) {
          if (!el.getBoundingClientRect().width) continue;
          seen++;
          const cs = getComputedStyle(el);
          const clipped = cs.overflow !== "visible" || cs.overflowX !== "visible" || cs.overflowY !== "visible";
          if (cs.textOverflow === "ellipsis" && clipped && el.scrollWidth > el.clientWidth + 1) out.push(`${el.className}: "${el.textContent}" ends in …`);
          else if (clipped && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) out.push(`${el.className}: "${el.textContent}" is clipped`);
          else {
            const r = el.getBoundingClientRect();
            for (let a = el.parentElement; a; a = a.parentElement) {
              const as = getComputedStyle(a);
              if (as.overflow === "visible" && as.overflowX === "visible" && as.overflowY === "visible") continue;
              const ar = a.getBoundingClientRect();
              if (r.bottom > ar.bottom + 1 || r.right > ar.right + 1) {
                out.push(`${el.className}: "${el.textContent}" is cut by ${a.className || a.tagName}`);
                break;
              }
            }
          }
        }
        // Nothing sticks out of its tile.
        for (const tile of c.shadowRoot?.querySelectorAll(".wtile, .kpi") ?? []) {
          const r = tile.getBoundingClientRect();
          if (!r.width) continue;
          for (const el of tile.querySelectorAll("*")) {
            if (el.closest(".visually-hidden")) continue;
            const e = el.getBoundingClientRect();
            if (e.width && (e.right > r.right + 1 || e.left < r.left - 1)) out.push(`${tile.className.split(" ")[0]} › ${el.className || el.tagName} sticks out`);
          }
        }
      }
      return { out, seen };
    }, CUT);
    const dh = await tileLine(pg, "device_health");
    const line = variant === "restart-back" ? dh === LANGS[lang].devices : (await card(pg, 1).locator(".att-checking").count()) === 1;
    check(`fits: ${variant} ${lang}/${width} (${found.seen} lines; Device health: ${dh})`, !found.out.length && found.seen > 0 && line, found.out.slice(0, 3).join("; "));
    await pg.close();
  }
}

// ---------------------------------------------------------------- 0.7.1 QA: words that never disagree
// Every text the cards show, their shadow roots included (and open dialogs).
const allText = (pg) =>
  pg.evaluate(() => {
    const out = [];
    const walk = (root) => {
      for (const el of root.querySelectorAll("*")) {
        if (el.shadowRoot) walk(el.shadowRoot);
      }
      if (root !== document && root.textContent) out.push(root.textContent);
    };
    walk(document);
    return out.join(" ").replace(/\s+/g, " ");
  });

// Nothing to wait for (a fresh install, 0 of 0): "Checking after restart", never "0 of 0", never the far-off time.
const EMPTY = {
  en: { tile: "Checking after restart", hold: "checking after restart", health: "Device health: checking after restart", dialog: /Home Assistant just restarted\. Device health is judged in a moment, at \d{1,2}:\d{2} at the latest\./ },
  lt: { tile: "Tikrinama po paleidimo", hold: "tikrinama po paleidimo", health: "Prietaisų būklė: tikrinama po paleidimo", dialog: /„Prietaisų būklė“ bus vertinama netrukus, vėliausiai \d{1,2}:\d{2}\./ },
  de: { tile: "Prüfung nach Neustart", hold: "Prüfung nach Neustart", health: "Gerätezustand: Prüfung nach Neustart", dialog: /Gerätezustand wird gleich bewertet, spätestens um \d{1,2}:\d{2}\./ },
};
const ZERO = /\b0\s+(of|iš|von)\s+0\b/;
for (const [lang, want] of Object.entries(EMPTY)) {
  const pg = await open(`variant=restart-empty&lang=${lang}`);
  const dh = await tileLine(pg, "device_health");
  check(`${lang}: nothing to wait for: Device health says no count ('${want.tile}')`, dh === want.tile, dh);
  const water = await tileLine(pg, statusId("water"));
  check(`${lang}: …a held watch with 0 of 0 sensors too`, water === want.tile, water);
  const hh = await text(card(pg, 0).locator(".kpi").nth(1).locator(".k-sub"));
  // 0.7.3 (variant A1): the state, no names, no count.
  check(`${lang}: …Home health's line says the state without a count`, hh.includes(want.hold) && !hh.includes(want.health.split(":")[0]) && !/\d+\s+(of|iš|von)\s+\d+/.test(hh), hh);
  await card(pg, 2).locator('.wtile[data-watch="device_health"]').first().click();
  await pg.waitForTimeout(400);
  const body = await text(card(pg, 2).locator("watchfor-detail dialog"));
  check(`${lang}: …its dialog: judged in a moment, the latest time`, want.dialog.test(body), body.slice(0, 260));
  const everything = await allText(pg);
  check(`${lang}: '0 of 0' appears nowhere (cards and dialog)`, !ZERO.test(everything), (everything.match(ZERO) ?? [""])[0]);
  await pg.keyboard.press("Escape");
  await pg.close();
}

// A sensor online without a number ("nan"): "no reading since …", never "offline since".
{
  const NO_READING = /-2 °C when last seen · no reading since \d{1,2}:\d{2}/;
  const pg = await open("variant=cantcheck-nan");
  const tile = card(pg, 2).locator(`button.wtile[data-watch="${statusId("freezer")}"]`);
  const tileText = await text(tile);
  check("nan: the Freezer tile is the alarm: '-2 °C when last seen · no reading since …' (never 'offline')", NO_READING.test(tileText) && !/offline/i.test(tileText), tileText);
  const row = card(pg, 1).locator("li.na-row", { hasText: "Freezer" }).first();
  const rowText = await text(row);
  check("…Needs attention: the same words", NO_READING.test(rowText) && !/offline/i.test(rowText), rowText);
  const sublines = card(pg, 0).locator(".subline");
  const hero = `${await text(card(pg, 0).locator(".headline"))} | ${(await sublines.count()) ? await text(sublines) : ""}`;
  // 0.7.5 (owner): the alarm counted ("Needs attention" with the block's red badge), never named (its words are on
  // its row, above).
  const hv = await heroVsBlock(pg);
  check("…the hero: 'Needs attention' with the block's red badge, no names, nothing under it", hv.same && hv.tone === "error" && hero.endsWith(" | "), `${hero} | ${hv.text}`);
  await tile.click();
  await pg.waitForTimeout(400);
  const dlg = await text(card(pg, 2).locator("watchfor-detail dialog"));
  check("…its dialog: 'Failing · no reading', 'What's wrong · -2 °C when last seen · no reading since …'", /Status\s*Failing · no reading/.test(dlg) && /What's wrong · -2 °C when last seen · no reading since \d{1,2}:\d{2}/.test(dlg) && !/offline/i.test(dlg), dlg.slice(0, 260));
  await pg.keyboard.press("Escape");
  await pg.close();
  const lt = await open("variant=cantcheck-nan&lang=lt");
  const ltTile = await text(card(lt, 2).locator(`button.wtile[data-watch="${statusId("freezer")}"]`));
  check("…lt: 'Paskutinį kartą: -2 °C · be rodmens nuo …' (never 'be ryšio')", /Paskutinį kartą: -2 °C · be rodmens nuo \d{1,2}:\d{2}/.test(ltTile) && !/ryšio/.test(ltTile), ltTile);
  await lt.close();
}

// A sensor seen before, deleted a minute ago (inside the grace): "Not in Home Assistant right now", never "not seen yet".
{
  const pg = await open("variant=cantcheck-notinha");
  const water = await tileLine(pg, statusId("water"));
  check("deleted sensor: 'Not in Home Assistant right now' (never 'Sensors not seen yet')", water === "Not in Home Assistant right now", water);
  const everything = await allText(pg);
  check("…'not seen yet' appears nowhere", !/not seen yet/i.test(everything), "");
  await pg.close();
}

// The Zigbee coordinator back, WatchFor's incident still open: "Back online — closing the incident" (amber), never
// "Online: Zigbee2MQTT Bridge" beside the amber dot.
{
  const pg = await open("variant=zigbee-back");
  // 0.7.5: the words follow the watch's name in one line ("Zigbee coordinator — back online — closing the incident").
  const row = card(pg, 1).locator("li.na-row", { hasText: "Zigbee coordinator" }).first();
  const rowText = await text(row);
  check("coordinator back: Needs attention says 'back online — closing the incident' (amber)", ((await row.getAttribute("class")) ?? "").includes("tone-warning") && /Back online — closing the incident/i.test(rowText) && !/Online: Zigbee2MQTT/.test(rowText), `${await row.getAttribute("class")} | ${rowText}`);
  const tile = card(pg, 2).locator('button.wtile[data-watch="zigbee"]');
  const tileText = await text(tile);
  check("…its tile the same, amber", ((await tile.getAttribute("class")) ?? "").includes("tone-warning") && tileText.includes("Back online — closing the incident"), `${await tile.getAttribute("class")} | ${tileText}`);
  await pg.close();
  const lt = await open("variant=zigbee-back&lang=lt");
  const ltRow = await text(card(lt, 1).locator("li.na-row", { hasText: "Zigbee" }).first());
  check("…lt: 'vėl veikia — incidentas uždaromas'", ltRow.toLocaleLowerCase("lt").includes("vėl veikia — incidentas uždaromas"), ltRow);
  await lt.close();
}

// Any other watch OK again, its incident still open: "OK again — closing the incident" (amber).
{
  const pg = await open("variant=ok-closing");
  const row = card(pg, 1).locator("li.na-row", { hasText: "Water leak" }).first();
  const rowText = await text(row);
  check("OK again: Needs attention says 'OK again — closing the incident' (amber), never '1 watched, all OK'", ((await row.getAttribute("class")) ?? "").includes("tone-warning") && rowText.includes("OK again — closing the incident") && !/all OK/.test(rowText), `${await row.getAttribute("class")} | ${rowText}`);
  const tile = card(pg, 2).locator(`button.wtile[data-watch="${statusId("water")}"]`);
  check("…its tile the same", (await text(tile)).includes("OK again — closing the incident"), await text(tile));
  await pg.close();
  const lt = await open("variant=ok-closing&lang=lt");
  const ltRow = await text(card(lt, 1).locator("li.na-row").first());
  check("…lt: 'vėl gerai — incidentas uždaromas'", ltRow.toLocaleLowerCase("lt").includes("vėl gerai — incidentas uždaromas"), ltRow);
  await lt.close();
}

// A grace (owner rule, one with the start's hold): bad, not alerting yet: grey "checking" naming the check; the hero never
// "All good"; past the grace, still bad: amber as usual.
{
  const GRACE = { en: "Checking Zigbee2MQTT Bridge — offline, waiting 1 min", lt: "Tikrinama: Zigbee2MQTT Bridge – nėra ryšio, laukiama 1 min." };
  const GRACE_WORD = { en: "Checking", lt: "Tikrinama" };
  for (const [lang, words] of Object.entries(GRACE)) {
    const pg = await open(`variant=grace&lang=${lang}`);
    const tile = card(pg, 2).locator('button.wtile[data-watch="zigbee"]');
    const tileText = await text(tile);
    check(`${lang}: grace: the tile is grey and names the check ('${words}')`, ((await tile.getAttribute("class")) ?? "").includes("tone-neutral") && tileText.includes(words), `${await tile.getAttribute("class")} | ${tileText}`);
    const headline = (await text(card(pg, 0).locator(".headline"))).replace(/^[^:]+: /, "");
    const hero = `${headline} | ${(await card(pg, 0).locator(".subline").count()) ? await text(card(pg, 0).locator(".subline")) : ""}`;
    // 0.7.3 (owner, variant A1): not judged yet: a status word, no name, never "All good" (the name is on the tile).
    check(`${lang}: …the hero: '${GRACE_WORD[lang]}', no name, never 'All good'`, headline === GRACE_WORD[lang] && !/All good|Viskas gerai|8 of 9|8 iš 9|Zigbee/.test(hero), hero);
    const dot = (await card(pg, 0).locator(".pulse").first().getAttribute("class")) ?? "";
    check(`${lang}: …its dot: grey, never green`, /\bs-none\b/.test(dot) && !/\bs-ok\b/.test(dot), dot);
    const hh = await text(card(pg, 0).locator(".kpi").nth(1));
    check(`${lang}: …Home health says it too, no name`, hh.toLocaleLowerCase(lang).includes(GRACE_WORD[lang].toLocaleLowerCase(lang)) && !hh.includes("Zigbee"), hh);
    await tile.click();
    await pg.waitForTimeout(400);
    const dlg = await text(card(pg, 2).locator("watchfor-detail dialog"));
    check(`${lang}: …its dialog: when WatchFor alerts`, /\d{1,2}:\d{2}/.test(dlg) && dlg.includes("Zigbee2MQTT Bridge") && dlg.includes("WatchFor"), dlg.slice(0, 260));
    await pg.keyboard.press("Escape");
    await pg.close();
  }
  const over = await open("variant=grace-over");
  const tile = card(over, 2).locator('button.wtile[data-watch="zigbee"]');
  check("…past the grace, still off: amber, no 'checking'", ((await tile.getAttribute("class")) ?? "").includes("tone-warning") && !/Checking/.test(await text(tile)), `${await tile.getAttribute("class")} | ${await text(tile)}`);
  await over.close();
}

// ---------------------------------------------------------------- QA batch 9: held, its incident open
// Device health held after a restart (0 of 5 back), its "Low batteries" incident open. Needs attention and the incident
// row said the integration's English sentence ("Checking: Home Assistant just restarted. Devices back: 0 of 5. …"),
// in LT and DE too. Every row says the tile's words; the incident keeps its own text, the hold a grey line of its own.
const HELD_INC = {
  en: { name: "Device health", words: "Checking after restart · 0 of 5 devices back" },
  lt: { name: "Prietaisų būklė", words: "Tikrinama po paleidimo · grįžo 0 iš 5 prietaisų" },
  de: { name: "Gerätezustand", words: "Prüfung nach Neustart · 0 von 5 Geräten zurück" },
};
for (const [lang, want] of Object.entries(HELD_INC)) {
  const pg = await open(`variant=restart-inc&lang=${lang}`);
  const dh = await tileLine(pg, "device_health");
  check(`${lang}: held, its incident open: the tile's words`, dh === want.words, dh);
  // 0.7.5: one row, the incident's (Device health's "Low batteries" check), with the hold as its grey line.
  const inc = card(pg, 1).locator("li.na-row.inc").filter({ has: pg.locator(".na-src", { hasText: want.name }) });
  const found = (await inc.count()) === 1;
  const title = found ? await text(inc.locator(".na-title")) : "";
  const hold = found && (await inc.locator(".na-held").count()) ? await text(inc.locator(".na-held")) : "";
  check(`${lang}: …Needs attention says the tile's words on its row (grey), never the integration's sentence`, hold === dh, hold || "(none)");
  // Held: nothing judged yet, so never "OK again — closing the incident" (the batteries aren't known to be fine).
  check(`${lang}: …the incident keeps its own words (its check, never 'OK again' while held)`, found && /^(Low batteries|Senkančios baterijos|Schwache Batterien|Mi 10)/.test(title) && !/OK again|vėl gerai|wieder OK/i.test(title), title || "(no row)");
  const holdGrey = found && hold ? await inc.locator(".na-held").first().evaluate((el) => getComputedStyle(el).color === getComputedStyle(el.closest(".na-text").querySelector(".na-src")).color) : false;
  check(`${lang}: …grey as the row's source line`, holdGrey);
  const all = await pg.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot?.textContent ?? "").join(" "));
  check(`${lang}: …the integration's sentence is nowhere on the panel`, !/Devices back:|just restarted/.test(all), (all.match(/.{0,40}(Devices back:|just restarted).{0,40}/) ?? [""])[0]);
  await pg.close();
}

// Every new line fits (wraps, never cut) at 1440/1280/768/390.
for (const q of ["variant=restart-inc&lang=de", "variant=restart-empty&lang=de", "variant=cantcheck-nan", "variant=cantcheck-nan&lang=lt", "variant=cantcheck-notinha&lang=pt", "variant=zigbee-back&lang=de", "variant=grace&lang=de", "variant=ok-closing&lang=pl"]) {
  for (const width of [1440, 1280, 768, 390]) {
    const pg = await open(q, { width, height: 1000 });
    const cut = await pg.evaluate((sels) => {
      const out = [];
      for (const c of document.querySelectorAll("watchfor-panel-card")) {
        for (const el of c.shadowRoot?.querySelectorAll(sels.join(",")) ?? []) {
          if (!el.getBoundingClientRect().width) continue;
          const cs = getComputedStyle(el);
          const clipped = cs.overflow !== "visible" || cs.overflowX !== "visible" || cs.overflowY !== "visible";
          if (clipped && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) out.push(`${el.className}: "${el.textContent}"`);
        }
        for (const tile of c.shadowRoot?.querySelectorAll(".wtile, .kpi") ?? []) {
          const r = tile.getBoundingClientRect();
          if (!r.width) continue;
          for (const el of tile.querySelectorAll("*")) {
            if (el.closest(".visually-hidden")) continue;
            const e = el.getBoundingClientRect();
            if (e.width && (e.right > r.right + 1 || e.left < r.left - 1)) out.push(`${tile.className.split(" ")[0]} › ${el.className || el.tagName} sticks out`);
          }
        }
      }
      return out;
    }, CUT);
    check(`fits: ${q}/${width}`, !cut.length, cut.slice(0, 3).join("; "));
    await pg.close();
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
