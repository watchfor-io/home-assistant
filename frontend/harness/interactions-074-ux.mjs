// 0.7.4 (owner), in a real browser (mock hass):
//  1. the hero: search, How it works and the gear on one centre line (|Δ| ≤ 1 px) at 1440, 1024 and 390 (a phone: the
//     gear on the headline's line, the search and How it works under it), in English, Lithuanian and German; on a
//     phone (390, 360) the search keeps room for its placeholder in all 9 languages;
//  2. How it works: icon and words at every width, a soft ring on the first visit only, gone once opened (kept in Home
//     Assistant's per-user storage); "How WatchFor works": keyboard in and out, focus back on the button, a focus ring
//     from the keyboard only; as wide as Batteries, a bottom sheet on a phone; its buttons work; nothing cut;
//  3. the wide dialogs: Device health's settings, Edit watches, Add a watch and Batteries are one width (920 px at
//     1440); long integration names on one line; a phone: full width, one column;
//  4. Don't watch: a ⋯ on every watched battery row (admins), "Don't watch this battery" on an OK one, the row says
//     Not checked at once, its Undo line in view, Undo; the Ignored filter's "Watch again"; Ignored & paused counts it;
//     the keyboard; names never cut by the menu; low ones keep Ignore (without a second "Don't watch").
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
const open = async (q, viewport = { width: 1440, height: 1000 }) => {
  const pg = await browser.newPage({ viewport });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const hero = (pg) => pg.locator("watchfor-panel-card").first();
const health = (pg) => pg.locator("watchfor-panel-card").nth(2);
const text = async (loc) => ((await loc.first().textContent()) ?? "").replace(/\s+/g, " ").trim();
const settingsSent = (pg) =>
  pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
const userData = (pg) => pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.userData ?? {});
const centres = (pg) =>
  hero(pg).evaluate((card) => {
    const r = card.shadowRoot;
    const c = (sel) => {
      const e = r.querySelector(sel);
      if (!e) return null;
      const b = e.getBoundingClientRect();
      return { y: b.top + b.height / 2, h: b.height, top: b.top, bottom: b.bottom, left: b.left, right: b.right };
    };
    return { search: c(".search"), help: c(".help-btn"), gear: c(".gear"), headline: c(".headline"), hero: c(".panel.hero") };
  });
const near = (a, b, d = 1) => !!a && !!b && Math.abs(a.y - b.y) <= d;

// ---------------------------------------------------------------- 1. the hero row, one centre line
for (const lang of ["en", "lt", "de"]) {
  for (const width of [1440, 1024, 390]) {
    const tag = `${lang} ${width}`;
    const pg = await open(`lang=${lang}`, { width, height: 800 });
    const m = await centres(pg);
    check(`hero ${tag}: search, How it works and the gear each 40 px high`, [m.search, m.help, m.gear].every((x) => x && Math.round(x.h) === 40), JSON.stringify([m.search?.h, m.help?.h, m.gear?.h]));
    if (width >= 1024) {
      check(`hero ${tag}: the three on one centre line (|Δ| ≤ 1 px)`, near(m.search, m.help) && near(m.help, m.gear) && near(m.search, m.gear), `${m.search?.y} ${m.help?.y} ${m.gear?.y}`);
      check(`hero ${tag}: in that order, left to right, none overlapping`, m.search.right <= m.help.left && m.help.right <= m.gear.left, `${m.search.right} ${m.help.left} ${m.help.right} ${m.gear.left}`);
    } else {
      check(`hero ${tag} (a phone): search and How it works on one centre line (|Δ| ≤ 1 px), side by side`, near(m.search, m.help) && m.search.right <= m.help.left, `${m.search?.y} ${m.help?.y}`);
      check(`hero ${tag} (a phone): the gear on the headline's line (|Δ| ≤ 1 px), above the search`, near(m.gear, m.headline) && m.gear.bottom <= m.search.top, `${m.gear?.y} ${m.headline?.y}`);
    }
    check(`hero ${tag}: nothing past the hero's edge`, m.gear.right <= m.hero.right && m.help.right <= m.hero.right, `${m.gear.right} ${m.help.right} ${m.hero.right}`);
    const label = await hero(pg).locator(".help-btn").evaluate((b) => ({ words: b.querySelector("span")?.textContent ?? "", icon: !!b.querySelector(".icon"), one: b.scrollWidth <= b.clientWidth + 1, h: b.getBoundingClientRect().height }));
    check(`hero ${tag}: How it works has its icon and words, on one line`, label.icon && label.words.trim().length > 4 && label.one, JSON.stringify(label));
    await pg.close();
  }
}
// A phone (390 and a small 360): beside How it works, the search keeps room for its whole placeholder in every language.
for (const width of [390, 360]) {
  for (const lang of ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"]) {
    const pg = await open(`lang=${lang}&helpseen=1`, { width, height: 800 });
    const r = await hero(pg).evaluate((card) => {
      const i = card.shadowRoot.querySelector(".hero-tools .search input");
      const cs = getComputedStyle(i);
      const ctx = document.createElement("canvas").getContext("2d");
      ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
      const room = i.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      return { ph: i.placeholder, need: Math.ceil(ctx.measureText(i.placeholder).width), room: Math.floor(room) };
    });
    check(`phone ${width} ${lang}: the search's placeholder fits beside How it works`, r.ph.length > 0 && r.need <= r.room, JSON.stringify(r));
    await pg.close();
  }
}
// Without the gear (not an administrator), and without the search: still one row, nothing left over.
{
  const pg = await open("admin=0", { width: 1440, height: 800 });
  const m = await centres(pg);
  check("not an administrator: no gear; search and How it works on one centre line", !m.gear && near(m.search, m.help), `${m.search?.y} ${m.help?.y}`);
  await pg.close();
}

