// 0.7.1 in a real browser (mock hass): layouts straight and tidy, chips never ragged (owner rules). On the dashboard and
// in every dialog (a watch's details, Device health, Batteries, a server's charts, editing a watch, the Home Assistant
// host, a monitor), at 1440 / 1280 / 1024 / 768 / 390 in English, Lithuanian and German (light), 600 in English and
// German, and dark at 1440 (and at 390 in all three);
// chip groups at 2560 too:
// - tiles in a row: the same height, top and bottom, and their icon, title, value and line at the same offsets;
// - texts side by side in a row share a baseline; table columns share their edges (numbers on the right);
// - digits are tabular (counts, levels, percentages, times); one font, no monospace;
// - a group of chips, labels or buttons never leaves one alone on its last line (it fits, or wraps as whole rows);
// - a chip is one line, a link's parts ("2 batteries ·" | "see all") whole, a count never a bare 0;
// - an incident's text keeps 260 px beside its chip and buttons, else they go under it, from the text's left edge
//   with equal gaps; a chip never sticks out of its panel; nothing overlaps;
// - a number keeps its unit (QA batch 9): at 390 in English, Lithuanian and German, light and dark, "1 problem",
//   "Updated 1 min ago", "39 min" and "just now" are joined by a no-break space, on one line ("units").
// ALIGN_SHOTS=/path saves a screenshot of every view (light, EN) there; ALIGN_ONLY=view,view narrows the views
// (ALIGN_ONLY=units: only the number-and-unit checks);
// ALIGN_QUICK=1440,390 runs English, light, at those widths only.
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
const SHOTS = process.env.ALIGN_SHOTS || "";
if (SHOTS) mkdirSync(SHOTS, { recursive: true });
const ONLY = (process.env.ALIGN_ONLY || "").split(",").filter(Boolean);
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 incidents, 2 attention+health, 3 monitors
const SYS = /System health|Sistemos būklė|Systemzustand/;
const DEV = /Device health|Prietaisų būklė|Gerätezustand/;

// [name, query, open the view (null: the dashboard), the dialog to audit (a CSS path through shadow roots)]
const VIEWS = [
  ["dashboard", "variant=unack&servers=1&host=disk", null],
  ["all-clear", "variant=allclear&servers=1", null],
  ["many", "variant=allclear-many&bignums=1&longnames=1&servers=1&host=ok", null],
  ["watch-details", "variant=sysint", async (pg) => card(pg, 2).locator("button.wtile", { hasText: SYS }).first().click()],
  ["device-health", "", async (pg) => card(pg, 2).locator("button.wtile", { hasText: DEV }).first().click()],
  ["batteries", "", async (pg) => card(pg, 2).locator("button.wlink").first().click()],
  ["server-charts", "variant=allok&servers=1", async (pg) => pg.locator("watchfor-panel-card").filter({ has: pg.locator("ul.hlist") }).first().locator("button.hrow").first().click()],
  [
    "editor",
    "",
    async (pg) => {
      await card(pg, 2).locator("button.wtile", { hasText: /Water leak|Vandens nuotėkis|Wasserleck/ }).first().click();
      await pg.waitForTimeout(500);
      await card(pg, 2).locator("watchfor-detail").getByRole("button", { name: /Edit this watch|Keisti šią patikrą|Diesen Wächter bearbeiten/ }).click();
    },
  ],
  ["host", "host=disk", async (pg) => card(pg, 0).locator("button.host-tile").first().click()],
  ["monitor", "scenario=demo", async (pg) => card(pg, 3).locator("button.mtile", { hasText: "Website" }).first().click()],
].filter(([n]) => !ONLY.length || ONLY.includes(n));

