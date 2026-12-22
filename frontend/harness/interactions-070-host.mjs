// 0.7 in a real browser (mock hass): the Host tile (CPU · RAM · Disk, amber past a limit), a crossed limit as a
// Needs attention line and the headline, the dialog (24-hour lines from Home Assistant's statistics, the peak,
// the numbers, the limits), "Change limits" (Settings › Host limits, "‹" back to the dialog, unsaved edits ask),
// "Open in Home Assistant" (Hardware, Home Assistant OS only, a history entry that names the panel), an install
// without a source (no tile; how to get one), keyboard and the dialog rules (Escape, a click outside).
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";
import { heroVsBlock } from "./hero-075.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};
const PANEL = "/harness/index.html";
const open = async (q, viewport = { width: 1440, height: 1000 }) => {
  const pg = await browser.newPage({ viewport });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=allok&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 needs attention (0.7.5: incidents in it), 2 Home health
const tile = (pg) => card(pg, 0).locator("button.host-tile");
const dialog = (pg) => card(pg, 0).locator("watchfor-host-dialog dialog");
const isOpen = (loc) => loc.evaluate((d) => d.open).catch(() => false);
const text = async (loc) => ((await loc.textContent()) ?? "").replace(/\s+/g, " ").trim();
const state = (pg) => pg.evaluate(() => [...window.__wf.hassCache.values()][0].state);
const sent = (pg) =>
  pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));

