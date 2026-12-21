import { describe, expect, it } from "vitest";
import { heroVerdict, verdictText, type HeroUnknown, type VerdictFacts } from "../src/hero-verdict";
import { HERO_WORD_LANGS } from "../src/hero-words";
import { LANGS } from "../src/i18n";

// 0.7.3 (owner, variant A1): the hero says a status and a count, never names.
const none: VerdictFacts = { rows: [], rowless: [], warnings: 0, unknown: null };
const problem = { severity: "problem" as const, critical: false };
const warning = { severity: "warning" as const, critical: false };
const word = (why: HeroUnknown) => ({ waiting: "Waiting for a home slot", not_watched: "Not watched from outside", starting: "checking after restart", checking: "Checking" })[why];

describe("0.7.3: what the hero counts", () => {
  it("broken things and critical incidents, acknowledged or not; never a warning", () => {
    expect(heroVerdict({ ...none, rows: [problem, warning, warning] })).toEqual({ kind: "problems", count: 1 });
    // A warning row with a critical incident on it (acknowledged or not: the dot says whether someone is on it).
    expect(heroVerdict({ ...none, rows: [{ severity: "warning", critical: true }, warning] })).toEqual({ kind: "problems", count: 1 });
    // A critical incident on no row counts; one that isn't critical doesn't.
    expect(heroVerdict({ ...none, rows: [problem], rowless: [{ critical: true }, { critical: false }] })).toEqual({ kind: "problems", count: 2 });
    expect(heroVerdict({ ...none, rows: [problem], warnings: 4 })).toEqual({ kind: "problems", count: 1 });
  });

  it("only warnings: Degraded, no number (a low battery, a certificate soon, a check that can't run)", () => {
    expect(heroVerdict({ ...none, rows: [warning, warning] })).toEqual({ kind: "degraded" });
    expect(heroVerdict({ ...none, rowless: [{ critical: false }] })).toEqual({ kind: "degraded" });
    expect(heroVerdict({ ...none, warnings: 1 })).toEqual({ kind: "degraded" });
  });

  it("problems, then warnings, then what isn't judged yet, then All good", () => {
    expect(heroVerdict({ ...none, rows: [problem], unknown: "starting" }).kind).toBe("problems");
    expect(heroVerdict({ ...none, warnings: 1, unknown: "not_watched" }).kind).toBe("degraded");
    expect(heroVerdict({ ...none, unknown: "checking" })).toEqual({ kind: "unknown", why: "checking" });
    expect(heroVerdict(none)).toEqual({ kind: "good" });
  });

  it("in words: never a bare number, a status word without a name or count", () => {
    expect(verdictText({ kind: "problems", count: 1 }, "en", word)).toBe("1 problem");
    expect(verdictText({ kind: "problems", count: 3 }, "en", word)).toBe("3 problems");
    expect(verdictText({ kind: "degraded" }, "en", word)).toBe("Degraded");
    expect(verdictText({ kind: "good" }, "en", word)).toBe("All good");
    expect(verdictText({ kind: "unknown", why: "starting" }, "en", word)).toBe("Checking after restart");
    expect(verdictText({ kind: "unknown", why: "not_watched" }, "en", word)).toBe("Not watched from outside");
  });

  it("in every language, plural forms by its rules", () => {
    expect([...HERO_WORD_LANGS].sort()).toEqual([...LANGS].sort());
    const say = (lang: string, n: number) => verdictText({ kind: "problems", count: n }, lang, word);
    const table: Record<string, [string, string, string, string, string]> = {
      // 1, 2, 5, 10, 22
      en: ["1 problem", "2 problems", "5 problems", "10 problems", "22 problems"],
      lt: ["1 problema", "2 problemos", "5 problemos", "10 problemų", "22 problemos"],
      pl: ["1 problem", "2 problemy", "5 problemów", "10 problemów", "22 problemy"],
      de: ["1 Problem", "2 Probleme", "5 Probleme", "10 Probleme", "22 Probleme"],
      nl: ["1 probleem", "2 problemen", "5 problemen", "10 problemen", "22 problemen"],
      fr: ["1 problème", "2 problèmes", "5 problèmes", "10 problèmes", "22 problèmes"],
      es: ["1 problema", "2 problemas", "5 problemas", "10 problemas", "22 problemas"],
      pt: ["1 problema", "2 problemas", "5 problemas", "10 problemas", "22 problemas"],
      "pt-BR": ["1 problema", "2 problemas", "5 problemas", "10 problemas", "22 problemas"],
    };
    for (const lang of LANGS) {
      expect([1, 2, 5, 10, 22].map((n) => say(lang, n)), lang).toEqual(table[lang]);
    }
    const degraded: Record<string, string> = {
      en: "Degraded",
      lt: "Veikia su trikdžiais",
      de: "Eingeschränkt",
      nl: "Werkt met storingen",
      fr: "Dégradé",
      pl: "Działa z zakłóceniami",
      es: "Degradado",
      pt: "Degradado",
      "pt-BR": "Degradado",
    };
    const good: Record<string, string> = {
      en: "All good",
      lt: "Viskas gerai",
      de: "Alles in Ordnung",
      nl: "Alles in orde",
      fr: "Tout va bien",
      pl: "Wszystko OK",
      es: "Todo bien",
      pt: "Tudo bem",
      "pt-BR": "Tudo certo",
    };
    for (const lang of LANGS) {
      expect(verdictText({ kind: "degraded" }, lang, word), lang).toBe(degraded[lang]);
      expect(verdictText({ kind: "good" }, lang, word), lang).toBe(good[lang]);
    }
  });
});
