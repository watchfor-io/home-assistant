import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { BATTERY_LANGS, batteryCounts, batteryRows, batteryStatusesAfter, batteryStrings, filterBatteries } from "../src/batteries";
import { LANGS, strings } from "../src/i18n";
import { ignoreChoices } from "../src/ignore";
import type { DetailItem } from "../src/groups";
import type { WfBattery, WfEntry } from "../src/types";

// 0.7.4 (owner, B): every battery row in the Batteries view has a ⋯ menu, "Don't watch this battery" (an OK one too):
// the existing ignore-for-good path (exclude_entity), so nothing new is stored and Ignored & paused counts it. Its way
// back is the Ignored filter's "Watch again" (include_entity). Low and critical rows keep their Ignore.
const src = (name: string) => readFileSync(fileURLToPath(new URL(`../src/${name}`, import.meta.url)), "utf8");
const bat = (name: string, level: number | null, status: string, extra: Partial<WfBattery> = {}): WfBattery => ({
  entity_id: `sensor.${name.toLowerCase().replace(/\W+/g, "_")}_battery`,
  device_id: `dev-${name}`,
  name,
  level,
  status,
  ...extra,
});
const entry = (batteries: WfBattery[]): WfEntry =>
  ({ entry_id: "e1", watches: [{ id: "device_health", name: "Device health", state: "ok", battery_threshold: 20, batteries }] }) as unknown as WfEntry;

describe("0.7.4: Don't watch this battery", () => {
  const rows = batteryRows([entry([bat("Leak", 64, "ok"), bat("Phone", 38, "not_checked"), bat("Lock", 4, "not_checked", { safety: true }), bat("Gone", null, "not_checked")])], (e, id) => `${e}:w:${id}`);
  const after = (changes: Record<string, unknown>) => Object.fromEntries([...batteryStatusesAfter(rows, "e1", changes, 20)].map(([k, v]) => [k.split("|")[1], v]));

  it("an OK battery left out shows 'Not checked' at once and counts under Ignored", () => {
    expect(after({ exclude_entity: "sensor.leak_battery" })).toEqual({ "sensor.leak_battery": "not_checked" });
    const shown = rows.map((r) => (r.entity_id === "sensor.leak_battery" ? { ...r, status: "not_checked" } : r));
    expect(batteryCounts(shown).ignored).toBe(4);
    expect(filterBatteries(shown, "ignored", "", batteryStrings("en")).map((r) => r.name)).toContain("Leak");
  });

  it("Watch again grades it again at once, as Home Assistant does (only one left out)", () => {
    expect(after({ include_entity: "sensor.phone_battery" })).toEqual({ "sensor.phone_battery": "ok" });
    // A Safety battery at 4 %: critical; no level known: offline (the report corrects it within seconds).
    expect(after({ include_entity: "sensor.lock_battery" })).toEqual({ "sensor.lock_battery": "critical" });
    expect(after({ include_entity: "sensor.gone_battery" })).toEqual({ "sensor.gone_battery": "offline" });
    // Not left out: nothing changes.
    expect(after({ include_entity: "sensor.leak_battery" })).toEqual({});
  });

  it("the row's menu sends the existing ignore-for-good change, its Undo the existing way back", () => {
    const panel = src("panel-card.ts");
    const action = panel.slice(panel.indexOf("private _batAction("), panel.indexOf("private async _batUnsnooze("));
    expect(action).toContain('id: "dont_watch", label: t.ignoreStopBattery, sub: s.dontWatchSub, changes: { exclude_entity: r.entity_id }');
    expect(action).toContain("<watchfor-ignore more ");
    expect(action).toContain("const changes = { include_entity: r.entity_id }");
    // Low and critical: Ignore keeps "below N %" and "until replaced"; "Don't watch" only once in a row (the ⋯).
    expect(action).toContain('.filter((c) => c.id !== "battery")');
    // "Watch again" only for one you left out (an integration not ticked comes back from Device health).
    expect(action).toContain('x.action === "include_entity" && x.id === r.entity_id');
  });

  it("Ignore on a low battery, in the Batteries view: below N % and until replaced (Don't watch is the ⋯)", () => {
    const t = strings("en");
    const item: DetailItem = { kind: "battery", name: "Kitchen motion", sinceMs: null, value: "14%", entityId: "sensor.k", deviceId: "dev-k", num: 14, threshold: 20 };
    const all = ignoreChoices(item, { admin: true, health: true, threshold: 20, integrations: {} }, t);
    expect(all.map((c) => c.id)).toEqual(["below", "replaced", "battery"]);
    expect(all.filter((c) => c.id !== "battery").map((c) => c.id)).toEqual(["below", "replaced"]);
  });

  it("the words, in every language: Don't watch (also in the Ignore menus), Watch again, More actions", () => {
    expect(strings("en").ignoreStopBattery).toBe("Don't watch this battery");
    expect(strings("en").ignoreStopDevice).toBe("Don't watch this device");
    expect(strings("lt").ignoreStopBattery).toBe("Nestebėti šios baterijos");
    expect(strings("lt").ignoreStopDevice).toBe("Nestebėti šio prietaiso");
    expect(batteryStrings("lt").watchAgain).toBe("Vėl stebėti");
    for (const lang of LANGS) {
      const t = strings(lang);
      for (const w of [t.ignoreStopBattery, t.ignoreStopDevice, t.moreActions]) expect(w.trim().length, lang).toBeGreaterThan(3);
      expect(t.ignoreStopBattery, lang).not.toBe(t.ignoreStopDevice);
    }
    for (const lang of BATTERY_LANGS) {
      const s = batteryStrings(lang);
      expect(s.watchAgain.trim().length, lang).toBeGreaterThan(3);
      // Where it comes back: the view's own "Ignored" filter, by its name.
      expect(s.dontWatchSub, lang).toContain(s.filter.ignored);
    }
  });

  it("the Undo line after it stays in view at the foot of the list (Home Assistant's toast can't be clicked over the dialog)", () => {
    const panel = src("panel-card.ts");
    const dlg = panel.slice(panel.indexOf("private _batDialog("), panel.indexOf("/** A card that shows Home health or Needs attention holds the Review dialog. */"));
    expect(dlg.indexOf('<ul class="bat-ghosts">')).toBeGreaterThan(dlg.indexOf("renderBatteryTable({"));
    const css = src("batteries.ts");
    const ghosts = css.slice(css.indexOf("  .bat-ghosts {"), css.indexOf("  .bat-ghosts li.ghost {"));
    expect(ghosts).toContain("position: sticky");
    expect(ghosts).toContain("bottom: 0");
  });
});
