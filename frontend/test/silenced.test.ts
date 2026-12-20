import { describe, expect, it } from "vitest";
import { cantReportLines, hasGoneFacts } from "../src/gone";
import { goneStrings } from "../src/gone-i18n";
import {
  daysSince,
  deviceLabel,
  SILENCED_SHOWN,
  silencedButton,
  silencedCount,
  silencedGroups,
  silencedReminder,
  silencedSections,
} from "../src/silenced";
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
        row({ name: "Plug" }),
        row({ name: "Lamp", stale: true, still_offline: true }),
        row({ group: "ignored", kind: "entity", name: "Old sensor", action: "include_entity" }),
        row({ group: "waiting", kind: "watch", name: "Smoke", action: "pick" }),
      ]),
    ]);
    expect(groups.map((g) => g.group)).toEqual(["muted", "ignored", "waiting"]);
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
    expect(goneStrings("lt").reminder(3)).toBe("3 dalykai ignoruojami jau seniai");
    expect(goneStrings("en").reminder(1)).toBe("1 thing has been ignored for a while");
    expect(goneStrings("en").goneSummary(2)).toBe("2 sensors are no longer in Home Assistant");
  });

  it("knows when a watch has something to show, and which integration keeps sensors quiet", () => {
    const w = (over: Partial<WfWatch>): WfWatch => ({ id: "watch_a", name: "A", ...over });
    expect(hasGoneFacts(w({}))).toBe(false);
    expect(hasGoneFacts(w({ sensors_gone: [{ entity_id: "binary_sensor.x", name: "X" }] }))).toBe(true);
    expect(hasGoneFacts(w({ waiting: true }))).toBe(true);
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
    // 0.7.2 QA final: a sensor the can't-check line names with its cause isn't counted again (the cause said once).
    const both = cantReportLines(
      w({
        cant_report: [
          { entity_id: "a", name: "A", integration: "Zigbee2MQTT" },
          { entity_id: "b", name: "B", integration: "Zigbee2MQTT" },
        ],
        cant_check: [
          { entity_id: "a", name: "A", since: "2026-12-20T07:01:00Z", cause: "Zigbee2MQTT" },
          { entity_id: "b", name: "B", since: "2026-12-20T07:01:00Z", cause: null },
        ],
      }),
      goneStrings("en"),
    );
    expect(both).toEqual(["Zigbee2MQTT isn't running, so 1 sensor can't report"]);
    expect(goneStrings("en").sensorsGone(1)).toBe("1 sensor gone");
    expect(goneStrings("lt").sensorsGone(2)).toBe("dingo 2 jutikliai");
    // 0.7: a waiting watch's check is paused in the home (no monitor of its own any more).
    expect(goneStrings("en").waitingBody).toContain("Its check in WatchFor is paused");
  });
});

