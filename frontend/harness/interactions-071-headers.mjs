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
