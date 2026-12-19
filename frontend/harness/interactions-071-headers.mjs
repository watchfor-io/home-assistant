// 0.7.1 in a real browser (mock hass): every section's header icon shows the section's state, one rule everywhere —
// red anything critical or down, amber a look needed, green all OK, grey nothing to judge (and 0.7's calm "can't check"
// of a watch that isn't Safety). Read as painted (the computed colour, light and dark), in the hero tiles' colours and
// contrast: a header with a tile above it (Home health, Monitors, Servers, Open incidents) is exactly that tile's icon.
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

// Section (by its header's title) → the hero tile that says the same.
const TILE = { "Home health": "Home health", Monitors: "Monitors", Servers: "Servers", "Open incidents": "Open incidents" };
const read = (pg) =>
  pg.evaluate(() => {
    const out = {};
    const tiles = {};
    for (const card of document.querySelectorAll("watchfor-panel-card")) {
      const root = card.shadowRoot;
      if (!root) continue;
      // The tones as the cards define them (the hero tiles' tokens), resolved in this theme.
      const probe = (tone) => {
        const s = document.createElement("span");
        s.className = `k-icon tone-${tone}`;
        root.append(s);
        const cs = getComputedStyle(s);
        const r = { color: cs.color, bg: cs.backgroundColor };
        s.remove();
        return r;
      };
      out.__tones ??= Object.fromEntries(["success", "warning", "error", "neutral", "work"].map((x) => [x, probe(x)]));
      for (const ph of root.querySelectorAll(".ph")) {
        const icon = ph.querySelector(".ph-icon");
        if (!icon || !ph.getBoundingClientRect().width) continue;
        const title = [...(ph.querySelector("h2")?.childNodes ?? [])].filter((n) => n.nodeType === Node.TEXT_NODE).map((n) => n.textContent).join("").trim();
        const cs = getComputedStyle(icon);
        out[title] = { tone: ph.className.match(/tone-(\w+)/)?.[1] ?? "", color: cs.color, bg: cs.backgroundColor, label: icon.getAttribute("title") ?? "" };
      }
      for (const k of root.querySelectorAll(".kpi")) {
        const cs = getComputedStyle(k.querySelector(".k-icon"));
        tiles[k.querySelector(".k-title")?.textContent?.trim() ?? ""] = { color: cs.color, bg: cs.backgroundColor };
      }
    }
    return { heads: out, tiles };
  });

// [label, query, { section: tone }] — "-" : the section isn't shown.
const CASES = [
  ["all OK", "variant=allok", { "Needs attention": "success", "Home health": "success", Monitors: "success", Servers: "success", "Certificates & domains": "success", "Open incidents": "-" }],
  ["all clear, a certificate in 21 days", "variant=allclear", { "Needs attention": "success", "Home health": "success", Monitors: "success", "Certificates & domains": "warning" }],
  ["a warning (a slow API)", "variant=warn", { "Open incidents": "warning", "Needs attention": "warning", "Home health": "success", Monitors: "warning", Servers: "success" }],
  ["critical (Device health, nobody acknowledged)", "variant=unack", { "Open incidents": "warning", "Needs attention": "error", "Home health": "error", Monitors: "warning", "Certificates & domains": "warning" }],
  ["acknowledged: someone's on it", "", { "Open incidents": "work", "Home health": "error" }],
  ["a server over a limit", "variant=allok&servers=hot", { "Needs attention": "warning", Servers: "warning", Monitors: "success" }],
  ["a server offline", "variant=allok&servers=down", { "Needs attention": "error", Servers: "error" }],
  ["everything paused", "variant=allok&monitors=paused&servers=paused", { Monitors: "neutral", Servers: "neutral", "Needs attention": "success", "Home health": "success" }],
  ["start hold, nothing judged yet", "variant=allok&hold=all", { "Home health": "neutral", "Needs attention": "success" }],
  ["start hold of one, the rest OK", "variant=sysint-start", { "Home health": "success" }],
  ["a watch that can't check (not Safety): calm", "variant=cantcheck-one", { "Home health": "neutral", "Needs attention": "neutral" }],
  ["Safety watches that can't check", "variant=cantcheck", { "Home health": "warning", "Needs attention": "warning" }],
  ["watches over the home's limit", "variant=allok&overlimit=5", { "Home health": "warning" }],
  // QA r8 (real HA): a low battery's incident has severity "info": amber, never red.
  ["a low battery ('info' incident, nobody acknowledged)", "variant=homeinc-lowbattery", { "Open incidents": "warning", "Needs attention": "warning", "Home health": "warning", Monitors: "success" }],
];

