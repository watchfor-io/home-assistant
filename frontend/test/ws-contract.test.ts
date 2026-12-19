/*
 * The card's websocket contract (QA 0.7.1): the card's TypeScript types, the real payloads recorded from a real
 * Home Assistant (harness/fixtures/real) and the harness mock, all held to frontend/contract/ws-contract.json.
 * The Python side (tests/test_v071_ws_contract.py) holds what the integration really sends to the same file.
 */
import { spawnSync } from "node:child_process";
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { allFields, command, loadContract, stripBackendOnly, tsChecks, unknownRefs, validate } from "./contract/contract";

const HERE = dirname(fileURLToPath(import.meta.url));
const FRONTEND = join(HERE, "..");
const REAL = join(FRONTEND, "harness/fixtures/real");
// Inside this checkout (never in node_modules, which a worktree may share with another).
const GEN = join(FRONTEND, ".cache/ws-contract");
const contract = loadContract();

interface Fixture {
  file: string;
  type: string;
  request: Record<string, unknown>;
  result?: unknown;
  event?: unknown;
  error?: { code: string; message: string };
}

function fixtures(): Fixture[] {
  return readdirSync(REAL)
    .filter((f) => f.endsWith(".json") && f !== "manifest.json")
    .sort()
    .map((file) => {
      const raw = JSON.parse(readFileSync(join(REAL, file), "utf8")) as Omit<Fixture, "file" | "type">;
      return { file, type: String(raw.request.type), ...raw };
    });
}

/** Run tsc on one generated file (with the card's own compiler options); its errors as "line: message". */
function tsc(name: string, source: string): { line: number; text: string }[] {
  mkdirSync(GEN, { recursive: true });
  const base = JSON.parse(readFileSync(join(FRONTEND, "tsconfig.json"), "utf8")) as { compilerOptions: Record<string, unknown> };
  writeFileSync(join(GEN, `${name}.ts`), source);
  writeFileSync(
    join(GEN, `${name}.tsconfig.json`),
    JSON.stringify({ compilerOptions: { ...base.compilerOptions, noUnusedLocals: false }, files: [`${name}.ts`] }, null, 2),
  );
  const bin = join(FRONTEND, "node_modules/typescript/bin/tsc");
  const run = spawnSync(process.execPath, [bin, "--noEmit", "--pretty", "false", "-p", join(GEN, `${name}.tsconfig.json`)], { encoding: "utf8" });
  const errors: { line: number; text: string }[] = [];
  for (const row of `${run.stdout}\n${run.stderr}`.split("\n")) {
    const m = /\((\d+),\d+\): error (TS\d+: .*)$/.exec(row);
    if (m && row.includes(`${name}.ts`)) errors.push({ line: Number(m[1]), text: m[2] as string });
  }
  if (run.status !== 0 && !errors.length) throw new Error(`tsc failed: ${run.stdout}${run.stderr}`.slice(0, 2000));
  return errors;
}

describe("the contract itself", () => {
  it("every #Type it names exists", () => {
    expect(unknownRefs(contract)).toEqual([]);
  });

  it("has every watchfor/* command the card sends, and nothing else", () => {
    const sent = new Set<string>();
    for (const f of readdirSync(join(FRONTEND, "src")).filter((x) => x.endsWith(".ts"))) {
      for (const m of readFileSync(join(FRONTEND, "src", f), "utf8").matchAll(/"(watchfor\/[a-z0-9_/]+)"/g)) sent.add(m[1] as string);
    }
    expect([...sent].sort()).toEqual(contract.commands.map((c) => c.type).sort());
  });
});

