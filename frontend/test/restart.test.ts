import { describe, expect, it } from "vitest";
import { capitalize } from "../src/format";
import { goneStrings } from "../src/gone-i18n";
import { backCount, pendingSentence, pendingTileNote, startingLine } from "../src/pending";
import { RESTART_LANGS, restartStrings } from "../src/restart-i18n";
import type { WfWatch } from "../src/types";

/*
 * 0.7.1: a faster check after a restart. A held watch says how much of what it reads is back ("9 of 12 devices
 * back"), never only a fixed time: the hold ends as soon as all are back.
 */

const LANGS = ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"];
const watch = (extra: Partial<WfWatch> = {}): WfWatch => ({ id: "device_health", name: "Device health", state: "unknown", ...extra });
const now = new Date(2026, 11, 18, 10, 17).getTime();
const until = new Date(2026, 11, 18, 10, 30).toISOString();
const locale = { language: "en", time_format: "24" } as const;
/** As read: no-break spaces as spaces. */
const plain = (text: string | null): string => (text ?? "").replace(/\u00a0/g, " ");

/** "N of M devices back" in every language, as the tile shows it (and its sensors form). */
const DEVICES: Record<string, [string, string, string]> = {
  en: ["Checking after restart · 9 of 12 devices back", "Checking after restart · 1 of 1 device back", "Checking after restart · 1 of 2 sensors back"],
  lt: ["Tikrinama po paleidimo · grįžo 9 iš 12 prietaisų", "Tikrinama po paleidimo · grįžo 1 iš 1 prietaiso", "Tikrinama po paleidimo · grįžo 1 iš 2 jutiklių"],
  de: ["Prüfung nach Neustart · 9 von 12 Geräten zurück", "Prüfung nach Neustart · 1 von 1 Gerät zurück", "Prüfung nach Neustart · 1 von 2 Sensoren zurück"],
  nl: ["Controle na herstart · 9 van 12 apparaten terug", "Controle na herstart · 1 van 1 apparaat terug", "Controle na herstart · 1 van 2 sensoren terug"],
  fr: ["Vérification après redémarrage · 9 appareils sur 12 de retour", "Vérification après redémarrage · 1 appareil sur 1 de retour", "Vérification après redémarrage · 1 capteur sur 2 de retour"],
  pl: ["Sprawdzanie po restarcie · 9 z 12 urządzeń już działa", "Sprawdzanie po restarcie · 1 z 1 urządzenia już działa", "Sprawdzanie po restarcie · 1 z 2 czujników już działa"],
  es: ["Comprobando tras el reinicio · 9 de 12 dispositivos de vuelta", "Comprobando tras el reinicio · 1 de 1 dispositivo de vuelta", "Comprobando tras el reinicio · 1 de 2 sensores de vuelta"],
  pt: ["A verificar após o reinício · 9 de 12 dispositivos de volta", "A verificar após o reinício · 1 de 1 dispositivo de volta", "A verificar após o reinício · 1 de 2 sensores de volta"],
  "pt-BR": ["Verificando após o reinício · 9 de 12 dispositivos de volta", "Verificando após o reinício · 1 de 1 dispositivo de volta", "Verificando após o reinício · 1 de 2 sensores de volta"],
};