// ---------------------------------------------------------------- the tile, all within limits
{
  const pg = await open("host=ok");
  const t = tile(pg);
  check("the Host tile is in the top row", (await t.count()) === 1);
  const titles = await card(pg, 0).locator(".kpis > .kpi .k-title").allTextContents();
  check("…after Home Assistant and Home health", titles.slice(0, 3).join("|") === "Home Assistant|Home health|Host", titles.join("|"));
  check("…six tiles: the row knows (2 × 3 under ~1280 px)", (await card(pg, 0).locator(".kpis.n6").count()) === 1);
  check("…CPU · RAM · Disk with their %", (await text(t.locator(".hbars"))) === "CPU 12% RAM 41% Disk 63%", await text(t.locator(".hbars")));
  check("…green within the limits", (await t.locator(".hb.tone-success").count()) === 3);
  check("…a screen reader hears the numbers", (await t.getAttribute("aria-label")) === "Home Assistant host: CPU 12%, RAM 41%, Disk 63%. Details");
  check("…no filter: it opens a dialog", (await t.getAttribute("aria-haspopup")) === "dialog" && (await t.getAttribute("aria-pressed")) === null);
  check("the headline stays All good", (await text(card(pg, 0).locator(".headline"))).endsWith("All good"));
  check("no Needs attention line", (await card(pg, 1).locator("li.host-row").count()) === 0);

  // A sensor's new value moves the bar (the numbers come from Home Assistant's states).
  await pg.evaluate(() => {
    const h = [...window.__wf.hassCache.values()][0].hass;
    h.states["sensor.home_assistant_host_cpu"] = { ...h.states["sensor.home_assistant_host_cpu"], state: "57.4" };
    for (const c of document.querySelectorAll("watchfor-panel-card")) {
      c.hass = { ...h };
      c.requestUpdate();
    }
  });
  await pg.waitForTimeout(200);
  check("a new sensor value shows at once", (await text(t.locator(".hbars"))).startsWith("CPU 57%"), await text(t.locator(".hbars")));

  // ------------------------------------------------------------ the dialog
  await t.click();
  await pg.waitForTimeout(500);
  const d = dialog(pg);
  check("a click opens the Home Assistant host dialog", await isOpen(d));
  check("…its title", (await text(d.locator("h2"))) === "Home Assistant host");
  check("…what it runs and how fresh", (await text(d.locator(".sub"))) === "Home Assistant OS · updated just now", await text(d.locator(".sub")));
  const st = await state(pg);
  const ask = (st.statistics ?? [])[0];
  check("the 24-hour lines are Home Assistant's own statistics of the sensors", ask?.period === "5minute" && ask.statistic_ids.length === 3 && ask.statistic_ids.includes("sensor.home_assistant_host_cpu"), JSON.stringify(ask));
  check("…three lines", (await d.locator("svg.line path").count()) === 3);
  // The peak may be yesterday (after midnight): then its date leads the time.
  check("…each with its peak and time", /^24 h · peak \d+% at ([A-Z][a-z]{2} \d{1,2}, )?\d\d:\d\d$/.test(await text(d.locator(".metric").first().locator(".cap"))), await text(d.locator(".metric").first().locator(".cap")));
  check("…a screen reader name on each line", ((await d.locator("svg.line").first().getAttribute("aria-label")) ?? "").startsWith("CPU, 24 h · peak"));
  const foot = await d.locator(".metric .mfoot").allTextContents();
  check("memory: 3.3 of 8 GB used", foot[1]?.includes("3.3 of 8 GB used"), foot[1]);
  check("disk: 11.4 GB free of 31 GB · database 1.2 GB", foot[2]?.includes("11.4 GB free of 31 GB · database 1.2 GB"), foot[2]);
  check("the limits: Alert at ≥ 90% for 15 min", foot[0]?.includes("Alert at ≥ 90% for 15 min"), foot[0]);
  check("…the disk's: or < 2 GB free", foot[2]?.includes("Alert at ≥ 90% or < 2 GB free"), foot[2]);
  check("Change limits (an admin) and Open in Home Assistant", (await d.getByRole("button", { name: "Change limits" }).count()) === 1 && (await d.getByRole("button", { name: "Open in Home Assistant" }).count()) === 1);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  check("Escape closes it", !(await isOpen(d)));
  await t.click();
  await pg.waitForTimeout(400);
  await pg.mouse.click(8, 990);
  await pg.waitForTimeout(250);
  check("a click outside closes it", !(await isOpen(d)));

  // ------------------------------------------------------------ Change limits → Settings › Host limits
  await t.click();
  await pg.waitForTimeout(400);
  await d.getByRole("button", { name: "Change limits" }).click();
  await pg.waitForTimeout(500);
  const s = card(pg, 0).locator("watchfor-settings dialog");
  check("Change limits opens Settings › Host limits", (await isOpen(s)) && (await text(s.locator("h2"))) === "Host limits");
  check("…the host dialog closed", !(await isOpen(d)));
  const cpu = s.getByRole("spinbutton", { name: "CPU: Alert at (%)" });
  check("…every field has a name (CPU: Alert at (%))", (await cpu.count()) === 1 && (await cpu.inputValue()) === "90");
  check("…the disk's free space in GB", (await s.getByRole("spinbutton", { name: "Disk: or under (GB free)" }).inputValue()) === "2");
  check("…the database limit off, today's size beside it", !(await s.getByRole("checkbox", { name: "Alert above" }).isChecked()) && (await text(s)).includes("now 1.2 GB"));
  await cpu.fill("85");
  await s.getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(200);
  check("‹ with an unsaved edit asks first", (await s.locator(".unsaved").count()) === 1);
  await s.getByRole("button", { name: "Discard" }).click();
  await pg.waitForTimeout(500);
  check("…Discard: back to the host dialog", (await isOpen(d)) && !(await isOpen(s)));
  check("…nothing sent", (await sent(pg)).length === 0);
  await d.getByRole("button", { name: "Change limits" }).click();
  await pg.waitForTimeout(500);
  check("…the edit is gone", (await s.getByRole("spinbutton", { name: "CPU: Alert at (%)" }).inputValue()) === "90");
  await s.getByRole("spinbutton", { name: "CPU: Alert at (%)" }).fill("85");
  await s.getByRole("spinbutton", { name: "Memory: for (min)" }).fill("30");
  await s.getByRole("checkbox", { name: "Alert above" }).check();
  await s.getByRole("spinbutton", { name: "Database: Alert above (GB)" }).fill("4");
  await s.getByRole("spinbutton", { name: "Disk: Alert at (%)" }).fill("100");
  check("an impossible value can't be saved", await s.getByRole("button", { name: "Save" }).isDisabled());
  await s.getByRole("spinbutton", { name: "Disk: Alert at (%)" }).fill("95");
  await s.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(700);
  const changes = (await sent(pg)).at(-1)?.host_resources;
  check(
    "Save sends the limits in %, min and GB",
    JSON.stringify(changes) === JSON.stringify({ enabled: true, cpu_pct: 85, cpu_for_min: 15, mem_pct: 90, mem_for_min: 30, disk_pct: 95, disk_free_min_gb: 2, db_max_gb: 4 }),
    JSON.stringify(changes),
  );
  check("…and the dialog closes", !(await isOpen(s)));
  await t.click();
  await pg.waitForTimeout(500);
  const foot2 = await d.locator(".metric .mfoot").allTextContents();
  check("the dialog shows the new limits", foot2[0]?.includes("Alert at ≥ 85% for 15 min") && foot2[1]?.includes("for 30 min") && foot2[2]?.includes("database 1.2 GB, alert above 4 GB"), foot2.join(" | "));

  // ------------------------------------------------------------ Open in Home Assistant
  await d.getByRole("button", { name: "Open in Home Assistant" }).click();
  await pg.waitForTimeout(200);
  const where = await pg.evaluate(() => ({ path: location.pathname, from: history.state?.from ?? null }));
  check("Open in Home Assistant → Settings › System › Hardware", where.path === "/config/hardware", where.path);
  check("…a history entry that names the panel (HA's back arrow returns)", where.from === PANEL, String(where.from));
  await pg.goBack();
  await pg.waitForTimeout(150);
  check("…browser Back returns to the panel", (await pg.evaluate(() => location.pathname)) === PANEL);
  await pg.close();
}

