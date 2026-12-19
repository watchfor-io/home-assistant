import { describe, expect, it } from "vitest";
import { normalizeStatusConfig, normalizeMonitorConfig, normalizeStrategyConfig, normalizeTap } from "../src/config";
import { strings } from "../src/i18n";
import {
  applyStatusFilter,
  buildSection,
  collectItems,
  findMonitor,
  hasResponseTime,
  hostItem,
  itemIncident,
  knownTags,
  monitorItem,
  newestUpdate,
  normalizeHostStatus,
  normalizeMonitorStatus,
  normalizeWatchState,
  sortItems,
  summarize,
  watchItem,
  type FilterOptions,
} from "../src/model";
import type { StatusPayload, WfMonitor, WfWatch } from "../src/types";

const en = strings("en");
const lt = strings("lt");

const m = (o: Partial<WfMonitor> & { id: string }): WfMonitor => ({ name: o.id, status: "up", ...o });

function payload(): StatusPayload {
  return {
    entries: [
      {
        entry_id: "e1",
        organization: { id: "o1", name: "Maple Street Studio", dashboard_url: "https://watchfor.io/dashboard" },
        updated_at: "2026-12-11T21:59:00Z",
        open_incidents: 1,
        monitors: [
          m({ id: "website", name: "Website", status: "up", tags: ["ha-demo", "web"], type: "http" }),
          m({
            id: "api",
            name: "Shop API",
            status: "degraded",
            tags: ["ha-demo"],
            type: "api",
            open_incident: { id: 7, title: "Slow", started_at: "2026-12-11T21:40:00Z", acknowledged: true },
          }),
          m({ id: "paused", name: "Status page", status: "paused" }),
          m({ id: "dns", name: "DNS", status: "up", type: "dns" }),
          m({ id: "new", name: "New check", status: "pending" }),
        ],
        hosts: [
          { id: "nas", name: "Home NAS", status: "online", cpu_pct: 94, mem_pct: 61, disk_pct: 72 },
          { id: "web", name: "Web server", status: "up", cpu_pct: 18 },
        ],
        watches: [
          { id: "w1", name: "Garage battery", kind: "custom", state: "failing", reason: "12 %" },
          { id: "w2", name: "Backups", kind: "preset", state: "ok" },
        ],
      },
    ],
  };
}

const ALL: FilterOptions = { show: ["monitors", "hosts", "watches"], tags: [], monitorTypes: [], statusFilter: "all" };

describe("status normalisation", () => {
  it("maps aliases", () => {
    expect(normalizeMonitorStatus("UP")).toBe("up");
    expect(normalizeMonitorStatus("offline")).toBe("down");
    expect(normalizeMonitorStatus("warning")).toBe("degraded");
    expect(normalizeMonitorStatus("maintenance")).toBe("paused");
    expect(normalizeMonitorStatus("whatever")).toBe("unknown");
    expect(normalizeMonitorStatus(undefined)).toBe("unknown");
    expect(normalizeHostStatus("stale")).toBe("degraded");
    expect(normalizeHostStatus("never")).toBe("pending");
    expect(normalizeHostStatus("offline")).toBe("down");
    expect(normalizeHostStatus("online")).toBe("up");
    expect(normalizeWatchState("failing")).toBe("failing");
    expect(normalizeWatchState(null)).toBe("unknown");
  });
});

