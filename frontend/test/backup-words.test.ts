/**
 * QA 0.7.1 (real HA, e2e shot 070): Backups said only "1 needs attention" in the hero ("Also needs attention: Backups —
 * 1 needs attention"), on the Home health tile, in its Needs attention row and on its own tile, while the integration
 * knew why: its item's state code (watches.py: "not_set_up", "never", "failed", "too_old"). Now each code has its own
 * words, in every language, the same on every surface (only the case at the start of a line differs). And the Home
 * health tile under "2 need attention" names both, never only the first.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { clockTime, relativeTime } from "../src/format";
import { BACKUP_CODES, detailSummary, watchDetails, withSeverity } from "../src/groups";
import { strings } from "../src/i18n";
import { NBSP } from "../src/nbsp";
import { isTrimOf, itemPhrase, lowerFirst, namedPhrase, PHRASE_SURFACES, phraseOn, type PhraseCtx } from "../src/item-phrase";
import type { Item, WatchItem } from "../src/model";
import { baseFor, homeHealth, type Base } from "../src/overview";
import { healthTileLead, healthTileValue, homeAttention, statusWords } from "../src/status-words";
import type { StatusPayload, WfIncident, WfMonitor, WfWatch, WfWatchItem } from "../src/types";

const NOW = Date.parse("2026-12-19T15:30:00Z");
const ago = (min: number) => new Date(NOW - min * 60_000).toISOString();
const LANGS = ["en", "lt", "de"] as const;
type Lang = (typeof LANGS)[number];
const plain = (s: string) => s.replace(/[  ]/g, " ");

beforeAll(() => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW);
});
afterAll(() => {
  vi.useRealTimers();
});

// The real Backups watch (harness/fixtures/real/status_after.json: not set up, a warning) and Device health's shape.
const HERE = dirname(fileURLToPath(import.meta.url));
const REAL = JSON.parse(readFileSync(join(HERE, "../harness/fixtures/real/status_after.json"), "utf8")) as { result: StatusPayload };
const realBackups = REAL.result.entries[0]!.watches!.find((w) => w.id === "backups")!;

/** Backups failing with `code`, as watches.py sends it (its last success on the item for "failed" and "too_old"). */
function backups(code: string | null): WfWatch {
  const since = code === "too_old" ? ago(3 * 24 * 60 + 120) : code === "failed" ? ago(2 * 24 * 60) : null;
  const item = { ...realBackups.items![0]! } as WfWatchItem;
  if (code) item.state = code;
  else delete item.state;
  if (since) item.since = since;
  return { ...structuredClone(realBackups), state: "failing", problems: 1, items: [item], last_success_at: since };
}
const deviceHealth = (): WfWatch => ({
  id: "device_health",
  name: "Device health",
  kind: "preset",
  state: "failing",
  severity: "warning",
  reason: "Low batteries (1): Hall sensor 9 %",
  problems: 1,
  check_keys: ["device_health"],
  items: [{ kind: "battery", ok: false, name: "Hall sensor", value: 9, unit: "%", since: ago(50) } as WfWatchItem],
});
const incident = (key: string, title: string): WfIncident => ({
  id: 9100 + key.length,
  title,
  rule_name: title,
  check_key: key,
  monitor_id: "home",
  monitor_name: "Maple Street",
  severity: "warning",
  acknowledged: false,
  started_at: ago(30),
});

const payload = (watches: WfWatch[], incidents: WfIncident[] = []): StatusPayload => ({
  entries: [{ entry_id: "e1", updated_at: ago(0), home: { state: "active", monitor_id: "home" }, monitors: [{ id: "home", name: "Maple Street", type: "home", status: "up" } as WfMonitor], hosts: [], watches, incidents }],
});
const baseOf = (watches: WfWatch[], lang: string, incidents: WfIncident[] = []): Base => baseFor(payload(watches, incidents), { tags: [] }, strings(lang), lang, lang)!;
const ctxFor = (b: Base, lang: string): PhraseCtx => ({
  t: strings(lang),
  lang,
  now: NOW,
  numLoc: lang,
  details: b.details,
  time: (v) => clockTime(v, { language: lang, time_format: "24" }, NOW),
});
const itemOf = (b: Base, id: string): Item => {
  const i = b.items.find((x) => x.id === id);
  if (!i) throw new Error(`no item ${id}`);
  return i;
};

