import { describe, expect, it } from "vitest";
import { collectItems } from "../src/model";
import type { StatusPayload, WfWatch } from "../src/types";
import { foundText, presetName, suggestionName, watchDisplayName } from "../src/watch-names";

const LANGS = ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"];
const PRESETS = ["alive", "backups", "device_health", "system_health", "zigbee"];
const KINDS = ["leak", "smoke", "freezer", "fridge", "doors", "garage", "problem"];

// As Home Assistant sends them with its language set to English (heartbeats.py: id = the key, kind preset/custom).
const EN_SERVER: WfWatch[] = [
  { id: "alive", name: "Home Assistant online", kind: "preset" },
  { id: "backups", name: "Backups", kind: "preset" },
  { id: "device_health", name: "Device health", kind: "preset" },
  { id: "system_health", name: "System health", kind: "preset" },
  { id: "zigbee", name: "Zigbee coordinator", kind: "preset" },
  { id: "water", name: "Water leak", kind: "custom" },
  { id: "w2", name: "Freezer too warm", kind: "custom" },
  { id: "w3", name: "Upstairs smoke alarm", kind: "custom" },
];

describe("watch names in the user's language (0.7.1 QA)", () => {
  it("every built-in check and suggested watch has a name in all 9 languages", () => {
    for (const lang of LANGS) {
      for (const key of PRESETS) expect(presetName(key, lang)?.trim().length, `${lang} ${key}`).toBeGreaterThan(3);
      for (const kind of KINDS) {
        expect(suggestionName(kind, lang)?.trim().length, `${lang} ${kind}`).toBeGreaterThan(3);
        expect(foundText(kind, 3, lang), `${lang} ${kind}`).toMatch(/3/);
      }
    }
    expect(presetName("nope", "lt")).toBeNull();
    expect(suggestionName("nope", "lt")).toBeNull();
    expect(foundText("nope", 1, "lt")).toBeNull();
  });

  it.each([
    ["lt", ["Home Assistant veikia", "Atsarginės kopijos", "Prietaisų būklė", "Sistemos būklė", "Zigbee koordinatorius", "Vandens nuotėkis", "Šaldiklis per šiltas"]],
    ["de", ["Home Assistant online", "Backups", "Gerätezustand", "Systemzustand", "Zigbee-Koordinator", "Wasserleck", "Gefrierschrank zu warm"]],
    ["en", ["Home Assistant online", "Backups", "Device health", "System health", "Zigbee coordinator", "Water leak", "Freezer too warm"]],
  ])("server in English, user in %s: the defaults in the user's language, a typed name as typed", (lang, want) => {
    expect(EN_SERVER.map((w) => watchDisplayName(w, lang))).toEqual([...want, "Upstairs smoke alarm"]);
  });

  it("a stored default from any language is the user's language now", () => {
    expect(watchDisplayName({ id: "w", name: "Wasserleck", kind: "custom" }, "lt")).toBe("Vandens nuotėkis");
    expect(watchDisplayName({ id: "w", name: " Vandens nuotėkis ", kind: "custom" }, "en")).toBe("Water leak");
    expect(watchDisplayName({ id: "device_health", name: "Prietaisų būklė", kind: "preset" }, "de")).toBe("Gerätezustand");
  });

  it("a name the person typed stays as typed, also on a built-in check's key", () => {
    expect(watchDisplayName({ id: "backups", name: "NAS backups", kind: "preset" }, "lt")).toBe("NAS backups");
    expect(watchDisplayName({ id: "backups", name: "Backups", kind: "custom" }, "lt")).toBe("Backups");
    expect(watchDisplayName({ id: "w", name: "Device health", kind: "custom" }, "lt")).toBe("Device health");
    expect(watchDisplayName({ id: "x", name: "", kind: "custom" }, "lt")).toBe("x");
  });

  it("an older integration without a kind: a built-in key is still a built-in check", () => {
    expect(watchDisplayName({ id: "system_health", name: "System health" }, "lt")).toBe("Sistemos būklė");
    expect(watchDisplayName({ id: "system_health", name: "" }, "lt")).toBe("Sistemos būklė");
    expect(watchDisplayName({ id: "w9", name: "Garage battery", kind: null }, "lt")).toBe("Garage battery");
  });

  it("languages: a region falls back to its language, an unknown one to English (like the host tile)", () => {
    expect(watchDisplayName({ id: "backups", name: "Backups", kind: "preset" }, "pt-BR")).toBe("Backups");
    expect(watchDisplayName({ id: "backups", name: "Backups", kind: "preset" }, "pt")).toBe("Cópias de segurança");
    expect(watchDisplayName({ id: "backups", name: "Backups", kind: "preset" }, "de-AT")).toBe("Backups");
    expect(watchDisplayName({ id: "device_health", name: "Device health", kind: "preset" }, "de-AT")).toBe("Gerätezustand");
    expect(watchDisplayName({ id: "device_health", name: "Prietaisų būklė", kind: "preset" }, "it")).toBe("Device health");
    expect(watchDisplayName({ id: "device_health", name: "Device health", kind: "preset" }, undefined)).toBe("Device health");
  });

  it("the items: named in the user's language when it is given, as sent when not", () => {
    const payload = { entries: [{ entry_id: "e", watches: EN_SERVER.map((w) => ({ ...w, state: "ok" })) }] } as unknown as StatusPayload;
    const opts = { show: ["watches" as const], tags: [], monitorTypes: [], statusFilter: "all" as const };
    expect(collectItems(payload, { ...opts, language: "lt" }).map((i) => i.name)).toContain("Prietaisų būklė");
    expect(collectItems(payload, { ...opts, language: "lt" }).map((i) => i.name)).toContain("Upstairs smoke alarm");
    expect(collectItems(payload, opts).map((i) => i.name)).toContain("Device health");
  });
});
