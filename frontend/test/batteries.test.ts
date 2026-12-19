import { describe, expect, it } from "vitest";
import {
  BATTERY_LANGS,
  batteryCounts,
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
    expect(batteryCounts(rows)).toEqual({ all: 9, low: 3, offline: 1, ignored: 2 });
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
    }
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
