import { describe, expect, it } from "vitest";
import {
  BATTERY_LANGS,
  BATTERY_OVERRIDE_MS,
  batteryCounts,
  batteryKey,
  batteryStatusesAfter,
  liveBatteryOverrides,
  unsnoozedStatus,
  withBatteryOverrides,
  type BatteryOverride,
  batteryLevel,
  batteryRows,
  batterySearch,
  batteryStrings,
  batteryTone,
  filterBatteries,
} from "../src/batteries";
import type { WfBattery, WfEntry } from "../src/types";

const bat = (name: string, level: number | null, status: string, extra: Partial<WfBattery> = {}): WfBattery => ({
  entity_id: `sensor.${name.toLowerCase().replace(/\W+/g, "_")}_battery`,
  device_id: `dev-${name}`,
  name,
  area: null,
  level,
  binary: false,
  low: null,
  status,
  last_changed: "2026-12-19T07:07:00Z",
  ...extra,
});
const entry = (batteries: WfBattery[] | null | undefined): WfEntry =>
  ({ entry_id: "e1", watches: [{ id: "device_health", name: "Device health", state: "failing", batteries }, { id: "water", name: "Water leak", state: "ok" }] }) as unknown as WfEntry;
const LIST = [
  bat("Smoke alarm", 3, "critical", { area: "Hallway" }),
  bat("Remote", null, "low", { binary: true, low: true }),
  bat("Kitchen motion", 14, "low", { area: "Kitchen" }),
  bat("Front door lock", 9, "snoozed"),
  bat("Garden thermometer", 23, "offline", { area: "Garden" }),
  bat("Phone", 38, "not_checked"),
  bat("Window", null, "ok", { binary: true, low: false }),
  bat("Thermostat", 92, "ok", { area: "Living room" }),
  bat("Odd", 50, "weird"),
];

