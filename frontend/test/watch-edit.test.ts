import { describe, expect, it } from "vitest";
import {
  clientErrors,
  DEFAULT_CHOICES,
  draftDirty,
  draftPayload,
  editorFields,
  entityName,
  errorText,
  fieldShown,
  firstError,
  hiddenErrors,
  parseNumber,
  readOnlyReason,
  samePayload,
  OTHER_VALUE,
  sensorMatches,
  startsOther,
  stateField,
  stateLabel,
  targetExtras,
  valueUnit,
  watchDraft,
  withCondition,
  withValue,
  type EditorWatch,
} from "../src/watch-edit";
import { EDITOR_LANGS, editorStrings } from "../src/watch-editor-i18n";

const en = editorStrings("en");
// As `watchfor/watches/get` sends it (Python floats, a target with only what it has).
const water: EditorWatch = {
  id: "water",
  name: "Water leak",
  condition: "state_is",
  target: { entity_id: ["binary_sensor.bathroom_leak", "binary_sensor.kitchen_leak"], area_id: ["basement"] },
  integration: "",
  value: "on",
  attribute: "",
  for_minutes: 0,
  stale_hours: 24,
  stale_basis: "last_reported",
  deadline: "07:00",
  trigger: "state",
  event_type: "",
  severity: "critical",
  gone_action: "default",
};

describe("which fields a condition uses", () => {
  it("above/below: a number; state_is/state_not: a state; every condition but stale: for N minutes", () => {
    expect(editorFields("above", "state")).toMatchObject({ value: "number", forMinutes: "for", sensors: "sensors", targetRequired: true, gone: true });
    expect(editorFields("below", "state").value).toBe("number");
    expect(editorFields("state_is", "state").value).toBe("state");
    expect(editorFields("state_not", "state").value).toBe("state");
    expect(editorFields("unavailable", "state")).toMatchObject({ value: null, attribute: false, stale: false, forMinutes: "for" });
  });
  it("attribute_is: the attribute and its value", () => {
    expect(editorFields("attribute_is", "state")).toMatchObject({ attribute: true, value: "attribute" });
  });
  it("stale: hours and what counts, no for N minutes", () => {
    expect(editorFields("stale", "state")).toMatchObject({ stale: true, forMinutes: null, value: null });
    expect(fieldShown("for_minutes", editorFields("stale", "state"))).toBe(false);
    expect(fieldShown("stale_basis", editorFields("stale", "state"))).toBe(true);
  });
  it("happens_by: the time and what has to happen; the event's type, the state to reach or automations; no sensors needed", () => {
    expect(editorFields("happens_by", "event")).toMatchObject({ deadline: true, trigger: true, eventType: true, value: null, forMinutes: "grace", sensors: null, targetRequired: false, gone: false });
    expect(editorFields("happens_by", "state")).toMatchObject({ eventType: false, value: "reach", sensors: "sensors" });
    expect(editorFields("happens_by", "automation")).toMatchObject({ value: null, sensors: "automations" });
    expect(fieldShown("target", editorFields("happens_by", "event"))).toBe(false);
  });
  it("a condition the card doesn't know: name, sensors, for N minutes, how urgent", () => {
    expect(editorFields("something_new", "state")).toMatchObject({ value: null, forMinutes: "for", sensors: "sensors" });
  });
});

