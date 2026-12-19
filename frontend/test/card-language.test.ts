/**
 * 0.7.1 (owner, QA on real HA): one source of truth for Home health, and what the card words in the user's language.
 *
 * - Home health says the hero's word ("1 problem", "1 needs attention", amber) whenever the hero names something
 *   under it: also the host over a limit that is only local information (`host=disk-local`), never "All OK".
 * - A held alarm's reading and the sensors a watch waits for read in the user's language (Home Assistant's own state
 *   words through `hass.formatEntityState`), never "Paskutinį kartą: closed".
 */
import { describe, expect, it } from "vitest";
import { heldLine } from "../src/cant-check";
import { cantCheckStrings } from "../src/cant-check-i18n";
import { formatEntityStateWord } from "../src/ha";
import { strings } from "../src/i18n";
import { collectItems } from "../src/model";
import { homeHealth } from "../src/overview";
import { pendingSentence } from "../src/pending";
import { goneStrings } from "../src/gone-i18n";
import { healthTone } from "../src/section-tone";
import { healthTileValue, homeAttention, statusWords } from "../src/status-words";
import type { HomeAssistant, HassEntityLike, StatusPayload, WfWatch } from "../src/types";
import { heldWordFor, joinNames, notSeenYet, readingWord } from "../src/watch-names";

const watches = (list: WfWatch[]) =>
  collectItems({ entries: [{ entry_id: "e", watches: list }] } as unknown as StatusPayload, { show: ["watches"], tags: [], monitorTypes: [], statusFilter: "all" });
const ok = (id: string): WfWatch => ({ id, name: id, kind: "custom", state: "ok" });

describe("Home health reads what the hero names (0.7.1, owner)", () => {
  const t = strings("en");
  const sw = statusWords("en");
  const attention = (list: ReturnType<typeof watches>) => list.filter((i) => i.severity === "problem" || i.severity === "warning");

  it("disk-local: the host over a limit, not one of the home's checks: '1 needs attention', amber, never 'All OK'", () => {
    const items = watches([ok("a"), ok("b"), ok("c")]);
    const h = homeHealth(items, { host: null });
    const att = homeAttention(attention(items), true);
    expect(att).toMatchObject({ critical: 0, count: 1 });
    expect(healthTileValue(h, att, false, t, sw)).toBe("1 needs attention");
    // Its tone: the local host counts as one more to look at (the tile and its section).
    expect(healthTone(h, { look: 1 })).toBe("warning");
    expect(healthTone(h, { look: 0 })).toBe("success");
  });

  it("the registered host (disk): the same word, counted once", () => {
    const items = watches([ok("a"), ok("b")]);
    const h = homeHealth(items, { host: { status: "problem" } });
    expect(healthTileValue(h, homeAttention(attention(items), true), false, t, sw)).toBe("1 needs attention");
  });

  it("a critical watch: '1 problem'; with a warning and the host: the problems lead", () => {
    const items = watches([
      { ...ok("leak"), state: "failing", severity: "critical" },
      { ...ok("backups"), state: "failing", severity: "warning" },
      ok("c"),
    ]);
    const att = homeAttention(attention(items), true);
    expect(att).toMatchObject({ critical: 1, count: 3 });
    expect(att.items.map((i) => i.id)).toEqual(["leak", "backups"]);
    expect(healthTileValue(homeHealth(items), att, false, t, sw)).toBe("1 problem");
  });

  it("a warning watch failing: '1 needs attention' (as the hero says it), never '1 problem'", () => {
    const items = watches([{ ...ok("backups"), state: "failing", severity: "warning" }, ok("b")]);
    expect(healthTileValue(homeHealth(items), homeAttention(attention(items), false), false, t, sw)).toBe("1 needs attention");
  });

  it("nothing named: 'All OK' only when all is; else the count (not judged yet)", () => {
    const items = watches([ok("a"), ok("b")]);
    const none = homeAttention(attention(items), false);
    expect(none.count).toBe(0);
    expect(healthTileValue(homeHealth(items), none, true, t, sw)).toBe("All OK");
    const pending = watches([ok("a"), { ...ok("b"), state: "unknown" }]);
    expect(healthTileValue(homeHealth(pending), homeAttention(attention(pending), false), false, t, sw)).toBe("1 of 2 OK");
  });

  it("in Lithuanian and German too", () => {
    const h = homeHealth(watches([ok("a")]));
    expect(healthTileValue(h, { critical: 0, count: 1 }, false, strings("lt"), statusWords("lt"))).toBe(strings("lt").needAttention(1));
    expect(healthTileValue(h, { critical: 2, count: 2 }, false, strings("de"), statusWords("de"))).toBe(strings("de").problems(2));
  });
});

