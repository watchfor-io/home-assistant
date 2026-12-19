// 0.7.1 in a real browser (mock hass), wide screens. The harness lays the dashboard out as Home Assistant's sections
// view does (4 columns at most: the cards are 2096 px wide at the most); "&wide=1" takes that cap away (a theme with
// wider columns, a full-width view). At 1440 / 1920 / 2560 / 3440:
// - Needs attention | Home health share the row 3 : 2 below a 1560 px card, 5 : 7 from it;
// - a Needs attention row's time and buttons, and a Coming up / Recently row's time, stay inside a ~900 px line;
// - from a 1560 px card the times form one column (QA batch 10, the owner's straight columns: one right edge), a long
//   row wraps whole with its time on the row (EN/LT/DE); below it, as before (the time at the row's end);
// - Home health's tiles take more columns on a wider screen (and never get narrower than at 1440);
// - Monitors spans the whole width;
// - nothing sticks out, nothing is cut off, in English, Lithuanian and German, light and dark.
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
const open = async (width, q) => {
  const pg = await browser.newPage({ viewport: { width, height: 1200 } });
  pg.on("pageerror", (e) => check(`no page errors (${width} ${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(600);
  return pg;
};
const WIDTHS = [1440, 1920, 2560, 3440];
const LINE = 900;

// The row's geometry, read in the page: the card, both panels, the rows' text ends and times, the tile columns.
const measure = (pg) =>
  pg.evaluate((line) => {
    const cards = [...document.querySelectorAll("watchfor-panel-card")];
    const root = cards[2].shadowRoot;
    const w = (el) => (el ? Math.round(el.getBoundingClientRect().width * 10) / 10 : 0);
    const att = root.querySelector(".att-panel");
    const health = root.querySelector(".row > section.panel:not(.att-panel)");
    const left = att ? att.getBoundingClientRect().left + parseFloat(getComputedStyle(att).paddingLeft) : 0;
    // The end of a text's last line (a range over its words, not its box that stretches), and how many lines it has.
    const rects = (el) => {
      const r = document.createRange();
      r.selectNodeContents(el);
      return [...r.getClientRects()].filter((x) => x.width > 0);
    };
    const textEnd = (el) => Math.max(...rects(el).map((x) => x.right));
    const lines = (...els) => Math.max(...els.filter(Boolean).map((el) => new Set(rects(el).map((x) => Math.round(x.top))).size));
    const rows = [];
    for (const row of att?.querySelectorAll(".xrow") ?? []) {
      const t = row.querySelector(".xt");
      const s = row.querySelector(".xs");
      if (!t || !s || !s.getBoundingClientRect().width) continue;
      const sr = s.getBoundingClientRect();
      rows.push({ kind: "xrow", text: t.textContent.trim(), gap: Math.round(sr.left - textEnd(t)), end: Math.round(sr.right - left), timeRight: Math.round(sr.right - left), lines: lines(t), inside: sr.top >= row.getBoundingClientRect().top - 1 && sr.bottom <= row.getBoundingClientRect().bottom + 1 });
    }
    for (const row of att?.querySelectorAll("li.att-row") ?? []) {
      const t = row.querySelector(".att-text");
      const s = row.querySelector(".att-hit .since");
      const a = row.querySelector(".att-actions");
      const main = row.querySelector(".att-main");
      if (!t || !main) continue;
      const sr = s?.getBoundingClientRect();
      rows.push({
        kind: "att",
        text: row.querySelector(".att-name")?.textContent.trim() ?? "",
        gap: sr?.width ? Math.round(sr.left - Math.max(textEnd(row.querySelector(".att-name")), textEnd(row.querySelector(".att-sum")))) : null,
        end: Math.round(Math.max(sr?.right ?? 0, a?.getBoundingClientRect().right ?? 0) - left),
        timeRight: sr?.width ? Math.round(sr.right - left) : null,
        lines: lines(row.querySelector(".att-name"), row.querySelector(".att-sum")),
        inside: !sr?.width || (sr.top >= main.getBoundingClientRect().top - 1 && sr.bottom <= main.getBoundingClientRect().bottom + 1),
      });
    }
    const tips = [...(att?.querySelectorAll(".xtip") ?? [])].map((x) => Math.round(x.getBoundingClientRect().right - left));
    const tiles = [...(health?.querySelectorAll(".wgrid > li") ?? [])].map((x) => x.getBoundingClientRect());
    const cols = new Set(tiles.map((r) => Math.round(r.left))).size;
    const monitors = cards[3].shadowRoot.querySelector("section.panel, .panel");
    return {
      card: w(cards[2]),
      hero: w(cards[0]),
      monitorsCard: w(cards[3]),
      monitorsPanel: w(monitors),
      att: w(att),
      health: w(health),
      rows,
      tips,
      cols,
      tileMin: tiles.length ? Math.round(Math.min(...tiles.map((r) => r.width))) : 0,
      line,
      pageOverflow: document.documentElement.scrollWidth - window.innerWidth,
    };
  }, LINE);

// ---------------------------------------------------------------- the split, the line, the tiles, Monitors
const cols = {};
const tileMin = {};
for (const wide of [false, true]) {
  for (const width of WIDTHS) {
    if (wide && width < 2560) continue;
    const tag = `${width}${wide ? " (no 4-column cap)" : ""}`;
    for (const variant of ["allclear", "unack", "allclear-many"]) {
      const pg = await open(width, `variant=${variant}${wide ? "&wide=1" : ""}`);
      const m = await measure(pg);
      const label = `${tag} ${variant}`;
      if (variant === "allclear") {
        // The split: the two panels' widths (the 16 px gap between them aside).
        const ratio = m.att / m.health;
        const want = m.card >= 1560 ? 5 / 7 : 3 / 2;
        check(`${label}: card ${m.card} px → Needs attention ${m.att} | Home health ${m.health} = ${m.card >= 1560 ? "5 : 7" : "3 : 2"}`, Math.abs(ratio - want) < 0.01, `ratio ${ratio.toFixed(3)}`);
        if (!wide && width === 1440) check(`${label}: below 1560 px the row is as before (3 : 2, a 1120 px card)`, m.card === 1120 && Math.abs(ratio - 1.5) < 0.01, `${m.card}`);
        if (!wide && width === 1920) check(`${label}: 1920 px (a 1600 px card, as in Home Assistant with the sidebar open) is wide: 5 : 7`, m.card === 1600 && Math.abs(ratio - 5 / 7) < 0.01, `${m.card}`);
        if (!wide && width >= 2560) check(`${label}: the card is as wide as in Home Assistant (2096 px: 4 columns)`, m.card === 2096, `${m.card}`);
        check(`${label}: Monitors spans the whole width (as the hero and the row)`, m.monitorsCard === m.card && m.monitorsCard === m.hero && Math.abs(m.monitorsPanel - m.monitorsCard) <= 1, `${m.monitorsCard}/${m.monitorsPanel}/${m.hero}`);
        check(`${label}: no page scroll sideways`, m.pageOverflow <= 0, `${m.pageOverflow}`);
      }
      // Coming up / Recently (all clear) and the problems' rows: the time and the buttons stay inside the line.
      const rows = m.rows.filter((r) => (variant === "unack" ? r.kind === "att" : r.kind === "xrow"));
      if (variant !== "allclear-many") {
        const far = rows.filter((r) => r.end > LINE + 8 + 1);
        check(`${label}: ${rows.length} ${variant === "unack" ? "Needs attention" : "Coming up / Recently"} rows end inside the ${LINE} px line`, rows.length > 0 && !far.length, far.map((r) => `${r.text}: ${r.end}`).join("; ") || `widest ${Math.max(...rows.map((r) => r.end))} px, text → time ${rows.filter((r) => r.gap !== null).map((r) => r.gap).join("/")} px`);
        const gaps = rows.filter((r) => r.gap !== null);
        check(`${label}: a row's time sits after its words, within the line (text → time < ${LINE} px)`, gaps.every((r) => r.gap >= 0 && r.gap < LINE), gaps.map((r) => r.gap).join("/"));
        check(`${label}: the tips end inside the line too`, m.tips.every((x) => x <= LINE + 1), m.tips.join("/"));
        // QA batch 10 (owner: straight columns): from 1560 px the times form one column, every one ending at the same x
        // (±1 px), whatever the length of the words; below, at the row's end as before.
        const short = gaps.filter((r) => r.lines === 1);
        const rights = gaps.map((r) => r.timeRight).filter((x) => x !== null);
        if (m.card >= 1560) check(`${label}: the times form one column (one right edge, ±1 px)`, rights.length > 0 && Math.max(...rights) - Math.min(...rights) <= 1, gaps.map((r) => `${r.text.slice(0, 24)}: ${r.timeRight}`).join("; "));
        else check(`${label}: below 1560 px as before: the time at the row's end`, short.length > 0 && short.some((r) => r.gap > 24), short.map((r) => r.gap).join("/"));
      }
      if (variant === "allclear-many") {
        cols[tag] = m.cols;
        tileMin[tag] = m.tileMin;
      }
      await pg.close();
    }
  }
}
console.log(`      Home health columns (18 watches): ${Object.entries(cols).map(([k, v]) => `${k}: ${v} (≥ ${tileMin[k]} px)`).join(", ")}`);
check("Home health: more tile columns at 2560 than at 1440", cols["2560"] > cols["1440"], `${cols["1440"]} → ${cols["2560"]}`);
check("…and at 1920 than at 1440", cols["1920"] > cols["1440"], `${cols["1440"]} → ${cols["1920"]}`);
check("…more again without the 4-column cap (3440)", cols["3440 (no 4-column cap)"] > cols["2560"], `${cols["2560"]} → ${cols["3440 (no 4-column cap)"]}`);
check("…and a tile never narrower than at 1440 (the names keep their room)", Object.values(tileMin).every((x) => x >= Math.min(tileMin["1440"], 200)), JSON.stringify(tileMin));

