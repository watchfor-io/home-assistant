import { describe, expect, it } from "vitest";
import { entryStateText, entryTarget } from "../src/entry-row";
import { importedBlueprint } from "../src/extras";
import { capitalize, clockTime } from "../src/format";
import { repairsPath } from "../src/gone";
import { goneStrings } from "../src/gone-i18n";
import { detailSummary, watchDetails, type DetailItem } from "../src/groups";
import { type Lang, strings } from "../src/i18n";
import { entryChoices, entryLabel, ignoreChoices, ignoreContext, lineKey } from "../src/ignore";
import { PENDING_CODES, pendingSentence, pendingShort, pendingTileNote, watchStateWord } from "../src/pending";
import { systemRows, watchSettingsSection } from "../src/settings";
import { silencedButton } from "../src/silenced";
import type { WfWatch } from "../src/types";

const LANGS: Lang[] = ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"];
/** "Unknown" in every language the card speaks: none of these may ever be a label. */
const UNKNOWN = /^(unknown|nežinoma|unbekannt|onbekend|inconnu|nieznany|desconocido|desconhecido)$/i;

const watch = (extra: Partial<WfWatch> = {}): WfWatch => ({ id: "system_health", name: "System health", state: "unknown", ...extra });

describe("never a bare Unknown (0.6.5)", () => {
  it("no state label in any language is the word Unknown", () => {
    for (const lang of LANGS) {
      const t = strings(lang);
      const g = goneStrings(lang);
      for (const dict of [t.watchState, t.status, t.hostStatus, g.pendShort]) {
        for (const [key, value] of Object.entries(dict)) expect(UNKNOWN.test(value.trim()), `${lang} ${key}: ${value}`).toBe(false);
      }
    }
  });

  it("a watch without a verdict says why, in every language and for every reason", () => {
    for (const lang of LANGS) {
      const t = strings(lang);
      const g = goneStrings(lang);
      for (const pending of [...PENDING_CODES, null, "something-new"]) {
        const word = watchStateWord(watch({ pending }), "unknown", t, g);
        expect(word, `${lang} ${pending}`).toBeTruthy();
        expect(UNKNOWN.test(word)).toBe(false);
      }
      // An unexpected state from an older integration reads as checking too.
      expect(UNKNOWN.test(watchStateWord(watch(), "weird", t, g))).toBe(false);
    }
  });

  it("says Checking, Waiting for first check, Waiting for a sensor", () => {
    const t = strings("en");
    const g = goneStrings("en");
    expect(pendingShort(watch({ pending: "starting" }), g, t)).toBe("Checking");
    expect(pendingShort(watch({ pending: "first_check" }), g, t)).toBe("Waiting for first check");
    expect(pendingShort(watch({ waiting: true, pending: "waiting_for_sensor" }), g, t)).toBe("Waiting for a sensor");
    expect(pendingShort(watch(), g, t)).toBe("Checking");
    expect(watchStateWord(watch({ state: "ok" }), "ok", t, g)).toBe("OK");
  });

  it("the start grace: the sentence and the tile name the time in the user's format", () => {
    const g = goneStrings("en");
    const now = new Date(2026, 11, 18, 19, 37).getTime();
    const until = new Date(2026, 11, 18, 19, 42).toISOString();
    const w = watch({ pending: "starting", pending_until: until });
    const locale = { language: "en", time_format: "24" } as const;
    expect(pendingSentence(w, "System health", g, locale, now)).toBe(
      "Home Assistant just started. System health is judged from 19:42, so a restart can't raise a false alarm.",
    );
    // QA: "checks again at 19:42" (never "from 19:42").
    expect(pendingTileNote(w, "System health", g, locale, now)).toBe("System health: checks again at 19:42");
    expect(pendingSentence(watch({ pending: "starting" }), "System health", g, locale, now)).toBe(
      "Home Assistant is still starting. System health is judged 5 minutes after it has started.",
    );
    expect(pendingSentence(watch({ pending: "first_check" }), "Backups", g, locale, now)).toBe("Waiting for the first check (runs every minute).");
    expect(pendingSentence(watch({ pending: "sensors_unavailable", reason: "The sensor Bathroom leak is unavailable" }), "Leak", g, locale, now)).toBe(
      "The sensor Bathroom leak is unavailable",
    );
    expect(pendingTileNote(watch({ pending: "first_check" }), "Backups", g, locale, now)).toBeNull();
  });

  it("clock times: today without a date, other days with one; 12-hour when asked", () => {
    const now = new Date(2026, 11, 18, 10, 0).getTime();
    expect(clockTime(new Date(2026, 11, 18, 19, 42).getTime(), { language: "en", time_format: "24" }, now)).toBe("19:42");
    expect(clockTime(new Date(2026, 11, 18, 19, 42).getTime(), { language: "en", time_format: "12" }, now)).toMatch(/(?<!\d)7:42\s?PM/); // 0.7.3: as Home Assistant writes it, never "07:42 PM"
    expect(clockTime(new Date(2026, 11, 19, 7, 5).getTime(), { language: "en", time_format: "24" }, now)).toMatch(/Dec 19.*07:05/);
    expect(clockTime(null, undefined, now)).toBeNull();
    expect(capitalize("checking after restart")).toBe("Checking after restart");
    expect(capitalize("")).toBe("");
  });
});

