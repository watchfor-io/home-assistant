// Screenshots of the dashboard (harness, invented demo data) for review: every case in light and dark,
// desktop 1440 and phone 390. Usage: OUT=/path [PREFIX=after] [CASES=a,b] node harness/shots-v3.mjs
import { mkdirSync } from "node:fs";
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const out = process.env.OUT;
if (!out) throw new Error("OUT=<dir> is required");
mkdirSync(out, { recursive: true });
const prefix = process.env.PREFIX ?? "after";
const only = (process.env.CASES ?? "").split(",").filter(Boolean);

// name → [harness query, KPI tile to click (accessible name) or null, extra action]
const CASES = {
  overview: ["view=v2&scenario=owner", null],
  "tile-monitors": ["view=v2&scenario=owner", /^Monitors/],
  "tile-health": ["view=v2&scenario=owner", /^Home health/],
  "tile-ha": ["view=v2&scenario=owner", /^Home Assistant/],
  "tile-servers": ["view=v2&scenario=owner", /^Servers/],
  "tile-incidents": ["view=v2&scenario=owner", /^Open incidents/],
  "tile-expiring": ["view=v2&scenario=owner", /^Expiring soon/],
  "incident-unack": ["view=v2&scenario=owner&variant=unack", null],
  "all-ok": ["view=v2&scenario=owner&variant=allok", null],
  "all-ok-tile-monitors": ["view=v2&scenario=owner&variant=allok", /^Monitors/],
  "no-servers": ["view=v2&scenario=owner&variant=nohosts", null],
  "no-monitors": ["view=v2&scenario=owner&variant=nomonitors", null],
  "no-certs": ["view=v2certs&scenario=owner&variant=nocerts", null],
  "certs-reading": ["view=v2certs&scenario=owner&variant=reading", null],
  certificates: ["view=v2certs&scenario=owner", null],
  "many-monitors": ["view=v2&scenario=owner&variant=big", /^Monitors/],
  "search-and-filter": ["view=v2&scenario=owner", /^Monitors/, "shop"],
  "error-state": ["view=v2&scenario=error", null],
  "two-incidents": ["view=v2&scenario=owner&variant=twoinc", /^Open incidents/],
  "resolve-confirm": ["view=v2&scenario=owner&variant=twoinc", /^Open incidents/, "@resolve"],
  "lithuanian": ["view=v2&scenario=owner&lang=lt", null],
  // 0.3.1
  "warning-amber": ["view=v2&scenario=warning", null],
  recovering: ["view=v2&scenario=recovering", null],
  "resolved-still": ["view=v2&scenario=resolvedstill", null, null, { watchfor_resolved: { "entry_demo:w:device_health": "@now" } }],
  "resolved-still-lt": ["view=v2&scenario=resolvedstill&lang=lt", null, null, { watchfor_resolved: { "entry_demo:w:device_health": "@now" } }],
  // 0.4.0: sensor groups (the water leak watch's detail dialog)
  "sensor-groups": ["view=v2&scenario=owner&variant=sensorgroups", null, "@open:Water leak"],
  "sensor-groups-lt": ["view=v2&scenario=owner&variant=sensorgroups&lang=lt", null, "@open:Water leak"],
  // 0.4.5: all clear — coming up, recently, one tip; Needs attention and Home health the same height
  "allclear-items": ["view=v2&scenario=owner&variant=allclear-items", null],
  "allclear-tip": ["view=v2&scenario=owner&variant=allclear-tip", null],
  "allclear-empty": ["view=v2&scenario=owner&variant=allclear-empty", null],
  "allclear-many-watches": ["view=v2&scenario=owner&variant=allclear-many", null],
  "allclear-tip-lt": ["view=v2&scenario=owner&variant=allclear-tip&lang=lt", null],
  "allclear-items-lt": ["view=v2&scenario=owner&variant=allclear-items&lang=lt", null],
  problems: ["view=v2&scenario=owner", null],
  "problems-lt": ["view=v2&scenario=owner&lang=lt", null],
};
// WIDTHS=1440,2560,390 for more sizes (default desktop and phone).
const WIDTHS = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
for (const [name, [query, tile, typed, storage]] of Object.entries(CASES)) {
  if (only.length && !only.includes(name)) continue;
  for (const theme of ["light", "dark"]) {
    for (const width of WIDTHS) {
      const page = await browser.newPage({ viewport: { width, height: width > 500 ? 1000 : 900 }, deviceScaleFactor: width > 500 ? 1 : 2 });
      if (storage) {
        await page.addInitScript((items) => {
          for (const [k, v] of Object.entries(items)) {
            const value = Object.fromEntries(Object.entries(v).map(([key, at]) => [key, at === "@now" ? Date.now() : at]));
            localStorage.setItem(k, JSON.stringify(value));
          }
        }, storage);
      }
      await page.goto(`${base}?${query}&theme=${theme}&push=0`);
      await page.waitForFunction(() => window.__wf?.ready === true);
      await page.waitForTimeout(700);
      if (tile) {
        const btn = page.locator("watchfor-panel-card").first().getByRole("button", { name: tile });
        if (await btn.count()) await btn.first().click();
        await page.waitForTimeout(250);
      }
      if (typed && typed.startsWith("@open:")) {
        // Open a watch's detail dialog (Home Assistant panel row).
        await page.locator("watchfor-panel-card").nth(2).locator("button.wtile", { hasText: typed.slice(6) }).first().click();
        await page.waitForTimeout(500);
        await page.locator("watchfor-panel-card").nth(2).locator("watchfor-detail details.sg-list summary").click();
        await page.waitForTimeout(250);
      } else if (typed === "@resolve") {
        await page.locator("watchfor-panel-card").nth(1).getByRole("button", { name: /^Resolve: Shop API: Status code/ }).click();
        await page.waitForTimeout(400);
      } else if (typed) {
        await page.locator("watchfor-panel-card").first().locator("input").fill(typed);
        await page.waitForTimeout(250);
        await page.locator("body").click({ position: { x: 2, y: 2 } });
        await page.waitForTimeout(200);
      }
      await page.screenshot({ path: `${out}/${prefix}-${name}-${theme}-${width}.png`, fullPage: true });
      await page.close();
    }
  }
}
await browser.close();
server.close();
console.log("shots written to", out);
