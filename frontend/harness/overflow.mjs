// Nothing sticks out of its tile: every tile, light/dark, 390/768/1440/2560, every card language (LANGS=en,de to narrow).
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
const TILES = [".wtile", ".mtile", ".kpi", ".att-row", ".inc-row", ".hrow", ".crow", ".hh-note"];
let failed = 0;
// 0.7: "&overlimit=5" (watches over the home's check limit, a line in Home health) next to the variants.
for (const variant of ["", "unack", "twoinc", "abandoned", "&overlimit=5"]) {
  for (const lang of (process.env.LANGS || "en,lt,de,nl,fr,pl,es,pt,pt-BR").split(",")) {
    for (const theme of ["light", "dark"]) {
      for (const width of [390, 768, 1440, 2560]) {
        const page = await browser.newPage({ viewport: { width, height: 1000 } });
        await page.goto(`${base}?view=v2&scenario=owner${variant.startsWith("&") ? variant : variant ? `&variant=${variant}` : ""}&lang=${lang}&theme=${theme}&push=0`);
        await page.waitForFunction(() => window.__wf?.ready === true);
        await page.waitForTimeout(500);
        const bad = await page.evaluate((sels) => {
          const out = [];
          for (const card of document.querySelectorAll("watchfor-panel-card")) {
            for (const tile of card.shadowRoot?.querySelectorAll(sels.join(",")) ?? []) {
              const r = tile.getBoundingClientRect();
              if (!r.width) continue;
              for (const el of tile.querySelectorAll("*")) {
                // Screen-reader-only text is clipped to 1 px on purpose.
                if (el.closest(".visually-hidden")) continue;
                const e = el.getBoundingClientRect();
                if (!e.width || !e.height) continue;
                // What is actually painted: cut by every ancestor (inside the tile) that clips its overflow.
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
          }
          return out;
        }, TILES);
        const label = `${variant || "default"}/${lang}/${theme}/${width}`;
        if (bad.length) {
          failed++;
          console.log(`FAIL  ${label}: ${bad.slice(0, 4).join("; ")}`);
        } else console.log(`PASS  ${label}`);
        await page.close();
      }
    }
  }
}
await browser.close();
server.close();
console.log(failed ? `${failed} layout(s) overflow` : "no overflow anywhere");
process.exitCode = failed ? 1 : 0;
