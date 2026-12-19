/*
 * The websocket contract (frontend/contract/ws-contract.json): its little type language, a validator for payloads,
 * and the TypeScript checks that hold the card's types to it. The Python twin is tests/ws_contract.py.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

export type Node =
  | { k: "prim"; t: "string" | "number" | "integer" | "boolean" | "null" | "any" }
  | { k: "lit"; v: string }
  | { k: "ref"; name: string }
  | { k: "arr"; of: Node }
  | { k: "map"; of: Node }
  | { k: "union"; alts: Node[] }
  | { k: "obj"; name: string; fields: Field[]; backendOnly: Set<string>; cardOnly: Record<string, string>; rare: Record<string, string> };

export interface Field {
  name: string;
  optional: boolean;
  node: Node;
}

export interface Command {
  type: string;
  root: Node;
  ts?: string;
  imports: string[];
  from?: string;
}

export interface Contract {
  types: Map<string, Node>;
  commands: Command[];
  ids: Record<string, unknown>;
}

const PRIMS = new Set(["string", "number", "integer", "boolean", "null", "any"]);

/** Split at top-level `|` (not inside <> or ()). */
function splitTop(s: string): string[] {
  const out: string[] = [];
  let depth = 0;
  let cur = "";
  for (const ch of s) {
    if (ch === "<" || ch === "(") depth++;
    if (ch === ">" || ch === ")") depth--;
    if (ch === "|" && depth === 0) {
      out.push(cur);
      cur = "";
    } else cur += ch;
  }
  out.push(cur);
  return out.map((x) => x.trim());
}

export function parseExpr(expr: string): Node {
  const alts = splitTop(expr).map(parseAtom);
  return alts.length === 1 ? (alts[0] as Node) : { k: "union", alts };
}

function parseAtom(raw: string): Node {
  let s = raw.trim();
  let arrays = 0;
  while (s.endsWith("[]")) {
    arrays++;
    s = s.slice(0, -2).trim();
  }
  let node: Node;
  if (s.startsWith("(") && s.endsWith(")")) node = parseExpr(s.slice(1, -1));
  else if (s.startsWith("'") && s.endsWith("'")) node = { k: "lit", v: s.slice(1, -1) };
  else if (s.startsWith("#")) node = { k: "ref", name: s.slice(1) };
  else if (s.startsWith("map<") && s.endsWith(">")) node = { k: "map", of: parseExpr(s.slice(4, -1)) };
  else if (PRIMS.has(s)) node = { k: "prim", t: s as "string" };
  else throw new Error(`contract: can't read the type ${JSON.stringify(raw)}`);
  for (let i = 0; i < arrays; i++) node = { k: "arr", of: node };
  return node;
}

function parseObject(name: string, def: Record<string, unknown>): Node {
  const fields: Field[] = [];
  for (const [key, value] of Object.entries(def)) {
    if (key.startsWith("$")) continue;
    const optional = key.endsWith("?");
    const fname = optional ? key.slice(0, -1) : key;
    fields.push({ name: fname, optional, node: parseValue(`${name}.${fname}`, value) });
  }
  return {
    k: "obj",
    name,
    fields,
    backendOnly: new Set((def.$backend_only as string[] | undefined) ?? []),
    cardOnly: (def.$card_only as Record<string, string> | undefined) ?? {},
    rare: (def.$rare as Record<string, string> | undefined) ?? {},
  };
}

function parseValue(name: string, value: unknown): Node {
  if (typeof value === "string") return parseExpr(value);
  if (value && typeof value === "object" && !Array.isArray(value)) {
    const def = value as Record<string, unknown>;
    let node = parseObject(name, def);
    if (def.$array) node = { k: "arr", of: node };
    if (def.$null) node = { k: "union", alts: [node, { k: "prim", t: "null" }] };
    return node;
  }
  throw new Error(`contract: ${name} is neither a type nor an object`);
}

export const CONTRACT_PATH = fileURLToPath(new URL("../../contract/ws-contract.json", import.meta.url));