// ---------------------------------------------------------------- a crossed limit
{
  const pg = await open("host=disk");
  const t = tile(pg);
  check("disk over its limit: the tile turns amber", (await t.getAttribute("class"))?.includes("tone-warning"));
  check("…only the disk's bar", (await t.locator(".hb.tone-warning").count()) === 1 && (await text(t.locator(".hb.tone-warning"))).startsWith("Disk"));
  // QA 2: the limit it crossed, the free space with it.
  // QA: one thing: the thing itself (never "1 needs attention: …").
  // 0.7.3 (owner, variant A1): a status only; the disk's sentence is in Needs attention.
  // 0.7.5 (owner): "Needs attention" with the block's badge (amber), no names.
  const hv = await heroVsBlock(pg);
  check("the headline: 'Needs attention' with the block's amber badge, no names", hv.same && hv.tone === "warning" && !/Disk/.test(await text(card(pg, 0).locator(".headline"))), hv.text);
  check("…nothing under it", (await card(pg, 0).locator(".subline").count()) === 0);
  check("…the status dot is amber", (await card(pg, 0).locator(".pulse.s-warning").count()) === 1);
  const row = card(pg, 1).locator("li.host-row");
  check("a Needs attention line", (await row.count()) === 1 && (await text(row.locator(".att-sum"))) === "Disk 92% full — over your 90% limit (2.4 GB free)");
  check("…counted", (await text(card(pg, 1).locator(".att-panel .count"))) === "1");
  // QA: the tile's short form (the hero and Needs attention say the whole sentence).
  // 0.7.1 (owner): the hero's word on the tile ("1 needs attention"), never a calm count beside the headline.
  // QA 0.7.1 batch 9 (one phrase): the tile's words are the hero's, without the free space.
  // 0.7.3 (variant A1): counts only.
  check("Home health counts it as one of the home's checks: 1 needs attention · 9 watches", (await text(card(pg, 0).locator(".kpi", { hasText: "Home health" }).locator(".k-value"))) === "1 needs attention" && (await text(card(pg, 0).locator(".kpi", { hasText: "Home health" }).locator(".k-sub"))) === "9 watches", await text(card(pg, 0).locator(".kpi", { hasText: "Home health" }).locator(".k-sub")));
  await row.locator("button.att-hit").click();
  await pg.waitForTimeout(500);
  const d = card(pg, 1).locator("watchfor-host-dialog dialog");
  check("the line opens the dialog", await isOpen(d));
  check("…the disk says it is over its limit", (await text(d.locator(".metric.tone-warning .chip"))) === "Over its limit");
  await pg.keyboard.press("Escape");
  // Under a tile filter the line steps aside; a search for "disk" keeps it.
  await card(pg, 0).locator(".kpi", { hasText: "Monitors" }).click();
  await pg.waitForTimeout(200);
  check("a tile filter hides the host line", (await card(pg, 1).locator("li.host-row").count()) === 0);
  await card(pg, 0).locator(".kpi", { hasText: "Monitors" }).click();
  await card(pg, 0).locator("input[type=search]").fill("disk");
  await pg.waitForTimeout(300);
  check("a search for its words keeps it", (await card(pg, 1).locator("li.host-row").count()) === 1);
  await pg.close();
}

