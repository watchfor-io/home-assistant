// Nothing sticks out of its tile: every tile, light/dark, 390/768/1440/2560, every card language (LANGS=en,de to narrow).
// 0.7 batch 2: and nothing is cut off (no ellipsis, no clamp) where a tile or a Home health line says something.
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
// 0.7 batch 2: nothing cut off either ("23 devices offline · 3 l…"). Device health with big, realistic numbers (123
// offline, 37 low and 4 critical batteries), Homes off and a connection that can't add the home (the long Home health
// lines), in EN/LT/DE at 1440/1280/768/390: every watch tile's line, every KPI's value and line, every Home health
// note. Each fits its box: no ellipsis, no clamp, nothing clipped.
const CUT = [".wtile .ws", ".wtile .wn", ".kpi .k-value", ".kpi .k-sub", ".hh-note .hh-title", ".hh-note .hh-sub"];
let cut = 0;
for (const variant of ["&bignums=1", "&bignums=1&homesoff=1", "&bignums=1&homeblocked=1", "&bignums=1&overlimit=5"]) {
  for (const lang of (process.env.CUT_LANGS || "en,lt,de").split(",")) {
    for (const width of [1440, 1280, 768, 390]) {
      const page = await browser.newPage({ viewport: { width, height: 1000 } });
      await page.goto(`${base}?view=v2&scenario=owner${variant}&lang=${lang}&theme=light&push=0`);
      await page.waitForFunction(() => window.__wf?.ready === true);
      await page.waitForTimeout(400);
      const found = await page.evaluate((sels) => {
        const out = [];
        let seen = 0;
        for (const card of document.querySelectorAll("watchfor-panel-card")) {
          for (const el of card.shadowRoot?.querySelectorAll(sels.join(",")) ?? []) {
            if (!el.getBoundingClientRect().width) continue;
            seen++;
            const cs = getComputedStyle(el);
            const clipped = cs.overflow !== "visible" || cs.overflowX !== "visible" || cs.overflowY !== "visible";
            if (cs.textOverflow === "ellipsis" && clipped && el.scrollWidth > el.clientWidth + 1) out.push(`${el.className}: "${el.textContent}" ends in …`);
            else if (clipped && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) out.push(`${el.className}: "${el.textContent}" is clipped`);
          }
        }
        return { out, seen };
      }, CUT);
      const label = `cut${variant}/${lang}/${width}`;
      // Device health's line itself is there and says it short ("123 offline …").
      const dh = await page.evaluate(() => {
        for (const card of document.querySelectorAll("watchfor-panel-card")) {
          for (const tile of card.shadowRoot?.querySelectorAll(".wtile") ?? []) {
            if (tile.querySelector(".wn")?.textContent?.includes("Device health")) return tile.querySelector(".ws")?.textContent ?? "";
          }
        }
        return "";
      });
      if (found.out.length || !found.seen || !dh.startsWith("123 ")) {
        cut++;
        console.log(`FAIL  ${label}: ${JSON.stringify(dh)} ${found.out.slice(0, 3).join("; ")}`);
      } else console.log(`PASS  ${label} (${found.seen} lines, Device health: ${dh})`);
      await page.close();
    }
  }
}
failed += cut;

await browser.close();
server.close();
console.log(failed ? `${failed} layout(s) overflow or cut off` : "no overflow anywhere, nothing cut off");
process.exitCode = failed ? 1 : 0;
