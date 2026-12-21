import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { MISSED_LANGS, missedDeadline, missedLine } from "../src/deadline";
import { clockTime, profileTimes } from "../src/format";
import { LANGS, strings } from "../src/i18n";
import { itemPhrase, phraseOn, type PhraseCtx } from "../src/item-phrase";
import { baseFor } from "../src/overview";
import type { StatusPayload, WfMonitor, WfWatch } from "../src/types";

// 0.7.3 (QA 2026-12-20): a Spanish card said "Did not happen by 20 dic, 23:57" (the integration's English sentence,
// dated by the card). The card words a missed deadline itself, in its language and the profile's time format; es, pt
// and fr take their clock-only form before a time and another before a date (isClockOnly).
const NOW = Date.parse("2026-12-20T15:30:00Z");
beforeAll(() => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW);
});
afterAll(() => {
  vi.useRealTimers();
});

const bins = (since: string): WfWatch =>
  ({ id: "watch_bins", name: "Bins out by 7", kind: "custom", state: "failing", severity: "warning", reason: "Did not happen by 07:00", problems: 1, items: [{ kind: "event_missing", name: "Bins out by 7", since }] }) as WfWatch;
const payload = (w: WfWatch): StatusPayload => ({
  entries: [{ entry_id: "e1", updated_at: new Date(NOW).toISOString(), home: { state: "active", monitor_id: "home" }, monitors: [{ id: "home", name: "Maple Street", type: "home", status: "up" } as WfMonitor], hosts: [], watches: [w], incidents: [] }],
});
const ctx = (lang: string, h12 = false): PhraseCtx => {
  const locale = { language: lang, time_format: h12 ? "12" : "24" };
  return { t: strings(lang), lang, now: NOW, numLoc: lang, time: (v) => clockTime(v, locale, NOW) };
};
const phrase = (w: WfWatch, lang: string, h12 = false) => {
  const b = baseFor(payload(w), { tags: [] }, strings(lang), lang, lang)!;
  const i = b.items.find((x) => x.id === "watch_bins")!;
  return itemPhrase(i, ctx(lang, h12));
};

describe("0.7.3: a missed deadline in the user's words", () => {
  it("speaks every card language", () => {
    expect([...MISSED_LANGS].sort()).toEqual([...LANGS].sort());
  });

  it("es, pt, fr: the clock-only form before a time, another before a date", () => {
    expect(missedLine("es", "7:00")).toBe("No ocurrió antes de las 7:00");
    expect(missedLine("es", "20 dic, 23:57")).toBe("No ocurrió antes del 20 dic, 23:57");
    expect(missedLine("pt", "07:00")).toBe("Não aconteceu até às 07:00");
    expect(missedLine("pt", "20/12, 23:57")).toBe("Não aconteceu até 20/12, 23:57");
    expect(missedLine("fr", "07:00")).toBe("Pas arrivé avant 07:00");
    expect(missedLine("fr", "20 déc., 23:57")).toBe("Pas arrivé avant le 20 déc., 23:57");
    expect(missedLine("en", "7:00 AM")).toBe("Did not happen by 7:00 AM");
    expect(missedLine("lt", "07:00")).toBe("Neįvyko iki 07:00");
  });
  it("es, pt: one o'clock takes the singular article (0.7.3 review)", () => {
    expect(missedLine("es", "1:00")).toBe("No ocurrió antes de la 1:00");
    expect(missedLine("es", "01:30")).toBe("No ocurrió antes de la 01:30");
    expect(missedLine("es", "13:00")).toBe("No ocurrió antes de las 13:00");
    expect(missedLine("es", "1:00\u00a0p.\u00a0m.")).toBe("No ocurrió antes de la 1:00\u00a0p.\u00a0m.");
    expect(missedLine("pt", "1:00")).toBe("Não aconteceu até à 1:00");
    expect(missedLine("pt", "11:00")).toBe("Não aconteceu até às 11:00");
    // In the profile's 12-hour format, as any other "antes de las" (format.ts cues).
    const h12 = { language: "es", time_format: "12" };
    expect(profileTimes(missedLine("es", "01:00"), h12)).toMatch(/^No ocurrió antes de la 1:00\u00a0a\.\s?m\.$/);
    expect(profileTimes(missedLine("pt", "01:00"), { language: "pt", time_format: "12" })).toMatch(/^Não aconteceu até à 1:00/);
  });

  it("the row's time, never the integration's sentence: in the card's language and the profile's format", () => {
    const today = bins("2026-12-20T07:00:00Z");
    expect(missedDeadline(today)).toBe("2026-12-20T07:00:00Z");
    for (const lang of LANGS) {
      const p = phrase(today, lang);
      expect(p.long, lang).not.toMatch(lang === "en" ? /^$/ : /Did not happen/);
      expect(p.long, lang).toBe(missedLine(lang, clockTime("2026-12-20T07:00:00Z", { language: lang, time_format: "24" }, NOW)!));
    }
    expect(phraseOn("watchTile", phrase(today, "en", true), "en")).toMatch(/^Did not happen by \d{1,2}:00\s?[AP]M$/u);
  });

  it("yesterday's: with its day, in each language's form for a date", () => {
    const y = bins("2026-12-19T07:00:00Z");
    const es = phrase(y, "es").long;
    expect(es).toMatch(/^No ocurrió antes del /u);
    expect(es).not.toMatch(/antes de las/u);
    const fr = phrase(y, "fr").long;
    expect(fr).toMatch(/^Pas arrivé avant le /u);
  });

  it("no deadline row: the integration's words as before", () => {
    const plain = { ...bins("2026-12-20T07:00:00Z"), items: [], reason: "Kitchen plug: on" } as WfWatch;
    expect(missedDeadline(plain)).toBeNull();
    expect(phrase(plain, "en").long).toBe("Kitchen plug: on");
  });
});
