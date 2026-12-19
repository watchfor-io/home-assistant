// QA 0.7.1 on real HA: the editor's states in the user's language (not the server's), and a name over 80 refused.
import { describe, expect, it } from "vitest";
import type { HassEntityLike, HomeAssistant } from "../src/types";
import { clientErrors, NAME_MAX, userStateLabels, watchDraft, type StateChoices } from "../src/watch-edit";

const LT: Record<string, Record<string, string>> = { moisture: { on: "Šlapias", off: "Sausas" }, door: { on: "Atidaryta", off: "Uždaryta" } };
const hass = (format?: (s: HassEntityLike, state?: string) => string, localize?: (key: string) => string) =>
  ({
    states: {
      "binary_sensor.leak": { entity_id: "binary_sensor.leak", state: "off", attributes: { device_class: "moisture" } },
      "binary_sensor.door": { entity_id: "binary_sensor.door", state: "on", attributes: { device_class: "door" } },
    },
    ...(format ? { formatEntityState: format } : {}),
    ...(localize ? { localize } : {}),
  }) as unknown as HomeAssistant;
const lt = (s: HassEntityLike, state?: string) => LT[String(s.attributes.device_class)]?.[state ?? s.state] ?? state ?? s.state;
// The integration on an English server.
const sent = (ids: string[] | undefined, options = [{ value: "on", label: "Wet" }, { value: "off", label: "Dry" }]): StateChoices => ({ options, none_shared: false, entity_ids: ids });

describe("userStateLabels", () => {
  it("an English server, a Lithuanian user: Home Assistant's words for this user", () => {
    expect(userStateLabels(sent(["binary_sensor.leak"]), hass(lt))?.options).toEqual([
      { value: "on", label: "Šlapias" },
      { value: "off", label: "Sausas" },
    ]);
  });
  it("two kinds: both words, as the integration joins them", () => {
    const r = userStateLabels(sent(["binary_sensor.door", "binary_sensor.leak"], [{ value: "on", label: "Open / Wet" }]), hass(lt));
    expect(r?.options).toEqual([{ value: "on", label: "Atidaryta / Šlapias" }]);
  });
  it("each sensor worded with the state asked about (not the one it is in now)", () => {
    const seen: string[] = [];
    userStateLabels(sent(["binary_sensor.leak"]), hass((s, state) => (seen.push(`${s.state}:${state}`), "x")));
    expect(seen).toEqual(["on:on", "off:off"]);
  });
  it("a sensor Home Assistant no longer has: worded from its id alone", () => {
    const seen: HassEntityLike[] = [];
    userStateLabels(sent(["binary_sensor.gone"]), hass((s) => (seen.push(s), "Įjungta")));
    expect(seen[0]).toEqual({ entity_id: "binary_sensor.gone", state: "on", attributes: {} });
  });
  it("no word in the browser (it gives the raw state back, or nothing, or fails): the integration's", () => {
    expect(userStateLabels(sent(["binary_sensor.leak"]), hass((_s, state) => state ?? ""))?.options[0]?.label).toBe("Wet");
    expect(userStateLabels(sent(["binary_sensor.leak"]), hass(() => ""))?.options[0]?.label).toBe("Wet");
    expect(
      userStateLabels(
        sent(["binary_sensor.leak"]),
        hass(() => {
          throw new Error("not loaded");
        }),
      )?.options[0]?.label,
    ).toBe("Wet");
    // Nor from the integration: the raw value, never nothing.
    expect(userStateLabels(sent(["binary_sensor.leak"], [{ value: "on", label: "" }]), hass(() => ""))?.options[0]?.label).toBe("on");
  });
  it("formatEntityState gives the raw state back (or is missing): Home Assistant's translations, by device class first", () => {
    const keys: string[] = [];
    const tr: Record<string, string> = { "component.binary_sensor.entity_component.moisture.state.on": "Šlapias", "component.binary_sensor.entity_component._.state.off": "Išjungta" };
    const localize = (k: string) => (keys.push(k), tr[k] ?? "");
    expect(userStateLabels(sent(["binary_sensor.leak"]), hass((_s, state) => state ?? "", localize))?.options).toEqual([
      { value: "on", label: "Šlapias" },
      { value: "off", label: "Išjungta" },
    ]);
    expect(keys).toEqual([
      "component.binary_sensor.entity_component.moisture.state.on",
      "component.binary_sensor.entity_component.moisture.state.off",
      "component.binary_sensor.entity_component._.state.off",
    ]);
    expect(userStateLabels(sent(["binary_sensor.leak"]), hass(undefined, localize))?.options[0]?.label).toBe("Šlapias");
  });
  it("one sensor without a word beside one with: only the word (never the raw 'on' beside it)", () => {
    const r = userStateLabels(sent(["binary_sensor.leak", "binary_sensor.other"]), hass((s, state) => (s.entity_id === "binary_sensor.leak" ? "Šlapias" : (state ?? ""))));
    expect(r?.options[0]?.label).toBe("Šlapias");
  });
  it("an HA without formatEntityState or localize, an older integration (no entity_ids), nothing asked: as sent", () => {
    const s = sent(["binary_sensor.leak"]);
    expect(userStateLabels(s, hass())).toBe(s);
    const old = sent(undefined);
    expect(userStateLabels(old, hass(lt))).toBe(old);
    expect(userStateLabels(null, hass(lt))).toBeNull();
    expect(userStateLabels(s, undefined)).toBe(s);
  });
  it("at most 3 words", () => {
    const many = ["a", "b", "c", "d"].map((x) => `binary_sensor.${x}`);
    const r = userStateLabels(sent(many, [{ value: "on", label: "x" }]), hass((s) => s.entity_id.slice(-1).toUpperCase()));
    expect(r?.options[0]?.label).toBe("A / B / C");
  });
});

describe("a watch's name", () => {
  const d = (name: string) => ({ ...watchDraft({ name, condition: "unavailable", target: { entity_id: ["binary_sensor.leak"] } }) });
  it("over 80: 'too_long' (the integration refuses it too; it used to cut it and save)", () => {
    expect(NAME_MAX).toBe(80);
    expect(clientErrors(d("N".repeat(81))).name).toBe("too_long");
    expect(clientErrors(d("N".repeat(300))).name).toBe("too_long");
    expect(clientErrors(d("N".repeat(80))).name).toBeUndefined();
    // Spaces as the integration counts them (runs of spaces are one).
    expect(clientErrors(d(`  ${"n ".repeat(40)}  `)).name).toBeUndefined();
    expect(clientErrors(d("   ")).name).toBe("name_required");
  });
  it("0.7.1 review: a longer name stored before the limit never blocks saving the rest; edited, it is refused", () => {
    const long = `${"Kitchen fridge door ".repeat(5)}left open`;
    expect(long.length).toBeGreaterThan(NAME_MAX);
    const stored = d(long);
    // Another setting changed, the name kept (runs of spaces as the integration counts them).
    expect(clientErrors({ ...stored, forMinutes: "15" }, stored).name).toBeUndefined();
    expect(clientErrors({ ...stored, name: `  ${long}  ` }, stored).name).toBeUndefined();
    // The name edited, still over 80: refused; shortened: fine.
    expect(clientErrors({ ...stored, name: `${long}!` }, stored).name).toBe("too_long");
    expect(clientErrors({ ...stored, name: "Kitchen fridge door left open" }, stored).name).toBeUndefined();
    // No stored watch to compare with: the limit as before.
    expect(clientErrors(stored).name).toBe("too_long");
    expect(clientErrors(stored, null).name).toBe("too_long");
  });
});
