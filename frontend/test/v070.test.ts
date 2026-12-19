import { describe, expect, it } from "vitest";
import { homeBlocked, homeRemoved, homesUnavailableNew, notWatched } from "../src/access";
import { goneStrings } from "../src/gone-i18n";
import { detailSummary, detailSummaryShort, quietItems, watchDetails } from "../src/groups";
import { LANGS, strings } from "../src/i18n";
import { buildSection, notJudged, summarize, watchItem } from "../src/model";
import { homeHealth } from "../src/overview";
import { PENDING_CODES, pendingSentence, watchStateWord } from "../src/pending";
import type { WfEntry, WfWatch } from "../src/types";

const t = strings("en");
const g = goneStrings("en");
const alive = (over: Partial<WfWatch> = {}): WfWatch => ({ id: "alive", name: "Home Assistant online", state: "unknown", pending: "no_home", reason: null, ...over });
const now = Date.parse("2026-12-18T20:00:00Z");

describe("QA final: Home Assistant online while the home waits for a slot", () => {
  it("is not watched from outside, in every language", () => {
    const waiting = alive({ pending: "waiting_for_slot" });
    expect(notWatched(waiting)).toBe(true);
    expect(PENDING_CODES).toContain("waiting_for_slot");
    expect(watchStateWord(waiting, "unknown", t, g)).toBe("Not watched from outside · waiting for a slot");
    for (const lang of LANGS) {
      const x = goneStrings(lang);
      expect(x.pendShort.waiting_for_slot).toContain(x.pendShort.no_home);
    }
  });
});

describe("QA 0.7: Homes not available, a new install vs an upgraded one", () => {
  it("never tells a new install to stay on 0.6.x", () => {
    const e = (over: Partial<WfEntry> = {}): WfEntry => ({ entry_id: "e1", homes_unavailable: true, ...over });
    expect(homesUnavailableNew([e({ upgraded: false })])).toBe(true);
    expect(homesUnavailableNew([e({ upgraded: true })])).toBe(false);
    // An older backend (no field): the upgrade's words, as before.
    expect(homesUnavailableNew([e()])).toBe(false);
    expect(homesUnavailableNew([e({ upgraded: false }), e({ entry_id: "e2", upgraded: true })])).toBe(false);
    expect(homesUnavailableNew([e({ homes_unavailable: false, upgraded: false })])).toBe(false);
    expect(g.homesUnavailableNew).toBe(
      "WatchFor Homes isn't available for your organization yet — your watches still work in Home Assistant, but WatchFor can't alert you about them.",
    );
    for (const lang of LANGS) {
      const x = goneStrings(lang);
      expect(x.homesUnavailableNew).not.toContain("0.6");
      expect(x.homesUnavailableNew).toContain("Home Assistant");
      if (lang !== "en") expect(x.homesUnavailableNew).not.toBe(g.homesUnavailableNew);
    }
  });
});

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

