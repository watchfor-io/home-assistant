// 0.7.1 review: a row or a tile starts its line with a capital, and that capital changed a user's own names: "iPhone
// battery: low" read "IPhone battery: low", an entity called "eBike" read "EBike". Only our own leading words get a
// capital ("Checking eBike charger — offline, …"); a phrase that starts with a name (a sensor's, a device's) or with the
// integration's own line stays as written on every surface: the hero, Needs attention, Open incidents and the tile.
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { clockTime, capitalize, startsWithMixedCase } from "../src/format";
import { strings } from "../src/i18n";
import { itemPhrase, namedPhrase, phraseOn, upperFirst, type ItemPhrase, type PhraseCtx } from "../src/item-phrase";
import { baseFor, type Base } from "../src/overview";
import type { StatusPayload, WfIncident, WfMonitor, WfWatch, WfWatchItem } from "../src/types";
import { heldWordFor } from "../src/watch-names";

const NOW = Date.parse("2026-12-19T15:30:00Z");
const ago = (min: number) => new Date(NOW - min * 60_000).toISOString();
const ahead = (min: number) => new Date(NOW + min * 60_000).toISOString();
const LANGS = ["en", "lt", "de"] as const;

beforeAll(() => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW);
});
afterAll(() => {
  vi.useRealTimers();
});

const W = (id: string, name: string, extra: Partial<WfWatch> = {}): WfWatch => ({ id, name, kind: "custom", state: "ok", reason: null, problems: 0, items: [], check_keys: [id], ...extra });
const incident = (key: string, title: string): WfIncident => ({
  id: 9100 + key.length,
  title,
  rule_name: title,
  check_key: key,
  monitor_id: "home",
  monitor_name: "Maple Street",
  severity: "critical",
  acknowledged: false,
  started_at: ago(20),
});
const entity = (name: string, state: string): WfWatchItem => ({ kind: "entity", ok: false, name, since: ago(8), state, entity_id: `sensor.${name.toLowerCase().replace(/\W+/g, "_")}` }) as WfWatchItem;

const payloadOf = (w: WfWatch, withIncident = true): StatusPayload => ({
  entries: [
    {
      entry_id: "e1",
      updated_at: ago(0),
      home: { state: "active", monitor_id: "home" },
      monitors: [{ id: "home", name: "Maple Street", type: "home", status: "up" } as WfMonitor],
      hosts: [],
      watches: [w],
      incidents: withIncident ? [incident(w.id, w.name)] : [],
    },
  ],
});

const phraseOf = (w: WfWatch, lang: string, withIncident = true): { b: Base; p: ItemPhrase; name: string } => {
  const t = strings(lang);
  const b = baseFor(payloadOf(w, withIncident), { tags: [] }, t, lang, lang)!;
  const i = b.items.find((x) => x.id === w.id)!;
  const locale = { language: lang, time_format: "24" as const };
  const ctx: PhraseCtx = { t, lang, now: NOW, numLoc: lang, details: b.details, time: (v) => clockTime(v, locale, NOW), heldWord: heldWordFor(undefined, lang) };
  return { b, p: itemPhrase(i, ctx), name: i.name };
};

/** Each surface as the panel says it: the hero's sentence (headOne), its Needs attention row, Open incidents, the tile. */
const onEvery = (p: ItemPhrase, name: string, lang: string) => ({
  hero: strings(lang).headOne(name, phraseOn("hero", p, lang)),
  heroList: namedPhrase(name, phraseOn("hero", p, lang)),
  attentionRow: phraseOn("attentionRow", p, lang),
  incidentRow: phraseOn("incidentRow", p, lang),
  watchTile: phraseOn("watchTile", p, lang),
});

// The integration's lines, as it sends them (each sensor by its name first: describe.join_problems).
const CASES: { what: string; watch: WfWatch; phrase: string; kind: string }[] = [
  {
    what: '"iPhone battery: low" (a watch of your own)',
    watch: W("phone", "Phone battery", { state: "failing", severity: "warning", reason: "iPhone battery: low", problems: 1, items: [entity("iPhone battery", "low")] }),
    phrase: "iPhone battery: low",
    kind: "own",
  },
  {
    what: 'an entity called "eBike"',
    watch: W("bike", "eBike charging", { state: "failing", severity: "warning", reason: "eBike: unavailable", problems: 1, items: [entity("eBike", "unavailable")] }),
    phrase: "eBike: unavailable",
    kind: "own",
  },
  {
    what: "a name all in small letters (kept too: never guessed from its letters)",
    watch: W("leak", "kitchen leak", { state: "failing", severity: "critical", safety: true, reason: "kitchen leak sensor: wet", problems: 1, items: [entity("kitchen leak sensor", "wet")] }),
    phrase: "kitchen leak sensor: wet",
    kind: "own",
  },
  {
    what: "a built-in check's line from the integration that starts with a device's name",
    watch: W("system", "System health", { kind: "preset", state: "failing", severity: "warning", reason: "eBike charger: not responding", problems: 1 }),
    phrase: "eBike charger: not responding",
    kind: "said",
  },
];

