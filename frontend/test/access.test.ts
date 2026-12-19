import { describe, expect, it } from "vitest";
import { accessNote, accessNoteFor, accessOf, changesWatchfor, homesUnavailable, namesList, overLimit } from "../src/access";
import { goneStrings } from "../src/gone-i18n";
import { LANGS, strings } from "../src/i18n";
import type { WfEntry } from "../src/types";

const e = (over: Partial<WfEntry> = {}): WfEntry => ({ entry_id: "e1", ...over });

describe("0.7: what the connection may change", () => {
  it("reads the access, write when absent or unknown", () => {
    expect(accessOf(e())).toBe("write");
    expect(accessOf(e({ access: "write" }))).toBe("write");
    expect(accessOf(e({ access: "home_only" }))).toBe("home_only");
    expect(accessOf(e({ access: "read" }))).toBe("read");
    expect(accessOf(e({ access: "admin" as never }))).toBe("write");
    expect(accessOf(null)).toBe("write");
  });

  it("acknowledge, resolve, pause and check now only with full access, per entry", () => {
    const entries = [e({ entry_id: "full" }), e({ entry_id: "home", access: "home_only" }), e({ entry_id: "ro", access: "read" })];
    expect(changesWatchfor(entries, "full")).toBe(true);
    expect(changesWatchfor(entries, "home")).toBe(false);
    expect(changesWatchfor(entries, "ro")).toBe(false);
    // Unknown entry among several: nothing is known about it, full as before.
    expect(changesWatchfor(entries, "other")).toBe(true);
    // One entry: an item that doesn't say which is that entry's.
    expect(changesWatchfor([e({ access: "home_only" })], null)).toBe(false);
  });

  it("says why, once, in plain words", () => {
    const g = goneStrings("en");
    expect(accessNote("write", g)).toBeNull();
    expect(accessNote("home_only", g)).toBe("The WatchFor connection can change only this home.");
    expect(accessNote("read", g)).toBe("The WatchFor connection is read-only.");
    expect(accessNoteFor([e({ access: "home_only" })], "e1", g)).toBe(g.accessHomeOnly);
    expect(accessNoteFor([e()], "e1", g)).toBeNull();
  });
});

describe("0.7: watches over the home's check limit", () => {
  it("lists them per entry, never silently", () => {
    const entries = [
      e({ home: { state: "active", over_limit: ["Garage door", "Freezer", "", 3 as never, "Pool pump"], check_limit: 64 } }),
      e({ entry_id: "e2", home: { state: "active", over_limit: [] } }),
      e({ entry_id: "e3", home: null }),
      e({ entry_id: "e4", home: { state: "active", over_limit: ["Attic"], check_limit: 0 } }),
    ];
    expect(overLimit(entries)).toEqual([
      { entryId: "e1", names: ["Garage door", "Freezer", "Pool pump"], limit: 64 },
      { entryId: "e4", names: ["Attic"], limit: 64 },
    ]);
    expect(overLimit([])).toEqual([]);
  });

  it("names a few, counts the rest", () => {
    const more = strings("en").andMore;
    expect(namesList(["A", "B"], more)).toBe("A, B");
    expect(namesList(["A", "B", "C", "D", "E"], more)).toBe("A, B, C +2 more");
  });

  it("one honest line in every language, singular and plural", () => {
    const g = goneStrings("en");
    expect(g.overLimit(3, 64)).toBe("3 watches over the 64-check limit aren't sent to WatchFor");
    expect(g.overLimit(1, 64)).toBe("1 watch over the 64-check limit isn't sent to WatchFor");
    expect(g.overLimitFix).toBe("Remove or combine watches to send them.");
    expect(goneStrings("lt").overLimit(3, 64)).toBe("3 patikros virš 64 patikrų ribos nesiunčiamos į WatchFor");
    expect(goneStrings("lt").overLimit(1, 64)).toBe("1 patikra virš 64 patikrų ribos nesiunčiama į WatchFor");
    expect(goneStrings("pl").overLimit(5, 64)).toBe("5 obserwacji ponad limit 64 sprawdzeń nie jest wysyłanych do WatchFor");
    expect(goneStrings("de").overLimit(1, 64)).toBe("1 Wächter über dem Limit von 64 Prüfungen wird nicht an WatchFor gesendet");
    for (const lang of LANGS) {
      const x = goneStrings(lang);
      expect(x.overLimit(2, 64)).toMatch(/2.*64/);
      for (const text of [x.overLimitFix, x.accessHomeOnly, x.homesUnavailable]) expect(text.length).toBeGreaterThan(10);
      // Translated, not the English fallback (Lithuanian and the rest have their own).
      if (lang !== "en") expect(x.overLimit(2, 64)).not.toBe(g.overLimit(2, 64));
      if (lang !== "en") expect(x.homesUnavailable).not.toBe(g.homesUnavailable);
    }
  });

  it("knows when Homes isn't available for the organization", () => {
    expect(homesUnavailable([e(), e({ entry_id: "e2", homes_unavailable: true })])).toBe(true);
    expect(homesUnavailable([e({ homes_unavailable: false })])).toBe(false);
    expect(goneStrings("en").homesUnavailable).toBe(
      "WatchFor Homes isn't available for your organization yet, so WatchFor won't alert you about these watches. Stay on 0.6.x until it is — 0.7.0 stops the old per-watch monitors and they would alert.",
    );
  });
});
