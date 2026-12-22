// 0.7.1 in a real browser (mock hass): every section's header icon shows the section's state, one rule everywhere —
// red anything critical or down, amber a look needed, green all OK, grey nothing to judge (and 0.7's calm "can't check"
// of a watch that isn't Safety). Read as painted (the computed colour, light and dark), in the hero tiles' colours and
// contrast: a header with a tile above it (Home health, Monitors, Servers) is exactly that tile's icon. 0.7.5: the open
// incidents are rows of Needs attention (no Open incidents section of their own; its hero tile stays).
// HEADERS_ONLY=cases,lowbattery,twoamber,cues,words,alertsoff,certs runs only those blocks (QA batch 10).
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";
import { heroVsBlock } from "./hero-075.mjs";
import { statusId } from "./real-shapes.js";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let failed = 0;
const ONLY = (process.env.HEADERS_ONLY || "").split(",").filter(Boolean);
const run = (block) => !ONLY.length || ONLY.includes(block);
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
  ["a warning (a slow API)", "variant=warn", { "Open incidents": "-", "Needs attention": "warning", "Home health": "success", Monitors: "warning", Servers: "success" }],
  // QA 0.7.1: one severity per problem: Device health's incident nobody acknowledged is a warning, so Home health and
  // Needs attention are amber like Open incidents (red before: the mock's watch carries no severity, as before 0.3.1).
  ["Device health, its warning incident nobody acknowledged", "variant=unack", { "Open incidents": "-", "Needs attention": "warning", "Home health": "warning", Monitors: "warning", "Certificates & domains": "warning" }],
  // QA batch 10: the owner scene's problem is Device health (devices offline, low batteries), a warning in WatchFor (its
  // incident is "warning"; the integration sends the watch's severity from WatchFor: devices offline warning, low
  // batteries info, the worst of them). Acknowledged, it stays amber: someone's on it (blue) is the incidents' colour,
  // never a calmer Home health. (It read red while the mock's watch carried no severity, before the real shapes.)
  // 0.7.5: Needs attention (its rows the incidents) amber: an acknowledged incident is a warning there.
  ["acknowledged: someone's on it", "", { "Open incidents": "-", "Needs attention": "warning", "Home health": "warning" }],
  // …and a critical one acknowledged stays red: the leak (Safety, critical in WatchFor) with someone on it.
  ["acknowledged, a critical leak: still red", "variant=severity-one-leak&acked=1", { "Open incidents": "-", "Needs attention": "warning", "Home health": "error" }],
  // QA 0.7.1 (real shapes): red needs a critical problem; a watch of your own WatchFor alerts on as critical.
  ["critical (a watch of your own WatchFor alerts on as critical)", "variant=cantcheck-problem", { "Needs attention": "error", "Home health": "error" }],
  ["a server over a limit", "variant=allok&servers=hot", { "Needs attention": "warning", Servers: "warning", Monitors: "success" }],
  ["a server offline", "variant=allok&servers=down", { "Needs attention": "error", Servers: "error" }],
  ["everything paused", "variant=allok&monitors=paused&servers=paused", { Monitors: "neutral", Servers: "neutral", "Needs attention": "success", "Home health": "success" }],
  // QA 0.7.1 (f1): one rule during the start hold: Home health and Needs attention grey ("checking"), as the hero.
  ["start hold, nothing judged yet", "variant=allok&hold=all", { "Home health": "neutral", "Needs attention": "neutral" }],
  ["start hold of one, the rest OK", "variant=sysint-start", { "Home health": "neutral" }],
  ["a fresh install, sensors not back yet", "variant=allok&hold=fresh", { "Home health": "neutral", "Needs attention": "neutral", Monitors: "success" }],
  // 0.7.2 QA final: amber, Safety or not (WatchFor opens its "sensors gone" incident at once).
  ["a watch that can't check (not Safety): amber too", "variant=cantcheck-one", { "Home health": "warning", "Needs attention": "warning" }],
  ["Safety watches that can't check", "variant=cantcheck", { "Home health": "warning", "Needs attention": "warning" }],
  ["watches over the home's limit", "variant=allok&overlimit=5", { "Home health": "warning" }],
  // QA r8 (real HA): a low battery's incident has severity "info": amber, never red.
  ["a low battery ('info' incident, nobody acknowledged)", "variant=homeinc-lowbattery", { "Open incidents": "-", "Needs attention": "warning", "Home health": "warning", Monitors: "success" }],
  // QA 0.7.1 (real HA): one severity per problem, WatchFor's: the Freezer's stored "Critical" never turns it red.
  ["the Freezer stored as Critical, WatchFor's incident a warning", "variant=severity-one", { "Open incidents": "-", "Needs attention": "warning", "Home health": "warning" }],
  ["…and a Safety watch failing (critical)", "variant=severity-one-leak", { "Open incidents": "-", "Needs attention": "error", "Home health": "error" }],
  // QA batch 10 (stage): an SSL monitor with no expiry yet, down with an open incident: Certificates & domains is red.
  ["an SSL monitor down, no expiry yet", "qa10=1", { "Certificates & domains": "error", Monitors: "error" }],
];

