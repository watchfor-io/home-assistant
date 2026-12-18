// 0.6.5 screenshots: failing integrations, the long-offline nudge, the header, the start grace, System health's
// settings, the Watches dialog, Ignored & paused, long LT/DE names and keyboard focus. The same cases run on an
// older build ("before"): a step that doesn't exist there is skipped and the shot taken as it is.
// Usage: OUT=/path [CASES=a,b] [WIDTHS=1440,768,390] [THEMES=light,dark] node harness/shots-065.mjs
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { serve } from "./serve.mjs";

const out = process.env.OUT;
if (!out) throw new Error("OUT=/path");
mkdirSync(out, { recursive: true });
const only = (process.env.CASES ?? "").split(",").filter(Boolean);
const widths = (process.env.WIDTHS ?? "1440,768,390").split(",").map(Number);
const themes = (process.env.THEMES ?? "light,dark").split(",");
const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();

const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n);
const tryDo = async (fn) => {
  try {
    await fn();
    return true;
  } catch {
    return false;
  }
};
const openSys = async (pg) => {
  const row = card(pg, 2).locator("li.att-row", { hasText: "System health" });
  if (!(await row.locator("watchfor-entry-row").count())) await row.locator("button.att-hit").click({ timeout: 2000 });
  await pg.waitForTimeout(250);
};
const att = (pg) => card(pg, 2).locator(".att-panel");
const health = (pg) => card(pg, 2).locator("section.panel:not(.att-panel)").first();
const dialogBox = (pg, sel) => card(pg, 2).locator(sel);

// name → [query, steps(pg), target(pg)]
const CASES = {
  att: ["scenario=owner&variant=sysint", openSys, att],
  "att-menu": [
    "scenario=owner&variant=sysint",
    async (pg) => {
      await openSys(pg);
      await card(pg, 2).locator("li.att-row", { hasText: "System health" }).locator("watchfor-entry-row watchfor-ignore button.ign").click({ timeout: 2000 });
      await pg.waitForTimeout(300);
    },
    null,
  ],
  "att-ha-full": [
    "scenario=owner&variant=sysint",
    async (pg) => {
      await openSys(pg);
      await card(pg, 2).locator("li.att-row", { hasText: "System health" }).locator("watchfor-entry-row button.ha").click({ timeout: 2000 });
      await pg.waitForTimeout(200);
    },
    att,
  ],
  "att-focus": [
    "scenario=owner&variant=sysint",
    async (pg) => {
      await openSys(pg);
      await card(pg, 2).locator("li.att-row", { hasText: "System health" }).locator("watchfor-entry-row").getByRole("link", { name: /^Open device/ }).focus({ timeout: 2000 });
      await pg.keyboard.press("Tab");
      await pg.keyboard.press("Shift+Tab");
      await pg.waitForTimeout(150);
    },
    att,
  ],
  "att-long-lt": ["scenario=owner&variant=sysint-long&lang=lt", openSys, att],
  "att-long-de": ["scenario=owner&variant=sysint-long&lang=de", openSys, att],
  hero: ["scenario=owner&variant=sysint", null, (pg) => card(pg, 0)],
  "hero-allok": ["scenario=owner&variant=allok", null, (pg) => card(pg, 0)],
  "home-health": ["scenario=owner&variant=sysint", null, health],
  start: ["scenario=owner&variant=sysint-start", null, (pg) => pg.locator("body")],
  "start-dialog": [
    "scenario=owner&variant=sysint-start",
    async (pg) => {
      await health(pg).locator("button.wtile", { hasText: "System health" }).first().click({ timeout: 2000 });
      await pg.waitForTimeout(600);
    },
    null,
  ],
  "sys-dialog": [
    "scenario=owner&variant=sysint",
    async (pg) => {
      await health(pg).locator("button.wtile", { hasText: "System health" }).first().click({ timeout: 2000 });
      await pg.waitForTimeout(900);
    },
    null,
  ],
  "sys-settings": [
    "scenario=owner&variant=sysint",
    async (pg) => {
      await health(pg).locator("button.wtile", { hasText: "System health" }).first().click({ timeout: 2000 });
      await pg.waitForTimeout(600);
      await dialogBox(pg, "watchfor-detail").getByRole("button", { name: "Edit this watch" }).click({ timeout: 2000 });
      await pg.waitForTimeout(500);
    },
    null,
  ],
  watches: [
    "scenario=owner&variant=sysint",
    async (pg) => {
      await health(pg).locator(".pfoot").getByRole("button", { name: "Edit watches" }).click({ timeout: 2000 });
      await pg.waitForTimeout(500);
    },
    null,
  ],
  "add-watch": [
    "scenario=owner&variant=sysint",
    async (pg) => {
      await health(pg).locator(".pfoot").getByRole("button", { name: "Add a watch" }).click({ timeout: 2000 });
      await pg.waitForTimeout(500);
    },
    null,
  ],
  review: [
    "scenario=owner&variant=sysint",
    async (pg) => {
      await health(pg).locator(".pfoot").getByRole("button", { name: "Review" }).click({ timeout: 2000 });
      await pg.waitForTimeout(400);
    },
    null,
  ],
};

for (const [name, [query, steps, target]] of Object.entries(CASES)) {
  if (only.length && !only.includes(name)) continue;
  for (const theme of themes) {
    for (const width of widths) {
      const pg = await browser.newPage({ viewport: { width, height: 1000 }, deviceScaleFactor: 1 });
      await pg.goto(`${base}?view=v2&push=0&theme=${theme}&${query}`);
      await pg.waitForFunction(() => window.__wf?.ready === true);
      await pg.waitForTimeout(900);
      const ok = steps ? await tryDo(() => steps(pg)) : true;
      const file = `${out}/${name}-${theme}-${width}${ok ? "" : "-nostep"}.png`;
      if (target) await target(pg).screenshot({ path: file });
      else await pg.screenshot({ path: file });
      await pg.close();
    }
  }
  console.log(name);
}
await browser.close();
server.close();
