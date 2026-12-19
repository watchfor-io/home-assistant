/**
 * QA 0.7.1: the harness's mock speaks the real shapes.
 *
 * A bug went through QA because the mock's payloads were hand-typed: its watches had ids like "water", so the
 * editor opened fine in the harness and said "This watch no longer exists" on a real Home Assistant. Here every
 * scenario and variant of harness/mock.js is held to frontend/contract/ws-contract.json, the same contract the
 * real payloads (harness/fixtures/real) and the integration's answers (pytest) are held to. Strict: a field the
 * integration doesn't send fails, and so does an always-sent field that is missing.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { beforeAll, describe, expect, it } from "vitest";
import { command, loadContract, validate } from "./contract/contract";

const HERE = dirname(fileURLToPath(import.meta.url));
const MOCK = join(HERE, "../harness/mock.js");
const contract = loadContract();

type Msg = Record<string, unknown> & { type: string };
type Hass = { callWS: (msg: Msg) => Promise<unknown> };
type CreateHass = (o: Record<string, unknown>) => { hass: Hass; state: Record<string, unknown> };
type StatusLike = { entries: { entry_id: string; watches: { id: string; kind: string; name: string }[] }[] };

let createHass: CreateHass;
beforeAll(async () => {
  // The mock is a browser module: the page's address (its query) and the custom-element registry.
  const g = globalThis as Record<string, unknown>;
  g.location ??= new URL("http://harness.test/?");
  g.customElements ??= { get: () => true, define: () => undefined };
  ({ createHass } = (await import(MOCK)) as { createHass: CreateHass });
});

const src = readFileSync(MOCK, "utf8");
const literals = (re: RegExp): string[] => [...new Set([...src.matchAll(re)].map((m) => m[1] ?? ""))].filter(Boolean).sort();
const SCENARIOS = ["demo", ...literals(/scenario === "([a-z0-9-]+)"/g)].filter((s) => !["notsetup", "error", "loading"].includes(s));
const VARIANTS = literals(/variant === "([a-z0-9-]+)"/g);

const fits = (type: string, value: unknown, where: string): string[] => validate(contract, value, command(contract, type).root, where).errors;
const status = async (hass: Hass): Promise<StatusLike> => (await hass.callWS({ type: "watchfor/status" })) as StatusLike;

describe("the harness mock against the websocket contract", () => {
  it("finds the scenarios and variants to check", () => {
    expect(SCENARIOS).toContain("owner");
    expect(VARIANTS.length).toBeGreaterThan(20);
  });

  it.each(SCENARIOS)("scenario %s: watchfor/status fits", async (scenario) => {
    const { hass } = createHass({ scenario, pushMs: 0 });
    expect(fits("watchfor/status", await status(hass), `status(${scenario})`)).toEqual([]);
  });

  it.each(VARIANTS)("owner, variant %s: watchfor/status fits", async (variant) => {
    const { hass } = createHass({ scenario: "owner", pushMs: 0, variant });
    expect(fits("watchfor/status", await status(hass), `status(owner/${variant})`)).toEqual([]);
  });

  it("ids: a watch of your own is watch_<12 hex>, as the integration sends it; a preset is its key", async () => {
    for (const scenario of SCENARIOS) {
      const { hass } = createHass({ scenario, pushMs: 0 });
      for (const w of (await status(hass)).entries.flatMap((e) => e.watches ?? [])) {
        if (w.kind === "custom") expect(w.id, `${scenario}: ${w.name}`).toMatch(/^watch_[0-9a-f]{12}$/);
        else expect(["alive", "backups", "device_health", "system_health", "zigbee"], `${scenario}: ${w.id}`).toContain(w.id);
      }
    }
  });
});

describe("the mock's answers (owner) against the contract", () => {
  const owner = () => createHass({ scenario: "owner", pushMs: 0 });

  it("the editor opens on the status id, saves, and answers with it (watches_ws._shown)", async () => {
    const { hass } = owner();
    const custom = (await status(hass)).entries[0]?.watches.filter((w) => w.kind === "custom") ?? [];
    expect(custom.length).toBeGreaterThan(0);
    for (const w of custom) {
      const got = (await hass.callWS({ type: "watchfor/watches/get", watch_id: w.id })) as { watch: { id: string } & Record<string, unknown> };
      expect(fits("watchfor/watches/get", got, `watches/get(${w.name})`)).toEqual([]);
      expect(got.watch.id).toBe(w.id);
      // The bare option id finds it too (watches_ws._watch takes either).
      await expect(hass.callWS({ type: "watchfor/watches/get", watch_id: w.id.replace(/^watch_/, "") })).resolves.toBeTruthy();
      const states = await hass.callWS({ type: "watchfor/watches/states", target: got.watch.target, integration: "" });
      expect(fits("watchfor/watches/states", states, "watches/states")).toEqual([]);
      const saved = await hass.callWS({ type: "watchfor/watches/update", watch_id: got.watch.id, watch: { ...got.watch, name: `${w.name} (QA)` } });
      expect(fits("watchfor/watches/update", saved, "watches/update(saved)")).toEqual([]);
      expect((saved as { saved: boolean }).saved).toBe(true);
      const refused = await hass.callWS({ type: "watchfor/watches/update", watch_id: got.watch.id, watch: { ...got.watch, name: "" } });
      expect(fits("watchfor/watches/update", refused, "watches/update(errors)")).toEqual([]);
    }
    await expect(hass.callWS({ type: "watchfor/watches/get", watch_id: "watch_000000000000" })).rejects.toMatchObject({ code: "not_found" });
  });

  it("the other commands' answers fit", async () => {
    const { hass } = owner();
    const s = await status(hass);
    const custom = s.entries[0]?.watches.find((w) => w.kind === "custom");
    const calls: Msg[] = [
      { type: "watchfor/watches/catalog" },
      { type: "watchfor/watches/add", preset: "zigbee" },
      { type: "watchfor/watch/incidents", watch: "system_health" },
      { type: "watchfor/watch/incidents", watch: custom?.id ?? "" },
      { type: "watchfor/sensors/candidates", watch: custom?.id ?? "", entity_id: "binary_sensor.bathroom_leak_water_leak" },
      { type: "watchfor/sensors/fix", watch: custom?.id ?? "", entity_id: "binary_sensor.bathroom_leak_water_leak", action: "wait" },
      { type: "watchfor/z2m/availability", action: "dismiss" },
      { type: "watchfor/silenced/dismiss", signature: "qa" },
      { type: "watchfor/tips/dismiss", tip: "battery_watch" },
      { type: "watchfor/settings/get" },
    ];
    for (const msg of calls) expect(fits(msg.type, await hass.callWS(msg), msg.type), JSON.stringify(msg)).toEqual([]);
  });

  it("Ignore's Undo is the real inverse change (never a token), and it puts the line back", async () => {
    const { hass } = owner();
    const items = async () => (await status(hass)).entries[0]?.watches.find((w) => w.id === "device_health") as unknown as { items: { device_id?: string; name: string }[] };
    const line = (await items()).items.find((x) => x.device_id);
    expect(line, "the owner's Device health has a device line").toBeTruthy();
    const set = (await hass.callWS({ type: "watchfor/settings/set", changes: { exclude_device: line?.device_id } })) as { undo: Record<string, unknown> | null };
    expect(fits("watchfor/settings/set", set, "settings/set(ignore)")).toEqual([]);
    expect(set.undo).toEqual({ include_device: line?.device_id });
    expect((await items()).items.some((x) => x.device_id === line?.device_id)).toBe(false);
    const back = await hass.callWS({ type: "watchfor/settings/set", changes: set.undo ?? {} });
    expect(fits("watchfor/settings/set", back, "settings/set(undo)")).toEqual([]);
    expect((await items()).items.some((x) => x.device_id === line?.device_id)).toBe(true);
  });
});
