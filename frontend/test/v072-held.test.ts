import { afterEach, describe, expect, it, vi } from "vitest";
import { absoluteTime, clockTime, hour12Of, noteTimeZones, profileTimes, serverWallClock, shownZone, TIME_CUES, timeGlue, writtenWallClock } from "../src/format";
import { goneStrings } from "../src/gone-i18n";
import { watchStateWord } from "../src/pending";
import { parseLocalTime, sinceLabel } from "../src/groups";
import { hassSignature } from "../src/ha";
import { LANGS, strings } from "../src/i18n";
import type { HomeAssistant, WfZigbeeHeld } from "../src/types";
import { ZIGBEE_HELD_LANGS, zigbeeHeldLine, zigbeeHeldState } from "../src/zigbee-held";

/*
 * 0.7.2 QA: (1) while a Zigbee bridge is away, what it hides keeps its last verdict, and one muted line says so in the
 * card's language ("Zigbee2MQTT Bridge offline: 5 devices not checked"); (2) an incident's
 * "(since 22:16)" (the integration's 24-hour time, kept by WatchFor) reads in the user's time format, display only.
 */
const BRIDGE = "Zigbee2MQTT Bridge";
const held = (count: number, unit: WfZigbeeHeld["unit"] = "devices", name = BRIDGE) => ({ zigbee_held: [{ name, count, unit }] });

describe("0.7.2: the muted 'not checked' line (0.7.2 QA: no 'last known state shown')", () => {
  it("EN: devices and sensors, one and many", () => {
    expect(zigbeeHeldLine(held(5), "en")).toBe("Zigbee2MQTT Bridge offline: 5 devices not checked");
    expect(zigbeeHeldLine(held(1, "sensors"), "en")).toBe("Zigbee2MQTT Bridge offline: 1 sensor not checked");
    // The count and its noun never part where the line wraps.
    expect(zigbeeHeldLine(held(5), "en")).toContain("5 devices");
  });

  it("LT: its three forms agree with the count", () => {
    expect(zigbeeHeldLine(held(1), "lt")).toBe("Zigbee2MQTT Bridge – nėra ryšio: 1 prietaisas netikrinamas");
    expect(zigbeeHeldLine(held(5), "lt")).toBe("Zigbee2MQTT Bridge – nėra ryšio: 5 prietaisai netikrinami");
    expect(zigbeeHeldLine(held(12, "sensors"), "lt")).toBe("Zigbee2MQTT Bridge – nėra ryšio: 12 jutiklių netikrinama");
  });

  it("DE and PL", () => {
    expect(zigbeeHeldLine(held(2, "sensors"), "de")).toBe("Zigbee2MQTT Bridge offline: 2 Sensoren nicht geprüft");
    expect(zigbeeHeldLine(held(5), "pl")).toBe("Zigbee2MQTT Bridge offline: 5 urządzeń niesprawdzonych");
    expect(zigbeeHeldLine(held(3), "pl")).toBe("Zigbee2MQTT Bridge offline: 3 urządzenia niesprawdzone");
  });

  it("has its words in every language the card speaks, each naming the bridge and the count", () => {
    for (const lang of LANGS) {
      expect(Object.keys(ZIGBEE_HELD_LANGS), lang).toContain(lang);
      for (const unit of ["devices", "sensors"] as const) {
        const line = zigbeeHeldLine(held(7, unit), lang);
        expect(line, `${lang} ${unit}`).toContain(BRIDGE);
        expect(line, `${lang} ${unit}`).toContain("7");
        expect(line, `${lang} ${unit}`).not.toContain("{n}");
        // Never the English words in another language; 0.7.2 QA: never the promise of a value it doesn't show.
        if (lang !== "en") expect(line, `${lang} ${unit}`).not.toContain("not checked");
        expect(line, `${lang} ${unit}`).not.toMatch(/last known|paskutinė|letzter|laatst|dernier|ostatni|último/u);
      }
    }
    // A language the card doesn't know: English.
    expect(zigbeeHeldLine(held(2), "xx")).toBe(zigbeeHeldLine(held(2), "en"));
    expect(zigbeeHeldLine(held(2), "pt-BR")).toContain("não verificados");
  });

  it("one per bridge, joined; nothing held: no line", () => {
    const two = { zigbee_held: [{ name: BRIDGE, count: 2, unit: "devices" as const }, { name: "Garage bridge", count: 1, unit: "devices" as const }] };
    expect(zigbeeHeldLine(two, "en")).toBe(
      "Zigbee2MQTT Bridge offline: 2 devices not checked · Garage bridge offline: 1 device not checked",
    );
    expect(zigbeeHeldLine({ zigbee_held: [] }, "en")).toBeNull();
    expect(zigbeeHeldLine({}, "en")).toBeNull();
    expect(zigbeeHeldLine(null, "en")).toBeNull();
    expect(zigbeeHeldLine({ zigbee_held: [{ name: BRIDGE, count: 0, unit: "devices" }] }, "en")).toBeNull();
  });

  it("a name with a number keeps its spaces (glueText)", () => {
    expect(zigbeeHeldLine(held(2, "devices", "Bridge 2 h"), "en")).toContain("Bridge 2 h offline");
  });
});

