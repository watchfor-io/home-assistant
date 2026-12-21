// 0.6.7 in a real browser (mock hass): with "Administrators only", a user who isn't one sees the home's health and
// one plain line saying why; never "Open incidents: None" or monitor tiles that aren't true for the organization.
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
for (const [q, hidden] of [["scenario=owner&admin=0&monitorshidden=1", true], ["scenario=owner&admin=0", false]]) {
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  const hero = pg.locator("watchfor-panel-card").first();
  const kpis = (await hero.locator("button.kpi .k-title").allTextContents()).map((x) => x.trim());
  const note = hero.locator(".hidden-note");
  if (hidden) {
    check("admins only: no Open incidents / Monitors / Servers tiles", !kpis.some((k) => /Open incidents|Monitors|Servers|Expiring/.test(k)), kpis.join(","));
    check("…Home Assistant and Home health stay", kpis.includes("Home Assistant") && kpis.includes("Home health"), kpis.join(","));
    check("…one line says why", /Only Home Assistant administrators can see this organization/.test((await note.textContent()) ?? ""));
    check("…the watches are all there", (await pg.locator("watchfor-panel-card").nth(2).locator("button.wtile").count()) > 0);
    const ph = (await hero.locator("input[type=search], input.search, input").first().getAttribute("placeholder")) ?? "";
    check("…search doesn't promise monitors", ph === "Search watches and devices…", ph);
  } else {
    check("everyone: the tiles as before, no note", kpis.some((k) => /Open incidents/.test(k)) && (await note.count()) === 0, kpis.join(","));
  }
  await pg.close();
}
{
  // 0.6.7: the Home health tile says why in the watches' own words (seen on a real home).
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=unavail`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  const sub = (await pg.locator("watchfor-panel-card").first().getByRole("button", { name: /^Home health/ }).locator(".k-sub").textContent()) ?? "";
  // 0.7.3 (variant A1): counted, never named in the tile.
  check("Home health counts the reason ('2 sensors unavailable'), not 'waiting for first check'", /2 sensors unavailable/.test(sub) && !/Smoke|first check/.test(sub), sub);
  await pg.close();
}
await browser.close();
server.close();
console.log(failed ? `${failed} check(s) failed` : "all checks passed");
process.exit(failed ? 1 : 0);
