import { describe, expect, it } from "vitest";
import { alarmOffline, heldLine } from "../src/cant-check";
import { CANT_CHECK_LANGS, cantCheckStrings } from "../src/cant-check-i18n";
import { capitalize } from "../src/format";
import { goneStrings } from "../src/gone-i18n";
import { closingWords, watchItem } from "../src/model";
import { BATTERY_LANGS, batteryCounts, batteryFilters, batteryStrings, batteryTone, filterBatteries, type BatteryRow } from "../src/batteries";
import { homeHealth } from "../src/overview";
import { graceLine, graceMinutes, nothingToWaitFor, PENDING_CODES, pendingSentence, pendingShort, pendingTileNote, startingLine } from "../src/pending";
import { RESTART_LANGS } from "../src/restart-i18n";
import { strings } from "../src/i18n";
import type { WfWatch } from "../src/types";

/*
 * 0.7.1 QA on a real Home Assistant: words that never disagree with the state.
 * - Nothing to wait for after a restart (a fresh install, no device online before): "Checking after restart", never
 *   "0 of 0" (and never a time a quarter of an hour away: it ends within a minute).
 * - A threshold sensor online but reporting "nan" or "inf": "no reading since 13:41", never "offline since".
 * - A sensor seen before, out of Home Assistant now: "Not in Home Assistant right now", never "not seen yet".
 */

const LANGS = ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"];
const now = new Date(2026, 11, 19, 13, 40).getTime();
const until = new Date(2026, 11, 19, 13, 55).toISOString();
const locale = { language: "en", time_format: "24" } as const;
const plain = (text: string | null | undefined): string => (text ?? "").replace(/ /g, " ");
const watch = (extra: Partial<WfWatch> = {}): WfWatch => ({ id: "device_health", name: "Device health", state: "unknown", ...extra });

describe("nothing to wait for after a restart: no count, never 0 of 0", () => {
  const empty = watch({ pending: "starting", pending_until: until, back: 0, total: 0, back_unit: "devices" });

  it("the tile, Home health's line and the dialog say no number, in every language", () => {
    expect(nothingToWaitFor(empty)).toBe(true);
    expect(nothingToWaitFor(watch({ pending: "starting", back: 0, total: 3 }))).toBe(false);
    expect(nothingToWaitFor(watch({ pending: "starting" }))).toBe(false);
    expect(nothingToWaitFor({ ...empty, pending: "first_check" })).toBe(false);
    for (const lang of LANGS) {
      const g = goneStrings(lang);
      const tile = capitalize(startingLine(empty, g, lang, locale, now));
      const note = pendingTileNote(empty, "X", g, locale, now, lang) ?? "";
      const dialog = pendingSentence(empty, "X", g, locale, now, lang) ?? "";
      expect(tile, lang).toBe(capitalize(g.checkingSoon));
      // No number at all on the tile and Home health's line (no count, no far-off time).
      expect(tile, lang).not.toMatch(/\d/);
      expect(note, lang).not.toMatch(/\d/);
      expect(dialog, lang).not.toMatch(/\b0\b/);
      // The dialog: judged in a moment, the grace's end only as the latest.
      expect(dialog, lang).toContain("13:55");
      expect(dialog, lang).toBe(RESTART_LANGS[lang]!.pendSoon("X", "13:55"));
      expect(RESTART_LANGS[lang]!.pendSoon("X", null), lang).not.toMatch(/,\s*\.|\s\.$|13:55/);
    }
    expect(capitalize(startingLine(empty, goneStrings("en"), "en", locale, now))).toBe("Checking after restart");
    expect(pendingSentence(empty, "Device health", goneStrings("en"), locale, now, "en")).toBe(
      "Home Assistant just restarted. Device health is judged in a moment, at 13:55 at the latest.",
    );
    expect(pendingTileNote(empty, "Prietaisų būklė", goneStrings("lt"), locale, now, "lt")).toBe("Prietaisų būklė: tikrinama po paleidimo");
  });

  it("the same for a held watch's sensors (0 of 0 sensors)", () => {
    const sensors = watch({ id: "watch_x", pending: "starting", back: 0, total: 0, back_unit: "sensors" });
    expect(plain(startingLine(sensors, goneStrings("en"), "en", locale, now))).toBe("checking after restart");
    expect(pendingSentence(sensors, "Freezer", goneStrings("en"), locale, now, "en")).toBe("Home Assistant just restarted. Freezer is judged in a moment.");
  });
});