if (run("cases")) for (const theme of ["light", "dark"]) {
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
// incident's row and its pulse amber. Light and dark, English and Lithuanian. 0.7.5 (owner): a low battery goes in the
// digest: its row is a problem's (no incident's buttons), amber, its pill amber.
if (run("lowbattery")) for (const [theme, lang] of [["light", "en"], ["dark", "lt"]]) {
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check(`no page errors (low battery, ${lang})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=homeinc-lowbattery&theme=${theme}&lang=${lang}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(600);
  const got = await pg.evaluate(() => {
    const [hero, inc] = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
    const dot = hero.querySelector(".headline-block .pulse");
    const tiles = Object.fromEntries([...hero.querySelectorAll(".kpi")].map((k) => [k.querySelector(".k-icon")?.closest(".kpi")?.querySelector(".k-title")?.textContent?.trim(), k.className]));
    const row = inc?.querySelector(".na-panel li.na-row");
    return {
      dot: dot?.className ?? "",
      label: dot?.getAttribute("aria-label") ?? "",
      sr: hero.querySelector(".headline .visually-hidden")?.textContent ?? "",
      block: hero.querySelector(".headline-block")?.className ?? "",
      headline: hero.querySelector(".headline")?.textContent?.replace(/\s+/g, " ").trim() ?? "",
      tiles,
      row: row?.className ?? "",
      rowPill: row?.querySelector(".na-ctx .pill")?.className ?? "",
      rowButtons: row ? [...row.querySelectorAll(".na-acts button")].map((b) => b.textContent.trim()).filter(Boolean) : [],
      rowTitle: row?.querySelector(".na-title")?.textContent?.replace(/\s+/g, " ").trim() ?? "",
    };
  });
  const words = lang === "lt" ? { problem: "Problema", warning: "Reikia dėmesio", inc: "Atviri incidentai", health: "Namų būklė", degraded: "Veikia su trikdžiais" } : { problem: "Problem", warning: "Needs attention", inc: "Open incidents", health: "Home health", degraded: "Degraded" };
  const tag = `low battery (${theme}, ${lang})`;
  check(`${tag}: the hero's dot is amber, not red`, /\bs-warning\b/.test(got.dot) && !/s-problem/.test(got.dot) && /tone-warning/.test(got.block), `${got.dot} | ${got.block}`);
  check(`${tag}: …its words agree ('${words.warning}', never '${words.problem}')`, got.label === words.warning && got.sr.startsWith(words.warning) && !got.sr.startsWith(words.problem), `${got.label} | ${got.sr}`);
  // 0.7.5 (owner): "Needs attention" with the block's badge (amber), no names; Needs attention names it.
  const hv = await heroVsBlock(pg);
  check(`${tag}: …and say '${words.warning}' with the block's amber badge, no names`, hv.same && hv.tone === "warning" && !/low battery|senk|Device health|Prietaisų/i.test(got.headline), hv.text);
  const incTile = got.tiles[words.inc] ?? "";
  // 0.7.5 (owner): a low battery's "info" incident goes in the digest, no alert: the Open incidents tile counts none.
  check(`${tag}: Open incidents counts no alert (the digest's), never red`, /tone-success/.test(incTile) && !/tone-error/.test(incTile), incTile || JSON.stringify(got.tiles));
  const healthTile = got.tiles[words.health] ?? "";
  check(`${tag}: Home health is amber`, /tone-warning/.test(healthTile), healthTile || JSON.stringify(got.tiles));
  const lowTitle = lang === "lt" ? "Kitchen motion sensor baterija senka · 4 %" : "Kitchen motion sensor battery low · 4 %";
  check(`${tag}: its row and its pill are amber, never red`, got.rowTitle === lowTitle && /tone-warning/.test(got.row) && !/tone-error/.test(got.row) && /tone-warning/.test(got.rowPill) && !/tone-error/.test(got.rowPill), `${got.rowTitle} | ${got.row} | ${got.rowPill}`);
  check(`${tag}: …a problem's row (the digest): no Acknowledge or Resolve`, /\bprob\b/.test(got.row) && got.rowButtons.length === 0, `${got.row} | ${got.rowButtons.join(", ")}`);
  await pg.close();
}

// QA r5 (real HA, 1920 wide): 'Low batteries' (info) and 'System health' (warning) both open: both rows amber (never one
// red beside one amber), the hero's dot amber for "2 need attention".
if (run("twoamber")) {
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
      rows: [...(inc?.querySelectorAll(".na-panel li.na-row") ?? [])].map((r) => ({ title: r.querySelector(".na-title")?.textContent?.replace(/\s+/g, " ").trim(), cls: r.className, pill: r.querySelector(".na-ctx .pill")?.className ?? "" })),
      tile: [...hero.querySelectorAll(".kpi")].find((k) => k.querySelector(".k-title")?.textContent?.trim() === "Open incidents")?.className ?? "",
    };
  });
  check("two open (low battery + system health): both rows amber, their pills amber", got.rows.length === 2 && got.rows.every((r) => /tone-warning/.test(r.cls) && /tone-warning/.test(r.pill) && !/tone-error/.test(r.cls + r.pill)), JSON.stringify(got.rows));
  const hv = await heroVsBlock(pg);
  check("…the hero's dot amber for 'Needs attention' and the block's amber badge (never 'Problem')", /\bs-warning\b/.test(got.dot) && got.label === "Needs attention" && hv.same && hv.tone === "warning", `${got.dot} | ${got.label} | ${hv.text}`);
  check("…Open incidents amber", /tone-warning/.test(got.tile) && !/tone-error/.test(got.tile), got.tile);
  await pg.close();
}