describe("the Batteries view (0.7.1)", () => {
  it("takes every battery of Device health, keyed to its watch; nothing elsewhere", () => {
    const rows = batteryRows([entry(LIST), entry(null), { entry_id: "e2" } as WfEntry], (e, id) => `${e}:w:${id}`);
    expect(rows).toHaveLength(LIST.length);
    expect(rows[0]).toMatchObject({ name: "Smoke alarm", entryId: "e1", watchKey: "e1:w:device_health" });
    // An unknown state reads as OK (never a crash, never a made-up problem).
    expect(rows.find((r) => r.name === "Odd")?.status).toBe("ok");
    expect(batteryRows([entry([{ name: 3 } as unknown as WfBattery, null as unknown as WfBattery])], () => "k")).toEqual([]);
  });

  it("filters: All, Low (low and critical), Offline, Ignored (until replaced and not checked); counts", () => {
    const rows = batteryRows([entry(LIST)], () => "k");
    const s = batteryStrings("en");
    expect(filterBatteries(rows, "low", "", s).map((r) => r.name)).toEqual(["Smoke alarm", "Remote", "Kitchen motion"]);
    expect(filterBatteries(rows, "offline", "", s).map((r) => r.name)).toEqual(["Garden thermometer"]);
    expect(filterBatteries(rows, "ignored", "", s).map((r) => r.name)).toEqual(["Front door lock", "Phone"]);
    expect(batteryCounts(rows)).toEqual({ all: 9, low: 3, offline: 1, no_reading: 0, ignored: 2 });
    // The search box: every word, in the name, the area or the state.
    expect(filterBatteries(rows, "all", "kitchen", s).map((r) => r.name)).toEqual(["Kitchen motion"]);
    expect(filterBatteries(rows, "all", "hallway smoke", s).map((r) => r.name)).toEqual(["Smoke alarm"]);
    expect(filterBatteries(rows, "all", "critical", s).map((r) => r.name)).toEqual(["Smoke alarm"]);
    expect(filterBatteries(rows, "low", "garden", s)).toEqual([]);
  });

  it("search finds the view: its word (any of 9 languages, or English) or a battery's name", () => {
    const rows = batteryRows([entry(LIST)], () => "k");
    expect(batterySearch(rows, "batt", batteryStrings("en"))).toEqual({ query: "" });
    expect(batterySearch(rows, "Batteries", batteryStrings("en"))).toEqual({ query: "" });
    expect(batterySearch(rows, "baterijos", batteryStrings("lt"))).toEqual({ query: "" });
    expect(batterySearch(rows, "batteries", batteryStrings("lt"))).toEqual({ query: "" });
    expect(batterySearch(rows, "akku", batteryStrings("de"))).toEqual({ query: "" });
    expect(batterySearch(rows, "front door", batteryStrings("en"))).toEqual({ query: "front door" });
    expect(batterySearch(rows, "garden", batteryStrings("en"))).toEqual({ query: "garden" });
    expect(batterySearch(rows, "nothing here", batteryStrings("en"))).toBeNull();
    expect(batterySearch(rows, "ba", batteryStrings("en"))).toBeNull();
    expect(batterySearch([], "batteries", batteryStrings("en"))).toBeNull();
  });

  it("the level: a percent with its bar, Low/OK for a binary sensor, or no reading", () => {
    const s = batteryStrings("en");
    expect(batteryLevel(bat("a", 64, "ok"), s, "en")).toEqual({ text: "64 %", pct: 64, tone: "success" });
    expect(batteryLevel(bat("a", 3, "critical"), s, "en")).toMatchObject({ text: "3 %", tone: "error" });
    expect(batteryLevel(bat("a", 140, "ok"), s, "en").pct).toBe(100);
    expect(batteryLevel(bat("a", null, "low", { binary: true, low: true }), s)).toEqual({ text: "Low", pct: 10, tone: "warning" });
    expect(batteryLevel(bat("a", null, "ok", { binary: true, low: false }), s)).toMatchObject({ text: "OK", pct: 100 });
    expect(batteryLevel(bat("a", null, "offline"), s)).toEqual({ text: "No reading", pct: null, tone: "neutral" });
    expect(batteryLevel(bat("a", 1234.6, "ok"), s, "de").text).toBe("1.235 %");
    expect(["critical", "low", "ok", "offline", "snoozed", "not_checked"].map(batteryTone)).toEqual(["error", "warning", "success", "neutral", "paused", "paused"]);
  });

  it("9 languages: every word there, plural forms right", () => {
    expect(BATTERY_LANGS).toEqual(["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"]);
    for (const lang of BATTERY_LANGS) {
      const s = batteryStrings(lang);
      expect(s.title, lang).toBeTruthy();
      expect(Object.values(s.status).every(Boolean), lang).toBe(true);
      expect(s.seeAll(42), lang).toMatch(/^42 /);
      expect(s.count(1), lang).toMatch(/^1 /);
      expect(s.summary(42, 3), lang).toContain("3");
      expect(s.summary(42, 0), lang).not.toContain("·");
      expect(s.openDevice("Lock"), lang).toContain("Lock");
      expect(s.yesterday("07:07"), lang).toContain("07:07");
      // The action column's header (read out): neutral, never "Stop ignoring" over a column of Ignore buttons.
      expect(s.colActions, lang).toBeTruthy();
      expect(s.colActions, lang).not.toBe(s.stopIgnoring);
    }
    expect(BATTERY_LANGS.map((l) => batteryStrings(l).colActions)).toEqual(["Actions", "Veiksmai", "Aktionen", "Acties", "Actions", "Akcje", "Acciones", "Ações", "Ações"]);
    expect(batteryStrings("en").seeAll(42)).toBe("42 batteries · see all");
    expect(batteryStrings("en").seeAll(1)).toBe("1 battery · see all");
    expect(batteryStrings("lt").seeAll(3)).toBe("3 baterijos · rodyti visas");
    expect(batteryStrings("lt").seeAll(11)).toBe("11 baterijų · rodyti visas");
    expect(batteryStrings("pl").count(5)).toBe("5 baterii");
    expect(batteryStrings("de-CH").title).toBe("Batterien");
    expect(batteryStrings("pt-br").title).toBe("Baterias");
    expect(batteryStrings("xx").title).toBe("Batteries");
    expect(batteryStrings(undefined).title).toBe("Batteries");
    expect(batteryStrings("fr").summary(3, 2)).toBe("3 batteries · 2 faibles");
  });
});