describe("0.7.2: an incident's '(since 22:16)' in the user's time format", () => {
  const en12 = { language: "en", time_format: "12" };
  const lt24 = { language: "lt", time_format: "24" };

  it("EN, a 12-hour profile: 10:16 PM", () => {
    expect(profileTimes("Kitchen plug offline (since 22:16)", en12)).toMatch(/^Kitchen plug offline \(since 10:16\sPM\)$/u);
    expect(profileTimes("Zigbee2MQTT Bridge offline (since 09:05), devices unreachable: 2", en12)).toMatch(/\(since 09:05\sAM\), devices unreachable: 2$/u);
    // Another day: its date too, in the user's words.
    expect(profileTimes("Fridge: can't report (since 2026-12-18 22:16)", en12)).toMatch(/\(since Dec 18, 10:16\sPM\)$/u);
  });

  it("LT, a 24-hour profile: as it was", () => {
    expect(profileTimes("Šaldytuvas: negali pranešti (nuo 22:16)", lt24)).toBe("Šaldytuvas: negali pranešti (nuo 22:16)");
    expect(profileTimes("Zigbee2MQTT Bridge – nėra ryšio (nuo 07:05)", lt24)).toBe("Zigbee2MQTT Bridge – nėra ryšio (nuo 07:05)");
  });

  it("an English reason read with a 24-hour profile, and the other languages' 'since'", () => {
    expect(profileTimes("Kitchen plug offline (since 22:16)", { language: "en", time_format: "24" })).toBe("Kitchen plug offline (since 22:16)");
    expect(profileTimes("Kühlschrank offline (seit 22:16)", en12)).toMatch(/\(seit 10:16\sPM\)$/u);
    expect(profileTimes("Frigo hors ligne (depuis 22:16)", en12)).toMatch(/\(depuis 10:16\sPM\)$/u);
  });

  it("leaves everything else alone", () => {
    expect(profileTimes("offline since 10:16 PM", en12)).toBe("offline since 10:16 PM");
    expect(profileTimes("since 25:99", en12)).toBe("since 25:99");
    expect(profileTimes("HTTP 503 from 3 locations", en12)).toBe("HTTP 503 from 3 locations");
    // Part of a longer number: seconds, a version, a decimal, a range.
    expect(profileTimes("at 22:16:05", en12)).toBe("at 22:16:05");
    expect(profileTimes("v1.22:16", en12)).toBe("v1.22:16");
    expect(profileTimes("ratio 22:16.5", en12)).toBe("ratio 22:16.5");
    expect(profileTimes("10-22:16", en12)).toBe("10-22:16");
    expect(profileTimes(null, en12)).toBeNull();
    expect(profileTimes(undefined, en12)).toBeNull();
    expect(profileTimes("", en12)).toBe("");
  });

  it("0.7.2 review: every time in the text, not only after 'since' (never a 24/12 mix)", () => {
    expect(profileTimes("Kitchen plug: offline · judged from 22:31", en12)).toMatch(/judged from 10:31\sPM$/u);
    expect(profileTimes("Fridge: -2 °C when last seen · offline since 21:05. Devices back: 3 of 5, back, at 22:31.", en12)).toMatch(
      /offline since 09:05\sPM\. Devices back: 3 of 5, back, at 10:31\sPM\.$/u,
    );
    // Round 3: "at" alone isn't the integration's ("Checked at 22:31" is someone else's words).
    expect(profileTimes("Checked at 22:31.", en12)).toBe("Checked at 22:31.");
    expect(profileTimes("Prietaisų būklė bus įvertinta, kai grįš visi, vėliausiai 22:31", { language: "lt", time_format: "12" })).not.toContain("22:31");
  });

  it("0.7.2 review: names in the text stay as written", () => {
    expect(profileTimes("Room 22:16 sensor: offline (since 22:16)", en12, ["Room 22:16 sensor"])).toMatch(
      /^Room 22:16 sensor: offline \(since 10:16\sPM\)$/u,
    );
    expect(profileTimes("Godot 22:16", en12, ["Godot 22:16", ""])).toBe("Godot 22:16");
    // Round 2: not after the integration's words for a time, so not one of its times, its name or not.
    expect(profileTimes("Godot 22:16", en12)).toBe("Godot 22:16");
  });

  it("0.7.2 review: the language's format, the browser's ('system'), and midnight", () => {
    // No choice, or "language": the language decides (English: 12 hours; Lithuanian: 24).
    expect(profileTimes("since 22:16", { language: "en" })).toMatch(/^since 10:16\sPM$/u);
    expect(profileTimes("since 22:16", { language: "en", time_format: "language" })).toMatch(/^since 10:16\sPM$/u);
    expect(profileTimes("nuo 22:16", { language: "lt", time_format: "language" })).toBe("nuo 22:16");
    expect(profileTimes("since 22:16", undefined)).toMatch(/^since (10:16\sPM|22:16)$/u);
    // "system": the browser's own format, whatever the language says.
    const browser12 = new Intl.DateTimeFormat(undefined, { hour: "numeric" }).resolvedOptions().hour12 ?? false;
    const system = profileTimes("since 22:16", { language: "lt", time_format: "system" });
    expect(system).toBe(browser12 ? profileTimes("since 22:16", { language: "lt", time_format: "12" }) : "since 22:16");
    expect(hour12Of({ time_format: "system" })).toBe(browser12);
    expect([hour12Of({ time_format: "12" }), hour12Of({ time_format: "24" }), hour12Of({ time_format: "language" }), hour12Of(undefined)]).toEqual([
      true,
      false,
      undefined,
      undefined,
    ]);
    // Midnight and noon.
    expect(profileTimes("since 00:05", en12)).toMatch(/^since 12:05\sAM$/u);
    expect(profileTimes("since 12:00", en12)).toMatch(/^since 12:00\sPM$/u);
    expect(profileTimes("since 00:05", { language: "en", time_format: "24" })).toBe("since 00:05");
  });
});