// ---------------------------------------------------------------- the checks, in the page
// Every element (through open shadow roots) of the open dialogs, or of the dashboard's cards when no dialog is open.
const audit = (pg, opts) =>
  pg.evaluate((o) => {
    const all = (root) => [...root.querySelectorAll("*")].flatMap((el) => [el, ...(el.shadowRoot ? all(el.shadowRoot) : [])]);
    const inCards = [...document.querySelectorAll("watchfor-panel-card")].flatMap((c) => (c.shadowRoot ? all(c.shadowRoot) : []));
    const dialogs = inCards.filter((el) => el.tagName === "DIALOG" && el.open);
    const els = dialogs.length ? dialogs.flatMap((d) => [d, ...all(d)]) : inCards;
    const rect = (el) => el.getBoundingClientRect();
    const shown = (el) => {
      const r = rect(el);
      if (!r.width || !r.height) return false;
      const cs = getComputedStyle(el);
      return cs.visibility !== "hidden" && cs.opacity !== "0" && !el.closest(".visually-hidden");
    };
    const label = (el) => `${el.tagName.toLowerCase()}${el.className && typeof el.className === "string" ? `.${el.className.trim().split(/\s+/).slice(0, 2).join(".")}` : ""}`;
    const txt = (el) => (el.textContent ?? "").replace(/\s+/g, " ").trim().slice(0, 40);
    const out = { tiles: [], baselines: [], columns: [], numbers: [], chips: [], chipLines: [], squeeze: [], edges: [], overlaps: [], fonts: [], stats: { tiles: 0, rows: 0, groups: 0, numbers: 0, texts: 0 } };
    const parentOf = (el) => el.parentElement ?? el.getRootNode()?.host ?? null;
    const insideSvg = (el) => !!el.closest("svg") && el.tagName.toLowerCase() !== "svg";

    // ---- tiles: rows of tiles in one grid
    const TILES = [
      { tile: ".kpi", parts: { icon: ".k-icon", title: ".k-title", value: ".k-value", sub: ".k-sub" } },
      { tile: ".wtile", parts: { icon: ".status-icon", title: ".wn", sub: ".ws" } },
      { tile: ".mtile", parts: { icon: ".dot", title: ".mt-name", sub: ".mt-meta" } },
    ];
    for (const set of TILES) {
      const tiles = els.filter((el) => el.matches(set.tile) && shown(el));
      out.stats.tiles += tiles.length;
      const groups = new Map();
      for (const t of tiles) {
        const g = t.closest(".kpis, .wgrid, .mgrid, .pins") ?? parentOf(t);
        const key = `${set.tile}|${Math.round(rect(t).top)}`;
        if (!groups.has(g)) groups.set(g, new Map());
        const rows = groups.get(g);
        if (!rows.has(key)) rows.set(key, []);
        rows.get(key).push(t);
      }
      for (const [g, rows] of groups) {
        // The overview's tiles (a set, not a list) in whole rows: never one alone on its last row under fuller rows
        // (unless it spans the grid). A list of tiles (watches, monitors) ends where it ends, in its columns.
        const sizes = [...rows.values()].map((r) => r.length);
        const lastRow = [...rows.values()].at(-1);
        if (set.tile === ".kpi" && sizes.length > 1 && sizes.at(-1) === 1 && Math.max(...sizes) > 1 && rect(lastRow[0]).width < rect(g).width * 0.9)
          out.tiles.push(`${set.tile} alone on the last row (${sizes.join(" + ")}: "${txt(lastRow[0])}")`);
        for (const row of rows.values()) {
          if (row.length < 2) continue;
          out.stats.rows++;
          // The tile as seen: Device health's tile and its "see all" under it are one box.
          const rs = row.map((t) => rect(t.parentElement?.matches(".wcell.has-link") ? t.parentElement : t));
          const h = rs.map((r) => Math.round(r.height));
          const b = rs.map((r) => Math.round(r.bottom));
          if (Math.max(...h) - Math.min(...h) > 1 || Math.max(...b) - Math.min(...b) > 1) out.tiles.push(`${set.tile} row at ${Math.round(rs[0].top)}: heights ${h.join("/")}`);
          for (const [part, sel] of Object.entries(set.parts)) {
            const offs = row
              .map((t, i) => {
                const p = t.querySelector(sel);
                return p && shown(p) ? Math.round(rect(p).top - rs[i].top) : null;
              })
              .filter((x) => x !== null);
            if (offs.length > 1 && Math.max(...offs) - Math.min(...offs) > 1) out.tiles.push(`${set.tile} row at ${Math.round(rs[0].top)}: ${part} at ${offs.join("/")} px`);
          }
        }
      }
    }

    // ---- baselines: texts side by side in one row (a zero-size inline box sits on the first line's baseline)
    // A flex or grid box has no line of its own: its first child with text has.
    const baseline = (el) => {
      for (let i = 0; i < 6; i++) {
        const d = getComputedStyle(el).display;
        if (!/flex|grid/.test(d)) break;
        const next = [...el.children].find((k) => shown(k) && txt(k));
        if (!next) break;
        el = next;
      }
      const probe = document.createElement("span");
      probe.style.cssText = "display:inline-block;width:0;height:0;padding:0;margin:0;border:0;vertical-align:baseline";
      el.prepend(probe);
      const y = probe.getBoundingClientRect().top;
      probe.remove();
      return y;
    };
    const ROWS = [
      [".xrow", [".xt", ".xs"]],
      [".att-hit", [".att-name", ".since"]],
      [".inc-row", [".inc-title", ".since"]],
      [".items li.inc", [".n", ".s"]],
      [".items li:not(.inc):not(.grp):not(.ent)", [".n", ".s"]],
      [".crow", [".c-name", ".c-kind", ".c-date", ".num"]],
      [".brow", [".b-name", ".b-v", ".b-changed", ".b-state .chip"]],
      [".hrow", [".h-name", ".hb-l"]],
      [".ph", ["h2", ".ph-meta"]],
      [".incident", [".grow", ".inc-acts"]],
      [".gh", [".gn", ".gc", ".gs"]],
      [".dev-list li", [".dn", ".ds", ".link"]],
    ];
    for (const [rowSel, cellSels] of ROWS) {
      for (const row of els.filter((el) => el.matches(rowSel) && shown(el))) {
        const cells = cellSels.flatMap((s) => [...row.querySelectorAll(s)]).filter((c) => shown(c) && txt(c));
        if (cells.length < 2) continue;
        out.stats.rows++;
        // Only cells that share the row's first line (a line wrapped under another is its own line).
        const top = Math.min(...cells.map((c) => rect(c).top));
        const firstLine = cells.filter((c) => rect(c).top < top + 6);
        if (firstLine.length < 2) continue;
        const ys = firstLine.map((c) => Math.round(baseline(c) * 2) / 2);
        if (Math.max(...ys) - Math.min(...ys) > 1) out.baselines.push(`${rowSel}: ${firstLine.map((c, i) => `${label(c)} ${ys[i]}`).join(" · ")} ("${txt(row)}")`);
      }
    }

    // ---- columns: the same cell in every row of a table starts (text) or ends (numbers) at the same x
    const TABLES = [
      [".ctable", ".crow", [".c-n", ".c-kind", ".c-date", ".num"], [".num"]],
      [".btable", ".brow", [".b-name", ".b-v", ".b-changed", ".b-state .chip"], [".b-v"]],
      ["ul.hlist", ".hrow", [".h-text", '.hb[data-k="cpu"]', '.hb[data-k="ram"]', '.hb[data-k="disk"]', '.hb[data-k="cpu"] b', '.hb[data-k="ram"] b', '.hb[data-k="disk"] b'], ['.hb[data-k="cpu"] b', '.hb[data-k="ram"] b', '.hb[data-k="disk"] b']],
    ];
    for (const [tableSel, rowSel, cellSels, right] of TABLES) {
      for (const table of els.filter((el) => el.matches(tableSel) && shown(el))) {
        const rows = [...table.querySelectorAll(rowSel)].filter(shown);
        if (rows.length < 2) continue;
        for (const sel of cellSels) {
          const cells = rows.map((r) => [...r.querySelectorAll(sel)].filter(shown)).filter((c) => c.length);
          if (cells.length < 2) continue;
          // Several of one kind in a row (CPU, RAM, Disk): each by its place.
          const n = Math.min(...cells.map((c) => c.length));
          for (let i = 0; i < n; i++) {
            // Numbers on the right; a cell set to the column's end (a phone's state chip) by its right edge too.
            const js = getComputedStyle(cells[0][i].closest("[role=cell]") ?? cells[0][i]).justifySelf;
            const edge = right.includes(sel) || /end|right/.test(js) ? "right" : "left";
            const xs = cells.map((c) => Math.round(rect(c[i])[edge]));
            if (Math.max(...xs) - Math.min(...xs) > 1) out.columns.push(`${tableSel} ${sel}${n > 1 ? `[${i}]` : ""} ${edge} edges ${[...new Set(xs)].join("/")}`);
          }
        }
      }
    }

    // ---- digits: tabular in every text with a number; numbers in table columns on the right
    for (const el of els) {
      if (insideSvg(el) || !shown(el)) continue;
      const own = [...el.childNodes].filter((n) => n.nodeType === Node.TEXT_NODE).map((n) => n.data).join("").trim();
      if (!own) continue;
      out.stats.texts++;
      const cs = getComputedStyle(el);
      // One font: the card's (Home Assistant's), no monospace anywhere.
      if (/mono|courier|consolas/i.test(cs.fontFamily) || cs.fontFamily !== o.font) out.fonts.push(`${label(el)} "${own.slice(0, 30)}": ${cs.fontFamily}`);
      if (!/\d/.test(own)) continue;
      out.stats.numbers++;
      if (!cs.fontVariantNumeric.includes("tabular-nums")) out.numbers.push(`${label(el)} "${own.slice(0, 30)}" not tabular`);
    }

    // ---- chip groups: flex rows that wrap; one item alone on the last line while another line has more = ragged
    for (const el of els) {
      if (!shown(el) || insideSvg(el)) continue;
      const cs = getComputedStyle(el);
      if (!cs.display.includes("flex") || cs.flexWrap !== "wrap" || cs.flexDirection.startsWith("column")) continue;
      const kids = [...el.children].filter((k) => shown(k) && !["absolute", "fixed"].includes(getComputedStyle(k).position));
      if (kids.length < 3) continue;
      out.stats.groups++;
      const er = rect(el);
      const lines = [];
      for (const k of kids) {
        const r = rect(k);
        const line = lines.find((l) => r.top < l.bottom - 2 && r.bottom > l.top + 2);
        if (line) {
          line.items.push(k);
          line.top = Math.min(line.top, r.top);
          line.bottom = Math.max(line.bottom, r.bottom);
        } else lines.push({ top: r.top, bottom: r.bottom, items: [k] });
      }
      if (lines.length < 2) continue;
      const last = lines[lines.length - 1];
      // A whole row on purpose (an item as wide as the group) is no dangling chip.
      const whole = last.items.length === 1 && rect(last.items[0]).width >= er.width * 0.9;
      if (last.items.length === 1 && lines.some((l) => l.items.length > 1) && !whole) out.chips.push(`${label(el)}: ${lines.map((l) => l.items.length).join(" + ")} ("${txt(last.items[0])}" alone, in "${txt(el)}")`);
    }
    // A chip is one line; so is each part of a link ("2 batteries ·" | "see all"); a count is never a bare 0.
    for (const c of els.filter((el) => el.matches(".bat-filter .n, .count") && shown(el))) {
      if (txt(c) === "0") out.chipLines.push(`${label(c)} a bare 0 (in "${txt(c.parentElement ?? c)}")`);
    }
    for (const c of els.filter((el) => el.matches(".chip, .badge, .count, .bat-filter button, .wlink .part") && shown(el))) {
      const cs = getComputedStyle(c);
      const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.4;
      const inner = rect(c).height - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom) - parseFloat(cs.borderTopWidth) - parseFloat(cs.borderBottomWidth);
      if (inner > lh * 1.6) out.chipLines.push(`${label(c)} "${txt(c)}" on ${Math.round(inner / lh)} lines`);
    }

    // ---- squeeze: an incident's chip and buttons beside its text leave the text at least 260 px (else they go under)
    for (const [rowSel, textSel, sideSel] of [[".inc-row", ".inc-text", ".inc-side"], [".att-row.heavy", ".att-text", ".att-actions"]]) {
      for (const row of els.filter((el) => el.matches(rowSel) && shown(el))) {
        const t = row.querySelector(textSel);
        const sd = row.querySelector(sideSel);
        if (!t || !sd || !shown(t) || !shown(sd)) continue;
        const a = rect(t);
        const b = rect(sd);
        const beside = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 4;
        if (beside && a.width < 255) out.squeeze.push(`${rowSel}: text ${Math.round(a.width)} px beside its buttons ("${txt(t)}")`);
      }
    }

    // ---- edges: a chip never sticks out of its panel (or dialog); an incident's chip and buttons stacked under its
    // text start at the text's left edge, the same gap between each on a line
    for (const c of els.filter((el) => el.matches(".chip, .count, .badge") && shown(el))) {
      const box = c.closest("dialog") ?? c.closest(".panel");
      if (!box) continue;
      const b = rect(box);
      const cs = getComputedStyle(box);
      const left = b.left + parseFloat(cs.borderLeftWidth) + parseFloat(cs.paddingLeft);
      const right = b.right - parseFloat(cs.borderRightWidth) - parseFloat(cs.paddingRight);
      const r = rect(c);
      if (r.left < left - 0.5 || r.right > right + 0.5) out.edges.push(`${label(c)} "${txt(c)}" sticks out of its ${box.tagName === "DIALOG" ? "dialog" : "panel"} by ${Math.round(Math.max(left - r.left, r.right - right))} px`);
    }
    for (const [rowSel, textSel, sideSel] of [[".inc-row", ".inc-text", ".inc-side"], [".att-row.heavy", ".att-text", ".att-actions"]]) {
      for (const row of els.filter((el) => el.matches(rowSel) && shown(el))) {
        const t = row.querySelector(textSel);
        const sd = row.querySelector(sideSel);
        if (!t || !sd || !shown(t) || !shown(sd)) continue;
        if (rect(sd).top < rect(t).bottom - 2) continue; // beside the text: the squeeze check's
        const items = [...sd.children].filter(shown);
        const lines = [];
        for (const k of items) {
          const r = rect(k);
          const line = lines.find((l) => r.top < l.bottom - 2 && r.bottom > l.top + 2);
          if (line) {
            line.items.push(k);
            line.bottom = Math.max(line.bottom, r.bottom);
          } else lines.push({ top: r.top, bottom: r.bottom, items: [k] });
        }
        const tl = Math.round(rect(t).left);
        for (const l of lines) {
          const xs = l.items.map((k) => rect(k)).sort((a, b) => a.left - b.left);
          if (Math.abs(Math.round(xs[0].left) - tl) > 1) out.edges.push(`${rowSel}: its first action at ${Math.round(xs[0].left)}, its text at ${tl} ("${txt(row)}")`);
          const gaps = xs.slice(1).map((r, i) => Math.round(r.left - xs[i].right));
          if (gaps.length > 1 && Math.max(...gaps) - Math.min(...gaps) > 1) out.edges.push(`${rowSel}: gaps ${gaps.join("/")} px between its actions ("${txt(sd)}")`);
        }
      }
    }

    // ---- overlaps: siblings in the flow never cover each other
    const flow = (k) => {
      if (!shown(k) || insideSvg(k)) return false;
      const cs = getComputedStyle(k);
      return !["absolute", "fixed", "sticky"].includes(cs.position) && cs.display !== "contents" && !k.matches(".tip, [role=tooltip], .visually-hidden, dialog, .pulse, .backdrop");
    };
    for (const el of els) {
      const kids = [...el.children].filter(flow);
      for (let i = 0; i < kids.length; i++) {
        for (let j = i + 1; j < kids.length; j++) {
          const a = rect(kids[i]);
          const b = rect(kids[j]);
          const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
          const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
          if (x > 1.5 && y > 1.5) out.overlaps.push(`${label(kids[i])} × ${label(kids[j])} by ${Math.round(x)}×${Math.round(y)} px in ${label(el)} ("${txt(kids[i])}" / "${txt(kids[j])}")`);
        }
      }
    }
    return out;
  }, opts);

