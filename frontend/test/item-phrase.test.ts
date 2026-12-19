import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { alertsOffStrings, showsAlertsOff } from "../src/alerts-off";
import { clockTime } from "../src/format";
import { goneStrings } from "../src/gone-i18n";
import { hostProblemShort, hostProblemText, hostViewOf } from "../src/host";
import { hostStrings } from "../src/host-i18n";
import { strings } from "../src/i18n";
import { hostPhrase, isTrimOf, itemPhrase, lowerFirst, namedPhrase, PHRASE_SURFACES, phraseOn, type ItemPhrase, type PhraseCtx, type PhraseKind } from "../src/item-phrase";
import type { Item } from "../src/model";
import { baseFor, type Base } from "../src/overview";
import { pendingTileNote } from "../src/pending";
import type { StatusPayload, WfHaHost, WfIncident, WfMonitor, WfWatch, WfWatchItem } from "../src/types";
import { heldWordFor } from "../src/watch-names";

// QA 0.7.1 batch 9 (owner rule): one item, one phrase. The real HA showed the door held offline as "Door or window
// left open — closed when last seen · offline since 03:57 PM (incident open)" in the hero and "…: 1 offline" on the
// Home health tile. The contract: for every state, every surface that names the item says the same words; only the
// Home health tile may say fewer (a trim: the times dropped), never other ones. In English, Lithuanian and German.

const NOW = Date.parse("2026-12-19T15:30:00Z");
const ago = (min: number) => new Date(NOW - min * 60_000).toISOString();
const ahead = (min: number) => new Date(NOW + min * 60_000).toISOString();
const GIB = 1024 ** 3;
const LANGS = ["en", "lt", "de"] as const;

beforeAll(() => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW);
});
afterAll(() => {
  vi.useRealTimers();
});

const W = (id: string, name: string, extra: Partial<WfWatch> = {}): WfWatch => ({ id, name, kind: "preset", state: "ok", reason: null, problems: 0, items: [], check_keys: [id], ...extra });
const incident = (key: string, title: string, extra: Partial<WfIncident> = {}): WfIncident => ({
  id: 9000 + key.length,
  title,
  rule_name: title,
  check_key: key,
  monitor_id: "home",
  monitor_name: "Maple Street",
  severity: "critical",
  acknowledged: false,
  started_at: ago(30),
  ...extra,
});

const offline = (n: number): WfWatchItem[] => Array.from({ length: n }, (_, k) => ({ kind: "offline", ok: false, name: `Plug ${k + 1}`, since: ago(40 + k), device_id: `dev-${k}` }) as WfWatchItem);
const lowBattery = (n: number): WfWatchItem[] => Array.from({ length: n }, (_, k) => ({ kind: "battery", ok: false, name: `Sensor ${k + 1}`, value: 9, unit: "%", since: ago(50) }) as WfWatchItem);

interface Case {
  state: string;
  /** The kind of phrase it must be (which words won). */
  kind: PhraseKind;
  watches?: WfWatch[];
  monitors?: WfMonitor[];
  hosts?: NonNullable<StatusPayload["entries"][number]["hosts"]>;
  incidents?: WfIncident[];
  /** The item named, by its id. */
  id: string;
  /** Words it must say in each language (long), and what the tile must not say. */
  says?: Partial<Record<(typeof LANGS)[number], RegExp>>;
  never?: RegExp;
}

