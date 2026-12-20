import { describe, expect, it } from "vitest";
import { hour12Of, profileTimes } from "../src/format";
import { LANGS } from "../src/i18n";
import type { WfZigbeeHeld } from "../src/types";
import { ZIGBEE_HELD_LANGS, zigbeeHeldLine } from "../src/zigbee-held";

/*
 * 0.7.2 QA: (1) while a Zigbee bridge is away, what it hides keeps its last verdict, and one muted line says so in the
 * card's language ("Zigbee2MQTT Bridge offline: 5 devices not checked, last known state shown"); (2) an incident's
 * "(since 22:16)" (the integration's 24-hour time, kept by WatchFor) reads in the user's time format, display only.
 */
const BRIDGE = "Zigbee2MQTT Bridge";
const held = (count: number, unit: WfZigbeeHeld["unit"] = "devices", name = BRIDGE) => ({ zigbee_held: [{ name, count, unit }] });

describe("0.7.2: the muted 'last known state shown' line", () => {
  it("EN: devices and sensors, one and many", () => {
    expect(zigbeeHeldLine(held(5), "en")).toBe("Zigbee2MQTT Bridge offline: 5 devices not checked, last known state shown");
    expect(zigbeeHeldLine(held(1, "sensors"), "en")).toBe("Zigbee2MQTT Bridge offline: 1 sensor not checked, last known state shown");
    // The count and its noun never part where the line wraps.
    expect(zigbeeHeldLine(held(5), "en")).toContain("5 devices");
  });

  it("LT: its three forms agree with the count", () => {
    expect(zigbeeHeldLine(held(1), "lt")).toBe("Zigbee2MQTT Bridge – nėra ryšio: 1 prietaisas netikrinamas, rodoma paskutinė žinoma būsena");
    expect(zigbeeHeldLine(held(5), "lt")).toBe("Zigbee2MQTT Bridge – nėra ryšio: 5 prietaisai netikrinami, rodoma paskutinė žinoma būsena");
    expect(zigbeeHeldLine(held(12, "sensors"), "lt")).toBe("Zigbee2MQTT Bridge – nėra ryšio: 12 jutiklių netikrinama, rodoma paskutinė žinoma būsena");
  });

  it("DE and PL", () => {
    expect(zigbeeHeldLine(held(2, "sensors"), "de")).toBe("Zigbee2MQTT Bridge offline: 2 Sensoren nicht geprüft, letzter bekannter Stand angezeigt");
    expect(zigbeeHeldLine(held(5), "pl")).toBe("Zigbee2MQTT Bridge offline: 5 urządzeń niesprawdzonych, pokazano ostatni znany stan");
    expect(zigbeeHeldLine(held(3), "pl")).toBe("Zigbee2MQTT Bridge offline: 3 urządzenia niesprawdzone, pokazano ostatni znany stan");
  });

  it("has its words in every language the card speaks, each naming the bridge and the count", () => {
    for (const lang of LANGS) {
      expect(Object.keys(ZIGBEE_HELD_LANGS), lang).toContain(lang);
      for (const unit of ["devices", "sensors"] as const) {
        const line = zigbeeHeldLine(held(7, unit), lang);
        expect(line, `${lang} ${unit}`).toContain(BRIDGE);
        expect(line, `${lang} ${unit}`).toContain("7");
        expect(line, `${lang} ${unit}`).not.toContain("{n}");
        // Never the English words in another language.
        if (lang !== "en") expect(line, `${lang} ${unit}`).not.toContain("last known state");
      }
    }
    // A language the card doesn't know: English.
    expect(zigbeeHeldLine(held(2), "xx")).toBe(zigbeeHeldLine(held(2), "en"));
    expect(zigbeeHeldLine(held(2), "pt-BR")).toContain("exibido");
  });

  it("one per bridge, joined; nothing held: no line", () => {
    const two = { zigbee_held: [{ name: BRIDGE, count: 2, unit: "devices" as const }, { name: "Garage bridge", count: 1, unit: "devices" as const }] };
    expect(zigbeeHeldLine(two, "en")).toBe(
      "Zigbee2MQTT Bridge offline: 2 devices not checked, last known state shown · Garage bridge offline: 1 device not checked, last known state shown",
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
    expect(profileTimes("Fridge: -2 °C when last seen · offline since 21:05. Checked at 22:31.", en12)).toMatch(
      /offline since 09:05\sPM\. Checked at 10:31\sPM\.$/u,
    );
    expect(profileTimes("Šaldytuvas: įvertinta 22:31", { language: "lt", time_format: "12" })).not.toContain("22:31");
  });

  it("0.7.2 review: names in the text stay as written", () => {
    expect(profileTimes("Room 22:16 sensor: offline (since 22:16)", en12, ["Room 22:16 sensor"])).toMatch(
      /^Room 22:16 sensor: offline \(since 10:16\sPM\)$/u,
    );
    expect(profileTimes("Godot 22:16", en12, ["Godot 22:16", ""])).toBe("Godot 22:16");
    // Without its name, a time like any other.
    expect(profileTimes("Godot 22:16", en12)).toMatch(/^Godot 10:16\sPM$/u);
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
