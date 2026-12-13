import { describe, expect, it } from "vitest";
import {
  collectExpiries,
  detailSummary,
  expiryTone,
  isAliveWatch,
  monitorGroup,
  parseLocalTime,
  parseReason,
  sensorGroupsView,
  sinceLabel,
  watchDetails,
  watchIconKey,
} from "../src/groups";
import { strings } from "../src/i18n";
import type { StatusPayload } from "../src/types";

const en = strings("en");
const lt = strings("lt");
const NOW = new Date(2026, 11, 12, 10, 0, 0).getTime();

describe("monitor families", () => {
  it("groups types", () => {
    expect(monitorGroup("http")).toBe("web");
    expect(monitorGroup("playwright")).toBe("web");
    expect(monitorGroup("SSL")).toBe("certs");
    expect(monitorGroup("rdap")).toBe("certs");
    expect(monitorGroup("email_policy")).toBe("dnsmail");
    expect(monitorGroup("cron")).toBe("heartbeats");
    expect(monitorGroup("ports")).toBe("network");
    expect(monitorGroup("game")).toBe("other");
    expect(monitorGroup(undefined)).toBe("other");
  });
});

describe("watch icons", () => {
  it("presets by id, custom by name (EN + LT)", () => {
    expect(watchIconKey({ id: "alive", name: "Home Assistant online" })).toBe("ha");
    expect(watchIconKey({ id: "device_health", name: "Device health" })).toBe("devices");
    expect(watchIconKey({ id: "x1", name: "Water leak" })).toBe("water");
    expect(watchIconKey({ id: "x2", name: "Smoke, gas or CO alarm" })).toBe("smoke");
    expect(watchIconKey({ id: "x3", name: "Door or window left open" })).toBe("window");
    expect(watchIconKey({ id: "x4", name: "Garažo durys atidarytos" })).toBe("garage");
    expect(watchIconKey({ id: "x5", name: "Šaldiklis per šiltas" })).toBe("fridge");
    expect(watchIconKey({ id: "x6", name: "Appliance reports a problem" })).toBe("appliance");
    expect(watchIconKey({ id: "x7", name: "Something", icon: "mdi:battery-alert" })).toBe("battery");
    expect(watchIconKey({ id: "x8", name: "Misc" })).toBe("generic");
    expect(isAliveWatch({ id: "alive", name: "x" })).toBe(true);
  });
});

describe("watch details", () => {
  const reasonEn =
    "Offline devices (23): Hallway motion unavailable (since 2026-12-11 19:36), Porch light unavailable (since 09:12), A, B, C and 18 more. Low batteries (3): Bathroom TH 0 %, Mi T&H 1 %, Remote battery low";
  it("parses the English reason (counts are the true totals, names partial)", () => {
    const d = parseReason(reasonEn, NOW)!;
    expect(d.counts).toEqual({ offline: 23, battery: 3 });
    expect(d.total).toBe(26);
    expect(d.partial).toBe(true);
    expect(d.items[0]).toMatchObject({ kind: "offline", name: "Hallway motion", value: null });
    expect(new Date(d.items[0]!.sinceMs!).getDate()).toBe(11);
    expect(new Date(d.items[1]!.sinceMs!).getHours()).toBe(9);
    expect(d.items.find((x) => x.name === "Bathroom TH")?.value).toBe("0 %");
    expect(d.items.find((x) => x.name === "Remote")).toBeTruthy();
    expect(detailSummary(d, en)).toBe("23 devices offline · 3 low batteries");
  });
  it("parses the Lithuanian reason and summarises with HA's LT terms", () => {
    const d = parseReason("Neprisijungę prietaisai (2): Koridorius – nėra ryšio (nuo 08:01), Virtuvė – nėra ryšio (nuo 08:02). Senka baterijos (1): Vonia 3 %", NOW)!;
    expect(d.counts).toEqual({ offline: 2, battery: 1 });
    expect(d.items[0]?.name).toBe("Koridorius");
    expect(detailSummary(d, lt)).toBe("2 prietaisai be ryšio · 1 senkanti baterija");
    expect(lt.detailCount("offline", 12)).toBe("12 prietaisų be ryšio");
  });
  it("prefers structured items from the integration", () => {
    const d = watchDetails(
      { id: "w", name: "Device health", state: "failing", problems: 30, items: [{ kind: "offline", name: "Plug", since: "2026-12-11T18:00:00Z", entity_id: "switch.plug" }, { kind: "battery", name: "TH", value: 4, unit: "%" }] },
      NOW,
    )!;
    expect(d.counts).toEqual({ offline: 1, battery: 1 });
    expect(d.total).toBe(30);
    expect(d.partial).toBe(true);
    expect(d.items[0]?.entityId).toBe("switch.plug");
    expect(d.items[1]?.value).toBe("4 %");
  });
  it("no details for healthy or unparseable watches", () => {
    expect(watchDetails({ id: "w", name: "x", state: "ok", reason: "Offline devices (2): a, b" }, NOW)).toBeNull();
    expect(parseReason("Automatic backup failed: disk full", NOW)).toBeNull();
  });
  it("local time parsing", () => {
    expect(new Date(parseLocalTime("since 2026-12-01 07:05", NOW)!).getMonth()).toBe(11);
    expect(parseLocalTime("no time here", NOW)).toBeNull();
  });
});