// The colour is never the only cue: each state is said in the section too (Needs attention's badge and rows, the
// tiles' words), and Ignored & paused keeps its icon's tooltip.
if (run("cues")) {
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=warn`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(600);
  const att = pg.locator("watchfor-panel-card").nth(1).locator(".na-panel");
  const badge = att.locator(".ph .count");
  check("amber Needs attention: its badge in the same amber, the row says why", ((await badge.getAttribute("class")) ?? "").includes("tone-warning") && (await att.locator("li.na-row").count()) > 0);
  await pg.close();
  const ps = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await ps.goto(`${base}?view=v2&push=0&scenario=owner&variant=gone050`);
  await ps.waitForFunction(() => window.__wf?.ready === true);
  await ps.waitForTimeout(600);
  const tips = await ps.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].flatMap((c) => [...(c.shadowRoot?.querySelectorAll(".sil-panel .ph-icon, .sil-dlg .ph-icon") ?? [])].map((x) => x.getAttribute("title") ?? "")));
  check("Ignored & paused: grey, its icon keeps its tooltip", tips.length > 0 && tips.every((x) => x.length > 0), JSON.stringify(tips));
  await ps.close();
}

// ---------------------------------------------------------------- the hero's words: each thing once, with its reason
// QA 0.7.1 (real HA): "1 problem: Door or window left open — 1 problem (incident open)": a watch of your own (as the
// integration sends it, with WatchFor's incident on its check) names what its sensor says. And "Also needs attention:
// qa-ha071-host — Online" for a server listed for its CPU: each entry with its reason, as its own row says it.
if (run("words")) {
  const hero = (pg) =>
    pg.evaluate(() => {
      const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
      const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
      const head = roots[0].querySelector(".headline");
      const vh = txt(head?.querySelector(".visually-hidden"));
      const rows = roots.flatMap((r) => [...r.querySelectorAll(".na-panel .na > li")]).map((li) => txt(li));
      const tile = [...roots[0].querySelectorAll(".kpi")].map((k) => txt(k)).find((x) => x.startsWith("Home health")) ?? "";
      // 0.7.5: what happened, after the thing on an incident's row ("<watch> — <what happened>").
      const why = roots.flatMap((r) => [...r.querySelectorAll("li.na-row.inc")]).map((x) => txt(x.querySelector(".na-status")) || txt(x.querySelector(".na-title")));
      const sub = roots[0].querySelector(".subline");
      return { text: txt(head).slice(vh.length).trim(), sub: sub ? txt(sub) : "", rows, tile, why };
    });
  for (const variant of ["door-open", "door-open-acked", "door-open-two"]) {
    const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=${variant}&servers=cpu`);
    await pg.waitForFunction(() => window.__wf?.ready === true);
    await pg.waitForTimeout(700);
    const h = await hero(pg);
    const reason = variant === "door-open-two" ? "Hall door Contact: open · Back door Contact: open" : "Hall door Contact: open";
    // A Safety watch: WatchFor's severity is critical, acknowledged or not (someone's on it).
    const acked = variant === "door-open-acked";
    // 0.7.5 (owner): the hero says "Needs attention" with the block's badge (red while nobody is on the Safety watch,
    // amber once acknowledged), never names it; the Home health tile counts; the rows and the incident say what.
    const hv = await heroVsBlock(pg);
    check(`${variant}: the hero 'Needs attention' with the block's badge, nothing under it (acked: ${acked})`, hv.same && hv.tone === (acked ? "warning" : "error") && h.sub === "", `${hv.text} | ${h.sub}`);
    check(`${variant}: the Home health tile counts, never names`, !h.tile.includes(reason) && !h.tile.includes("Door or window") && (h.tile.match(/1 problem/g) ?? []).length <= 1, h.tile);
    check(`${variant}: the incident's row says what`, h.why.includes(reason), JSON.stringify(h.why));
    const row = h.rows.find((r) => r.startsWith("edge-eu-1")) ?? "";
    check(`${variant}: the server's row says its reason ("CPU 97%"), never "Online"`, row.includes("CPU 97%") && !row.includes("Online"), `row: ${row}`);
    await pg.close();
  }
  // QA 0.7.1 batch 9 (real HA, owner rule): the door held, its sensor offline. One phrase: the Home health tile says the
  // hero's words trimmed ("Door or window left open — closed when last seen · offline"), never other ones ("…: 1
  // offline"); its Needs attention row, its incident's row and its own tile the hero's words. English, Lithuanian, German.
  for (const [lang, offline, since] of [
    ["en", "offline", "since"],
    ["lt", "be ryšio", "nuo"],
    ["de", "offline", "seit"],
  ]) {
    const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    pg.on("pageerror", (e) => check(`no page errors (door-held ${lang})`, false, e.message));
    await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=door-held&lang=${lang}`);
    await pg.waitForFunction(() => window.__wf?.ready === true);
    await pg.waitForTimeout(700);
    const h = await hero(pg);
    const got = await pg.evaluate(() => {
      const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
      const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
      const all = (sel) => roots.flatMap((r) => [...r.querySelectorAll(sel)]);
      // A watch of your own: the status knows it as "watch_<id>" (the integration's key).
      const name = txt(all(`.wtile[data-watch="${window.__wf.statusId("door")}"] .wn`)[0]);
      // 0.7.5: its incident's row is its Needs attention row (one row: the watch, then what is wrong).
      const li = all(".na > li").find((x) => txt(x.querySelector(".na-thing")) === name);
      return {
        name,
        sub: all(".kpi .k-sub").map((x) => txt(x)).find((x) => !!name && x.startsWith(name)) ?? "",
        row: txt(li?.querySelector(".na-status")),
        why: all("li.na-row.inc").filter((r) => txt(r.querySelector(".na-thing")) === name).map((r) => txt(r.querySelector(".na-status"))),
        tile: txt(all(`.wtile[data-watch="${window.__wf.statusId("door")}"] .ws`)[0]),
      };
    });
    // The phrase after the name and its dash (German's headline has its own "–"), without "(incident open)".
    const after = (text) => {
      const at = got.name ? text.indexOf(got.name) : -1;
      const rest = at < 0 ? "" : text.slice(at + got.name.length);
      return /^ [—–] /.test(rest) ? rest.slice(3).replace(/ \([^)]*\)$/, "") : "";
    };
    // 0.7.5 (owner): the hero says "Needs attention" and a count, the Home health tile counts; the watch's own tile is
    // the reference for its words.
    const heroWhat = got.tile;
    const hp = heroWhat.split(" · ");
    check(`${lang}: door held: the hero and the Home health tile name nothing (never "1 offline")`, !h.text.includes(got.name) && !got.sub && !/\b1 (offline|be ryšio)\b/.test(h.tile), `${h.text} | ${h.tile}`);
    check(`${lang}: …its tile keeps the time ('${offline} ${since} …')`, new RegExp(`^${offline} ${since} \\d{1,2}:\\d{2}`).test(hp[1] ?? ""), heroWhat);
    // A row or a tile starts its own line with a capital; the hero has the phrase mid-sentence: the same words.
    const same = (a) => !!a && !!heroWhat && `${a.charAt(0).toLocaleLowerCase()}${a.slice(1)}` === `${heroWhat.charAt(0).toLocaleLowerCase()}${heroWhat.slice(1)}`;
    check(`${lang}: …its Needs attention row and its incident's row: its tile's words`, same(got.row) && got.why.some(same), JSON.stringify({ heroWhat, ...got }));
    await pg.close();
  }
  // One severity per problem (QA 0.7.1, real HA): the hero, the Home health tile, the Freezer's tile, its Needs attention
  // row, its incident's row and the Open incidents tile all amber; a Safety watch red.
  for (const [variant, want] of [
    ["severity-one", { hero: "warning", freezer: "warning", leak: "success", health: "warning", incidents: "warning" }],
    ["severity-one-leak", { hero: "error", freezer: "warning", leak: "error", health: "error", incidents: "error" }],
  ]) {
    const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=${variant}`);
    await pg.waitForFunction(() => window.__wf?.ready === true);
    await pg.waitForTimeout(700);
    const got = await pg.evaluate(() => {
      const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
      const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
      const tone = (el) => (el?.className.match(/tone-(\w+)/) ?? [])[1] ?? null;
      const all = (sel) => roots.flatMap((r) => [...r.querySelectorAll(sel)]);
      const kpi = (name) => tone([...roots[0].querySelectorAll(".kpi")].find((k) => txt(k).startsWith(name)));
      const by = (sel, name) => tone(all(sel).find((x) => txt(x).includes(name)));
      return {
        hero: tone(roots[0].querySelector(".headline-block")),
        health: kpi("Home health"),
        incidents: kpi("Open incidents"),
        freezer: by(".wtile", "Freezer too warm"),
        leak: by(".wtile", "Water leak"),
        freezerRow: by(".na > li", "Freezer too warm"),
        freezerInc: by("li.na-row.inc", "Freezer too warm"),
      };
    });
    // QA 0.7.1 (owner): its own words, never another severity's: the Freezer (a warning) never "1 problem" on its Needs
    // attention row and its Home health tile.
    const said = await pg.evaluate(() => {
      const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
      const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
      const all = (sel) => roots.flatMap((r) => [...r.querySelectorAll(sel)]);
      const tile = (id) => txt(all(`.wtile[data-watch="${id}"] .ws`)[0]);
      const row = (name) => txt(all(".na > li").find((x) => txt(x).startsWith(name)));
      return { freezerTile: tile(window.__wf.statusId("freezer")), freezerRow: row("Freezer too warm"), leakTile: tile(window.__wf.statusId("water")), leakRow: row("Water leak") };
    });
    // QA 0.7.1 batch 9 (one phrase): a watch of your own says what its sensor says on its row and tile, as the hero
    // does ("Freezer thermometer: -5 °C"), never a count in another severity's word ("1 problem" beside amber).
    check(
      `${variant}: the Freezer (a warning) says its sensor's words on its row and tile, never "1 problem"`,
      said.freezerTile === "Freezer thermometer: -5 °C" && said.freezerRow.includes("Freezer thermometer: -5 °C") && !/1 problem/.test(said.freezerTile + said.freezerRow),
      JSON.stringify(said),
    );
    if (variant.endsWith("leak")) check(`${variant}: the Safety watch (critical) says its sensor's words, as the hero`, said.leakTile === "Bathroom leak sensor: wet" && said.leakRow.includes("Bathroom leak sensor: wet") && !/needs attention/.test(said.leakTile + said.leakRow), JSON.stringify(said));
    if (variant === "severity-one") {
      // Two warnings (the Freezer, a server over its CPU limit): "2 need attention", each with its reason underneath.
      await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=${variant}&servers=cpu`);
      await pg.waitForFunction(() => window.__wf?.ready === true);
      await pg.waitForTimeout(700);
      const h = await hero(pg);
      const hv = await heroVsBlock(pg);
      check("severity-one + a hot server: 'Needs attention' with the block's amber badge (0.7.5), the reasons on their rows", hv.same && hv.tone === "warning" && h.sub === "" && h.rows.some((r) => r.includes("Freezer thermometer: -5 °C")) && h.rows.some((r) => r.includes("CPU 97%")), `${h.text} | ${h.sub}`);
    }
    check(
      `${variant}: one severity per problem (the Freezer amber everywhere${variant.endsWith("leak") ? ", the Safety watch red" : ""})`,
      got.hero === want.hero && got.health === want.health && got.incidents === want.incidents && got.freezer === want.freezer && got.leak === want.leak && got.freezerRow === "warning" && got.freezerInc === "warning",
      JSON.stringify(got),
    );
    await pg.close();
  }

  // LT: the same, in its words.
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=allok&servers=cpu&lang=lt`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  const lt = await hero(pg);
  const ltv = await heroVsBlock(pg);
  check("lt: a server alone: the hero 'Reikia dėmesio' with the block's amber badge (0.7.5), its CPU on its row", ltv.same && ltv.words === "Reikia dėmesio" && ltv.tone === "warning" && lt.rows.some((r) => /CPU 97\s?%/.test(r)), `${ltv.text} | ${lt.rows.join(" / ")}`);
  await pg.close();
}

