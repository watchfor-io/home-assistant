import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  attentionBadgeTone,
  attentionRows,
  attentionSummary,
  badgeDot,
  countedRows,
  isDigestIncident,
  ruleOf,
  unackedCritical,
  type AttentionRow,
} from "../src/attention";
import { ATTENTION_LANGS, attentionStrings } from "../src/attention-i18n";
import { buildDashboard } from "../src/dashboard";
import type { Ghost } from "../src/ignore";
import { LANGS, strings } from "../src/i18n";
import { itemPhrase } from "../src/item-phrase";
import { SEVERITY_RANK, type Item } from "../src/model";
import { baseFor, FILTER_PANELS, panelInFilter, type Base, type IncidentRow } from "../src/overview";
import type { StatusPayload, WfEntry, WfWatch } from "../src/types";

/*
 * 0.7.5 (owner, final mockup): Needs attention is one block with its open incidents in it. One row is one incident or
 * one problem with no incident; Device health's checks are rows of their own. Built from the real payload
 * (harness/fixtures/real/status.json: its Device health watch, battery item and list, its check keys, its home monitor,
 * its monitor incident "Mail server: Down"), a device offline shaped as the integration sends one (report.py card_items).
 */

const HERE = dirname(fileURLToPath(import.meta.url));
const REAL = JSON.parse(readFileSync(join(HERE, "../harness/fixtures/real/status.json"), "utf8")).result as StatusPayload;
const NOW = Date.parse("2026-12-19T16:40:00Z");
const at = (min: number) => new Date(NOW - min * 60_000).toISOString();
const plain = (s: string) => s.replace(/\u00a0/g, " ");

const realEntry = REAL.entries![0]!;
const realDh = realEntry.watches!.find((w) => w.id === "device_health")!;
const battery = (name: string, value: number, n: number) => ({ ...structuredClone(realDh.items![0]!), name, value, entity_id: `sensor.b${n}`, device_id: `feed00000000000000000000000000${50 + n}` });
const offline = (name: string, n: number) => ({
  kind: "offline",
  ok: false,
  name,
  since: at(8 * 60 + 32 - n),
  entity_id: `switch.${name.toLowerCase().replace(/[^a-z0-9]+/g, "_")}`,
  device_id: `feed00000000000000000000000001${String(n).padStart(2, "0")}`,
  icon: "mdi:power-socket-eu",
  integration: "mqtt",
});
const HOME = realEntry.home!.monitor_id!;
const incident = (id: number, key: string | null, rule: string, extra: Record<string, unknown> = {}) => ({
  id,
  title: `Riverside apartment: ${rule}`,
  monitor_id: HOME,
  monitor_name: "Riverside apartment",
  rule_name: rule,
  check_key: key,
  severity: "warning",
  acknowledged: false,
  started_at: at(8 * 60 + 32),
  reason: null,
  url: `https://watchfor.io/dashboard/organization/incidents/${id}`,
  ...extra,
});
const OFF = (extra: Record<string, unknown> = {}) => incident(7501, "devices_offline", "Devices offline", extra);
/** The capture's own monitor incident ("Mail server: Down", critical, acknowledged). */
const MAIL = realEntry.incidents![0]!;

function scene(items: unknown[], incidents: unknown[], watch: Partial<WfWatch> = {}): StatusPayload {
  const entry = structuredClone(realEntry) as WfEntry;
  entry.incidents = incidents as WfEntry["incidents"];
  entry.watches = entry.watches!.map((w) =>
    w.id === "device_health" ? { ...w, state: items.length ? "failing" : "ok", problems: items.length, items: items as WfWatch["items"], ...watch } : w,
  );
  return { entries: [entry] };
}