/** Home Assistant's frontend, as far as the card asks it (its own translations for a few states). */
const WORDS: Record<string, Record<string, string>> = {
  lt: { "cover._.closed": "Uždaryta", "binary_sensor.moisture.on": "Šlapias", "binary_sensor.door.off": "Uždaryta" },
  de: { "cover._.closed": "Geschlossen", "binary_sensor.moisture.on": "Nass" },
  en: { "cover._.closed": "Closed", "binary_sensor.moisture.on": "Wet" },
};
const hassIn = (language: string, extra: Partial<HomeAssistant> = {}): HomeAssistant =>
  ({
    language,
    states: { "cover.garage_door": { entity_id: "cover.garage_door", state: "unavailable", attributes: { friendly_name: "Garage door" } } },
    formatEntityState: (s: HassEntityLike, state?: string) => {
      const [domain] = s.entity_id.split(".");
      const dc = (s.attributes.device_class as string | undefined) ?? "_";
      return WORDS[language]?.[`${domain}.${dc}.${state ?? s.state}`] ?? WORDS[language]?.[`${domain}._.${state ?? s.state}`] ?? (state ?? s.state);
    },
    ...extra,
  }) as unknown as HomeAssistant;

describe("Home Assistant's state words in the user's language (0.7.1 QA)", () => {
  it("formatEntityState on the entity, its device class from the reading when the entity is gone", () => {
    expect(formatEntityStateWord(hassIn("lt"), "cover.garage_door", "closed")).toBe("Uždaryta");
    expect(formatEntityStateWord(hassIn("lt"), "binary_sensor.gone_leak", "on", { domain: "binary_sensor", device_class: "moisture" })).toBe("Šlapias");
  });

  it("falls back to Home Assistant's translations, then to the state as it came", () => {
    const localize = (key: string) => (key === "component.cover.entity_component._.state.closed" ? "Uždaryta" : "");
    expect(formatEntityStateWord(hassIn("lt", { formatEntityState: undefined, localize }), "cover.x", "closed")).toBe("Uždaryta");
    const broken = () => {
      throw new Error("old frontend");
    };
    expect(formatEntityStateWord(hassIn("lt", { formatEntityState: broken, localize }), "cover.x", "closed")).toBe("Uždaryta");
    expect(formatEntityStateWord(hassIn("lt", { formatEntityState: undefined }), "cover.x", "closed")).toBe("closed");
    expect(formatEntityStateWord(undefined, "cover.x", "closed")).toBe("closed");
    const deviceClass = (key: string) => (key === "component.binary_sensor.entity_component.moisture.state.on" ? "Šlapias" : "");
    expect(formatEntityStateWord(hassIn("lt", { formatEntityState: undefined, localize: deviceClass }), "binary_sensor.x", "on", { device_class: "moisture" })).toBe("Šlapias");
  });

  it("a held reading: the state in the user's words, smoke 'detected' in the integration's, a number with its unit", () => {
    const fmt = (lang: string) => (id: string, state: string, hint: { domain?: string | undefined; device_class?: string | undefined }) =>
      formatEntityStateWord(hassIn(lang), id, state, hint);
    const closed = { kind: "state", state: "closed", domain: "cover" };
    expect(readingWord(closed, "cover.garage_door", "lt", fmt("lt"))).toBe("uždaryta");
    expect(readingWord(closed, "cover.garage_door", "de", fmt("de"))).toBe("geschlossen");
    expect(readingWord(closed, "cover.garage_door", "en", fmt("en"))).toBe("closed");
    expect(readingWord({ kind: "state", state: "on", domain: "binary_sensor", device_class: "smoke" }, "binary_sensor.s", "lt", fmt("lt"))).toBe("aptikti dūmai");
    expect(readingWord({ kind: "number", state: "-2", unit: "°C" }, "sensor.f", "lt", fmt("lt"))).toBe("-2 °C");
    expect(readingWord({ kind: "number", state: "3" }, "sensor.f", "lt", fmt("lt"))).toBe("3");
    expect(readingWord({ kind: "value", state: "fault" }, "sensor.f", "lt", fmt("lt"))).toBe("fault");
    // "UV", "OK" stay as they are (the integration's lower_state).
    expect(readingWord({ kind: "state", state: "x" }, "sensor.x", "en", () => "UV index high")).toBe("UV index high");
    expect(readingWord({}, "sensor.f", "lt", fmt("lt"))).toBeNull();
    expect(readingWord(null, "sensor.f", "lt", fmt("lt"))).toBeNull();
  });

  it("the held line: 'Paskutinį kartą: uždaryta', never 'closed'; without a reading the integration's word", () => {
    const w: WfWatch = {
      id: "garage",
      name: "Garage door left open",
      state: "failing",
      alarm_offline: [{ entity_id: "cover.garage_door", name: "Garage door", since: null, last: "closed", reading: { kind: "state", state: "closed", domain: "cover" } }],
    };
    const time = () => null;
    expect(heldLine(w, cantCheckStrings("lt"), time, heldWordFor(hassIn("lt"), "lt"))).toBe(`Paskutinį kartą: uždaryta · ${cantCheckStrings("lt").heldOffline(1)}`);
    expect(heldLine(w, cantCheckStrings("lt"), time)).toBe(`Paskutinį kartą: closed · ${cantCheckStrings("lt").heldOffline(1)}`);
    const old = { ...w, alarm_offline: [{ entity_id: "cover.garage_door", name: "Garage door", last: "closed" }] };
    expect(heldLine(old, cantCheckStrings("lt"), time, heldWordFor(hassIn("lt"), "lt"))).toBe(`Paskutinį kartą: closed · ${cantCheckStrings("lt").heldOffline(1)}`);
  });

  it("not seen yet: the integration's sentence in the user's language, five names then how many more", () => {
    const w = { pending: "not_seen_yet", pending_sensors: ["Freezer thermometer"] };
    expect(notSeenYet(w, "lt")).toBe("Šiuo metu nėra Home Assistant (1): Freezer thermometer");
    expect(notSeenYet(w, "en")).toBe("Not in Home Assistant right now (1): Freezer thermometer");
    expect(notSeenYet(w, "de")).toBe("Gerade nicht in Home Assistant (1): Freezer thermometer");
    const seven = ["A", "B", "C", "D", "E", "F", "G"];
    expect(notSeenYet({ pending: "not_seen_yet", pending_sensors: seven }, "lt")).toBe("Šiuo metu nėra Home Assistant (7): A, B, C, D, E ir dar 2");
    expect(joinNames(seven, "en")).toBe("A, B, C, D, E and 2 more");
    expect(notSeenYet({ pending: "not_seen_yet", pending_sensors: [] }, "lt")).toBeNull();
    expect(notSeenYet({ pending: "sensors_unavailable", pending_sensors: ["A"] }, "lt")).toBeNull();
    // The watch's dialog says it the same way; without the names, Home Assistant's sentence.
    const g = goneStrings("lt");
    expect(pendingSentence({ ...w, reason: "Not in Home Assistant right now (1): Freezer thermometer" }, "Freezer", g, undefined, 0, "lt")).toBe("Šiuo metu nėra Home Assistant (1): Freezer thermometer");
    expect(pendingSentence({ pending: "not_seen_yet", reason: "Not in Home Assistant right now (1): X" }, "Freezer", g, undefined, 0, "lt")).toBe("Not in Home Assistant right now (1): X");
  });
});