// ---------------------------------------------------------------- a long row wraps whole, its time on the row: EN/LT/DE
for (const lang of ["en", "lt", "de"]) {
  for (const variant of ["allclear", "unack"]) {
    const pg = await open(2560, `variant=${variant}&longrow=1&lang=${lang}`);
    const m = await measure(pg);
    const long = m.rows.filter((r) => /checkout, payment/.test(r.text) && r.kind === (variant === "unack" ? "att" : "xrow"));
    const short = m.rows.filter((r) => r.lines === 1 && r.gap !== null);
    check(
      `2560 ${variant} ${lang}: a long row wraps (${long.map((r) => `${r.lines} lines`).join(", ")}), its time and buttons on the row, inside the line`,
      long.length > 0 && long.every((r) => r.lines > 1 && r.inside && r.end <= LINE + 8 + 1 && (r.gap === null || (r.gap >= 0 && r.gap < 120))),
      long.map((r) => `gap ${r.gap}, end ${r.end}`).join("; "),
    );
    const rights = m.rows.filter((r) => r.kind === (variant === "unack" ? "att" : "xrow") && r.timeRight !== null && r.timeRight !== undefined).map((r) => r.timeRight);
    check(`2560 ${variant} ${lang}: …the short ones' times in the long one's column (±1 px)`, short.length > 0 && Math.max(...rights) - Math.min(...rights) <= 1, rights.join("/"));
    await pg.close();
  }
}

