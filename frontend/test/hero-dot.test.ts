import { describe, expect, it } from "vitest";
import { cantCheckItems } from "../src/cant-check";
import { homeWatch } from "../src/home-watch";
import { strings } from "../src/i18n";
import { detailSummary, detailSummaryShort, ownWatchReason, watchDetails, withSeverity } from "../src/groups";
import { goneStrings } from "../src/gone-i18n";
import { hostItem, hostReason, summarize, watchIsCritical } from "../src/model";
import {
  baseFor,
  checkingCount,
  computeKpis,
  heroAllGood,
  heroDot,
  homeHealth,
  hostCantRead,
  hostCheckOf,
  itemIncidents,
  soonExpiries,
  watchChecking,
} from "../src/overview";
import { attentionTone, healthTone, incidentRowTone, incidentsTone, watchesToLook } from "../src/section-tone";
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
  // As the panel gives it: Home health's "still checking" (the signal its tile, header and Needs attention read too).
  pending: checkingCount(homeHealth(b.items, { now: NOW, host: hostCheckOf(b.entries) })),
  // …and the host that can't read (it can't check).
  hostCant: hostCantRead(homeHealth(b.items, { now: NOW, host: hostCheckOf(b.entries) })),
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

// QA 0.7.1 (f1-fresh-t2, real HA): one rule during the start hold. The hero's dot was grey ("checking") while the Home
// health tile, its header and "Needs attention: All clear" were green. While Home health is still checking every one of
// them is grey; WatchFor's own monitors keep their real state; after the hold all agree again.
describe("the start hold: the hero, Home health's tile and header and Needs attention say the same", () => {
  const surfaces = (e: WfEntry) => {
    const b = baseFor({ entries: [e] }, { tags: [] }, t, "en", "en")!;
    const facts = factsOf(b);
    const h = homeHealth(b.items, { now: NOW, host: hostCheckOf(b.entries) });
    const dot = heroDot(b, { ...facts, available: true }).state;
    return {
      hero: dot === "ok" ? "success" : dot === "none" ? "neutral" : dot === "problem" ? "error" : dot,
      allGood: heroAllGood(b, facts),
      tile: healthTone(computeKpis(b).health, { look: watchesToLook(b.items) }),
      header: healthTone(h, { look: watchesToLook(b.items) }),
      attention: attentionTone({ problems: 0, warnings: 0, cant: [], checking: checkingCount(h), hostCant: hostCantRead(h) }),
      monitors: b.items.filter((i) => i.kind === "monitors").map((i) => i.severity),
      // The status card's summary (the same rule: overview.ts watchChecking).
      status: [b.summary.tone, b.summary.headline],
    };
  };
  const held = (pending: string, extra: Partial<WfWatch> = {}) => ({ state: "unknown", pending, ...extra }) as Partial<WfWatch>;
  const home = (watches: WfWatch[]) => entry({ watches: [W("alive", { kind: "preset" }), ...watches] });

  it.each([
    ["a fresh install (sensors not back yet)", home(["water", "door", "freezer"].map((id) => W(`watch_${id}`, held("sensors_unavailable", { reason: "Can't report right now (1): a sensor" }))))],
    ["just restarted (Device health held, a count of what is back)", home([W("device_health", { kind: "preset", ...held("starting", { back: 9, total: 12, back_unit: "devices" }) }), W("water")])],
    ["the first check", home([W("system_health", { kind: "preset", ...held("first_check") }), W("water")])],
    // The owner's rule: a check in its grace (a "for N minutes" watch counting, the Zigbee bridge's wait) reads the same.
    ["a check in its grace", home([W("watch_freezer", held("grace")), W("water")])],
    ["an older integration (no reason sent)", home([W("system_health", { kind: "preset", state: "unknown" })])],
  ])("%s: grey everywhere, never \"All good\" or \"All clear\"", (_name, e) => {
    const s = surfaces(e);
    expect([s.hero, s.tile, s.header, s.attention, s.allGood]).toEqual(["neutral", "neutral", "neutral", "neutral", false]);
    // QA 0.7.1: the status card too: grey "Checking", never a green "All good".
    expect(s.status).toEqual(["neutral", "Checking"]);
    // WatchFor's own monitors aren't held: their real state.
    expect(s.monitors).toEqual(["ok", "ok"]);
  });

  it("the status card asks the same rule (watchChecking): summarize with it says \"Checking\", without it as before", () => {
    const e = home([W("watch_freezer", held("sensors_unavailable")), W("water")]);
    const b = baseFor({ entries: [e] }, { tags: [] }, t, "en", "en")!;
    const payload: StatusPayload = { entries: [e] };
    const card = summarize(b.items, payload, { tagsOrTypesFiltered: false, checking: (i) => watchChecking(i, NOW) }, t);
    expect([card.tone, card.headline, card.checking]).toEqual(["neutral", "Checking", 1]);
    // In Lithuanian: its words.
    const lt = strings("lt");
    expect(summarize(b.items, payload, { tagsOrTypesFiltered: false, checking: (i) => watchChecking(i, NOW) }, lt).headline).toBe("Tikrinama");
    // Something worse still leads: a watch failing.
    const worse = home([W("watch_freezer", held("starting")), W("water", { state: "failing", severity: "critical" })]);
    const bw = baseFor({ entries: [worse] }, { tags: [] }, t, "en", "en")!;
    expect(bw.summary.tone).toBe("error");
    // A watch that can't check (sensors unavailable for a while) is no "checking" that never ends.
    const cant = home([W("watch_freezer", held("sensors_unavailable", { cant_check: [{ entity_id: "sensor.f", name: "F", since: ago(60) }] } as Partial<WfWatch>)), W("water")]);
    const bc = baseFor({ entries: [cant] }, { tags: [] }, t, "en", "en")!;
    expect(bc.items.filter((i) => watchChecking(i, NOW))).toEqual([]);
    expect(bc.summary.headline).not.toBe("Checking");
  });

  // The host as one of Home health's checks: before its first reading it is "checking" (grey), never OK; read, green.
  const host = (over: Record<string, unknown>) =>
    entry({
      watches: [W("alive", { kind: "preset" }), W("water")],
      host: { source: "supervisor", enabled: true, check: true, unavailable: null, verdicts: {}, status: "unknown", reading: null, ...over },
    } as unknown as Partial<WfEntry>);
  it("the host's first reading: checking, grey everywhere; read: green; one it can't read is no \"checking\"", () => {
    const first = host({});
    const b = baseFor({ entries: [first] }, { tags: [] }, t, "en", "en")!;
    const h = homeHealth(b.items, { now: NOW, host: hostCheckOf(b.entries) });
    expect([h.host, h.ok, h.total, checkingCount(h)]).toEqual(["checking", 2, 3, 1]);
    const s = surfaces(first);
    expect([s.hero, s.tile, s.header, s.attention, s.allGood]).toEqual(["neutral", "neutral", "neutral", "neutral", false]);
    const read = surfaces(host({ status: "ok", reading: { cpu_pct: 12, mem_pct: 41, disk_pct: 63, sampled_at: ago(1) } }));
    expect([read.hero, read.tile, read.header, read.attention, read.allGood]).toEqual(["success", "success", "success", "success", true]);
    const denied = baseFor({ entries: [host({ unavailable: "permission" })] }, { tags: [] }, t, "en", "en")!;
    const hd = homeHealth(denied.items, { now: NOW, host: hostCheckOf(denied.entries) });
    expect([hd.host, checkingCount(hd), hostCantRead(hd)]).toEqual(["unknown", 0, true]);
  });

  // QA 0.7.1 (owner): a host the integration can't read (access refused, an error) counted green in Home health and the
  // hero said "All good". It can't check: grey (a system check, never Safety), never green or "All good".
  it("a host it can't read: can't check, grey everywhere, never green or \"All good\"", () => {
    for (const unavailable of ["permission", "error"]) {
      const s = surfaces(host({ unavailable }));
      expect([s.hero, s.tile, s.header, s.attention, s.allGood], unavailable).toEqual(["neutral", "neutral", "neutral", "neutral", false]);
    }
    // Worse still wins: a watch failing is amber with it.
    const warn = surfaces(
      entry({
        watches: [W("alive", { kind: "preset" }), W("water", { state: "failing", severity: "warning" })],
        host: { source: "supervisor", enabled: true, check: true, unavailable: "error", verdicts: {}, status: "unknown", reading: null },
      } as unknown as Partial<WfEntry>),
    );
    expect([warn.tile, warn.header]).toEqual(["warning", "warning"]);
    // Paused (switched off) is no "can't read".
    const paused = homeHealth([], { now: NOW, host: { status: "paused", first: false } });
    expect([paused.host, hostCantRead(paused)]).toEqual(["paused", false]);
  });

  it("after the hold: green everywhere again", () => {
    const s = surfaces(home([W("device_health", { kind: "preset" }), W("water"), W("door")]));
    expect([s.hero, s.tile, s.header, s.attention, s.allGood]).toEqual(["success", "success", "success", "success", true]);
    expect(s.status).toEqual(["success", "All good"]);
  });

  it("worse still wins during the hold: a site down is red, a held watch never hides it", () => {
    const e = entry({ monitors: [M("web", { status: "down" }), M("api")], watches: [W("alive", { kind: "preset" }), W("device_health", { kind: "preset", ...held("starting") })] });
    expect(surfaces(e).hero).toBe("error");
  });

  it("a watch WatchFor judges (a schedule) or one with nothing left to check is no \"checking\" that never ends", () => {
    for (const pending of ["schedule", "nothing_to_check", "sensors_gone"]) {
      const e = home([W("water"), W("nightly", held(pending))]);
      const b = baseFor({ entries: [e] }, { tags: [] }, t, "en", "en")!;
      expect(homeHealth(b.items, { now: NOW }).pending, pending).toEqual(["nightly"]);
      expect(homeHealth(b.items, { now: NOW }).checking, pending).toEqual([]);
      const s = surfaces(e);
      expect([s.hero, s.tile, s.header, s.attention], pending).toEqual(["success", "success", "success", "success"]);
    }
  });
});

