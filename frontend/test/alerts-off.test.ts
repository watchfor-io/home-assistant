import { nothing } from "lit";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { ALERTS_OFF_LANGS, alertingUrl, alertsOffStrings, renderAlertsOffNote, renderAlertsOffRow, showsAlertsOff } from "../src/alerts-off";
import { collectItems, type WatchItem } from "../src/model";
import type { StatusPayload, WfEntry } from "../src/types";

// 0.7.1: a watch whose checks are all turned off in WatchFor keeps its colour and says so where it shows a problem.

beforeAll(() => {
  // The card draws icons through Home Assistant's <ha-icon> when it is there; not in node.
  vi.stubGlobal("customElements", { get: () => undefined });
});

/** A lit template as its text and attribute values, in order (enough to see what it says and links to). */
function text(v: unknown): string {
  if (v === nothing || v === null || v === undefined || typeof v === "symbol") return "";
  if (Array.isArray(v)) return v.map(text).join("");
  if (typeof v === "object" && "strings" in v && "values" in v) {
    const { strings, values } = v as { strings: readonly string[]; values: readonly unknown[] };
    return strings.reduce((out, s, n) => out + s + (n < values.length ? text(values[n]) : ""), "");
  }
  return String(v);
}

const URL = "https://watchfor.io/dashboard/organization/homes/h1?tab=alerting";
const entry = (extra: Partial<WfEntry> = {}): WfEntry => ({
  entry_id: "e",
  home: { state: "active", monitor_id: "home", alerting_url: URL },
  watches: [
    { id: "leak", name: "Water leak", state: "failing", severity: "critical", alerts_off: true },
    { id: "backups", name: "Backups", state: "ok", severity: "warning", alerts_off: true },
    { id: "freezer", name: "Freezer", state: "failing", severity: "warning" },
  ],
  ...extra,
});
const watches = (e: WfEntry): Record<string, WatchItem> => {
  const payload: StatusPayload = { entries: [e] };
  const list = collectItems(payload, { show: ["watches"], tags: [], monitorTypes: [], statusFilter: "all" });
  return Object.fromEntries(list.filter((i): i is WatchItem => i.kind === "watches").map((i) => [i.id, i]));
};

describe("alerts off in WatchFor", () => {
  it("shows on a failing watch with alerts_off, its colour kept (a wet leak stays red)", () => {
    const w = watches(entry());
    expect(showsAlertsOff(w.leak!)).toBe(true);
    expect(w.leak!.severity).toBe("problem");
  });

  it("never when it is fine, nor without alerts_off, nor before a verdict", () => {
    const w = watches(entry());
    expect(showsAlertsOff(w.backups!)).toBe(false);
    expect(showsAlertsOff(w.freezer!)).toBe(false);
    const unknown = watches(entry({ watches: [{ id: "leak", name: "Water leak", state: "unknown", alerts_off: true }] }));
    expect(showsAlertsOff(unknown.leak!)).toBe(false);
  });

  it("the row: the note, and the link only with a URL", () => {
    const s = alertsOffStrings("en");
    const withLink = text(renderAlertsOffRow(URL, s));
    expect(withLink).toContain("Alerts off in WatchFor");
    expect(withLink).toContain(`href=${URL}`);
    expect(withLink).toContain("Turn on in WatchFor");
    expect(withLink).toContain('target="_blank"');
    const noLink = text(renderAlertsOffRow(null, s));
    expect(noLink).toContain("Alerts off in WatchFor");
    expect(noLink).not.toContain("href");
    expect(noLink).not.toContain("Turn on in WatchFor");
  });

  it("the dialog: the same note, the link only with a URL", () => {
    const s = alertsOffStrings("lt");
    const withLink = text(renderAlertsOffNote(URL, s));
    expect(withLink).toContain("WatchFor įspėjimai išjungti");
    expect(withLink).toContain("Įjungti WatchFor");
    expect(withLink).toContain(`href=${URL}`);
    const noLink = text(renderAlertsOffNote(null, s));
    expect(noLink).toContain("WatchFor įspėjimai išjungti");
    expect(noLink).not.toContain("href");
  });

  it("the URL: this entry's, a web address only", () => {
    expect(alertingUrl([entry()], "e")).toBe(URL);
    expect(alertingUrl([entry()], "other")).toBeNull();
    expect(alertingUrl([entry({ home: { state: "active", alerting_url: null } })], "e")).toBeNull();
    expect(alertingUrl([entry({ home: { state: "active", alerting_url: "javascript:alert(1)" } })], "e")).toBeNull();
    expect(alertingUrl(undefined, "e")).toBeNull();
  });

  it("9 languages, each its own words; a regional code falls back to its language", () => {
    expect(ALERTS_OFF_LANGS.sort()).toEqual(["de", "en", "es", "fr", "lt", "nl", "pl", "pt", "pt-BR"].sort());
    const en = alertsOffStrings("en");
    for (const lang of ALERTS_OFF_LANGS) {
      const s = alertsOffStrings(lang);
      expect(s.note && s.turnOn, lang).toBeTruthy();
      if (lang !== "en") expect(s.note, lang).not.toBe(en.note);
      expect(s.note, lang).toContain("WatchFor");
    }
    expect(alertsOffStrings("pt-br")).toBe(alertsOffStrings("pt-BR"));
    expect(alertsOffStrings("de-AT")).toBe(alertsOffStrings("de"));
    expect(alertsOffStrings("xx")).toBe(en);
    expect(alertsOffStrings(undefined)).toBe(en);
  });
});