describe("checking after a restart: N of M back (0.7.1)", () => {
  it("speaks all nine languages", () => {
    expect(Object.keys(RESTART_LANGS)).toEqual(LANGS);
    expect(Object.keys(DEVICES)).toEqual(LANGS);
  });

  it("the tile says how many devices (or sensors) are back, in every language", () => {
    for (const lang of LANGS) {
      const g = goneStrings(lang);
      const [many, one, sensors] = DEVICES[lang]!;
      const line = (w: Partial<WfWatch>) => capitalize(startingLine(watch({ pending: "starting", ...w }), g, lang, locale, now));
      const shown = line({ pending_until: until, back: 9, total: 12, back_unit: "devices" });
      expect(plain(shown), lang).toBe(many);
      expect(plain(line({ back: 1, total: 1, back_unit: "devices" })), lang).toBe(one);
      expect(plain(line({ back: 1, total: 2, back_unit: "sensors" })), lang).toBe(sensors);
      // Never a fixed time beside the count (the hold ends as soon as all are back).
      expect(shown).not.toContain("10:30");
      // "9 of 12" never breaks over two lines.
      expect(shown, lang).toMatch(/9\u00a0\S+\u00a0(\S+\u00a0)?12|9\u00a0\S+ sur\u00a012/);
    }
  });

  it("Home health's line names the watch, the dialog the latest time", () => {
    const g = goneStrings("en");
    const w = watch({ pending: "starting", pending_until: until, back: 9, total: 12, back_unit: "devices" });
    expect(plain(pendingTileNote(w, "Device health", g, locale, now, "en"))).toBe("Device health: checking after restart · 9 of 12 devices back");
    expect(pendingSentence(w, "Device health", g, locale, now, "en")).toBe(
      "Home Assistant just restarted. Device health is judged as soon as the devices that were online before are back (9 of 12 so far), at 10:30 at the latest.",
    );
    expect(pendingSentence(watch({ pending: "starting", back: 0, total: 1, back_unit: "sensors" }), "Freezer", g, locale, now, "en")).toBe(
      "Home Assistant just restarted. Freezer is judged as soon as the sensors that reported before are back (0 of 1 so far).",
    );
    expect(plain(pendingTileNote(w, "Prietaisų būklė", goneStrings("lt"), locale, now, "lt"))).toBe("Prietaisų būklė: tikrinama po paleidimo · grįžo 9 iš 12 prietaisų");
    expect(pendingSentence(w, "Prietaisų būklė", goneStrings("lt"), locale, now, "lt")).toBe(
      "Home Assistant ką tik paleistas iš naujo. „Prietaisų būklė“ bus vertinama, kai grįš visi prieš tai veikę prietaisai (kol kas 9 iš 12), vėliausiai 10:30.",
    );
    expect(pendingSentence(w, "Gerätezustand", goneStrings("de"), locale, now, "de")).toBe(
      "Home Assistant wurde gerade neu gestartet. Gerätezustand wird bewertet, sobald die Geräte, die vorher online waren, zurück sind (bisher 9 von 12), spätestens um 10:30.",
    );
    // Every language: the count, the latest time, both units.
    for (const lang of LANGS) {
      for (const unit of ["devices", "sensors"] as const) {
        const text = pendingSentence({ ...w, back_unit: unit }, "X", goneStrings(lang), locale, now, lang) ?? "";
        expect(text, `${lang} ${unit}`).toMatch(/9 \S+ 12/);
        expect(text, `${lang} ${unit}`).toContain("10:30");
        expect(restartStrings(lang).pendBack("X", 9, 12, unit, null), `${lang} ${unit}`).not.toMatch(/,\s*\.|\s\.$/);
      }
    }
  });

  it("without a count (an older integration): the time, as before", () => {
    const g = goneStrings("en");
    expect(startingLine(watch({ pending: "starting", pending_until: until }), g, "en", locale, now)).toBe("checks again at 10:30");
    expect(startingLine(watch({ pending: "starting" }), g, "en", locale, now)).toBe("checking after restart");
    // 0.7.1 QA: nothing to wait for (0 of 0) is no count and no far-off time (it ends within a minute).
    expect(startingLine(watch({ pending: "starting", pending_until: until, back: 0, total: 0 }), g, "en", locale, now)).toBe("checking after restart");
    expect(pendingTileNote(watch({ pending: "starting", pending_until: until }), "System health", g, locale, now)).toBe("System health: checks again at 10:30");
    expect(pendingSentence(watch({ pending: "starting", pending_until: until }), "System health", g, locale, now)).toBe(
      "Home Assistant just started. System health is judged from 10:30, so a restart can't raise a false alarm.",
    );
  });

  it("reads the count with care", () => {
    expect(backCount(watch({ pending: "starting", back: 3, total: 2 }))).toEqual({ back: 2, total: 2, unit: "devices" });
    expect(backCount(watch({ pending: "starting", back: -1, total: 2, back_unit: "sensors" }))).toEqual({ back: 0, total: 2, unit: "sensors" });
    expect(backCount(watch({ pending: "starting", back: 1, total: 2, back_unit: "lamps" }))?.unit).toBe("devices");
    expect(backCount(watch({ pending: "first_check", back: 1, total: 2 }))).toBeNull();
    expect(backCount(watch({ pending: "starting", back: null, total: 2 }))).toBeNull();
    expect(backCount(watch({ pending: "starting", back: 1 }))).toBeNull();
  });

  it("falls back to the base language, else English", () => {
    expect(restartStrings("pt-br")).toBe(RESTART_LANGS["pt-BR"]);
    expect(restartStrings("de-CH")).toBe(RESTART_LANGS.de);
    expect(restartStrings("xx")).toBe(RESTART_LANGS.en);
    expect(restartStrings(undefined)).toBe(RESTART_LANGS.en);
  });
});