// QA 0.7.1 (real HA): "1 problem: Door or window left open — 1 problem (incident open)". The watch as the integration
// sends it (taken from a real watchfor/status), with WatchFor's incident on its check: the hero names the watch and
// what its sensor says, once.
describe("a watch of your own: the hero names it and its reason once", () => {
  const door = {
    id: "watch_door01",
    name: "Door or window left open",
    kind: "custom",
    state: "failing",
    reason: "Hall door Contact: open",
    check_names: ["Door or window left open"],
    check_keys: ["watch_door01"],
    severity: "warning",
    missing: [],
    icon: "mdi:door",
    icon_hint: "door",
    problems: 1,
    items: [{ kind: "entity", ok: false, name: "Hall door Contact", since: ago(9), state: "Open", entity_id: "binary_sensor.hall_door_contact", icon: "mdi:door-open" }],
    sensors_gone: [],
    cant_report: [],
    waiting: false,
    safety: false,
    cant_check: [],
  } as unknown as WfWatch;
  const incident = {
    id: 5120,
    title: "Door or window left open",
    rule_name: "Door or window left open",
    check_key: "watch_door01",
    monitor_id: "home",
    monitor_name: "Maple Street",
    severity: "critical",
    acknowledged: false,
    started_at: ago(9),
    reason: "Hall door Contact: open",
  };
  const b = baseFor({ entries: [entry({ watches: [W("alive", { kind: "preset" }), door], incidents: [incident] } as unknown as Partial<WfEntry>)] }, { tags: [] }, t, "en", "en")!;
  const item = b.items.find((i) => i.name === "Door or window left open")!;

  it("its words are its sensor's, never a count that repeats the headline", () => {
    expect(item.kind === "watches" && item.severity).toBe("problem");
    expect(itemIncidents(b, item)).toMatchObject({ count: 1, acked: false });
    // The count was what the hero used: "1 problem", as the headline's own "1 problem:".
    expect(detailSummary(b.details.get(item.key)!, t)).toBe("1 problem");
    const what = item.kind === "watches" ? ownWatchReason(item.w) : null;
    expect(what).toBe("Hall door Contact: open");
    const headline = t.headOne(item.name, what!);
    expect(headline).toBe("1 problem: Door or window left open — Hall door Contact: open");
    expect(headline.match(/1\sproblem/g)).toHaveLength(1);
  });

  it("a preset keeps its count (\"4 low batteries\"); a watch not failing, or without words, has none", () => {
    expect(ownWatchReason({ kind: "preset", state: "failing", reason: "Low batteries (4): …" })).toBeNull();
    expect(ownWatchReason({ kind: "custom", state: "ok", reason: "Hall door Contact: closed" })).toBeNull();
    expect(ownWatchReason({ kind: "custom", state: "failing", reason: "  " })).toBeNull();
    expect(ownWatchReason({ kind: "custom", state: "failing", reason: null })).toBeNull();
  });
});