// 0.7.1 (coordinator): a check turned off in WatchFor (Alerting) keeps its real colour (a wet leak stays red) and says
// so where it shows its problem: its Needs attention row, its Home health tile and its details dialog, neutral, with
// "Turn on in WatchFor" (the home's Alerting page) for administrators only. English and Lithuanian; no note on a watch
// that is fine.
if (run("alertsoff")) for (const [lang, admin] of [
  ["en", true],
  ["lt", true],
  ["en", false],
]) {
  const words = lang === "lt" ? { note: "WatchFor įspėjimai išjungti", turnOn: "Įjungti WatchFor" } : { note: "Alerts off in WatchFor", turnOn: "Turn on in WatchFor" };
  const url = "https://watchfor.io/dashboard/organization/homes/home-1?tab=alerting";
  const tag = `alerts off (${lang}, ${admin ? "admin" : "not admin"})`;
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check(`no page errors (${tag})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=allok&alertsoff=1&lang=${lang}${admin ? "" : "&admin=0"}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  const got = await pg.evaluate(() => {
    const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
    const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
    const tone = (el) => (el?.className.match(/tone-(\w+)/) ?? [])[1] ?? null;
    const all = (sel) => roots.flatMap((r) => [...r.querySelectorAll(sel)]);
    // A watch of your own: "watch_<id>" in the status (the integration's key).
    const tile = all(`.wtile[data-watch="${window.__wf.statusId("water")}"]`)[0];
    const okTile = all(".wtile.tone-success .ws")[0];
    const row = all(".na > li").find((li) => li.querySelector(".alerts-off"));
    const note = row?.querySelector(".alerts-off");
    return {
      tileTone: tone(tile),
      tileNote: txt(tile?.querySelector(".woff")),
      tileNoteColor: tile?.querySelector(".woff") ? getComputedStyle(tile.querySelector(".woff")).color : null,
      calmColor: okTile ? getComputedStyle(okTile).color : null,
      rowTone: tone(row),
      rowNote: txt(note?.querySelector(".hh-title")),
      rowNeutral: !!note?.classList.contains("tone-neutral"),
      rowLink: note?.querySelector("a")?.getAttribute("href") ?? null,
      rowLinkText: txt(note?.querySelector("a")),
      rows: all(".alerts-off").length,
      others: all(".wtile .woff").filter((x) => x.closest(".wtile")?.getAttribute("data-watch") !== window.__wf.statusId("water")).length,
    };
  });
  check(`${tag}: the leak's tile stays red and says it, neutral`, got.tileTone === "error" && got.tileNote.endsWith(words.note) && !!got.calmColor && got.tileNoteColor === got.calmColor, JSON.stringify(got));
  check(`${tag}: its Needs attention row stays red, with the neutral note`, got.rowTone === "error" && got.rowNote === words.note && got.rowNeutral, JSON.stringify(got));
  check(
    `${tag}: ${admin ? "'Turn on in WatchFor' opens the home's Alerting page" : "no link for a user who isn't an administrator"}`,
    admin ? got.rowLink === url && got.rowLinkText === words.turnOn : got.rowLink === null,
    `${got.rowLink} | ${got.rowLinkText}`,
  );
  check(`${tag}: no note on a watch that is fine`, got.others === 0 && got.rows >= 1, JSON.stringify(got));
  // Its details dialog: the note under "What's wrong", the same link (administrators only).
  await pg.locator(`.wtile[data-watch="${statusId("water")}"]`).first().click();
  await pg.waitForTimeout(500);
  const dlg = await pg.evaluate(() => {
    const txt = (el) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
    const detail = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot?.querySelector("watchfor-detail")).find((d) => d?.shadowRoot?.querySelector("dialog[open]"));
    const note = detail?.shadowRoot?.querySelector("dialog[open] .alerts-off");
    return { note: txt(note?.querySelector("span")), link: note?.querySelector("a")?.getAttribute("href") ?? null, linkText: txt(note?.querySelector("a")) };
  });
  check(
    `${tag}: the details dialog says it ${admin ? "with the link" : "without a link"}`,
    dlg.note === words.note && (admin ? dlg.link === url && dlg.linkText === words.turnOn : dlg.link === null),
    JSON.stringify(dlg),
  );
  await pg.close();
}

