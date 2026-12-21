import { describe, expect, it } from "vitest";
import { strings, LANGS } from "../src/i18n";
import { DEVICE_CHECK_LANGS, DEVICE_CHECKS, deviceCheckLabel, homeIncidentLead } from "../src/incident-lead";
import { itemIncident } from "../src/model";
import { baseFor } from "../src/overview";
import type { StatusPayload, WfIncident, WfMonitor, WfWatch } from "../src/types";

// 0.7.3 (coordinator): a home check's incident on a Lithuanian card led with WatchFor's rule name in English, and a
// watch's dialog named one incident two ways. Known by its check's key, it leads with the card's words everywhere.
const door: WfWatch = { id: "watch_door", name: "Door or window left open", kind: "custom", state: "failing", severity: "critical", reason: "Durų kontaktas: atidaryta", problems: 1, items: [], check_keys: ["door_window"], check_names: ["Door or window left open"] } as WfWatch;
const dh: WfWatch = {
  id: "device_health",
  name: "Device health",
  kind: "preset",
  state: "failing",
  severity: "warning",
  reason: "Coffee plug: offline",
  problems: 1,
  items: [],
  check_keys: ["devices_offline", "batteries_low", "batteries_critical"],
  check_names: ["Devices offline", "Low batteries", "Critical batteries"],
} as WfWatch;
const inc = (id: number, extra: Partial<WfIncident>): WfIncident => ({ id, monitor_id: "home", monitor_name: "Maple Street", severity: "critical", acknowledged: false, started_at: "2026-12-21T01:00:00Z", url: `https://watchfor.io/i/${id}`, ...extra });
const payload = (incidents: WfIncident[]): StatusPayload => ({
  entries: [
    {
      entry_id: "e1",
      updated_at: "2026-12-21T01:10:00Z",
      home: { state: "active", monitor_id: "home" },
      monitors: [
        { id: "home", name: "Maple Street", type: "home", status: "up" } as WfMonitor,
        { id: "shop", name: "Shop", type: "http", status: "down", open_incident: { id: 9, title: "Shop returns HTTP 503", acknowledged: false } } as WfMonitor,
      ],
      hosts: [],
      watches: [door, dh],
      incidents,
    },
  ],
});
const base = (lang: string, incidents: WfIncident[]) => baseFor(payload(incidents), { tags: [] }, strings(lang), lang, lang)!;

describe("homeIncidentLead", () => {
  it("one of the watch's checks, known by key: what happened", () => {
    expect(homeIncidentLead(door, "door_window", "Durų kontaktas: atidaryta", "lt")).toEqual({ text: "Durų kontaktas: atidaryta", from: "reason" });
  });
  it("one of Device health's checks: its label in the card's language", () => {
    expect(homeIncidentLead(dh, "batteries_low", "1 low battery", "lt")).toEqual({ text: "Senkančios baterijos", from: "label" });
    expect(homeIncidentLead(dh, "devices_offline", null, "en")).toEqual({ text: "Devices offline", from: "label" });
  });
  it("not one the card knows, or nothing to say: WatchFor's title (null)", () => {
    expect(homeIncidentLead(door, null, "x", "lt")).toBeNull();
    expect(homeIncidentLead(door, "smoke", "x", "lt")).toBeNull();
    expect(homeIncidentLead(door, "door_window", "  ", "lt")).toBeNull();
    expect(homeIncidentLead(dh, "something_new", "x", "lt")).toBeNull();
  });
  it("names Device health's checks in every language the card speaks, in its own words", () => {
    expect([...DEVICE_CHECK_LANGS].sort()).toEqual([...LANGS].sort());
    for (const lang of LANGS) for (const c of DEVICE_CHECKS) expect(deviceCheckLabel(c, lang)).toMatch(/\S/);
    // The card's counts say "be ryšio" and "bijna leeg": the label the same.
    expect(deviceCheckLabel("devices_offline", "lt")).toBe("Prietaisai be ryšio");
    expect(deviceCheckLabel("batteries_low", "nl")).toBe("Batterijen bijna leeg");
  });
});

describe("the same words on every surface", () => {
  const incidents = [
    inc(5120, { title: "Door or window left open", rule_name: "Door or window left open", check_key: "door_window", reason: "Durų kontaktas: atidaryta" }),
    inc(7101, { title: "Maple Street: Low batteries", rule_name: "Low batteries", check_key: "batteries_low", reason: "Hallway motion: 15 %", severity: "warning" }),
    inc(7000, { title: "Home Assistant offline", rule_name: "Home Assistant offline", check_key: null, reason: "No heartbeat" }),
  ];
  it("Open incidents rows (and so the dialog's band): the card's words, WatchFor's title kept", () => {
    const rows = base("lt", incidents).incidents;
    const byId = new Map(rows.map((r) => [String(r.id), r]));
    expect(byId.get("5120")).toMatchObject({ title: "Durų kontaktas: atidaryta", wfTitle: "Door or window left open", lead: "reason" });
    expect(byId.get("7101")).toMatchObject({ title: "Senkančios baterijos", wfTitle: "Maple Street: Low batteries", lead: "label" });
    // Without a key: its own name, as before.
    expect(byId.get("7000")).toMatchObject({ title: "Home Assistant offline", wfTitle: "Home Assistant offline", lead: null });
  });
  it("a monitor's incident keeps WatchFor's title", () => {
    const shop = base("lt", incidents).incidents.find((r) => String(r.id) === "9");
    expect(shop).toMatchObject({ title: "Shop returns HTTP 503" });
  });
  it("the watch's own incident (status card, chips) says the same", () => {
    const items = base("lt", incidents).items;
    const d = items.find((i) => i.kind === "watches" && i.id === "watch_door")!;
    expect(itemIncident(d)).toMatchObject({ title: "Durų kontaktas: atidaryta", wf_title: "Door or window left open", lead: "reason" });
    const h = items.find((i) => i.kind === "watches" && i.id === "device_health")!;
    expect(itemIncident(h)).toMatchObject({ title: "Senkančios baterijos", lead: "label" });
  });
  it("an English card: the same rule, in English", () => {
    const rows = base("en", incidents).incidents;
    expect(rows.find((r) => String(r.id) === "7101")).toMatchObject({ title: "Low batteries", lead: "label" });
  });
});