// QA 0.7.1 (real HA): the hero's "Also needs attention" said "qa-ha071-host — Online" for a server listed for its CPU.
// One wording for its row and the hero's lists: the reading past its limit, else its status.
describe("a server's reason: the same in the hero's lists as on its row", () => {
  const host = (extra: Record<string, unknown>) => hostItem("e", { id: "h", name: "qa-ha071-host", status: "online", cpu_pct: 12, mem_pct: 40, disk_pct: 50, ...extra } as never);
  it("its reading past the limit, never \"Online\"", () => {
    expect(hostReason(host({ cpu_pct: 97 }), t, "en", "en")).toBe("CPU 97%");
    expect(hostReason(host({ disk_pct: 93 }), t, "en", "en")).toBe("Disk 93%");
    expect(hostReason(host({ cpu_pct: 97 }), strings("lt"), "lt", "lt")).toMatch(/^CPU 97\s%$/);
  });
  it("else its status (offline, or online when nothing is past a limit)", () => {
    expect(hostReason(host({ status: "offline", cpu_pct: 97 }), t, "en", "en")).toBe("Offline");
    expect(hostReason(host({}), t, "en", "en")).toBe("Online");
  });
});

// QA 0.7.1 (real HA): one severity per problem. The Freezer's stored "How urgent" was Critical in Home Assistant: the
// hero, Home health and its tile were red while WatchFor's incident and the Open incidents tile were amber. The card
// follows WatchFor: its open incident's severity (nobody on it yet), else WatchFor's for the watch (the integration
// sends it by the check's group: Safety critical, the rest a warning), never the stored option.
describe("one severity per problem: WatchFor's, on every surface", () => {
  const freezer = (severity: string, extra: Partial<WfWatch> = {}) =>
    W("watch_freezer", { name: "Freezer too warm", state: "failing", severity, reason: "Freezer: -5 °C", problems: 1, check_keys: ["watch_freezer"], ...extra } as Partial<WfWatch>);
  const leak = (severity: string) =>
    W("leak", { name: "Water leak", state: "failing", severity, safety: true, reason: "Bathroom leak sensor: wet", problems: 1, check_keys: ["leak"] } as Partial<WfWatch>);
  const inc = (key: string, severity: string, acknowledged = false) => ({
    id: key === "leak" ? 7102 : 7103,
    title: key,
    rule_name: key,
    check_key: key,
    monitor_id: "home",
    monitor_name: "Maple Street",
    severity,
    acknowledged,
    started_at: ago(12),
  });
  const colours = (watches: WfWatch[], incidents: ReturnType<typeof inc>[]) => {
    const b = baseFor({ entries: [entry({ watches: [W("alive", { kind: "preset" }), ...watches], incidents } as unknown as Partial<WfEntry>)] }, { tags: [] }, t, "en", "en")!;
    const items = b.items.filter((i) => i.kind === "watches" && i.watchState === "failing");
    const facts = { host: false, cant: cantCheckItems(b.items, NOW), watched: homeWatch(b.entries).state === "watched" };
    const dot = heroDot(b, { ...facts, available: true }).state;
    const h = homeHealth(b.items, { now: NOW });
    const tone = (x: string) => (x === "problem" || x === "error" ? "red" : x === "warning" ? "amber" : x === "acked" || x === "work" ? "blue" : x);
    return {
      hero: tone(dot),
      tile: tone(healthTone(computeKpis(b).health, { look: watchesToLook(b.items) })),
      header: tone(healthTone(h, { look: watchesToLook(b.items) })),
      watch: items.map((i) => tone(i.severity)),
      attention: tone(attentionTone({ problems: items.filter((i) => i.severity === "problem").length, warnings: items.filter((i) => i.severity === "warning").length, cant: [] })),
      incidents: tone(incidentsTone(b.incidents)),
      rows: b.incidents.map((r) => tone(incidentRowTone(r))),
    };
  };
  it.each([
    // [case, watches, incidents, colour everywhere]
    ["stored Critical (an integration that still sends it), WatchFor's incident a warning → amber", [freezer("critical")], [inc("watch_freezer", "warning")], "amber"],
    ["WatchFor's severity for the watch (a warning), no incident yet → amber", [freezer("warning")], [], "amber"],
    ["WatchFor's severity a warning, its incident a warning → amber", [freezer("warning")], [inc("watch_freezer", "warning")], "amber"],
    ["a Safety watch: critical, its incident critical → red", [leak("critical")], [inc("leak", "critical")], "red"],
    ["a Safety watch before its incident opens → red", [leak("critical")], [], "red"],
    ["WatchFor raised it to critical (its incident critical) → red", [freezer("warning")], [inc("watch_freezer", "critical")], "red"],
  ] as const)("%s", (_name, watches, incidents, colour) => {
    const c = colours([...watches], [...incidents]);
    expect([c.hero, c.tile, c.header, c.attention, ...c.watch]).toEqual([colour, colour, colour, colour, ...watches.map(() => colour)]);
    // WatchFor's own surfaces agree (an open incident).
    if (incidents.length) expect([c.incidents, ...c.rows]).toEqual([colour, colour]);
  });

  it("the one rule: an open incident nobody is on says it; else WatchFor's for the watch; an older integration: red", () => {
    expect(watchIsCritical({ severity: "critical" }, [{ acknowledged: false, severity: "warning" }])).toBe(false);
    expect(watchIsCritical({ severity: "warning" }, [{ acknowledged: false, severity: "warning" }, { acknowledged: false, severity: "critical" }])).toBe(true);
    // Someone is on it: WatchFor's for the watch again.
    expect(watchIsCritical({ severity: "warning" }, [{ acknowledged: true, severity: "critical" }])).toBe(false);
    expect(watchIsCritical({ severity: "critical" }, [])).toBe(true);
    expect(watchIsCritical({ severity: "info" }, [])).toBe(false);
    expect(watchIsCritical({}, [])).toBe(true);
  });
});

