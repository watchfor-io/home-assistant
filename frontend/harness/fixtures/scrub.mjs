// Scrub raw websocket captures (capture.mjs) into harness/fixtures/real/*.json, or check committed fixtures.
//
//   node harness/fixtures/scrub.mjs --in /private/raw/dir [--out harness/fixtures/real] [--captured-at ISO]
//                                   [--server https://your-watchfor.example] [--integration-at REV]
//                                   [--watchfor "what answered as WatchFor"]
//   node harness/fixtures/scrub.mjs --check DIR [DIR …]          (CI: exits 1 on anything that looks private)
//
// What goes: the WatchFor server's origin (--server, or WATCHFOR_URL; → https://watchfor.io), ping tokens (/p/…),
// API keys, e-mail addresses other than @resend.dev, and the HA user's name. Ids are replaced with stable fake
// ones, the same fake everywhere the same real id appears (so a watch's device id still matches its battery row):
//   UUIDs → 00000000-0000-4000-8000-0000000000NN, ULIDs (entry ids) → 01JFAKE…NN, 32-hex registry ids → feed…NN.
// Watch option ids (12 hex) and incident numbers stay: they identify nobody, and the id forms are what the
// contract tests check. Finally every file is searched again for anything that looks private; one hit fails.
//
// Private patterns: names that must never be published but that this public repository mustn't name either (your
// servers, your organization) come from WATCHFOR_PRIVATE_PATTERNS (one regular expression per line) and from the
// git-ignored file e2e/mock/private-patterns.txt. They are replaced (an origin by https://watchfor.io, anything else
// by "redacted") and checked like the rest. Without any, scrubbing and --check stop with an error (a private name
// would pass unseen) unless --generic-only says that's intended: CI, which has no private names, passes it.
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

// --generic-only is a switch of its own, never an option's value (taken out before the rest is read).
const GENERIC_ONLY = process.argv.includes("--generic-only");
const args = process.argv.slice(2).filter((a) => a !== "--generic-only");
const opt = (k, d) => {
  const i = args.indexOf(k);
  return i >= 0 ? args[i + 1] : d;
};

/** The private patterns (env and the local, git-ignored file): case-insensitive regular expressions. */
export function privatePatterns() {
  const file = fileURLToPath(new URL("../../../e2e/mock/private-patterns.txt", import.meta.url));
  const lines = [...(process.env.WATCHFOR_PRIVATE_PATTERNS ?? "").split("\n"), ...(existsSync(file) ? readFileSync(file, "utf8").split("\n") : [])];
  return lines.map((l) => l.trim()).filter((l) => l && !l.startsWith("#")).map((l) => new RegExp(l, "gi"));
}

/** Stop loudly when no private pattern is loaded, unless only the generic rules are meant (--generic-only, CI). */
function requirePrivatePatterns() {
  if (GENERIC_ONLY || privatePatterns().length > 0) return;
  console.error(
    "NO PRIVATE PATTERNS: e2e/mock/private-patterns.txt is missing or empty and WATCHFOR_PRIVATE_PATTERNS is unset, so only the generic rules would run and a private name could pass. Copy the git-ignored file from your main checkout, or pass --generic-only where that is intended (CI).",
  );
  process.exit(2);
}

const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const PING = /\/p\/[A-Za-z0-9_-]{8,}/g;
const KEY = /\bwf_(?:live|test|ha)_[A-Za-z0-9_]{8,}/g;
const EMAIL = /[A-Za-z0-9._%+*-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
const UUID = /\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/gi;
const ULID = /\b0[0-9A-HJKMNP-TV-Z]{25}\b/g;
const HEX32 = /\b[0-9a-f]{32}\b/g;

/** Generic leak rules (no private names): what a committed fixture must never hold. */
const GENERIC_LEAKS = [
  [/\/p\/(?!ping-token-redacted)[A-Za-z0-9_-]{8,}/, "ping token"],
  [/wf_(?:live|test|ha)_(?!redacted|e2e0)[A-Za-z0-9_]{8,}/, "API key"],
  [/[A-Za-z0-9._%+-]+@(?!resend\.dev\b|example\.com\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}/, "e-mail"],
  [/eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}/, "token"],
  // Ids: only the fake forms the scrubbers write (scrub.mjs, e2e/mock/record_rest.py).
  [/\b(?!00000000-0000-)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/i, "a real UUID (organization, home, monitor …)"],
  [/\b(?!01JFAKE)0[0-9A-HJKMNP-TV-Z]{25}\b/, "a real config entry id"],
  [/\b(?!feed)[0-9a-f]{32}\b/, "a real registry id"],
  // IPv4 addresses other than loopback, 0.0.0.0 and the documentation ranges (RFC 5737).
  [/(?<![\d.])(?!127\.|0\.0\.0\.0|192\.0\.2\.|198\.51\.100\.|203\.0\.113\.)(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}(?![\d.])/, "an IP address"],
];

