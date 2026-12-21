/**
 * 0.7.2 review (round 6): another day's time in a stored text gets its date, except after a cue that only takes a
 * clock time (es "antes de las", pt "até às", fr "avant", de "um", nl "om", pl "o"): "antes de las 19 dic, 07:00" reads
 * wrong, so it stays "antes de las 07:00" (the incident's row says the day it opened). And one rule for another day
 * everywhere: its date and time, also weeks back ("since Dec 1, 20:49", as "opened Dec 1, 20:49").
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { noteTimeZones, profileTimes } from "../src/format";
import { sinceLabel } from "../src/groups";
import { strings } from "../src/i18n";

const WROTE = "2026-12-19T05:15:00Z";
// Home Assistant's zone shown ("server"): the same in any browser.
const loc = (language: string) => ({ language, time_format: "24", time_zone: "server" }) as never;

describe("0.7.2 round 6: a date only where the words take one", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-20T08:00:00Z"));
    noteTimeZones({ config: { time_zone: "Europe/Vilnius" }, locale: { time_zone: "server" } } as never);
  });
  afterEach(() => vi.useRealTimers());

  it("after a cue that only takes a clock time: the time alone", () => {
    for (const [lang, text] of [
      ["es", "No ocurrió antes de las 07:00"],
      ["es", "Tenía que ocurrir a más tardar a las 07:00"],
      ["pt", "Não aconteceu até às 07:00"],
      ["pt", "Esperado a partir das 07:00"],
      ["fr", "Pas arrivé avant 07:00"],
      ["fr", "Attendu au plus tard à 07:00"],
      ["de", "Spätestens um 07:00 erwartet"],
      ["nl", "Uiterlijk om 07:00 verwacht"],
      ["pl", "Oczekiwane najpóźniej o 07:00"],
    ] as const) {
      expect(profileTimes(text, loc(lang), [], WROTE), `${lang}: ${text}`).toBe(text);
    }
  });

  it("elsewhere: its date when it isn't today", () => {
    expect(profileTimes("Did not happen by 07:00", loc("en"), [], WROTE)).toBe("Did not happen by Dec 19, 07:00");
    expect(profileTimes("Bis 07:00 nicht passiert", loc("de"), [], WROTE)).toBe("Bis 19. Dez., 07:00 nicht passiert");
    expect(profileTimes("Não aconteceu até 07:00", loc("pt-BR"), [], WROTE)).toBe("Não aconteceu até 19 de dez., 07:00");
    // 0.7.3: French "depuis" takes "le" before a date, as the card's own "depuis le 1 déc., 20:49".
    expect(profileTimes("Hors ligne (depuis 07:00)", loc("fr"), [], WROTE)).toBe("Hors ligne (depuis le 19 déc., 07:00)");
    // Today: the time alone, as before.
    expect(profileTimes("No ocurrió antes de las 07:00", loc("es"), [], "2026-12-20T05:15:00Z")).toBe("No ocurrió antes de las 07:00");
    expect(profileTimes("Did not happen by 07:00", loc("en"), [], "2026-12-20T05:15:00Z")).toBe("Did not happen by 07:00");
  });

  it("another day reads the same, weeks back too: its date and time", () => {
    const en = strings("en");
    const now = Date.now();
    expect(sinceLabel(Date.parse("2026-12-18T21:01:00Z"), now, en, "en", false)).toBe("since Dec 18, 23:01");
    expect(sinceLabel(Date.parse("2026-12-01T18:49:00Z"), now, en, "en", false)).toBe("since Dec 1, 20:49");
    expect(sinceLabel(Date.parse("2026-12-01T18:49:00Z"), now, strings("fr"), "fr", false)).toBe("depuis le 1 déc., 20:49");
  });
});