// QA 0.7.1 (owner): a watch of your own failing as a warning said "1 problem" on its Needs attention row and its Home
// health tile while the hero and the tile's value said "needs attention" (amber). One set of words: "problem" only when
// WatchFor alerts on it as critical.
describe("a watch's counts in WatchFor's severity: \"1 problem\" only when critical", () => {
  const freezer = (severity: string, incidents: unknown[] = []) =>
    entry({
      watches: [
        W("alive", { kind: "preset" }),
        W("watch_freezer", {
          name: "Freezer too warm",
          state: "failing",
          severity,
          reason: "Freezer thermometer: -5 °C",
          problems: 1,
          items: [{ kind: "entity", name: "Freezer thermometer", value: -5, unit: "°C", entity_id: "sensor.freezer" }],
          check_keys: ["watch_freezer"],
        } as Partial<WfWatch>),
      ],
      incidents,
    } as unknown as Partial<WfEntry>);
  const words = (e: WfEntry, lang = "en") => {
    const tt = strings(lang);
    const b = baseFor({ entries: [e] }, { tags: [] }, tt, lang, lang)!;
    const i = b.items.find((x) => x.kind === "watches" && x.w.id === "watch_freezer")!;
    const d = b.details.get(i.key)!;
    // The Needs attention row (detailSummary) and the Home health tile (detailSummaryShort) read these.
    return { severity: i.severity, row: detailSummary(d, tt), tile: detailSummaryShort(d, tt, goneStrings(lang).offlineShort) };
  };
  it.each([
    ["a warning", freezer("warning"), "warning", "1 needs attention"],
    ["stored critical, WatchFor's incident a warning (nobody on it)", freezer("critical", [{ id: 1, check_key: "watch_freezer", monitor_id: "home", severity: "warning", acknowledged: false, title: "Freezer too warm", rule_name: "Freezer too warm", started_at: ago(5) }]), "warning", "1 needs attention"],
    ["critical", freezer("critical"), "problem", "1 problem"],
  ] as const)("%s: %s", (_name, e, severity, said) => {
    const w = words(e);
    expect([w.severity, w.row, w.tile]).toEqual([severity, said, said]);
  });
  it("in Lithuanian: its words, and Device health's counts keep theirs", () => {
    expect(words(freezer("warning"), "lt").row).toBe(strings("lt").needAttention(1));
    expect(words(freezer("critical"), "lt").row).toBe(strings("lt").problems(1));
    const dh = watchDetails(W("device_health", { kind: "preset", state: "failing", items: [{ kind: "offline", name: "TV" }] } as Partial<WfWatch>), NOW)!;
    expect(detailSummary(withSeverity(dh, false)!, t)).toBe("1 device offline");
    // No item to ask (an older caller): as before.
    expect(detailSummary(watchDetails(W("x", { state: "failing", items: [{ kind: "entity", name: "X" }] } as Partial<WfWatch>), NOW)!, t)).toBe("1 problem");
  });
});
