import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { deviceCheckOf, incidentCheckWords } from "../src/check-phrase";
import { detailSummary } from "../src/groups";
import { goneStrings } from "../src/gone-i18n";
import { strings } from "../src/i18n";
import { itemPhrase } from "../src/item-phrase";
import { baseFor, type IncidentRow } from "../src/overview";
import type { StatusPayload, WfEntry, WfWatch } from "../src/types";

/*
 * QA 0.7.1 (P3-8, real Home Assistant and the marketing shots): Device health with two open incidents, "Low batteries"
 * and "Devices offline". Both rows said the watch's combined "1 device offline · 1 low battery". Each row now names its
 * own check's problems, in the user's language; a check with nothing wrong now says it is OK again (its incident still
 * open), never the other checks' problems. Built from the real payload (harness/fixtures/real/status.json).
 */

const HERE = dirname(fileURLToPath(import.meta.url));
const REAL = JSON.parse(readFileSync(join(HERE, "../harness/fixtures/real/status.json"), "utf8")).result as StatusPayload;
const NOW = Date.parse("2026-12-19T16:40:00Z");
const at = (min: number) => new Date(NOW - min * 60_000).toISOString();

// The real Device health watch (its battery item: Hallway motion 15 %), and a device offline shaped as the integration
// sends one (report.py card_items: no value, its since).
const realEntry = REAL.entries![0]!;
const realDh = realEntry.watches!.find((w) => w.id === "device_health")!;
const battery = realDh.items![0]!;
const offline = (name: string, n: number) => ({
  kind: "offline",
  ok: false,
  name,
  since: at(26 - n),
  entity_id: `switch.${name.toLowerCase().replace(/[^a-z0-9]+/g, "_")}`,
  device_id: `feed00000000000000000000000001${String(n).padStart(2, "0")}`,
  icon: "mdi:power-plug-off",
  integration: "mqtt",
});
const HOME = realEntry.home!.monitor_id!;
const incident = (id: number, key: string | null, rule: string, reason: string | null) => ({
  id,
  title: `Riverside apartment: ${rule}`,
  monitor_id: HOME,
  monitor_name: "Riverside apartment",
  rule_name: rule,
  check_key: key,
  severity: "warning",
  acknowledged: false,
  started_at: at(9),
  reason,
  url: `https://watchfor.io/dashboard/organization/incidents/${id}`,
});
const LOW = (key: string | null = "batteries_low") => incident(7001, key, "Low batteries", "Hallway motion: 15 %");
const OFF = (key: string | null = "devices_offline") => incident(7002, key, "Devices offline", "Coffee plug: offline");
const CRIT = incident(7003, "batteries_critical", "Critical batteries", "Front door: 3 %");

function scene(watch: Partial<WfWatch>, incidents: unknown[]): StatusPayload {
  const entry = structuredClone(realEntry) as WfEntry;
  entry.incidents = incidents as WfEntry["incidents"];
  entry.watches = entry.watches!.map((w) => (w.id === "device_health" ? { ...w, ...structuredClone(watch) } : w));
  return { entries: [entry] };
}
const both = (extra: Partial<WfWatch> = {}): Partial<WfWatch> => ({
  state: "failing",
  reason: "Coffee plug: offline · Hallway motion: 15 %",
  problems: 2,
  items: [offline("Coffee plug", 1), battery] as WfWatch["items"],
  ...extra,
});

/** Each open incident's row words, by its rule's name, as panel-card's Open incidents row says them. */
function rows(payload: StatusPayload, lang: string): Record<string, string> {
  const t = strings(lang);
  const base = baseFor(payload, { tags: [] }, t, undefined, lang)!;
  const out: Record<string, string> = {};
  // Device health's (the capture's monitor incident is another row).
  for (const r of (base.incidents as IncidentRow[]).filter((x) => x.source?.kind === "watches" && x.source.w.id === "device_health")) {
    const i = r.source!;
    const ctx = { t, lang, now: NOW, details: base.details, time: () => null };
    const d = base.details.get(i.key);
    out[r.rule ?? r.title] = incidentCheckWords(r, itemPhrase(i, ctx), d, t, lang) ?? `(watch) ${itemPhrase(i, ctx).long}`;
  }
  return out;
}

const WANT = {
  en: { off: "Coffee plug: offline", low: "Hallway motion: 15 %" },
  lt: { off: "Coffee plug: be ryšio", low: "Hallway motion: 15 %" },
  de: { off: "Coffee plug: offline", low: "Hallway motion: 15 %" },
} as const;

