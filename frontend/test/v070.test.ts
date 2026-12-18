import { describe, expect, it } from "vitest";
import { homeBlocked, notWatched } from "../src/access";
import { goneStrings } from "../src/gone-i18n";
import { detailSummaryShort, quietItems, watchDetails } from "../src/groups";
import { LANGS, strings } from "../src/i18n";
import { buildSection, notJudged, summarize, watchItem } from "../src/model";
import { homeHealth } from "../src/overview";
import { PENDING_CODES, pendingSentence, watchStateWord } from "../src/pending";
import type { WfEntry, WfWatch } from "../src/types";

const t = strings("en");
const g = goneStrings("en");
const alive = (over: Partial<WfWatch> = {}): WfWatch => ({ id: "alive", name: "Home Assistant online", state: "unknown", pending: "no_home", reason: null, ...over });
const now = Date.parse("2026-12-18T20:00:00Z");

describe("0.7 batch 2: a connection that can't add the home", () => {
  it("knows it per entry, and says so in every language", () => {
    const e = (over: Partial<WfEntry> = {}): WfEntry => ({ entry_id: "e1", ...over });
    expect(homeBlocked([e(), e({ entry_id: "e2", home_blocked: true })])).toBe(true);
    expect(homeBlocked([e({ home_blocked: false })])).toBe(false);
    expect(g.homeBlocked).toBe("This WatchFor connection can't add this home. Reconnect it in Settings › Repairs.");
    for (const lang of LANGS) {
      const x = goneStrings(lang);
      for (const text of [x.homeBlocked, x.openRepairs, x.pendNoHome, x.pendShort.no_home]) expect(text && text.length > 3).toBe(true);
      // The stay-on-0.6.x advice, never a deadline.
      expect(x.homesUnavailable).toContain("0.6.x");
      expect(x.homesUnavailable).toContain("0.7.0");
      if (lang !== "en") {
        expect(x.homeBlocked).not.toBe(g.homeBlocked);
        expect(x.pendShort.no_home).not.toBe(g.pendShort.no_home);
        expect(x.pendNoHome).not.toBe(g.pendNoHome);
      }
    }
  });
});

describe("0.7 batch 2: Home Assistant online without a home", () => {
  it("is not watched from outside: neither OK nor checking", () => {
    expect(PENDING_CODES).toContain("no_home");
    expect(notWatched(alive())).toBe(true);
    expect(notWatched(alive({ pending: "starting" }))).toBe(false);
    expect(notWatched(null)).toBe(false);
    expect(watchStateWord(alive(), "unknown", t, g)).toBe("Not watched from outside");
    expect(pendingSentence(alive(), "Home Assistant online", g)).toBe(g.pendNoHome);
  });

  it("isn't counted as pending anywhere: Home health, the headline, the folded line", () => {
    const items = [watchItem("e", alive()), watchItem("e", { id: "b", name: "Backups", state: "ok" }), watchItem("e", { id: "n", name: "New one", state: "unknown" })];
    expect(notJudged(items[0]!)).toBe("unwatched");
    expect(notJudged(items[2]!)).toBe("pending");
    const h = homeHealth(items);
    expect(h.total).toBe(2);
    expect(h.pending).toEqual(["New one"]);
    const s = summarize(items, undefined, { tagsOrTypesFiltered: false }, t, "en", "en");
    expect(s.headline).toBe(t.allGood);
    expect(s.detail).toContain("not watched from outside: Home Assistant online");
    expect(s.detail).not.toMatch(/\(Home Assistant online/);
    const sec = buildSection("watches", items, 0, { expanded: false, healthyShown: 0, attentionShown: 0 }, "problems_first");
    expect(sec.folded.unwatched).toEqual(["Home Assistant online"]);
    expect(sec.folded.neutral).toBe(1);
  });
});

describe("0.7 batch 2: System health's own rows", () => {
  const sys: WfWatch = {
    id: "system_health",
    name: "System health",
    state: "failing",
    problems: 2,
    items: [
      { kind: "integration", ok: false, name: "Recorder", state: "Not recording", integration: "recorder", icon: "mdi:database-off", since: "2026-12-18T19:40:00Z" } as never,
      { kind: "restarts", ok: false, name: "Home Assistant", state: "Restarted unexpectedly 2 times today", detail: "Check power or the SD card", icon: "mdi:restart-alert" } as never,
      { kind: "repair", ok: true, quiet: true, name: "Home Assistant Supervisor", state: "Reboot required to apply settings", icon: "mdi:restart" } as never,
    ],
  };

  it("say their state, what to do and their icon; the reboot line isn't counted", () => {
    const d = watchDetails(sys, now)!;
    expect(d.items).toHaveLength(2);
    const [rec, restarts] = d.items;
    expect(rec).toMatchObject({ kind: "integration", name: "Recorder", state: "Not recording", icon: "mdi:database-off" });
    expect(rec!.entryId).toBeUndefined();
    expect(restarts).toMatchObject({ kind: "problem", state: "Restarted unexpectedly 2 times today", note: "Check power or the SD card", icon: "mdi:restart-alert" });
    const quiet = quietItems(sys);
    expect(quiet).toEqual([expect.objectContaining({ kind: "repair", name: "Home Assistant Supervisor", state: "Reboot required to apply settings", icon: "mdi:restart" })]);
  });
});

describe("0.7 batch 2: tiles say it short, never cut", () => {
  it("23 offline · 3 low batteries", () => {
    const d = { counts: { offline: 23, battery: 3 }, items: [], total: 26, partial: true };
    expect(detailSummaryShort(d, t, g.offlineShort)).toBe("23 offline · 3 low batteries");
    expect(detailSummaryShort(d, strings("lt"), goneStrings("lt").offlineShort)).toMatch(/^23 be ryšio · 3 /);
    for (const lang of LANGS) expect(goneStrings(lang).offlineShort(123)).toMatch(/^123 \S/);
  });
});
