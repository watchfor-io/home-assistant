import { describe, expect, it } from "vitest";
import { cantReportLines, hasGoneFacts } from "../src/gone";
import { goneStrings } from "../src/gone-i18n";
import { daysSince, SILENCED_SHOWN, silencedGroups, silencedReminder } from "../src/silenced";
import type { WfEntry, WfSilencedRow, WfWatch } from "../src/types";

const row = (over: Partial<WfSilencedRow>): WfSilencedRow => ({
  group: "muted",
  kind: "device",
  key: `dev:${over.name}`,
  name: "x",
  action: "unsnooze_device",
  ...over,
});
const entry = (rows: WfSilencedRow[], reminder: { count: number; signature: string } | null = null): WfEntry =>
  ({ entry_id: "e1", silenced: { rows, reminder } }) as unknown as WfEntry;

describe("Ignored & paused", () => {
  it("groups in order, stale rows first, then by name; empty groups left out", () => {
    const groups = silencedGroups([
      entry([
        row({ group: "paused", kind: "monitor", name: "Water leak", action: "resume" }),
        row({ name: "Plug" }),
        row({ name: "Lamp", stale: true, still_offline: true }),
        row({ group: "ignored", kind: "entity", name: "Old sensor", action: "include_entity" }),
        row({ group: "waiting", kind: "watch", name: "Smoke", action: "pick" }),
      ]),
    ]);
    expect(groups.map((g) => g.group)).toEqual(["muted", "ignored", "waiting", "paused"]);
    expect(groups[0]!.rows.map((r) => r.name)).toEqual(["Lamp", "Plug"]);
    expect(groups[0]!.rows[0]!.entryId).toBe("e1");
    expect(silencedGroups([entry([])])).toEqual([]);
    expect(silencedGroups([{ entry_id: "e2" } as WfEntry])).toEqual([]);
    expect(SILENCED_SHOWN).toBe(5);
  });

  it("shows the reminder until it's closed here; the next set shows again", () => {
    const e = entry([row({ name: "Lamp", stale: true })], { count: 3, signature: "abc" });
    expect(silencedReminder([e], [])).toEqual({ entryId: "e1", count: 3, signature: "abc" });
    expect(silencedReminder([e], ["abc"])).toBeNull();
    const changed = entry([row({ name: "Lamp", stale: true })], { count: 4, signature: "def" });
    expect(silencedReminder([changed], ["abc"])).toEqual({ entryId: "e1", count: 4, signature: "def" });
    expect(silencedReminder([entry([])], [])).toBeNull();
    expect(silencedReminder([entry([], { count: 0, signature: "z" })], [])).toBeNull();
  });

  it("counts whole days", () => {
    const now = Date.parse("2026-12-13T12:00:00Z");
    expect(daysSince("2026-12-01T11:00:00Z", now)).toBe(12);
    expect(daysSince(null, now)).toBe(0);
    expect(daysSince("garbage", now)).toBe(0);
  });
});

describe("sensors gone (texts and facts)", () => {
  it("falls back to English key by key; Lithuanian has its own", () => {
    expect(goneStrings("xx").replace).toBe("Replace…");
    expect(goneStrings(undefined).wait).toBe("Wait for a sensor");
    expect(goneStrings("lt").wait).toBe("Laukti jutiklio");
    expect(goneStrings("lt").reminder(3)).toBe("3 dalykai nutildyti jau seniai");
    expect(goneStrings("en").reminder(1)).toBe("1 thing has been silenced for a while");
    expect(goneStrings("en").goneSummary(2)).toBe("2 sensors are no longer in Home Assistant");
  });

  it("knows when a watch has something to show, and which integration keeps sensors quiet", () => {
    const w = (over: Partial<WfWatch>): WfWatch => ({ id: "watch_a", name: "A", ...over });
    expect(hasGoneFacts(w({}))).toBe(false);
    expect(hasGoneFacts(w({ sensors_gone: [{ entity_id: "binary_sensor.x", name: "X" }] }))).toBe(true);
    expect(hasGoneFacts(w({ waiting: true }))).toBe(true);
    expect(hasGoneFacts(w({ paused_in_watchfor: true }))).toBe(true);
    const lines = cantReportLines(
      w({
        cant_report: [
          { entity_id: "a", name: "A", integration: "Zigbee2MQTT" },
          { entity_id: "b", name: "B", integration: "Zigbee2MQTT" },
          { entity_id: "c", name: "C", integration: null },
        ],
      }),
      goneStrings("en"),
    );
    expect(lines).toEqual(["Zigbee2MQTT isn't running, so 2 sensors can't report"]);
    const off = cantReportLines(w({ cant_report: [{ entity_id: "a", name: "A", integration: "ZHA", turned_off: true }] }), goneStrings("en"));
    expect(off).toEqual(["ZHA is turned off, so 1 sensor can't report"]);
    expect(goneStrings("en").sensorsGone(1)).toBe("1 sensor gone");
    expect(goneStrings("lt").sensorsGone(2)).toBe("dingo 2 jutikliai");
    expect(goneStrings("en").pausedNoIncidents).toContain("no incidents");
  });
});
