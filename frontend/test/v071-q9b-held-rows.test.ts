import { describe, expect, it } from "vitest";
import { capitalize } from "../src/format";
import { goneStrings } from "../src/gone-i18n";
import { startingIncidentLines, startingLine, startingRowLine } from "../src/pending";
import { RESTART_LANGS } from "../src/restart-i18n";
import type { WfWatch } from "../src/types";

/*
 * 0.7.1 QA batch 9, item 2 (real Home Assistant, DE and LT): Device health held after a restart, its "Low batteries"
 * incident open. Needs attention and the incident row said the integration's English sentence ("Checking: Home
 * Assistant just restarted. Devices back: 0 of 5. …") beside the tile's "Checking after restart · 0 of 5 devices back".
 * Now every row says the tile's words, built from the codes and numbers in the user's language, and the incident keeps
 * its own text with the hold as a line of its own.
 */

const now = new Date(2026, 11, 19, 15, 58).getTime();
const until = new Date(2026, 11, 19, 16, 12).toISOString();
const locale = { language: "en", time_format: "24" } as const;
const plain = (text: string | null | undefined): string => (text ?? "").replace(/ /g, " ");
// As the integration sends it (describe.py checking_devices_back): English whatever the user's language.
const SERVER = "Checking: Home Assistant just restarted. Devices back: 0 of 5. Device health is judged once all are back, at 16:12 at the latest";
const held = (extra: Partial<WfWatch> = {}): WfWatch => ({
  id: "device_health",
  name: "Device health",
  state: "unknown",
  reason: SERVER,
  pending: "starting",
  pending_until: until,
  back: 0,
  total: 5,
  back_unit: "devices",
  ...extra,
});
const tile = (w: WfWatch, lang: string): string => capitalize(startingLine(w, goneStrings(lang), lang, locale, now));

describe("held after a restart: every row says the tile's words", () => {
  it("in English, Lithuanian and German, word for word", () => {
    const want: Record<string, string> = {
      en: "Checking after restart · 0 of 5 devices back",
      lt: "Tikrinama po paleidimo · grįžo 0 iš 5 prietaisų",
      de: "Prüfung nach Neustart · 0 von 5 Geräten zurück",
    };
    for (const [lang, words] of Object.entries(want)) {
      const row = capitalize(startingRowLine(held(), goneStrings(lang), lang, locale, now) ?? "");
      expect(plain(row), lang).toBe(words);
      expect(row, lang).toBe(tile(held(), lang));
    }
  });

  it("in every language: the tile's words, never the integration's sentence", () => {
    for (const lang of Object.keys(RESTART_LANGS)) {
      const row = startingRowLine(held(), goneStrings(lang), lang, locale, now) ?? "";
      expect(capitalize(row), lang).toBe(tile(held(), lang));
      expect(row, lang).not.toContain("Home Assistant just restarted");
      expect(row, lang).not.toContain("Devices back");
      expect(plain(row), lang).toMatch(/\b0\b.*\b5\b/);
    }
  });

  it("sensors, no count (a time) and nothing to wait for read as the tile does", () => {
    for (const lang of ["en", "lt", "de"]) {
      for (const w of [held({ back: 2, total: 3, back_unit: "sensors" }), held({ back: undefined, total: undefined }), held({ back: 0, total: 0 })]) {
        expect(capitalize(startingRowLine(w, goneStrings(lang), lang, locale, now) ?? ""), lang).toBe(tile(w, lang));
      }
    }
    // A time in the user's format (12 h).
    const twelve = startingRowLine(held({ back: undefined, total: undefined }), goneStrings("en"), "en", { language: "en", time_format: "12" }, now);
    expect(plain(twelve)).toMatch(/4:12/);
  });

  it("only while the start holds it", () => {
    const g = goneStrings("en");
    expect(startingRowLine(held({ pending: "first_check" }), g, "en", locale, now)).toBeNull();
    expect(startingRowLine(held({ pending: "grace" }), g, "en", locale, now)).toBeNull();
    expect(startingRowLine(held({ pending: undefined, state: "failing" }), g, "en", locale, now)).toBeNull();
    // Waiting for a sensor says that instead (as the tile).
    expect(startingRowLine(held({ waiting: true }), g, "en", locale, now)).toBeNull();
  });
});

describe("its open incident keeps its own text; the hold is a line of its own", () => {
  const reason = "Low batteries (1): Mi 10 12 %";

  it("the incident's text stays, the hold reads as the tile in EN, LT and DE", () => {
    for (const lang of ["en", "lt", "de"]) {
      const lines = startingIncidentLines(held(), reason, goneStrings(lang), lang, locale, now);
      expect(lines, lang).not.toBeNull();
      expect(lines?.why, lang).toBe(reason);
      expect(lines?.hold, lang).toBe(tile(held(), lang));
      expect(lines?.hold, lang).not.toContain(SERVER);
    }
  });

  it("without a reason of its own: no line for it (its title names it), never the integration's sentence", () => {
    const lines = startingIncidentLines(held(), null, goneStrings("de"), "de", locale, now);
    expect(lines?.why).toBe("");
    expect(plain(lines?.hold)).toBe("Prüfung nach Neustart · 0 von 5 Geräten zurück");
  });

  it("not held: nothing changes (the row says what it said)", () => {
    const g = goneStrings("en");
    expect(startingIncidentLines(held({ pending: undefined, state: "failing" }), reason, g, "en", locale, now)).toBeNull();
    expect(startingIncidentLines(null, reason, g, "en", locale, now)).toBeNull();
  });
});
