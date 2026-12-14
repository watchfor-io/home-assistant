// Real Home Assistant (local dev pod on 127.0.0.1:18123, mock WatchFor API): 0.5.0 Repairs, options and dashboard.
// Usage: OUT=/dir ENV_FILE=/path/ha-test.env SHOTS=a,b node harness/ha050-shots.mjs  (credentials never printed)
import { readFileSync, mkdirSync } from "node:fs";
import { chromium } from "@playwright/test";

const out = process.env.OUT;
mkdirSync(out, { recursive: true });
const env = Object.fromEntries(readFileSync(process.env.ENV_FILE, "utf8").split("\n").filter((l) => l.includes("=")).map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1).trim()]));
const URL = "http://127.0.0.1:18123";
const only = (process.env.SHOTS ?? "").split(",").filter(Boolean);
const want = (n) => !only.length || only.includes(n);

const browser = await chromium.launch();
async function session(theme, width = 1280) {
  const ctx = await browser.newContext({ viewport: { width, height: 900 }, colorScheme: theme, locale: "en-GB" });
  const page = await ctx.newPage();
  await page.goto(URL + "/");
  await page.locator('input[autocomplete="username"], input[name="username"]').first().fill(env.HA_USER);
  await page.locator('input[type="password"]').first().fill(env.HA_PASSWORD);
  await page.keyboard.press("Enter");
  await page.waitForURL(/lovelace|home|overview|dashboard/, { timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(2500);
  return { ctx, page };
}
const shot = async (page, name) => {
  await page.waitForTimeout(900);
  await page.screenshot({ path: `${out}/${name}.png` });
  console.log("shot", name);
};
async function openIssue(page, text) {
  await page.goto(URL + "/config/repairs");
  await page.waitForTimeout(2500);
  await page.getByText(text).filter({ visible: true }).first().click({ force: true });
  await page.waitForTimeout(2000);
}

for (const theme of ["light", "dark"]) {
  const { ctx, page } = await session(theme);
  if (want("repairs")) {
    await page.goto(URL + "/config/repairs");
    await shot(page, `ha-repairs-list-${theme}`);
  }
  if (want("gone")) {
    await openIssue(page, /no longer in Home Assistant/);
    await shot(page, `ha-repairs-gone-menu-${theme}`);
    await page.getByText(/Replace it with another sensor/).filter({ visible: true }).first().click();
    await shot(page, `ha-repairs-gone-replace-${theme}`);
    await page.keyboard.press("Escape");
  }
  if (want("z2m")) {
    await openIssue(page, /Zigbee2MQTT won.t tell/);
    await shot(page, `ha-repairs-z2m-menu-${theme}`);
    await page.getByText("Turn on", { exact: true }).filter({ visible: true }).first().click();
    await shot(page, `ha-repairs-z2m-confirm-${theme}`);
    await page.keyboard.press("Escape");
  }
  if (want("options")) {
    await page.goto(URL + "/config/integrations/integration/watchfor");
    await page.waitForTimeout(2500);
    await page.getByRole("button", { name: /configure/i }).first().click();
    await page.waitForTimeout(1500);
    await shot(page, `ha-options-menu-${theme}`);
    await page.getByText("When sensors disappear", { exact: true }).filter({ visible: true }).first().click();
    await shot(page, `ha-options-gone-${theme}`);
    await page.keyboard.press("Escape");
  }
  if (want("dashboard")) {
    await page.goto(URL + "/watchfor/watchfor");
    await page.waitForTimeout(4000);
    await page.screenshot({ path: `${out}/ha-dashboard-${theme}.png`, fullPage: true });
    console.log("shot", `ha-dashboard-${theme}`);
    await page.locator("button.wtile", { hasText: "Water leak" }).first().click();
    await shot(page, `ha-dashboard-water-leak-${theme}`);
  }
  await ctx.close();
}
await browser.close();
