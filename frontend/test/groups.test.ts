import { describe, expect, it } from "vitest";
import {
  collectExpiries,
  collectUnreportedExpiries,
  expiryMonitor,
  detailSummary,
  expiryTone,
  isAliveWatch,
  monitorGroup,
  parseLocalTime,
  parseReason,
  sinceLabel,
  watchDetails,
  watchIconKey,
} from "../src/groups";
import { clockTime } from "../src/format";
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
  // 0.7.2 QA final: one day style on the card: another day is its date and time, as clockTime, "opened …" and an
  // incident's "(since …)" say it; round 6: weeks back too.
  it("today, else its date and time", () => {
    expect(sinceLabel(at(12, 8, 5), NOW, en, "en", false)).toBe("since 08:05");
    expect(sinceLabel(at(11, 20, 49), NOW, en, "en", false)).toBe("since Dec 11, 20:49");
    expect(sinceLabel(at(9, 20, 49), NOW, en, "en", false)).toBe("since Dec 9, 20:49");
    expect(sinceLabel(at(1, 20, 49), NOW, en, "en", false)).toBe("since Dec 1, 20:49");
    expect(sinceLabel(at(11, 20, 49), NOW, lt, "lt", false)).toBe(`nuo ${clockTime(at(11, 20, 49), { language: "lt", time_format: "24" } as never, NOW)}`);
    expect(sinceLabel(at(11, 20, 49), NOW, en, "en", false)).toBe(`since ${clockTime(at(11, 20, 49), { language: "en", time_format: "24" } as never, NOW)}`);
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
  it("QA batch 8: a certificate or domain monitor with no expiry yet is listed (No report yet), once", () => {
    const q: StatusPayload = {
      entries: [
        {
          entry_id: "e",
          monitors: [
            { id: "new", name: "qa071 cert", status: "up", type: "ssl", target: "qa071.example.com:443", response_time_ms: 0, uptime_pct_30d: 100 },
            { id: "dom", name: "example.lt", status: "up", type: "rdap", target: "example.lt" },
            // The same host's certificate is already reported by an HTTP monitor: that row says it.
            { id: "web", name: "Shop", status: "up", type: "http", target: "https://shop.example.com", ssl_days_left: 40 },
            { id: "ssl", name: "Shop certificate", status: "up", type: "ssl", target: "shop.example.com:443" },
            { id: "ok", name: "Site certificate", status: "up", type: "ssl", target: "site.example.com:443", ssl_days_left: 64 },
            { id: "http", name: "Plain", status: "up", type: "http", target: "https://plain.example.com" },
          ],
        },
      ],
    };
    const known = collectExpiries(q, {});
    const waiting = collectUnreportedExpiries(q, {}, known);
    expect(waiting.map((x) => `${x.name}:${x.kind}`)).toEqual(["example.lt:domain", "qa071 cert:certificate"]);
    expect(collectUnreportedExpiries(q, { tags: ["web"] })).toEqual([]);
    expect(expiryMonitor("SSL")).toBe(true);
    expect(expiryMonitor("rdap")).toBe(true);
    expect(expiryMonitor("breach")).toBe(false);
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
