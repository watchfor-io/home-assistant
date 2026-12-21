/**
 * 0.7.3 (item 12): a word that takes only a clock time (es "a las", pt "às", fr "à", de "um", nl "om", pl "o") takes
 * another before a date: the host's peak, "checks again at", "judged from" and the restart lines, and French "depuis"
 * in the integration's words. QA saw "pico 92 % a las 20 dic, 23:57".
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clockOr, clockTime, isClockOnly, noteTimeZones, profileTimes } from "../src/format";
import { goneStrings } from "../src/gone-i18n";
import { hostStrings } from "../src/host-i18n";
import { restartStrings } from "../src/restart-i18n";
import { serverStrings } from "../src/server-i18n";

const NOW = Date.parse("2026-12-20T15:30:00Z");
const TODAY = Date.parse("2026-12-20T07:00:00Z");
const YESTERDAY = Date.parse("2026-12-19T21:57:00Z");
const at = (ms: number, language: string, h12 = false) => clockTime(ms, { language, time_format: h12 ? "12" : "24" } as never, NOW)!;
const plain = (s: string) => s.replace(/[\u00a0\u202f]/g, " ");

describe("0.7.3: clock words before a time, other words before a date", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(NOW);
  });
  afterEach(() => vi.useRealTimers());

  it("clockOr picks by what clockTime gave", () => {
    expect(isClockOnly(at(TODAY, "es"))).toBe(true);
    expect(isClockOnly(at(YESTERDAY, "es"))).toBe(false);
    expect(isClockOnly(at(TODAY, "es", true))).toBe(true);
    expect(clockOr("07:00", "a las", "el")).toBe("a las 07:00");
    expect(clockOr("19 dic, 21:57", "a las", "el")).toBe("el 19 dic, 21:57");
    expect(clockOr("19 gru, 21:57", "o", "")).toBe("19 gru, 21:57");
  });

  it("the host's peak and I/O wait", () => {
    const cases: Array<[string, RegExp, RegExp]> = [
      ["es", /pico 92 % a las \d/u, /pico 92 % el 19 dic/u],
      ["pt", /pico 92 % às \d/u, /pico 92 % a 19 de dez/u],
      ["pt-BR", /pico 92 % às \d/u, /pico 92 % em 19 de dez/u],
      ["fr", /pic 92 % à \d/u, /pic 92 % le 19 déc/u],
      ["de", /Spitze 92 % um \d/u, /Spitze 92 % am 19\. Dez/u],
      ["nl", /piek 92 % om \d/u, /piek 92 % op 19 dec/u],
      ["pl", /szczyt 92 % o \d/u, /szczyt 92 % 19 gru/u],
    ];
    for (const [lang, today, dated] of cases) {
      const hs = hostStrings(lang);
      expect(plain(hs.peak("92 %", at(TODAY, lang))), lang).toMatch(today);
      expect(plain(hs.peak("92 %", at(YESTERDAY, lang))), lang).toMatch(dated);
      const ss = serverStrings(lang);
      expect(plain(ss.iowait("92 %", at(YESTERDAY, lang))), lang).not.toMatch(/(?:a las|às|à|um|om| o) \d{1,2} /u);
    }
  });

  it("checks again at, judged from, the restart lines", () => {
    for (const lang of ["es", "pt", "pt-BR", "fr", "de", "nl", "pl"]) {
      const g = goneStrings(lang);
      const r = restartStrings(lang);
      const y = at(YESTERDAY, lang);
      const said = [g.checkingFrom(y), g.pendStarting("Device health", y), r.pendSoon("Device health", y), r.pendGrace("Device health", "", 5, y)].map(plain);
      for (const s of said) expect(s, `${lang}: ${s}`).not.toMatch(/(?:a las|às|das|à|um|om|\so) \d{1,2} \p{L}/u);
      const t = at(TODAY, lang);
      expect(plain(g.checkingFrom(t)), lang).toMatch(/(?:a las|às|à|um|om|\so) \d{1,2}:\d{2}$/u);
    }
    expect(plain(goneStrings("es").checkingFrom(at(YESTERDAY, "es")))).toMatch(/^vuelve a comprobar el 19 dic, \d{1,2}:57$/u);
    expect(plain(goneStrings("fr").pendStarting("Santé des appareils", at(YESTERDAY, "fr")))).toMatch(/à partir du 19 déc\., \d{1,2}:57/u);
    expect(plain(restartStrings("de").pendSoon("Geräte", at(YESTERDAY, "de")))).toMatch(/spätestens am 19\. Dez\., \d{1,2}:57/u);
  });

  it("12 hours as Home Assistant writes them: '7:00 AM', never '07:00 AM'; 24 hours keep '07:00'", () => {
    const seven = new Date(2026, 11, 20, 7, 0).getTime();
    expect(plain(clockTime(seven, { language: "en", time_format: "12" } as never, NOW)!)).toBe("7:00 AM");
    expect(plain(clockTime(seven, { language: "en", time_format: "language" } as never, NOW)!)).toBe("7:00 AM");
    expect(clockTime(seven, { language: "en-GB", time_format: "language" } as never, NOW)).toBe("07:00");
    expect(clockTime(seven, { language: "lt", time_format: "24" } as never, NOW)).toBe("07:00");
    expect(plain(clockTime(new Date(2026, 11, 19, 7, 5).getTime(), { language: "en", time_format: "12" } as never, NOW)!)).toBe("Dec 19, 7:05 AM");
  });

  it("French 'depuis' in the integration's words takes 'le' before a date", () => {
    noteTimeZones({ config: { time_zone: "Europe/Vilnius" }, locale: { time_zone: "server" } } as never);
    const loc = { language: "fr", time_format: "24", time_zone: "server" } as never;
    expect(profileTimes("Pont Zigbee2MQTT hors ligne depuis 07:00", loc, [], "2026-12-19T05:15:00Z")).toBe("Pont Zigbee2MQTT hors ligne depuis le 19 déc., 07:00");
    expect(profileTimes("Pont Zigbee2MQTT hors ligne depuis 07:00", loc, [], "2026-12-20T05:15:00Z")).toBe("Pont Zigbee2MQTT hors ligne depuis 07:00");
    expect(profileTimes("hors ligne depuis le 2026-12-18 22:16", loc)).not.toContain("le le");
  });
});