describe("since labels", () => {
  const at = (d: number, h: number, m: number) => new Date(2026, 11, d, h, m).getTime();
  it("today / yesterday / weekday / date", () => {
    expect(sinceLabel(at(12, 8, 5), NOW, en, "en", false)).toBe("since 08:05");
    expect(sinceLabel(at(11, 20, 49), NOW, en, "en", false)).toBe("since yesterday 20:49");
    expect(sinceLabel(at(9, 20, 49), NOW, en, "en", false)).toMatch(/^since \w{3} 20:49$/);
    expect(sinceLabel(at(1, 20, 49), NOW, en, "en", false)).toBe("since Dec 1");
    expect(sinceLabel(at(11, 20, 49), NOW, lt, "lt", false)).toBe("nuo vakar 20:49");
    expect(sinceLabel(null, NOW, en)).toBeNull();
  });
});

describe("certificates & domains", () => {
  const p: StatusPayload = {
    entries: [
      {
        entry_id: "e",
        monitors: [
          { id: "shop", name: "Shop", status: "up", type: "http", target: "https://shop.example.com", ssl_days_left: 9, tags: ["web"] },
          { id: "cert", name: "Shop certificate", status: "up", type: "ssl", target: "shop.example.com:443", ssl_days_left: 9 },
          { id: "dom", name: "Domain", status: "up", type: "rdap", target: "example.com", domain_days_left: 23 },
          { id: "site", name: "Site", status: "up", type: "http", target: "https://example.org", ssl_days_left: 64 },
        ],
        expiring: [{ monitor_id: "x", name: "Old API", kind: "certificate", target: "old.example.net", days_left: -2 }],
      },
    ],
  };
  it("collects, de-duplicates by host (SSL monitor wins) and sorts by days left", () => {
    const list = collectExpiries(p, {});
    expect(list.map((x) => `${x.name}:${x.days}`)).toEqual(["Old API:-2", "Shop certificate:9", "Domain:23", "Site:64"]);
    expect(collectExpiries(p, { tags: ["web"] }).map((x) => x.name)).toEqual(["Old API", "Shop"]);
  });
  it("tones", () => {
    // ≤ 7 days red, ≤ 30 days amber, otherwise green.
    expect(expiryTone(-1)).toBe("error");
    expect(expiryTone(6)).toBe("error");
    expect(expiryTone(7)).toBe("error");
    expect(expiryTone(8)).toBe("warning");
    expect(expiryTone(30)).toBe("warning");
    expect(expiryTone(31)).toBe("success");
  });
});

describe("grouped devices (an integration that went offline together)", () => {
  it("sit under one summary row and count as offline devices", () => {
    const w = {
      id: "device_health",
      name: "Device health",
      state: "failing",
      problems: 2,
      items: [
        { kind: "offline", name: "Door", since: "2026-12-12T13:00:00Z" },
        { kind: "integration", name: "Zigbee Home Automation", value: 3, since: "2026-12-12T13:53:00Z" },
        ...[1, 2, 3].map((n) => ({ kind: "offline", name: `ZHA ${n}`, group: "Zigbee Home Automation" })),
      ],
    };
    const d = watchDetails(w as never, Date.parse("2026-12-12T15:00:00Z"))!;
    expect(d.items.map((x) => x.name)).toEqual(["Door", "Zigbee Home Automation"]);
    expect(d.items[1]!.members!.map((x) => x.name)).toEqual(["ZHA 1", "ZHA 2", "ZHA 3"]);
    expect(d.counts.offline).toBe(4);
    expect(d.partial).toBe(false);
  });
});