describe("0.7.2 QA: one clock in the card: the profile's time zone, as Home Assistant does", () => {
  const en24 = { language: "en", time_format: "24" };
  // 23:58 on Dec 19 in London (UTC in winter); 13:58 on Dec 20 on Kiritimati (UTC+14, never a test machine's zone).
  const at = Date.UTC(2026, 11, 19, 23, 58);
  const later = Date.UTC(2026, 11, 22, 9, 0);
  afterEach(() => noteTimeZones(undefined));

  it("'server': Home Assistant's zone, for the card's own times and the integration's alike", () => {
    noteTimeZones({ locale: { time_zone: "server" }, config: { time_zone: "Europe/London" } });
    expect(shownZone()).toBe("Europe/London");
    expect(clockTime(at, en24, later)).toBe("Dec 19, 23:58");
    expect(profileTimes("Front door offline (since 2026-12-19 23:58)", en24)).toBe(`Front door offline (since ${clockTime(at, en24, later)})`);
    expect(clockTime(at, en24, Date.UTC(2026, 11, 20, 0, 30))).toBe("Dec 19, 23:58");
    expect(sinceLabel(at, Date.UTC(2026, 11, 20, 0, 30), strings("en"), "en", false)).toBe("since yesterday 23:58");
    expect(absoluteTime(at, en24)).toBe(new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short", hour12: false, timeZone: "Europe/London" }).format(at));
    // The integration's "since 23:58" (Home Assistant's time) is read as that.
    expect(parseLocalTime("2026-12-19 23:58", later)).toBe(at);
  });

  it("'local': the browser's zone for both; the integration's time moved there", () => {
    noteTimeZones({ locale: { time_zone: "local" }, config: { time_zone: "Pacific/Kiritimati" } });
    expect(shownZone()).toBeUndefined();
    const browser = new Intl.DateTimeFormat("en", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false }).format(at);
    expect(clockTime(at, en24, later)).toBe(browser);
    expect(profileTimes("Front door offline (since 2026-12-20 13:58)", en24)).toBe(`Front door offline (since ${browser})`);
    expect(parseLocalTime("since 2026-12-20 13:58", later)).toBe(at);
    // No day in the text: today there, shown as the card shows that moment (dated when it is another day here).
    const today = parseLocalTime("since 13:58", Date.now());
    expect(today).not.toBeNull();
    expect(profileTimes("since 13:58", en24)).toBe(`since ${clockTime(today, en24)}`);
  });

  it("'local' in Home Assistant's own zone, or no zone known: as written", () => {
    const here = new Intl.DateTimeFormat().resolvedOptions().timeZone;
    noteTimeZones({ locale: { time_zone: "local" }, config: { time_zone: here } });
    expect(profileTimes("since 2026-12-19 23:58", en24)).toBe("since Dec 19, 23:58");
    expect(profileTimes("since 23:58", en24)).toBe("since 23:58");
    noteTimeZones({ locale: { time_zone: "server" } });
    expect(shownZone()).toBeUndefined();
    expect(profileTimes("since 23:58", en24)).toBe("since 23:58");
  });

  it("a change of zone re-renders the cards", () => {
    const base = { connection: {}, states: {}, locale: { language: "en", time_zone: "local" }, config: { time_zone: "Europe/London" } };
    const sig = (h: object) => hassSignature(h as unknown as HomeAssistant);
    expect(sig(base)).not.toBe(sig({ ...base, locale: { language: "en", time_zone: "server" } }));
    expect(sig(base)).not.toBe(sig({ ...base, config: { time_zone: "Europe/Vilnius" } }));
  });
});

