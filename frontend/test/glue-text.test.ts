// QA batch 10 (real HA, 390 px): a reading the integration or WatchFor sends ("Freezer thermometer: -5 °C") wrapped as
// "-5 / °C". glueText() joins it at render time. Exact expectations: written with the no-break space itself.
import { describe, expect, it } from "vitest";
import { glueText, NBSP, plain } from "../src/nbsp";

const LOOSE = /\d (?=\S)/u;

describe("glueText: a reading keeps its unit (QA batch 10)", () => {
  it("signs, decimals, comma decimals, percent", () => {
    expect(glueText("Freezer thermometer: -5 °C")).toBe(`Freezer thermometer: -5${NBSP}°C`);
    expect(glueText("Freezer: −5 °C")).toBe(`Freezer: −5${NBSP}°C`);
    expect(glueText("Sauna +80 °C")).toBe(`Sauna +80${NBSP}°C`);
    expect(glueText("Memory 3.3 GB")).toBe(`Memory 3.3${NBSP}GB`);
    expect(glueText("Verbrauch 1,5 kWh")).toBe(`Verbrauch 1,5${NBSP}kWh`);
    expect(glueText("Hallway motion: 12 %")).toBe(`Hallway motion: 12${NBSP}%`);
    expect(glueText("ping 182 ms, 3 h ago")).toBe(`ping 182${NBSP}ms, 3${NBSP}h ago`);
    expect(glueText("between 10-15 °C")).toBe(`between 10-15${NBSP}°C`);
    expect(glueText("Humidity 55 %)")).toBe(`Humidity 55${NBSP}%)`);
  });

  // Unchanged text is checked on its characters (the tests' setup reads a no-break space as a space in toBe).
  const untouched = (text: string) => expect(glueText(text).includes(NBSP), text).toBe(false);

  it("never a number and any word: names keep their spaces", () => {
    untouched("Room 101 Sensor");
    expect(glueText("Room 101 Sensor: 21 °C")).toBe(`Room 101 Sensor: 21${NBSP}°C`);
    expect(glueText("Room 101 Sensor: 21 °C").indexOf(NBSP)).toBe("Room 101 Sensor: 21".length);
    untouched("5 sensors offline");
    untouched("2 hallway lights");
    untouched("Open repairs (3): sensor ×3");
    untouched("offline since 15:53");
    untouched("2 days, 3 dogs, 4 Hours");
  });

  it("never inside a name it is given, nor a URL", () => {
    expect(glueText("Shelf 2 W: 5 W", ["Shelf 2 W"])).toBe(`Shelf 2 W: 5${NBSP}W`);
    expect(glueText("Shelf 2 W: 5 W", ["Shelf 2 W"]).indexOf(NBSP)).toBe("Shelf 2 W: 5".length);
    untouched("see https://example.com/5 GB");
    untouched("a1.5 GB");
    expect(glueText("v2 5 GB")).toBe(`v2 5${NBSP}GB`);
    expect(glueText("IPv4 5 ms")).toBe(`IPv4 5${NBSP}ms`);
  });

  it("idempotent, length kept, null stays null; plain() undoes it for anything sent", () => {
    const once = glueText("Freezer thermometer: -5 °C · Hallway motion: 12 %");
    expect(glueText(once)).toBe(once);
    expect(once.length).toBe("Freezer thermometer: -5 °C · Hallway motion: 12 %".length);
    expect(LOOSE.test(once)).toBe(false);
    expect(plain(once)).toBe("Freezer thermometer: -5 °C · Hallway motion: 12 %");
    expect(glueText(null)).toBe(null);
    expect(glueText(undefined)).toBe(null);
    expect(glueText("")).toBe("");
  });
});
