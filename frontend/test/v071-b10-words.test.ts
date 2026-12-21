/**
 * QA 0.7.1 batch 10 (stage):
 *
 * - The Zigbee coordinator at warning level read "Zigbee coordinator — 1 needs attention" in the headline, on the Home
 *   health tile and in Needs attention. Its problem row carries a state code (zigbee.py coordinator_status, sent by
 *   report.card_items as `state`, with `since`): "offline" (the bridge off) and "unavailable" (no state: Zigbee2MQTT or
 *   its broker away), "mqtt_not_loaded", "no_entity", "not_loaded" (ZHA) and "repair" (ZHA) now have words of their
 *   own, with since when (every code but repair), the same on every surface; the Home health tile says them without
 *   the time.
 * - The hero said "1 open incidents, not acknowledged" (and "3 open incidents" beside three items that each said
 *   "(incident open)"). It counts only the incidents it doesn't name: "1 other open incident", in every language's
 *   plural forms.
 */
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { clockTime } from "../src/format";
import { COORDINATOR_CODES, coordinatorAdvice, detailSummary, watchDetails, withSeverity } from "../src/groups";
import { strings } from "../src/i18n";
import { isTrimOf, itemPhrase, PHRASE_SURFACES, phraseOn, type PhraseCtx } from "../src/item-phrase";
import type { Item } from "../src/model";
import { baseFor, type Base } from "../src/overview";
import type { StatusPayload, WfMonitor, WfWatch, WfWatchItem } from "../src/types";

const NOW = Date.parse("2026-12-19T15:30:00Z");
const ago = (min: number) => new Date(NOW - min * 60_000).toISOString();
const LANGS = ["en", "lt", "de"] as const;
type Lang = (typeof LANGS)[number];
const plain = (s: string) => s.replace(/[\u00a0\u202f]/g, " ");
const COUNT_ONLY = /needs? attention|reikia dėmesio|zu beachten|\b1 problem/i;

beforeAll(() => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW);
});
afterAll(() => {
  vi.useRealTimers();
});

/** A problem row as ZigbeeEvaluator makes it and report.card_items sends it. */
const row = (state: string | null, name = "Zigbee2MQTT Bridge", since = ago(47)): WfWatchItem =>
  ({
    kind: "coordinator",
    ok: false,
    name,
    since,
    ...(state ? { state } : {}),
    entity_id: "binary_sensor.zigbee2mqtt_bridge_connection_state",
    icon: "mdi:zigbee",
    integration: "mqtt",
  }) as WfWatchItem;
// zigbee.py + watches.py ZigbeeWatch.evaluate + report.card_items, per code: a ZHA entry is named "ZHA" (integration
// "zha", no entity); a bridge without its Connection state sensor has no entity; a repair has no since (no grace, no
// time kept); card_items drops every empty field.
const ZHA = new Set(["not_loaded", "repair"]);
const realRow = (code: string): WfWatchItem => {
  const r = row(code, ZHA.has(code) ? "ZHA" : "Zigbee2MQTT Bridge") as WfWatchItem & Record<string, unknown>;
  if (ZHA.has(code)) r.integration = "zha";
  if (ZHA.has(code) || code === "no_entity") delete r.entity_id;
  if (code === "repair") delete r.since;
  return r;
};
const zigbee = (items: WfWatchItem[]): WfWatch => ({
  id: "zigbee",
  name: "Zigbee coordinator",
  kind: "preset",
  state: "failing",
  severity: "warning",
  reason: "Zigbee2MQTT Bridge offline (since 16:43)",
  problems: items.length,
  items,
  check_keys: ["zigbee"],
});
const payload = (watches: WfWatch[]): StatusPayload => ({
  entries: [{ entry_id: "e1", updated_at: ago(0), home: { state: "active", monitor_id: "home" }, monitors: [{ id: "home", name: "Maple Street", type: "home", status: "up" } as WfMonitor], hosts: [], watches, incidents: [] }],
});
const baseOf = (watches: WfWatch[], lang: string): Base => baseFor(payload(watches), { tags: [] }, strings(lang), lang, lang)!;
const time = (lang: string) => (v: string | number | null) => clockTime(v, { language: lang, time_format: "24" }, NOW);
const ctxFor = (b: Base, lang: string): PhraseCtx => ({ t: strings(lang), lang, now: NOW, numLoc: lang, details: b.details, time: time(lang) });
const itemOf = (b: Base, id: string): Item => {
  const i = b.items.find((x) => x.id === id);
  if (!i) throw new Error(`no item ${id}`);
  return i;
};