describe("classification", () => {
  it("monitor severity", () => {
    expect(monitorItem("e", m({ id: "a", status: "down" })).severity).toBe("problem");
    expect(monitorItem("e", m({ id: "a", status: "degraded" })).severity).toBe("warning");
    expect(monitorItem("e", m({ id: "a", status: "up" })).severity).toBe("ok");
    expect(monitorItem("e", m({ id: "a", status: "up", ssl_days_left: 5 })).severity).toBe("warning");
    expect(monitorItem("e", m({ id: "a", status: "up", open_incident: { id: 1 } })).severity).toBe("warning");
    expect(monitorItem("e", m({ id: "a", status: "paused", ssl_days_left: 1 })).severity).toBe("paused");
    expect(monitorItem("e", m({ id: "a", status: "pending" })).severity).toBe("neutral");
    expect(monitorItem("e", m({ id: "a", status: "down", maintenance: true })).severity).toBe("paused");
    expect(monitorItem("e", m({ id: "a", status: "up", maintenance: true })).severity).toBe("ok");
  });
  it("host severity uses resource thresholds", () => {
    const h = hostItem("e", { id: "h", name: "NAS", status: "up", cpu_pct: 94, disk_pct: 97 });
    expect(h.severity).toBe("warning");
    expect(h.hottest).toEqual({ what: "disk", pct: 97 });
    expect(hostItem("e", { id: "h", name: "x", status: "offline", cpu_pct: 99 }).severity).toBe("problem");
    expect(hostItem("e", { id: "h", name: "x", status: "up", cpu_pct: 40 }).severity).toBe("ok");
  });
  it("a watch taps to its own binary sensor; it has no monitor or incident of its own (0.7, one mode)", () => {
    const w = watchItem("e", { id: "w", name: "W", state: "failing", entity_id: "binary_sensor.watchfor_w" });
    expect(w.severity).toBe("problem");
    expect(w.entityId).toBe("binary_sensor.watchfor_w");
    expect(w.url).toBeNull();
    expect(itemIncident(w)).toBeNull();
  });
});

describe("collect + filter", () => {
  it("collects every kind", () => {
    const items = collectItems(payload(), ALL);
    expect(items.filter((i) => i.kind === "monitors")).toHaveLength(5);
    expect(items.filter((i) => i.kind === "hosts")).toHaveLength(2);
    expect(items.filter((i) => i.kind === "watches")).toHaveLength(2);
  });
  it("filters monitors by tag (case-insensitive), not hosts", () => {
    const items = collectItems(payload(), { ...ALL, tags: ["HA-DEMO"] });
    expect(items.filter((i) => i.kind === "monitors").map((i) => i.id)).toEqual(["website", "api"]);
    expect(items.filter((i) => i.kind === "hosts")).toHaveLength(2);
  });
  it("filters by monitor type and entry", () => {
    expect(collectItems(payload(), { ...ALL, show: ["monitors"], monitorTypes: ["dns"] }).map((i) => i.id)).toEqual(["dns"]);
    expect(collectItems(payload(), { ...ALL, entryId: "other" })).toEqual([]);
  });
  it("survives junk payloads", () => {
    expect(collectItems(undefined, ALL)).toEqual([]);
    expect(collectItems({ entries: null } as unknown as StatusPayload, ALL)).toEqual([]);
    expect(
      collectItems({ entries: [{ entry_id: "x", monitors: [null, { id: "" }], hosts: null }] } as unknown as StatusPayload, ALL),
    ).toEqual([]);
  });
  it("status filters", () => {
    const items = collectItems(payload(), ALL);
    expect(applyStatusFilter(items, "problems").map((i) => i.name).sort()).toEqual(["Garage battery", "Home NAS", "Shop API"]);
    expect(applyStatusFilter(items, "incidents").map((i) => i.name)).toEqual(["Shop API"]);
    expect(applyStatusFilter(items, "all")).toHaveLength(items.length);
  });
});

