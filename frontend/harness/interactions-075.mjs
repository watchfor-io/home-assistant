// 0.7.5 (owner's final mockup), in a real browser (mock hass, shaped as the integration sends it: mock.js variant
// v075 from fixtures/real/status.json):
//  1. one block: Needs attention with the open incidents in it, Home health full width under it; at 2560, 1440 and 390,
//     light and dark: the order (unacknowledged incidents, critical first → acknowledged → problems), each row's two
//     lines (the thing + a status word; the pill + where from + for how long), never "Not acknowledged", "No incident"
//     or "in the daily digest"; nothing wider than the window, no row wider than the block;
//  2. an incident row's buttons: Acknowledge (→ watchfor.acknowledge_incident, then "✓ Acknowledged", calm, after the
//     ones nobody acknowledged), Resolve (its confirm, → watchfor.resolve_incident), Open in WatchFor, › (details);
//  3. Ignore: on the row with one device, on each line with two (every option: until it's back online, don't watch; a
//     battery's own); Undo puts it back; the row reflows from 1 to 2 devices;
//  4. a phone: the buttons under the words (Acknowledge · Resolve · ⋯), ⋯ holds Open in WatchFor and Ignore; a device
//     line's value under its name, Ignore at its right (always shown on touch);
//  5. low batteries (WatchFor's digest-level "info" incident): a problem row, no Acknowledge or Resolve, never counted
//     as an incident (the header, the hero's Open incidents tile); seven devices: five lines, then "Show all 7";
//  6. nothing wrong: one calm line "All clear".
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
const open = async (q, width = 1440, theme = "light") => {
  const phone = width < 600;
  const pg = await browser.newPage({ viewport: { width, height: phone ? 1400 : 1000 }, ...(phone ? { hasTouch: true, isMobile: true } : {}) });
  pg.on("pageerror", (e) => check(`no page errors (${q} ${width})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}&theme=${theme}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const cards = (pg) => pg.locator("watchfor-panel-card");
const block = (pg) => pg.locator("section.na-panel");
const rows = (pg) => block(pg).locator("li.na-row");
const row = (pg, text) => rows(pg).filter({ hasText: text }).first();
const text = async (loc) => ((await loc.first().textContent()) ?? "").replace(/\s+/g, " ").trim();
const services = (pg) => pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.services ?? []);
const settingsSent = (pg) =>
  pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
const NEVER = /Not acknowledged|No incident|in the daily digest/i;
const MIXED = "variant=v075&dev=2&batt=1&mon=1";

// ---------------------------------------------------------------- 1. one block, every width and theme
for (const theme of ["light", "dark"]) {
  for (const width of [2560, 1440, 390]) {
    const tag = `${width} ${theme}`;
    const pg = await open(MIXED, width, theme);
    check(`${tag}: one Needs attention block, no Open incidents card of its own`, (await block(pg).count()) === 1 && (await pg.locator("section.inc-panel").count()) === 0);
    // The hero (owner): "Needs attention" and the block's own badge, the same count and colour; nothing else.
    const hero = await pg.locator(".headline").first().evaluate((el) => {
      const c = el.querySelector(".count");
      const words = [...el.childNodes].filter((n) => n.nodeType !== 8 && !n.classList?.contains("visually-hidden") && n !== c).map((n) => n.textContent).join("").replace(/\s+/g, " ").trim();
      return { words, count: c?.textContent?.trim() ?? null, tone: c?.className ?? null };
    });
    const naBadge = block(pg).locator(".na-ph .count").first();
    check(
      `${tag}: the hero says "Needs attention" with the block's badge (same count, same colour), never "1 problem" or "· more"`,
      hero.words === "Needs attention" && hero.count === (await text(naBadge)) && hero.tone === (await naBadge.getAttribute("class")) && /tone-error/.test(hero.tone ?? ""),
      JSON.stringify(hero),
    );
    const order = await rows(pg).evaluateAll((rs) => rs.map((r) => ({ cls: r.className, inc: r.dataset.inc ?? "", key: r.dataset.row ?? "" })));
    const keys = order.map((r) => r.key);
    check(
      `${tag}: order: the critical incident, the warning incident, then the problems (the batteries)`,
      /7502/.test(keys[0] ?? "") && /7501/.test(keys[1] ?? "") && order.slice(2).every((r) => /\bprob\b/.test(r.cls)) && order.length >= 3,
      keys.join(" / "),
    );
    const all = await text(block(pg));
    check(`${tag}: never "Not acknowledged", "No incident" or "in the daily digest"`, !NEVER.test(all), all.slice(0, 200));
    const mc = row(pg, "Minecraft server");
    check(`${tag}: a monitor's incident: "Minecraft server down", pill Incident · Critical (filled), the rule as its source`, /Minecraft server\s*down/.test(await text(mc.locator(".na-title"))) && /Incident · Critical/i.test(await text(mc.locator(".pill"))) && (await mc.locator(".pill.fill").count()) === 1 && /Availability Check/.test(await text(mc.locator(".na-src"))), await text(mc));
    const dh = row(pg, "devices");
    check(`${tag}: Device health's incident: "2 devices offline", Incident · Warning, "Device health · open for 8 h 32 min"`, /2 devices\s*offline/.test(await text(dh.locator(".na-title"))) && /Incident · Warning/i.test(await text(dh.locator(".pill"))) && /Device health · open for 8 h 32 min/.test(await text(dh.locator(".na-src"))), await text(dh));
    check(`${tag}: its two devices are lines under it, each with Ignore`, (await dh.locator("li.na-line").count()) === 2 && (await dh.locator("li.na-line watchfor-ignore[look=line]").count()) === 2);
    const bat = row(pg, "batteries low");
    check(`${tag}: low batteries: a problem row "2 batteries low", pill Warning (outlined), no Acknowledge or Resolve`, (await bat.count()) === 1 && /\bprob\b/.test((await bat.getAttribute("class")) ?? "") && /^Warning$/i.test(await text(bat.locator(".pill"))) && (await bat.locator(".pill.fill").count()) === 0 && (await bat.getByRole("button", { name: /^(Acknowledge|Resolve)/ }).count()) === 0, await text(bat));
    check(`${tag}: the header: "2 incidents · 1 more" (the batteries aren't an incident)`, width < 600 || /2 incidents · 1 more/.test(await text(block(pg).locator(".ph-x"))), await text(block(pg).locator(".ph-x")).catch(() => ""));
    const tile = await text(cards(pg).first().locator("button.kpi", { hasText: "Open incidents" })).catch(() => "");
    check(`${tag}: the hero's Open incidents tile counts 2, not the digest-level batteries`, /2 open/.test(tile), tile);
    const over = await pg.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    check(`${tag}: no horizontal scroll`, over <= 0, `${over}px`);
    const wide = await rows(pg).evaluateAll((rs) => rs.filter((r) => r.scrollWidth > r.clientWidth + 1).map((r) => r.dataset.row));
    check(`${tag}: no row wider than the block`, wide.length === 0, wide.join(", "));
    const hh = await pg.evaluate(() => {
      const panels = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot?.querySelector("section.na-panel, section.watches-panel, section.panel.watches"));
      const na = panels.find((p) => p?.classList.contains("na-panel"));
      const wh = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot?.querySelector(".wgrid")?.closest("section")).find(Boolean);
      if (!na || !wh) return null;
      const a = na.getBoundingClientRect();
      const b = wh.getBoundingClientRect();
      return { naW: Math.round(a.width), hhW: Math.round(b.width), below: b.top >= a.bottom - 1 };
    });
    check(`${tag}: Home health full width under the block`, !!hh && Math.abs(hh.naW - hh.hhW) <= 2 && hh.below, JSON.stringify(hh));
    const badge = await pg.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].some((c) => /Not acknowledged|Incident open/.test(c.shadowRoot?.querySelector(".wgrid")?.textContent ?? "")));
    check(`${tag}: Home health's tiles carry no incident badge`, !badge);
    if (width < 600) {
      const acts = await mc.locator(".na-acts").boundingBox();
      const words = await mc.locator(".na-hit").boundingBox();
      check(`${tag}: the buttons under the words`, !!acts && !!words && acts.y >= words.y + words.height - 1, JSON.stringify([words, acts]));
      const shown = await mc.locator(".na-acts > *:visible").evaluateAll((xs) => xs.map((x) => x.textContent.replace(/\s+/g, " ").trim() || x.tagName.toLowerCase()));
      check(`${tag}: Acknowledge · Resolve · ⋯ (Open in WatchFor and › inside ⋯ or gone)`, (await mc.getByRole("button", { name: /^Acknowledge/ }).isVisible()) && (await mc.getByRole("button", { name: /^Resolve/ }).isVisible()) && (await mc.locator("watchfor-ignore.narrow").isVisible()) && !(await mc.locator("a.go-wf").isVisible()), shown.join(" | "));
      const line = dh.locator("li.na-line").first();
      const nm = await line.locator(".dn").boundingBox();
      const val = await line.locator(".ds").boundingBox();
      const ign = await line.locator("watchfor-ignore").boundingBox();
      check(`${tag}: a device line: the value under the name, Ignore at the right, shown without hover`, !!nm && !!val && !!ign && val.y >= nm.y + nm.height - 2 && ign.x > nm.x + nm.width && (await line.locator("watchfor-ignore").isVisible()), JSON.stringify([nm, val, ign]));
    } else {
      check(`${tag}: desktop: Open in WatchFor and › on the row, no ⋯`, (await mc.locator("a.go-wf").isVisible()) && (await mc.locator(".na-more").isVisible()) && !(await mc.locator("watchfor-ignore.narrow").isVisible()));
      const line = dh.locator("li.na-line").first();
      await pg.mouse.move(2, 2);
      const hidden = await line.locator("watchfor-ignore").evaluate((e) => getComputedStyle(e).opacity);
      await line.hover();
      await pg.waitForTimeout(250);
      const shown = await line.locator("watchfor-ignore").evaluate((e) => getComputedStyle(e).opacity);
      check(`${tag}: a device line's Ignore shows on hover`, Number(hidden) < 0.5 && Number(shown) > 0.9, `${hidden} → ${shown}`);
    }
    await pg.close();
  }
}