// What each code says, mid-sentence (the time follows on the long one).
const WORDS: Record<(typeof COORDINATOR_CODES)[number], Record<Lang, string>> = {
  offline: { en: "Zigbee2MQTT Bridge offline", lt: "Zigbee2MQTT Bridge be ryšio", de: "Zigbee2MQTT Bridge offline" },
  unavailable: { en: "Zigbee2MQTT Bridge: no status from Zigbee2MQTT", lt: "Zigbee2MQTT Bridge: Zigbee2MQTT nepraneša būsenos", de: "Zigbee2MQTT Bridge: kein Status von Zigbee2MQTT" },
  mqtt_not_loaded: { en: "Zigbee2MQTT Bridge: MQTT integration not running", lt: "Zigbee2MQTT Bridge: neveikia MQTT integracija", de: "Zigbee2MQTT Bridge: MQTT-Integration nicht aktiv" },
  no_entity: {
    en: "Zigbee2MQTT Bridge: Connection state sensor missing or disabled",
    lt: "Zigbee2MQTT Bridge: jutiklis „Connection state“ pašalintas ar išjungtas",
    de: "Zigbee2MQTT Bridge: Sensor „Connection state“ fehlend oder deaktiviert",
  },
  not_loaded: { en: "ZHA not running", lt: "ZHA neveikia", de: "ZHA nicht aktiv" },
  repair: { en: "ZHA reports a problem", lt: "ZHA praneša apie problemą", de: "ZHA meldet ein Problem" },
};
const SINCE: Record<Lang, string> = { en: "since", lt: "nuo", de: "seit" };