function model(payload: StatusPayload, opts: { lang?: string; problems?: boolean; ghosts?: (k: string) => Ghost[]; incidents?: (b: Base) => IncidentRow[] } = {}) {
  const lang = opts.lang ?? "en";
  const t = strings(lang);
  const b = baseFor(payload, { tags: [] }, t, undefined, lang)!;
  const ctx = { t, lang, now: NOW, details: b.details, time: () => null };
  const rows = attentionRows({
    details: b.details,
    incidents: opts.incidents ? opts.incidents(b) : b.incidents,
    // The panel leaves out a watch that can't check (its own line); the capture's Water leak is one.
    items: b.items.filter((i) => !(i.kind === "watches" && (i.w.cant_check?.length ?? 0) > 0)),
    problems: opts.problems ?? true,
    ghosts: opts.ghosts ?? (() => []),
    phrase: (i: Item) => itemPhrase(i, ctx),
    order: (a: Item, c: Item) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[c.severity] || a.name.localeCompare(c.name),
    sourceOf: (r) => `WatchFor › ${r.monitorName ?? r.title}`,
    t,
    lang,
  });
  return { rows, b };
}
const title = (r: AttentionRow) => plain(`${r.title.thing}${r.title.status ? `${r.title.sep}${r.title.status}` : ""}`);
const dhRows = (rows: AttentionRow[]) => rows.filter((r) => r.item?.kind === "watches" && r.item.w.id === "device_health");