export function loadContract(path = CONTRACT_PATH): Contract {
  const raw = JSON.parse(readFileSync(path, "utf8")) as {
    types: Record<string, unknown>;
    commands: Record<string, { result?: string; event?: string; ts?: string; import?: string; from?: string }>;
    ids: Record<string, unknown>;
  };
  const types = new Map<string, Node>();
  for (const [name, def] of Object.entries(raw.types)) types.set(name, parseValue(name, def));
  const commands: Command[] = Object.entries(raw.commands).map(([type, c]) => ({
    type,
    root: parseExpr((c.result ?? c.event) as string),
    ...(c.ts ? { ts: c.ts } : {}),
    imports: c.import ? c.import.split(",").map((x) => x.trim()) : c.ts && /^[A-Za-z_]\w*$/.test(c.ts) ? [c.ts] : [],
    ...(c.from ? { from: c.from } : {}),
  }));
  return { types, commands, ids: raw.ids };
}

/** Every `#Name` the contract uses resolves. */
export function unknownRefs(c: Contract): string[] {
  const missing = new Set<string>();
  const walk = (n: Node): void => {
    if (n.k === "ref" && !c.types.has(n.name)) missing.add(n.name);
    if (n.k === "arr" || n.k === "map") walk(n.of);
    if (n.k === "union") n.alts.forEach(walk);
    if (n.k === "obj") n.fields.forEach((f) => walk(f.node));
  };
  c.types.forEach(walk);
  c.commands.forEach((x) => walk(x.root));
  return [...missing];
}

/* ------------------------------------------------------------------ */
/* Validation */

export interface Validation {
  errors: string[];
  /** "Type.field" seen with a value (for "every field is sent somewhere"). */
  seen: Set<string>;
}

function kindOf(v: unknown): string {
  if (v === null) return "null";
  if (Array.isArray(v)) return "array";
  return typeof v;
}

function resolve(c: Contract, n: Node): Node {
  let cur = n;
  for (let i = 0; cur.k === "ref" && i < 20; i++) {
    const t = c.types.get(cur.name);
    if (!t) throw new Error(`contract: unknown type #${cur.name}`);
    cur = t;
  }
  return cur;
}

function check(c: Contract, value: unknown, n: Node, path: string, out: Validation): void {
  const node = resolve(c, n);
  switch (node.k) {
    case "prim": {
      const ok =
        node.t === "any" ||
        (node.t === "null" && value === null) ||
        (node.t === "string" && typeof value === "string") ||
        (node.t === "boolean" && typeof value === "boolean") ||
        (node.t === "number" && typeof value === "number" && Number.isFinite(value)) ||
        (node.t === "integer" && typeof value === "number" && Number.isInteger(value));
      if (!ok) out.errors.push(`${path}: expected ${node.t}, got ${kindOf(value)} ${JSON.stringify(value)?.slice(0, 60)}`);
      return;
    }
    case "lit":
      if (value !== node.v) out.errors.push(`${path}: expected '${node.v}', got ${JSON.stringify(value)?.slice(0, 60)}`);
      return;
    case "arr":
      if (!Array.isArray(value)) {
        out.errors.push(`${path}: expected an array, got ${kindOf(value)}`);
        return;
      }
      value.forEach((v, i) => check(c, v, node.of, `${path}[${i}]`, out));
      return;
    case "map":
      if (kindOf(value) !== "object") {
        out.errors.push(`${path}: expected an object (map), got ${kindOf(value)}`);
        return;
      }
      for (const [k, v] of Object.entries(value as Record<string, unknown>)) check(c, v, node.of, `${path}.${k}`, out);
      return;
    case "union": {
      let best: Validation | null = null;
      for (const alt of node.alts) {
        const trial: Validation = { errors: [], seen: new Set() };
        check(c, value, alt, path, trial);
        if (!trial.errors.length) {
          trial.seen.forEach((s) => out.seen.add(s));
          return;
        }
        if (!best || trial.errors.length < best.errors.length) best = trial;
      }
      const kinds = node.alts.map((a) => describe(c, a)).join(" | ");
      // An object that is almost right says what's wrong in it; anything else says what it should be.
      if (best && kindOf(value) === "object" && node.alts.some((a) => resolve(c, a).k === "obj")) out.errors.push(...best.errors);
      else out.errors.push(`${path}: expected ${kinds}, got ${kindOf(value)} ${JSON.stringify(value)?.slice(0, 60)}`);
      return;
    }
    case "obj": {
      if (kindOf(value) !== "object") {
        out.errors.push(`${path}: expected an object (${node.name}), got ${kindOf(value)}`);
        return;
      }
      const obj = value as Record<string, unknown>;
      const known = new Set(node.fields.map((f) => f.name));
      for (const key of Object.keys(obj)) if (!known.has(key)) out.errors.push(`${path}.${key}: not in the contract (${node.name})`);
      for (const f of node.fields) {
        if (!(f.name in obj)) {
          if (!f.optional) out.errors.push(`${path}.${f.name}: missing (${node.name}.${f.name} is always sent)`);
          continue;
        }
        out.seen.add(`${node.name}.${f.name}`);
        check(c, obj[f.name], f.node, `${path}.${f.name}`, out);
      }
      return;
    }
    case "ref":
      return;
  }
}