describe("Device health's incidents: each row says its own check", () => {
  it("two incidents: each its own problems, never the combined count (EN, LT, DE)", () => {
    for (const [lang, want] of Object.entries(WANT)) {
      const got = rows(scene(both(), [LOW(), OFF()]), lang);
      expect(got["Low batteries"], lang).toBe(want.low);
      expect(got["Devices offline"], lang).toBe(want.off);
      // The combined line the rows said before (the watch's own phrase, as Needs attention still says it).
      const t = strings(lang);
      const base = baseFor(scene(both(), [LOW(), OFF()]), { tags: [] }, t, undefined, lang)!;
      const dh = base.items.find((x) => x.kind === "watches" && x.w.id === "device_health")!;
      const combined = detailSummary(base.details.get(dh.key)!, t);
      expect(combined, lang).toBe(itemPhrase(dh, { t, lang, now: NOW, details: base.details, time: () => null }).long);
      expect(combined, lang).toMatch(/1.*1/);
      for (const words of Object.values(got)) expect(words, lang).not.toBe(combined);
    }
  });

  it("a single incident: its own check only", () => {
    for (const [lang, want] of Object.entries(WANT)) {
      expect(rows(scene(both(), [LOW()]), lang), lang).toEqual({ "Low batteries": want.low });
      expect(rows(scene(both(), [OFF()]), lang), lang).toEqual({ "Devices offline": want.off });
    }
  });

  it("a check with nothing wrong now, its incident still open: OK again, never the other checks' problems", () => {
    for (const lang of ["en", "lt", "de"]) {
      const closing = goneStrings(lang).okClosing;
      // The battery is fine again; the device is still offline.
      const got = rows(scene(both({ problems: 1, items: [offline("Coffee plug", 1)] as WfWatch["items"] }), [LOW(), OFF()]), lang);
      expect(got["Low batteries"], lang).toBe(closing);
      expect(got["Devices offline"], lang).toBe(WANT[lang as keyof typeof WANT].off);
      // Critical batteries: none is critical (Hallway motion is low).
      expect(rows(scene(both(), [CRIT]), lang)["Critical batteries"], lang).toBe(closing);
    }
    expect(goneStrings("en").okClosing).toBe("OK again — closing the incident");
  });

  it("a critical battery belongs to Critical batteries, a low one to Low batteries", () => {
    const front = { ...battery, name: "Front door", value: 3, entity_id: "sensor.front_door_battery" };
    const batteries = (realDh.batteries ?? []).map((b) => (b.entity_id === "sensor.front_door_battery" ? { ...b, level: 3, status: "critical" } : b));
    const got = rows(scene(both({ problems: 3, items: [offline("Coffee plug", 1), battery, front] as WfWatch["items"], batteries }), [LOW(), OFF(), CRIT]), "en");
    expect(got).toEqual({ "Low batteries": "Hallway motion: 15 %", "Devices offline": "Coffee plug: offline", "Critical batteries": "Front door: 3 %" });
  });

  it("many problems: three by name, then how many more (in the user's language)", () => {
    const items = ["Coffee plug", "Kitchen plug", "Desk lamp", "Hall light", "TV plug"].map((n, k) => offline(n, k + 1));
    const words = (lang: string) => rows(scene(both({ problems: 6, items: [...items, battery] as WfWatch["items"] }), [OFF()]), lang)["Devices offline"];
    expect(words("en")).toBe("Coffee plug: offline · Kitchen plug: offline · Desk lamp: offline · +2 more");
    expect(words("lt")).toBe("Coffee plug: be ryšio · Kitchen plug: be ryšio · Desk lamp: be ryšio · ir dar 2");
    expect(words("de")).toBe("Coffee plug: offline · Kitchen plug: offline · Desk lamp: offline · +2 weitere");
  });

  it("an older WatchFor without check keys: matched by the rule's name", () => {
    expect(rows(scene(both(), [LOW(null), OFF(null)]), "de")).toEqual({ "Low batteries": WANT.de.low, "Devices offline": WANT.de.off });
    expect(deviceCheckOf({ id: "device_health", check_names: ["Devices offline", "Low batteries", "Critical batteries"] }, null, "Critical batteries")).toBe("batteries_critical");
    expect(deviceCheckOf({ id: "backups", check_keys: ["backups"] }, "batteries_low", null)).toBeNull();
    expect(deviceCheckOf({ id: "device_health" }, "something_else", null)).toBeNull();
  });

  it("held after a restart or not Device health: the rows say what they said", () => {
    const held = rows(scene({ state: "unknown", problems: 0, items: [], pending: "starting", back: 0, total: 5, back_unit: "devices" }, [LOW(), OFF()]), "en");
    // Not this module's: the held rows keep the incident's own text (pending.ts startingIncidentLines).
    for (const words of Object.values(held)) expect(words.startsWith("(watch) ")).toBe(true);
  });
});
