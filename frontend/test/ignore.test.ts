import { afterEach, describe, expect, it, vi } from "vitest";
import type { DetailItem } from "../src/groups";
import { strings } from "../src/i18n";
import { addGhost, batteryStep, dropGhost, ghostFor, ghostsOf, ignoreChoices, ignoreContext, isGhost, lineKey, onGhosts, resetGhosts, stoppedCheckingText, UNDO_MS, withGhosts } from "../src/ignore";

const t = strings("en");
const item = (o: Partial<DetailItem>): DetailItem => ({ kind: "offline", name: "Plug", sinceMs: null, value: null, entityId: "switch.plug", deviceId: "dev-plug", ...o });
const ctx = (o: Partial<ReturnType<typeof ignoreContext>> = {}) => ({ admin: true, health: true, threshold: 20, integrations: { zha: { name: "Zigbee Home Automation", devices: 12 }, dlna_dmr: { name: "DLNA", devices: 1 } }, ...o });
const ids = (x: DetailItem, c = ctx()) => ignoreChoices(x, c, t).map((ch) => ch.id);

describe("Ignore: what the menu offers", () => {
  it("only admins, only device health, never a group row", () => {
    expect(ids(item({}), ctx({ admin: false }))).toEqual([]);
    expect(ids(item({}), ctx({ health: false }))).toEqual([]);
    expect(ids(item({ members: [item({})] }))).toEqual([]);
    expect(ids(item({ kind: "update" }))).toEqual([]);
  });

  it("an offline device: stop, until back online, all of its integration when it has more", () => {
    expect(ids(item({ integration: "zha" }))).toEqual(["device", "snooze", "integration"]);
    const all = ignoreChoices(item({ integration: "zha" }), ctx(), t).find((c) => c.id === "integration")!;
    expect(all.label).toBe("Stop checking all Zigbee Home Automation devices");
    expect(all.changes).toEqual({ exclude_device_integration: "zha" });
    // The only device of its integration: no "all".
    expect(ids(item({ integration: "dlna_dmr" }))).toEqual(["device", "snooze"]);
    // Without a device: the entity, and no snooze.
    const entityOnly = ignoreChoices(item({ deviceId: null }), ctx(), t);
    expect(entityOnly.map((c) => c.id)).toEqual(["device"]);
    expect(entityOnly[0]!.changes).toEqual({ exclude_entity: "switch.plug" });
    expect(ids(item({ deviceId: null, entityId: null }))).toEqual([]);
  });

  it("a TV that is probably switched off leads with TVs and speakers, then only this TV", () => {
    const choices = ignoreChoices(item({ name: "Samsung TV", hint: "tv", integration: "dlna_dmr" }), ctx(), t);
    expect(choices.map((c) => c.id)).toEqual(["media", "only", "snooze"]);
    expect(choices[0]!.changes).toEqual({ ignore_media_devices: true });
    expect(choices[1]!.label).toBe("Only this TV");
    expect(choices[1]!.done).toBe("Samsung TV — not checked any more");
    expect(ignoreChoices(item({ hint: "speaker" }), ctx(), t)[1]!.label).toBe("Only this speaker");
    expect(ids(item({ hint: "fridge" }))).toEqual(["device", "snooze", "integration"].slice(0, 2));
  });

  it("a low battery: a lower threshold when it helps, until replaced, stop", () => {
    const low = item({ kind: "battery", name: "Mi 10", num: 12, threshold: 20, entityId: "sensor.mi_10_battery" });
    const choices = ignoreChoices(low, ctx(), t);
    expect(choices.map((c) => c.id)).toEqual(["below", "replaced", "battery"]);
    expect(choices[0]).toMatchObject({ label: "Alert only below 10 %", sub: "Applies to all batteries", changes: { battery_threshold: 10 } });
    expect(choices[1]!.changes).toEqual({ snooze_battery: "sensor.mi_10_battery" });
    expect(choices[2]!.changes).toEqual({ exclude_entity: "sensor.mi_10_battery" });
    expect(choices[2]!.done).toBe("Mi 10's battery — not checked any more");
    // 1 %: no step below it.
    expect(ids({ ...low, num: 1 })).toEqual(["replaced", "battery"]);
    expect(ids({ ...low, entityId: null })).toEqual([]);
  });

  it("battery steps: the largest standard step below the level, only when lower than the threshold", () => {
    expect(batteryStep(12, 20)).toBe(10);
    expect(batteryStep(26, 30)).toBe(25);
    expect(batteryStep(15, 20)).toBe(10);
    expect(batteryStep(16, 15)).toBe(null); // 15 is not lower than 15
    expect(batteryStep(4, 20)).toBe(null);
    expect(batteryStep(null, 20)).toBe(null);
    expect(batteryStep(Number.NaN, 20)).toBe(null);
    expect(batteryStep(80, 20)).toBe(null); // 30 is not lower than 20
  });

  it("the context comes from the watch", () => {
    expect(ignoreContext({ id: "device_health", battery_threshold: 15, integrations: { a: { name: "A", devices: 2 } } }, true)).toEqual({ admin: true, health: true, threshold: 15, integrations: { a: { name: "A", devices: 2 } } });
    expect(ignoreContext({ id: "backups" }, true)).toMatchObject({ health: false, threshold: 20, integrations: {} });
  });
});