describe("the draft", () => {
  it("holds a stored watch as typed text, sensors apart from the rest of the target", () => {
    const d = watchDraft(water);
    expect(d.entities).toEqual(["binary_sensor.bathroom_leak", "binary_sensor.kitchen_leak"]);
    expect(d.target).toEqual({ area_id: ["basement"] });
    expect(d.forMinutes).toBe("0");
    expect(d.staleHours).toBe("24");
    expect(d.goneAction).toBe("default");
  });
  it("copes with what an integration leaves out", () => {
    const d = watchDraft({ name: "X", condition: "below", target: {} } as unknown as EditorWatch);
    expect(d).toMatchObject({ entities: [], value: "", forMinutes: "0", deadline: "07:00", trigger: "state", severity: "warning", goneAction: "default" });
    expect(watchDraft({ ...water, gone_action: "" }).goneAction).toBe("default");
    expect(watchDraft({ ...water, deadline: "07:30:00" }).deadline).toBe("07:30");
  });
  it("sends every editable field; the area kept, numbers as numbers ('0,5' too)", () => {
    const d = { ...watchDraft(water), entities: ["binary_sensor.bathroom_leak"], forMinutes: "0,5", name: "  Leak  " };
    const p = draftPayload(d);
    expect(Object.keys(p).sort()).toEqual(
      ["attribute", "condition", "deadline", "event_type", "for_minutes", "gone_action", "integration", "name", "severity", "stale_basis", "stale_hours", "target", "trigger", "value"].sort(),
    );
    expect(p.target).toEqual({ area_id: ["basement"], entity_id: ["binary_sensor.bathroom_leak"] });
    expect(p.for_minutes).toBe(0.5);
    expect(p.name).toBe("Leak");
    // Not a number: sent as typed (the integration says why).
    expect(draftPayload({ ...d, forMinutes: "soon" }).for_minutes).toBe("soon");
  });
  it("is dirty only when something that's saved changes", () => {
    const base = watchDraft(water);
    expect(draftDirty({ ...base }, base)).toBe(false);
    // The sensors' order doesn't matter, nor "0" vs "0.0", nor spaces around the name.
    expect(draftDirty({ ...base, entities: [...base.entities].reverse(), forMinutes: "0.0", name: " Water leak " }, base)).toBe(false);
    expect(draftDirty({ ...base, severity: "warning" }, base)).toBe(true);
    expect(draftDirty({ ...base, entities: [base.entities[0]!] }, base)).toBe(true);
    expect(samePayload(draftPayload(base), draftPayload({ ...base, target: {} }))).toBe(false);
  });
  it("a new condition clears a value that would mean something else", () => {
    const base = watchDraft(water);
    expect(withCondition(base, "above").value).toBe("");
    expect(withCondition(base, "state_not").value).toBe("on");
    const freezer = { ...base, condition: "above", value: "-12" };
    expect(withCondition(freezer, "below").value).toBe("-12");
    expect(withCondition(freezer, "state_is").value).toBe("");
    expect(withCondition(base, "happens_by", "event")).toMatchObject({ condition: "happens_by", trigger: "event" });
  });
});

describe("the checks before sending", () => {
  const base = watchDraft(water);
  it("a name and something to watch", () => {
    expect(clientErrors(base)).toEqual({});
    expect(clientErrors({ ...base, name: "  " })).toEqual({ name: "name_required" });
    expect(clientErrors({ ...base, entities: [], target: {} })).toEqual({ target: "target_required" });
    // An area alone, an integration alone, or "must happen by": enough.
    expect(clientErrors({ ...base, entities: [] })).toEqual({});
    expect(clientErrors({ ...base, entities: [], target: {}, integration: "zha" })).toEqual({});
    expect(clientErrors({ ...base, entities: [], target: {}, condition: "happens_by", trigger: "automation" })).toEqual({});
  });
  it("numbers", () => {
    const above = { ...base, condition: "above" };
    expect(clientErrors({ ...above, value: "" }).value).toBe("value_required");
    expect(clientErrors({ ...above, value: "lots" }).value).toBe("value_number");
    expect(clientErrors({ ...above, value: "-12,5" }).value).toBeUndefined();
    expect(clientErrors({ ...base, forMinutes: "1441" }).for_minutes).toBe("for_minutes_range");
    expect(clientErrors({ ...base, forMinutes: "-1" }).for_minutes).toBe("for_minutes_range");
    expect(clientErrors({ ...base, forMinutes: "1440" }).for_minutes).toBeUndefined();
    const stale = { ...base, condition: "stale" };
    expect(clientErrors({ ...stale, staleHours: "0.1" }).stale_hours).toBe("stale_hours_range");
    expect(clientErrors({ ...stale, staleHours: "0,25" }).stale_hours).toBeUndefined();
    // Stale has no "for N minutes": a wrong one isn't checked.
    expect(clientErrors({ ...stale, forMinutes: "x" }).for_minutes).toBeUndefined();
  });
  it("a state, an attribute, the time, the event", () => {
    expect(clientErrors({ ...base, value: "" }).value).toBe("value_required");
    expect(clientErrors({ ...base, condition: "attribute_is", attribute: "" }).attribute).toBe("value_required");
    const by = { ...base, condition: "happens_by", trigger: "event" };
    expect(clientErrors({ ...by, deadline: "7:00" }).deadline).toBe("deadline_invalid");
    expect(clientErrors({ ...by, deadline: "24:00" }).deadline).toBe("deadline_invalid");
    expect(clientErrors({ ...by, deadline: "23:59", eventType: "" })).toEqual({ event_type: "event_type_required" });
    // "The state to reach" may be empty (any change counts).
    expect(clientErrors({ ...by, trigger: "state", value: "" })).toEqual({});
  });
});

