import { describe, expect, it } from "vitest";
import { LANGS } from "../src/i18n";
import { incidentWhen } from "../src/incident-when";

// 0.7.3 (owner, B1): an open incident's row in one phrase, never "open · opened 25 min ago · open for 25 min".
const now = Date.parse("2026-12-20T22:39:00Z");
const ago = (min: number) => new Date(now - min * 60_000).toISOString();

describe("0.7.3: Recent incidents, when", () => {
  it("open: how long, in one phrase (as a closed one's \"lasted\")", () => {
    expect(incidentWhen(ago(25), null, now, "en")).toEqual({ open: true, text: "open for 25 min" });
    expect(incidentWhen(ago(26 * 60), null, now, "en")).toEqual({ open: true, text: "open for 1 d" });
    expect(incidentWhen(ago(25), null, now, "lt")).toEqual({ open: true, text: "atidarytas jau 25 min." });
    expect(incidentWhen(ago(25), null, now, "es").text).toBe("abierto desde hace 25 min");
    // Open but its start unknown: "open".
    expect(incidentWhen(null, null, now, "en", true)).toEqual({ open: true, text: "open" });
  });

  it("closed: when it opened and how long it lasted", () => {
    expect(incidentWhen(ago(30 * 60), ago(30 * 60 - 72), now, "en")).toEqual({ open: false, text: "opened 1 d ago · lasted 1 h 12 min" });
  });

  it("one phrase in every language: no \"·\", the duration in it", () => {
    for (const lang of LANGS) {
      const w = incidentWhen(ago(25), null, now, lang);
      expect(w.open, lang).toBe(true);
      expect(w.text, lang).not.toContain("·");
      expect(w.text, lang).toMatch(/25/);
    }
  });
});