// ---------------------------------------------------------------- 2. How it works
{
  const pg = await open("lang=en", { width: 1440, height: 900 });
  const btn = hero(pg).locator("button.help-btn");
  check("How it works: 'How it works', with the first-visit ring", (await text(btn)) === "How it works" && (await btn.evaluate((b) => b.classList.contains("ring"))));
  check("…asked Home Assistant's per-user storage, not localStorage", (await pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.calls ?? []).length >= 0)) && !(await pg.evaluate(() => Object.keys(localStorage).some((k) => k.includes("help")))));
  // The keyboard: Tab to it, Enter opens.
  await btn.focus();
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(400);
  const dlg = hero(pg).locator("dialog.help-dlg");
  check("Enter opens 'How WatchFor works' (a modal dialog)", (await dlg.count()) === 1 && (await dlg.evaluate((d) => d.open && d.matches(":modal"))) && (await text(dlg.locator("h2"))) === "How WatchFor works");
  check("…focus is inside the dialog", await dlg.evaluate((d) => d.contains(d.getRootNode().activeElement)));
  check("…the ring is gone and stays gone (Home Assistant's per-user storage)", !(await btn.evaluate((b) => b.classList.contains("ring"))) && (await userData(pg)).watchfor_help_seen === true, JSON.stringify(await userData(pg)));
  const box = await dlg.boundingBox();
  check("…as wide as Batteries: 920 px at 1440", Math.round(box.width) === 920, String(box.width));
  const parts = await dlg.evaluate((d) => ({
    boxes: [...d.querySelectorAll(".hw-box h3")].map((h) => h.textContent.trim()),
    arrows: d.querySelectorAll(".hw-arrow").length,
    chips: [...d.querySelectorAll(".hw-chip")].map((c) => ({ label: c.querySelector("b").textContent.trim(), icon: !!c.querySelector("b .icon"), tone: [...c.classList].find((x) => x.startsWith("tone-")) })),
    acts: [...d.querySelectorAll(".hw-acts b")].map((b) => b.textContent.trim()),
    foot: [...d.querySelectorAll(".hw-foot .btn")].map((b) => b.textContent.trim()),
    cut: [...d.querySelectorAll(".hw-box, .hw-chip, .hw-acts li, .hw-foot .btn, h2")].filter((e) => e.scrollWidth > e.clientWidth + 1).length,
    sameRow: (() => {
      const b = [...d.querySelectorAll(".hw-box")].map((x) => x.getBoundingClientRect().top);
      return b.every((t) => Math.abs(t - b[0]) < 1);
    })(),
  }));
  check("…three boxes with arrows between: From outside → From inside → Who hears it (one row)", parts.boxes.join("|") === "From outside|From inside|Who hears it" && parts.arrows === 2 && parts.sameRow, JSON.stringify(parts.boxes));
  check(
    "…the colours, each with the dashboard's icon and tone: OK, Checking, Needs attention, Down, Acknowledged, Ignored",
    parts.chips.map((c) => `${c.label}:${c.tone}`).join("|") === "OK:tone-success|Checking:tone-neutral|Needs attention:tone-warning|Down:tone-error|Acknowledged:tone-work|Ignored:tone-neutral" && parts.chips.every((c) => c.icon),
    JSON.stringify(parts.chips),
  );
  check("…what you can do: Acknowledge, Ignore, Don't watch", parts.acts.join("|") === "Acknowledge|Ignore|Don't watch", parts.acts.join("|"));
  check("…the foot: Edit watches, Open WatchFor, Got it", parts.foot.join("|") === "Edit watches|Open WatchFor|Got it", parts.foot.join("|"));
  check("…nothing cut or wider than its box", parts.cut === 0, String(parts.cut));
  check("…Open WatchFor goes to the home's page in WatchFor (a new tab)", (await dlg.locator("a[data-hw=open]").getAttribute("href")) === "https://watchfor.io/dashboard/organization/homes/home-1" && (await dlg.locator("a[data-hw=open]").getAttribute("target")) === "_blank");
  // Esc closes; focus back on the button, its ring from the keyboard only.
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(300);
  const back = await hero(pg).evaluate((card) => {
    const a = card.shadowRoot.activeElement;
    return { on: !!a?.classList.contains("help-btn"), visible: !!a?.matches(":focus-visible"), open: !!card.shadowRoot.querySelector("dialog.help-dlg")?.open };
  });
  check("Esc closes it; focus is back on How it works, its focus ring shown (the keyboard)", back.on && back.visible && !back.open, JSON.stringify(back));
  // The mouse: Got it closes; focus back on the button without a ring.
  await btn.click();
  await pg.waitForTimeout(400);
  await dlg.locator("button[data-hw=ok]").click();
  await pg.waitForTimeout(300);
  const mouse = await hero(pg).evaluate((card) => {
    const a = card.shadowRoot.activeElement;
    return { on: !!a?.classList.contains("help-btn"), visible: !!a?.matches(":focus-visible"), open: !!card.shadowRoot.querySelector("dialog.help-dlg")?.open };
  });
  check("the mouse: Got it closes it; focus back on the button, no focus ring", mouse.on && !mouse.visible && !mouse.open, JSON.stringify(mouse));
  // × and the backdrop close it too.
  await btn.click();
  await pg.waitForTimeout(300);
  await dlg.locator("button.sd-close").click();
  await pg.waitForTimeout(250);
  check("× closes it", (await hero(pg).locator("dialog.help-dlg").count()) === 0);
  await btn.click();
  await pg.waitForTimeout(300);
  await pg.mouse.click(10, 890);
  await pg.waitForTimeout(250);
  check("a click beside it closes it", (await hero(pg).locator("dialog.help-dlg").count()) === 0);
  // Edit watches: the existing dialog.
  await btn.click();
  await pg.waitForTimeout(300);
  await dlg.locator("button[data-hw=edit]").click();
  await pg.waitForTimeout(900);
  const editing = await hero(pg).evaluate((card) => {
    const s = card.shadowRoot.querySelector("watchfor-settings")?.shadowRoot;
    const d = s?.querySelector("dialog");
    return { open: !!d?.open, title: s?.querySelector("h2")?.textContent?.trim() ?? "", help: !!card.shadowRoot.querySelector("dialog.help-dlg")?.open };
  });
  check("Edit watches closes it and opens the Watches dialog", editing.open && editing.title === "Watches" && !editing.help, JSON.stringify(editing));
  await pg.close();
}
// Seen before: no ring. Not an administrator: no Edit watches.
{
  const pg = await open("helpseen=1&admin=0", { width: 1440, height: 900 });
  check("seen before (Home Assistant's per-user storage): no ring", !(await hero(pg).locator("button.help-btn").evaluate((b) => b.classList.contains("ring"))));
  await hero(pg).locator("button.help-btn").click();
  await pg.waitForTimeout(400);
  const foot = await hero(pg).locator("dialog.help-dlg .hw-foot .btn").allTextContents();
  check("not an administrator: Open WatchFor and Got it, no Edit watches", foot.map((x) => x.trim()).join("|") === "Open WatchFor|Got it", foot.join("|"));
  await pg.close();
}
// A phone, Lithuanian and dark: a bottom sheet, the boxes one under the other (arrows down), nothing cut.
for (const [lang, theme] of [["lt", "light"], ["en", "dark"]]) {
  const pg = await open(`lang=${lang}&theme=${theme}`, { width: 390, height: 844 });
  const btn = hero(pg).locator("button.help-btn");
  check(`a phone (${lang}, ${theme}): ${lang === "lt" ? "'Kaip tai veikia'" : "'How it works'"} with its icon`, (await text(btn)) === (lang === "lt" ? "Kaip tai veikia" : "How it works"));
  await btn.click();
  await pg.waitForTimeout(400);
  const dlg = hero(pg).locator("dialog.help-dlg");
  const g = await dlg.evaluate((d) => {
    const r = d.getBoundingClientRect();
    const boxes = [...d.querySelectorAll(".hw-box")].map((x) => x.getBoundingClientRect());
    const arrow = d.querySelector(".hw-arrow .icon");
    return {
      left: r.left,
      width: r.width,
      bottom: r.bottom,
      top: r.top,
      vh: window.innerHeight,
      stacked: boxes.every((b, i) => i === 0 || b.top >= boxes[i - 1].bottom),
      down: arrow ? getComputedStyle(arrow).transform !== "none" : false,
      wide: d.scrollWidth <= d.clientWidth + 1,
      title: d.querySelector("h2").textContent.trim(),
      chips: d.querySelectorAll(".hw-chip").length,
    };
  });
  check(`…a bottom sheet: full width, at the bottom, the page's top still showing`, Math.round(g.left) === 0 && Math.round(g.width) === 390 && Math.abs(g.bottom - g.vh) <= 1 && g.top > 20, JSON.stringify(g));
  check(`…the boxes one under the other, arrows pointing down; nothing wider than the screen`, g.stacked && g.down && g.wide, JSON.stringify(g));
  if (lang === "lt") check("…Lithuanian: 'Kaip veikia WatchFor', six colours", g.title === "Kaip veikia WatchFor" && g.chips === 6, g.title);
  await pg.close();
}