describe("0.7.2 review round 2: only the integration's own times change", () => {
  const en12 = { language: "en", time_format: "12" };
  it("never a value or a name that looks like a time", () => {
    for (const text of ["16:10 display", "Score 10:10", "Timer 07:00", "Aspect 4:3 or 16:10"]) expect(profileTimes(text, en12)).toBe(text);
  });
  it("after its words for a time, in any of its languages, or with its date", () => {
    expect(profileTimes("Front door offline (since 22:16)", en12)).toMatch(/\(since 10:16\sPM\)$/u);
    expect(profileTimes("Water leak (22:16)", en12)).toMatch(/\(10:16\sPM\)$/u);
    expect(profileTimes("Durų jutiklis – nėra ryšio (nuo 22:16)", en12)).toMatch(/nuo 10:16\sPM\)$/u);
    expect(profileTimes("Letzte erfolgreiche Sicherung seit 2026-12-18 22:16", en12)).toMatch(/seit Dec 18, 10:16\sPM$/u);
    expect(profileTimes("Front door 2026-12-18 22:16", en12)).toMatch(/Dec 18, 10:16\sPM$/u);
  });
  it("a range changes on both sides or on neither", () => {
    expect(profileTimes("Quiet from 12:00-13:00", en12)).toMatch(/^Quiet from 12:00\sPM-01:00\sPM$/u);
    expect(profileTimes("Quiet from 12:30/14:00", en12)).toMatch(/^Quiet from 12:30\sPM\/02:00\sPM$/u);
    expect(profileTimes("Window 12:00-13:00", en12)).toBe("Window 12:00-13:00");
    expect(profileTimes("Window 12:30/14:00", en12)).toBe("Window 12:30/14:00");
  });
  it("the time and its AM/PM stay on one line", () => {
    expect(profileTimes("since 01:58", en12)).toBe("since 01:58\u00a0AM");
    expect(profileTimes("Zigbee2MQTT Bridge offline (since 01:58)", en12)).toBe("Zigbee2MQTT Bridge offline (since 01:58\u00a0AM)");
    expect(timeGlue("01:58 AM")).toBe("01:58\u00a0AM");
    expect(timeGlue("01:58\u202fAM")).toBe("01:58\u00a0AM");
    expect(timeGlue("Dec 19, 2026, 1:58 PM")).toBe("Dec 19, 2026, 1:58\u00a0PM");
    expect(timeGlue("22:16")).toBe("22:16");
    expect(clockTime(Date.UTC(2026, 11, 19, 1, 58), en12, Date.UTC(2026, 11, 25))).toMatch(/\d\u00a0[AP]M$/u);
  });
  it("every word the integration puts before a time is a cue (kept in step with describe.py by pytest)", () => {
    expect(TIME_CUES).toContain("since");
    expect(TIME_CUES).toContain("nuo");
    expect(new Set(TIME_CUES).size).toBe(TIME_CUES.length);
  });
});

