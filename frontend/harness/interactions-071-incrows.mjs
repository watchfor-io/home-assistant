// 0.7.1 in a real browser (mock hass): a detail dialog's "Recent incidents" rows (a home's watch: System health; a
// monitor: its last 30 days) never break a title letter by letter ("S y s t e m" at 390 px, since 0.7.0). The title
// wraps at words; on a phone its times go under it. 390 / 768 / 1440, English, Lithuanian, German.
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
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 incidents, 2 attention+health, 3 monitors

// Every incident row of the open dialog: its words whole, its title not squeezed, nothing out of the row, and where
// its times are (under the title, or beside it).
const rowsOf = (det) =>
  det.evaluate((host) => {
    const root = host.shadowRoot;
    const out = [];
    for (const li of root?.querySelectorAll("dialog[open] li.inc") ?? []) {
      const n = li.querySelector(".n");
      const s = li.querySelector(".s");
      if (!n) continue;
      const split = [];
      const walker = document.createTreeWalker(n, NodeFilter.SHOW_TEXT);
      for (let t = walker.nextNode(); t; t = walker.nextNode()) {
        for (const m of t.data.matchAll(/\S+/g)) {
          if (m[0].length > 24) continue; // a URL may break; a word never
          const r = document.createRange();
          r.setStart(t, m.index);
          r.setEnd(t, m.index + m[0].length);
          if (new Set([...r.getClientRects()].filter((x) => x.width > 0).map((x) => Math.round(x.top))).size > 1) split.push(m[0]);
        }
      }
      const lr = li.getBoundingClientRect();
      const out1 = [...li.querySelectorAll("*")].filter((el) => {
        const e = el.getBoundingClientRect();
        return e.width > 0 && (e.right > lr.right + 1 || e.left < lr.left - 1);
      });
      const nr = n.getBoundingClientRect();
      const sr = s?.getBoundingClientRect();
      out.push({ title: n.textContent.trim(), split, nWidth: Math.round(nr.width), outside: out1.length, below: !!sr && sr.top >= nr.bottom - 1, scrolls: li.scrollWidth > li.clientWidth + 1 });
    }
    return out;
  });

const DIALOGS = [
  ["System health", "scenario=owner&variant=sysint", (pg) => card(pg, 2).locator("button.wtile", { hasText: /System health|Sistemos būklė|Systemzustand/ }).first(), (pg) => card(pg, 2).locator("watchfor-detail")],
  ["a monitor (Website)", "scenario=demo", (pg) => card(pg, 3).locator(".mtile", { hasText: "Website" }).first(), (pg) => card(pg, 3).locator("watchfor-detail")],
];
for (const [what, q, tile, det] of DIALOGS) {
  for (const lang of ["en", "lt", "de"]) {
    for (const width of [390, 768, 1440]) {
      const pg = await browser.newPage({ viewport: { width, height: 1000 } });
      pg.on("pageerror", (e) => check(`no page errors (${q} ${lang} ${width})`, false, e.message));
      await pg.goto(`${base}?view=v2&push=0&${q}&lang=${lang}&theme=light`);
      await pg.waitForFunction(() => window.__wf?.ready === true);
      await pg.waitForTimeout(500);
      await tile(pg).click();
      await pg.waitForTimeout(900);
      const rows = await rowsOf(det(pg));
      const label = `${what} ${lang} ${width}`;
      const bad = rows.filter((r) => r.split.length || r.outside || r.scrolls || r.nWidth < 100);
      check(
        `${label}: ${rows.length} incident rows, titles wrap at words (none split, none squeezed), nothing out of its row`,
        rows.length > 0 && !bad.length,
        bad.map((r) => `"${r.title}" split [${r.split.join(", ")}] width ${r.nWidth} outside ${r.outside}`).join("; ") || rows.map((r) => `${r.nWidth} px`).join("/"),
      );
      if (width === 390) check(`${label}: on a phone, when and how long go under the title`, rows.every((r) => r.below), rows.map((r) => String(r.below)).join("/"));
      await pg.close();
    }
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} incident row check(s) failed` : "incident rows: titles wrap at words, times under them on a phone");
process.exitCode = failed ? 1 : 0;
