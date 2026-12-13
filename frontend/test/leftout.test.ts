import { describe, expect, it } from "vitest";
import { strings } from "../src/i18n";
import { countedRows, leftOutChip, leftOutRows, type SettingsPayload } from "../src/settings";

const en = strings("en");
const lt = strings("lt");

function health(over: Partial<SettingsPayload["device_health"]> = {}): SettingsPayload["device_health"] {
  return {
    integrations: [],
    devices: [],
    batteries: [],
    battery_threshold: 20,
    excluded_devices: [],
    excluded_entities: [],
    ...over,
  };
}

const excluded = { excluded_devices: [{ id: "dev-tam", name: "Philips TAM6805" }] };
const entity = { excluded_entities: ["sensor.old_plug_power"] };
const snoozed = {
  snoozed: [
    { kind: "device" as const, id: "dev-garage", name: "Garage door sensor", until: "until_online" },
    { kind: "battery" as const, id: "sensor.door_battery", name: null, until: "until_replaced" },
  ],
};
const tv = { not_counted: [{ id: "dev-tv", name: "Samsung Q77AA 75 TV", kind: "tv" as const }] };

describe("Ignored and Not counted", () => {
  it("the chip shows only the parts that aren't zero", () => {
    expect(leftOutChip(1, 1, en)).toBe("Ignored: 1 · Not counted: 1");
    expect(leftOutChip(2, 0, en)).toBe("Ignored: 2");
    expect(leftOutChip(0, 1, en)).toBe("Not counted: 1");
    expect(leftOutChip(0, 0, en)).toBe("");
    expect(leftOutChip(1, 1, lt)).toBe("Ignoruojama: 1 · Neskaičiuojama: 1");
  });

  it("the list has as many rows as the chip counts, each with its reason, for every combination", () => {
    const parts = [excluded, entity, snoozed, tv];
    for (let mask = 0; mask < 1 << parts.length; mask++) {
      const d = health(Object.assign({}, ...parts.filter((_, i) => mask & (1 << i))));
      const ignored = d.excluded_devices.length + d.excluded_entities.length + (d.snoozed?.length ?? 0);
      const notCounted = d.not_counted?.length ?? 0;
      const rows = leftOutRows(d, en);
      expect(rows).toHaveLength(ignored + notCounted);
      expect(rows.filter((r) => r.action === en.countAnyway)).toHaveLength(notCounted);
      expect(rows.filter((r) => r.action === en.includeAgain)).toHaveLength(ignored);
    }
  });

  it("says why each one is left out and what its button does", () => {
    const rows = leftOutRows(health({ ...excluded, ...entity, ...snoozed, ...tv }), en, (id) => (id === "sensor.old_plug_power" ? "Old plug power" : undefined));
    expect(rows.map((r) => `${r.name} · ${r.reason}`)).toEqual([
      "Philips TAM6805 · excluded by you",
      "Old plug power · excluded by you",
      "Garage door sensor · until back online",
      "sensor.door_battery · until replaced",
      "Samsung Q77AA 75 TV · TV, not counted",
    ]);
    expect(rows.map((r) => r.changes)).toEqual([
      { include_device: "dev-tam" },
      { include_entity: "sensor.old_plug_power" },
      { unsnooze_device: "dev-garage" },
      { unsnooze_battery: "sensor.door_battery" },
      { count_media_device: "dev-tv" },
    ]);
    expect(rows[4]!.done).toBe("counted from now on");
    expect(new Set(rows.map((r) => r.key)).size).toBe(rows.length);
  });

  it("lists what is counted anyway, with the way back", () => {
    const rows = countedRows(health({ counted_media: [{ id: "dev-tv", name: null }] }), en);
    expect(rows).toEqual([{ key: "c:dev-tv", name: "dev-tv", reason: "", action: "Don't count it", changes: { uncount_media_device: "dev-tv" }, done: "not counted from now on" }]);
    expect(countedRows(health(), en)).toEqual([]);
  });
});
