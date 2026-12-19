// The e2e run as a report: node e2e/report.mjs > e2e/e2e-report.md (after e2e/run.sh, from e2e/.run).
//
// Each step with PASS/FAIL, how long it took and its screenshot (a path relative to e2e/), then what the suite
// doesn't click and why (e2e/COVERAGE.md part (a): the controls left to a real-HA QA step). Public-safe: it
// prints no host names, ids or paths outside e2e/.
import { existsSync, readFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const E2E = dirname(fileURLToPath(import.meta.url));
const RUN = process.env.E2E_RUN_DIR ?? join(E2E, ".run");
const rows = readFileSync(join(RUN, "results.jsonl"), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const version = (() => {
  const f = join(RUN, "ha-config", ".HA_VERSION");
  return existsSync(f) ? readFileSync(f, "utf8").trim() : "unknown";
})();
// The run's day: when its last step was written.
const ran = statSync(join(RUN, "results.jsonl")).mtime;
const cell = (s) => String(s ?? "").replace(/\|/g, "/").replace(/\s+/g, " ").trim();
const secs = (ms) => (typeof ms === "number" ? `${(ms / 1000).toFixed(1)} s` : "—");

const failed = rows.filter((r) => !r.ok);
const sections = [...new Set(rows.map((r) => r.section))];
const out = [];
const w = (s = "") => out.push(s);
w("# e2e report: the WatchFor panel in a real Home Assistant");
w();
w(`- Home Assistant ${version} (container), this integration mounted as-is, the WatchFor mock (offline).`);
w(`- Run on ${ran.toISOString().slice(0, 10)}: **${rows.length - failed.length}/${rows.length} steps passed**${failed.length ? `, ${failed.length} failed` : ""}.`);
w("- How: `e2e/run.sh` (e2e/README.md). Screenshots: one per step, `.run/shots/NNN.png` beside this file after a");
w("  run (the run's artifact, not committed).");
w();
w("| Group | Steps | Passed |");
w("|---|---|---|");
for (const s of sections) {
  const r = rows.filter((x) => x.section === s);
  w(`| ${cell(s)} | ${r.length} | ${r.filter((x) => x.ok).length} |`);
}
w();
if (failed.length) {
  w("## Failed");
  w();
  for (const r of failed) w(`- ${cell(r.section)} › ${cell(r.name)}: ${cell(r.extra) || "(no detail)"}`);
  w();
}
w("## Every step");
for (const s of sections) {
  w();
  w(`### ${s}`);
  w();
  w("| | Step | Took | Screenshot |");
  w("|---|---|---|---|");
  for (const r of rows.filter((x) => x.section === s)) {
    w(`| ${r.ok ? "PASS" : "FAIL"} | ${cell(r.name)} | ${secs(r.ms)} | ${r.shot ? `\`.run/${r.shot}\`` : "—"} |`);
  }
}
w();

// What the suite doesn't click: COVERAGE.md part (a)'s rows without an e2e step.
const cov = readFileSync(join(E2E, "COVERAGE.md"), "utf8").split("\n");
const start = cov.findIndex((l) => l.startsWith("## (a)"));
const end = cov.findIndex((l, i) => i > start && l.startsWith("## "));
const left = cov
  .slice(start, end)
  .filter((l) => l.startsWith("| `"))
  .map((l) => l.split(" | ").map((x) => x.replace(/^\|\s*|\s*\|$/g, "").trim()))
  .filter((c) => c[3] === "—");
// Why a control isn't clicked here: the state it needs, which this offline run doesn't make.
const NEEDS = {
  "hero.other-homes.link": "another home in the organization with a problem (the mock serves one home)",
  "att.waiting.links": "a home waiting for a free slot (the mock doesn't model plan limits)",
  "hh.note.open-repairs": "a home blocked or removed in WatchFor (the mock doesn't model it)",
  "alerts-off.turn-on": "a check turned off in WatchFor's Alerting (the mock has no GET /homes/{id}/alerting)",
  "att.z2m.in-z2m": "Zigbee2MQTT's own frontend to open (the e2e broker has none)",
  "bat.name.non-admin": "a second Home Assistant user who isn't an administrator (the run logs in as the owner)",
  "ed.readonly": "a second Home Assistant user who isn't an administrator (the run logs in as the owner)",
};
w("## Not clicked here, and why");
w();
w(`${left.length} of the 0.7.0 and 0.7.1 controls (e2e/COVERAGE.md part (a)) are not clicked by this run. Each has a`);
w("real-HA QA step in e2e/COVERAGE.md (what to click, what to check, one shot).");
w();
w("**They need a state this offline run doesn't make:**");
w();
for (const c of left.filter((x) => NEEDS[x[0].replace(/`/g, "")])) w(`- ${c[0]} (${c[1]}): ${NEEDS[c[0].replace(/`/g, "")]}`);
w();
w("**They could be clicked here; no step yet** (the next ones to add, in the groups they belong to):");
w();
for (const c of left.filter((x) => !NEEDS[x[0].replace(/`/g, "")])) w(`- ${c[0]}: ${c[1]}`);
w();
w("Also outside this run: the app's QR code (the mock is plain http; the integration reads the QR only over");
w("https) and email routing (a login-auth connection only). The Python tests cover both.");
process.stdout.write(`${out.join("\n")}\n`);