// ---------------------------------------------------------------- past a limit, not long enough yet
{
  const pg = await open("host=cpu");
  const t = tile(pg);
  check("CPU past its limit for 6 min: its bar amber", (await text(t.locator(".hb.tone-warning"))).startsWith("CPU 96%"));
  check("…the tile isn't (no alert yet)", !(await t.getAttribute("class"))?.includes("tone-warning"));
  check("…nothing needs attention yet", (await text(card(pg, 0).locator(".headline"))).endsWith("All good"));
  await t.click();
  await pg.waitForTimeout(500);
  check("the dialog says for how long", (await text(dialog(pg).locator(".metric").first().locator(".chip"))) === "over the limit for 6 min");
  await pg.close();
}

// ---------------------------------------------------------------- keyboard, a non-admin, Container
{
  const pg = await open("host=container&admin=0");
  await tile(pg).focus();
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(500);
  const d = dialog(pg);
  check("Enter on the tile opens the dialog", await isOpen(d));
  const focused = await pg.evaluate(() => {
    let a = document.activeElement;
    while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
    return a?.closest?.("dialog") ? "in" : (a?.tagName ?? "none");
  });
  check("…focus moves into it", focused === "in", focused);
  check("Container: no Hardware page to open", (await d.getByRole("button", { name: "Open in Home Assistant" }).count()) === 0);
  check("not an admin: no Change limits", (await d.getByRole("button", { name: "Change limits" }).count()) === 0);
  check("…and no empty footer", (await d.locator("footer").count()) === 0);
  await pg.close();
}

// ---------------------------------------------------------------- no source, can't read, no statistics
{
  const pg = await open("host=none");
  check("no source on this install: no tile", (await tile(pg).count()) === 0);
  check("…five tiles as before", (await card(pg, 0).locator(".kpis.n5").count()) === 1);
  await card(pg, 0).getByRole("button", { name: "WatchFor settings" }).click();
  await pg.waitForTimeout(400);
  const s = card(pg, 0).locator("watchfor-settings dialog");
  await s.locator(".mi", { hasText: "Host limits" }).click();
  await pg.waitForTimeout(300);
  check("Settings › Host limits says why", (await text(s)).includes("Not available on this install"));
  await s.getByRole("button", { name: "Add System Monitor" }).click();
  await pg.waitForTimeout(200);
  const where = await pg.evaluate(() => ({ path: location.pathname + location.search, from: history.state?.from ?? null }));
  check("…Add System Monitor → Home Assistant's Add integration", where.path === "/config/integrations/dashboard/add?domain=systemmonitor" && where.from === PANEL, JSON.stringify(where));
  await pg.close();
}
{
  const pg = await open("host=denied");
  check("access refused: the tile says so", (await text(tile(pg))).includes("Can't read") && (await text(tile(pg))).includes("access refused"));
  await pg.close();
}
{
  const pg = await open("host=ok&nostats=1");
  await tile(pg).click();
  await pg.waitForTimeout(500);
  check("no statistics yet: said plainly, no empty chart", (await text(dialog(pg).locator(".metric").first().locator(".cap"))) === "No 24-hour history yet" && (await dialog(pg).locator("svg.line").count()) === 0);
  await pg.close();
}
{
  const pg = await open("host=disk&lang=de");
  // 0.7.5 (owner): German "Zu beachten" with the block's badge; the sentence in Needs attention.
  check("German: 'Zu beachten 1', Datenträger zu 92 % voll in Needs attention", (await text(card(pg, 0).locator(".headline"))).endsWith("Zu beachten 1") && (await text(card(pg, 1).locator("li.host-row .att-sum"))) === "Datenträger zu 92 % voll — über deiner Grenze von 90 % (2,4 GB frei)", await text(card(pg, 0).locator(".headline")));
  await pg.close();
}