describe("sensor groups (integration 0.4.0)", () => {
  const base = { id: "watch_x", name: "Leaks" };

  it("is null while WatchFor has them off (or an older integration sends nothing)", () => {
    expect(sensorGroupsView(base)).toBeNull();
    expect(sensorGroupsView({ ...base, sensor_groups: null })).toBeNull();
  });

  it("reads an active watch: count, cadence, sensors, online-only, the rules link", () => {
    const view = sensorGroupsView({
      ...base,
      sensor_groups: {
        state: "active",
        count: 3,
        interval_s: 600,
        url: "https://watchfor.io/dashboard/organization/monitors/m1?tab=alerting",
        sensors: [
          { entity_id: "binary_sensor.kitchen_leak", name: "Kitchen leak", online_only: false },
          { entity_id: "binary_sensor.hall_motion", name: "Hall motion", online_only: true },
        ],
      },
    });
    expect(view).toEqual({
      state: "active",
      count: 3,
      minutes: 10,
      sensors: [
        { entityId: "binary_sensor.kitchen_leak", name: "Kitchen leak", onlineOnly: false },
        { entityId: "binary_sensor.hall_motion", name: "Hall motion", onlineOnly: true },
      ],
      more: 1,
      blockers: [],
      blockersMore: 0,
      url: "https://watchfor.io/dashboard/organization/monitors/m1?tab=alerting",
    });
    expect(en.sgActive(view!.count, view!.minutes)).toBe(
      "Home Assistant sends the values of 3 sensors every 10 min; WatchFor's sensor groups decide when to alert.",
    );
    expect(lt.sgActive(21, 5)).toBe("Home Assistant kas 5 min. siunčia 21 jutiklio reikšmes; kada įspėti, sprendžia WatchFor jutiklių grupės.");
    expect(en.sgSensors(1)).toBe("1 sensor sent");
  });

  it("tolerates junk: unknown state → waiting, bad rows dropped, default 5 minutes, count never below the list", () => {
    const view = sensorGroupsView({
      ...base,
      sensor_groups: {
        state: "maybe",
        count: 0,
        interval_s: -1,
        url: "",
        sensors: [null as never, { name: "" }, { entity_id: "nonsense", name: "Plug" }],
      },
    });
    expect(view).toEqual({
      state: "waiting",
      count: 1,
      minutes: 5,
      sensors: [{ entityId: null, name: "Plug", onlineOnly: false }],
      more: 0,
      blockers: [],
      blockersMore: 0,
      url: null,
    });
    expect(sensorGroupsView({ ...base, sensor_groups: { state: "refused", count: Number.NaN } })?.count).toBe(0);
  });

  it("not eligible: names what can't be sent (a lock, a switch); without names it just waits", () => {
    const view = sensorGroupsView({
      ...base,
      sensor_groups: { state: "not_eligible", count: 2, blockers: ["lock.front_door", 3 as never, "switch.heater"], blockers_more: 4 },
    });
    expect(view?.state).toBe("not_eligible");
    expect(view?.blockers).toEqual(["lock.front_door", "switch.heater"]);
    expect(view?.blockersMore).toBe(4);
    expect(en.sgNotEligible("lock.front_door")).toBe(
      "Not eligible for WatchFor sensor groups: contains lock.front_door, which can't be sent. Home Assistant keeps judging this watch.",
    );
    expect(sensorGroupsView({ ...base, sensor_groups: { state: "not_eligible", blockers: [] } })?.state).toBe("waiting");
    expect(sensorGroupsView({ ...base, sensor_groups: { state: "not_eligible", blockers: ["lock.x"], blockers_more: -2 } })?.blockersMore).toBe(0);
  });

  it("every idle state has a sentence in every language", () => {
    for (const state of ["no_sensors", "refused", "waiting"] as const) {
      expect(en.sgIdle[state]).toMatch(/Home Assistant/);
      expect(lt.sgIdle[state]).toMatch(/Home Assistant/);
    }
  });
});

describe("entities gone from Home Assistant (0.4.3)", () => {
  it("marks the rows a watch names but Home Assistant no longer has", () => {
    const d = watchDetails(
      {
        id: "watch_leak",
        name: "Water leak",
        state: "failing",
        problems: 2,
        missing: ["binary_sensor.gone"],
        items: [
          { kind: "entity", name: "Kitchen leak", entity_id: "binary_sensor.kitchen" },
          { kind: "entity", name: "binary_sensor.gone", state: "missing" },
        ],
      },
      Date.now(),
    );
    expect(d?.items.map((x) => [x.name, !!x.missing])).toEqual([
      ["Kitchen leak", false],
      ["binary_sensor.gone", true],
    ]);
    expect(d?.total).toBe(2);
  });
});