// QA batch 10 (stage): "✓ 1 certificate · none expires within 30 days" while a second SSL monitor, no expiry yet, was
// down with an open incident. As the stage sent it (&qa10=1, the monitors in the real payload's shape): the header
// leads with "1 down", red, no check mark; that monitor's row says Down in red; the dated one still reads. &qa8=1: one
// SSL monitor with no expiry yet and up: "No report yet", grey, no check mark (as batch 8). EN light, LT dark; 1440, 390.
const CERTS = {
  en: { down: /^1 down · 1 certificate · none expires within 30 days$/, noReport: /^No report yet$/, badge: "Down", days: "65 days left" },
  lt: { down: /^1 neveikia · 1 sertifikatas · per 30 d\. niekas nesibaigia$/, noReport: /^Dar nėra duomenų$/, badge: "Neveikia", days: "liko 65 d." },
};
if (run("certs"))
  for (const [theme, lang] of [["light", "en"], ["dark", "lt"]]) {
    for (const width of [1440, 390]) {
      for (const scene of ["qa10", "qa8"]) {
        const pg = await browser.newPage({ viewport: { width, height: 1000 } });
        pg.on("pageerror", (e) => check(`no page errors (certs ${scene} ${lang})`, false, e.message));
        await pg.goto(`${base}?view=v2&push=0&scenario=owner&${scene}=1&theme=${theme}&lang=${lang}`);
        await pg.waitForFunction(() => window.__wf?.ready === true);
        await pg.waitForTimeout(600);
        const got = await pg.evaluate(() => {
          const flat = (el) => (el?.textContent ?? "").replace(/[\s\u00a0\u202f]+/g, " ").trim();
          for (const card of document.querySelectorAll("watchfor-panel-card")) {
            const root = card.shadowRoot;
            const sum = root?.querySelector(".c-summary");
            if (!sum) continue;
            const section = sum.closest("section");
            const rows = [...section.querySelectorAll(".crow")].map((r) => ({
              name: flat(r.querySelector(".c-name")),
              badge: flat(r.querySelector(".badge")),
              tone: r.querySelector(".badge")?.className.match(/tone-(\w+)/)?.[1] ?? "",
              icon: r.querySelector(".c-icon")?.className.match(/tone-(\w+)/)?.[1] ?? "",
            }));
            return {
              text: flat(sum),
              tone: sum.className.match(/tone-(\w+)/)?.[1] ?? "",
              mark: !!sum.querySelector(".okmark"),
              head: section.querySelector(".ph")?.className.match(/tone-(\w+)/)?.[1] ?? "",
              rows,
            };
          }
          return null;
        });
        const want = CERTS[lang];
        const at = `${theme} ${lang} ${width} ${scene}`;
        if (!got) {
          check(`certs ${at}: the Certificates & domains section is shown`, false);
          await pg.close();
          continue;
        }
        if (scene === "qa10") {
          check(`certs ${at}: the header leads with the one down`, want.down.test(got.text), got.text);
          check(`certs ${at}: …red, no check mark, the section's icon red`, got.tone === "error" && !got.mark && got.head === "error", `${got.tone} mark=${got.mark} head=${got.head}`);
          const down = got.rows.find((r) => r.name === "qa071 cert down");
          check(`certs ${at}: its row says ${want.badge} in red`, !!down && down.badge === want.badge && down.tone === "error" && down.icon === "error", JSON.stringify(down));
          const dated = got.rows.find((r) => r.name === "qa071 cert");
          check(`certs ${at}: the dated one still reads (${want.days})`, !!dated && dated.badge === want.days && dated.tone === "success", JSON.stringify(dated));
        } else {
          check(`certs ${at}: no data and up: the grey words, no check mark`, want.noReport.test(got.text) && got.tone === "neutral" && !got.mark, `${got.text} ${got.tone} mark=${got.mark}`);
          const row = got.rows.find((r) => r.name === "qa071 cert");
          check(`certs ${at}: its row says it in grey`, !!row && want.noReport.test(row.badge) && row.tone === "neutral", JSON.stringify(row));
        }
        await pg.close();
      }
    }
  }

await browser.close();
server.close();
console.log(failed ? `${failed} header check(s) failed` : "section headers: every icon says its section's state");
process.exitCode = failed ? 1 : 0;