for (const theme of ["light", "dark"]) {
  for (const [label, q, want] of CASES) {
    const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
    await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}&theme=${theme}`);
    await pg.waitForFunction(() => window.__wf?.ready === true);
    await pg.waitForTimeout(600);
    const { heads, tiles } = await read(pg);
    const tones = heads.__tones;
    for (const [section, tone] of Object.entries(want)) {
      const h = heads[section];
      if (tone === "-") {
        check(`${theme} · ${label}: ${section} isn't shown`, !h);
        continue;
      }
      // The class, and the colour as painted: the hero tiles' token for that tone, at the tiles' contrast.
      check(
        `${theme} · ${label}: ${section} is ${tone}`,
        !!h && h.tone === tone && h.color === tones[tone].color && h.bg === tones[tone].bg,
        h ? `${h.tone} ${h.color} on ${h.bg} (want ${tones[tone].color} on ${tones[tone].bg})` : "no header",
      );
      // The same as its tile above (same model, same colour).
      const tile = tiles[TILE[section]];
      if (TILE[section] && tile) check(`${theme} · ${label}: …as its tile above`, !!h && h.color === tile.color && h.bg === tile.bg, `${tile.color} on ${tile.bg}`);
    }
    await pg.close();
  }
}

// QA r8 (real HA): the only open incident is a low battery, severity "info". The hero's dot and its words never
// disagree: an amber dot ("Needs attention", never "Problem"), Open incidents and Home health in the same amber, the
// incident's row and its pulse amber. Light and dark, English and Lithuanian.
for (const [theme, lang] of [["light", "en"], ["dark", "lt"]]) {
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check(`no page errors (low battery, ${lang})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=homeinc-lowbattery&theme=${theme}&lang=${lang}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(600);
  const got = await pg.evaluate(() => {
    const [hero, inc] = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
    const dot = hero.querySelector(".headline-block .pulse");
    const tiles = Object.fromEntries([...hero.querySelectorAll(".kpi")].map((k) => [k.querySelector(".k-icon")?.closest(".kpi")?.querySelector(".k-title")?.textContent?.trim(), k.className]));
    const row = inc?.querySelector(".inc-row");
    return {
      dot: dot?.className ?? "",
      label: dot?.getAttribute("aria-label") ?? "",
      sr: hero.querySelector(".headline .visually-hidden")?.textContent ?? "",
      block: hero.querySelector(".headline-block")?.className ?? "",
      headline: hero.querySelector(".headline")?.textContent?.replace(/\s+/g, " ").trim() ?? "",
      tiles,
      row: row?.className ?? "",
      rowPulse: row?.querySelector(".pulse")?.className ?? "",
      rowTitle: row?.querySelector(".inc-title")?.textContent?.trim() ?? "",
    };
  });
  const words = lang === "lt" ? { problem: "Problema", warning: "Reikia dėmesio", inc: "Atviri incidentai", health: "Namų būklė" } : { problem: "Problem", warning: "Needs attention", inc: "Open incidents", health: "Home health" };
  const tag = `low battery (${theme}, ${lang})`;
  check(`${tag}: the hero's dot is amber, not red`, /\bs-warning\b/.test(got.dot) && !/s-problem/.test(got.dot) && /tone-warning/.test(got.block), `${got.dot} | ${got.block}`);
  check(`${tag}: …its words agree ('${words.warning}', never '${words.problem}')`, got.label === words.warning && got.sr.startsWith(words.warning) && !got.sr.startsWith(words.problem), `${got.label} | ${got.sr}`);
  check(`${tag}: …and name it ('Device health … low battery')`, /low battery|senk/i.test(got.headline), got.headline);
  const incTile = got.tiles[words.inc] ?? "";
  check(`${tag}: Open incidents is amber, not red`, /tone-warning/.test(incTile) && !/tone-error/.test(incTile), incTile || JSON.stringify(got.tiles));
  const healthTile = got.tiles[words.health] ?? "";
  check(`${tag}: Home health is amber`, /tone-warning/.test(healthTile), healthTile || JSON.stringify(got.tiles));
  check(`${tag}: the incident's row and its pulse are amber`, got.rowTitle === "Batteries low" && /tone-warning/.test(got.row) && /\bs-warning\b/.test(got.rowPulse), `${got.rowTitle} | ${got.row} | ${got.rowPulse}`);
  await pg.close();
}

// QA r5 (real HA, 1920 wide): 'Low batteries' (info) and 'System health' (warning) both open: both rows amber (never one
// red beside one amber), the hero's dot amber for "2 need attention".
{
  const pg = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  pg.on("pageerror", (e) => check("no page errors (low battery + system health)", false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=homeinc-lowbattery-sys`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(600);
  const got = await pg.evaluate(() => {
    const [hero, inc] = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
    const dot = hero.querySelector(".headline-block .pulse");
    return {
      dot: dot?.className ?? "",
      label: dot?.getAttribute("aria-label") ?? "",
      headline: hero.querySelector(".headline")?.textContent?.replace(/\s+/g, " ").trim() ?? "",
      rows: [...(inc?.querySelectorAll(".inc-row") ?? [])].map((r) => ({ title: r.querySelector(".inc-title")?.textContent?.trim(), cls: r.className, pulse: r.querySelector(".pulse")?.className ?? "" })),
      tile: [...hero.querySelectorAll(".kpi")].find((k) => k.querySelector(".k-title")?.textContent?.trim() === "Open incidents")?.className ?? "",
    };
  });
  check("two open (low battery + system health): both rows amber, their pulses amber", got.rows.length === 2 && got.rows.every((r) => /tone-warning/.test(r.cls) && /\bs-warning\b/.test(r.pulse)), JSON.stringify(got.rows));
  check("…the hero's dot amber for '2 need attention' (never 'Problem')", /\bs-warning\b/.test(got.dot) && got.label === "Needs attention" && /2 need attention/.test(got.headline), `${got.dot} | ${got.label} | ${got.headline}`);
  check("…Open incidents amber", /tone-warning/.test(got.tile) && !/tone-error/.test(got.tile), got.tile);
  await pg.close();
}

// The colour is never the only cue: each state is said in the section too (Needs attention's badge and rows, the
// tiles' words), and Ignored & paused keeps its icon's tooltip.
{
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=warn`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(600);
  const att = pg.locator("watchfor-panel-card").nth(2).locator(".att-panel");
  const badge = att.locator(".ph .count");
  check("amber Needs attention: its badge in the same amber, the row says why", ((await badge.getAttribute("class")) ?? "").includes("tone-warning") && (await att.locator("li.att-row").count()) > 0);
  await pg.close();
  const ps = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await ps.goto(`${base}?view=v2&push=0&scenario=owner&variant=gone050`);
  await ps.waitForFunction(() => window.__wf?.ready === true);
  await ps.waitForTimeout(600);
  const tips = await ps.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].flatMap((c) => [...(c.shadowRoot?.querySelectorAll(".sil-panel .ph-icon, .sil-dlg .ph-icon") ?? [])].map((x) => x.getAttribute("title") ?? "")));
  check("Ignored & paused: grey, its icon keeps its tooltip", tips.length > 0 && tips.every((x) => x.length > 0), JSON.stringify(tips));
  await ps.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} header check(s) failed` : "section headers: every icon says its section's state");
process.exitCode = failed ? 1 : 0;
