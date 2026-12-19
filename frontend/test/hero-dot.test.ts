import { describe, expect, it } from "vitest";
import { cantCheckItems } from "../src/cant-check";
import { homeWatch } from "../src/home-watch";
import { strings } from "../src/i18n";
import { baseFor, heroAllGood, heroDot, homeHealth, itemIncidents, soonExpiries } from "../src/overview";
import { healthTone, incidentRowTone, incidentsTone, watchesToLook } from "../src/section-tone";
import type { StatusPayload, WfEntry, WfMonitor, WfWatch } from "../src/types";

const t = strings("en");
const NOW = Date.now();
const ago = (min: number) => new Date(NOW - min * 60_000).toISOString();
const M = (id: string, extra: Partial<WfMonitor> = {}): WfMonitor => ({ id, name: id, status: "up", type: "http", ...extra });
const W = (id: string, extra: Partial<WfWatch> = {}): WfWatch => ({ id, name: id, kind: "custom", state: "ok", ...extra }) as WfWatch;

/** A home's entry: monitors up, watches OK, watched by WatchFor; each scenario changes one thing. */
const entry = (over: Partial<WfEntry> = {}): WfEntry =>
  ({
    entry_id: "e",
    home: { state: "active", monitor_id: "home" },
    monitors: [M("web"), M("api", { type: "http" })],
    watches: [W("alive", { kind: "preset" }), W("water", { safety: true }), W("backups", { kind: "preset" })],
    incidents: [],
    ...over,
  }) as unknown as WfEntry;

const SCENARIOS: [string, WfEntry][] = [
  ["all OK", entry()],
  ["coming up only (a certificate in 21 days)", entry({ monitors: [M("web"), M("cert", { type: "ssl", name: "shop certificate", target: "shop.example", ssl_days_left: 21 })] })],
  ["a warning (a slow API)", entry({ monitors: [M("web"), M("api", { status: "degraded" })] })],
  ["critical (a site down)", entry({ monitors: [M("web", { status: "down" }), M("api")] })],
  [
    "can't check (a Safety watch's sensor offline)",
    entry({ watches: [W("alive", { kind: "preset" }), W("water", { safety: true, state: "unknown", pending: "sensors_unavailable", cant_check: [{ entity_id: "binary_sensor.leak", name: "Leak", since: ago(30) }] } as Partial<WfWatch>)] }),
  ],
  ["held (wet when last seen, the alarm stands)", entry({ watches: [W("water", { state: "failing", severity: "critical", alarm_offline: [{ entity_id: "binary_sensor.leak", name: "Leak", since: ago(9), last: "wet" }] })] })],
  ["start hold (checks again at …)", entry({ watches: [W("alive", { kind: "preset" }), W("system_health", { kind: "preset", state: "unknown", pending: "starting" } as Partial<WfWatch>)] })],
  ["no home (nothing watches it from outside)", entry({ home: null } as Partial<WfEntry>)],
  ["waiting for a slot", entry({ home: { state: "waiting_for_slot", monitor_id: "home" } } as Partial<WfEntry>)],
  // QA 0.7.1 (stage, a fresh install): three watches whose sensors are unavailable, not "can't check" yet.
  [
    "a fresh install, sensors unavailable",
    entry({
      watches: [
        W("alive", { kind: "preset" }),
        W("backups", { kind: "preset" }),
        ...["water", "door", "freezer"].map((id) => W(`watch_${id}`, { state: "unknown", pending: "sensors_unavailable", reason: "Can't report right now (1): a sensor" } as Partial<WfWatch>)),
      ],
    }),
  ],
];

/** The hero's facts, as the panel gives them. */
const factsOf = (b: NonNullable<ReturnType<typeof baseFor>>) => ({
  host: false,
  cant: cantCheckItems(b.items, NOW),
  watched: homeWatch(b.entries).state === "watched",
  pending: homeHealth(b.items, { now: NOW }).pending.length,
});