describe("real payloads (harness/fixtures/real) against the contract", () => {
  const all = fixtures();

  it("there are fixtures for every command but the dismiss ones' errors", () => {
    const got = new Set(all.filter((f) => f.result !== undefined || f.event !== undefined).map((f) => f.type));
    // watchfor/sensors/fix needs a sensor that is gone; the Python test produces its answer.
    const missing = contract.commands.map((c) => c.type).filter((t) => !got.has(t) && t !== "watchfor/sensors/fix");
    expect(missing).toEqual([]);
  });

  for (const f of all) {
    it(`${f.file} fits the contract`, () => {
      if (f.error) {
        expect(f.error.code).toMatch(/^[a-z_]+$/);
        return;
      }
      const cmd = command(contract, f.type);
      const v = validate(contract, f.result ?? f.event, cmd.root, f.file);
      expect(v.errors).toEqual([]);
    });
  }

  it("ids: a watch of your own is watch_<its option id>, a preset its key", () => {
    const status = all.find((f) => f.file === "status.json")?.result as { entries: { watches: { id: string; kind: string }[] }[] };
    const ids = status.entries.flatMap((e) => e.watches);
    for (const w of ids) {
      if (w.kind === "custom") expect(w.id).toMatch(/^watch_[0-9a-f]{12}$/);
      else expect(["alive", "backups", "device_health", "system_health", "zigbee"]).toContain(w.id);
    }
    // The editor answers with the id the status payload gives the watch, so its save goes back with it.
    const got = all.find((f) => f.file === "watches_get_custom_raw_id.json")?.result as { watch: { id: string } };
    expect(ids.map((w) => w.id)).toContain(got.watch.id);
  });

  it("ids: the editor's commands accept the id the status payload gives a watch (watch_<id>)", () => {
    // Recorded with the status payload's id. Before the fix (ae837d1) the backend matched raw option ids only, so the
    // card's "Edit this watch" said "This watch no longer exists" for every watch of your own (the Python side,
    // test_v071_ws_contract.py, holds the integration itself to it).
    for (const file of ["watches_get_custom.json", "watches_get_safety.json"]) {
      const f = all.find((x) => x.file === file) as Fixture;
      expect(String(f.request.watch_id)).toMatch(/^watch_/);
      expect(f.error, `${file}: ${f.error?.code} ${f.error?.message}`).toBeUndefined();
    }
  });
});

describe("the card's types against the contract (tsc)", () => {
  it("keys both ways, optional where the backend may leave them out, every type it sends accepted", () => {
    const gen = tsChecks(contract, join(FRONTEND, "src"));
    // `typeof setSettings` needs the value, not only its type.
    const source = gen.source.replace(/import type \{ ([^}]*setSettings[^}]*) \}/, "import { $1 }");
    const errors = tsc("types-check", source);
    const lines = source.split("\n");
    const drift = errors.map((e) => `${gen.lines.get(e.line) ?? lines[e.line - 1]} — ${e.text}`);
    expect(drift).toEqual([]);
  });

  it("the real payloads satisfy the card's types (tsc, `satisfies`, object literals: unknown keys are errors)", () => {
    const parts: string[] = [];
    const meaning = new Map<number, string>();
    const imports = new Map<string, Set<string>>();
    let n = 0;
    const body: string[] = [];
    for (const f of fixtures()) {
      if (f.error) continue;
      const cmd = command(contract, f.type);
      if (!cmd.ts || !cmd.from) continue;
      const set = imports.get(cmd.from) ?? new Set<string>();
      cmd.imports.forEach((i) => set.add(i));
      imports.set(cmd.from, set);
      const data = stripBackendOnly(contract, f.result ?? f.event, cmd.root);
      const text = JSON.stringify(data, null, 1).split("\n");
      const first = body.length;
      body.push(`export const f${++n} = ${text[0]}`, ...text.slice(1, -1), `${text.at(-1)} satisfies ${cmd.ts};`);
      for (let i = first; i < body.length; i++) meaning.set(i, f.file);
    }
    for (const [from, names] of imports) {
      const value = [...names].some((x) => x === "setSettings");
      parts.push(`import ${value ? "" : "type "}{ ${[...names].join(", ")} } from ${JSON.stringify(join(FRONTEND, "src", from.replace(/^src\//, "")))};`);
    }
    const head = parts.length;
    const errors = tsc("fixtures-check", `${[...parts, ...body].join("\n")}\n`);
    const where = errors.map((e) => `${meaning.get(e.line - 1 - head) ?? "?"}: ${e.text}`);
    expect(where).toEqual([]);
  });
});

describe("coverage of the contract by the real payloads", () => {
  it("lists the fields the real payloads never showed (the Python tests must show them)", () => {
    const seen = new Set<string>();
    for (const f of fixtures()) {
      if (f.error) continue;
      validate(contract, f.result ?? f.event, command(contract, f.type).root).seen.forEach((s) => seen.add(s));
    }
    const fields = allFields(contract);
    // Informational: real Home Assistant can't show every state at once (the Python test makes up the rest).
    const unseen = [...fields.keys()].filter((k) => !seen.has(k));
    expect(unseen.length).toBeLessThan(fields.size);
  });
});