/** What in `text` looks private: [[rule, what], …] (empty: nothing). */
export function leaksIn(text, extra = []) {
  return [...GENERIC_LEAKS, ...privatePatterns().map((re) => [new RegExp(re.source, "i"), "a private name"]), ...extra].filter(([re]) => re.test(text));
}

function check(dirs) {
  let bad = 0;
  let seen = 0;
  for (const dir of dirs) {
    for (const f of readdirSync(dir).filter((x) => x.endsWith(".json")).sort()) {
      seen += 1;
      const hits = leaksIn(readFileSync(join(dir, f), "utf8"));
      if (hits.length) {
        bad += 1;
        console.log(`LEAK  ${join(dir, f)}: ${hits.map(([, w]) => w).join(", ")}`);
      }
    }
  }
  console.log(bad ? `${bad} of ${seen} files hold something private` : `${seen} files: nothing private (${privatePatterns().length} private patterns besides the generic rules)`);
  process.exit(bad ? 1 : 0);
}

function run() {
  const input = opt("--in");
  if (!input) throw new Error("--in DIR (the raw captures) or --check DIR is required");
  const out = opt("--out", fileURLToPath(new URL("./real/", import.meta.url)));
  const capturedAt = opt("--captured-at", new Date().toISOString());
  const server = opt("--server", process.env.WATCHFOR_URL ?? "");
  mkdirSync(out, { recursive: true });
  const origins = [
    ...(server ? [new RegExp(escape(new URL(server).origin), "gi")] : []),
    ...privatePatterns().map((re) => new RegExp(`https?://[^\\s"'/]*(?:${re.source})[^\\s"'/]*`, "gi")),
  ];
  const people = [process.env.HA_USER, process.env.HA_NAME].filter((x) => x && x.length > 2);
  const maps = { uuid: new Map(), ulid: new Map(), hex: new Map() };
  const fake = (kind, real, make) => {
    const m = maps[kind];
    if (!m.has(real)) m.set(real, make(m.size + 1));
    return m.get(real);
  };
  const pad = (n, w) => String(n).padStart(w, "0");
  const scrubString = (s) => {
    let v = s;
    for (const re of origins) v = v.replace(re, "https://watchfor.io");
    for (const re of privatePatterns()) v = v.replace(re, "redacted");
    v = v.replace(PING, "/p/ping-token-redacted");
    v = v.replace(KEY, "wf_live_redacted");
    v = v.replace(EMAIL, (e) => (e.toLowerCase().endsWith("@resend.dev") ? e : "someone@example.com"));
    v = v.replace(UUID, (u) => fake("uuid", u.toLowerCase(), (n) => `00000000-0000-4000-8000-${pad(n, 12)}`));
    v = v.replace(ULID, (u) => fake("ulid", u, (n) => `01JFAKE${pad(n, 19)}`));
    v = v.replace(HEX32, (h) => fake("hex", h, (n) => `feed${pad(n, 28)}`));
    for (const p of people) v = v.split(p).join("QA owner");
    return v;
  };
  const scrub = (value) => {
    if (typeof value === "string") return scrubString(value);
    if (Array.isArray(value)) return value.map(scrub);
    if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([k, v]) => [scrubString(k), scrub(v)]));
    return value;
  };
  const files = readdirSync(input).filter((f) => f.endsWith(".json")).sort();
  const written = [];
  for (const f of files) {
    const clean = scrub(JSON.parse(readFileSync(join(input, f), "utf8")));
    const text = `${JSON.stringify(clean, null, 2)}\n`;
    // Anything still looking private stops the run (nothing is written for it).
    const leaks = leaksIn(text, people.map((p) => [new RegExp(escape(p)), "HA user"]));
    if (leaks.length) throw new Error(`${f}: still holds ${leaks.map(([, w]) => w).join(", ")}`);
    writeFileSync(join(out, f), text);
    written.push(f);
  }
  const manifest = {
    captured_at: capturedAt,
    how: "harness/fixtures/capture.mjs against a real Home Assistant (2026.12.2) running this integration, then scrub.mjs",
    ...(opt("--integration-at") ? { integration_at: opt("--integration-at") } : {}),
    ...(opt("--watchfor") ? { watchfor: opt("--watchfor") } : {}),
    ids: { uuids: maps.uuid.size, entry_ids: maps.ulid.size, registry_ids: maps.hex.size },
    files: written,
  };
  writeFileSync(join(out, "manifest.json"), `${JSON.stringify(manifest, null, 2)}\n`);
  console.log(`scrubbed ${written.length} files into ${out}`);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  requirePrivatePatterns();
  if (args.includes("--check")) check(args.filter((a) => a !== "--check"));
  else run();
}