describe("the Zigbee coordinator says why, from its row's state code, on every surface", () => {
  for (const code of COORDINATOR_CODES) {
    for (const lang of LANGS) {
      it(`${lang}: ${code}`, () => {
        const b = baseOf([zigbee([realRow(code)])], lang);
        const i = itemOf(b, "zigbee");
        expect(i.severity).toBe("warning");
        const p = itemPhrase(i, ctxFor(b, lang));
        expect(p.kind).toBe("counts");
        const at = time(lang)(ago(47))!;
        if (code === "repair") {
          // No time kept for a repair (zigbee.py): its words alone, never a "since".
          expect(plain(p.long)).toBe(WORDS[code][lang]);
          expect(p.long).not.toContain(SINCE[lang]);
        } else {
          expect(plain(p.long)).toBe(`${WORDS[code][lang]} ${SINCE[lang]} ${plain(at)}`);
          // "since 18:59" never splits from its time.
          expect(p.long).toContain(`${SINCE[lang]}\u00a0`);
        }
        // Never the count, never the integration's advice (that stays in its reason).
        expect(plain(p.long)).not.toMatch(/\(|plugged|Repairs|Remontai|Reparaturen|eingesteckt|radijas/);
        // The Home health tile: the same words without the time.
        expect(plain(p.short)).toBe(WORDS[code][lang]);
        expect(isTrimOf(p.short, p.long)).toBe(true);
        // It starts with the coordinator's name: as written on every surface (never re-cased).
        expect(p.named).toBe(true);
        for (const s of PHRASE_SURFACES) {
          expect(phraseOn(s, p, lang), s).toBe(s === "healthTile" ? p.short : p.long);
          expect(phraseOn(s, p, lang), s).not.toMatch(COUNT_ONLY);
        }
        // The dialog's "What's wrong · …" with the time, as the hero.
        if (i.kind !== "watches") throw new Error("not a watch");
        expect(detailSummary(withSeverity(watchDetails(i.w, NOW), false)!, strings(lang), { now: NOW, lang, time: time(lang) })).toBe(p.long);
      });
    }
  }

  it("a name as its user wrote it stays as written at the start of a row ('zigbee bridge')", () => {
    const b = baseOf([zigbee([row("offline", "zigbee bridge")])], "en");
    const p = itemPhrase(itemOf(b, "zigbee"), ctxFor(b, "en"));
    for (const s of ["attentionRow", "incidentRow", "watchTile"] as const) expect(plain(phraseOn(s, p, "en")).startsWith("zigbee bridge offline since"), s).toBe(true);
  });

  it("two bridges: each by its name, with its time", () => {
    const b = baseOf([zigbee([row("offline", "Upstairs bridge", ago(30)), row("unavailable", "Garage bridge", ago(90))])], "en");
    const p = itemPhrase(itemOf(b, "zigbee"), ctxFor(b, "en"));
    expect(plain(p.short)).toBe("Upstairs bridge offline · Garage bridge: no status from Zigbee2MQTT");
    expect(isTrimOf(p.short, p.long)).toBe(true);
    expect(plain(p.long)).toMatch(/^Upstairs bridge offline since \d\d:\d\d · Garage bridge: no status from Zigbee2MQTT since \d\d:\d\d$/);
  });

  it("an older integration (no code): today's words", () => {
    const b = baseOf([zigbee([row(null)])], "en");
    expect(plain(itemPhrase(itemOf(b, "zigbee"), ctxFor(b, "en")).long)).toBe("1 needs attention");
  });

  it("every code zigbee.py sends on a problem row has words: none falls back to '1 needs attention'", () => {
    // coordinator_status's codes, less "online" (ok) and "starting" (no verdict: no row).
    expect([...COORDINATOR_CODES].sort()).toEqual(["mqtt_not_loaded", "no_entity", "not_loaded", "offline", "repair", "unavailable"]);
    for (const code of COORDINATOR_CODES) {
      for (const lang of ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"]) {
        const b = baseOf([zigbee([realRow(code)])], lang);
        expect(plain(itemPhrase(itemOf(b, "zigbee"), ctxFor(b, lang)).long), `${code}/${lang}`).not.toMatch(COUNT_ONLY);
      }
    }
  });

  it("a code this card doesn't know (a newer integration): today's words", () => {
    const b = baseOf([zigbee([row("radio_gone")])], "en");
    expect(plain(itemPhrase(itemOf(b, "zigbee"), ctxFor(b, "en")).long)).toBe("1 needs attention");
  });

  it("ZHA down and a bridge offline: each by its name, the repair without a time", () => {
    const b = baseOf([zigbee([realRow("repair"), row("offline", "Garage bridge", ago(30))])], "en");
    const p = itemPhrase(itemOf(b, "zigbee"), ctxFor(b, "en"));
    expect(plain(p.short)).toBe("ZHA reports a problem · Garage bridge offline");
    expect(plain(p.long)).toMatch(/^ZHA reports a problem · Garage bridge offline since \d\d:\d\d$/);
    expect(isTrimOf(p.short, p.long)).toBe(true);
  });

  it("no since (none sent): the words without a time", () => {
    const item = row("offline");
    delete item.since;
    const b = baseOf([zigbee([item])], "en");
    const p = itemPhrase(itemOf(b, "zigbee"), ctxFor(b, "en"));
    expect(plain(p.long)).toBe("Zigbee2MQTT Bridge offline");
    expect(p.short).toBe(p.long);
  });

  it("every language has its own words (never empty)", () => {
    for (const lang of ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"]) {
      const t = strings(lang);
      expect(t.coordinatorOffline("Bridge"), lang).toMatch(/^Bridge\s?\S/);
      expect(t.coordinatorUnavailable("Bridge"), lang).toMatch(/^Bridge\s?:/);
      expect(t.coordinatorUnavailable("Bridge"), lang).toContain("Zigbee2MQTT");
      // The four codes added after: each starts with the coordinator's name, names what it says as written.
      expect(t.coordinatorMqttNotLoaded("Bridge"), lang).toMatch(/^Bridge\s?:/);
      expect(t.coordinatorMqttNotLoaded("Bridge"), lang).toContain("MQTT");
      expect(t.coordinatorNoEntity("Bridge"), lang).toMatch(/^Bridge\s?:/);
      expect(t.coordinatorNoEntity("Bridge"), lang).toContain("Connection state");
      expect(t.coordinatorNotLoaded("ZHA"), lang).toMatch(/^ZHA \S/);
      expect(t.coordinatorRepair("ZHA"), lang).toMatch(/^ZHA \S/);
      // A time follows them on the long form: none ends in punctuation that would strand it.
      for (const w of [t.coordinatorMqttNotLoaded("B"), t.coordinatorNoEntity("B"), t.coordinatorNotLoaded("ZHA"), t.coordinatorRepair("ZHA")]) expect(w, lang).not.toMatch(/[.?!)]$/);
    }
  });
});

describe("the integration's advice: one muted line in the dialog, only when it says more than the card's words", () => {
  // describe.py, as Home Assistant's language writes it.
  const REASON = {
    en: { repair: "ZHA reports a problem (Settings › Repairs)", mqtt_not_loaded: "Zigbee2MQTT Bridge: the MQTT integration isn't running" },
    lt: { repair: "ZHA praneša apie problemą (Nustatymai › Remontai)", mqtt_not_loaded: "Zigbee2MQTT Bridge: neveikia MQTT integracija" },
  } as const;
  for (const lang of ["en", "lt"] as const) {
    it(`${lang}: repair says where to look (shown); the MQTT integration not running says only its status (not shown)`, () => {
      expect(coordinatorAdvice({ reason: REASON[lang].repair, items: [realRow("repair")] })).toBe(REASON[lang].repair);
      expect(coordinatorAdvice({ reason: REASON[lang].mqtt_not_loaded, items: [realRow("mqtt_not_loaded")] })).toBeNull();
    });
  }
  it("no coordinator row (or no reason): nothing", () => {
    expect(coordinatorAdvice({ reason: "ZHA reports a problem (Settings › Repairs)", items: [] })).toBeNull();
    expect(coordinatorAdvice({ reason: null, items: [realRow("repair")] })).toBeNull();
  });
});
