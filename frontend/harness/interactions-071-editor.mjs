// 0.7.1 in a real browser (mock hass): a watch of your own, changed in the panel. Opened from the watch's dialog
// ("Edit this watch") and from the Watches list ("Change"); its name, sensors (chips, "Add a sensor"), condition and
// the condition's own fields; Save sends every field, "Saved" with Undo saves the values before it back; a wrong
// field is marked under itself (the checks here and the integration's); leaving with unsaved edits asks (Escape, a
// click outside, ×, ‹), Discard or Save; "‹" goes back where it came from; someone who can't change it sees it
// read-only with why; Lithuanian and German; keyboard only, no mouse focus ring.
import { chromium } from "@playwright/test";
import { statusId } from "./real-shapes.js";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};
const open = async (q = "", viewport = { width: 1440, height: 1000 }) => {
  const pg = await browser.newPage({ viewport });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const PANEL = "/harness/index.html";
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 2: attention + Home health
const text = async (loc) => ((await loc.textContent()) ?? "").replace(/\s+/g, " ").trim();
const state = (pg) => pg.evaluate(() => [...window.__wf.hassCache.values()][0].state);
const updates = async (pg) => (await state(pg)).watchUpdates ?? [];
const deepActive = (pg) =>
  pg.evaluate(() => {
    let a = document.activeElement;
    while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
    return a ? { id: a.id, cls: String(a.className), tag: a.tagName, label: a.getAttribute("aria-label"), text: (a.textContent ?? "").trim().slice(0, 40), visible: a.matches(":focus-visible") } : null;
  });

/** The watch's dialog, then its "Edit this watch" (or the read-only "See its settings"). */
async function fromDialog(pg, watch = "Water leak", button = "Edit this watch") {
  const hh = card(pg, 2);
  await hh.locator("button.wtile", { hasText: watch }).first().click();
  await pg.waitForTimeout(500);
  await hh.locator("watchfor-detail").getByRole("button", { name: button }).click();
  await pg.waitForTimeout(600);
  const dlg = hh.locator("watchfor-settings dialog");
  return { hh, det: hh.locator("watchfor-detail"), dlg, ed: dlg.locator("watchfor-watch-editor") };
}
const title = async (dlg) => text(dlg.locator("h2#wf-s-title"));
const tileNames = (hh) => hh.locator("button.wtile[data-watch] .wn").allTextContents();
const isOpen = (loc) => loc.evaluate((d) => d.open);

// ---------------------------------------------------------------- from the watch's dialog: edit, save, Undo, back
{
  const pg = await open();
  const { hh, det, dlg, ed } = await fromDialog(pg);
  check("Edit this watch (a watch of your own) → its editor, in the panel", (await isOpen(dlg)) && (await title(dlg)) === "Water leak" && (await pg.evaluate(() => location.pathname)) === PANEL);
  check("…the watch's dialog closed behind it", !(await det.locator("dialog[aria-labelledby=wf-d-title]").evaluate((d) => d.open)));
  const got = (await state(pg)).watchGets?.at(-1);
  // QA 0.7.1: the id the status gives the card ("watch_<id>"; the options keep "<id>"), never a raw one it doesn't have.
  const statusIds = await hh.locator("button.wtile[data-watch]").evaluateAll((tiles) => tiles.map((b) => b.dataset.watch));
  check("…the status knows a watch of your own as 'watch_<id>' (the integration's shape)", statusIds.includes(statusId("water")), JSON.stringify(statusIds));
  check("…read with watchfor/watches/get, by that id", got?.watch_id === statusId("water") && got?.entry_id === "entry_owner", JSON.stringify(got));
  check("…found (never 'This watch no longer exists.')", !/no longer exists/.test(await text(dlg)));
  const act = await deepActive(pg);
  check("…the focus is in the dialog (its content, no field grabs a phone's keyboard)", act?.tag === "DIV" && act.cls.includes("body"), JSON.stringify(act));
  check("…its name", (await ed.locator("#we-name").inputValue()) === "Water leak");
  const chips = await ed.locator(".chips .chip .cn").allTextContents();
  check("…its sensors as chips, by name", JSON.stringify(chips) === JSON.stringify(["Bathroom leak sensor", "Kitchen leak sensor"]), JSON.stringify(chips));
  check("…the area it also watches, read-only", /Also watched: Basement \(area\)\. Change these in Home Assistant\./.test(await text(ed.locator(".also"))), await text(ed.locator(".also")));
  check("…its condition, in plain words", (await ed.locator("#we-condition").inputValue()) === "state_is" && (await text(ed.locator("#we-condition option:checked"))) === "the state is…");
  check("…the state it alerts on: a select of Home Assistant's words (the raw value behind)", (await ed.locator("select#we-value").inputValue()) === "on" && (await text(ed.locator("#we-value option:checked"))) === "Wet" && (await text(ed.locator("label[for=we-value]"))) === "State");
  check("…its states, then 'Other value…' last", JSON.stringify(await ed.locator("#we-value option").allTextContents()) === JSON.stringify(["Wet", "Dry", "Other value…"]), JSON.stringify(await ed.locator("#we-value option").allTextContents()));
  // QA 0.7.1: WatchFor sets how urgent per group and never used the watch's own choice: a line, not a field.
  const urgency = ed.locator(".urgency");
  check("…how urgent: no choice, a line on where WatchFor sets it", (await ed.locator("#we-severity").count()) === 0 &&
    (await text(urgency)) === "How urgent Set in WatchFor: Safety alerts are critical unless you change that there. Open in WatchFor", await text(urgency));
  const go = urgency.getByRole("link", { name: "Open in WatchFor" });
  check("…'Open in WatchFor': the home's Alerting tab, in a new tab", (await go.getAttribute("href")) === "https://watchfor.io/dashboard/organization/homes/home-1?tab=alerting" &&
    (await go.getAttribute("target")) === "_blank" && /noopener/.test((await go.getAttribute("rel")) ?? ""));
  check("…the group named for screen readers", (await urgency.getAttribute("role")) === "group" && (await urgency.getAttribute("aria-labelledby")) === "we-urgency");
  check("…if its sensors are removed", (await ed.locator("#we-gone_action").inputValue()) === "default");
  check("…every field has a label", await ed.evaluate((el) => [...el.shadowRoot.querySelectorAll("input, select")].every((x) => x.labels?.length || x.getAttribute("aria-label"))));

  // Edit: a new name, one sensor out, one in (by searching), 5 minutes, a warning.
  await ed.locator("#we-name").fill("Water leak downstairs");
  await ed.getByRole("button", { name: "Remove Kitchen leak sensor" }).click();
  const after = await deepActive(pg);
  check("removing a sensor keeps the focus in the list", after?.label === "Remove Bathroom leak sensor" || after?.id === "we-add", JSON.stringify(after));
  await ed.locator("#we-add").fill("boiler");
  await pg.waitForTimeout(100);
  const opts = ed.locator("#we-list [role=option]");
  check("Add a sensor: Home Assistant's sensors that match", (await opts.count()) === 1 && /Boiler room leak sensor/.test(await text(opts.first())) && (await ed.locator("#we-add").getAttribute("aria-expanded")) === "true",
    `${await opts.count()} option(s)`);
  await opts.first().click();
  await pg.waitForTimeout(100);
  check("…a click adds it as a chip (and the list closes)", (await ed.locator(".chips .chip .cn").allTextContents()).includes("Boiler room leak sensor") && (await ed.locator("#we-add").getAttribute("aria-expanded")) === "false");
  await ed.locator("#we-for_minutes").fill("5");
  await ed.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(400);
  const sent = (await updates(pg)).at(-1);
  check("Save → watchfor/watches/update with every field, by the same id", sent?.watch_id === statusId("water") && sent?.entry_id === "entry_owner" && sent?.watch &&
    ["name", "condition", "target", "integration", "value", "attribute", "for_minutes", "stale_hours", "stale_basis", "deadline", "trigger", "event_type", "severity", "gone_action"].every((k) => k in sent.watch), JSON.stringify(sent));
  check("…the new values", sent?.watch.name === "Water leak downstairs" && sent?.watch.for_minutes === 5 && sent?.watch.value === "on" && sent?.watch.condition === "state_is");
  check("…its own urgency kept as it was (sent along, only a hint)", sent?.watch.severity === "critical");
  check("…its sensors, and the area kept as it was", JSON.stringify(sent?.watch.target) === JSON.stringify({ area_id: ["basement"], entity_id: ["binary_sensor.bathroom_leak_water_leak", "binary_sensor.boiler_room_leak_water_leak"] }), JSON.stringify(sent?.watch.target));
  check("…'Saved' with Undo, the dialog stays", (await text(ed.locator(".saved"))) === "Saved" && (await ed.getByRole("button", { name: "Undo" }).count()) === 1 && (await isOpen(dlg)));
  check("…the title follows the new name", (await title(dlg)) === "Water leak downstairs");
  // QA 0.7.1 (real HA): the tile kept the old name for over a minute; now it follows at once, before the reload.
  check("…and the tile at once (before the integration has reloaded)", (await state(pg)).reloads === undefined &&
    (await hh.locator("button.wtile", { hasText: "Water leak downstairs" }).count()) === 1 && !(await tileNames(hh)).includes("Water leak"));
  check("…nothing left unsaved", !(await dlg.evaluate((d) => d.getRootNode().host.dirty)));
  // QA 0.7.1 (real HA): the rename's reload renamed the entity, Home Assistant regenerated the dashboard and the editor
  // vanished a second after Save, Undo with it. The mock reloads as a real home does (registry change at +450 ms, an
  // old report at +600 ms, the new one at +1100 ms) and the harness regenerates as Home Assistant's panel does.
  await pg.waitForTimeout(3000);
  const regen = await pg.evaluate(() => ({ changes: window.__registryChanges ?? 0, regenerated: window.__regenerated ?? 0 }));
  check("3 s after Save: the entity registry changed, the dashboard was not rebuilt", regen.changes === 1 && regen.regenerated === 0, JSON.stringify(regen));
  check("…the editor still open: 'Saved' and Undo still there", (await isOpen(dlg)) && (await text(ed.locator(".saved"))) === "Saved" && (await ed.getByRole("button", { name: "Undo" }).count()) === 1);
  const inEditor = await pg.evaluate(() => {
    let a = document.activeElement;
    const hosts = [];
    while (a?.shadowRoot?.activeElement) {
      hosts.push(a.tagName);
      a = a.shadowRoot.activeElement;
    }
    return hosts.includes("WATCHFOR-WATCH-EDITOR") ? a.id : null;
  });
  check("…the focus still in the editor (on Save)", inEditor === "we-save", String(inEditor));
  check("…the integration reloaded and says the new name too (the tile keeps it)", (await state(pg)).reloads === 1 && (await hh.locator("button.wtile", { hasText: "Water leak downstairs" }).count()) === 1);

  await ed.getByRole("button", { name: "Undo" }).click();
  await pg.waitForTimeout(400);
  const back = (await updates(pg)).at(-1);
  check("Undo saves to the same watch", back?.watch_id === statusId("water"), JSON.stringify(back?.watch_id));
  check("Undo saves the values before it back", back?.watch.name === "Water leak" && back?.watch.severity === "critical" && back?.watch.for_minutes === 0 && JSON.stringify(back?.watch.target.entity_id) === JSON.stringify(["binary_sensor.bathroom_leak_water_leak", "binary_sensor.kitchen_leak_water_leak"]), JSON.stringify(back?.watch));
  check("…'Undone', the form as it was", (await text(ed.locator(".saved"))) === "Undone" && (await ed.locator("#we-name").inputValue()) === "Water leak");
  check("…the focus on Save (the Undo button went away)", (await deepActive(pg))?.id === "we-save");
  check("…the tile has the old name back at once", (await tileNames(hh)).includes("Water leak") && !(await tileNames(hh)).includes("Water leak downstairs"));
  await pg.waitForTimeout(1500);
  check("…after its reload too, the editor still open", (await state(pg)).reloads === 2 && (await isOpen(dlg)) && (await tileNames(hh)).includes("Water leak") && !(await pg.evaluate(() => window.__regenerated)));

  // ‹ goes back to the watch's dialog.
  await dlg.getByRole("button", { name: "Back", exact: true }).click();
  await pg.waitForTimeout(400);
  check("‹ (nothing unsaved) → back to the watch's dialog", !(await isOpen(dlg)) && (await det.locator("dialog[aria-labelledby=wf-d-title]").evaluate((d) => d.open)) && (await text(det.locator("h2#wf-d-title"))) === "Water leak");
  await pg.close();
}

// ---------------------------------------------------------------- a wrong field, marked under itself
{
  const pg = await open();
  const { ed } = await fromDialog(pg);
  const before = (await updates(pg)).length;
  await ed.locator("#we-name").fill("");
  await ed.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(200);
  const err = ed.locator("#we-name-err");
  check("no name: 'Give it a name.' under the field", (await text(err)) === "Give it a name.");
  check("…tied to the field (aria-describedby, aria-invalid)", (await ed.locator("#we-name").getAttribute("aria-describedby")) === "we-name-err" && (await ed.locator("#we-name").getAttribute("aria-invalid")) === "true");
  check("…said once above Save (role=alert)", (await text(ed.locator(".alert[role=alert]"))) === "Not saved. Check the marked fields.");
  check("…the focus on it", (await deepActive(pg))?.id === "we-name");
  check("…nothing sent", (await updates(pg)).length === before);
  await ed.locator("#we-name").fill("Water leak");
  check("typing clears it", (await ed.locator("#we-name-err").count()) === 0 && (await ed.locator(".alert").count()) === 0);

  // A number: the state "on" isn't one, so the value starts empty; a word is said wrong when you leave the field.
  await ed.locator("#we-condition").selectOption("above");
  check("a number goes above…: the field is 'Above', with the sensor's unit or a hint", (await text(ed.locator("label[for=we-value]"))) === "Above" && (await ed.locator("#we-value").inputValue()) === "");
  await ed.locator("#we-value").fill("lots");
  await ed.locator("#we-value").blur();
  await pg.waitForTimeout(100);
  check("…'lots': 'Enter a number, like 20 or -12.'", (await text(ed.locator("#we-value-err"))) === "Enter a number, like 20 or -12.");
  await ed.locator("#we-value").fill("-12,5");
  await ed.locator("#we-value").blur();
  check("…'-12,5' is a number", (await ed.locator("#we-value-err").count()) === 0);
  await ed.locator("#we-for_minutes").fill("2000");
  await ed.locator("#we-for_minutes").blur();
  check("…2000 minutes: 'From 0 to 1440 minutes.'", (await text(ed.locator("#we-for_minutes-err"))) === "From 0 to 1440 minutes.");
  await ed.locator("#we-for_minutes").fill("0");

  // QA 0.7.1: a name of 300 characters was cut to 80 and saved.
  check("the name takes at most 80 characters", (await ed.locator("#we-name").getAttribute("maxlength")) === "80");
  await ed.locator("#we-name").fill("N".repeat(300));
  check("…typing more stops at 80", (await ed.locator("#we-name").inputValue()).length === 80);
  // A longer one kept from before (set as it was, not typed): refused with the same words as a value.
  await ed.locator("#we-name").evaluate((el) => {
    el.value = "N".repeat(120);
    el.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
  });
  const sentBefore = (await updates(pg)).length;
  await ed.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(200);
  check("…a longer one: 'That's too long. Shorten it.' under it, nothing sent", (await text(ed.locator("#we-name-err"))) === "That's too long. Shorten it." && (await updates(pg)).length === sentBefore);
  await ed.locator("#we-name").fill("Water leak");

  // The integration's own check: a location attribute.
  await ed.locator("#we-condition").selectOption("attribute_is");
  await ed.locator("#we-attribute").fill("latitude");
  await ed.locator("#we-value").fill("54.6");
  await ed.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(400);
  check("the integration says no (attribute_private) → said under Attribute", /^Location attributes \(latitude, address, …\) can't be watched/.test(await text(ed.locator("#we-attribute-err"))) && (await updates(pg)).length === before + 1);
  check("…the focus on it", (await deepActive(pg))?.id === "we-attribute");
  // Review 0.7.1: over-long input comes back as a field error, never kept.
  await ed.locator("#we-attribute").fill("a".repeat(300));
  await ed.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(400);
  check("an attribute of 300 characters: 'That's too long. Shorten it.' under it", (await text(ed.locator("#we-attribute-err"))) === "That's too long. Shorten it.", await text(ed.locator("#we-attribute-err")));

  // Must happen by: the time, what has to happen, a custom event's type; no sensors for an event.
  await ed.locator("#we-condition").selectOption("happens_by");
  await ed.locator("#we-trigger").selectOption("event");
  check("must happen by + a custom event: time, event type, grace; no sensors", (await ed.locator("#we-deadline").count()) === 1 && (await ed.locator("#we-event_type").count()) === 1 &&
    (await text(ed.locator("label[for=we-for_minutes]"))) === "Grace after that time" && (await ed.locator("#we-add").count()) === 0);
  await ed.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(200);
  check("…no event type: 'Enter the event type.'", (await text(ed.locator("#we-event_type-err"))) === "Enter the event type." && (await deepActive(pg))?.id === "we-event_type");
  await ed.locator("#we-trigger").selectOption("automation");
  check("…an automation has to run: the sensors field asks for automations", (await ed.locator("#we-add").getAttribute("aria-label")) === "Add an automation");
  await ed.locator("#we-add").fill("backup");
  check("…and finds them", /Nightly backup/.test(await text(ed.locator("#we-list [role=option]").first())));
  await ed.locator("#we-condition").selectOption("stale");
  check("it stops reporting: hours and what counts, no 'lasts at least'", (await ed.locator("#we-stale_hours").count()) === 1 && (await ed.locator("#we-stale_basis").count()) === 1 && (await ed.locator("#we-for_minutes").count()) === 0);
  await pg.close();
}

// ---------------------------------------------------------------- the state select (0.7.1 QA): HA's words, Other value…
{
  const pg = await open();
  let { dlg, ed } = await fromDialog(pg);
  await ed.locator("#we-condition").focus();
  await pg.keyboard.press("Tab");
  check("keyboard: Tab from 'Alert when' reaches the state select", (await deepActive(pg))?.id === "we-value" && (await deepActive(pg))?.tag === "SELECT");
  await ed.locator("#we-value").selectOption({ label: "Dry" });
  await ed.locator("#we-save").click();
  await pg.waitForTimeout(400);
  check("pick 'Dry' and save: the raw value is sent", (await updates(pg)).at(-1)?.watch.value === "off");
  await ed.locator("#we-value").selectOption({ label: "Other value…" });
  await pg.waitForTimeout(100);
  const other = ed.locator("#we-value-other");
  check("'Other value…' shows a text field, focused", (await other.count()) === 1 && (await deepActive(pg))?.id === "we-value-other" && (await other.getAttribute("aria-label")) === "Other value");
  await ed.locator("#we-save").click();
  await pg.waitForTimeout(200);
  check("…empty: 'Fill this in.' under it, the focus on the text", (await text(ed.locator("#we-value-err"))) === "Fill this in." && (await deepActive(pg))?.id === "we-value-other" && (await other.getAttribute("aria-describedby")) === "we-value-err");
  await other.fill("moist");
  await ed.locator("#we-save").click();
  await pg.waitForTimeout(400);
  check("…typed 'moist' and saved: sent as typed", (await updates(pg)).at(-1)?.watch.value === "moist");
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  ({ dlg, ed } = await fromDialog(pg));
  check("opened again: a stored value none of the states has → 'Other value…' with its text", (await text(ed.locator("#we-value option:checked"))) === "Other value…" && (await ed.locator("#we-value-other").inputValue()) === "moist");
  await ed.locator("#we-value").selectOption({ label: "Wet" });
  check("…picking a state again hides the text", (await ed.locator("#we-value-other").count()) === 0);

  // The sensors change: their states are asked again.
  await ed.locator("#we-add").fill("front door");
  await ed.locator("#we-list [role=option]").first().click();
  await pg.waitForTimeout(500);
  const asked = (await state(pg)).watchStates?.at(-1);
  check("a sensor added → watchfor/watches/states with the sensors and the area", JSON.stringify(asked?.target) === JSON.stringify({ area_id: ["basement"], entity_id: ["binary_sensor.bathroom_leak_water_leak", "binary_sensor.kitchen_leak_water_leak", "binary_sensor.front_door_contact"] }), JSON.stringify(asked));
  check("…a leak sensor and a door: 'Wet / Open', 'Dry / Closed'", JSON.stringify(await ed.locator("#we-value option").allTextContents()) === JSON.stringify(["Wet / Open", "Dry / Closed", "Other value…"]) && (await ed.locator("#we-value").inputValue()) === "on");
  await ed.locator("#we-add").fill("washing machine status");
  await ed.locator("#we-list [role=option]").first().click();
  await pg.waitForTimeout(500);
  check("…and a washing machine's status: no state in common, said so, the value typed (kept)",
    (await text(ed.locator("#we-value-hint"))) === "These sensors have no state in common. Type the value instead." && (await ed.locator("input#we-value").inputValue()) === "on");
  for (const name of ["Bathroom leak sensor", "Kitchen leak sensor", "Front door"]) await ed.getByRole("button", { name: `Remove ${name}`, exact: true }).click();
  await pg.waitForTimeout(500);
  check("…only the washing machine: its own states; 'on' isn't one, kept as 'Other value…'",
    (await text(ed.locator("#we-value option:checked"))) === "Other value…" && (await ed.locator("#we-value-other").inputValue()) === "on" && /Washing/.test(await text(ed.locator("#we-value"))));
  await ed.getByRole("button", { name: "Remove Washing machine status", exact: true }).click();
  await ed.locator("#we-add").fill("router");
  await ed.locator("#we-list [role=option]").first().click();
  await pg.waitForTimeout(500);
  check("a sensor whose states aren't known: typed right away, plain words", (await ed.locator("input#we-value").count()) === 1 && (await text(ed.locator("#we-value-hint"))) === "Type the state to alert on.");
  await ed.locator("#we-condition").selectOption("happens_by");
  await ed.locator("#we-trigger").selectOption("state");
  await ed.getByRole("button", { name: "Remove Router internet", exact: true }).click();
  await ed.locator("#we-add").fill("bathroom");
  await ed.locator("#we-list [role=option]").first().click();
  await pg.waitForTimeout(500);
  check("must happen by + a state: 'Any change' first, then its states", JSON.stringify((await ed.locator("#we-value option").allTextContents()).slice(0, 3)) === JSON.stringify(["Any change", "Wet", "Dry"]));
  await ed.locator("#we-condition").selectOption("above");
  await ed.getByRole("button", { name: "Remove Bathroom leak sensor", exact: true }).click();
  await ed.locator("#we-add").fill("humidity");
  await ed.locator("#we-list [role=option]").first().click();
  await pg.waitForTimeout(500);
  check("a number: the sensors' unit next to it (%)", (await text(ed.locator(".with-unit:has(#we-value) .unit"))) === "%");
  await pg.close();
}
{
  for (const [lang, name, labels] of [
    ["lt", "Vandens nuotėkis", ["Šlapias", "Sausas", "Kita reikšmė…"]],
    ["de", "Wasserleck", ["Nass", "Trocken", "Anderer Wert…"]],
  ]) {
    const pg = await open(`lang=${lang}`);
    const { ed } = await fromDialog(pg, name, lang === "lt" ? "Keisti šią patikrą" : "Diesen Wächter bearbeiten");
    check(`${lang.toUpperCase()}: the states in Home Assistant's language`, JSON.stringify(await ed.locator("#we-value option").allTextContents()) === JSON.stringify(labels), JSON.stringify(await ed.locator("#we-value option").allTextContents()));
    await pg.close();
  }
}

// ---------------------------------------------------------------- unsaved edits: Escape, a click outside, ×, ‹
{
  const pg = await open();
  let { dlg, ed, det } = await fromDialog(pg);
  const before = (await updates(pg)).length;
  await ed.locator("#we-name").fill("Leak");
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  const bar = dlg.locator(".unsaved");
  check("Escape with an edit: 'Unsaved changes · Discard · Save', the dialog stays", (await isOpen(dlg)) && /Unsaved changes/.test(await text(bar)) && (await bar.getByRole("button").count()) === 2);
  await bar.getByRole("button", { name: "Discard" }).click();
  await pg.waitForTimeout(200);
  check("…Discard closes, nothing saved", !(await isOpen(dlg)) && (await updates(pg)).length === before);
  const back = await deepActive(pg);
  check("…the focus back on the watch's tile", back?.cls.includes("wtile") && /Water leak/.test(back?.text ?? ""), JSON.stringify(back));

  ({ dlg, ed, det } = await fromDialog(pg));
  check("opened again: the saved values, not the discarded ones", (await ed.locator("#we-name").inputValue()) === "Water leak");
  await ed.locator("#we-name").fill("Leak downstairs");
  await pg.mouse.click(8, 500);
  await pg.waitForTimeout(200);
  check("a click outside with an edit: asks too", (await isOpen(dlg)) && (await dlg.locator(".unsaved").count()) === 1);
  await dlg.locator(".unsaved").getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(500);
  check("…Save saves, then closes", !(await isOpen(dlg)) && (await updates(pg)).at(-1)?.watch.name === "Leak downstairs");

  ({ dlg, ed, det } = await fromDialog(pg, "Leak downstairs"));
  await ed.locator("#we-name").fill("");
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  await dlg.locator(".unsaved").getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(300);
  check("…Save with a wrong field: stays, the field marked", (await isOpen(dlg)) && (await text(ed.locator("#we-name-err"))) === "Give it a name." && (await dlg.locator(".unsaved").count()) === 0);
  await ed.locator("#we-name").fill("Water leak");
  await dlg.getByRole("button", { name: "Close" }).click();
  await pg.waitForTimeout(200);
  check("× with an edit: asks", (await isOpen(dlg)) && (await dlg.locator(".unsaved").count()) === 1);
  await dlg.locator(".unsaved").getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(500);
  check("…Save, closed, the name back", !(await isOpen(dlg)) && (await updates(pg)).at(-1)?.watch.name === "Water leak");

  ({ dlg, ed, det } = await fromDialog(pg));
  await ed.locator("#we-for_minutes").fill("3");
  await dlg.getByRole("button", { name: "Back", exact: true }).click();
  await pg.waitForTimeout(200);
  check("‹ with an edit: asks", (await isOpen(dlg)) && (await dlg.locator(".unsaved").count()) === 1);
  await dlg.locator(".unsaved").getByRole("button", { name: "Discard" }).click();
  await pg.waitForTimeout(400);
  check("…Discard → back to the watch's dialog", !(await isOpen(dlg)) && (await det.locator("dialog[aria-labelledby=wf-d-title]").evaluate((d) => d.open)));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);

  // Escape in the sensor search closes its list only.
  ({ dlg, ed } = await fromDialog(pg));
  await ed.locator("#we-add").fill("door");
  await pg.waitForTimeout(100);
  check("the sensor list is open", (await ed.locator("#we-add").getAttribute("aria-expanded")) === "true");
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  check("…Escape closes the list, not the dialog", (await isOpen(dlg)) && (await ed.locator("#we-add").getAttribute("aria-expanded")) === "false" && (await dlg.locator(".unsaved").count()) === 0);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  check("…a second Escape closes the dialog (nothing was changed)", !(await isOpen(dlg)));
  await pg.close();
}

// ---------------------------------------------------------------- from the Watches list: Change, ‹ back to the list
{
  const pg = await open();
  const hh = card(pg, 2);
  await hh.locator(".pfoot").getByRole("button", { name: "Edit watches" }).click();
  await pg.waitForTimeout(500);
  const dlg = hh.locator("watchfor-settings dialog");
  const yours = dlg.locator("fieldset", { hasText: "Your watches" });
  const mine = ["Water leak", "Smoke, gas or CO alarm", "Door or window left open", "Appliance reports a problem"];
  const has = await Promise.all(mine.map(async (n) => (await yours.getByRole("button", { name: `Change: ${n}`, exact: true }).count()) === 1));
  check("the Watches list: Change on each watch of your own", has.every(Boolean), JSON.stringify(has));
  check("…none on a built-in one with nothing here (Backups, Home Assistant online)", (await yours.getByRole("button", { name: "Change: Backups" }).count()) === 0 && (await yours.getByRole("button", { name: "Change: Home Assistant online" }).count()) === 0);
  check("…only Something else goes to Home Assistant", (await yours.locator("a").count()) === 0 && (await dlg.getByRole("link", { name: "Open in Home Assistant" }).count()) === 1);
  await yours.getByRole("button", { name: "Change: Door or window left open" }).click();
  await pg.waitForTimeout(500);
  const ed = dlg.locator("watchfor-watch-editor");
  check("Change → its editor, one step further", (await title(dlg)) === "Door or window left open" && (await ed.locator("#we-for_minutes").inputValue()) === "10");
  check("…a device it also watches, by name", /Garage door opener \(device\)/.test(await text(ed.locator(".also"))));
  check("…the focus in the dialog", (await deepActive(pg))?.cls.includes("body"));
  await ed.locator("#we-name").fill("Doors left open");
  await ed.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(400);
  await dlg.getByRole("button", { name: "Back", exact: true }).click();
  await pg.waitForTimeout(300);
  check("‹ → back to the Watches list, the new name in it", (await title(dlg)) === "Watches" && (await yours.getByRole("button", { name: "Change: Doors left open" }).count()) === 1);
  const act = await deepActive(pg);
  check("…the focus on its Change", act?.label === "Change: Doors left open", JSON.stringify(act));
  // Keyboard only: Enter on Change, Tab to the name, the search, the list with the arrows.
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(500);
  const k = await deepActive(pg);
  check("keyboard: Enter on Change opens it, the focus (visible) in the dialog", k?.cls.includes("body") && k?.visible, JSON.stringify(k));
  await pg.keyboard.press("Tab");
  check("…Tab: the name", (await deepActive(pg))?.id === "we-name");
  await pg.keyboard.press("Tab");
  await pg.keyboard.press("Tab");
  await pg.keyboard.press("Tab");
  const s3 = await deepActive(pg);
  check("…Tab past the two chips' × to the search", s3?.id === "we-add", JSON.stringify(s3));
  await pg.keyboard.type("leak");
  await pg.keyboard.press("ArrowDown");
  const active = await ed.locator("#we-add").getAttribute("aria-activedescendant");
  check("…ArrowDown moves through the list (aria-activedescendant)", active === "we-opt-1", String(active));
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(100);
  check("…Enter adds it, the focus stays in the search", (await ed.locator(".chips .chip").count()) === 3 && (await deepActive(pg))?.id === "we-add");
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  check("…Escape with the edit asks", (await dlg.locator(".unsaved").count()) === 1);
  const first = await deepActive(pg);
  check("…the focus on its Save", first?.text === "Save", JSON.stringify(first));
  await dlg.locator(".unsaved").getByRole("button", { name: "Discard" }).click();
  await pg.waitForTimeout(200);
  await pg.close();
}

// ---------------------------------------------------------------- no mouse focus ring
{
  const pg = await open();
  const { ed } = await fromDialog(pg);
  await ed.getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(300);
  const a = await deepActive(pg);
  check("a click on Save: no focus ring", a?.id === "we-save" && !a.visible && (await ed.locator("#we-save").evaluate((el) => getComputedStyle(el).outlineStyle)) === "none", JSON.stringify(a));
  check("…nothing to save: 'Nothing changed', nothing sent", (await text(ed.locator(".saved"))) === "Nothing changed" && (await updates(pg)).length === 0);
  await pg.close();
}

// ---------------------------------------------------------------- read-only: not an administrator, a read-only connection
{
  const pg = await open("admin=0");
  const { dlg, ed } = await fromDialog(pg, "Water leak", "See its settings");
  check("not an administrator: 'See its settings' opens it read-only", (await isOpen(dlg)) && (await title(dlg)) === "Water leak");
  check("…why, in plain words", (await text(ed.locator(".why"))) === "Only administrators can change watches.");
  check("…no field, no Save", (await ed.locator("input, select").count()) === 0 && (await ed.getByRole("button", { name: "Save" }).count()) === 0 && (await dlg.getByRole("button", { name: "All settings in Home Assistant" }).count()) === 0);
  const ro = await ed.locator("dl.ro > div").evaluateAll((rows) => rows.map((r) => `${r.querySelector("dt").textContent}: ${r.querySelector("dd").textContent}`.replace(/\s+/g, " ")));
  check("…no 'Open in WatchFor' for someone who isn't an administrator", (await ed.getByRole("link", { name: "Open in WatchFor" }).count()) === 0);
  check("…what it watches and when it alerts", ro.includes("Sensors: Bathroom leak sensor, Kitchen leak sensor") && ro.includes("Alert when: the state is Wet") && ro.includes("How urgent: Set in WatchFor: Safety alerts are critical unless you change that there.") && ro.includes("Lasts at least: 0 min"), JSON.stringify(ro));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  check("…Escape closes it (nothing to ask)", !(await isOpen(dlg)));
  await pg.close();
}
{
  const pg = await open("access=read");
  const { dlg, ed } = await fromDialog(pg);
  check("a read-only connection: 'This WatchFor connection can only read.'", (await text(ed.locator(".why"))) === "This WatchFor connection can only read." && (await ed.locator("input").count()) === 0);
  await pg.keyboard.press("Escape");
  await pg.close();
}
{
  const pg = await open("watchget=fail");
  const { dlg } = await fromDialog(pg);
  check("can't be read: says so, with All settings", (await isOpen(dlg)) && /This watch can't be read right now\./.test(await text(dlg.locator(".body"))) && (await dlg.getByRole("button", { name: "All settings in Home Assistant" }).count()) === 1);
  await pg.close();
}

// ---------------------------------------------------------------- a sensor removed from Home Assistant
{
  for (const [lang, watch, button, chip, remove] of [
    ["en", "Freezer too warm", "Edit this watch", "Garage freezer temperature (removed)", "Remove Garage freezer temperature"],
    // The built-in suggestion's name in the user's language (5aa3b18).
    ["lt", "Šaldiklis per šiltas", "Keisti šią patikrą", "Garage freezer temperature (pašalintas)", "Pašalinti: Garage freezer temperature"],
  ]) {
    const pg = await open(`variant=cantcheck&gone=1&lang=${lang}`);
    const { ed } = await fromDialog(pg, watch, button);
    const c = ed.locator(".chips .chip.gone");
    // QA 0.7.1: it showed "sensor.garage_freezer_temperature" struck through, its × "Remove sensor.garage_…".
    check(`${lang}: a removed sensor's chip: its name and '(removed)', never its id`, (await c.count()) === 1 && (await text(c)) === chip && (await c.getAttribute("title")) === "sensor.garage_freezer_temperature", await text(c));
    check(`${lang}: …its × says its name`, (await c.locator("button.x").getAttribute("aria-label")) === remove, await c.locator("button.x").getAttribute("aria-label"));
    await pg.close();
  }
}

// ---------------------------------------------------------------- Lithuanian and German
{
  const pg = await open("lang=lt");
  const { dlg, ed } = await fromDialog(pg, "Vandens nuotėkis", "Keisti šią patikrą");
  check("LT: the watch's own name is the title", (await title(dlg)) === "Vandens nuotėkis");
  const labels = await ed.evaluate((el) => [...el.shadowRoot.querySelectorAll("label, legend")].map((x) => x.textContent.trim()));
  check("LT: the fields in Lithuanian", JSON.stringify(labels) === JSON.stringify(["Pavadinimas", "Jutikliai", "Įspėti, kai", "Būsena", "Trunka bent", "Jei visi jos jutikliai pašalinami iš Home Assistant"]), JSON.stringify(labels));
  check("…the condition and the buttons", (await text(ed.locator("#we-condition option:checked"))) === "būsena yra…" && (await ed.getByRole("button", { name: "Išsaugoti" }).count()) === 1);
  check("…how urgent in Lithuanian", (await text(ed.locator(".urgency .hint"))) === "Nustatoma WatchFor: saugumo įspėjimai yra kritiniai, nebent tai ten pakeisite." &&
    (await text(ed.locator(".urgency .k"))) === "Skubumas" && (await ed.locator(".urgency a", { hasText: "Atidaryti WatchFor" }).count()) === 1);
  // QA 0.7.1: an English server, a Lithuanian user: Home Assistant's words in Lithuanian (the integration sends English).
  const server = await pg.evaluate(() => [...window.__wf.hassCache.values()][0].hass.config.language);
  check("LT user, EN server: the states in Lithuanian", server === "en" &&
    JSON.stringify(await ed.locator("#we-value option").allTextContents()) === JSON.stringify(["Šlapias", "Sausas", "Kita reikšmė…"]), JSON.stringify(await ed.locator("#we-value option").allTextContents()));
  await ed.locator("#we-name").fill("");
  await ed.getByRole("button", { name: "Išsaugoti" }).click();
  await pg.waitForTimeout(200);
  check("…an error in Lithuanian", (await text(ed.locator("#we-name-err"))) === "Įrašykite pavadinimą." && (await text(ed.locator(".alert"))) === "Neišsaugota. Patikrinkite pažymėtus laukus.");
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  check("…'Neišsaugoti pakeitimai'", /Neišsaugoti pakeitimai/.test(await text(dlg.locator(".unsaved"))));
  await pg.close();
}
{
  // An HA without formatEntityState: the integration's words (the server's language), never nothing.
  const pg = await open("lang=lt&noformat=1");
  const { ed } = await fromDialog(pg, "Vandens nuotėkis", "Keisti šią patikrą");
  check("LT user, no formatEntityState: the integration's words", JSON.stringify(await ed.locator("#we-value option").allTextContents()) === JSON.stringify(["Wet", "Dry", "Kita reikšmė…"]), JSON.stringify(await ed.locator("#we-value option").allTextContents()));
  await pg.close();
}
{
  // A Lithuanian server, an English user: English.
  const pg = await open("server=lt");
  const { ed } = await fromDialog(pg);
  check("EN user, LT server: the states in English", JSON.stringify(await ed.locator("#we-value option").allTextContents()) === JSON.stringify(["Wet", "Dry", "Other value…"]), JSON.stringify(await ed.locator("#we-value option").allTextContents()));
  await pg.close();
}
{
  const pg = await open("lang=de");
  const { ed } = await fromDialog(pg, "Wasserleck", "Diesen Wächter bearbeiten");
  const labels = await ed.evaluate((el) => [...el.shadowRoot.querySelectorAll("label, legend")].map((x) => x.textContent.trim()));
  check("DE: the fields in German", JSON.stringify(labels) === JSON.stringify(["Name", "Sensoren", "Warnen, wenn", "Zustand", "Dauert mindestens", "Wenn alle seine Sensoren aus Home Assistant entfernt werden"]), JSON.stringify(labels));
  check("…'Außerdem überwacht: Basement (Bereich)'", /Außerdem überwacht: Basement \(Bereich\)/.test(await text(ed.locator(".also"))));
  await ed.locator("#we-condition").selectOption("below");
  await ed.locator("#we-value").fill("viel");
  await ed.locator("#we-value").blur();
  check("…'Gib eine Zahl ein, z. B. 20 oder -12.'", (await text(ed.locator("#we-value-err"))) === "Gib eine Zahl ein, z. B. 20 oder -12.");
  await pg.close();
}
{
  // A sensor with a unit: "Above … °C".
  const pg = await open("variant=cantcheck");
  const { ed } = await fromDialog(pg, "Freezer too warm");
  check("a number with the sensor's unit (°C), no hint needed", (await text(ed.locator(".with-unit:has(#we-value) .unit"))) === "°C" && (await ed.locator("#we-value").inputValue()) === "-12" && (await ed.locator("#we-value-hint").count()) === 0);
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