describe("the error messages", () => {
  it("each code has its words; a code the card doesn't know: a plain fallback", () => {
    expect(errorText("name_required", en)).toBe("Give it a name.");
    expect(errorText("value_number", en)).toBe("Enter a number, like 20 or -12.");
    expect(errorText("gone_action_invalid", en)).toBe("Pick one of the options.");
    expect(errorText("brand_new_code", en)).toBe(en.errors.other);
    expect(errorText("name_required", editorStrings("lt"))).toBe("Įrašykite pavadinimą.");
    expect(errorText("value_number", editorStrings("de"))).toBe("Gib eine Zahl ein, z. B. 20 oder -12.");
    // Review 0.7.1: over-long input and too many sensors, said plainly.
    expect([errorText("too_long", en), errorText("too_many", en)]).toEqual(["That's too long. Shorten it.", "Too many at once: pick fewer."]);
    expect(errorText("too_long", editorStrings("lt"))).toBe("Per ilga. Sutrumpinkite.");
    expect(errorText("too_many", editorStrings("de"))).toBe("Zu viele auf einmal: wähle weniger aus.");
  });
  it("the first field wrong, in the order shown; errors on fields not shown are said apart", () => {
    const f = editorFields("above", "state");
    expect(firstError({ severity: "severity_invalid", value: "value_number", name: "name_required" }, f)).toBe("name");
    expect(firstError({ deadline: "deadline_invalid" }, f)).toBeNull();
    expect(hiddenErrors({ deadline: "deadline_invalid", value: "value_number", integration: "x" }, f)).toEqual(["deadline", "integration"]);
  });
});

describe("words", () => {
  it("a condition with its value in place of …", () => {
    expect(withValue("a number drops below…", "20 %")).toBe("a number drops below 20 %");
    expect(withValue("ein Wert unter … fällt", "20 %")).toBe("ein Wert unter 20 % fällt");
    expect(withValue("the state is…", "")).toBe("the state is");
    expect(withValue("it stops reporting", "")).toBe("it stops reporting");
  });
  it("devices, areas, labels and an integration, by name where Home Assistant has one", () => {
    expect(targetExtras({ device_id: ["d1"], area_id: ["basement"], label_id: ["outdoor"] }, "zha", en.kinds, { device: () => "Garage door opener", area: () => undefined })).toEqual([
      "Garage door opener (device)",
      "basement (area)",
      "outdoor (label)",
      "zha (integration)",
    ]);
    expect(targetExtras({}, "  ", en.kinds)).toEqual([]);
  });
  it("why it's read-only", () => {
    expect(readOnlyReason(false, { can_edit: true, reason: null }, en)).toBe("Only administrators can change watches.");
    expect(readOnlyReason(true, { can_edit: false, reason: "read_only" }, en)).toBe("This WatchFor connection can only read.");
    expect(readOnlyReason(true, { can_edit: false, reason: "admin_only" }, en)).toBe("Only administrators can change watches.");
    expect(readOnlyReason(true, { can_edit: true, reason: null }, en)).toBeNull();
  });
  it("numbers as people type them", () => {
    expect(parseNumber("20")).toBe(20);
    expect(parseNumber(" -12,5 ")).toBe(-12.5);
    expect(parseNumber(".5")).toBe(0.5);
    expect(parseNumber("")).toBeNull();
    expect(parseNumber("1e3")).toBeNull();
    expect(parseNumber("12abc")).toBeNull();
  });
});