describe("0.7 review: a home removed in WatchFor", () => {
  it("knows it per entry, and says so in every language", () => {
    const e = (over: Partial<WfEntry> = {}): WfEntry => ({ entry_id: "e1", ...over });
    expect(homeRemoved([e(), e({ entry_id: "e2", home_removed: true })])).toBe(true);
    expect(homeRemoved([e({ home_removed: false }), e({ home_blocked: true })])).toBe(false);
    expect(g.homeRemoved).toBe(
      "This home was removed from WatchFor, so nothing watches it from outside. Add it again in Settings › Repairs.",
    );
    for (const lang of LANGS) {
      const x = goneStrings(lang);
      expect(x.homeRemoved.length).toBeGreaterThan(20);
      if (lang !== "en") expect(x.homeRemoved).not.toBe(g.homeRemoved);
    }
  });

  it("the Home Assistant tile says why (QA batch 2)", () => {
    expect(t.kpiHaRemoved).toBe("this home was removed in WatchFor");
    for (const lang of LANGS) {
      const x = strings(lang);
      expect(x.kpiHaRemoved).toContain("WatchFor");
      if (lang !== "en" && lang !== "pt-BR") expect(x.kpiHaRemoved).not.toBe(t.kpiHaRemoved);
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
      { kind: "restarts", ok: false, name: "Home Assistant", state: "Restarted unexpectedly 2 times in the last 24 hours", detail: "Check the power supply or storage", icon: "mdi:restart-alert" } as never,
      { kind: "repair", ok: true, quiet: true, name: "Home Assistant Supervisor", state: "Reboot required to apply settings", icon: "mdi:restart" } as never,
    ],
  };

  it("say their state, what to do and their icon; the reboot line isn't counted", () => {
    const d = watchDetails(sys, now)!;
    expect(d.items).toHaveLength(2);
    const [rec, restarts] = d.items;
    // Batch 3: the recorder (sent as an integration by batch 2's backend) is its own kind, and so are restarts.
    expect(rec).toMatchObject({ kind: "recorder", name: "Recorder", state: "Not recording", icon: "mdi:database-off" });
    expect(rec!.entryId).toBeUndefined();
    expect(restarts).toMatchObject({ kind: "restarts", state: "Restarted unexpectedly 2 times in the last 24 hours", note: "Check the power supply or storage", icon: "mdi:restart-alert" });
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

describe("0.7 batch 3: System health's own rows have their own words", () => {
  const sys = (items: unknown[], problems = items.length): WfWatch => ({ id: "system_health", name: "System health", state: "failing", problems, items: items as never });
  const recorder = { kind: "recorder", ok: false, name: "Recorder", state: "Not recording", integration: "recorder", icon: "mdi:database-off" };
  const restarts = (n: number) => ({ kind: "restarts", ok: false, name: "Home Assistant", state: `Restarted unexpectedly ${n} times in the last 24 hours`, value: n, detail: "Check the power supply or storage" });
  const hue = { kind: "integration", ok: false, name: "Philips Hue", state: "failed to set up", entry_id: "hue1", entry_state: "setup_error" };

  it("the headline and Needs attention: never '1 integration failing' or '1 problem'", () => {
    // Both read detailSummary (the headline's "what", the row's line).
    expect(detailSummary(watchDetails(sys([recorder]), now)!, t)).toBe("Recorder stopped saving history");
    expect(detailSummary(watchDetails(sys([restarts(2)]), now)!, t)).toBe("2 unexpected restarts in the last 24 hours");
    expect(detailSummary(watchDetails(sys([restarts(3)]), now)!, t)).toBe("3 unexpected restarts in the last 24 hours");
    const both = detailSummary(watchDetails(sys([recorder, restarts(2), hue]), now)!, t);
    expect(both).toBe("1 integration failing · Recorder stopped saving history · 2 unexpected restarts in the last 24 hours");
    expect(detailSummary(watchDetails(sys([recorder, restarts(2)]), now)!, t)).not.toMatch(/integration|problem/);
  });

  it("the tile's short line says the same", () => {
    const d = watchDetails(sys([recorder, restarts(2)]), now)!;
    expect(detailSummaryShort(d, t, g.offlineShort)).toBe("Recorder stopped saving history · 2 unexpected restarts in the last 24 hours");
  });

  it("a restarts row without a count still reads right; batch 2's recorder row too", () => {
    const old = { ...recorder, kind: "integration" };
    expect(detailSummary(watchDetails(sys([old, { ...restarts(2), value: undefined }]), now)!, t)).toBe("Recorder stopped saving history · 1 unexpected restart in the last 24 hours");
    // An integration row with an entry is still an integration.
    expect(detailSummary(watchDetails(sys([{ ...hue, integration: "recorder" }]), now)!, t)).toBe("1 integration failing");
  });

  it("in every language, plural-aware, and never the generic words", () => {
    for (const lang of LANGS) {
      const s = strings(lang);
      const rec = s.detailCount("recorder", 1);
      const r2 = s.detailCount("restarts", 2);
      const r5 = s.detailCount("restarts", 5);
      expect(rec.length > 10).toBe(true);
      expect(r2).toContain("2");
      expect(r5).toContain("5");
      expect(rec).not.toBe(s.detailCount("integration", 1));
      expect(r2).not.toBe(s.detailCount("problem", 2));
      if (lang !== "en") {
        expect(rec).not.toBe(t.detailCount("recorder", 1));
        expect(r2).not.toBe(t.detailCount("restarts", 2));
      }
    }
    expect(strings("lt").detailCount("restarts", 2)).toBe("2 netikėti persikrovimai per paskutines 24 valandas");
    expect(strings("lt").detailCount("restarts", 10)).toBe("10 netikėtų persikrovimų per paskutines 24 valandas");
    expect(strings("pl").detailCount("restarts", 2)).toBe("2 nieoczekiwane restarty w ciągu ostatnich 24 godzin");
    expect(strings("pl").detailCount("restarts", 5)).toBe("5 nieoczekiwanych restartów w ciągu ostatnich 24 godzin");
    expect(strings("de").detailCount("restarts", 1)).toBe("1 unerwarteter Neustart in den letzten 24 Stunden");
  });
});