// Each code's words, mid-sentence, in each language (the integration's "1 needs attention" never).
const WORDS: Record<string, Record<Lang, RegExp>> = {
  not_set_up: { en: /^automatic backups not set up$/, lt: /^automatinės atsarginės kopijos neįjungtos$/, de: /^automatische Backups nicht eingerichtet$/ },
  never: { en: /^no backup yet$/, lt: /^dar nėra nė vienos kopijos$/, de: /^noch kein Backup$/ },
  failed: { en: /^last backup failed$/, lt: /^paskutinė kopija nepavyko$/, de: /^letztes Backup fehlgeschlagen$/ },
  too_old: { en: /^last backup 3 d ago$/, lt: /^paskutinė kopija prieš 3 d\.$/, de: /^letztes Backup vor 3 Tagen$/ },
};
const COUNT_ONLY = /needs? attention|reikia dėmesio|zu beachten|\b1 problem/i;

describe("Backups says why, from its item's state code, on every surface", () => {
  it("the codes are the integration's (watches.py BackupWatch.evaluate)", () => {
    expect([...BACKUP_CODES]).toEqual(["not_set_up", "never", "failed", "too_old"]);
    const src = readFileSync(join(HERE, "../../custom_components/watchfor/watches.py"), "utf8");
    for (const code of BACKUP_CODES) expect(src, code).toContain(`"${code}"`);
  });

  for (const code of BACKUP_CODES) {
    for (const lang of LANGS) {
      it(`${lang}: ${code}`, () => {
        const b = baseOf([backups(code)], lang, [incident("backups", "Backups")]);
        const i = itemOf(b, "backups");
        expect(i.severity).toBe("warning");
        const p = itemPhrase(i, ctxFor(b, lang));
        expect(p.kind).toBe("counts");
        expect(plain(p.long)).toMatch(WORDS[code]![lang]);
        // The Home health tile's short words are the same here (nothing to trim).
        expect(p.short).toBe(p.long);
        expect(isTrimOf(p.short, p.long)).toBe(true);
        // The hero, Needs attention, Open incidents and its own tile: word for word (a capital at a line's start).
        const long = lowerFirst(p.long, lang);
        for (const s of PHRASE_SURFACES) {
          const on = phraseOn(s, p, lang);
          expect(lowerFirst(on, lang), s).toBe(long);
          expect(on, s).not.toMatch(COUNT_ONLY);
        }
        // The detail dialog's "What's wrong · …" says it too.
        if (i.kind !== "watches") throw new Error("not a watch");
        expect(detailSummary(withSeverity(watchDetails(i.w, NOW), false)!, strings(lang), { now: NOW, lang })).toBe(p.long);
      });
    }
  }

  it("too_old: a number keeps its unit (no-break space), in every language", () => {
    for (const lang of LANGS) {
      const b = baseOf([backups("too_old")], lang);
      const p = itemPhrase(itemOf(b, "backups"), ctxFor(b, lang));
      expect(p.long.includes(`3${NBSP}`), `${lang}: ${p.long}`).toBe(true);
      expect(p.long.includes("3 "), `${lang}: ${p.long}`).toBe(false);
    }
  });

  it("every language has its own words for each code (never English, never empty)", () => {
    const en = strings("en");
    for (const lang of ["lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"]) {
      const t = strings(lang);
      for (const k of ["backupNotSetUp", "backupNever", "backupFailed"] as const) {
        expect(t[k], `${lang} ${k}`).toBeTruthy();
        expect(t[k], `${lang} ${k}`).not.toBe(en[k]);
      }
      // Too old: the card's "last backup <a time ago>" (the Recent row's words), its time ago as the card says it.
      const b = baseOf([backups("too_old")], lang);
      const p = itemPhrase(itemOf(b, "backups"), ctxFor(b, lang));
      expect(p.long, lang).toBe(t.lastBackup(relativeTime(ago(3 * 24 * 60 + 120), NOW, t)!));
    }
  });

  it("an older integration (no code): today's words", () => {
    const b = baseOf([backups(null)], "en");
    const p = itemPhrase(itemOf(b, "backups"), ctxFor(b, "en"));
    expect(plain(p.long)).toBe("1 needs attention");
  });

  it("a code it doesn't know: today's words", () => {
    const b = baseOf([backups("something_new")], "en");
    expect(plain(itemPhrase(itemOf(b, "backups"), ctxFor(b, "en")).long)).toBe("1 needs attention");
  });

  it("the severity is unchanged (a warning, amber), only the words", () => {
    for (const code of BACKUP_CODES) {
      const b = baseOf([backups(code)], "en");
      expect(itemOf(b, "backups").severity, code).toBe("warning");
    }
  });
});