describe("0.6.4: Ignored & paused in Home health's footer", () => {
  const rows = [
    row({ name: "Plug" }),
    row({ group: "ignored", kind: "device", name: "0xa4c1384d7725cec9", action: "include_device" }),
    row({ group: "ignored", kind: "media", name: "TV", action: "count_media_device" }),
    row({ group: "waiting", kind: "watch", name: "Smoke, gas or CO alarm", action: "pick" }),
    row({ group: "muted", kind: "battery", name: "Lock battery", action: "unsnooze_battery" }),
  ];

  it("counts every row of every entry; 0 (the line hides) when there is none", () => {
    expect(silencedCount([entry(rows), { ...entry([row({ name: "Other" })]), entry_id: "e2" } as WfEntry])).toBe(6);
    expect(silencedCount([])).toBe(0);
    expect(silencedCount([entry([])])).toBe(0);
    expect(silencedCount([{ entry_id: "e3" } as unknown as WfEntry])).toBe(0);
  });

  it("the dialog's sections: waiting for a sensor, ignored for good, muted; empty ones left out", () => {
    const sections = silencedSections([entry(rows)]);
    expect(sections.map((s) => s.group)).toEqual(["waiting", "ignored", "muted"]);
    expect(sections[2]!.rows.map((r) => r.name)).toEqual(["Lock battery", "Plug"]);
    expect(silencedSections([entry([row({ group: "waiting", kind: "watch", name: "A", action: "pick" })])]).map((s) => s.group)).toEqual(["waiting"]);
    // 0.7: a "paused" row from an older integration (a watch's own monitor) has no place any more.
    expect(silencedSections([entry([row({ group: "paused", kind: "monitor", name: "A", action: "resume" })])])).toEqual([]);
  });

  it("each row keeps its action: choose sensors, count it again, stop ignoring", () => {
    expect(silencedButton("pick")).toBe("chooseSensors");
    expect(silencedButton("resume")).toBeNull();
    for (const a of ["include_device", "include_entity", "count_media_device"]) expect(silencedButton(a)).toBe("countAgain");
    for (const a of ["unsnooze_device", "unsnooze_battery"]) expect(silencedButton(a)).toBe("stopIgnoring");
    expect(silencedButton("something_new")).toBeNull();
    const g = goneStrings("en");
    expect(g.chooseSensors).toBe("Choose sensors");
    expect(g.ignoredOrPaused(7)).toBe("7 ignored or paused");
  });

  it('a name that is only an id reads "Unnamed device (0xa4c1…)", the full id in the title', () => {
    const g = goneStrings("en");
    expect(deviceLabel("0xa4c1384d7725cec9", g.unnamedDevice)).toEqual({ label: "Unnamed device (0xa4c1…)", title: "0xa4c1384d7725cec9" });
    expect(deviceLabel("a4:c1:38:4d:77:25", g.unnamedDevice).label).toBe("Unnamed device (a4:c1:…)");
    expect(deviceLabel("3f2504e0-4f89-11d3-9a0c-0305e82c3301", g.unnamedDevice).title).toBe("3f2504e0-4f89-11d3-9a0c-0305e82c3301");
    expect(deviceLabel("a4c1384d7725", g.unnamedDevice).label).toBe("Unnamed device (a4c138…)");
    // A real name stays, also one with a short hex part.
    expect(deviceLabel("Kitchen plug", g.unnamedDevice)).toEqual({ label: "Kitchen plug", title: null });
    expect(deviceLabel("0x12", g.unnamedDevice).label).toBe("0x12");
    expect(deviceLabel("Plug 0xa4c1384d", g.unnamedDevice).label).toBe("Plug 0xa4c1384d");
    expect(deviceLabel("0xa4c1384d7725cec9", goneStrings("lt").unnamedDevice).label).toBe("Įrenginys be pavadinimo (0xa4c1…)");
  });

  it("the count in each language's plural forms", () => {
    const lt = goneStrings("lt").ignoredOrPaused;
    expect([lt(1), lt(3), lt(12), lt(21)]).toEqual([
      "1 ignoruojamas ar pristabdytas",
      "3 ignoruojami ar pristabdyti",
      "12 ignoruojamų ar pristabdytų",
      "21 ignoruojamas ar pristabdytas",
    ]);
    const pl = goneStrings("pl").ignoredOrPaused;
    expect([pl(1), pl(3), pl(5)]).toEqual(["1 ignorowany lub wstrzymany", "3 ignorowane lub wstrzymane", "5 ignorowanych lub wstrzymanych"]);
    expect([goneStrings("fr").ignoredOrPaused(1), goneStrings("fr").ignoredOrPaused(2)]).toEqual(["1 ignoré ou en pause", "2 ignorés ou en pause"]);
    for (const lang of ["de", "nl", "es", "pt", "pt-BR"]) {
      const g = goneStrings(lang);
      expect(g.ignoredOrPaused(4)).toMatch(/^4 /);
      expect(g.chooseSensors.length).toBeGreaterThan(3);
      expect(g.unnamedDevice("0xa4c1…")).toContain("(0xa4c1…)");
    }
  });
});