// ---------------------------------------------------------------- nothing sticks out, nothing cut off: EN/LT/DE, light/dark
const TILES = [".wtile", ".kpi", ".att-row", ".xrow", ".xtip", ".hh-note", ".mtile", ".pfoot"];
const CUT = [".wtile .ws", ".wtile .wn", ".att-name", ".att-sum", ".since", ".xt", ".xs", ".xtt", ".xh", ".et", ".eb", ".ph h2", ".mtile .mt-name", ".mtile .mt-meta", ".chip.inc"];
for (const variant of ["allclear", "unack", "allclear-many&bignums=1&longnames=1", "allclear&longrow=1", "unack&longrow=1"]) {
  for (const lang of ["en", "lt", "de"]) {
    for (const theme of ["light", "dark"]) {
      for (const [width, wide] of [...WIDTHS.map((x) => [x, false]), [3440, true]]) {
        const pg = await open(width, `variant=${variant}&lang=${lang}&theme=${theme}${wide ? "&wide=1" : ""}`);
        const bad = await pg.evaluate(
          ({ tiles, cut }) => {
            const out = [];
            let seen = 0;
            for (const card of document.querySelectorAll("watchfor-panel-card")) {
              const root = card.shadowRoot;
              if (!root) continue;
              // A panel never scrolls sideways.
              for (const p of root.querySelectorAll(".panel")) if (p.scrollWidth > p.clientWidth + 1) out.push(`${p.className}: scrolls sideways (${p.scrollWidth} > ${p.clientWidth})`);
              // Nothing sticks out of its tile or row (what is painted: cut by every ancestor that clips).
              for (const tile of root.querySelectorAll(tiles.join(","))) {
                const r = tile.getBoundingClientRect();
                if (!r.width) continue;
                for (const el of tile.querySelectorAll("*")) {
                  if (el.closest(".visually-hidden")) continue;
                  const e = el.getBoundingClientRect();
                  if (!e.width || !e.height) continue;
                  let right = e.right;
                  let left = e.left;
                  for (let a = el.parentElement; a && a !== tile; a = a.parentElement) {
                    const cs = getComputedStyle(a);
                    if (cs.overflowX !== "visible" || cs.overflow !== "visible") {
                      const ar = a.getBoundingClientRect();
                      right = Math.min(right, ar.right);
                      left = Math.max(left, ar.left);
                    }
                  }
                  if (right > r.right + 1 || left < r.left - 1) out.push(`${tile.className.split(" ")[0]} › ${el.className || el.tagName}: ${Math.round(right - r.right)} px`);
                }
              }
              // Every line whole: no ellipsis, no clamp, not cut by a parent that clips.
              for (const el of root.querySelectorAll(cut.join(","))) {
                if (!el.getBoundingClientRect().width) continue;
                seen++;
                const cs = getComputedStyle(el);
                const clipped = cs.overflow !== "visible" || cs.overflowX !== "visible" || cs.overflowY !== "visible";
                if (cs.textOverflow === "ellipsis" && clipped && el.scrollWidth > el.clientWidth + 1) out.push(`${el.className}: "${el.textContent.trim()}" ends in …`);
                else if (clipped && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) out.push(`${el.className}: "${el.textContent.trim()}" is clipped`);
                else {
                  const r = el.getBoundingClientRect();
                  for (let a = el.parentElement; a; a = a.parentElement) {
                    const as = getComputedStyle(a);
                    if (as.overflow === "visible" && as.overflowX === "visible" && as.overflowY === "visible") continue;
                    const ar = a.getBoundingClientRect();
                    if (r.bottom > ar.bottom + 1 || r.right > ar.right + 1) {
                      out.push(`${el.className}: "${el.textContent.trim()}" is cut by ${a.className || a.tagName}`);
                      break;
                    }
                  }
                }
              }
            }
            if (document.documentElement.scrollWidth > window.innerWidth) out.push(`the page scrolls sideways (${document.documentElement.scrollWidth})`);
            return { out, seen };
          },
          { tiles: TILES, cut: CUT },
        );
        check(`fit ${variant}/${lang}/${theme}/${width}${wide ? "/no cap" : ""} (${bad.seen} lines)`, !bad.out.length && bad.seen > 0, bad.out.slice(0, 4).join("; "));
        await pg.close();
      }
    }
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} wide-screen check(s) failed` : "wide screens: 5 : 7 from 1560 px, times in one column within the line, more Home health columns, nothing cut off");
process.exitCode = failed ? 1 : 0;