describe("one mode (0.7): a watch and a heartbeat monitor are two things", () => {
  const p: StatusPayload = {
    entries: [
      {
        entry_id: "e",
        monitors: [
          m({ id: "web", name: "Website" }),
          m({ id: "home", name: "Maple Street", type: "home", status: "up", open_incident: { id: 5, title: "Backups" } }),
        ],
        watches: [{ id: "w", name: "Backups", state: "failing" }],
      },
    ],
  };
  it("lists every monitor (the home's too, with its incidents) beside the watches", () => {
    const items = collectItems(p, ALL);
    expect(items.map((i) => i.name)).toEqual(["Website", "Maple Street", "Backups"]);
    const w = items.find((i) => i.kind === "watches");
    expect(w && itemIncident(w)).toBeNull();
    const s = summarize(items, p, { tagsOrTypesFiltered: false }, en);
    expect(s.headline).toBe("1 problem · 1 incident open");
    expect(applyStatusFilter(items, "incidents").map((i) => i.name)).toEqual(["Maple Street"]);
  });
  it("an OK watch is OK: no incident of its own keeps it amber", () => {
    const q = structuredClone(p);
    q.entries[0]!.watches![0]!.state = "ok";
    expect(collectItems(q, ALL).find((i) => i.kind === "watches")?.severity).toBe("ok");
  });
  it("heartbeats have no response time", () => {
    expect(hasResponseTime(m({ id: "x", type: "heartbeat" }))).toBe(false);
    expect(hasResponseTime(m({ id: "x", type: "http" }))).toBe(true);
    expect(hasResponseTime(m({ id: "x" }))).toBe(true);
  });
});

describe("sorting", () => {
  it("problems first, then warnings, neutral, ok, paused; names naturally", () => {
    const items = [
      monitorItem("e", m({ id: "1", name: "b10", status: "up" })),
      monitorItem("e", m({ id: "2", name: "b9", status: "up" })),
      monitorItem("e", m({ id: "3", name: "z", status: "down" })),
      monitorItem("e", m({ id: "4", name: "a", status: "paused" })),
      monitorItem("e", m({ id: "5", name: "y", status: "degraded" })),
      monitorItem("e", m({ id: "6", name: "c", status: "pending" })),
    ];
    expect(sortItems(items, "problems_first").map((i) => i.name)).toEqual(["z", "y", "c", "b9", "b10", "a"]);
    expect(sortItems(items, "name").map((i) => i.name)).toEqual(["a", "b9", "b10", "c", "y", "z"]);
  });
  it("does not mutate the input", () => {
    const items = [monitorItem("e", m({ id: "1", name: "b" })), monitorItem("e", m({ id: "2", name: "a" }))];
    sortItems(items, "name");
    expect(items[0]?.name).toBe("b");
  });
});

describe("sections (folding + paging)", () => {
  const many = (n: number, down = 0) =>
    sortItems(
      Array.from({ length: n }, (_, i) => monitorItem("e", m({ id: `m${i}`, name: `M ${i}`, status: i < down ? "down" : i % 50 === 7 ? "paused" : "up" }))),
      "problems_first",
    );
  const ui = { expanded: false, healthyShown: 0, attentionShown: 0 };

  it("small lists render everything", () => {
    const s = buildSection("monitors", many(5, 1), 12, ui, "problems_first");
    expect(s.rows).toHaveLength(5);
    expect(s.folded.total).toBe(0);
  });
  it("large lists fold healthy items into one line", () => {
    const s = buildSection("monitors", many(500, 3), 12, ui, "problems_first");
    expect(s.rows).toHaveLength(3);
    expect(s.folded.total).toBe(497);
    expect(s.folded.paused).toBe(10);
    expect(s.folded.ok).toBe(487);
    expect(s.remaining).toBe(0);
  });
  it("expanding pages healthy rows by 50", () => {
    const s = buildSection("monitors", many(500, 3), 12, { ...ui, expanded: true }, "problems_first");
    expect(s.rows).toHaveLength(53);
    expect(s.remaining).toBe(447);
    expect(s.remainingKind).toBe("healthy");
    const s2 = buildSection("monitors", many(500, 3), 12, { ...ui, expanded: true, healthyShown: 100 }, "problems_first");
    expect(s2.rows).toHaveLength(103);
  });
  it("an outage with hundreds of problems is paged too", () => {
    const s = buildSection("monitors", many(300, 260), 12, ui, "problems_first");
    expect(s.rows).toHaveLength(50);
    expect(s.remaining).toBe(210);
    expect(s.remainingKind).toBe("attention");
  });
  it("0.6.4: a folded watch waiting for a sensor isn't 'waiting for first check'", () => {
    const items = [
      watchItem("e", { id: "a", name: "Smoke alarm", state: "unknown", waiting: true } as never),
      watchItem("e", { id: "c", name: "New one", state: "unknown" } as never),
      watchItem("e", { id: "d", name: "Water", state: "ok" } as never),
    ];
    const s = buildSection("watches", items, 0, ui, "problems_first");
    expect(s.folded).toEqual({ ok: 1, paused: 0, neutral: 1, waiting: ["Smoke alarm"], unwatched: [], total: 3 });
  });
  it("max_rows 0 always folds", () => {
    const s = buildSection("monitors", many(3), 0, ui, "problems_first");
    expect(s.rows).toHaveLength(0);
    expect(s.folded.total).toBe(3);
  });
  it("name sort keeps alphabetical order for small lists", () => {
    const sorted = sortItems(many(5, 2), "name");
    const s = buildSection("monitors", sorted, 12, ui, "name");
    expect(s.rows.map((r) => r.name)).toEqual(["M 0", "M 1", "M 2", "M 3", "M 4"]);
  });
});