describe("a sensor online without a number: no reading, never offline", () => {
  const failing = (rows: NonNullable<WfWatch["alarm_offline"]>): WfWatch => ({ id: "freezer", name: "Freezer", kind: "custom", state: "failing", alarm_offline: rows });
  const nan = { entity_id: "sensor.freezer", name: "Freezer", since: "2026-12-19T11:41:00Z", last: "-2 °C", no_reading: true };
  const off = { entity_id: "sensor.cellar", name: "Cellar", since: "2026-12-19T11:30:00Z", last: "-2 °C" };
  const time = (iso: string) => (iso.includes("11:41") ? "13:41" : "13:30");

  it("'-2 °C when last seen · no reading since 13:41', in 9 languages", () => {
    expect(plain(heldLine(failing([nan]), cantCheckStrings("en"), time))).toBe("-2 °C when last seen · no reading since 13:41");
    expect(plain(heldLine(failing([nan, { ...nan, entity_id: "sensor.b" }]), cantCheckStrings("en"), time))).toBe("-2 °C when last seen · 2 with no reading since 13:41");
    expect(plain(heldLine(failing([nan]), cantCheckStrings("lt"), time))).toBe("Paskutinį kartą: -2 °C · be rodmens nuo 13:41");
    expect(plain(heldLine(failing([nan]), cantCheckStrings("de"), time))).toBe("Zuletzt: -2 °C · kein Messwert seit 13:41");
    expect(Object.keys(CANT_CHECK_LANGS)).toEqual(LANGS);
    for (const lang of LANGS) {
      const cs = cantCheckStrings(lang);
      const line = plain(heldLine(failing([nan]), cs, time));
      const offline = plain(heldLine(failing([{ ...nan, no_reading: false }]), cs, time));
      expect(line, lang).toMatch(/13:41$/);
      expect(line, lang).not.toBe(offline);
      expect(line, lang).not.toContain(cs.heldOffline(1));
      expect(line.toLowerCase(), lang).not.toContain("offline");
      expect(cs.heldNoReading(1), lang).not.toBe(cs.heldOffline(1));
      expect(cs.heldNoReading(3), lang).toContain("3");
    }
  });

  it("offline and no reading together: each with its own since", () => {
    expect(plain(heldLine(failing([off, nan]), cantCheckStrings("en"), time))).toBe("-2 °C when last seen · offline since 13:30 · no reading since 13:41");
    const h = alarmOffline(failing([off, nan]));
    expect(h?.count).toBe(2);
    expect(h?.offline?.count).toBe(1);
    expect(h?.noReading?.count).toBe(1);
    expect(h?.since).toBe("2026-12-19T11:30:00.000Z");
    // Offline only: as before (0.7).
    expect(plain(heldLine(failing([off]), cantCheckStrings("en"), time))).toBe("-2 °C when last seen · offline since 13:30");
    expect(alarmOffline(failing([off]))?.noReading).toBeNull();
    expect(heldLine({ ...failing([nan]), state: "ok" }, cantCheckStrings("en"), time)).toBeNull();
  });
});

describe("a sensor seen before, out of Home Assistant now", () => {
  it("says so, never 'not seen yet', in 9 languages", () => {
    const w = watch({ id: "watch_x", pending: "not_in_ha", reason: "Not in Home Assistant right now (1): Bathroom leak" });
    expect(pendingShort(w, goneStrings("en"), strings("en"))).toBe("Not in Home Assistant right now");
    expect(pendingSentence(w, "Water leak", goneStrings("en"), locale, now, "en")).toBe("Not in Home Assistant right now (1): Bathroom leak");
    for (const lang of LANGS) {
      const g = goneStrings(lang);
      expect(g.pendShort.not_in_ha, lang).toBeTruthy();
      expect(g.pendShort.not_in_ha, lang).not.toBe(g.pendShort.not_seen_yet);
      expect(g.pendShort.not_in_ha, lang).toContain("Home Assistant");
    }
    // Never seen: still "not seen yet".
    expect(pendingShort(watch({ pending: "not_seen_yet" }), goneStrings("en"), strings("en"))).toBe("Sensors not seen yet");
  });
});