// QA: Ignore and Stop ignoring show the row's new state at once (and the counts), before the next report.
describe("Batteries: a click shows at once, the report takes over", () => {
  const rows = batteryRows([entry(LIST)], (e, id) => `${e}:w:${id}`);
  const key = (name: string) => batteryKey(rows.find((r) => r.name === name)!);
  const T = 1_000_000;
  const over = (status: BatteryOverride["status"], from: string, extra: Partial<BatteryOverride> = {}): BatteryOverride => ({ status, from, at: T, id: 1, pending: false, ...extra });

  it("what a change turns a row into", () => {
    const after = (changes: Record<string, unknown>, entryId: string | null = "e1") => Object.fromEntries([...batteryStatusesAfter(rows, entryId, changes, 20)].map(([k, v]) => [k.split("|")[1], v]));
    expect(after({ snooze_battery: "sensor.kitchen_motion_battery" })).toEqual({ "sensor.kitchen_motion_battery": "snoozed" });
    expect(after({ exclude_entity: "sensor.smoke_alarm_battery" })).toEqual({ "sensor.smoke_alarm_battery": "not_checked" });
    expect(after({ unsnooze_battery: "sensor.front_door_lock_battery" })).toEqual({ "sensor.front_door_lock_battery": "low" });
    // "Alert only below 10 %": every low one above it is OK now; critical and binary ones stay.
    expect(after({ battery_threshold: 10 })).toEqual({ "sensor.kitchen_motion_battery": "ok" });
    // Another home's change, an unknown key or nothing to change: nothing.
    expect(after({ snooze_battery: "sensor.kitchen_motion_battery" }, "e2")).toEqual({});
    expect(after({ snooze_device: "dev-x" })).toEqual({});
    expect(after({ unsnooze_battery: "sensor.kitchen_motion_battery" })).toEqual({});
    expect(after({ snooze_battery: "sensor.front_door_lock_battery" })).toEqual({});
  });

  it("Stop ignoring: the level graded as Home Assistant does (critical 5 %, Safety 10 %, low at the threshold)", () => {
    expect(unsnoozedStatus(bat("a", 9, "snoozed"), 20)).toBe("low");
    expect(unsnoozedStatus(bat("a", 5, "snoozed"), 20)).toBe("critical");
    expect(unsnoozedStatus(bat("a", 9, "snoozed", { safety: true }), 20)).toBe("critical");
    expect(unsnoozedStatus(bat("a", 30, "snoozed"), 20)).toBe("ok");
    expect(unsnoozedStatus(bat("a", null, "snoozed", { binary: true, low: true }), 20)).toBe("low");
    expect(unsnoozedStatus(bat("a", null, "snoozed", { binary: true, low: true, safety: true }), 20)).toBe("critical");
    expect(unsnoozedStatus(bat("a", null, "snoozed", { binary: true, low: false }), 20)).toBe("ok");
    expect(unsnoozedStatus(bat("a", null, "snoozed"), 20)).toBe("offline");
  });

  it("the rows and the counts follow the click at once", () => {
    const o = new Map([[key("Kitchen motion"), over("snoozed", "low", { pending: true })]]);
    const shown = withBatteryOverrides(rows, o, T + 100);
    expect(shown.find((r) => r.name === "Kitchen motion")?.status).toBe("snoozed");
    expect(batteryCounts(shown)).toEqual({ all: 9, low: 2, offline: 1, no_reading: 0, ignored: 3 });
    // Nothing else changes, and the report itself is never touched.
    expect(shown.filter((r, i) => r !== rows[i]).map((r) => r.name)).toEqual(["Kitchen motion"]);
    expect(rows.find((r) => r.name === "Kitchen motion")?.status).toBe("low");
    expect(withBatteryOverrides(rows, new Map(), T)).toEqual(rows);
  });

  it("a stale report (still what the row said when clicked) never flips it back; a new one replaces it", () => {
    const o = new Map([[key("Kitchen motion"), over("snoozed", "low")]]);
    // Stale: the report still says "low" → the click's state holds.
    expect(liveBatteryOverrides(rows, o, T + 2000).size).toBe(1);
    // The report says it (or anything else): done.
    const said = rows.map((r) => (r.name === "Kitchen motion" ? { ...r, status: "snoozed" } : r));
    expect(liveBatteryOverrides(said, o, T + 2000).size).toBe(0);
    expect(withBatteryOverrides(said, o, T + 2000).find((r) => r.name === "Kitchen motion")?.status).toBe("snoozed");
    const other = rows.map((r) => (r.name === "Kitchen motion" ? { ...r, status: "critical" } : r));
    expect(withBatteryOverrides(other, o, T + 2000).find((r) => r.name === "Kitchen motion")?.status).toBe("critical");
    // The row left the list: done.
    expect(liveBatteryOverrides(rows.filter((r) => r.name !== "Kitchen motion"), o, T + 2000).size).toBe(0);
  });

  it("after a while the report wins whatever it says; never while the call is on its way", () => {
    const done = new Map([[key("Kitchen motion"), over("snoozed", "low")]]);
    expect(liveBatteryOverrides(rows, done, T + BATTERY_OVERRIDE_MS - 1).size).toBe(1);
    expect(liveBatteryOverrides(rows, done, T + BATTERY_OVERRIDE_MS).size).toBe(0);
    expect(withBatteryOverrides(rows, done, T + BATTERY_OVERRIDE_MS).find((r) => r.name === "Kitchen motion")?.status).toBe("low");
    const pending = new Map([[key("Kitchen motion"), over("snoozed", "low", { pending: true })]]);
    expect(liveBatteryOverrides(rows, pending, T + 10 * BATTERY_OVERRIDE_MS).size).toBe(1);
  });
});