describe("summary", () => {
  it("problems + acknowledged incident (spec wording)", () => {
    const p = payload();
    const items = collectItems(p, ALL);
    const s = summarize(items, p, { tagsOrTypesFiltered: false }, en, "en", "en");
    expect(s.tone).toBe("error");
    expect(s.headline).toBe("1 problem · 1 incident open (acknowledged)");
    expect(s.issues).toEqual(["Garage battery failing", "Home NAS CPU 94%", "Shop API degraded"]);
    expect(s.moreIssues).toBe(0);
  });
  it("all good, monitors only", () => {
    const p: StatusPayload = { entries: [{ entry_id: "e", monitors: Array.from({ length: 12 }, (_, i) => m({ id: `${i}` })) }] };
    const s = summarize(collectItems(p, ALL), p, { tagsOrTypesFiltered: false }, en);
    expect(s.tone).toBe("success");
    expect(s.headline).toBe("All 12 monitors up");
    expect(s.detail).toBe("");
  });
  it("all good with paused + mixed kinds", () => {
    const p: StatusPayload = {
      entries: [
        {
          entry_id: "e",
          monitors: [m({ id: "a" }), m({ id: "b", status: "paused" })],
          hosts: [{ id: "h", name: "h", status: "up" }],
          watches: [{ id: "w", name: "w", state: "ok" }],
        },
      ],
    };
    const s = summarize(collectItems(p, ALL), p, { tagsOrTypesFiltered: false }, en);
    expect(s.headline).toBe("All good");
    expect(s.detail).toBe("1 monitor up · 1 host online · 1 watch OK · 1 paused");
  });
  it("warnings only", () => {
    const p: StatusPayload = { entries: [{ entry_id: "e", monitors: [m({ id: "a", status: "degraded" }), m({ id: "b", status: "degraded" })] }] };
    const s = summarize(collectItems(p, ALL), p, { tagsOrTypesFiltered: false }, en);
    expect(s.tone).toBe("warning");
    expect(s.headline).toBe("2 need attention");
  });
  it("incident counts: several, partly acknowledged; org count used only when unfiltered", () => {
    const p: StatusPayload = {
      entries: [
        {
          entry_id: "e",
          open_incidents: 4,
          monitors: [
            m({ id: "a", status: "down", open_incident: { id: 1, acknowledged: true } }),
            m({ id: "b", status: "down", open_incident: { id: 2 } }),
          ],
        },
      ],
    };
    const items = collectItems(p, ALL);
    expect(summarize(items, p, { tagsOrTypesFiltered: false }, en).headline).toBe("2 problems · 4 incidents open (1 acknowledged)");
    expect(summarize(items, p, { tagsOrTypesFiltered: true }, en).headline).toBe("2 problems · 2 incidents open (1 acknowledged)");
  });
  it("one thing needing attention: the headline is the thing itself (QA)", () => {
    const p: StatusPayload = { entries: [{ entry_id: "e", monitors: [m({ id: "a", name: "Shop API", status: "degraded" }), m({ id: "b" })] }] };
    const s = summarize(collectItems(p, ALL), p, { tagsOrTypesFiltered: false }, en);
    expect(s.tone).toBe("warning");
    expect(s.headline).toBe("Shop API degraded");
    expect(s.issues).toEqual([]);
  });
  it("an alarm held while its sensor can't report says what it read (QA safety), never 'failing'", async () => {
    const { heldLine } = await import("../src/cant-check");
    const { cantCheckStrings } = await import("../src/cant-check-i18n");
    const p: StatusPayload = {
      entries: [
        {
          entry_id: "e",
          watches: [
            {
              id: "water",
              name: "Water leak",
              kind: "custom",
              state: "failing",
              severity: "critical",
              alarm_offline: [{ entity_id: "binary_sensor.a", name: "Bathroom leak sensor", since: "2026-12-19T07:07:00Z", last: "wet" }],
            },
          ],
        },
      ],
    };
    const items = collectItems(p, ALL);
    const lower = (x: string | null) => (x ? x.charAt(0).toLowerCase() + x.slice(1) : null);
    const held = (i: { w: WfWatch }) => lower(heldLine(i.w, cantCheckStrings("en"), () => "07:07"));
    const s = summarize(items, p, { tagsOrTypesFiltered: false, held }, en);
    expect(s.issues.map((x) => x.replace(/\u00a0/g, " "))).toEqual(["Water leak: wet when last seen · offline since 07:07"]);
    // Without the wording (an older caller): as before.
    expect(summarize(items, p, { tagsOrTypesFiltered: false }, en).issues).toEqual(["Water leak failing"]);
    // German, the card's own colon and words.
    const de = strings("de");
    const heldDe = (i: { w: WfWatch }) => lower(heldLine(i.w, cantCheckStrings("de"), () => "07:07"));
    expect(summarize(items, p, { tagsOrTypesFiltered: false, held: heldDe }, de).issues[0]?.replace(/\u00a0/g, " ")).toBe(`Water leak${de.colon}zuletzt: wet · offline seit 07:07`);
  });
  it("lists at most three issues", () => {
    const p: StatusPayload = { entries: [{ entry_id: "e", monitors: Array.from({ length: 5 }, (_, i) => m({ id: `${i}`, name: `S${i}`, status: "down" })) }] };
    const s = summarize(collectItems(p, ALL), p, { tagsOrTypesFiltered: false }, en);
    expect(s.issues).toHaveLength(3);
    expect(s.moreIssues).toBe(2);
  });
  it("Lithuanian plurals", () => {
    const mk = (n: number): StatusPayload => ({ entries: [{ entry_id: "e", monitors: Array.from({ length: n }, (_, i) => m({ id: `${i}` })) }] });
    const h = (n: number) => summarize(collectItems(mk(n), ALL), mk(n), { tagsOrTypesFiltered: false }, lt).headline;
    expect(h(1)).toBe("Monitorius veikia");
    expect(h(2)).toBe("Visi 2 monitoriai veikia");
    expect(h(12)).toBe("Visi 12 monitorių veikia");
    expect(h(21)).toBe("Visi 21 monitorius veikia");
    expect(lt.problems(1)).toBe("1 problema");
    expect(lt.problems(3)).toBe("3 problemos");
    expect(lt.problems(10)).toBe("10 problemų");
    expect(lt.incidentsOpen(1, 1)).toBe("1 atviras incidentas (perimtas)");
    expect(lt.incidentsOpen(2, 0)).toBe("2 atviri incidentai");
  });
  it("English edge wording", () => {
    expect(en.allMonitorsUp(1)).toBe("Your monitor is up");
    expect(en.allMonitorsUp(2)).toBe("Both monitors up");
    expect(en.incidentsOpen(3, 3)).toBe("3 incidents open (all acknowledged)");
    expect(en.needAttention(1)).toBe("1 needs attention");
  });
});

