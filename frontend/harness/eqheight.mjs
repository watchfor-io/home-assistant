// "Needs attention" and "Home health" side by side are always the same height; stacked (phone, narrow) each keeps
// its own. Every all-clear case and the problems state, light/dark, 390/1440/1920/2560, en + lt (LANGS to change).
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
const VARIANTS = ["allclear-tip", "allclear-items", "allclear-empty", "allclear-many", "allok", "", "unack"];
let failed = 0;
for (const variant of VARIANTS) {
  for (const lang of (process.env.LANGS || "en,lt").split(",")) {
    for (const theme of ["light", "dark"]) {
      for (const width of [390, 1440, 1920, 2560]) {
        const page = await browser.newPage({ viewport: { width, height: 1000 } });
        await page.goto(`${base}?view=v2&scenario=owner${variant ? `&variant=${variant}` : ""}&lang=${lang}&theme=${theme}&push=0`);
        await page.waitForFunction(() => window.__wf?.ready === true);
        await page.waitForTimeout(500);
        const r = await page.evaluate(() => {
          for (const card of document.querySelectorAll("watchfor-panel-card")) {
            const row = card.shadowRoot?.querySelector(".row.eq");
            if (!row) continue;
            const [a, b] = [...row.querySelectorAll(":scope > .panel")].map((p) => p.getBoundingClientRect());
            if (!a || !b) return { error: "two panels expected" };
            // Tip (if any) sits at the bottom of the attention panel.
            const tip = row.querySelector(".xtip")?.getBoundingClientRect();
            return { side: Math.abs(a.top - b.top) < 1 && b.left > a.right - 1, ha: a.height, hb: b.height, tipGap: tip ? Math.round(a.bottom - tip.bottom) : null };
          }
          return { error: "no Needs attention + Home health row" };
        });
        const label = `${variant || "problems"}/${lang}/${theme}/${width}`;
        if (r.error) {
          failed++;
          console.log(`FAIL  ${label}: ${r.error}`);
        } else if (r.side && Math.abs(r.ha - r.hb) > 1) {
          failed++;
          console.log(`FAIL  ${label}: side by side, ${Math.round(r.ha)} vs ${Math.round(r.hb)} px`);
        } else if (r.side && r.tipGap !== null && r.tipGap > 20) {
          failed++;
          console.log(`FAIL  ${label}: the tip floats ${r.tipGap} px above the bottom`);
        } else console.log(`PASS  ${label}: ${r.side ? `side by side ${Math.round(r.ha)} px` : `stacked ${Math.round(r.ha)} + ${Math.round(r.hb)} px`}`);
        await page.close();
      }
    }
  }
}
await browser.close();
server.close();
process.exit(failed ? 1 : 0);