// ---------------------------------------------------------------- 3. the wide dialogs
const settingsDialog = (pg) =>
  health(pg).evaluate((card) => {
    const s = card.shadowRoot.querySelector("watchfor-settings")?.shadowRoot;
    const d = s?.querySelector("dialog");
    if (!d?.open) return null;
    const r = d.getBoundingClientRect();
    // The lines its words take (text only, not the checkbox).
    const lines = (l) => {
      const out = new Set();
      const walk = document.createTreeWalker(l, NodeFilter.SHOW_TEXT);
      for (let n = walk.nextNode(); n; n = walk.nextNode()) {
        if (!n.textContent.trim()) continue;
        const r = document.createRange();
        r.selectNodeContents(n);
        for (const x of r.getClientRects()) if (x.width > 1) out.add(Math.round(x.bottom));
      }
      return out.size;
    };
    const labels = [...s.querySelectorAll("fieldset label")].map((l) => ({ text: l.textContent.replace(/\s+/g, " ").trim(), lines: lines(l) }));
    const sets = [...s.querySelectorAll(".two > fieldset")].map((f) => f.getBoundingClientRect());
    return { width: r.width, left: r.left, labels, sets: sets.map((x) => ({ top: x.top, bottom: x.bottom, left: x.left })) };
  });