describe("helpers", () => {
  it("known tags, newest update, find monitor", () => {
    const p = payload();
    expect(knownTags(p)).toEqual(["ha-demo", "web"]);
    expect(newestUpdate(p)).toBe("2026-12-11T21:59:00Z");
    expect(findMonitor(p, { monitorId: "api" })?.monitor.name).toBe("Shop API");
    expect(findMonitor(p, { monitorId: "nope" })).toBeNull();
  });
});

describe("config normalisation", () => {
  it("defaults", () => {
    const c = normalizeStatusConfig({ type: "custom:watchfor-status-card" });
    expect(c.show).toEqual(["monitors", "hosts", "watches"]);
    expect(c.layout).toBe("list");
    expect(c.sort).toBe("problems_first");
    expect(c.tap).toBe("more-info");
    expect(c.maxRows).toBe(12);
    expect(c.showHeader).toBe(true);
    expect(c.title).toBeNull();
  });
  it("is lenient with odd values", () => {
    const c = normalizeStatusConfig({
      type: "x",
      show: ["hosts", "bogus"] as never,
      layout: "bogus" as never,
      tags: "ha-demo" as never,
      max_rows: -4,
      tap_action: { action: "url" },
    });
    expect(c.show).toEqual(["hosts"]);
    expect(c.layout).toBe("list");
    expect(c.tags).toEqual(["ha-demo"]);
    expect(c.maxRows).toBe(0);
    expect(c.tap).toBe("open-watchfor");
  });
  it("throws on a non-object", () => {
    expect(() => normalizeStatusConfig(null as never)).toThrow();
    expect(() => normalizeMonitorConfig(undefined as never)).toThrow();
  });
  it("tap aliases", () => {
    expect(normalizeTap("none")).toBe("none");
    expect(normalizeTap({ action: "more-info" })).toBe("more-info");
    expect(normalizeTap("nonsense")).toBe("more-info");
  });
  it("monitor + strategy configs", () => {
    expect(normalizeMonitorConfig({ type: "x", monitor_id: " abc ", show_sparkline: false })).toMatchObject({
      monitorId: "abc",
      showSparkline: false,
      showUptimeBar: true,
    });
    // v0.1 names map to v2 panels; the new hero is added for old configs.
    expect(normalizeStrategyConfig({ type: "custom:watchfor", sections: ["servers", "problems"] }).sections).toEqual(["hero", "attention", "hosts"]);
    expect(normalizeStrategyConfig({ type: "custom:watchfor", sections: ["monitors"] }).sections).toEqual(["monitors"]);
    expect(normalizeStrategyConfig(undefined).sections).toHaveLength(7);
    // "incidents" (v0.1) now means the open-incidents panel itself.
    expect(normalizeStrategyConfig({ type: "custom:watchfor", sections: ["problems", "incidents"] }).sections).toEqual(["hero", "incidents", "attention"]);
    // A v0.1 config with only "incidents" keeps its headline (search + tiles).
    expect(normalizeStrategyConfig({ type: "custom:watchfor", sections: ["incidents"] }).sections).toEqual(["hero", "incidents"]);
    // …but a v0.2+ choice without the headline stays as chosen.
    expect(normalizeStrategyConfig({ type: "custom:watchfor", sections: ["incidents", "monitors"] }).sections).toEqual(["incidents", "monitors"]);
  });
});