describe("0.7.5 Needs attention: the row model (attention.ts)", () => {
  it("the owner's case: one device offline with its incident — the device is the title, no line under it", () => {
    const { rows } = model(scene([offline("Aquarium plug", 0)], [OFF()]));
    const [r] = dhRows(rows);
    expect(r!.incident?.id).toBe(7501);
    expect(title(r!)).toBe("Aquarium plug offline");
    expect(r!.title.status).toBe("offline");
    expect(r!.source).toBe("Device health");
    expect(r!.check).toBe("devices_offline");
    expect(r!.single?.name).toBe("Aquarium plug");
    expect(r!.lines).toEqual([]);
    expect(r!.critical).toBe(false);
    expect(r!.acked).toBe(false);
  });

  it("two devices: '2 devices offline', each device a line under it (its own Ignore)", () => {
    const { rows } = model(scene([offline("Aquarium plug", 0), offline("Garage smart plug", 1)], [OFF()]));
    const [r] = dhRows(rows);
    expect(title(r!)).toBe("2 devices offline");
    expect(r!.single).toBeNull();
    expect(r!.lines.map((x) => x.name)).toEqual(["Aquarium plug", "Garage smart plug"]);
  });

  it("low batteries with no incident (digest-level): a problem row of their own, '2 batteries low', from 'Low batteries'", () => {
    const { rows } = model(scene([offline("Aquarium plug", 0), offline("Garage smart plug", 1), battery("Kitchen door sensor", 12, 1), battery("Hallway motion sensor", 15, 2)], [OFF()]));
    const [inc, bat] = dhRows(rows);
    expect(title(inc!)).toBe("2 devices offline");
    expect(inc!.lines).toHaveLength(2);
    expect(bat!.incident).toBeNull();
    expect(title(bat!)).toBe("2 batteries low");
    expect(bat!.source).toBe("Low batteries");
    expect(bat!.check).toBe("batteries_low");
    expect(bat!.lines.map((x) => x.value)).toEqual(["12\u00a0%", "15\u00a0%"]);
    // Never "in the daily digest", "No incident" or "Not acknowledged": nothing of the kind in any row.
    for (const r of rows) expect(JSON.stringify([r.title, r.source])).not.toMatch(/digest|No incident|Not acknowledged/i);
  });

  it("a digest-level incident (low batteries, severity info, as WatchFor opens it): a problem row, never an incident's", () => {
    const low = incident(7503, "batteries_low", "Low batteries", { severity: "info", started_at: at(2 * 24 * 60 + 40) });
    const { rows } = model(scene([offline("Aquarium plug", 0), battery("Kitchen door sensor", 12, 1), battery("Hallway motion sensor", 15, 2)], [OFF(), low]));
    const [inc, bat] = dhRows(rows);
    expect(inc!.incident?.id).toBe(7501);
    expect(inc!.digest).toBe(false);
    expect(bat!.incident?.id).toBe(7503);
    expect(bat!.digest).toBe(true);
    expect(bat!.critical).toBe(false);
    expect(title(bat!)).toBe("2 batteries low");
    expect(bat!.source).toBe("Low batteries");
    // Counted as one more, never as an incident.
    expect(attentionSummary(dhRows(rows), 0, "en")).toBe("1 incident · 1 more");
    expect(attentionSummary([bat!], 0, "en")).toBe("");
    // After the incidents, the last of the problems.
    expect(rows.indexOf(bat!)).toBeGreaterThan(rows.indexOf(inc!));
    expect(rows.at(-1)).toBe(bat);
    expect(attentionStrings("en").lowFor("2 d", false)).toBe("low for 2 d");
  });

  it("digest-level incidents are never counted as incidents: not with incidents only, not in the hero's tile", () => {
    const low = incident(7503, "batteries_low", "Low batteries", { severity: "info", started_at: at(60) });
    const { rows } = model(scene([offline("Aquarium plug", 0), battery("Kitchen door sensor", 12, 1)], [OFF(), low]), { problems: false });
    const ids = rows.map((r) => r.incident?.id);
    expect(ids).toContain(7501);
    expect(ids).not.toContain(7503);
    expect(rows.every((r) => !r.digest)).toBe(true);
    expect(isDigestIncident({ severity: "info" })).toBe(true);
    expect(isDigestIncident({ severity: "warning" })).toBe(false);
    expect(isDigestIncident({ severity: null })).toBe(false);
    const src = readFileSync(join(HERE, "../src/panel-card.ts"), "utf8");
    expect(src).toContain("const alerting = b.incidents.filter((r) => !isDigestIncident(r));");
    expect(src).toContain("tone: incidentsTone(alerting, { open, acked }),");
  });

  it("a digest-level row with nothing left (its battery ignored) heals: its name only, not counted, never 'closing the incident'", () => {
    const low = incident(7503, "batteries_low", "Low batteries", { severity: "info", started_at: at(60) });
    const ghost = { watchKey: "", lineKey: "x", name: "Kitchen door sensor", done: "ignored", changes: {}, undo: null, leaving: false, group: "batteries_low" } as unknown as Ghost;
    const { rows } = model(scene([offline("Aquarium plug", 0)], [OFF(), low]), { ghosts: () => [ghost] });
    const bat = rows.find((r) => r.incident?.id === 7503)!;
    expect(bat.healed).toBe(true);
    expect(title(bat)).toBe("Low batteries");
    expect(countedRows(rows)).not.toContain(bat);
    expect(attentionSummary(rows, 0, "en")).not.toMatch(/more/);
  });

  it("one low battery: the device is the title ('Kitchen door sensor battery low · 12 %'), Ignore on the row", () => {
    const { rows } = model(scene([battery("Kitchen door sensor", 12, 1)], []));
    const [r] = dhRows(rows);
    expect(title(r!)).toBe("Kitchen door sensor battery low · 12 %");
    expect(r!.single?.kind).toBe("battery");
    expect(r!.lines).toEqual([]);
  });

  it("the device's row reflows from one device to two (and back) as the report changes", () => {
    const one = dhRows(model(scene([offline("Aquarium plug", 0)], [OFF()])).rows)[0]!;
    const two = dhRows(model(scene([offline("Aquarium plug", 0), offline("Garage smart plug", 1)], [OFF()])).rows)[0]!;
    expect([one.single?.name, one.lines.length]).toEqual(["Aquarium plug", 0]);
    expect([two.single, two.lines.length]).toEqual([null, 2]);
    expect(one.key).toBe(two.key);
  });

  it("acknowledged: calm (never red), still first among the problems, the summary says so", () => {
    const { rows } = model(scene([offline("Aquarium plug", 0)], [OFF({ acknowledged: true })]));
    const [r] = dhRows(rows);
    expect(r!.acked).toBe(true);
    expect(r!.critical).toBe(false);
    expect(attentionSummary(dhRows(rows), 0, "en")).toBe("1 incident · acknowledged");
  });

  it("order: incidents nobody acknowledged (critical first), then acknowledged ones, then problems with no incident", () => {
    const crit = incident(7601, "batteries_critical", "Critical batteries", { severity: "critical", started_at: at(5) });
    const { rows } = model(
      scene([offline("Aquarium plug", 0), battery("Kitchen door sensor", 12, 1), battery("Smoke alarm", 3, 2)], [OFF({ acknowledged: true }), crit, { ...MAIL, acknowledged: false }], {}),
    );
    const kinds = rows.map((r) => (r.incident ? `${r.acked ? "acked" : r.critical ? "crit" : "warn"}:${r.incident.id}` : `problem:${r.check ?? r.item?.name}`));
    const firstAcked = kinds.findIndex((k) => k.startsWith("acked"));
    const firstProblem = kinds.findIndex((k) => k.startsWith("problem"));
    expect(kinds.slice(0, 2).every((k) => k.startsWith("crit"))).toBe(true);
    expect(firstAcked).toBeGreaterThan(1);
    expect(firstProblem === -1 || firstProblem > firstAcked).toBe(true);
    // The critical battery check is a row of its own (its incident), the low one a problem row.
    expect(rows.find((r) => r.incident?.id === 7601)?.check).toBe("batteries_critical");
  });

  it("a monitor's incident: the monitor and what is wrong, its rule as the source ('Mail server down' · 'Down' said once)", () => {
    const { rows } = model(scene([], [MAIL]));
    const r = rows.find((x) => x.incident?.id === MAIL.id)!;
    expect(r.item?.kind).toBe("monitors");
    expect(r.title.thing).toBe("Mail server");
    expect(r.critical).toBe(false); // acknowledged in the capture
    expect(ruleOf({ wfTitle: "Minecraft Java: Availability Check", monitorName: "Minecraft Java", rule: null })).toBe("Availability Check");
    expect(ruleOf({ wfTitle: "Payments API", monitorName: "Payments API", rule: null })).toBeNull();
  });

  it("an incident on none of the dashboard's items keeps WatchFor's words and says where it comes from", () => {
    const { rows } = model(scene([], [{ ...MAIL, id: 9999, monitor_id: "nowhere", monitor_name: "Payments API", title: "Payments API: Down" }]));
    const r = rows.find((x) => x.incident?.id === 9999)!;
    expect(r.item).toBeNull();
    expect(r.title.thing).toBe("Payments API: Down");
    expect(r.source).toBe("WatchFor › Payments API");
  });

  it("a home check's incident with no watch showing it (the check turned off): its rule's name from Home health, never the home's name", () => {
    const { rows } = model(scene([], [incident(7601, "watch_0a1b2c3d4e5f", "Garage door left open")]));
    const r = rows.find((x) => x.incident?.id === 7601)!;
    expect(r.item).toBeNull();
    expect(r.title.thing).toBe("Garage door left open");
    expect(r.source).toBe("Home health");
    expect(`${r.title.thing} ${r.source}`).not.toContain("Riverside");
  });

  it("Device health OK again, its critical incident still open: 'OK again — closing the incident', amber (never red)", () => {
    const { rows } = model(scene([], [OFF({ severity: "critical" })]));
    const r = dhRows(rows).find((x) => x.incident)!;
    expect(title(r)).toMatch(/OK again/);
    expect(r.title.ok).toBe(true);
    expect(r.critical).toBe(false);
  });

  it("held after a restart (nothing judged yet), its incident open: the check's own words, never 'OK again'", () => {
    const { rows } = model(scene([], [incident(7504, "batteries_low", "Low batteries")], { state: "unknown", pending: "starting" }));
    const r = dhRows(rows).find((x) => x.incident)!;
    expect(title(r)).toBe("Low batteries");
    expect(r.title.ok).toBeFalsy();
  });

  it("two incidents on one monitor never share a name: the second says its rule", () => {
    const { rows } = model(scene([], [MAIL, { ...MAIL, id: 9998, title: "Mail server: Response time", rule_name: "Response time", acknowledged: false }]));
    const mail = rows.filter((r) => r.item?.name === "Mail server" && r.incident);
    expect(mail).toHaveLength(2);
    expect(new Set(mail.map(title)).size).toBe(2);
    expect(mail.map(title).sort()).toEqual(["Mail server — Down", "Mail server — Response time"]);
    // Said once: the rule is the title's, the source says where (Monitors).
    expect(mail.every((r) => r.source === "Monitors")).toBe(true);
  });

  it("acknowledged incidents: critical first too", () => {
    const { rows } = model(scene([offline("Aquarium plug", 1)], [OFF({ acknowledged: true }), { ...MAIL, acknowledged: true }]));
    const acked = rows.filter((r) => r.acked);
    expect(acked.map((r) => r.incident?.severity)).toEqual(["critical", "warning"]);
  });

  it("an incident on none of the dashboard's items says what happened (its reason), the name once", () => {
    const why = "Garage bridge offline (since 11:21\u00a0AM)";
    const { rows } = model(scene([], [{ ...MAIL, id: 9997, monitor_id: "nowhere", monitor_name: "Garage bridge", title: "Garage bridge", rule_name: "Garage bridge", reason: why }]));
    const r = rows.find((x) => x.incident?.id === 9997)!;
    expect(title(r)).toBe("Garage bridge offline (since 11:21 AM)");
    // The time and its AM/PM stay joined (a no-break space).
    expect(r.title.status).toContain("\u00a0AM");
    const other = model(scene([], [{ ...MAIL, id: 9996, monitor_id: "nowhere", monitor_name: "Payments API", title: "Payments API: Down", reason: "HTTP 503 from 3 locations" }])).rows.find((x) => x.incident?.id === 9996)!;
    expect(title(other)).toBe("Payments API: Down — HTTP 503 from 3 locations");
  });

  it("incidents only (a card set to Open incidents, or its tile): no problem rows", () => {
    const { rows } = model(scene([offline("Aquarium plug", 0), battery("Kitchen door sensor", 12, 1)], [OFF()]), { problems: false });
    expect(rows.every((r) => r.incident)).toBe(true);
    expect(rows.some((r) => r.check === "batteries_low")).toBe(false);
  });

  it("empty: nothing wrong, no incident — no rows (the panel says 'All clear' in one line)", () => {
    const payload = scene([], []);
    // The capture's other watches as fine (its Water leak can't check: that is its own line, never a row).
    payload.entries![0]!.watches = payload.entries![0]!.watches!.map((w) => ({ ...w, state: "ok", problems: 0, items: [] }));
    payload.entries![0]!.monitors = payload.entries![0]!.monitors!.map((m) => ({ ...m, status: "up", open_incident: null }));
    const { rows } = model(payload);
    expect(rows).toEqual([]);
    expect(attentionSummary(rows, 0, "en")).toBe("");
  });

  it("a line just ignored keeps its row for the Undo, never counted", () => {
    const ghost: Ghost = { watchKey: "", line: "x", entryId: realEntry.entry_id, text: "Kitchen door sensor ignored", undo: null, index: 0, group: "batteries_low", leaving: false };
    const payload = scene([], []);
    const { rows, b } = model(payload, { ghosts: (k) => (k.endsWith(":w:device_health") ? [{ ...ghost, watchKey: k }] : []) });
    void b;
    const r = dhRows(rows).find((x) => x.check === "batteries_low")!;
    expect(r.healed).toBe(true);
    expect(r.ghosts).toHaveLength(1);
    expect(countedRows(rows)).not.toContain(r);
  });

  it("the header's summary: '1 incident', '1 incident · 1 more', '2 incidents · 1 acknowledged · 2 more'", () => {
    const one = model(scene([offline("Aquarium plug", 0)], [OFF()])).rows;
    expect(attentionSummary(dhRows(one), 0, "en")).toBe("1 incident");
    const mixed = dhRows(model(scene([offline("Aquarium plug", 0), battery("Kitchen door sensor", 12, 1)], [OFF()])).rows);
    expect(attentionSummary(mixed, 0, "en")).toBe("1 incident · 1 more");
    const many = model(scene([offline("Aquarium plug", 0), battery("Kitchen door sensor", 12, 1)], [OFF(), MAIL])).rows;
    const incs = many.filter((r) => r.incident).length;
    expect(incs).toBe(2);
    expect(attentionSummary([...dhRows(many), ...many.filter((r) => r.incident?.id === MAIL.id)], 1, "en")).toBe("2 incidents · 1 acknowledged · 2 more");
    // No incident: nothing (the count says it).
    expect(attentionSummary(dhRows(model(scene([battery("Kitchen door sensor", 12, 1)], [])).rows), 0, "en")).toBe("");
  });

  it("Lithuanian: the title and the summary in its words and plurals", () => {
    const { rows } = model(scene([offline("Aquarium plug", 0), offline("Garage smart plug", 1), battery("Kitchen door sensor", 12, 1)], [OFF()]), { lang: "lt" });
    const [inc, bat] = dhRows(rows);
    expect(title(inc!)).toBe("2 prietaisai be ryšio");
    expect(title(bat!)).toBe("Kitchen door sensor baterija senka · 12 %");
    expect(attentionSummary(dhRows(rows), 0, "lt")).toBe("1 incidentas · dar 1");
  });
});