describe("the hero's dot and its words never disagree (0.7.1)", () => {
  it.each(SCENARIOS)("%s", (_name, e) => {
    const payload: StatusPayload = { entries: [e] };
    const b = baseFor(payload, { tags: [] }, t, "en", "en")!;
    const facts = factsOf(b);
    const dot = heroDot(b, { ...facts, available: true });
    const allGood = heroAllGood(b, facts);
    // Never "All good" with an amber or red dot …
    if (allGood) expect(dot.state === "ok" || dot.state === "none", `${_name}: ${dot.state}`).toBe(true);
    // … and an amber or red dot always has its reason in words (the hero takes a branch that names it).
    if (dot.state === "warning" || dot.state === "problem") expect(allGood, `${_name}: ${dot.state}`).toBe(false);
  });

  it("the cases themselves: green only when all is fine; coming up is a calm amber, named", () => {
    const of = (e: WfEntry) => {
      const b = baseFor({ entries: [e] }, { tags: [] }, t, "en", "en")!;
      const facts = factsOf(b);
      return { b, dot: heroDot(b, { ...facts, available: true }), allGood: heroAllGood(b, facts) };
    };
    const [ok, soon, warn, crit, cant, held, start, none, waiting, fresh] = SCENARIOS.map(([, e]) => of(e));
    expect([ok!.dot.state, ok!.allGood]).toEqual(["ok", true]);
    expect([soon!.dot, soon!.allGood, soonExpiries(soon!.b).map((x) => x.days)]).toEqual([{ state: "warning", ping: false }, false, [21]]);
    expect([warn!.dot.state, warn!.allGood]).toEqual(["warning", false]);
    expect([crit!.dot.state, crit!.allGood]).toEqual(["problem", false]);
    expect([cant!.dot.state, cant!.allGood]).toEqual(["warning", false]);
    expect([held!.dot.state, held!.allGood]).toEqual(["problem", false]);
    expect([none!.dot.state, none!.allGood]).toEqual(["warning", false]);
    expect([waiting!.dot.state, waiting!.allGood]).toEqual(["warning", false]);
    // QA 0.7.1: not judged yet (Home Assistant starting; a fresh install's unavailable sensors): never "All good",
    // never green (a calm grey: nothing is wrong yet, nothing is known to be fine either).
    expect([start!.dot, start!.allGood]).toEqual([{ state: "none", ping: false }, false]);
    expect([fresh!.dot, fresh!.allGood]).toEqual([{ state: "none", ping: false }, false]);
    const h = homeHealth(fresh!.b.items, { now: NOW });
    expect([h.ok, h.total, [...h.pending].sort()]).toEqual([2, 5, ["watch_door", "watch_freezer", "watch_water"]]);
    // A crossed host limit: amber, and the hero names it (never "All good").
    const host = { host: true, cant: [], watched: true };
    expect(heroDot(ok!.b, { ...host, available: true }).state).toBe("warning");
    expect(heroAllGood(ok!.b, host)).toBe(false);
    // No connection: grey.
    expect(heroDot(ok!.b, { host: false, cant: [], watched: true, available: false }).state).toBe("none");
  });
});