function describe(c: Contract, n: Node): string {
  const node = resolve(c, n);
  if (node.k === "prim") return node.t;
  if (node.k === "lit") return `'${node.v}'`;
  if (node.k === "arr") return `${describe(c, node.of)}[]`;
  if (node.k === "map") return `map<${describe(c, node.of)}>`;
  if (node.k === "obj") return node.name;
  if (node.k === "union") return node.alts.map((a) => describe(c, a)).join("|");
  return "?";
}

export function validate(c: Contract, value: unknown, root: Node, path = "$"): Validation {
  const out: Validation = { errors: [], seen: new Set() };
  check(c, value, root, path, out);
  return out;
}

export function command(c: Contract, type: string): Command {
  const cmd = c.commands.find((x) => x.type === type);
  if (!cmd) throw new Error(`contract: no command ${type}`);
  return cmd;
}

/** Every "Type.field" of the contract (the ones a test or a fixture must show at least once). */
export function allFields(c: Contract): Map<string, string | null> {
  const out = new Map<string, string | null>();
  const walk = (n: Node): void => {
    if (n.k === "arr" || n.k === "map") walk(n.of);
    if (n.k === "union") n.alts.forEach(walk);
    if (n.k === "obj")
      for (const f of n.fields) {
        out.set(`${n.name}.${f.name}`, n.rare[f.name] ?? null);
        walk(f.node);
      }
  };
  c.types.forEach(walk);
  return out;
}

/** The value without the fields the card's types don't declare ($backend_only): what `satisfies` checks. */
export function stripBackendOnly(c: Contract, value: unknown, n: Node): unknown {
  const node = resolve(c, n);
  if (node.k === "arr" && Array.isArray(value)) return value.map((v) => stripBackendOnly(c, v, node.of));
  if (node.k === "map" && kindOf(value) === "object")
    return Object.fromEntries(Object.entries(value as Record<string, unknown>).map(([k, v]) => [k, stripBackendOnly(c, v, node.of)]));
  if (node.k === "union") {
    const alt = node.alts.find((a) => !validate(c, value, a).errors.length);
    return alt ? stripBackendOnly(c, value, alt) : value;
  }
  if (node.k === "obj" && kindOf(value) === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      if (node.backendOnly.has(k)) continue;
      const f = node.fields.find((x) => x.name === k);
      out[k] = f ? stripBackendOnly(c, v, f.node) : v;
    }
    return out;
  }
  return value;
}

/* ------------------------------------------------------------------ */
/* The card's TypeScript types against the contract (checked by tsc) */

export interface TsCheck {
  /** The generated file. */
  source: string;
  /** Line number (1-based) → what that line checks. */
  lines: Map<number, string>;
}

const HELPERS = `
type AllKeys<T> = T extends unknown ? keyof T : never;
type Prop<T, K extends PropertyKey> = T extends unknown ? (K extends keyof T ? T[K] : undefined) : never;
type Elem<T> = T extends readonly (infer U)[] ? U : never;
type Val<T> = T extends { [k: string]: infer V } ? V : never;
type Obj<T> = Exclude<NonNullable<T>, readonly unknown[] | string | number | boolean>;
declare function assignable<A extends B, B>(what: string): void;
declare function none<T extends never>(what: string): void;
`;