describe("0.7.5: every text in every language the card ships", () => {
  it("the same languages as the card", () => {
    expect([...ATTENTION_LANGS].sort()).toEqual([...LANGS].sort());
  });
  it("each one says every text, counted (1, 2, 5, 21)", () => {
    for (const lang of ATTENTION_LANGS) {
      const s = attentionStrings(lang);
      for (const n of [1, 2, 5, 21]) {
        const d = s.devicesOffline(n);
        expect(d.thing, lang).toContain(String(n));
        expect(d.status, lang).not.toBe("");
        for (const crit of [false, true]) expect(s.batteries(n, crit).thing, lang).toContain(String(n));
        expect(s.incidents(n), lang).toContain(String(n));
        expect(s.someAcked(n), lang).toContain(String(n));
        expect(s.more(n), lang).toContain(String(n));
        expect(s.allAcked(n), lang).not.toBe("");
      }
      expect(s.deviceOffline, lang).not.toBe("");
      expect(s.batteryOne(false), lang).not.toBe(s.batteryOne(true));
      expect(s.offlineFor("3 h"), lang).toContain("3 h");
      expect(s.lowFor("2 d", false), lang).toContain("2 d");
      expect(s.lowFor("2 d", true), lang).not.toBe(s.lowFor("2 d", false));
      if (lang !== "en") expect(s.devicesOffline(2).thing, lang).not.toBe(attentionStrings("en").devicesOffline(2).thing);
    }
  });
});