describe("a name at the start of a phrase stays as written on every surface", () => {
  for (const c of CASES) {
    for (const lang of LANGS) {
      it(`${lang}: ${c.what}`, () => {
        const { p, name } = phraseOf(c.watch, lang);
        expect(p.kind).toBe(c.kind);
        expect(p.named).toBe(true);
        const on = onEvery(p, name, lang);
        for (const s of ["attentionRow", "incidentRow", "watchTile"] as const) expect(on[s], s).toBe(c.phrase);
        // The hero: "1 problem: Phone battery — iPhone battery: low" (German's dash is its own).
        expect(on.hero.endsWith(` ${c.phrase}`), on.hero).toBe(true);
        expect(on.hero).toContain(name);
        expect(on.heroList).toBe(`${name} — ${c.phrase}`);
        // Never the capital the review found ("IPhone", "EBike", "Kitchen").
        for (const text of Object.values(on)) expect(text).not.toMatch(/IPhone|EBike|Kitchen leak sensor/);
      });
    }
  }
});

describe("our own leading word still starts with a capital; a name inside it stays", () => {
  const grace = W("bike", "eBike charger", { state: "unknown", reason: "eBike charger offline — waiting 2 min before alerting", pending: "grace", pending_until: ahead(1), grace_until: ahead(1), grace_name: "eBike charger", grace_what: "offline" });
  const want = {
    en: "Checking eBike charger — offline, waiting 1 min",
    lt: "Tikrinama: eBike charger – offline, laukiama 1 min.",
    de: "Wird geprüft: eBike charger — offline, 1 Min. Wartezeit",
  };
  for (const lang of LANGS) {
    it(`${lang}: a grace ("checking …")`, () => {
      const { p } = phraseOf(grace, lang, false);
      expect(p.kind).toBe("grace");
      expect(p.named).toBeUndefined();
      expect(phraseOn("watchTile", p, lang)).toBe(want[lang]);
      expect(phraseOn("attentionRow", p, lang)).toBe(want[lang]);
      expect(phraseOn("incidentRow", p, lang)).toBe(want[lang]);
      // Mid-sentence in the hero, as before.
      expect(phraseOn("hero", p, lang)).toBe(want[lang].charAt(0).toLocaleLowerCase(lang) + want[lang].slice(1));
    });
  }
  const held = W("door", "Door or window left open", {
    kind: "preset",
    state: "failing",
    severity: "critical",
    safety: true,
    reason: "Front door: closed when last seen · offline since 15:57",
    problems: 1,
    items: [{ kind: "offline", ok: false, name: "Front door", since: ago(33), device_id: "dev-door" } as WfWatchItem],
    alarm_offline: [{ entity_id: "binary_sensor.front_door_contact", name: "Front door", since: ago(33), last: "closed" }],
  });
  for (const [lang, start] of [
    ["en", "Closed when last seen · offline since "],
    ["lt", "Paskutinį kartą: closed · be ryšio nuo "],
    ["de", "Zuletzt: closed · offline seit "],
  ] as const) {
    it(`${lang}: a held alarm ("closed when last seen")`, () => {
      const { p } = phraseOf(held, lang);
      expect(p.kind).toBe("held");
      for (const s of ["attentionRow", "incidentRow", "watchTile"] as const) expect(phraseOn(s, p, lang).replace(/ /g, " ").startsWith(start), s).toBe(true);
    });
  }
});

describe("the capital itself (upperFirst, capitalize)", () => {
  it("a first word that starts small with a capital after it is a name", () => {
    for (const text of ["iPhone battery: low", "eBike: unavailable", "macOS host", "eBike"]) {
      expect(startsWithMixedCase(text), text).toBe(true);
      expect(upperFirst(text, "en")).toBe(text);
      expect(capitalize(text)).toBe(text);
    }
  });
  it("our own words get their capital, in the text's language", () => {
    expect(upperFirst("checking after restart", "en")).toBe("Checking after restart");
    expect(upperFirst("tikrinama: eBike", "lt")).toBe("Tikrinama: eBike");
    expect(upperFirst("überprüft", "de")).toBe("Überprüft");
    expect(capitalize("wird geprüft: eBike charger")).toBe("Wird geprüft: eBike charger");
    for (const text of ["checking", "OK again", "CPU 97%", "23 devices offline", ""]) expect(startsWithMixedCase(text), text).toBe(false);
  });
});