describe("Ignore: the line turns into its Undo, then leaves", () => {
  afterEach(() => {
    resetGhosts();
    vi.useRealTimers();
  });

  it("stays in place, offers Undo for a few seconds, then slides away", () => {
    vi.useFakeTimers();
    const seen: number[] = [];
    const off = onGhosts(() => seen.push(ghostsOf("w").length));
    addGhost({ watchKey: "w", line: lineKey(item({})), entryId: "e", text: "Plug — not checked any more", undo: { restore: {} }, index: 1 });
    expect(ghostFor("w", "d:dev-plug")?.leaving).toBe(false);
    expect(isGhost(ghostFor("w", "d:dev-plug"))).toBe(true);
    expect(isGhost({ name: "x" })).toBe(false);
    // The item left the report: its ghost keeps its place.
    const rows = withGhosts([item({ name: "A", deviceId: "a" }), item({ name: "B", deviceId: "b" })], ghostsOf("w"), lineKey);
    expect(rows.map((r) => (isGhost(r) ? "ghost" : r.name))).toEqual(["A", "ghost", "B"]);
    // Still listed: no second row.
    expect(withGhosts([item({})], ghostsOf("w"), lineKey)).toHaveLength(1);
    vi.advanceTimersByTime(UNDO_MS);
    expect(ghostFor("w", "d:dev-plug")?.leaving).toBe(true);
    vi.advanceTimersByTime(400);
    expect(ghostFor("w", "d:dev-plug")).toBeUndefined();
    expect(seen.length).toBeGreaterThanOrEqual(3);
    off();
    addGhost({ watchKey: "w", line: "e:x", entryId: null, text: "x", undo: null, index: 0 });
    dropGhost("w", "e:x");
    dropGhost("w", "e:x");
    expect(lineKey({ deviceId: null, entityId: null, name: "N" })).toBe("n:N");
  });
});

describe("Stop checking a battery leaves only the battery (0.3.1 bug)", () => {
  it("battery → its entity, never the whole device", async () => {
    const { stopCheckingChanges } = await import("../src/ignore");
    expect(stopCheckingChanges({ kind: "battery", deviceId: "dev-mi10", entityId: "sensor.mi_10_battery" })).toEqual({ exclude_entity: "sensor.mi_10_battery" });
    expect(stopCheckingChanges({ kind: "battery", deviceId: "dev-mi10", entityId: null })).toBeNull();
    expect(stopCheckingChanges({ kind: "offline", deviceId: "dev-tv", entityId: "media_player.tv" })).toEqual({ exclude_device: "dev-tv" });
    expect(stopCheckingChanges({ kind: "offline", deviceId: null, entityId: "switch.x" })).toEqual({ exclude_entity: "switch.x" });
  });
});

describe("Undo after a later change", () => {
  it("says so when a setting changed since (and nothing else)", async () => {
    const { undoGhost } = await import("../src/ignore");
    const events: { detail?: { message?: string } }[] = [];
    const node = { dispatchEvent: (e: { detail?: { message?: string } }) => events.push(e) } as unknown as HTMLElement;
    const ghost = { watchKey: "w", line: "x", entryId: "e", text: "t", undo: { restore_if: {} }, leaving: false, index: 0 };
    await undoGhost(node, { callWS: async () => ({ changed: [], skipped: ["battery_threshold"] }) } as never, ghost, t);
    expect(events.map((e) => e.detail?.message)).toEqual([t.undoSkipped]);
    events.length = 0;
    await undoGhost(node, { callWS: async () => ({ changed: ["exclude_devices"], skipped: [] }) } as never, ghost, t);
    expect(events).toEqual([]);
  });
});

describe("Stop checking: the toast says what stopped", () => {
  it("a battery line: only its battery", () => {
    expect(stoppedCheckingText({ kind: "battery", name: "Mi 10" }, strings("en"))).toBe("Mi 10's battery is no longer checked — WatchFor reloads");
    // French elides "de" before a vowel ("d'iPhone").
    expect(stoppedCheckingText({ kind: "battery", name: "iPhone de Marie" }, strings("fr"))).toMatch(/^Batterie d'iPhone de Marie/);
    expect(stoppedCheckingText({ kind: "battery", name: "Mi 10" }, strings("fr"))).toMatch(/^Batterie de Mi 10/);
  });
  it("an offline device line: the device", () => {
    expect(stoppedCheckingText({ kind: "offline", name: "Kitchen plug" }, strings("en"))).toBe("Kitchen plug is no longer checked — WatchFor reloads");
  });
});

describe("Settings: the TVs-and-speakers box (0.3.3: on unless turned off)", () => {
  it("starts as the integration says, hidden for an older one", async () => {
    const { settingsDraft } = await import("../src/settings");
    const payload = (media?: boolean) => ({
      entry_id: "e",
      device_health: { integrations: [], devices: [], batteries: [], battery_threshold: 20, excluded_devices: [], excluded_entities: [], ...(media === undefined ? {} : { ignore_media: media }) },
      monitors: { scope: "all" as const, tags: [], show_hosts: true },
    });
    expect(settingsDraft(payload(true)).media).toBe(true);
    expect(settingsDraft(payload(false)).media).toBe(false);
    expect(settingsDraft(payload()).media).toBeNull();
  });
});

describe("Not counted lines (0.3.3)", () => {
  it("are listed apart from the problems", async () => {
    const { quietItems, watchDetails } = await import("../src/groups");
    const w = {
      id: "device_health",
      name: "Device health",
      state: "ok",
      items: [{ kind: "offline", name: "Samsung TV", quiet: true, hint: "tv", device_id: "dev-tv", entity_id: "media_player.tv" }],
    };
    expect(watchDetails(w as never, Date.now())).toBeNull();
    expect(quietItems(w as never)).toMatchObject([{ name: "Samsung TV", hint: "tv", deviceId: "dev-tv" }]);
    const failing = { ...w, state: "failing", items: [...w.items, { kind: "offline", name: "Plug" }] };
    expect(watchDetails(failing as never, Date.now())!.items.map((x) => x.name)).toEqual(["Plug"]);
  });
});
