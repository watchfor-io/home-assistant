import { describe, expect, it } from "vitest";
import { LANGS, strings } from "../src/i18n";
import { collectItems, type Item, type WatchItem } from "../src/model";
import { baseFor, itemIncidents } from "../src/overview";
import type { StatusPayload, WfEntry, WfIncident } from "../src/types";

// 0.7.3 (owner): a Needs attention row's "Incident open" chip shows its incident in Open incidents: which one.
const t = strings("en");
const inc = (extra: Partial<WfIncident> = {}): WfIncident => ({
  id: 7,
  title: "Water leak",
  rule_name: "Water leak",
  monitor_id: "home",
  monitor_name: "Home",
  severity: "critical",
  acknowledged: true,
  started_at: "2026-12-18T19:00:00Z",
  ...extra,
});
const entry = (incidents: WfIncident[]): WfEntry => ({
  entry_id: "e",
  home: { state: "active", monitor_id: "home" },
  monitors: [{ id: "home", name: "Home", status: "down", type: "heartbeat", open_incident: { id: 7, acknowledged: true, severity: "critical" } }],
  incidents,
  watches: [{ id: "water", name: "Water leak", state: "failing", severity: "critical", check_names: ["Water leak"] }],
});
const payload = (e: WfEntry): StatusPayload => ({ entries: [e] });
const watch = (list: Item[], id: string) => list.find((i): i is WatchItem => i.kind === "watches" && i.id === id)!;

describe("0.7.3: the incident a row's chip shows", () => {
  it("the one nobody acknowledged, even when older; else the first", () => {
    const e = entry([inc({ id: 6, acknowledged: true, started_at: "2026-12-18T20:00:00Z" }), inc({ acknowledged: false })]);
    const b = baseFor(payload(e), { tags: [] }, t, "en", "en")!;
    // 0.7.4: by its row's key (its entry and its number; v074-known.test.ts).
    expect(itemIncidents(b, watch(b.items, "water"))!.show).toBe("e|7");
    const all = entry([inc({ id: 6 }), inc({ id: 8, started_at: "2026-12-18T21:00:00Z" })]);
    const b2 = baseFor(payload(all), { tags: [] }, t, "en", "en")!;
    expect(itemIncidents(b2, watch(b2.items, "water"))!.show).toBe(b2.incidents.find((r) => r.source?.key === watch(b2.items, "water").key)!.key);
  });

  it("an incident only on the item (not in Open incidents): none to show, its details open instead", () => {
    const e: WfEntry = { entry_id: "e", monitors: [{ id: "web", name: "Website", status: "down", type: "http", open_incident: { id: 41, acknowledged: false, severity: "critical" } }], incidents: [], watches: [] };
    const list = collectItems(payload(e), { show: ["monitors", "hosts", "watches"], tags: [], monitorTypes: [], statusFilter: "all" });
    const web = list.find((i) => i.kind === "monitors" && i.id === "web")!;
    expect(itemIncidents({ incidents: [] }, web)).toMatchObject({ count: 1, target: 41, show: null });
  });

  it("what the chip does, said in every language", () => {
    for (const lang of LANGS) expect(strings(lang).showInIncidents.length, lang).toBeGreaterThan(5);
    expect(strings("en").showInIncidents).toBe("Show in Open incidents");
    expect(strings("lt").showInIncidents).toBe("Rodyti skiltyje „Atviri incidentai“");
  });
});