// QA r8 (real HA): a low battery is a WatchFor incident with severity "info". The hero dot, the Open incidents tile,
// the incident's row and its section header read the severity one way, as the integration's history bars do: missing
// or "critical" is red; "warning", "info" (anything else) amber. Home health follows the same incident.
describe("an incident's severity: red only when critical (or missing), one rule on every surface", () => {
  // As the integration sends it (home mode): Device health failing with one low battery, its incident on the home's
  // monitor, nobody acknowledged it.
  const lowBattery = (severity: string | undefined): WfEntry =>
    entry({
      home: { state: "active", mode: "home", monitor_id: "mon-home" },
      watches: [
        W("alive", { kind: "preset" }),
        W("device_health", {
          kind: "preset",
          state: "failing",
          severity: "warning",
          reason: "Low batteries (1): Kitchen motion sensor 4 %",
          problems: 1,
          check_names: ["Devices offline", "Batteries low", "Batteries critical"],
        } as Partial<WfWatch>),
      ],
      incidents: [
        {
          id: 5104,
          title: "Batteries low",
          rule_name: "Batteries low",
          monitor_id: "mon-home",
          monitor_name: "Linden Cottage",
          ...(severity === undefined ? {} : { severity }),
          acknowledged: false,
          started_at: ago(12),
          reason: "Kitchen motion sensor 4 %",
          url: "https://watchfor.io/dashboard/organization/incidents/5104",
        },
      ],
    } as unknown as Partial<WfEntry>);

  it.each([
    ["critical", "critical", "red"],
    ["warning", "warning", "amber"],
    ["info (a low battery)", "info", "amber"],
    ["missing (older data)", undefined, "red"],
    ["empty", "", "red"],
  ] as const)("%s → %s", (_name, severity, colour) => {
    const b = baseFor({ entries: [lowBattery(severity)] }, { tags: [] }, t, "en", "en")!;
    const red = colour === "red";
    // The hero's dot and its screen-reader word.
    const facts = { host: false, cant: cantCheckItems(b.items, NOW), watched: homeWatch(b.entries).state === "watched" };
    const dot = heroDot(b, { ...facts, available: true });
    expect(dot).toEqual({ state: red ? "problem" : "warning", ping: true });
    expect(t.pulse[dot.state]).toBe(red ? "Problem" : "Needs attention");
    expect(heroAllGood(b, facts)).toBe(false);
    // The Open incidents tile (with its counts), the section's header icon, the incident's own row.
    const open = { open: b.incidents.length, acked: 0 };
    expect(incidentsTone(b.incidents, open)).toBe(red ? "error" : "warning");
    expect(incidentsTone(b.incidents)).toBe(red ? "error" : "warning");
    expect(b.incidents.map(incidentRowTone)).toEqual([red ? "error" : "warning"]);
    // Home health: Device health (set to warn) turns red only with a critical incident nobody acknowledged.
    const dh = b.items.find((i) => i.kind === "watches" && i.id === "device_health")!;
    expect(dh.severity).toBe(red ? "problem" : "warning");
    expect(itemIncidents(b, dh)!.critical).toBe(red);
    expect(healthTone(homeHealth(b.items, { now: NOW }), { look: watchesToLook(b.items) })).toBe(red ? "error" : "warning");
  });

  it("real HA (r5): 'Low batteries' (info) and 'System health' (warning) open: both rows amber, the dot amber", () => {
    const e = lowBattery("info");
    e.watches = [
      ...e.watches!,
      W("system_health", { kind: "preset", state: "failing", severity: "warning", reason: "3 open repairs", problems: 3, check_names: ["System health"] } as Partial<WfWatch>),
    ];
    e.incidents = [
      { ...e.incidents![0]!, title: "Low batteries", rule_name: "Batteries low" },
      {
        id: 5105,
        title: "System health",
        rule_name: "System health",
        monitor_id: "mon-home",
        monitor_name: "Linden Cottage",
        severity: "warning",
        acknowledged: false,
        started_at: ago(30),
        reason: "3 open repairs",
        url: "https://watchfor.io/dashboard/organization/incidents/5105",
      },
    ] as WfEntry["incidents"];
    const b = baseFor({ entries: [e] }, { tags: [] }, t, "en", "en")!;
    // Newest first; never one red beside one amber.
    expect(b.incidents.map((r) => [r.title, incidentRowTone(r)])).toEqual([
      ["Low batteries", "warning"],
      ["System health", "warning"],
    ]);
    const facts = { host: false, cant: cantCheckItems(b.items, NOW), watched: homeWatch(b.entries).state === "watched" };
    const dot = heroDot(b, { ...facts, available: true });
    expect(dot).toEqual({ state: "warning", ping: true });
    expect(t.pulse[dot.state]).toBe("Needs attention");
    expect(incidentsTone(b.incidents, { open: 2, acked: 0 })).toBe("warning");
    // Two watches need attention, neither critical: amber, and named ("2 need attention").
    expect(b.items.filter((i) => i.kind === "watches" && i.severity === "warning").map((i) => i.name).sort()).toEqual(["device_health", "system_health"]);
    expect(b.items.some((i) => i.severity === "problem")).toBe(false);
    expect(heroAllGood(b, facts)).toBe(false);
  });

  it("once acknowledged, any severity is blue (someone's on it), the dot calm", () => {
    for (const severity of ["critical", "warning", "info", undefined]) {
      const e = lowBattery(severity);
      e.incidents = e.incidents!.map((x) => ({ ...x, acknowledged: true }));
      const b = baseFor({ entries: [e] }, { tags: [] }, t, "en", "en")!;
      expect(incidentsTone(b.incidents), String(severity)).toBe("work");
      expect(b.incidents.map(incidentRowTone), String(severity)).toEqual(["work"]);
    }
  });
});