describe("Automate… (device automations from the detail dialog)", () => {
  it("offers what fits each kind and fills the device trigger", async () => {
    const { automateOptions, automateTarget, automationDraft } = await import("../src/automate");
    const { strings } = await import("../src/i18n");
    const { collectItems } = await import("../src/model");
    const en = strings("en");
    const items = collectItems(
      {
        entries: [
          {
            entry_id: "e",
            monitors: [
              { id: "w", name: "Website", status: "up", type: "http", ssl_days_left: 40, device_id: "dev-w" },
              { id: "d", name: "Domain", status: "up", type: "rdap", domain_days_left: 200, device_id: "dev-d" },
              { id: "x", name: "Old", status: "up", type: "http" },
            ],
            hosts: [{ id: "h", name: "nas", status: "online", device_id: "dev-h" }],
            watches: [{ id: "backups", name: "Backups", state: "ok", entity_id: "binary_sensor.backups", device_id: "dev-org" }],
          },
        ],
      },
      ALL,
    );
    const by = (name: string) => items.find((i) => i.name === name)!;
    expect(automateOptions(by("Website"), en).map((o) => o.type)).toEqual(["went_down", "recovered", "certificate_expires", "incident_opened"]);
    expect(automateOptions(by("Domain"), en).map((o) => o.type)).toEqual(["went_down", "recovered", "domain_expires", "incident_opened"]);
    expect(automateOptions(by("nas"), en).map((o) => o.type)).toEqual(["went_offline", "came_online", "disk_above"]);
    expect(automateOptions(by("Backups"), en).map((o) => o.type)).toEqual(["watch_problem", "watch_ok"]);
    // Older integrations send no device id: no menu.
    expect(automateTarget(by("Old"))).toBeNull();
    const web = by("Website");
    const target = automateTarget(web)!;
    const cert = automateOptions(web, en).find((o) => o.type === "certificate_expires")!;
    expect(automationDraft(web, target, cert, en)).toEqual({
      alias: "Website: certificate has 14 days or fewer left",
      description: "Started from the WatchFor dashboard.",
      triggers: [{ trigger: "device", domain: "watchfor", device_id: "dev-w", type: "certificate_expires", days: 14 }],
      conditions: [],
      actions: [],
    });
    // Stored by Home Assistant as typed text: plain spaces, never the display's no-break ones (QA batch 9).
    expect(/[\u00a0\u202f]/.test(String(automationDraft(web, target, cert, en).alias))).toBe(false);
    const watch = by("Backups");
    const wt = automateTarget(watch)!;
    expect(automationDraft(watch, wt, automateOptions(watch, en)[0]!, en).triggers).toEqual([
      { trigger: "device", domain: "watchfor", device_id: "dev-org", type: "watch_problem", entity_id: "binary_sensor.backups" },
    ]);
    expect(automateTarget({ ...watch, w: { ...(watch as { w: object }).w, entity_id: null } } as typeof watch)).toBeNull();
  });

  it("offers only the triggers Home Assistant has (a disabled entity has none)", async () => {
    const { automateOptions } = await import("../src/automate");
    const { strings } = await import("../src/i18n");
    const { collectItems } = await import("../src/model");
    const en = strings("en");
    const items = collectItems(
      {
        entries: [
          {
            entry_id: "e",
            monitors: [
              { id: "w", name: "Website", status: "up", type: "http", ssl_days_left: 40, device_id: "dev-w", triggers: ["went_down", "recovered", "incident_opened", "incident_resolved"] },
            ],
            hosts: [{ id: "h", name: "nas", status: "online", device_id: "dev-h", triggers: [] }],
            watches: [{ id: "backups", name: "Backups", state: "ok", entity_id: "binary_sensor.backups", device_id: "dev-org", triggers: ["watch_problem", "watch_ok"] }],
          },
        ],
      },
      ALL,
    );
    const by = (name: string) => items.find((i) => i.name === name)!;
    // The certificate sensor is disabled: no "certificate expires" item.
    expect(automateOptions(by("Website"), en).map((o) => o.type)).toEqual(["went_down", "recovered", "incident_opened"]);
    expect(automateOptions(by("nas"), en)).toEqual([]);
    expect(automateOptions(by("Backups"), en).map((o) => o.type)).toEqual(["watch_problem", "watch_ok"]);
  });
});

describe("a failing watch is red only when WatchFor treats it as critical", () => {
  it("colours by severity", async () => {
    const { watchItem } = await import("../src/model");
    const w = (severity: string | undefined) => watchItem("e", { id: "x", name: "X", state: "failing", severity } as never);
    expect(w("warning").severity).toBe("warning");
    expect(w("critical").severity).toBe("problem");
    // Older integrations send no severity: red, as before.
    expect(w(undefined).severity).toBe("problem");
    expect(watchItem("e", { id: "x", name: "X", state: "ok", severity: "warning" } as never).severity).toBe("ok");
  });
});