describe("QA batch 8: words for what a value is", () => {
  it("an info incident is called what it is, in every language", async () => {
    const { LANGS } = await import("../src/i18n");
    for (const lang of LANGS) {
      const t = strings(lang);
      expect(t.severityInfo.trim().length, lang).toBeGreaterThan(2);
      expect(t.severityInfo, lang).not.toBe(t.severityWarning);
    }
    expect(strings("de").severityInfo).toBe("Hinweis");
    expect(strings("lt").severityInfo).toBe("Informacija");
  });

  it("a battery's time says what it is where the column header is hidden", async () => {
    const { BATTERY_LANGS, batteryStrings } = await import("../src/batteries");
    for (const lang of BATTERY_LANGS) {
      const said = batteryStrings(lang).changedAt("15:16");
      expect(said, lang).toContain("15:16");
      expect(said, lang).toMatch(/\p{L}{4}/u);
    }
    expect(batteryStrings("en").changedAt("15:16")).toBe("Last changed 15:16");
    expect(batteryStrings("lt").changedAt("11:34")).toBe("Pasikeitė 11:34");
  });

  it("German says Datenträger for a disk everywhere (QA batch 8: one term)", async () => {
    const { hostStrings } = await import("../src/host-i18n");
    expect(strings("de").disk).toBe("Datenträger");
    expect(hostStrings("de").disk).toBe("Datenträger");
    expect(strings("de").autoDisk(90)).toContain("Datenträger");
  });
});
