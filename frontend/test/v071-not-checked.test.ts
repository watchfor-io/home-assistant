import { describe, expect, it } from "vitest";
import { goneStrings } from "../src/gone-i18n";
import { strings } from "../src/i18n";
import { summarize, watchItem, type Item, type WatchItem } from "../src/model";
import { checkingCount, homeHealth, watchChecking } from "../src/overview";
import { checkingWord, notChecked, PENDING_CODES, pendingSentence, pendingShort, stillChecking, watchStateWord } from "../src/pending";
import { healthTone, watchesToLook } from "../src/section-tone";
import type { WfWatch } from "../src/types";

/*
 * 0.7.1 QA batch 10: Device health while a Zigbee bridge is away. Within the bridge's 2-minute grace it reads
 * "Checking" (`zigbee_waiting`: a blip, Zigbee2MQTT restarting); after it, grey "Not checked" (`zigbee_away`, the
 * card only: WatchFor is told "zigbee_waiting"), never "OK" nor "Checking", with the integration's sentence ("While
 * Zigbee2MQTT Bridge is offline, devices not checked: 5"). Home health, the hero and the status card stay grey (never
 * green, never "All good") and say "Not checked" when that is all they wait on.
 */
const NOW = Date.parse("2026-12-19T20:00:00Z");
const NOTE = "While Zigbee2MQTT Bridge is offline, devices not checked: 5";
const LANGS = ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"];
const device = (pending: string, extra: Partial<WfWatch> = {}): WfWatch => ({
  id: "device_health",
  name: "Device health",
  state: "unknown",
  pending,
  reason: NOTE,
  ...extra,
});
const ok = (id: string): Item => watchItem("e", { id, name: id, state: "ok" });
const item = (w: WfWatch): Item => watchItem("e", w);
const tone = (items: Item[]) => healthTone(homeHealth(items, { now: NOW }), { look: watchesToLook(items) });
const headline = (items: Item[], lang: string) =>
  summarize(items, undefined, { tagsOrTypesFiltered: false, checking: (i: WatchItem) => watchChecking(i, NOW) }, strings(lang), lang, lang).headline;

describe("QA batch 10: a Zigbee bridge away past its grace reads \"Not checked\"", () => {
  it("is a reason the card knows, with its own word in every language", () => {
    expect(PENDING_CODES).toContain("zigbee_away");
    for (const lang of LANGS) {
      const g = goneStrings(lang);
      const t = strings(lang);
      const word = g.pendShort.zigbee_away;
      expect(word, lang).toBeTruthy();
      // Never "Checking" (the grace's word) nor "OK".
      expect(word, lang).not.toBe(g.pendShort.zigbee_waiting);
      expect(word, lang).not.toBe(t.watchState.unknown);
      expect(word, lang).not.toBe(t.watchState.ok);
    }
  });

  it("EN, LT, DE: the watch's word", () => {
    const words: Record<string, string> = { en: "Not checked", lt: "Netikrinama", de: "Nicht geprüft" };
    for (const [lang, word] of Object.entries(words)) {
      const g = goneStrings(lang);
      const t = strings(lang);
      expect(watchStateWord(device("zigbee_away"), "unknown", t, g)).toBe(word);
      expect(pendingShort(device("zigbee_away"), g, t)).toBe(word);
      // Within the grace it is still checking.
      expect(watchStateWord(device("zigbee_waiting"), "unknown", t, g)).toBe(t.watchState.unknown);
    }
  });

  it("its dialog says the integration's sentence", () => {
    expect(pendingSentence(device("zigbee_away"), "Device health", goneStrings("en"))).toBe(NOTE);
  });

  it("grey: Home health never green while it isn't checked", () => {
    expect(notChecked(device("zigbee_away"))).toBe(true);
    expect(notChecked(device("zigbee_waiting"))).toBe(false);
    expect(stillChecking(device("zigbee_away"))).toBe(true);
    const items = [ok("a"), ok("b"), item(device("zigbee_away"))];
    expect(tone(items)).toBe("neutral");
    expect(checkingCount(homeHealth(items, { now: NOW }))).toBe(1);
    // Back: green again.
    expect(tone([ok("a"), ok("b"), ok("device_health")])).toBe("success");
  });

  it("the headline (status card, hero): \"Not checked\", never \"All good\" nor \"Checking\"", () => {
    const items = [ok("a"), item(device("zigbee_away"))];
    expect(headline(items, "en")).toBe("Not checked");
    expect(headline(items, "lt")).toBe("Netikrinama");
    expect(headline(items, "de")).toBe("Nicht geprüft");
    expect(headline(items, "en")).not.toBe(strings("en").allGood);
    // Within the grace, or beside a watch that is checking: "Checking".
    expect(headline([ok("a"), item(device("zigbee_waiting"))], "en")).toBe("Checking");
    expect(headline([item(device("zigbee_away")), item({ id: "x", name: "X", state: "unknown", pending: "starting" })], "en")).toBe("Checking");
  });

  it("the word for what Home health waits on", () => {
    const t = strings("en");
    const g = goneStrings("en");
    expect(checkingWord([device("zigbee_away")], t, g)).toBe("Not checked");
    // The host's first reading is checking too; nothing at all: "Checking".
    expect(checkingWord([device("zigbee_away")], t, g, true)).toBe("Checking");
    expect(checkingWord([], t, g)).toBe("Checking");
    expect(checkingWord([device("zigbee_away", { waiting: true })], t, g)).toBe("Checking");
  });
});
