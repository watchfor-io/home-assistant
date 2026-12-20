import { describe, expect, it } from "vitest";
import { goneStrings } from "../src/gone-i18n";
import { watchDetails } from "../src/groups";
import { strings } from "../src/i18n";
import { appPage, ignoreChoices, ignoreContext, lineKey } from "../src/ignore";
import type { WfWatch, WfWatchItem } from "../src/types";

// 0.7.2's P1 on a real Home Assistant: an app whose slug has a dot.
const PARADOX = "e92a3241_paradox_alarm_interface_3.x";
const app: WfWatchItem = {
  kind: "addon_stopped",
  name: "Paradox Alarm Interface",
  state: "Stopped",
  detail: "It should start at boot — start it in Settings › Apps",
  icon: "mdi:puzzle-remove-outline",
  key: PARADOX,
};
const system: WfWatch = { id: "system_health", name: "System health", state: "failing", problems: 1, items: [app] };

describe("0.7.3: an app slug with a dot", () => {
  it("keeps its slug whole: the row, its identity, both Ignore choices", () => {
    const d = watchDetails(system, Date.parse("2026-12-20T21:00:00Z"))!;
    const row = d.items[0]!;
    expect(row.key).toBe(PARADOX);
    expect(lineKey({ name: row.name, deviceId: null, entityId: null, entryId: null, key: row.key })).toBe(`k:${PARADOX}`);
    const choices = ignoreChoices(row, ignoreContext({ id: "system_health" }, true), strings("en"), goneStrings("en"));
    expect(choices.map((c) => c.changes)).toEqual([{ snooze_addon: PARADOX }, { ignore_addon: PARADOX }]);
  });

  it("opens its own page, one path segment", () => {
    expect(appPage(PARADOX)).toBe("/config/app/e92a3241_paradox_alarm_interface_3.x/info");
    expect(appPage("core_mosquitto")).toBe("/config/app/core_mosquitto/info");
    // Never a second segment, whatever comes.
    expect(appPage("a/b")).toBe("/config/app/a%2Fb/info");
  });
});