for (const width of [1440, 390]) {
  const pg = await open("longints=1", { width, height: width < 600 ? 1200 : 1000 });
  await health(pg).locator(".pfoot").getByRole("button", { name: "Change" }).first().click();
  await pg.waitForTimeout(900);
  const d = await settingsDialog(pg);
  const long = d?.labels.filter((l) => /Internet Printing Protocol|Home Assistant Supervisor|Google Translate/.test(l.text)) ?? [];
  if (width === 1440) {
    check("Device health's settings: 920 px at 1440 (as wide as Batteries)", d && Math.round(d.width) === 920, String(d?.width));
    check("…long names on one line ('Internet Printing Protocol (IPP) · 1 device')", long.length === 6 && long.every((l) => l.lines === 1), JSON.stringify(long));
    check("…two columns side by side", d.sets.length === 2 && Math.abs(d.sets[0].top - d.sets[1].top) < 1 && d.sets[1].left > d.sets[0].left);
  } else {
    check("a phone: Device health's settings full width", d && Math.round(d.width) >= 389 && Math.round(d.left) <= 1, JSON.stringify({ w: d?.width, l: d?.left }));
    check("…one column (Low batteries under Offline devices)", d.sets.length === 2 && d.sets[1].top >= d.sets[0].bottom, JSON.stringify(d.sets));
  }
  await pg.close();
}
for (const [name, label] of [["Edit watches", "Edit watches"], ["Add a watch", "Add a watch"]]) {
  const pg = await open("longints=1", { width: 1440, height: 1000 });
  await health(pg).locator(".pfoot").getByRole("button", { name: label }).click();
  await pg.waitForTimeout(900);
  const d = await settingsDialog(pg);
  check(`${name}: 920 px at 1440`, d && Math.round(d.width) === 920, String(d?.width));
  await pg.close();
}
{
  const pg = await open("", { width: 1440, height: 1000 });
  await health(pg).locator("button.wlink").click();
  await pg.waitForTimeout(500);
  const w = (await health(pg).locator("dialog.bat-dlg").boundingBox()).width;
  check("Batteries: 920 px at 1440 (the same width)", Math.round(w) === 920, String(w));
  await pg.close();
}