// ---------------------------------------------------------------- 2. an incident row's buttons
{
  const pg = await open(MIXED);
  const mc = () => row(pg, "Minecraft server");
  await mc().getByRole("button", { name: /^Acknowledge/ }).click();
  await pg.waitForTimeout(1200);
  const sent = (await services(pg)).filter((s) => s.service === "acknowledge_incident").map((s) => String(s.data.incident_id));
  check("Acknowledge → watchfor.acknowledge_incident for that incident", sent.includes("7502"), sent.join(","));
  const acked = mc();
  check("…the row: '✓ Acknowledged' (not a button), outlined pill, a calm blue edge", /\backed\b/.test((await acked.getAttribute("class")) ?? "") && /Acknowledged/.test(await text(acked.locator(".na-acts .done"))) && (await acked.getByRole("button", { name: /^Acknowledge/ }).count()) === 0 && (await acked.locator(".pill.fill").count()) === 0);
  const edge = await acked.evaluate((r) => getComputedStyle(r).borderInlineStartColor || getComputedStyle(r).borderLeftColor);
  const primary = await acked.evaluate((r) => {
    const probe = document.createElement("span");
    probe.style.color = "var(--wf-primary, var(--primary-color))";
    r.appendChild(probe);
    const c = getComputedStyle(probe).color;
    probe.remove();
    return c;
  });
  check("…its edge is the primary colour", edge === primary, `${edge} vs ${primary}`);
  const keys = await rows(pg).evaluateAll((rs) => rs.map((r) => r.dataset.row));
  check("…it moves after the one nobody acknowledged (Device health first now)", /7501/.test(keys[0] ?? "") && /7502/.test(keys[1] ?? ""), keys.join(" / "));
  check("…the header says it: '2 incidents · 1 acknowledged · 1 more'", /2 incidents · 1 acknowledged · 1 more/.test(await text(block(pg).locator(".ph-x"))), await text(block(pg).locator(".ph-x")));
  // Resolve, with its confirm.
  const dh = () => row(pg, "devices");
  await dh().getByRole("button", { name: /^Resolve/ }).click();
  await pg.waitForTimeout(500);
  const confirm = pg.locator("watchfor-panel-card").nth(1).locator("dialog[open]");
  const asked = (await confirm.count()) > 0;
  check("Resolve asks first (the devices are still offline)", asked, asked ? await text(confirm) : "");
  if (asked) await confirm.getByRole("button", { name: /^Resolve/ }).last().click();
  await pg.waitForTimeout(1200);
  const res = (await services(pg)).filter((s) => s.service === "resolve_incident").map((s) => String(s.data.incident_id));
  check("…→ watchfor.resolve_incident for that incident", res.includes("7501"), res.join(","));
  check("…its devices stay listed as a problem (still offline), no incident buttons", (await row(pg, "devices").count()) === 1 && (await row(pg, "devices").getByRole("button", { name: /^(Acknowledge|Resolve)/ }).count()) === 0, await text(row(pg, "devices")).catch(() => ""));
  // Open in WatchFor and ›.
  const href = await row(pg, "Minecraft server").locator("a.go-wf").getAttribute("href");
  check("Open in WatchFor links the incident", /incidents\/7502$/.test(href ?? ""), href ?? "");
  await row(pg, "Minecraft server").locator(".na-more").click();
  await pg.waitForTimeout(800);
  const dlg = pg.locator("watchfor-detail dialog[open]");
  check("› opens the details", (await dlg.count()) === 1, (await dlg.count()) ? (await text(dlg)).slice(0, 80) : "");
  await pg.keyboard.press("Escape");
  await pg.close();
}