const KINDS = [
  ["tiles", "tiles in a row: same height, top, bottom; icon, title, value, line at the same offsets"],
  ["baselines", "texts side by side share a baseline"],
  ["columns", "table columns share their edges (numbers on the right)"],
  ["numbers", "digits are tabular"],
  ["fonts", "one font, no monospace"],
  ["chips", "no chip, label or button alone on a group's last line"],
  ["chipLines", "a chip is one line (a link's parts whole, no bare 0 count)"],
  ["squeeze", "an incident's text keeps 260 px beside its buttons, else they go under it"],
  ["edges", "chips inside their panel; stacked actions from the text's left edge, equal gaps"],
  ["overlaps", "nothing overlaps its neighbours"],
];

const runs = [];
for (const [name, q, openView] of VIEWS) {
  const combos = [];
  if (process.env.ALIGN_QUICK) combos.push(...process.env.ALIGN_QUICK.split(",").map((w) => ({ lang: "en", width: Number(w), theme: "light" })));
  else {
    for (const lang of ["en", "lt", "de"]) for (const width of [1440, 1280, 1024, 768, 390]) combos.push({ lang, width, theme: "light" });
    // A narrow Home Assistant column (a tablet, or a section of a wide dashboard).
    combos.push({ lang: "en", width: 600, theme: "light" }, { lang: "de", width: 600, theme: "light" });
    combos.push({ lang: "en", width: 1440, theme: "dark" });
    for (const lang of ["en", "lt", "de"]) combos.push({ lang, width: 390, theme: "dark" });
    combos.push({ lang: "en", width: 2560, theme: "light", chipsOnly: true }, { lang: "de", width: 2560, theme: "light", chipsOnly: true });
  }
  for (const c of combos) runs.push({ name, q, openView, ...c });
}
const font = await (async () => {
  const pg = await browser.newPage();
  await pg.goto(`${base}?view=v2&push=0&scenario=owner`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  const f = await pg.evaluate(() => getComputedStyle(document.querySelector("watchfor-panel-card")).fontFamily);
  await pg.close();
  return f;
})();

for (const r of runs) {
  const pg = await browser.newPage({ viewport: { width: r.width, height: 1000 } });
  pg.on("pageerror", (e) => check(`no page errors (${r.name} ${r.lang} ${r.width})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0${r.q.includes("scenario=") ? "" : "&scenario=owner"}&${r.q}&lang=${r.lang}&theme=${r.theme}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(600);
  if (r.openView) {
    await r.openView(pg);
    await pg.waitForTimeout(900);
  }
  if (SHOTS && r.lang === "en" && r.theme === "light" && !r.chipsOnly) await pg.screenshot({ path: `${SHOTS}/${r.name}-${r.width}.png`, fullPage: !r.openView });
  const f = await audit(pg, { font });
  const label = `${r.name} ${r.lang} ${r.theme} ${r.width}`;
  for (const [kind, what] of KINDS) {
    if (r.chipsOnly && kind !== "chips" && kind !== "chipLines") continue;
    const list = [...new Set(f[kind])];
    check(`${label}: ${what}`, !list.length, list.slice(0, 4).join("; ") + (list.length > 4 ? ` (+${list.length - 4})` : ""));
  }
  console.log(`      ${label}: ${f.stats.tiles} tiles, ${f.stats.rows} rows, ${f.stats.groups} groups, ${f.stats.numbers}/${f.stats.texts} texts with digits`);
  await pg.close();
}

// ---------------------------------------------------------------- a number keeps its unit (QA batch 9, real HA)
// "just / now", "1 / min ago", "1 / problem", "39 / Min.": at 390 in English, Lithuanian and German, the hero's
// headline count, its "Updated 1 min ago" (?qa9=1) or "Updated just now", and a monitor down 39 min (?qa9=down: its
// tile's "Down · 39 min") are joined by a no-break space and sit on one line.
const JUST = { en: ["just", "now"], lt: ["ką", "tik"], de: ["gerade", "eben"] };
// Every number in `el` (through shadow roots) with what follows it, the joint's characters, and whether both ends
// share a line; and the "just now" phrase the same way.
const joints = (loc, just) =>
  loc.evaluate((root, just) => {
    const out = [];
    const nodes = [];
    const walk = (n) => {
      if (n.nodeType === 3) nodes.push(n);
      for (const k of n.childNodes ?? []) walk(k);
      if (n.shadowRoot) walk(n.shadowRoot);
    };
    walk(root);
    const top = (node, i) => {
      const r = document.createRange();
      r.setStart(node, i);
      r.setEnd(node, i + 1);
      const rect = [...r.getClientRects()].find((x) => x.width > 0);
      return rect ? Math.round(rect.top + rect.height / 2) : null;
    };
    const near = (a, b) => a !== null && b !== null && Math.abs(a - b) < 4;
    const phrase = new RegExp(`(${just[0]})(\\s+)(${just[1]})`, "giu");
    for (const node of nodes) {
      const text = node.data;
      const el = node.parentElement;
      if (!el || !el.getClientRects().length) continue;
      // The whole number ("39", not its last digit), its joint, and the first letter after it.
      for (const m of text.matchAll(/(\d+)(\s+)(?=[\p{L}%°])/gu)) {
        const a = m.index;
        const last = a + m[1].length - 1;
        const b = last + 1 + m[2].length;
        out.push({ kind: "number", text: text.trim().slice(0, 60), at: text.slice(a, b + 4), joint: [...m[2]].map((c) => c.codePointAt(0).toString(16)).join(","), oneLine: near(top(node, last), top(node, b)) });
      }
      for (const m of text.matchAll(phrase)) {
        const b = m.index + m[1].length + m[2].length;
        out.push({ kind: "just", text: text.trim().slice(0, 60), at: m[0], joint: [...m[2]].map((c) => c.codePointAt(0).toString(16)).join(","), oneLine: near(top(node, m.index), top(node, b)) });
      }
    }
    return out;
  }, just);
const bad = (list) => list.filter((j) => j.joint !== "a0" || !j.oneLine).map((j) => `"${j.at}" in "${j.text}" (joint U+${j.joint}${j.oneLine ? "" : ", split over two lines"})`);

if (!ONLY.length || ONLY.includes("units")) {
  for (const lang of ["en", "lt", "de"]) {
    for (const theme of ["light", "dark"]) {
      const label = `units ${lang} ${theme} 390`;
      const at = async (q) => {
        const pg = await browser.newPage({ viewport: { width: 390, height: 1000 } });
        pg.on("pageerror", (e) => check(`no page errors (${label} ${q})`, false, e.message));
        await pg.goto(`${base}?view=v2&push=0&scenario=owner&lang=${lang}&theme=${theme}${q}`);
        await pg.waitForFunction(() => window.__wf?.ready === true);
        await pg.waitForTimeout(600);
        return pg;
      };
      // "1 problem" (the headline's count), "Updated 1 min ago".
      let pg = await at("&qa9=1");
      const head = (await joints(card(pg, 0).locator(".headline").first(), JUST[lang])).filter((j) => j.kind === "number");
      // Its leading count (the words after it may quote a sensor's own text).
      const lead = head.filter((j) => /^\d/.test(j.text)).slice(0, 1);
      check(`${label}: the headline's count is joined to its word ("1 problem")`, lead.length === 1 && /^1\D/.test(lead[0].at) && !bad(lead).length, bad(lead).join("; ") || (lead.length ? lead[0].at : JSON.stringify(head.slice(0, 2))));
      const upd = (await joints(card(pg, 0).locator(".hero .meta").first(), JUST[lang])).filter((j) => j.kind === "number" && /^1\D/.test(j.at));
      check(`${label}: "Updated 1 min ago" keeps "1 min" together`, upd.length > 0 && !bad(upd).length, bad(upd).join("; ") || (upd.length ? upd.map((j) => j.at).join(", ") : "not found"));
      // Every joint the card made on the dashboard holds (a name the user typed keeps its own spaces, and may wrap).
      const all = [];
      for (let n = 0; n < 4; n++) all.push(...(await joints(card(pg, n), JUST[lang])));
      const split = all.filter((j) => j.joint === "a0" && !j.oneLine).map((j) => `"${j.at}" in "${j.text}"`);
      check(`${label}: no number on the dashboard ends a line with its unit on the next`, !split.length, split.slice(0, 4).join("; "));
      await pg.close();
      // "Down · 39 min" on the Booking calendar's tile (Monitors), and wherever else its 39 minutes are said.
      pg = await at("&qa9=down");
      const tile = card(pg, 3).locator("button.mtile", { hasText: "Booking calendar" }).first();
      const meta = (await joints(tile.locator(".mt-meta"), JUST[lang])).filter((j) => j.kind === "number" && j.at.startsWith("39"));
      check(`${label}: a monitor down 39 min keeps "39 min" together on its tile`, meta.length > 0 && !bad(meta).length, bad(meta).join("; ") || (meta.length ? meta.map((j) => j.at).join(", ") : `not found on the tile: "${((await tile.textContent()) ?? "").replace(/\s+/g, " ").trim().slice(0, 60)}"`));
      const all39 = [];
      for (let n = 0; n < 4; n++) all39.push(...(await joints(card(pg, n), JUST[lang])).filter((j) => j.kind === "number" && j.at.startsWith("39")));
      check(`${label}: …and everywhere else its 39 minutes are said`, all39.length > 0 && !bad(all39).length, bad(all39).join("; ") || `${all39.length} found`);
      await pg.close();
      // "just now", whole.
      pg = await at("");
      const just = (await joints(card(pg, 0).locator(".hero .meta").first(), JUST[lang])).filter((j) => j.kind === "just");
      check(`${label}: "Updated ${JUST[lang].join(" ")}" keeps "${JUST[lang].join(" ")}" together`, just.length > 0 && !bad(just).length, bad(just).join("; ") || (just.length ? just.map((j) => j.at).join(", ") : "not found"));
      await pg.close();
    }
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} alignment check(s) failed` : "straight and tidy: tiles, baselines, columns, digits, one font, no ragged chips, no overlaps, numbers with their units");
process.exitCode = failed ? 1 : 0;