describe("0.7.5: card config compatibility", () => {
  const p = (n: number): StatusPayload => ({
    entries: [
      {
        entry_id: "e1",
        organization: { id: "o", name: "Org" },
        updated_at: new Date().toISOString(),
        monitors: Array.from({ length: n }, (_, k) => ({ id: `m${k}`, name: `M${k}`, status: "up", type: "http" })),
        hosts: [{ id: "h", name: "H", status: "online" }],
        watches: [{ id: "alive", name: "Home Assistant online", state: "ok" }],
      } as WfEntry,
    ],
  });
  const cards = (cfg: ReturnType<typeof buildDashboard>) => (cfg.views[0]!.sections as { cards: Record<string, unknown>[] }[]).flatMap((s) => s.cards);
  const parts = (cfg: ReturnType<typeof buildDashboard>) => cards(cfg).map((c) => (c.part === "row" ? `row:${(c.parts as string[]).join("+")}` : String(c.part)));

  it("both on (the default): one Needs attention block, Home health its own section under it", () => {
    const cfg = buildDashboard({ type: "custom:watchfor" }, p(2), "en");
    expect(parts(cfg).slice(0, 3)).toEqual(["hero", "attention", "watches"]);
    expect(cards(cfg).find((c) => c.part === "attention")).not.toHaveProperty("show_incidents");
  });
  it("Open incidents off: the block without them", () => {
    const cfg = buildDashboard({ type: "custom:watchfor", sections: ["hero", "attention", "watches", "monitors"] }, p(2), "en");
    expect(parts(cfg)).toEqual(["hero", "attention", "watches", "monitors"]);
    expect(cards(cfg).find((c) => c.part === "attention")).toMatchObject({ show_incidents: false });
  });
  it("Needs attention off, Open incidents on: a block of the incidents alone", () => {
    const cfg = buildDashboard({ type: "custom:watchfor", sections: ["hero", "incidents", "monitors"] }, p(2), "en");
    expect(parts(cfg)).toEqual(["hero", "incidents", "monitors"]);
  });
  it("both off: neither", () => {
    const cfg = buildDashboard({ type: "custom:watchfor", sections: ["hero", "monitors"] }, p(2), "en");
    expect(parts(cfg)).toEqual(["hero", "monitors"]);
  });
  it("a v0.1 config ('problems' + 'incidents') still gets the whole block", () => {
    const cfg = buildDashboard({ type: "custom:watchfor", sections: ["problems", "incidents"] }, p(2), "en");
    expect(parts(cfg)).toEqual(["hero", "attention"]);
    expect(cards(cfg).find((c) => c.part === "attention")).not.toHaveProperty("show_incidents");
  });
  it("the Open incidents tile keeps Needs attention (its incidents only) and hides the rest", () => {
    expect(FILTER_PANELS.incidents).toEqual(["incidents", "attention"]);
    expect(panelInFilter("attention", "incidents")).toBe(true);
    expect(panelInFilter("monitors", "incidents")).toBe(false);
  });
  it("the panel card: 'incidents' and 'attention' stay valid parts; a row of [attention, watches] stacks; a card set to Open incidents steps aside for a Needs attention block", () => {
    const src = readFileSync(join(HERE, "../src/panel-card.ts"), "utf8");
    expect(src).toMatch(/PANEL_PARTS: PanelPart\[\] = \["hero", "incidents", "attention",/);
    expect(src).toContain('const stack = parts.includes("attention") && parts.includes("watches");');
    expect(src).toMatch(/private _incidents\(b: Base\): TemplateResult \{\s+if \(this\._attentionWithIncidents \|\| attentionCount\(\) > 0\) return html``;/);
    // No "Not acknowledged" in the block, nor on Home health's tiles.
    const block = src.slice(src.indexOf("private _attention("), src.indexOf("private _problemSince("));
    expect(block).not.toContain("incidentNotAcked");
    expect(src).not.toContain("_incidentChip(");
  });
  it("the status card is its own: its status_filter options unchanged", () => {
    const ed = readFileSync(join(HERE, "../src/editors.ts"), "utf8");
    expect(ed).toContain('opts(t, "status_filter", ["all", "problems", "incidents"])');
  });
});

/*
 * 0.7.5 (owner, final hero rule): the Needs attention badge (the block's count, the hero's count and its dot) is red
 * while anything critical is unacknowledged, amber while anything else nobody acknowledged is there (a problem with no
 * incident can't be acknowledged: low batteries keep it amber), calm blue once every row is an acknowledged incident.
 */
describe("0.7.5: the badge's colour (block, hero count, hero dot)", () => {
  const inc = (severity: string, acked: boolean, extra: Partial<AttentionRow> = {}) =>
    ({ key: `inc:${severity}:${acked}`, incident: { severity } as IncidentRow, digest: severity === "info", acked: severity !== "info" && acked, critical: !acked && severity === "critical", healed: false, ...extra }) as AttentionRow;
  const prob = (critical: boolean) => ({ key: `p:${critical}`, incident: null, digest: false, acked: false, critical, healed: false }) as AttentionRow;
  const batteries = inc("info", false);

  it("red: a critical incident nobody acknowledged, or a critical problem", () => {
    expect(attentionBadgeTone([inc("critical", false), inc("warning", true)], 0, "error")).toBe("error");
    expect(attentionBadgeTone([prob(true)], 0, "error")).toBe("error");
  });
  it("red: a critical incident nobody acknowledged on a calm row (the watch OK again, closing it)", () => {
    const closing = inc("critical", false, { critical: false });
    expect(unackedCritical(closing)).toBe(true);
    expect(attentionBadgeTone([closing], 0, "warning")).toBe("error");
  });
  it("amber: a warning incident nobody acknowledged", () => {
    expect(attentionBadgeTone([inc("warning", false)], 0, "warning")).toBe("warning");
    expect(attentionBadgeTone([inc("warning", false), inc("critical", true)], 0, "warning")).toBe("warning");
  });
  it("amber: everything acknowledged but a problem with no incident (low batteries can't be acknowledged)", () => {
    expect(attentionBadgeTone([inc("warning", true), batteries], 0, "warning")).toBe("warning");
    expect(attentionBadgeTone([inc("warning", true), prob(false)], 0, "warning")).toBe("warning");
  });
  it("amber: everything acknowledged but a row of its own (a watch that can't check, the host, a slot)", () => {
    expect(attentionBadgeTone([inc("warning", true)], 1, "warning")).toBe("warning");
  });
  it("blue: every row an acknowledged incident, critical ones too", () => {
    expect(attentionBadgeTone([inc("warning", true)], 0, "warning")).toBe("acked");
    expect(attentionBadgeTone([inc("critical", true), inc("warning", true)], 0, "warning")).toBe("acked");
  });
  it("grey stays grey (only watches that can't check), and nothing counted keeps the block's tone", () => {
    expect(attentionBadgeTone([], 1, "neutral")).toBe("neutral");
    expect(attentionBadgeTone([], 0, "success")).toBe("success");
  });
  it("the hero's dot follows: red pings, amber and blue calm; a dot already that colour stays as it is", () => {
    expect(badgeDot("error", { state: "warning", ping: true })).toEqual({ state: "problem", ping: true });
    expect(badgeDot("warning", { state: "acked", ping: false })).toEqual({ state: "warning", ping: false });
    expect(badgeDot("acked", { state: "warning", ping: false })).toEqual({ state: "acked", ping: false });
    expect(badgeDot("warning", { state: "warning", ping: true })).toEqual({ state: "warning", ping: true });
    expect(badgeDot("neutral", { state: "none", ping: false })).toEqual({ state: "none", ping: false });
  });
});