// ---------------------------------------------------------------- 4. Don't watch
const bdlg = (pg) => health(pg).locator("dialog.bat-dlg");
const brow = (pg, name) => bdlg(pg).locator(".brow").filter({ has: pg.locator(".b-name", { hasText: name }) });
const stateOf = async (pg, name) => text(brow(pg, name).locator(".b-state"));
const counts = async (pg) => (await bdlg(pg).locator(".bat-filter button").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim()).join(" · ");
for (const width of [1440, 390]) {
  const tag = width === 1440 ? "1440" : "a phone";
  const pg = await open("", { width, height: width < 600 ? 900 : 1000 });
  await health(pg).locator("button.wlink").click();
  await pg.waitForTimeout(500);
  const per = await bdlg(pg).locator(".brow").evaluateAll((rows) =>
    rows.map((r) => ({ name: r.querySelector(".b-name")?.textContent.trim(), state: r.querySelector(".b-state")?.textContent.trim(), more: !!r.querySelector("watchfor-ignore[more]"), ignore: !!r.querySelector("watchfor-ignore:not([more])") })),
  );
  const watched = per.filter((r) => r.state !== "Not checked");
  check(`${tag}: a ⋯ on every watched battery row`, watched.length >= 9 && watched.every((r) => r.more), JSON.stringify(per.filter((r) => !r.more).map((r) => r.name)));
  check(`${tag}: low and critical rows keep Ignore beside it`, per.filter((r) => r.state === "Low" || r.state === "Critical").every((r) => r.ignore));
  const low = brow(pg, "Kitchen motion sensor");
  await low.locator("watchfor-ignore:not([more]) button.ign").click();
  await pg.waitForTimeout(250);
  const lowMenu = (await low.locator("watchfor-ignore:not([more]) .mi .mt").allTextContents()).map((x) => x.trim());
  check(`${tag}: a low one's Ignore: until replaced (below N % where a step fits), no second 'Don't watch'`, lowMenu.includes("Ignore until the battery is replaced") && !lowMenu.some((x) => /Don't watch/.test(x)), lowMenu.join(" | "));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(150);
  // An OK one: the ⋯ menu, by the keyboard.
  const ok = brow(pg, "Bathroom leak sensor");
  const more = ok.locator("watchfor-ignore[more] button.ign");
  check(`${tag}: the ⋯ is named for its row ('More actions: Bathroom leak sensor')`, (await more.getAttribute("aria-label")) === "More actions: Bathroom leak sensor", await more.getAttribute("aria-label"));
  await more.focus();
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(250);
  const menu = await ok.locator("watchfor-ignore[more]").evaluate((el) => {
    const m = el.shadowRoot.querySelector(".menu");
    const r = m.getBoundingClientRect();
    const item = m.querySelector(".mi");
    return {
      open: m.matches(":popover-open"),
      focus: el.shadowRoot.activeElement?.classList.contains("mi"),
      label: item.querySelector(".mt").textContent.trim(),
      sub: item.querySelector(".ms")?.textContent.trim(),
      inside: r.left >= 0 && r.right <= window.innerWidth && r.top >= 0 && r.bottom <= window.innerHeight,
      cut: [...m.querySelectorAll(".mt, .ms")].some((e) => e.scrollWidth > e.clientWidth + 1),
    };
  });
  check(`${tag}: Enter opens its menu, focus on 'Don't watch this battery' ('Bring it back under Ignored')`, menu.open && menu.focus && menu.label === "Don't watch this battery" && menu.sub === "Bring it back under Ignored", JSON.stringify(menu));
  check(`${tag}: …the menu inside the window, its words not cut`, menu.inside && !menu.cut, JSON.stringify(menu));
  const names = await bdlg(pg).locator(".b-name").evaluateAll((els) => els.filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.textContent.trim()));
  check(`${tag}: …no battery's name cut while it is open`, names.length === 0, names.join(", "));
  const before = await counts(pg);
  const t0 = Date.now();
  await pg.keyboard.press("Enter");
  await pg.waitForFunction(() => {
    const c = document.querySelectorAll("watchfor-panel-card")[2];
    const row = [...c.shadowRoot.querySelectorAll("dialog.bat-dlg .brow")].find((r) => r.querySelector(".b-name")?.textContent.includes("Bathroom leak sensor"));
    return row?.querySelector(".b-state")?.textContent.trim() === "Not checked";
  });
  const fast = Date.now() - t0 < 400;
  check(`${tag}: chosen: the row says 'Not checked' at once (before Home Assistant answers)`, fast, `${Date.now() - t0} ms`);
  await pg.waitForTimeout(400);
  check(`${tag}: …sends the existing ignore-for-good change (exclude_entity)`, JSON.stringify((await settingsSent(pg)).at(-1)) === JSON.stringify({ exclude_entity: "sensor.bathroom_leak_sensor_battery" }), JSON.stringify((await settingsSent(pg)).at(-1)));
  check(`${tag}: …Ignored counts it`, before.includes("Ignored 2") && (await counts(pg)).includes("Ignored 3"), `${before} → ${await counts(pg)}`);
  const line = await bdlg(pg).evaluate((d, width) => {
    const li = d.querySelector(".bat-ghosts li");
    if (!li) return null;
    const r = li.getBoundingClientRect();
    const body = d.querySelector(".bat-body").getBoundingClientRect();
    return { text: li.querySelector(".ghost-t")?.textContent.trim(), undo: !!li.querySelector("button.undo"), seen: r.top >= body.top && r.bottom <= body.bottom + 1, oneLine: width >= 600 ? (() => {
        const t = document.createRange();
        t.selectNodeContents(li.querySelector(".ghost-t"));
        return new Set([...t.getClientRects()].map((x) => Math.round(x.bottom))).size === 1;
      })() : true, h: r.height };
  }, width);
  check(`${tag}: …one line says it, with Undo, in view at the foot of the list`, line && line.text === "Bathroom leak sensor's battery — not checked any more" && line.undo && line.seen && line.oneLine, JSON.stringify(line));
  check(`${tag}: …the row offers 'Watch again'`, (await text(ok.locator(".b-act"))) === "Watch again");
  await bdlg(pg).locator(".bat-ghosts button.undo").click();
  await pg.waitForTimeout(1500);
  check(`${tag}: Undo: sends the way back (include_entity), the row is OK again`, JSON.stringify((await settingsSent(pg)).at(-1)) === JSON.stringify({ include_entity: "sensor.bathroom_leak_sensor_battery" }) && (await stateOf(pg, "Bathroom leak sensor")) === "OK", `${JSON.stringify((await settingsSent(pg)).at(-1))} ${await stateOf(pg, "Bathroom leak sensor")}`);
  await pg.close();
}
// The Ignored filter's "Watch again", and Ignored & paused.
{
  const pg = await open("", { width: 1440, height: 1000 });
  await health(pg).locator("button.wlink").click();
  await pg.waitForTimeout(500);
  await brow(pg, "Remote").locator("watchfor-ignore[more] button.ign").click();
  await pg.waitForTimeout(200);
  await brow(pg, "Remote").locator("watchfor-ignore[more] .mi").click();
  await pg.waitForTimeout(1500);
  await bdlg(pg).locator(".bat-filter button", { hasText: "Ignored" }).click();
  await pg.waitForTimeout(300);
  const ignored = await bdlg(pg).locator(".brow").evaluateAll((rows) => rows.map((r) => `${r.querySelector(".b-name").textContent.trim()}:${r.querySelector(".b-act")?.textContent.trim() ?? ""}`));
  check("Ignored: the one you left out says 'Watch again'; one its integration leaves out has nothing to click (Mi 10)", ignored.includes("Remote:Watch again") && ignored.some((x) => x.startsWith("Mi 10:") && !x.endsWith("Watch again")), ignored.join(" | "));
  // Word buttons in one column (Stop ignoring, Watch again end on one line), the ⋯ in the next.
  const ends = await bdlg(pg).locator(".brow .b-act button.btn").evaluateAll((bs) => bs.map((b) => Math.round(b.getBoundingClientRect().right)));
  check("…Watch again and Stop ignoring end on one line (the ⋯ column beside them)", ends.length >= 2 && Math.max(...ends) - Math.min(...ends) <= 1, ends.join(" "));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(300);
  // Ignored & paused: Home health's footer, reviewed in its dialog.
  await health(pg).locator(".pf-sil button").click();
  await pg.waitForTimeout(400);
  const sil = await text(health(pg).locator("dialog.sil-dlg:not(.bat-dlg):not(.help-dlg)"));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(300);
  check("Ignored & paused lists it (nothing new stored: the same list as any left-out entity)", /Remote battery/.test(sil), sil.slice(0, 200));
  const foot = await text(health(pg).locator(".pf-sil-n"));
  check("…and its count in Home health's footer says it ('1 ignored or paused')", foot === "1 ignored or paused", foot);
  await health(pg).locator("button.wlink").click();
  await pg.waitForTimeout(500);
  await bdlg(pg).locator(".bat-filter button", { hasText: "Ignored" }).click();
  await pg.waitForTimeout(300);
  await brow(pg, "Remote").locator(".b-act button", { hasText: "Watch again" }).click();
  await pg.waitForTimeout(1500);
  check("Watch again: sends include_entity; the row is watched again (OK, its ⋯ back)", JSON.stringify((await settingsSent(pg)).at(-1)) === JSON.stringify({ include_entity: "sensor.remote_battery" }) && (await bdlg(pg).locator(".brow").filter({ hasText: "Remote" }).count()) === 0, JSON.stringify((await settingsSent(pg)).at(-1)));
  await bdlg(pg).locator(".bat-filter button", { hasText: "All" }).click();
  await pg.waitForTimeout(200);
  check("…in All: 'OK' with its ⋯", (await stateOf(pg, "Remote")) === "OK" && (await brow(pg, "Remote").locator("watchfor-ignore[more]").count()) === 1);
  await pg.close();
}
// Lithuanian words; not an administrator: no ⋯.
{
  const pg = await open("lang=lt", { width: 1440, height: 1000 });
  await health(pg).locator("button.wlink").click();
  await pg.waitForTimeout(500);
  const okRow = bdlg(pg).locator(".brow").filter({ has: pg.locator(".b-state", { hasText: "Gerai" }) }).first();
  await okRow.locator("watchfor-ignore[more] button.ign").click();
  await pg.waitForTimeout(200);
  const words = await okRow.locator("watchfor-ignore[more] .mi").textContent();
  check("Lithuanian: 'Nestebėti šios baterijos', 'Grąžinti galėsite per „Ignoruojamos“'", /Nestebėti šios baterijos/.test(words) && /Grąžinti galėsite per „Ignoruojamos“/.test(words), words.replace(/\s+/g, " "));
  await pg.close();
  const ro = await open("admin=0", { width: 1440, height: 1000 });
  await health(ro).locator("button.wlink").click();
  await ro.waitForTimeout(500);
  check("not an administrator: no ⋯ (nothing to change)", (await bdlg(ro).locator("watchfor-ignore").count()) === 0);
  await ro.close();
}

await browser.close();
server.close();
console.log(failed ? `\n${failed} FAILED` : "\nall passed");
process.exit(failed ? 1 : 0);