// ---------------------------------------------------------------- one count everywhere (0.7, decided)
// The host is one of the home's checks only when WatchFor takes it as one (registered, not off); then the headline,
// the Home health tile, Needs attention and the Home health panel's tiles all count it. Else it is local information.
for (const [kind, want] of [
  // 0.7.3 (variant A1): the headline a status, the tile counts only.
  ["disk", { head: "Needs attention 1", value: "1 needs attention", sub: "9 watches", att: 1, tiles: 9, hostTile: "Disk 92% full — over your 90% limit" }],
  ["ok", { head: "All good", value: "All OK", sub: "9 watches", att: 0, tiles: 9, hostTile: "OK" }],
  ["off", { head: "All good", value: "All OK", sub: "8 watches", att: 0, tiles: 8, hostTile: null }],
  ["none", { head: "All good", value: "All OK", sub: "8 watches", att: 0, tiles: 8, hostTile: null }],
  // 0.7.1 (owner): the hero names the disk, so Home health does too (amber), never "All OK" beside it.
  ["disk-local", { head: "Needs attention 1", value: "1 needs attention", sub: "8 watches", att: 1, tiles: 8, hostTile: null }],
]) {
  const pg = await open(`host=${kind}`);
  const head = await text(card(pg, 0).locator(".headline"));
  const kpi = card(pg, 0).locator(".kpi", { hasText: "Home health" });
  const value = await text(kpi.locator(".k-value"));
  const sub = await text(kpi.locator(".k-sub"));
  const attRows = await card(pg, 1).locator(".att-panel ul.na > li").count();
  const badge = attRows ? await text(card(pg, 1).locator(".att-panel .count")) : "0";
  const wtiles = await card(pg, 2).locator("button.wtile").count();
  const hostW = card(pg, 2).locator("button.wtile.host-wtile");
  const hostWText = (await hostW.count()) ? await text(hostW.locator(".ws")) : null;
  check(
    `${kind}: headline, Home health, Needs attention and its tiles agree`,
    head.endsWith(want.head) && value === want.value && sub === want.sub && attRows === want.att && badge === String(want.att) && wtiles === want.tiles && hostWText === want.hostTile,
    JSON.stringify({ head, value, sub, attRows, badge, wtiles, hostWText }),
  );
  if (kind === "disk") {
    check("…the host's tile comes first in Home health (a problem)", ((await card(pg, 2).locator("button.wtile").first().getAttribute("class")) ?? "").includes("host-wtile"));
    await hostW.click();
    await pg.waitForTimeout(400);
    check("…and opens the host dialog", await isOpen(card(pg, 2).locator("watchfor-host-dialog dialog")));
    await pg.keyboard.press("Escape");
  }
  await pg.close();
}

// ---------------------------------------------------------------- "Open in Home Assistant" stays in Home Assistant
{
  const pg = await open("host=ok");
  await tile(pg).click();
  await pg.waitForTimeout(400);
  const btn = dialog(pg).getByRole("button", { name: "Open in Home Assistant" });
  check("Open in Home Assistant shows Home Assistant's icon, not a new-tab one", (await btn.locator("ha-icon").evaluate((e) => e.icon)) === "mdi:home-assistant" && (await btn.locator(":scope > svg").count()) === 0);
  await pg.close();
}

// ---------------------------------------------------------------- the top row: 6 in a row, 2 × 3, 3 × 2; nothing cut
for (const lang of (process.env.LANGS || "en,lt,de,nl,fr,pl,es,pt,pt-BR").split(",")) {
  for (const width of [390, 768, 1180, 1280, 1440]) {
    const pg = await open(`host=disk&lang=${lang}`, { width, height: 1000 });
    const got = await card(pg, 0).locator(".kpis").evaluate((grid) => {
      const tiles = [...grid.querySelectorAll(":scope > .kpi")];
      const tops = [...new Set(tiles.map((t) => Math.round(t.getBoundingClientRect().top)))];
      const cut = [];
      for (const el of grid.querySelectorAll(".k-title, .k-value, .hl, .hv")) {
        if (el.scrollWidth > el.clientWidth + 1) cut.push(`${el.className}: ${el.textContent}`);
      }
      const values = tiles.map((t) => Math.round((t.querySelector(".k-value, .hbars")?.getBoundingClientRect().top ?? 0) - t.getBoundingClientRect().top));
      return { rows: tops.length, perRow: tiles.filter((t) => Math.round(t.getBoundingClientRect().top) === tops[0]).length, cut, values };
    });
    const want = width >= 1440 ? [1, 6] : width > 540 ? [2, 3] : [3, 2];
    check(`${lang}/${width}: ${want[0]} row(s) of ${want[1]}, nothing cut`, got.rows === want[0] && got.perRow === want[1] && !got.cut.length, JSON.stringify({ rows: got.rows, perRow: got.perRow, cut: got.cut }));
    check(`${lang}/${width}: values level`, new Set(got.values).size === 1, got.values.join(","));
    await pg.close();
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