function tsLiteral(c: Contract, n: Node): string | null {
  const node = resolve(c, n);
  if (node.k === "prim") return node.t === "integer" ? "number" : node.t === "any" ? null : node.t;
  if (node.k === "lit") return JSON.stringify(node.v);
  return null;
}

/**
 * One TypeScript file: for each command with a card type, the contract's fields against the card's type at the
 * same place (keys both ways, optional where the backend may leave them out, every sent type accepted).
 */
export function tsChecks(c: Contract, srcDir: string): TsCheck {
  const lines: string[] = [];
  const meaning = new Map<number, string>();
  const emit = (code: string, what: string): void => {
    lines.push(code);
    meaning.set(lines.length, what);
  };
  const imports = new Map<string, Set<string>>();
  for (const cmd of c.commands) {
    if (!cmd.ts || !cmd.from) continue;
    const set = imports.get(cmd.from) ?? new Set<string>();
    cmd.imports.forEach((i) => set.add(i));
    imports.set(cmd.from, set);
  }
  for (const [from, names] of imports) lines.push(`import type { ${[...names].join(", ")} } from ${JSON.stringify(`${srcDir}/${from.replace(/^src\//, "")}`)};`);
  // `typeof setSettings` needs a value import.
  lines.push(...HELPERS.trim().split("\n"));
  let n = 0;
  const alias = (expr: string): string => {
    const name = `T${++n}`;
    lines.push(`type ${name} = ${expr};`);
    return name;
  };
  const walk = (node0: Node, t: string, what: string, depth: number): void => {
    if (depth > 12) return;
    const node = resolve(c, node0);
    const alts = node.k === "union" ? node.alts.map((a) => resolve(c, a)) : [node];
    const leaf = alts.map((a) => tsLiteral(c, a)).filter((x): x is string => x !== null);
    if (leaf.length && leaf.length === alts.length) {
      emit(`assignable<${leaf.join(" | ")}, ${t}>(${JSON.stringify(what)});`, `${what}: the card's type must accept ${leaf.join(" | ")}`);
      return;
    }
    if (leaf.length) emit(`assignable<${leaf.join(" | ")}, ${t}>(${JSON.stringify(what)});`, `${what}: the card's type must accept ${leaf.join(" | ")}`);
    for (const alt of alts) {
      if (alt.k === "arr") walk(alt.of, alias(`Elem<NonNullable<${t}>>`), `${what}[]`, depth + 1);
      else if (alt.k === "map") walk(alt.of, alias(`Val<NonNullable<${t}>>`), `${what}{}`, depth + 1);
      else if (alt.k === "obj") {
        const o = alias(`Obj<${t}>`);
        const sent = alt.fields.filter((f) => !alt.backendOnly.has(f.name)).map((f) => JSON.stringify(f.name));
        const known = [...alt.fields.map((f) => JSON.stringify(f.name)), ...Object.keys(alt.cardOnly).map((k) => JSON.stringify(k))];
        if (sent.length)
          emit(`none<Exclude<${sent.join(" | ")}, AllKeys<${o}>>>(${JSON.stringify(what)});`, `${what} (${alt.name}): the backend sends these fields, the card's type doesn't declare them`);
        emit(
          `none<Exclude<AllKeys<${o}>, ${known.length ? known.join(" | ") : "never"}>>(${JSON.stringify(what)});`,
          `${what} (${alt.name}): the card's type declares these fields, the backend never sends them`,
        );
        for (const f of alt.fields) {
          if (alt.backendOnly.has(f.name)) continue;
          const ft = alias(`Prop<${o}, ${JSON.stringify(f.name)}>`);
          if (f.optional) emit(`assignable<undefined, ${ft}>(${JSON.stringify(`${what}.${f.name}`)});`, `${what}.${f.name}: may be left out, the card's type must make it optional`);
          walk(f.node, ft, `${what}.${f.name}`, depth + 1);
        }
      }
    }
  };
  for (const cmd of c.commands) {
    if (!cmd.ts) continue;
    walk(cmd.root, alias(cmd.ts), cmd.type, 0);
  }
  return { source: `${lines.join("\n")}\n`, lines: meaning };
}