const CASES: Case[] = [
  {
    state: "failing custom",
    kind: "own",
    id: "door",
    watches: [W("door", "Door or window left open", { kind: "custom", state: "failing", severity: "critical", safety: true, reason: "Hall door Contact: open", problems: 1, items: [{ kind: "entity", ok: false, name: "Hall door Contact", since: ago(9), state: "Open", entity_id: "binary_sensor.hall_door_contact" } as WfWatchItem] })],
    incidents: [incident("door", "Door or window left open")],
    says: { en: /^Hall door Contact: open$/, lt: /^Hall door Contact: open$/, de: /^Hall door Contact: open$/ },
    never: /\b1\s(problem|problema|Problem)\b/,
  },
  {
    state: "failing preset with counts",
    kind: "counts",
    id: "device_health",
    watches: [W("device_health", "Device health", { state: "failing", severity: "warning", reason: "23 devices offline", problems: 26, items: [...offline(23), ...lowBattery(3)] })],
    says: { en: /^23 devices offline · 3 low batteries$/, lt: /^23 .+ · 3 /, de: /^23 .+ · 3 / },
    // The tile said "23 offline" (other words than the hero's "23 devices offline").
    never: /^23\soffline\b/,
  },
  {
    state: "held offline",
    kind: "held",
    id: "door",
    watches: [
      W("door", "Door or window left open", {
        state: "failing",
        severity: "critical",
        safety: true,
        reason: "Front door: closed when last seen · offline since 15:57",
        problems: 1,
        items: [{ kind: "offline", ok: false, name: "Front door", since: ago(33), device_id: "dev-door" } as WfWatchItem],
        alarm_offline: [{ entity_id: "binary_sensor.front_door_contact", name: "Front door", since: ago(33), last: "closed" }],
      }),
    ],
    incidents: [incident("door", "Door or window left open")],
    says: { en: /^closed when last seen · offline since\s\d{1,2}:\d{2}/, lt: /^paskutinį kartą: closed · be ryšio nuo\s\d{1,2}:\d{2}/, de: /^zuletzt: closed · offline seit\s\d{1,2}:\d{2}/ },
    // The real HA's tile: "1 offline", as if it were only a sensor offline.
    never: /\b1\s(offline|be ryšio)\b|\b1\sdevice/,
  },
  {
    state: "held no reading",
    kind: "held",
    id: "freezer",
    watches: [
      W("freezer", "Freezer too warm", {
        kind: "custom",
        state: "failing",
        severity: "critical",
        reason: "Garage freezer temperature: -2 °C when last seen · no reading since 15:21",
        problems: 1,
        items: [{ kind: "entity", ok: false, name: "Garage freezer temperature", since: ago(9), state: "unknown", unit: "°C", threshold: -10, entity_id: "sensor.garage_freezer_temperature" } as WfWatchItem],
        alarm_offline: [{ entity_id: "sensor.garage_freezer_temperature", name: "Garage freezer temperature", since: ago(9), last: "-2 °C", no_reading: true }],
      }),
    ],
    says: { en: /^-2 °C when last seen · no reading since\s/, lt: /^paskutinį kartą: -2 °C · be rodmens nuo\s/, de: /^zuletzt: -2 °C · kein Messwert seit\s/ },
    never: /offline|be ryšio/,
  },
  {
    // 0.7.2: System health's error spike and stopped app in their own count words on every surface (countWord), never
    // "2 problems" or "1 integration failing".
    state: "System health: an error spike and a stopped app",
    kind: "counts",
    id: "system_health",
    watches: [
      W("system_health", "System health", {
        state: "failing",
        severity: "warning",
        reason: "Tuya: far more errors than usual",
        problems: 2,
        items: [
          { kind: "error_spike", ok: false, name: "Tuya", state: "Far more errors than usual", value: 312, integration: "tuya", key: "tuya", since: ago(120) } as WfWatchItem,
          { kind: "addon_stopped", ok: false, name: "Mosquitto broker", state: "Stopped", key: "core_mosquitto", since: ago(25) } as WfWatchItem,
        ],
      }),
    ],
    says: { en: /^1 error spike · 1 app stopped$/, lt: /^1 klaidų šuolis · 1 programėlė sustabdyta$/, de: /^1 Fehlerspitze · 1 App gestoppt$/ },
    never: /\b[12]\s(problems?|problema|Problem|integration)\b/,
  },
  {
    state: "grace",
    kind: "grace",
    id: "zigbee",
    watches: [W("zigbee", "Zigbee coordinator", { state: "unknown", reason: "Zigbee2MQTT Bridge offline — waiting 2 min before alerting", pending: "grace", pending_until: ahead(1), grace_until: ahead(1), grace_name: "Zigbee2MQTT Bridge", grace_what: "offline" })],
    says: { en: /^checking Zigbee2MQTT Bridge — offline, waiting 1\smin$/, lt: /^tikrinama: Zigbee2MQTT Bridge – offline, laukiama 1\smin\.$/, de: /^wird geprüft: Zigbee2MQTT Bridge — offline, 1\sMin\. Wartezeit$/ },
  },
  {
    state: "closing",
    kind: "closing",
    id: "water",
    watches: [W("water", "Water leak", { state: "ok", reason: "1 watched, all OK" })],
    incidents: [incident("water", "Water leak")],
    says: { en: /^OK again — closing the incident$/, lt: /^Vėl gerai — incidentas uždaromas$/, de: /^Wieder OK — der Vorfall wird geschlossen$/ },
    never: /all OK/,
  },
  {
    state: "can't check",
    kind: "cant",
    id: "water",
    watches: [W("water", "Water leak", { state: "unknown", reason: "Can't report right now (1): a sensor", pending: "sensors_unavailable", cant_check: [{ entity_id: "binary_sensor.bathroom_leak", name: "Bathroom leak sensor", since: ago(12), watches: 1 }] })],
    says: { en: /^Can't check · since\s\d{1,2}:\d{2}/, lt: /^Negalima patikrinti · nuo\s/, de: /^Prüfen nicht möglich · seit\s/ },
    never: /Can't report right now/,
  },
  {
    state: "host problem (a server over its CPU limit)",
    kind: "server",
    id: "edge",
    hosts: [{ id: "edge", name: "edge-eu-1", status: "up", cpu_pct: 97, mem_pct: 40, disk_pct: 30, last_seen_at: ago(1) } as never],
    says: { en: /^CPU 97\s?%$/, lt: /^CPU 97\s?%$/, de: /^CPU 97\s?%$/ },
    never: /Online|Prisijungęs/,
  },
  {
    state: "the monitor down",
    kind: "monitor",
    id: "shop",
    monitors: [{ id: "shop", name: "Shop", type: "http", target: "https://shop.example", status: "down", open_incident: { id: 4822, title: "Shop down", started_at: ago(6), acknowledged: false } } as WfMonitor],
    says: { en: /^Down$/ },
  },
];

const payloadFor = (c: Case): StatusPayload => ({
  entries: [
    {
      entry_id: "e1",
      updated_at: ago(0),
      home: { state: "active", monitor_id: "home" },
      monitors: [{ id: "home", name: "Maple Street", type: "home", status: "up" } as WfMonitor, ...(c.monitors ?? [])],
      hosts: c.hosts ?? [],
      watches: c.watches ?? [],
      incidents: c.incidents ?? [],
    },
  ],
});

const ctxFor = (b: Base, lang: string): PhraseCtx => {
  const locale = { language: lang, time_format: "24" };
  return {
    t: strings(lang),
    lang,
    now: NOW,
    numLoc: lang,
    details: b.details,
    time: (v) => clockTime(v, locale, NOW),
    heldWord: heldWordFor(undefined, lang),
  };
};

const itemOf = (b: Base, id: string): Item => {
  const i = b.items.find((x) => x.id === id);
  if (!i) throw new Error(`no item ${id}`);
  return i;
};

/** Every surface's words, the case at the start of a line aside (a watch's tile starts with a capital). */
const surfaces = (p: ItemPhrase, lang: string): Record<string, string> =>
  Object.fromEntries(PHRASE_SURFACES.map((s) => [s, lowerFirst(phraseOn(s, p, lang), lang)]));

describe("one item, one phrase: every surface says the same words (QA 0.7.1 batch 9)", () => {
  for (const c of CASES) {
    for (const lang of LANGS) {
      it(`${lang}: ${c.state}`, () => {
        const t = strings(lang);
        const b = baseFor(payloadFor(c), { tags: [] }, t, lang, lang)!;
        const i = itemOf(b, c.id);
        const p = itemPhrase(i, ctxFor(b, lang));
        expect(p.kind).toBe(c.kind);
        expect(p.long).not.toBe("");
        const words = c.says?.[lang];
        if (words) expect(p.long.replace(/ /g, " ")).toMatch(words);
        // The short one: the long one trimmed, never other words.
        expect(isTrimOf(p.short, p.long), `${p.short} | ${p.long}`).toBe(true);
        const on = surfaces(p, lang);
        const long = lowerFirst(p.long, lang);
        // The hero, Needs attention, Open incidents and the item's own tile: the long phrase, word for word.
        for (const s of ["hero", "attentionRow", "incidentRow", "watchTile"]) expect(on[s], s).toBe(long);
        // The Home health tile: contained in the hero's (its parts start the hero's parts).
        expect(isTrimOf(on.healthTile!, on.hero!), `${on.healthTile} | ${on.hero}`).toBe(true);
        // Named, as the hero and the tile show it: the tile's line is a trim of the hero's.
        expect(isTrimOf(namedPhrase(i.name, on.healthTile!), namedPhrase(i.name, on.hero!))).toBe(true);
        if (c.never) for (const text of Object.values(on)) expect(text).not.toMatch(c.never);
      });
    }
  }
});

describe("the held door, as on the real HA (03:57 PM)", () => {
  const c = CASES.find((x) => x.state === "held offline")!;
  for (const lang of LANGS) {
    it(`${lang}: the hero says the time, the tile the same words without it`, () => {
      const b = baseFor(payloadFor(c), { tags: [] }, strings(lang), lang, lang)!;
      const i = itemOf(b, "door");
      const p = itemPhrase(i, ctxFor(b, lang));
      const time = clockTime(ago(33), { language: lang, time_format: "24" }, NOW)!;
      expect(p.long).toContain(time);
      expect(p.short).not.toContain(time);
      expect(p.long.startsWith(p.short)).toBe(true);
      const hero = namedPhrase(i.name, phraseOn("hero", p, lang));
      const tile = namedPhrase(i.name, phraseOn("healthTile", p, lang));
      expect(hero.startsWith(tile)).toBe(true);
    });
  }
  it("en: word for word", () => {
    const b = baseFor(payloadFor(c), { tags: [] }, strings("en"), "en", "en")!;
    const p = itemPhrase(itemOf(b, "door"), ctxFor(b, "en"));
    expect(p.short.replace(/\u00a0/g, " ")).toBe("closed when last seen · offline");
    expect(p.long.replace(/ /g, " ")).toBe(`closed when last seen · offline since ${clockTime(ago(33), { language: "en", time_format: "24" }, NOW)}`);
    expect(namedPhrase("Door or window left open", p.short).replace(/\u00a0/g, " ")).toBe("Door or window left open — closed when last seen · offline");
  });
});

describe("the grace line: Home health's line (pendingTileNote) and the phrase are one", () => {
  const c = CASES.find((x) => x.state === "grace")!;
  for (const lang of LANGS) {
    it(lang, () => {
      const b = baseFor(payloadFor(c), { tags: [] }, strings(lang), lang, lang)!;
      const i = itemOf(b, "zigbee");
      if (i.kind !== "watches") throw new Error("not a watch");
      const p = itemPhrase(i, ctxFor(b, lang));
      expect(pendingTileNote(i.w, i.name, goneStrings(lang), undefined, NOW, lang)).toBe(phraseOn("watchTile", p, lang));
    });
  }
});

describe("Alerts off in WatchFor stays a note of its own", () => {
  for (const lang of LANGS) {
    it(lang, () => {
      const c = CASES[0]!;
      const watches = (c.watches ?? []).map((w) => ({ ...w, alerts_off: true }));
      const b = baseFor(payloadFor({ ...c, watches }), { tags: [] }, strings(lang), lang, lang)!;
      const i = itemOf(b, "door");
      if (i.kind !== "watches") throw new Error("not a watch");
      expect(showsAlertsOff(i)).toBe(true);
      const p = itemPhrase(i, ctxFor(b, lang));
      const note = alertsOffStrings(lang).note;
      for (const s of PHRASE_SURFACES) expect(phraseOn(s, p, lang)).not.toContain(note);
    });
  }
});

describe("Home Assistant's host over a limit: the tile's words are the hero's, trimmed", () => {
  const host = (extra: Partial<WfHaHost> = {}): WfHaHost => ({
    source: "psutil",
    unavailable: null,
    enabled: true,
    status: "problem",
    installation: "Home Assistant OS",
    hardware_page: null,
    limits: { cpu_pct: 90, cpu_for_s: 900, mem_pct: 90, mem_for_s: 900, disk_pct: 90, disk_free_min_bytes: 2 * GIB, db_max_bytes: 2 * GIB },
    verdicts: { host_cpu: "problem", host_memory: "ok", host_disk: "problem", host_database: "problem" },
    reading: { cpu_pct: 97, mem_pct: 41.3, disk_pct: 92.3, disk_free_bytes: 2.4 * GIB, disk_total_bytes: 31 * GIB, mem_used_bytes: 3.3 * GIB, mem_total_bytes: 8 * GIB, db_bytes: 2.5 * GIB, sampled_at: ago(1) },
    sensors: null,
    ...extra,
  });
  for (const lang of LANGS) {
    it(lang, () => {
      const hs = hostStrings(lang);
      const v = hostViewOf([{ entry_id: "e1", host: host() }])!;
      const p = hostPhrase(v, hs, lang, lang);
      expect(p.long).toBe(hostProblemText(v, hs, lang, lang));
      expect(p.short).toBe(hostProblemShort(v, hs, lang, lang));
      expect(p.short).not.toBe(p.long);
      expect(isTrimOf(p.short, p.long), `${p.short} | ${p.long}`).toBe(true);
      expect(isTrimOf(phraseOn("healthTile", p, lang), phraseOn("hero", p, lang))).toBe(true);
    });
  }
  it("en: word for word", () => {
    const v = hostViewOf([{ entry_id: "e1", host: host({ verdicts: { host_disk: "problem" } }) }])!;
    const p = hostPhrase(v, hostStrings("en"));
    // (No-break spaces between a number and its unit aside.)
    expect(p.long.replace(/\u00a0/g, " ")).toBe("Disk 92% full — over your 90% limit (2.4 GB free)");
    // It said "Disk 92% — over its limit": other words than the hero's.
    expect(p.short.replace(/\u00a0/g, " ")).toBe("Disk 92% full — over your 90% limit");
  });
});

describe("the contract's own check", () => {
  it("a trim keeps the words and their order; other words fail", () => {
    expect(isTrimOf("closed when last seen · offline", "closed when last seen · offline since 15:57")).toBe(true);
    expect(isTrimOf("", "anything")).toBe(true);
    expect(isTrimOf("1 offline", "closed when last seen · offline since 15:57")).toBe(false);
    expect(isTrimOf("23 offline · 3 low batteries", "23 devices offline · 3 low batteries")).toBe(false);
    expect(isTrimOf("Disk 92% — over its limit", "Disk 92% full — over your 90% limit (2.4 GB free)")).toBe(false);
    expect(isTrimOf("a · b · c", "a · b")).toBe(false);
  });
  it("mid-sentence: the first letter lower, words in capitals kept", () => {
    expect(lowerFirst("Closed when last seen")).toBe("closed when last seen");
    expect(lowerFirst("OK again — closing the incident")).toBe("OK again — closing the incident");
    expect(lowerFirst("CPU 97%")).toBe("CPU 97%");
    expect(lowerFirst("Paskutinį kartą: uždaryta", "lt")).toBe("paskutinį kartą: uždaryta");
  });
});
