/**
 * 0.7.2 QA final 4: a can't-check or coordinator time from another day carries its date, and words that take only a
 * clock time read wrong before it ("desde las 20 dic, 23:31"). Before a date they take the form Needs attention uses
 * ("desde el 20 dic, 23:31", "depuis le 20 déc., 23:31"); today's time reads as before ("desde las 23:31").
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cantCheckStrings } from "../src/cant-check-i18n";
import { clockTime, isClockOnly, noteTimeZones } from "../src/format";

// Home Assistant's zone shown ("server"): the same in any browser.
const loc = (language: string, time_format = "24") => ({ language, time_format, time_zone: "server" }) as never;
const TODAY = Date.parse("2026-12-20T21:31:00Z"); // 23:31 in Vilnius
const YESTERDAY = Date.parse("2026-12-19T21:31:00Z");

describe("0.7.2 QA final 4: a dated time after words that take only a clock time", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-20T21:45:00Z")); // 23:45 in Vilnius
    noteTimeZones({ config: { time_zone: "Europe/Vilnius" }, locale: { time_zone: "server" } } as never);
  });
  afterEach(() => vi.useRealTimers());

  it("knows a time alone from a time with its date, as clockTime writes both", () => {
    for (const lang of ["en", "es", "pt", "pt-BR", "fr", "de", "nl", "pl", "lt"]) {
      for (const format of ["24", "12"]) {
        const today = clockTime(TODAY, loc(lang, format));
        const dated = clockTime(YESTERDAY, loc(lang, format));
        expect(today && isClockOnly(today), `${lang} ${format}: ${today}`).toBe(true);
        expect(dated && isClockOnly(dated), `${lang} ${format}: ${dated}`).toBe(false);
      }
    }
  });

  it("Spanish, Portuguese and French: the date in Needs attention's form, today's time as before", () => {
    const say = (lang: string, ms: number) => {
      const cs = cantCheckStrings(lang);
      const time = clockTime(ms, loc(lang)) ?? "";
      return [cs.since(time), cs.sensorSince("Sensor", time), cs.sensorSinceCause("Sensor", time, "Zigbee2MQTT")];
    };
    expect(say("es", TODAY)).toEqual([
      "desde las 23:31",
      "Sensor no está disponible desde las 23:31",
      "Sensor no está disponible desde las 23:31: Zigbee2MQTT no está funcionando",
    ]);
    expect(say("es", YESTERDAY)).toEqual([
      "desde el 19 dic, 23:31",
      "Sensor no está disponible desde el 19 dic, 23:31",
      "Sensor no está disponible desde el 19 dic, 23:31: Zigbee2MQTT no está funcionando",
    ]);
    expect(say("pt", TODAY)[0]).toBe("desde as 23:31");
    expect(say("pt", YESTERDAY)).toEqual([
      "desde 19 de dez., 23:31",
      "Sensor está indisponível desde 19 de dez., 23:31",
      "Sensor está indisponível desde 19 de dez., 23:31: Zigbee2MQTT não está em execução",
    ]);
    expect(say("fr", TODAY)[0]).toBe("depuis 23:31");
    expect(say("fr", YESTERDAY)).toEqual([
      "depuis le 19 déc., 23:31",
      "Sensor est indisponible depuis le 19 déc., 23:31",
      "Sensor est indisponible depuis le 19 déc., 23:31\u00a0: Zigbee2MQTT ne fonctionne pas",
    ]);
  });

  it("other languages read the same either way", () => {
    expect(cantCheckStrings("en").since(clockTime(YESTERDAY, loc("en")) ?? "")).toBe("since Dec 19, 23:31");
    expect(cantCheckStrings("de").since(clockTime(YESTERDAY, loc("de")) ?? "")).toBe("seit 19. Dez., 23:31");
    expect(cantCheckStrings("pt-BR").since(clockTime(YESTERDAY, loc("pt-BR")) ?? "")).toBe("desde 19 de dez., 23:31");
    // 12 hours, today: the time alone (spaces as Intl and timeGlue write them).
    expect(cantCheckStrings("es").since(clockTime(TODAY, loc("es", "12")) ?? "").replace(/\s/g, " ")).toBe("desde las 11:31 p. m.");
  });
});