describe("0.7.2 QA: a watch otherwise OK, some of it held: never a green OK", () => {
  const w = { zigbee_held: [{ name: "Zigbee2MQTT Bridge", count: 6, unit: "devices" as const }], zigbee_total: 7 };
  it("says how many of all aren't checked, and why, in the card's language", () => {
    expect(zigbeeHeldState(w, "en")).toBe("Not checked: 6 of 7 (Zigbee2MQTT Bridge offline)");
    expect(zigbeeHeldState(w, "lt")).toBe("Netikrinama: 6 iš 7 (Zigbee2MQTT Bridge – nėra ryšio)");
    for (const lang of LANGS) expect(zigbeeHeldState(w, lang), lang).toMatch(/6.*7.*Zigbee2MQTT Bridge/u);
    const t = strings("en");
    expect(watchStateWord(w, "ok", t, goneStrings("en"))).toBe("Not checked: 6 of 7 (Zigbee2MQTT Bridge offline)");
    expect(watchStateWord({}, "ok", t, goneStrings("en"))).toBe(t.watchState.ok);
  });
  it("nothing held, or no total (an older integration): as before", () => {
    expect(zigbeeHeldState({ zigbee_held: [] , zigbee_total: 7 }, "en")).toBeNull();
    expect(zigbeeHeldState({ zigbee_held: w.zigbee_held }, "en")).toBeNull();
    expect(zigbeeHeldState({ zigbee_held: w.zigbee_held, zigbee_total: 3 }, "en")).toBeNull();
  });
});

describe("0.7.2 QA: the Zigbee watch leaving every coordinator out", () => {
  it("says no coordinator is selected, in every language, and is settled (never 'Checking')", () => {
    for (const lang of LANGS) expect(goneStrings(lang).pendShort.none_selected, lang).toBeTruthy();
    expect(goneStrings("en").pendShort.none_selected).toBe("No coordinator selected");
    expect(watchStateWord({ pending: "none_selected" }, "unknown", strings("en"), goneStrings("en"))).toBe("No coordinator selected");
  });
});

describe("0.7.2 review round 2: French puts a space before the colon", () => {
  it("'Dernière sauvegarde réussie : 22:16' changes", () => {
    expect(profileTimes("Dernière sauvegarde réussie : 22:16", { language: "fr", time_format: "12" })).not.toContain("22:16");
  });
});