describe("OK again, its incident still open (WatchFor closes it in a moment)", () => {
  const incident = (key: string) => ({ id: 7201, title: "x", check_key: key, severity: "warning", acknowledged: false, started_at: "2026-12-19T11:00:00Z" });
  const ok = (id: string, extra: Partial<WfWatch> = {}): WfWatch => ({ id, name: id, kind: "preset", state: "ok", reason: "Online: Zigbee2MQTT Bridge", check_keys: [id], ...extra });
  const words = (w: WfWatch, lang = "en") => closingWords(watchItem("e", w, [incident(w.check_keys![0]!)]), goneStrings(lang));

  it("the coordinator and Home Assistant online: 'Back online — closing the incident' (amber)", () => {
    const back = watchItem("e", ok("zigbee"), [incident("zigbee")]);
    expect(back.severity).toBe("warning");
    expect(words(ok("zigbee"))).toBe("Back online — closing the incident");
    expect(words(ok("alive", { name: "Home Assistant online" }))).toBe("Back online — closing the incident");
  });

  it("any other watch: 'OK again — closing the incident', in 9 languages", () => {
    expect(words(ok("watch_water", { kind: "custom", name: "Water leak" }))).toBe("OK again — closing the incident");
    expect(words(ok("backups"), "lt")).toBe("Vėl gerai — incidentas uždaromas");
    for (const lang of LANGS) {
      const g = goneStrings(lang);
      expect(g.okClosing, lang).toMatch(/ — /);
      expect(g.backClosing, lang).toMatch(/ — /);
      expect(g.okClosing, lang).not.toBe(g.backClosing);
    }
    expect(new Set(LANGS.map((l) => goneStrings(l).okClosing)).size).toBe(LANGS.length);
    expect(new Set(LANGS.map((l) => goneStrings(l).backClosing)).size).toBe(LANGS.length);
  });

  it("nothing else changes: no incident, failing, can't check, waiting, a sensor gone, a monitor", () => {
    const g = goneStrings("en");
    expect(closingWords(watchItem("e", ok("zigbee"), []), g)).toBeNull();
    expect(words(ok("zigbee", { state: "failing" }))).toBeNull();
    expect(words(ok("watch_x", { cant_check: [{ entity_id: "sensor.x", name: "X", since: null }] } as Partial<WfWatch>))).toBeNull();
    expect(words(ok("watch_x", { waiting: true }))).toBeNull();
    expect(words(ok("watch_x", { sensors_gone: [{ entity_id: "sensor.x", name: "X" }] } as Partial<WfWatch>))).toBeNull();
  });
});