describe("Add a sensor", () => {
  const states = {
    "binary_sensor.bathroom_leak": { entity_id: "binary_sensor.bathroom_leak", state: "off", attributes: { friendly_name: "Bathroom leak sensor" } },
    "binary_sensor.kitchen_leak": { entity_id: "binary_sensor.kitchen_leak", state: "on", attributes: { friendly_name: "Kitchen leak sensor" } },
    "binary_sensor.leak_garage": { entity_id: "binary_sensor.leak_garage", state: "off", attributes: { friendly_name: "Leak garage" } },
    "sensor.freezer": { entity_id: "sensor.freezer", state: "-18", attributes: { friendly_name: "Freezer", unit_of_measurement: "°C" } },
    "automation.backup": { entity_id: "automation.backup", state: "on", attributes: { friendly_name: "Nightly backup" } },
  };
  it("every word typed, in the name or the id; names starting with it first; not the ones already in", () => {
    expect(sensorMatches(states, "leak", []).map((m) => m.name)).toEqual(["Leak garage", "Bathroom leak sensor", "Kitchen leak sensor"]);
    expect(sensorMatches(states, "leak kitchen", []).map((m) => m.entity_id)).toEqual(["binary_sensor.kitchen_leak"]);
    expect(sensorMatches(states, "leak", ["binary_sensor.leak_garage"]).map((m) => m.entity_id)).not.toContain("binary_sensor.leak_garage");
    expect(sensorMatches(states, "sensor.freezer", [])).toEqual([{ entity_id: "sensor.freezer", name: "Freezer" }]);
    expect(sensorMatches(states, "  ", [])).toEqual([]);
    expect(sensorMatches(states, "leak", [], false, 2)).toHaveLength(2);
  });
  it("automations only when one has to run (and never otherwise)", () => {
    expect(sensorMatches(states, "backup", [], true)).toEqual([{ entity_id: "automation.backup", name: "Nightly backup" }]);
    expect(sensorMatches(states, "backup", [])).toEqual([]);
  });
  it("a chip's name: the integration's, Home Assistant's, else the id", () => {
    expect(entityName("binary_sensor.kitchen_leak", [{ entity_id: "binary_sensor.kitchen_leak", name: "Kitchen" }], states)).toBe("Kitchen");
    expect(entityName("binary_sensor.kitchen_leak", [], states)).toBe("Kitchen leak sensor");
    expect(entityName("binary_sensor.gone", null, states)).toBe("binary_sensor.gone");
  });
});