describe("0.7.2 review round 3: a stored text's time without its date", () => {
  afterEach(() => {
    vi.useRealTimers();
    noteTimeZones(undefined);
  });
  const browserOffset = -new Date(Date.UTC(2026, 11, 20)).getTimezoneOffset();
  // Home Assistant far from the browser (half a day or more), so days differ.
  const server = browserOffset >= 0 ? "Pacific/Pago_Pago" : "Pacific/Kiritimati";
  const wall = (ms: number) => new Intl.DateTimeFormat("en-GB", { timeZone: server, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(ms);
  const en24 = { language: "en", time_format: "24" } as const;
  const en12 = { language: "en", time_format: "12" } as const;

  it("lies on the day it was written, in the browser's zone, never later than now (local profile)", () => {
    noteTimeZones({ config: { time_zone: server }, locale: { time_zone: "local" } });
    vi.useFakeTimers();
    const start = Date.UTC(2026, 11, 19, 0, 7);
    for (let h = 0; h < 48; h += 1.5) {
      const written = start + h * 3_600_000;
      const went = written - 15 * 60_000;
      for (const later of [60_000, 3 * 3_600_000, 11 * 3_600_000, 20 * 3_600_000, 40 * 3_600_000]) {
        const now = written + later;
        vi.setSystemTime(now);
        for (const locale of [en24, en12]) {
          const got = profileTimes(`Fridge offline (since ${wall(went)})`, locale, [], new Date(written).toISOString());
          expect(got, `${new Date(written).toISOString()} +${later / 60_000} min`).toBe(`Fridge offline (since ${clockTime(went, locale, now)})`);
        }
      }
    }
  });

  it("a report written just before midnight there, its incident opened just after: the day before", () => {
    noteTimeZones({ config: { time_zone: server }, locale: { time_zone: "local" } });
    vi.useFakeTimers();
    const written = serverWallClock(0, 2, Date.UTC(2026, 11, 20, 12));
    const went = written - 3 * 60_000;
    vi.setSystemTime(written + 3_600_000);
    expect(wall(went)).toBe("23:59");
    expect(profileTimes("Fridge offline (since 23:59)", en24, [], written)).toBe(`Fridge offline (since ${clockTime(went, en24)})`);
    expect(writtenWallClock(23, 59, written, Date.now())).toBe(went);
  });

  it("never later than now, nor than when it was written", () => {
    noteTimeZones({ config: { time_zone: server }, locale: { time_zone: "local" } });
    vi.useFakeTimers();
    const now = Date.UTC(2026, 11, 20, 8);
    vi.setSystemTime(now);
    for (let m = 0; m < 24 * 60; m += 7) {
      const at = writtenWallClock(Math.floor(m / 60), m % 60, now, now);
      expect(at).toBeLessThanOrEqual(now);
      expect(now - at).toBeLessThan(86_400_000 + 3_600_000);
    }
  });

  it("the reviewer's case: London, a browser two hours ahead, 'since 22:30' written the evening before", () => {
    // Whatever the test's own zone: the browser's offset decides, London is Home Assistant's.
    noteTimeZones({ config: { time_zone: "Europe/London" }, locale: { time_zone: "local" } });
    vi.useFakeTimers();
    const now = Date.UTC(2026, 11, 20, 8);
    vi.setSystemTime(now);
    const written = Date.UTC(2026, 11, 19, 22, 45);
    const got = profileTimes("Fridge offline (since 22:30)", en12, [], written);
    expect(got).toBe(`Fridge offline (since ${clockTime(Date.UTC(2026, 11, 19, 22, 30), en12, now)})`);
    expect(got).not.toContain("Dec 21");
  });

  it("without a written time (a watch's own text, now): today in Home Assistant's zone, as before", () => {
    noteTimeZones({ config: { time_zone: server }, locale: { time_zone: "local" } });
    vi.useFakeTimers();
    vi.setSystemTime(Date.UTC(2026, 11, 20, 8));
    const today = serverWallClock(9, 15, Date.now());
    expect(profileTimes("judged from 09:15", en24)).toBe(`judged from ${clockTime(today, en24)}`);
  });
  // Round 4: an incident's text whose start is missing or unreadable is still a stored one: never tomorrow's time.
  it("a stored text without a readable written time: the latest at or before now, never tomorrow's", () => {
    noteTimeZones({ config: { time_zone: server }, locale: { time_zone: "local" } });
    vi.useFakeTimers();
    // 10:00 there: 12:30 today is still to come.
    const now = serverWallClock(10, 0, Date.UTC(2026, 11, 20, 12));
    vi.setSystemTime(now);
    expect(serverWallClock(12, 30, now)).toBeGreaterThan(now);
    const before = serverWallClock(12, 30, now) - 86_400_000;
    for (const written of [null, undefined, "", "not-a-date", Number.NaN, now + 86_400_000]) {
      for (const locale of [en24, en12]) {
        expect(profileTimes("Fridge offline (since 12:30)", locale, [], written), String(written)).toBe(`Fridge offline (since ${clockTime(before, locale, now)})`);
      }
    }
    // A watch's own live words (no written time given): today's, still to come.
    expect(profileTimes("judged from 12:30", en24)).toBe(`judged from ${clockTime(serverWallClock(12, 30, now), en24, now)}`);
  });

  it("the reviewer's probe: London, 'since 22:30', its written time missing, unreadable or ahead of now", () => {
    noteTimeZones({ config: { time_zone: "Europe/London" }, locale: { time_zone: "local" } });
    vi.useFakeTimers();
    const now = Date.UTC(2026, 11, 20, 8);
    vi.setSystemTime(now);
    const want = `Fridge offline (since ${clockTime(Date.UTC(2026, 11, 19, 22, 30), en24, now)})`;
    for (const written of ["2026-12-19T22:31:00Z", null, "not-a-date", undefined, "2026-12-21T09:00:00Z"]) {
      const got = profileTimes("Fridge offline (since 22:30)", en24, [], written);
      expect(got, String(written)).toBe(want);
      expect(got).not.toContain("Dec 21");
    }
  });
});
