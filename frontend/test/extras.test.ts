import { describe, expect, it } from "vitest";
import manifest from "../../custom_components/watchfor/manifest.json" with { type: "json" };
import { blueprintImportPath, comingUp, MAX_COMING, pickTip, recently, tipContext, type TipContext } from "../src/extras";
import type { Expiry } from "../src/groups";
import { watchItem } from "../src/model";
import type { HomeAssistant, WfEntry, WfWatch } from "../src/types";

const MANIFEST_VERSION: string = manifest.version;

const NOW = Date.UTC(2026, 11, 13, 10, 0, 0);
const DAY = 86_400_000;
const iso = (ms: number) => new Date(ms).toISOString();

function expiry(over: Partial<Expiry>): Expiry {
  return {
    key: `${over.monitorId ?? "m"}|${over.kind ?? "certificate"}`,
    monitorId: "m",
    entryId: "e1",
    name: "example.com",
    kind: "certificate",
    days: 10,
    expiresAt: null,
    target: null,
    url: null,
    entityId: null,
    dedicated: true,
    ...over,
  };
}

function entry(extras: WfEntry["extras"], watches: WfWatch[] = []): WfEntry {
  return { entry_id: "e1", monitors: [], watches, extras };
}

describe("coming up", () => {
  it("lists certificates within 30 days, domains within 60 and maintenance, soonest first, three at most", () => {
    const rows = comingUp(
      [
        expiry({ monitorId: "a", name: "innospike.com", days: 21 }),
        expiry({ monitorId: "b", name: "far.com", days: 31 }),
        expiry({ monitorId: "c", name: "example.org", kind: "domain", days: 45 }),
        expiry({ monitorId: "d", name: "late.org", kind: "domain", days: 61 }),
        expiry({ monitorId: "e", name: "soon.com", days: 2, expiresAt: iso(NOW + 2 * DAY) }),
      ],
      [
        entry({
          maintenance: [
            { id: "w1", name: "Router firmware", starts_at: iso(NOW + 3 * DAY), monitor_ids: ["router"], url: "https://x/maintenance" },
            { id: "w0", name: "Already started", starts_at: iso(NOW - 60_000) },
          ],
        }),
      ],
      NOW,
    );
    expect(rows.map((r) => [r.kind, r.name])).toEqual([
      ["certificate", "soon.com"],
      ["maintenance", "Router firmware"],
      ["certificate", "innospike.com"],
    ]);
    expect(rows).toHaveLength(MAX_COMING);
    expect(rows[1]).toMatchObject({ monitorId: "router", url: "https://x/maintenance", days: null });
    // Fewer than three: the domain comes in.
    const two = comingUp([expiry({ monitorId: "c", name: "example.org", kind: "domain", days: 45 })], [], NOW);
    expect(two.map((r) => r.name)).toEqual(["example.org"]);
    expect(two[0]!.at).toBe(NOW + 45 * DAY);
  });

  it("is empty when nothing is coming (the section is hidden)", () => {
    expect(comingUp([expiry({ days: 90 })], [entry(null), entry({ maintenance: null })], NOW)).toEqual([]);
  });
});

describe("recently", () => {
  const backups = (over: Partial<WfWatch> = {}): WfWatch => ({ id: "backups", name: "Backups", state: "ok", last_success_at: iso(NOW - 4 * 3_600_000), ...over });

  it("shows the last resolved incident, then the last backup", () => {
    const entries = [
      entry({ last_resolved: { id: 7, title: "CS Test: down", monitor_id: "cs", monitor_name: "CS Test", started_at: iso(NOW - 3 * DAY - 2 * 3_600_000), resolved_at: iso(NOW - 3 * DAY), url: "https://x/incidents/7" } }, [backups()]),
      { entry_id: "e2", extras: { last_resolved: { id: 3, monitor_name: "Older", resolved_at: iso(NOW - 5 * DAY) } } },
    ];
    const items = [watchItem("e1", backups(), new Map(), NOW)];
    const rows = recently(entries, items, NOW);
    expect(rows.map((r) => [r.kind, r.name])).toEqual([
      ["incident", "CS Test"],
      ["backup", "Backups"],
    ]);
    expect(rows[0]!.lastedMs).toBe(2 * 3_600_000);
    expect(rows[0]!.url).toBe("https://x/incidents/7");
    expect(rows[1]!.at).toBe(NOW - 4 * 3_600_000);
    expect(rows[1]!.itemKey).toBe(items[0]!.key);
  });

  it("leaves out old incidents, failing backups and what it doesn't know", () => {
    const old = entry({ last_resolved: { id: 1, monitor_name: "Ancient", resolved_at: iso(NOW - 40 * DAY) } });
    const noTimes = entry({ last_resolved: { id: 2, title: "No times" } });
    const failing = watchItem("e1", backups({ state: "failing" }), new Map(), NOW);
    const never = watchItem("e1", backups({ last_success_at: null }), new Map(), NOW);
    expect(recently([old, noTimes], [failing, never], NOW)).toEqual([]);
    // Without a start time the duration is unknown; the title stands in for a missing monitor name.
    const titled = entry({ last_resolved: { id: 9, title: "Shop: run failed", resolved_at: iso(NOW - DAY) } });
    expect(recently([titled], [], NOW)[0]).toMatchObject({ name: "Shop: run failed", lastedMs: null });
  });
});