describe("a failing integration (0.6.5)", () => {
  const g = goneStrings("en");
  const hue: DetailItem = {
    kind: "integration",
    name: "Philips Hue",
    sinceMs: null,
    value: null,
    entityId: null,
    deviceId: null,
    integration: "hue",
    entryId: "ent-hue",
    title: "Hue Bridge",
    entryState: "setup_error",
    detail: "Error communicating with the bridge",
    deviceIds: ["dev-hue"],
  };

  it("Open device: its one device, else the integration with this entry picked", () => {
    expect(entryTarget(hue)).toEqual({ path: "/config/devices/device/dev-hue", device: true });
    expect(entryTarget({ ...hue, deviceIds: [] })).toEqual({ path: "/config/integrations/integration/hue#config_entry=ent-hue", device: false });
    expect(entryTarget({ ...hue, deviceIds: ["a", "b"] })?.path).toBe("/config/integrations/integration/hue#config_entry=ent-hue");
    expect(entryTarget({ ...hue, deviceIds: [], integration: null })).toBeNull();
  });

  it("names it title · integration, without repeating", () => {
    expect(entryLabel(hue)).toBe("Hue Bridge · Philips Hue");
    expect(entryLabel({ name: "Shelly · Kitchen plug", title: "Kitchen plug" })).toBe("Shelly · Kitchen plug");
    expect(entryLabel({ name: "Philips Hue", title: null })).toBe("Philips Hue");
  });

  it("says what is wrong in plain words, never Home Assistant's state names", () => {
    expect(entryStateText("setup_error", g)).toBe("Failed to set up — it won't retry by itself.");
    expect(entryStateText("unreachable", g)).toMatch(/^Can't connect — the device seems off/);
    expect(entryStateText("reauth", g)).toBe("Needs you to sign in again.");
    expect(entryStateText("whatever", g)).toBe(entryStateText("setup_error", g));
    for (const lang of LANGS) {
      for (const text of Object.values(goneStrings(lang).entryState)) expect(text).not.toMatch(/setup_retry|setup_error|config entry/i);
    }
  });

  it("Ignore: until it's back, 24 hours, for good — in any watch, admins only", () => {
    const t = strings("en");
    const choices = entryChoices(hue, g);
    expect(choices.map((c) => [c.label, c.changes])).toEqual([
      ["Until it's back", { snooze_config_entry: "ent-hue" }],
      ["For 24 hours", { snooze_config_entry: "ent-hue", snooze_hours: 24 }],
      ["For good", { exclude_config_entry: "ent-hue" }],
    ]);
    expect(choices[0]!.done).toBe("Hue Bridge · Philips Hue — ignored until it's back");
    // System health isn't device health, and it still offers them.
    expect(ignoreChoices(hue, ignoreContext({ id: "system_health" }, true), t, g)).toHaveLength(3);
    expect(ignoreChoices(hue, ignoreContext({ id: "system_health" }, false), t, g)).toHaveLength(0);
    expect(lineKey(hue)).toBe("c:ent-hue");
  });

  it("Device health: one it can't reach counts as a device offline", () => {
    const t = strings("en");
    const d = watchDetails(
      watch({
        id: "device_health",
        state: "failing",
        items: [{ kind: "integration", name: "Shelly · Kitchen plug", entry_id: "ent-shelly", title: "Kitchen plug", entry_state: "unreachable", device_ids: ["dev-shelly"] }],
      }),
      Date.now(),
    )!;
    expect(d.items[0]!.entryId).toBe("ent-shelly");
    expect(detailSummary(d, t)).toBe(t.detailCount("offline", 1));
  });
});

describe("links and settings (0.6.5)", () => {
  it("Edit this watch: built-in checks here, your own in Configure, nothing for Home Assistant online", () => {
    expect(watchSettingsSection("system_health")).toBe("system_health");
    expect(watchSettingsSection("device_health")).toBe("device_health");
    expect(watchSettingsSection("zigbee")).toBe("device_health");
    expect(watchSettingsSection("alive")).toBeNull();
    expect(watchSettingsSection("watch_3")).toBe("ha");
    expect(watchSettingsSection("backups")).toBe("ha");
  });

  it("System health's left-out integrations: for good or until back, each with its way back", () => {
    const rows = systemRows(
      { update_days: 7, integration_grace_minutes: 10, ignored: [{ id: "a", name: "Sonos", until: null }, { id: "b", name: "Tado", until: "until_loaded" }, { id: "c", name: "Hue", until: "2026-12-19T10:00:00Z" }] },
      strings("en"),
      goneStrings("en"),
      () => "Dec 19, 10:00",
    );
    expect(rows.map((r) => [r.name, r.reason, r.action, r.changes])).toEqual([
      ["Sonos", "excluded by you", "Count it again", { include_config_entry: "a" }],
      ["Tado", "until it's back", "Stop ignoring", { unsnooze_config_entry: "b" }],
      ["Hue", "until Dec 19, 10:00", "Stop ignoring", { unsnooze_config_entry: "c" }],
    ]);
  });

  it("Ignored & paused: integration rows have their buttons", () => {
    expect(silencedButton("include_config_entry")).toBe("countAgain");
    expect(silencedButton("unsnooze_config_entry")).toBe("stopIgnoring");
  });

  it("the automation tip finds our blueprint once imported", () => {
    const list = {
      "homeassistant/motion_light.yaml": { metadata: { source_url: "https://github.com/home-assistant/core/x.yaml" } },
      "watchfor-io/flash_lights.yaml": { metadata: { source_url: "https://github.com/watchfor-io/home-assistant/blob/main/blueprints/automation/watchfor/flash_lights.yaml" } },
    };
    expect(importedBlueprint(list, "flash_lights")).toBe("watchfor-io/flash_lights.yaml");
    // 0.6.7: imported from a release tag, it is still ours.
    const pinned = { "watchfor-io/announce_incidents.yaml": { metadata: { source_url: "https://github.com/watchfor-io/home-assistant/blob/v0.6.7/blueprints/automation/watchfor/announce_incidents.yaml" } } };
    expect(importedBlueprint(pinned, "announce_incidents")).toBe("watchfor-io/announce_incidents.yaml");
    expect(importedBlueprint(list, "announce_incidents")).toBeNull();
    expect(importedBlueprint({ "someone/flash_lights.yaml": { metadata: { source_url: "https://example.com/flash_lights.yaml" } } }, "flash_lights")).toBeNull();
    expect(importedBlueprint(null, "flash_lights")).toBeNull();
  });

  it("Repairs: the watch's own repair when it is a Home Assistant page, else the list", () => {
    expect(repairsPath({ fix_url: "/config/repairs" })).toBe("/config/repairs");
    expect(repairsPath({ fix_url: "https://my.home-assistant.io/redirect/repairs/" })).toBe("/config/repairs");
    expect(repairsPath({})).toBe("/config/repairs");
  });

});
