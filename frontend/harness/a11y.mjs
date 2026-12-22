// Accessibility check of the harness with axe-core (WCAG 2.2 A/AA), light + dark, shadow DOM included.
import { chromium } from "@playwright/test";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { serve } from "./serve.mjs";

const require = createRequire(import.meta.url);
const axeSource = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let total = 0;
// 0.6.5: failing integrations (rows open, Ignore menu open), System health's settings, the Watches dialog, the start grace.
const V065 = { v2unsaved: "&scenario=owner&variant=sysint", v2sysinc: "&scenario=owner&variant=sysint", v2sysint: "&scenario=owner&variant=sysint", v2sysmenu: "&scenario=owner&variant=sysint", v2system: "&scenario=owner&variant=sysint", v2watches: "&scenario=owner&variant=sysint", v2start: "&scenario=owner&variant=sysint-start" };
// 0.7: the Host tile (OK, a disk over its limit, CPU past it), its dialog, Settings › Host limits (and without a source).
const V070 = {
  v2hostok: "&scenario=owner&variant=allok&host=ok",
  v2hostdisk: "&scenario=owner&variant=allok&host=disk",
  v2hostdialog: "&scenario=owner&variant=allok&host=cpu",
  v2hostdenied: "&scenario=owner&variant=allok&host=denied",
  v2hostlimits: "&scenario=owner&variant=allok&host=disk",
  v2hostnone: "&scenario=owner&variant=allok&host=none",
  // 0.7: watches that can't check (the grouped line open), one grey, the picker from Choose sensors.
  v2cantcheck: "&scenario=owner&variant=cantcheck",
  v2cantone: "&scenario=owner&variant=cantcheck-one",
  v2cantpick: "&scenario=owner&variant=cantcheck",
  v2cantignore: "&scenario=owner&variant=cantcheck",
  v2homeinc: "&scenario=owner&variant=homeinc-open",
  v2otherhomes: "&scenario=owner&variant=homeinc-others",
  // QA batch 1: a home waiting for a slot (its line and links); a Safety watch that can't check before a warning.
  v2slot: "&scenario=owner&variant=allok&slot=1",
  v2cantwarn: "&scenario=owner&variant=cantcheck-warn",
  v2cantgone: "&scenario=owner&variant=cantcheck-gone",
};
// 0.7, one mode: watches over the home's check limit, Homes not available, a limited connection (and its Details).
const V070ONE = {
  v2overlimit: "&scenario=owner&overlimit=5",
  v2homesoff: "&scenario=owner&homesoff=1",
  v2homeonly: "&scenario=owner&variant=unack&access=home_only",
  v2readonly: "&scenario=owner&variant=unack&access=read",
  v2homeonlydialog: "&scenario=owner&variant=unack&access=home_only",
  // Batch 2: a connection that can't add the home; "Home Assistant online" without a home (its Details); System
  // health's own rows (recorder, restarts, a reboot required); "+2 more" over the limit with its tooltip open.
  v2homeblocked: "&scenario=owner&homeblocked=1",
  // Review r35: the home was removed in WatchFor (Repairs offers to add it again).
  v2homeremoved: "&scenario=owner&homeremoved=1",
  v2nohomedialog: "&scenario=owner&homesoff=1",
  v2sysrows: "&scenario=owner&variant=allok&sysrows=1",
  v2moretip: "&scenario=owner&variant=allok&overlimit=5",
  // 0.7.1: every battery (the Batteries view, 60 devices with long names), and its Ignore menu open.
  v2batteries: "&scenario=owner&batteries=many",
  v2batteriesmenu: "&scenario=owner&batteries=many",
  // 0.7.4: an OK battery's ⋯ menu open (Don't watch this battery); How WatchFor works (light and dark).
  v2batteriesmore: "&scenario=owner",
  v2help: "&scenario=owner",
  v2helplt: "&scenario=owner&lang=lt",
};
// 0.7.1: a WatchFor server's charts (a tooltip shown from the keyboard), offline, a failed read, "Administrators only".
const V071 = {
  v2serverdialog: "&scenario=owner&variant=allok&servers=1",
  v2serveroffline: "&scenario=owner&variant=allok&servers=1",
  v2servererror: "&scenario=owner&variant=allok&servers=1",
  v2serverdenied: "&scenario=owner&variant=allok&servers=1&serversdenied=1",
  // QA r6: a new server ("Since …", its first bucket's tooltip), and one 7-day bucket (dots).
  v2servernew: "&scenario=owner&variant=allok&servers=1&newservers=1",
  v2serveronebucket: "&scenario=owner&variant=allok&servers=1&newservers=1",
};
// 0.7.1: the watch editor (as opened, a field wrong, the sensor search open, saved with Undo, read-only).
const V071E = {
  v2editor: "&scenario=owner",
  v2editorerr: "&scenario=owner",
  v2editorlist: "&scenario=owner",
  v2editorsaved: "&scenario=owner",
  v2editorro: "&scenario=owner&admin=0",
  // The state select: "Other value…" with its text, and sensors that share no state (said so, typed).
  v2editorother: "&scenario=owner",
  v2editornone: "&scenario=owner",
};
// QA 0.7.1: the start hold (a fresh install: Needs attention's grey "Checking" line), a watch of your own failing with
// its incident beside a server listed for its CPU (the hero's words).
const V071H = {
  v2holdfresh: "&scenario=owner&variant=allok&hold=fresh",
  v2hostfirst: "&scenario=owner&variant=allok&host=first",
  v2dooropen: "&scenario=owner&variant=door-open&servers=cpu",
  v2severity: "&scenario=owner&variant=severity-one-leak&admin=0",
  // QA batch 8: a new SSL monitor with no expiry yet ("No report yet" in its tile and Certificates & domains), two
  // monitors named after a state; the Batteries view for someone who isn't an administrator (no action column).
  v2qa8: "&scenario=owner&qa8=1",
  v2batteriesro: "&scenario=owner&admin=0",
};
// 0.7.2: System health's error spikes and stopped apps (its dialog, Needs attention's list with an Ignore menu open,
// Ignored & paused with one of each).
const V072 = {
  v2sys072: "&scenario=owner&variant=allok&sys072=1",
  v2sys072menu: "&scenario=owner&variant=allok&sys072=1",
  v2sys072review: "&scenario=owner&variant=allok&sys072=1",
};
Object.assign(V065, V070, V070ONE, V071, V071E, V071H, V072);
for (const view of ["overview", "layouts", "states", "tiles", "tileslocked", "v2", "v2certs", "v2dialog", "v2unack", "v2resolve", "v2settings", "v2abandoned", "v2automate", "v2allclear", "v2leftout", "v2review", ...Object.keys(V065)].filter((v) => !process.env.VIEWS || process.env.VIEWS.split(",").includes(v))) {
  for (const theme of ["light", "dark"]) {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    if (V065[view]) await page.goto(`${base}?view=v2${V065[view]}&theme=${theme}&push=0`);
    // 0.7: monitor tiles on a limited connection: the lock (focused, as a keyboard reaches it) says why.
    else if (view === "tileslocked") await page.goto(`${base}?view=tiles&access=home_only&theme=${theme}&push=0`);
    else await page.goto(`${base}?view=${["v2dialog", "v2unack", "v2resolve", "v2settings", "v2abandoned", "v2automate", "v2allclear", "v2leftout", "v2review"].includes(view) ? "v2" : view}${view === "v2allclear" ? "&scenario=owner&variant=allclear-tip" : view === "v2leftout" ? "&scenario=mediaquiet" : ""}${view === "v2review" ? "&scenario=owner&variant=gone050" : view === "v2unack" ? "&scenario=owner&variant=unack" : view === "v2resolve" ? "&scenario=owner&variant=twoinc" : view === "v2abandoned" ? "&scenario=owner&variant=abandoned" : view === "v2settings" || view === "v2automate" ? "&scenario=owner" : ""}&theme=${theme}&push=0`);
    await page.waitForFunction(() => window.__wf?.ready === true);
    await page.waitForTimeout(900);
    if (view === "v2dialog") {
      await page.locator("watchfor-panel-card").nth(3).locator("button.mtile").first().click();
      await page.waitForTimeout(500);
    }
    if (view === "v2help" || view === "v2helplt") {
      await page.locator("watchfor-panel-card").first().locator("button.help-btn").click();
      await page.waitForTimeout(500);
    }
    if (view === "v2batteries" || view === "v2batteriesmenu" || view === "v2batteriesro" || view === "v2batteriesmore") {
      await page.locator("watchfor-panel-card").nth(2).locator("button.wlink").click();
      await page.waitForTimeout(500);
      if (view === "v2batteriesmore") {
        await page.locator("watchfor-panel-card").nth(2).locator("dialog.bat-dlg .brow", { hasText: "Bathroom leak sensor" }).locator("watchfor-ignore[more] button.ign").click();
        await page.waitForTimeout(300);
      }
      if (view === "v2batteriesmenu") {
        await page.locator("watchfor-panel-card").nth(2).locator("dialog.bat-dlg watchfor-ignore button.ign:not(.more)").first().click();
        await page.waitForTimeout(300);
      }
    }
    if (view === "v2review") {
      // 0.6.4: Ignored & paused, reviewed from Home health's footer.
      await page.locator("watchfor-panel-card .pf-sil").getByRole("button", { name: "Review" }).click();
      await page.waitForTimeout(400);
    }
    if (view === "v2settings") {
      await page.locator("watchfor-panel-card").first().getByRole("button", { name: "WatchFor settings" }).click();
      await page.waitForTimeout(300);
      await page.locator("watchfor-panel-card").first().locator("watchfor-settings .mi").first().click();
      await page.waitForTimeout(300);
    }
    if (view === "v2automate") {
      await page.locator("watchfor-panel-card").nth(3).locator("button.mtile", { hasText: "Website" }).first().click();
      await page.waitForTimeout(600);
      await page.locator("watchfor-panel-card").nth(3).locator("watchfor-detail").getByRole("button", { name: "Automate…" }).click();
      await page.waitForTimeout(300);
    }
    if (view === "v2leftout") {
      // 0.4.5: "Ignored: 1 · Not counted: 1" opens the list, one line counted anyway (inline Undo).
      await page.locator("button.wtile", { hasText: "Device health" }).first().click();
      await page.waitForTimeout(500);
      await page.locator("a.chip.ignored").first().click();
      await page.waitForTimeout(500);
      await page.locator("div.ex", { hasText: "Samsung" }).getByRole("button").click();
      await page.waitForTimeout(400);
    }
    // 0.7.5: Needs attention (card 1) shows a row's failing integrations under it, no expanding: its words open its
    // details (v2sysint); the first integration's Ignore menu, on the dashboard (v2sysmenu).
    if (view === "v2sysint") {
      await page.locator("watchfor-panel-card").nth(1).locator("li.na-row", { hasText: "System health" }).locator("button.na-hit").click();
      await page.waitForTimeout(500);
    }
    if (view === "v2sysmenu") {
      await page.locator("watchfor-panel-card").nth(1).locator("li.na-row", { hasText: "System health" }).locator("watchfor-entry-row").first().locator("watchfor-ignore button.ign").click();
      await page.waitForTimeout(300);
    }
    if (view === "v2system") {
      await page.locator("watchfor-panel-card").nth(2).locator("button.wtile", { hasText: "System health" }).first().click();
      await page.waitForTimeout(600);
      await page.locator("watchfor-panel-card").nth(2).locator("watchfor-detail").getByRole("button", { name: "Edit this watch" }).click();
      await page.waitForTimeout(400);
    }
    if (view === "v2unsaved") {
      // 0.6.6: unsaved edits, then Escape: the dialog asks.
      await page.locator("watchfor-panel-card").nth(2).locator(".pfoot").getByRole("button", { name: "Change" }).click();
      await page.waitForTimeout(400);
      await page.locator("watchfor-panel-card").nth(2).locator("watchfor-settings dialog[open]").getByRole("button", { name: "Only MQTT" }).click();
      await page.keyboard.press("Escape");
      await page.waitForTimeout(300);
    }
    if (view === "v2sysinc") {
      await page.locator("watchfor-panel-card").nth(2).locator("button.wtile", { hasText: "System health" }).first().click();
      await page.waitForTimeout(700);
    }
    if (view === "v2watches") {
      await page.locator("watchfor-panel-card").nth(2).locator(".pfoot").getByRole("button", { name: "Edit watches" }).click();
      await page.waitForTimeout(500);
    }
    if (view === "v2start") {
      await page.locator("watchfor-panel-card").nth(2).locator("button.wtile", { hasText: "System health" }).first().click();
      await page.waitForTimeout(600);
    }
    if (view === "v2hostdialog" || view === "v2hostlimits") {
      await page.locator("watchfor-panel-card").first().locator("button.host-tile").click();
      await page.waitForTimeout(500);
      if (view === "v2hostlimits") {
        await page.locator("watchfor-panel-card").first().locator("watchfor-host-dialog").getByRole("button", { name: "Change limits" }).click();
        await page.waitForTimeout(400);
      }
    }
    // 0.7.5: the can't-check row is in Needs attention (card 1).
    if (view === "v2cantignore") {
      await page.locator("watchfor-panel-card").nth(1).locator("li.cant-row").getByRole("button", { name: "Ignore: Bathroom leak sensor" }).click();
      await page.waitForTimeout(300);
    }
    if (view === "v2cantpick") {
      await page.locator("watchfor-panel-card").nth(1).locator("li.cant-row").getByRole("button", { name: "Choose sensors: Water leak" }).click();
      await page.waitForTimeout(700);
    }
    if (view === "v2hostnone") {
      await page.locator("watchfor-panel-card").first().getByRole("button", { name: "WatchFor settings" }).click();
      await page.waitForTimeout(300);
      await page.locator("watchfor-panel-card").first().locator("watchfor-settings .mi", { hasText: "Host limits" }).click();
      await page.waitForTimeout(300);
    }
    if (view === "v2homeonlydialog") {
      await page.locator("watchfor-panel-card").nth(3).locator("button.mtile", { hasText: "Website" }).first().click();
      await page.waitForTimeout(500);
    }
    if (view === "v2nohomedialog") {
      await page.locator("watchfor-panel-card").nth(2).locator("button.wtile", { hasText: "Home Assistant online" }).first().click();
      await page.waitForTimeout(500);
    }
    if (view === "v2sysrows") {
      await page.locator("watchfor-panel-card").nth(2).locator("button.wtile", { hasText: "System health" }).first().click();
      await page.waitForTimeout(600);
    }
    if (view.startsWith("v2editor")) {
      const hh = page.locator("watchfor-panel-card").nth(2);
      await hh.locator("button.wtile", { hasText: "Water leak" }).first().click();
      await page.waitForTimeout(500);
      await hh.locator("watchfor-detail").getByRole("button", { name: view === "v2editorro" ? "See its settings" : "Edit this watch" }).click();
      await page.waitForTimeout(600);
      const ed = hh.locator("watchfor-settings dialog watchfor-watch-editor");
      if (view === "v2editorerr") {
        await ed.locator("#we-name").fill("");
        await ed.getByRole("button", { name: "Save" }).click();
        await page.waitForTimeout(300);
      }
      if (view === "v2editorlist") {
        await ed.locator("#we-add").fill("leak");
        await page.waitForTimeout(200);
      }
      if (view === "v2editorother") {
        await ed.locator("#we-value").selectOption({ label: "Other value…" });
        await ed.locator("#we-value-other").fill("moist");
        await page.waitForTimeout(200);
      }
      if (view === "v2editornone") {
        await ed.locator("#we-add").fill("washing machine status");
        await ed.locator("#we-list [role=option]").first().click();
        await page.waitForTimeout(500);
      }
      if (view === "v2editorsaved") {
        await ed.locator("#we-for_minutes").fill("5");
        await ed.getByRole("button", { name: "Save" }).click();
        await page.waitForTimeout(400);
      }
    }
    if (view === "v2sys072") {
      await page.locator("watchfor-panel-card").nth(2).locator("button.wtile", { hasText: "System health" }).first().click();
      await page.waitForTimeout(600);
    }
    if (view === "v2sys072menu") {
      await page.locator("watchfor-panel-card").nth(1).locator(".dev-list li.said").first().locator("watchfor-ignore button.ign").click();
      await page.waitForTimeout(300);
    }
    if (view === "v2sys072review") {
      await page.locator("watchfor-panel-card .pf-sil").getByRole("button", { name: "Review" }).click();
      await page.waitForTimeout(400);
    }
    if (view === "v2moretip") {
      await page.locator("watchfor-panel-card").nth(2).locator("button.more-names").click();
      await page.waitForTimeout(200);
    }
    if (V071[view]) {
      const name = { v2serveroffline: "backup-box", v2servererror: "staging-2", v2servernew: "fresh-vm", v2serveronebucket: "just-added" }[view] ?? "edge-eu-1";
      await page.locator("watchfor-panel-card").filter({ has: page.locator("ul.hlist") }).first().locator("button.hrow", { hasText: name }).click();
      await page.waitForTimeout(600);
      if (view === "v2serverdialog") {
        await page.locator("watchfor-server-charts .plot").first().focus();
        await page.keyboard.press("ArrowLeft");
        await page.waitForTimeout(150);
      }
      if (view === "v2servernew") {
        await page.locator("watchfor-server-charts .plot").first().focus();
        await page.keyboard.press("Home");
        await page.waitForTimeout(150);
      }
      if (view === "v2serveronebucket") {
        await page.locator("watchfor-server-charts").getByRole("button", { name: "7 d" }).click();
        await page.waitForTimeout(600);
      }
    }
    if (view === "tileslocked") {
      await page.locator("watchfor-monitor-card").nth(1).locator(".incident .access-note").focus();
      await page.waitForTimeout(100);
    }
    if (view === "v2resolve") {
      await page.locator("watchfor-panel-card").nth(1).getByRole("button", { name: /^Resolve: / }).first().click();
      await page.waitForTimeout(400);
    }
    await page.addScriptTag({ content: axeSource });
    const res = await page.evaluate(async () => {
      // Only our cards (the harness chrome is not shipped).
      const r = await window.axe.run(
        { include: [["watchfor-status-card"], ["watchfor-monitor-card"], ["watchfor-panel-card"], ["watchfor-confirm"], ["watchfor-settings"], ["watchfor-detail"]] },
        { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] } },
      );
      return r.violations.map((v) => ({ id: v.id, impact: v.impact, n: v.nodes.length, sample: v.nodes.slice(0, 2).map((n) => n.failureSummary?.split("\n").slice(0, 2).join(" ") + " @ " + n.target.join(" ")) }));
    });
    total += res.reduce((a, v) => a + v.n, 0);
    console.log(`${view}/${theme}: ${res.length ? res.map((v) => `${v.id}(${v.impact})×${v.n}`).join(", ") : "no violations"}`);
    for (const v of res) for (const s of v.sample) console.log("   ", s.slice(0, 260));
    await page.close();
  }
}
await browser.close();
server.close();
console.log(`total violating nodes: ${total}`);
process.exitCode = total ? 1 : 0;