describe("one tip", () => {
  const base: TipContext = {
    admin: true,
    dismissed: [],
    usage: {},
    lights: true,
    speakers: true,
    batteries: true,
    batteryWatched: false,
    sensorGroupsUrl: "https://x/monitors/m1",
  };

  it("offers the first one that is news, never a dismissed or used one, and only to admins", () => {
    expect(pickTip(base)).toBe("flash_lights");
    expect(pickTip({ ...base, usage: { flash: true } })).toBe("announce");
    expect(pickTip({ ...base, dismissed: ["flash_lights"], usage: { announce: true } })).toBe("battery_watch");
    expect(pickTip({ ...base, lights: false, speakers: false, batteryWatched: true })).toBe("sensor_groups");
    expect(pickTip({ ...base, lights: false, speakers: false, batteries: false, sensorGroupsUrl: null })).toBeNull();
    expect(pickTip({ ...base, dismissed: ["flash_lights", "announce", "battery_watch", "sensor_groups"] })).toBeNull();
    expect(pickTip({ ...base, admin: false })).toBeNull();
  });

  it("reads what Home Assistant has and what the integration says", () => {
    const hass = {
      user: { is_admin: true },
      states: {
        "light.kitchen": { entity_id: "light.kitchen", state: "off", attributes: {} },
        "sensor.door_battery": { entity_id: "sensor.door_battery", state: "80", attributes: { device_class: "battery" } },
      },
    } as unknown as HomeAssistant;
    const dh: WfWatch = { id: "device_health", name: "Device health", state: "ok", scope: { integrations: 3, watched: 40, batteries: 12 } };
    const entries: WfEntry[] = [
      entry({ usage: { automations: true, flash: true }, tips_dismissed: ["announce"], sensor_groups_offer: null }),
      { entry_id: "e2", extras: { usage: { announce: true }, tips_dismissed: ["battery_watch"], sensor_groups_offer: "https://x/monitors/m2" } },
    ];
    const ctx = tipContext(hass, entries, [watchItem("e1", dh, new Map(), NOW)]);
    expect(ctx).toEqual({
      admin: true,
      dismissed: ["announce", "battery_watch"],
      usage: { automations: true, flash: true, announce: true },
      lights: true,
      speakers: false,
      batteries: true,
      batteryWatched: true,
      sensorGroupsUrl: "https://x/monitors/m2",
    });
    expect(pickTip(ctx)).toBe("sensor_groups");
    // A watch of its own for batteries counts too; without hass nothing is known.
    const own = watchItem("e1", { id: "w1", name: "Low batteries", state: "ok" }, new Map(), NOW);
    expect(tipContext(undefined, [], [own])).toMatchObject({ admin: false, lights: false, batteryWatched: true });
  });

  it("imports our blueprints through Home Assistant's own page, from this release's tag", () => {
    // 0.6.7: the file of the release the card came with, never `main`.
    const tag = `v${MANIFEST_VERSION}`;
    expect(blueprintImportPath("flash_lights")).toBe(
      `/_my_redirect/blueprint_import?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fwatchfor-io%2Fhome-assistant%2F${tag}%2Fblueprints%2Fautomation%2Fwatchfor%2Fflash_lights.yaml`,
    );
    expect(blueprintImportPath("announce_incidents")).not.toContain("%2Fmain%2F");
  });
});
