// 0.7.1 in a real browser (mock hass): a faster check after a restart. A watch held after a restart counts what is back
// ("Checking after restart · 9 of 12 devices back"), never a fixed time: the hold ends as soon as everything that
// reported before is back. Its tile, Home health's line and its dialog in EN/LT/DE; a watch without a count (System
// health) keeps its time. Every line fits (wraps, never cut) at 1440/1280/768/390.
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
const tileLine = (pg, id) => text(card(pg, 2).locator(`.wtile[data-watch="${id}"] .ws`));

const LANGS = {
  en: {
    devices: "Checking after restart · 9 of 12 devices back",
    sensors: "Checking after restart · 0 of 1 sensor back",
    system: /^Checks again at \d{1,2}:\d{2}$/,
    health: ["Device health: checking after restart · 9 of 12 devices back", "Water leak: checking after restart · 0 of 1 sensor back"],
    dialog: /Home Assistant just restarted\. Device health is judged as soon as the devices that were online before are back \(9 of 12 so far\), at \d{1,2}:\d{2} at the latest\./,
    water: /Home Assistant just restarted\. Water leak is judged as soon as the sensors that reported before are back \(0 of 1 so far\), at \d{1,2}:\d{2} at the latest\./,
  },
  lt: {
    devices: "Tikrinama po paleidimo · grįžo 9 iš 12 prietaisų",
    sensors: "Tikrinama po paleidimo · grįžo 0 iš 1 jutiklio",
    system: /^Vėl tikrins \d{1,2}:\d{2}$/,
    health: ["Prietaisų būklė: tikrinama po paleidimo · grįžo 9 iš 12 prietaisų", "Vandens nuotėkis: tikrinama po paleidimo · grįžo 0 iš 1 jutiklio"],
    dialog: /Home Assistant ką tik paleistas iš naujo\. „Prietaisų būklė“ bus vertinama, kai grįš visi prieš tai veikę prietaisai \(kol kas 9 iš 12\), vėliausiai \d{1,2}:\d{2}\./,
    water: /„Vandens nuotėkis“ bus vertinama, kai grįš visi prieš tai veikę jutikliai \(kol kas 0 iš 1\), vėliausiai \d{1,2}:\d{2}\./,
  },
  de: {
    devices: "Prüfung nach Neustart · 9 von 12 Geräten zurück",
    sensors: "Prüfung nach Neustart · 0 von 1 Sensor zurück",
    system: /^Prüft wieder um \d{1,2}:\d{2}$/,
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
  const water = await tileLine(pg, "watch_water");
  check(`${lang}: a held watch counts its sensors`, water === want.sensors, water);
  const sys = await tileLine(pg, "system_health");
  check(`${lang}: a watch without a count keeps its time`, want.system.test(sys), sys);
  const hh = await text(card(pg, 0).locator(".kpi").nth(1).locator(".k-sub"));
  check(`${lang}: Home health's line names each held watch with its count`, want.health.every((line) => hh.includes(line)), hh);
  // Its dialog: why, the count, the latest time.
  await card(pg, 2).locator('.wtile[data-watch="device_health"]').first().click();
  await pg.waitForTimeout(400);
  const body = await text(card(pg, 2).locator("watchfor-detail dialog"));
  check(`${lang}: the dialog says it is judged once they are back, the time the latest`, want.dialog.test(body), body.slice(0, 260));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  await card(pg, 2).locator('.wtile[data-watch="watch_water"]').first().click();
  await pg.waitForTimeout(400);
  const waterBody = await text(card(pg, 2).locator("watchfor-detail dialog"));
  check(`${lang}: …for sensors too`, want.water.test(waterBody), waterBody.slice(0, 260));
  await pg.close();
}

// ---------------------------------------------------------------- nothing cut off, nothing sticks out
const CUT = [".wtile .ws", ".wtile .wn", ".kpi .k-value", ".kpi .k-sub", ".hh-note .hh-title", ".hh-note .hh-sub"];
for (const lang of Object.keys(LANGS)) {
  for (const width of [1440, 1280, 768, 390]) {
    const pg = await open(`variant=restart-back&lang=${lang}`, { width, height: 1000 });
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
    check(`fits: ${lang}/${width} (${found.seen} lines; Device health: ${dh})`, !found.out.length && found.seen > 0 && dh === LANGS[lang].devices, found.out.slice(0, 3).join("; "));
    await pg.close();
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