describe("a grace (bad, not alerting yet by design): grey 'checking', never OK", () => {
  const t0 = new Date(2026, 11, 19, 13, 40).getTime();
  const until = new Date(t0 + 2 * 60_000).toISOString();
  const grace = (extra: Partial<WfWatch> = {}): WfWatch => ({
    id: "zigbee", name: "Zigbee coordinator", kind: "preset", state: "unknown", reason: "Zigbee2MQTT Bridge offline — waiting 2 min before alerting",
    pending: "grace", pending_until: until, grace_until: until, grace_name: "Zigbee2MQTT Bridge", grace_what: "offline", ...extra,
  });

  it("names the check: 'Checking Zigbee2MQTT Bridge — offline, waiting 2 min' (tile, Home health), in EN and LT", () => {
    expect(PENDING_CODES).toContain("grace");
    expect(plain(capitalize(graceLine(grace(), "en", t0)!))).toBe("Checking Zigbee2MQTT Bridge — offline, waiting 2 min");
    expect(plain(graceLine(grace(), "en", t0))).toBe("checking Zigbee2MQTT Bridge — offline, waiting 2 min");
    expect(plain(pendingTileNote(grace(), "Zigbee coordinator", goneStrings("en"), locale, t0, "en"))).toBe("Checking Zigbee2MQTT Bridge — offline, waiting 2 min");
    expect(plain(graceLine(grace({ grace_what: "nėra ryšio" }), "lt", t0))).toBe("tikrinama: Zigbee2MQTT Bridge – nėra ryšio, laukiama 2 min.");
    // Its dialog: when WatchFor alerts if it still is.
    expect(plain(pendingSentence(grace(), "Zigbee coordinator", goneStrings("en"), locale, t0, "en"))).toBe("Checking Zigbee2MQTT Bridge — offline. If it still is at 13:42, WatchFor alerts.");
    // The short word (the compact card): "Checking".
    expect(pendingShort(grace(), goneStrings("en"), strings("en"))).toBe("Checking");
  });

  it("counts down, never 'waiting 0 min'; without a reading or a name", () => {
    expect(graceMinutes(grace(), t0)).toBe(2);
    expect(graceMinutes(grace(), t0 + 61_000)).toBe(1);
    expect(graceMinutes(grace(), t0 + 5 * 60_000)).toBe(1);
    expect(graceMinutes(grace({ grace_until: null, pending_until: null }), t0)).toBe(1);
    expect(plain(graceLine(grace({ grace_name: "Hall door", grace_what: null, grace_until: new Date(t0 + 10 * 60_000).toISOString() }), "en", t0))).toBe("checking Hall door — waiting 10 min");
    expect(plain(pendingSentence(grace({ grace_until: null, pending_until: null, grace_what: null }), "x", goneStrings("en"), locale, t0, "en"))).toBe("Checking Zigbee2MQTT Bridge. If it still is in 1 min, WatchFor alerts.");
    // An older integration (no name): its reason, the short word on the tile.
    expect(graceLine(grace({ grace_name: null }), "en", t0)).toBeNull();
    expect(pendingSentence(grace({ grace_name: null }), "x", goneStrings("en"), locale, t0, "en")).toBe("Zigbee2MQTT Bridge offline — waiting 2 min before alerting");
    expect(graceLine(grace({ pending: "starting" }), "en", t0)).toBeNull();
  });

  it("every language: the name, the reading and the minutes; a short word", () => {
    for (const lang of LANGS) {
      const line = plain(graceLine(grace(), lang, t0));
      expect(line, lang).toContain("Zigbee2MQTT Bridge");
      expect(line, lang).toContain("offline");
      expect(line, lang).toMatch(/\b2\b/);
      const dialog = plain(pendingSentence(grace(), "x", goneStrings(lang), locale, t0, lang));
      expect(dialog, lang).toContain("13:42");
      expect(dialog, lang).toContain("WatchFor");
      expect(goneStrings(lang).pendShort.grace, lang).toBe(goneStrings(lang).pendShort.starting);
    }
  });

  it("Home health counts it as not judged yet (the hero: never 'All good'); past the grace it fails as usual", () => {
    const items = [watchItem("e", grace(), []), watchItem("e", { id: "backups", name: "Backups", state: "ok" }, [])];
    const h = homeHealth(items, { now: t0 });
    expect(h.pending).toEqual(["Zigbee coordinator"]);
    expect(h.ok).toBe(1);
    expect(items[0]!.severity).toBe("neutral");
    const failing = watchItem("e", { ...grace(), state: "failing", pending: null, grace_until: null, severity: "warning" }, []);
    expect(failing.severity).toBe("warning");
    expect(homeHealth([failing], { now: t0 }).failing).toBe(1);
  });
});

describe("a battery online without a level ('nan'): 'No reading', never 'Offline'", () => {
  const row = (status: string, extra: Partial<BatteryRow> = {}): BatteryRow =>
    ({ entity_id: `sensor.${status}`, name: status, status, level: null, binary: false, entryId: "e", watchKey: "k", ...extra }) as BatteryRow;
  const rows = [row("ok", { level: 80 }), row("offline"), row("no_reading", { level: 37 }), row("low", { level: 12 })];

  it("its own status, chip and filter (shown only when some battery has none)", () => {
    const counts = batteryCounts(rows);
    expect(counts).toEqual({ all: 4, low: 1, offline: 1, no_reading: 1, ignored: 0 });
    expect(batteryFilters(counts, "all")).toEqual(["all", "low", "offline", "no_reading", "ignored"]);
    expect(batteryFilters(batteryCounts([rows[0]!, rows[1]!]), "all")).toEqual(["all", "low", "offline", "ignored"]);
    expect(batteryFilters(batteryCounts([rows[0]!]), "no_reading")).toContain("no_reading");
    const s = batteryStrings("en");
    expect(filterBatteries(rows, "no_reading", "", s).map((r) => r.status)).toEqual(["no_reading"]);
    expect(filterBatteries(rows, "offline", "", s).map((r) => r.status)).toEqual(["offline"]);
    expect(s.status.no_reading).toBe("No reading");
    expect(batteryTone("no_reading")).toBe("neutral");
    // Found by its words too.
    expect(filterBatteries(rows, "all", "no reading", s).map((r) => r.status)).toEqual(["no_reading"]);
  });

  it("in 9 languages, never the offline word", () => {
    expect(BATTERY_LANGS).toHaveLength(9);
    for (const lang of BATTERY_LANGS) {
      const s = batteryStrings(lang);
      expect(s.status.no_reading, lang).toBeTruthy();
      expect(s.status.no_reading, lang).not.toBe(s.status.offline);
      expect(s.filter.no_reading, lang).toBe(s.status.no_reading);
      expect(s.status.no_reading, lang).toBe(s.noLevel);
    }
  });
});