describe("the real HA's screen (shot 070): the hero, the tile, the row and the incident row agree word for word", () => {
  it("en: not set up", () => {
    const b = baseOf([backups("not_set_up"), deviceHealth()], "en", [incident("backups", "Backups")]);
    const p = itemPhrase(itemOf(b, "backups"), ctxFor(b, "en"));
    const hero = namedPhrase("Backups", phraseOn("hero", p, "en"));
    const tile = namedPhrase("Backups", phraseOn("healthTile", p, "en"));
    expect(hero).toBe("Backups — automatic backups not set up");
    expect(tile).toBe(hero);
    expect(phraseOn("attentionRow", p, "en")).toBe("Automatic backups not set up");
    expect(phraseOn("incidentRow", p, "en")).toBe("Automatic backups not set up");
    expect(phraseOn("watchTile", p, "en")).toBe("Automatic backups not set up");
  });
  it("de: last backup too old", () => {
    const b = baseOf([backups("too_old")], "de");
    const p = itemPhrase(itemOf(b, "backups"), ctxFor(b, "de"));
    expect(plain(namedPhrase("Backups", phraseOn("hero", p, "de")))).toBe("Backups — letztes Backup vor 3 Tagen");
    for (const s of ["attentionRow", "incidentRow", "watchTile"] as const) expect(plain(phraseOn(s, p, "de")), s).toBe("Letztes Backup vor 3 Tagen");
  });
  it("lt: never", () => {
    const b = baseOf([backups("never")], "lt");
    const p = itemPhrase(itemOf(b, "backups"), ctxFor(b, "lt"));
    for (const s of ["attentionRow", "incidentRow", "watchTile"] as const) expect(phraseOn(s, p, "lt"), s).toBe("Dar nėra nė vienos kopijos");
  });
});

describe("the Home health tile names every one its word counts (shot 070: '2 need attention' over only 'Backups — …')", () => {
  const W = (id: string, name: string, severity: "warning" | "critical", reason = "Kitchen sensor: wet"): WfWatch => ({ id, name, kind: "custom", state: "failing", severity, reason, problems: 1, check_keys: [id] });
  const tileOf = (watches: WfWatch[], lang: Lang = "en") => {
    const b = baseOf(watches, lang);
    const t = strings(lang);
    const order = (i: Item) => (i.severity === "problem" ? 0 : 1);
    const attention = b.items.filter((i) => i.severity === "problem" || i.severity === "warning").sort((a, c) => order(a) - order(c));
    const att = homeAttention(attention, false);
    const named = (i: WatchItem) => namedPhrase(i.name, phraseOn("healthTile", itemPhrase(i, ctxFor(b, lang)), lang));
    const { lead, rest } = healthTileLead(att, named, t);
    const nameOf = (id: string) => itemOf(b, id).name;
    return { value: healthTileValue(homeHealth(b.items), att, false, t, statusWords(lang)), line: [lead, rest].filter(Boolean).join(" · "), nameOf };
  };

  it("en: the real HA's two (Backups, Device health): both named, short", () => {
    const got = tileOf([backups("not_set_up"), deviceHealth()]);
    expect(got.value).toBe("2 need attention");
    expect(got.line).toBe("Backups · Device health");
  });
  it("lt and de: the same, in the card's language", () => {
    const lt = tileOf([backups("not_set_up"), deviceHealth()], "lt");
    expect(lt.line).toBe(`${lt.nameOf("backups")} · ${lt.nameOf("device_health")}`);
    expect(lt.line).not.toMatch(COUNT_ONLY);
    const de = tileOf([backups("failed"), deviceHealth()], "de");
    expect(de.value).toBe("2 zu beachten");
    expect(de.line).toBe(`${de.nameOf("backups")} · ${de.nameOf("device_health")}`);
  });
  it("one: it with its phrase, as before", () => {
    const got = tileOf([backups("not_set_up")]);
    expect(got.value).toBe("1 needs attention");
    expect(got.line).toBe("Backups — automatic backups not set up");
  });
  it("a critical one leads with its phrase, the rest counted", () => {
    const got = tileOf([backups("never"), W("water", "Water leak", "critical")]);
    expect(got.value).toBe("1 problem");
    expect(got.line).toBe("Water leak — Kitchen sensor: wet · 1 needs attention");
  });
  it("two critical: both named, the rest counted", () => {
    const got = tileOf([backups("never"), W("water", "Water leak", "critical"), W("smoke", "Smoke alarm", "critical")]);
    expect(got.value).toBe("2 problems");
    expect(got.line).toBe("Water leak · Smoke alarm · 1 needs attention");
  });
  it("five: the first three by name, then how many more", () => {
    const got = tileOf([backups("never"), deviceHealth(), W("a", "Attic", "warning"), W("b", "Barn", "warning"), W("c", "Cellar", "warning")]);
    expect(got.value).toBe("5 need attention");
    expect(got.line.split(" · ")).toHaveLength(4);
    expect(got.line).toMatch(/ · \+2 more$/);
  });
});