describe("the state select", () => {
  const wet = { options: [{ value: "on", label: "Wet" }, { value: "off", label: "Dry" }], none_shared: false, numeric: false, unit: null };
  it("is built from the states the sensors share; the raw value is what's picked", () => {
    const f = stateField(wet, "on", false);
    expect(f).toMatchObject({ mode: "select", selected: "on", showText: false });
    expect(f.options.map((o) => o.label)).toEqual(["Wet", "Dry"]);
    expect(stateLabel(wet, "off")).toBe("Dry");
    expect(stateLabel({ ...wet, options: [{ value: "on", label: "Wet / Open" }] }, "on")).toBe("Wet / Open");
  });
  it("'Other value…' shows the text", () => {
    expect(stateField(wet, "", true)).toMatchObject({ mode: "select", selected: OTHER_VALUE, showText: true });
    expect(stateField(wet, "moist", true).showText).toBe(true);
  });
  it("a stored value none of the states has: 'Other value…' with the text, never dropped", () => {
    expect(startsOther(wet, "moist")).toBe(true);
    expect(stateField(wet, "moist", false)).toMatchObject({ selected: OTHER_VALUE, showText: true });
    expect(startsOther(wet, "on")).toBe(false);
    expect(startsOther(wet, "")).toBe(false);
    expect(stateLabel(wet, "moist")).toBe("moist");
  });
  it("nothing picked yet: the select's empty choice", () => {
    expect(stateField(wet, "", false)).toMatchObject({ mode: "select", selected: "", showText: false });
  });
  it("states known but none shared: said so, the value typed", () => {
    expect(stateField({ options: [], none_shared: true }, "on", false)).toMatchObject({ mode: "none_shared", showText: true });
  });
  it("states not known (or an older integration): typed right away", () => {
    expect(stateField({ options: [], none_shared: false }, "connected", false).mode).toBe("text");
    expect(stateField(null, "on", false).mode).toBe("text");
    expect(startsOther(null, "on")).toBe(false);
  });
  it("a number's unit: the sensors' shared one, else the first sensor's", () => {
    expect(valueUnit({ options: [], none_shared: false, numeric: true, unit: "°C" })).toBe("°C");
    expect(valueUnit({ options: [], none_shared: false, numeric: true, unit: null }, "%")).toBe("%");
    expect(valueUnit(null)).toBe("");
  });
});

describe("texts in every language", () => {
  const flat = (o: unknown, path = ""): [string, string][] =>
    typeof o === "function"
      ? [[path, (o as (x: string) => string)("X")]]
      : o && typeof o === "object"
        ? Object.entries(o).flatMap(([k, v]) => flat(v, path ? `${path}.${k}` : k))
        : [[path, String(o)]];
  it("each language says everything English says, nothing empty, nothing left in English but names", () => {
    const keys = flat(EDITOR_LANGS.en).map(([k]) => k);
    expect(Object.keys(EDITOR_LANGS).sort()).toEqual(["de", "en", "es", "fr", "lt", "nl", "pl", "pt", "pt-BR"].sort());
    for (const [lang, dict] of Object.entries(EDITOR_LANGS)) {
      const entries = flat(dict);
      expect(entries.map(([k]) => k), lang).toEqual(keys);
      for (const [k, v] of entries) expect(v.trim(), `${lang}.${k}`).not.toBe("");
      if (lang !== "en") {
        const same = entries.filter(([k, v]) => v === flat(EDITOR_LANGS.en).find(([ek]) => ek === k)?.[1]).map(([k]) => k);
        // Words that are the same in some languages (Name, Label, min, h, Status…) are fine; most must differ.
        expect(same.length, `${lang}: ${same.join(", ")}`).toBeLessThan(12);
      }
    }
  });
  it("every choice the integration offers has words", () => {
    for (const s of Object.values(EDITOR_LANGS)) {
      for (const c of DEFAULT_CHOICES.conditions) expect(s.conditions).toHaveProperty(c);
      // QA 0.7.1: how urgent isn't a choice here (WatchFor sets it per group): one line for each group instead.
      expect(s.urgencySafety).not.toBe(s.urgencyWatches);
      for (const c of DEFAULT_CHOICES.gone_actions) expect(s.goneActions).toHaveProperty(c);
      for (const c of DEFAULT_CHOICES.triggers) expect(s.triggers).toHaveProperty(c);
      for (const c of DEFAULT_CHOICES.stale_bases) expect(s.staleBases).toHaveProperty(c);
    }
  });
  it("language fallbacks", () => {
    expect(editorStrings("pt-BR").title).toBe("Verificação");
    expect(editorStrings("pt-PT").title).toBe("Monitorização");
    expect(editorStrings("de-CH").condition).toBe("Warnen, wenn");
    expect(editorStrings(undefined).title).toBe("Watch");
    expect(editorStrings("ja").title).toBe("Watch");
  });
  it("organization, never workspace; no deadlines", () => {
    for (const s of Object.values(EDITOR_LANGS)) {
      for (const [, v] of flat(s)) {
        expect(v.toLowerCase()).not.toMatch(/workspace|deadline|config entry/);
      }
    }
  });
});