// ---------------------------------------------------------------- 3. Ignore, every option, Undo, 1 → 2 devices
// A device's menu (ignore.ts deviceChoices): until it's back online (snooze_device), don't watch it (exclude_device);
// a failing integration's and a sensor's (For 24 hours, For good) are the 0.6.5/0.7 suites' (same component).
for (const [label, re, expect] of [
  ["Until it's back online", /back online/i, (c) => c.snooze_device === "feed0000000000000000000000000030"],
  ["Don't watch this device", /don.t watch/i, (c) => c.exclude_device === "feed0000000000000000000000000030"],
]) {
  const pg = await open("variant=v075");
  const r = row(pg, "Aquarium plug");
  check(`one device (${label}): the device is the title, "Aquarium plug offline", Ignore on the row, no lines`, /Aquarium plug\s*offline/.test(await text(r.locator(".na-title"))) && (await r.locator("watchfor-ignore[look=row]").count()) === 1 && (await r.locator("li.na-line").count()) === 0, await text(r));
  const ign = r.locator("watchfor-ignore[look=row]");
  await ign.locator("button.ign").click();
  await pg.waitForTimeout(300);
  const items = (await ign.locator("[role=menuitem]").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  check(`Ignore ▾ offers until it's back online and don't watch`, items.some((x) => /back online/i.test(x)) && items.some((x) => /don.t watch/i.test(x)), items.join(" | "));
  await ign.locator("[role=menuitem]", { hasText: re }).first().click();
  await pg.waitForTimeout(700);
  const sent = await settingsSent(pg);
  check(`${label}: stored (watchfor/settings/set)`, sent.length >= 1 && expect(sent.at(-1) ?? {}), JSON.stringify(sent.at(-1) ?? {}).slice(0, 160));
  const ghost = block(pg).locator("li.ghost");
  check(`${label}: the device's line says it's ignored, with Undo (on its row)`, (await ghost.count()) === 1 && (await ghost.getByRole("button", { name: "Undo" }).count()) === 1, await text(ghost).catch(() => ""));
  const before = sent.length;
  await ghost.getByRole("button", { name: "Undo" }).click();
  await pg.waitForTimeout(700);
  check(`${label}: Undo stores it back`, (await settingsSent(pg)).length > before);
  await pg.close();
}
{
  const one = await open("variant=v075");
  const two = await open("variant=v075&dev=2");
  check("1 → 2 devices: the row's title counts them, the devices become lines with Ignore each, the row's Ignore goes", /Aquarium plug\s*offline/.test(await text(row(one, "Aquarium").locator(".na-title"))) && /2 devices\s*offline/.test(await text(row(two, "devices").locator(".na-title"))) && (await row(two, "devices").locator("li.na-line").count()) === 2 && (await row(two, "devices").locator("watchfor-ignore[look=row]").count()) === 0);
  // A line's Ignore (two devices): its own menu, and the line goes with Undo.
  const line = row(two, "devices").locator("li.na-line", { hasText: "Garage smart plug" });
  await line.hover();
  await line.locator("watchfor-ignore button.ign").click();
  await two.waitForTimeout(300);
  await line.locator("watchfor-ignore [role=menuitem]", { hasText: /back online/i }).first().click();
  await two.waitForTimeout(700);
  // 2 → 1: the one left is the row's title again, the ignored one's Undo line under it.
  const left = row(two, "Garage smart plug");
  check("a line's Ignore: that device goes with Undo, the row reflows to the other one ('Aquarium plug offline')", (await left.locator("li.ghost", { hasText: "Garage smart plug" }).getByRole("button", { name: "Undo" }).count()) === 1 && /Aquarium plug\s*offline/.test(await text(left.locator(".na-title"))), await text(left).catch(() => ""));
  await one.close();
  await two.close();
}
{
  // A battery's own options.
  const pg = await open("variant=v075&dev=0&batt=1");
  const bat = row(pg, "batteries low");
  const line = bat.locator("li.na-line").first();
  await line.hover();
  await line.locator("watchfor-ignore button.ign").click();
  await pg.waitForTimeout(300);
  const items = (await line.locator("watchfor-ignore [role=menuitem]").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  check("a low battery's Ignore: until the battery is replaced, and Don't watch", items.some((x) => /replaced/i.test(x)) && items.some((x) => /don.t watch/i.test(x)), items.join(" | "));
  await pg.keyboard.press("Escape");
  check("low batteries only: no incident in the header, the hero says None", !/incident/i.test(await text(block(pg).locator(".ph-x")).catch(() => "")) && /None/.test(await text(cards(pg).first().locator("button.kpi", { hasText: "Open incidents" })).catch(() => "None")));
  check("low batteries: since WatchFor's digest incident opened ('low for 2 d')", /low for 2 d/.test(await text(bat.locator(".na-src"))), await text(bat.locator(".na-src")));
  await pg.close();
}

// ---------------------------------------------------------------- 4. the phone's ⋯
{
  const pg = await open(MIXED, 390);
  const mc = row(pg, "Minecraft server");
  await mc.locator("watchfor-ignore.narrow button").first().click();
  await pg.waitForTimeout(300);
  const menu = mc.locator("watchfor-ignore.narrow");
  const links = await menu.locator("a").evaluateAll((as) => as.map((a) => `${a.textContent.trim()} ${a.getAttribute("href")}`));
  check("phone ⋯ holds Open in WatchFor (the incident's link)", links.some((l) => /Open in WatchFor/.test(l) && /incidents\/7502/.test(l)), links.join(" | "));
  await pg.keyboard.press("Escape");
  await pg.close();
}
{
  // A problem's only button on a phone (⋯ with its one device's Ignore): at the end of its title line, not a line of
  // its own under the words.
  const pg = await open("variant=v075&dev=0&batt=one", 390);
  const r = row(pg, "Kitchen door sensor");
  const more = await r.locator("watchfor-ignore.narrow").boundingBox();
  const title = await r.locator(".na-title").first().boundingBox();
  const pill = await r.locator(".pill").first().boundingBox();
  check(
    "phone, one battery with no incident: its ⋯ at the end of the title line (above the pill), not under the words",
    !!more && !!title && !!pill && more.y < pill.y && more.x > title.x + title.width - 4,
    JSON.stringify({ more, title, pill }),
  );
  await pg.close();
}

{
  // Warnings only (the low batteries): the hero's badge amber, as the block's; Lithuanian in the block title's words.
  const pg = await open("variant=v075&dev=0&batt=1");
  const c = pg.locator(".headline .count");
  check("warnings only: the hero's badge amber, as the block's (1)", (await text(c)) === "1" && /tone-warning/.test((await c.getAttribute("class")) ?? ""), `${await text(pg.locator(".headline"))} ${await c.getAttribute("class")}`);
  await pg.close();
  const lt = await open("variant=v075&dev=2&batt=1&mon=1&lang=lt");
  check("Lithuanian: 'Reikia dėmesio 3', the block title's words", /Reikia dėmesio 3$/.test(await text(lt.locator(".headline"))), await text(lt.locator(".headline")));
  await lt.close();
}

// 0.7.5 (owner, final hero rule): the badge's colour, the same on the block's count, the hero's count and the hero's
// dot: red while anything critical is unacknowledged, amber while anything else nobody acknowledged is there (low
// batteries can't be acknowledged), calm blue (WatchFor's primary, an acknowledged row's edge) once every row is an
// acknowledged incident.
for (const theme of ["light", "dark"]) {
  for (const [q, want, dot, why] of [
    [MIXED, "error", "s-problem", "a critical incident nobody acknowledged"],
    ["variant=ok-closing", "error", "s-problem", "a critical incident nobody acknowledged, its watch OK again (its row calm)"],
    ["variant=v075&dev=0&batt=1", "warning", "s-warning", "low batteries only (no incident)"],
    ["variant=v075", "warning", "s-warning", "a warning incident nobody acknowledged"],
    ["variant=v075&ack=1&batt=1", "warning", "s-warning", "the incident acknowledged, the low batteries can't be"],
    ["variant=v075&ack=1", "acked", "s-acked", "every incident acknowledged, nothing else"],
  ]) {
    const pg = await open(q, 1440, theme);
    const got = await pg.evaluate(() => {
      const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot);
      const hc = roots[0].querySelector(".headline .count");
      const bc = roots.map((r) => r.querySelector("section.na-panel .na-ph .count")).find(Boolean);
      const p = roots[0].querySelector(".hero .pulse");
      const probe = document.createElement("span");
      probe.style.color = "var(--wf-primary)";
      roots[0].querySelector(".hero").append(probe);
      const primary = getComputedStyle(probe).color;
      probe.remove();
      const pc = getComputedStyle(p).getPropertyValue("--p").trim();
      const norm = document.createElement("span");
      norm.style.color = pc;
      document.body.append(norm);
      const dotColor = getComputedStyle(norm).color;
      norm.remove();
      return {
        hero: hc?.className ?? "",
        block: bc?.className ?? "",
        heroBg: hc ? getComputedStyle(hc).backgroundColor : "",
        blockBg: bc ? getComputedStyle(bc).backgroundColor : "",
        heroN: hc?.textContent?.trim() ?? "",
        blockN: bc?.textContent?.trim() ?? "",
        dot: p?.className ?? "",
        dotColor,
        primary,
      };
    });
    const tag = `colour ${theme}: ${why}`;
    check(`${tag}: the hero's count and the block's count ${want === "acked" ? "calm blue" : want === "error" ? "red" : "amber"}, the same figure and colour`, got.hero === `count tone-${want}` && got.block === got.hero && got.heroBg === got.blockBg && got.heroN === got.blockN && !!got.heroN, JSON.stringify(got));
    check(`${tag}: …the hero's dot the same colour (${dot})`, new RegExp(`\\b${dot}\\b`).test(got.dot), got.dot);
    if (want === "acked") {
      const [r, g, b] = (got.heroBg.match(/[\d.]+/g) ?? []).map(Number);
      check(`${tag}: …the blue is WatchFor's primary (the dot exactly, the count a little deeper for its white figure)`, got.dotColor === got.primary && b > r && b > 0.4 && g > r, JSON.stringify(got));
      check(`${tag}: …the acknowledged row keeps the same blue edge`, (await row(pg, "offline").evaluate((el) => getComputedStyle(el).borderInlineStartColor)) === got.primary, got.primary);
    }
    await pg.close();
  }
}

// ---------------------------------------------------------------- 4b. mid widths, the keyboard, a rowless incident's words
{
  // Where beside its buttons an incident's words would keep less than ~260 px, the buttons go under them, from its icon.
  for (const width of [768, 1024, 1280]) {
    const pg = await open(MIXED, width);
    const r = row(pg, "Minecraft server");
    const t = await r.locator(".na-text").boundingBox();
    const a = await r.locator(".na-acts").boundingBox();
    const ic = await r.locator(".status-icon").first().boundingBox();
    const first = await r.locator(".na-acts > *:visible").first().boundingBox();
    const under = a.y >= t.y + t.height - 2;
    check(`${width}: an incident's words keep 260 px beside its buttons, else the buttons go under them from its icon`, under ? Math.abs(first.x - ic.x) <= 1 : t.width >= 255, JSON.stringify({ under, text: Math.round(t.width), first: Math.round(first.x), icon: Math.round(ic.x) }));
    await pg.close();
  }
}
{
  // Acknowledge from the keyboard: the focus stays on that incident (its Resolve), never lost to the page.
  const pg = await open(MIXED);
  const ack = row(pg, "Minecraft server").getByRole("button", { name: /^Acknowledge/ });
  await ack.focus();
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(2500);
  const f = await pg.evaluate(() => {
    const c = [...document.querySelectorAll("watchfor-panel-card")].find((x) => x.shadowRoot?.querySelector("section.na-panel"));
    const a = c?.shadowRoot?.activeElement;
    return a ? `${a.getAttribute("aria-label") ?? a.tagName} | acked ${!!a.closest("li.acked")}` : "lost";
  });
  check("Acknowledge from the keyboard: the focus stays on that incident's Resolve once it says acknowledged", f === "Resolve: Minecraft server down | acked true", f);
  await pg.close();
}
{
  // An incident on none of the dashboard's items says what happened (its reason, in the profile's time), as 0.7.4.
  const pg = await open("variant=allok&zh072=1");
  const t = await text(row(pg, "Garage bridge").locator(".na-title"));
  check("an incident on no item: 'Garage bridge offline (since …)', the name once", /^Garage bridge offline \(since .+\)$/.test(t), t);
  await pg.close();
}

// ---------------------------------------------------------------- 5. seven devices: five lines, then Show all
{
  const pg = await open("variant=v075&dev=7");
  const dh = row(pg, "devices");
  check("seven devices: five lines, then 'Show all 7'", (await dh.locator("li.na-line").count()) === 5 && /Show all 7/.test(await text(dh.locator("li.more-note"))));
  await dh.locator("li.more-note button").click();
  await pg.waitForTimeout(300);
  check("…Show all: seven lines, then 'Show less'", (await dh.locator("li.na-line").count()) === 7 && /Show less/.test(await text(dh.locator("li.more-note"))));
  await pg.close();
}

// ---------------------------------------------------------------- 6. all clear
for (const width of [1440, 390]) {
  const pg = await open("variant=v075-clear", width);
  check(`${width}: nothing wrong: one calm line "All clear", no rows`, (await rows(pg).count()) === 0 && /All clear/.test(await text(block(pg).locator(".na-clear"))));
  check(`${width}: …the hero calm, as before: "All good", no badge`, /All good$/.test(await text(pg.locator(".headline"))) && (await pg.locator(".headline .count").count()) === 0, await text(pg.locator(".headline")));
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `\n${failed} FAILED` : "\nall passed");
process.exit(failed ? 1 : 0);
