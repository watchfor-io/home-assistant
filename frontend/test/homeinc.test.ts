import { describe, expect, it, vi } from "vitest";
import { strings } from "../src/i18n";
import { collectItems, homeIncidents, itemIncident, watchRuleNames, type Item, type WatchItem } from "../src/model";
import { baseFor, computeKpis, itemIncidents, pulseState } from "../src/overview";
import type { StatusPayload, WfEntry, WfIncident, WfWatch } from "../src/types";

// 0.7, home mode: a watch's incidents are the home monitor's, one rule per check named after it.
const t = strings("en");
const inc = (extra: Partial<WfIncident> = {}): WfIncident => ({
  id: 7,
  title: "Water leak",
  rule_name: "Water leak",
  monitor_id: "home",
  monitor_name: "Home",
  severity: "critical",
  acknowledged: true,
  started_at: "2026-12-18T19:00:00Z",
  ...extra,
});
const entry = (incidents: WfIncident[], extra: Partial<WfEntry> = {}): WfEntry => ({
  entry_id: "e",
  home: { state: "active", monitor_id: "home" },
  monitors: [
    { id: "home", name: "Home", status: "down", type: "heartbeat", open_incident: { id: 7, acknowledged: true, severity: "critical" } },
    { id: "web", name: "Website", status: "up", type: "http" },
  ],
  incidents,
  watches: [
    { id: "alive", name: "Home Assistant online", state: "ok" },
    { id: "water", name: "Water leak", state: "failing", severity: "critical", check_names: ["Water leak"] },
    { id: "device_health", name: "Device health", state: "ok", severity: "warning", check_names: ["Devices offline", "Batteries low"] },
  ],
  ...extra,
});
const payload = (e: WfEntry): StatusPayload => ({ entries: [e] });
const items = (e: WfEntry) => collectItems(payload(e), { show: ["monitors", "hosts", "watches"], tags: [], monitorTypes: [], statusFilter: "all" });
const watch = (list: Item[], id: string) => list.find((i): i is WatchItem => i.kind === "watches" && i.id === id)!;

describe("a home watch's incidents", () => {
  it("are found by rule name (its checks, and '<check>: sensors gone')", () => {
    expect([...watchRuleNames(["Water leak", "", null])]).toEqual(["Water leak", "Water leak: sensors gone"]);
    expect(homeIncidents(entry([inc(), inc({ id: 8, monitor_id: "web" })])).map((x) => x.id)).toEqual([7]);
    expect(homeIncidents(entry([inc()], { home: null }))).toEqual([]);
    const w = watch(items(entry([inc({ id: 9, rule_name: "Water leak: sensors gone" })])), "water");
    expect(w.incidentIds).toEqual([9]);
  });

  it("acknowledged: the badge and no Acknowledge, the calm pulse (not red 'nobody's on it')", () => {
    const e = entry([inc()]);
    const list = items(e);
    const w = watch(list, "water");
    expect(itemIncident(w)).toMatchObject({ id: 7, acknowledged: true });
    const b = baseFor(payload(e), { tags: [] }, t, "en", "en")!;
    const own = itemIncidents(b, w)!;
    expect(own).toMatchObject({ count: 1, acked: true, ackTarget: null });
    expect(b.incidents[0]).toMatchObject({ source: { key: w.key }, home: "Home", rule: "Water leak" });
    expect(pulseState(b).state).toBe("acked");
  });

  it("not acknowledged: Acknowledge acts on it, red", () => {
    const e = entry([inc({ acknowledged: false }), inc({ id: 6, acknowledged: true, started_at: "2026-12-18T20:00:00Z" })]);
    const b = baseFor(payload(e), { tags: [] }, t, "en", "en")!;
    const w = watch(b.items, "water");
    // The one nobody acknowledged first, even though older.
    expect(itemIncident(w)).toMatchObject({ id: 7, acknowledged: false });
    expect(itemIncidents(b, w)).toMatchObject({ count: 2, ackedCount: 1, acked: false, ackTarget: 7 });
    expect(pulseState(b)).toEqual({ state: "problem", ping: true });
  });

  it("an OK watch whose incident is still open needs a look (amber), as with its own monitor", () => {
    const w = watch(items(entry([inc({ id: 3, rule_name: "Batteries low", severity: "warning", acknowledged: false })])), "device_health");
    expect(w.severity).toBe("warning");
    expect(itemIncident(w)?.id).toBe(3);
  });

  it("no match: unchanged", () => {
    const e = entry([inc({ rule_name: "Garage door left open" })]);
    const list = items(e);
    const plain = items(entry([]));
    for (const id of ["alive", "water", "device_health"]) {
      const w = watch(list, id);
      expect(itemIncident(w), id).toBeNull();
      expect(w.severity, id).toBe(watch(plain, id).severity);
    }
    const b = baseFor(payload(e), { tags: [] }, t, "en", "en")!;
    // Still an open incident (the home's): counted, named after its check.
    expect(b.incidents[0]).toMatchObject({ source: null, home: "Home", rule: "Garage door left open" });
    expect(pulseState(b).state).toBe("problem");
  });
});

describe("the home's own monitor", () => {
  it("is never a monitor: not a tile, not counted, not searched", () => {
    const e = entry([inc()]);
    const list = items(e);
    expect(list.filter((i) => i.kind === "monitors").map((i) => i.id)).toEqual(["web"]);
    const b = baseFor(payload(e), { tags: [] }, t, "en", "en")!;
    // "1 up": the Monitors tile counts the website only.
    const k = computeKpis(b);
    expect(k.monitors).toMatchObject({ total: 1, up: 1, down: 0 });
    expect(b.docs().some((d) => d.item.kind === "monitors" && d.item.id === "home")).toBe(false);
    expect(b.docs().some((d) => d.name === "Home")).toBe(false);
    // Only shown as a monitor list (no watches): still left out.
    const only = collectItems(payload(e), { show: ["monitors"], tags: [], monitorTypes: [], statusFilter: "all" });
    expect(only.map((i) => i.id)).toEqual(["web"]);
    // Before the home has a monitor nothing is left out.
    const before = collectItems(payload(entry([], { home: null })), { show: ["monitors"], tags: [], monitorTypes: [], statusFilter: "all" });
    expect(before.map((i) => i.id)).toEqual(["home", "web"]);
  });
});

describe("other homes in the organization", () => {
  it("one quiet line: how many have a problem, in every language, and where", async () => {
    // Links go through safeUrl (resolved against the page, like Home Assistant's).
    vi.stubGlobal("window", { location: { origin: "http://homeassistant.local:8123" } });
    const { OTHER_HOMES_LANGS, otherHomesOf, otherHomesText } = await import("../src/other-homes");
    expect(OTHER_HOMES_LANGS).toHaveLength(9);
    expect(otherHomesText("en", 1)).toBe("1 other home in this organization has a problem");
    expect(otherHomesText("en", 2)).toBe("2 other homes in this organization have problems");
    expect(otherHomesText("lt", 1)).toBe("1 kitas šios organizacijos namas turi problemų");
    expect(otherHomesText("lt", 12)).toBe("12 kitų šios organizacijos namų turi problemų");
    expect(otherHomesText("pl", 5)).toBe("5 innych domów w tej organizacji ma problemy");
    expect(otherHomesText("de-CH", 1)).toBe("1 anderes Zuhause in dieser Organisation hat ein Problem");
    expect(otherHomesText("xx", 3)).toBe("3 other homes in this organization have problems");
    for (const lang of OTHER_HOMES_LANGS) for (const n of [1, 2, 5, 22]) expect(otherHomesText(lang, n), lang).toMatch(new RegExp(`^${n} `));
    const url = "https://watchfor.io/dashboard/organization/homes";
    expect(otherHomesOf([{ entry_id: "a", other_homes: { problems: 2, url } }, { entry_id: "b", other_homes: { problems: 1, url } }])).toEqual({ problems: 3, url });
    expect(otherHomesOf([{ entry_id: "a", other_homes: { problems: 0, url } }, { entry_id: "b", other_homes: null }, { entry_id: "c" }])).toBeNull();
    // Only a web link, never anything else the answer might carry.
    expect(otherHomesOf([{ entry_id: "a", other_homes: { problems: 1, url: "javascript:alert(1)" } }])).toEqual({ problems: 1, url: "" });
    vi.unstubAllGlobals();
  });
});

describe("the home went silent", () => {
  it("its incident is Home Assistant online's (WatchFor's liveness rule)", () => {
    const e = entry([inc({ id: 9, rule_name: "Home Assistant unreachable", severity: "critical", acknowledged: false })]);
    e.watches = [{ id: "alive", name: "Home Assistant online", state: "ok", check_names: ["Home Assistant unreachable", "Home Assistant: checks not reporting"] }, ...(e.watches ?? []).slice(1)];
    const b = baseFor(payload(e), { tags: [] }, t, "en", "en")!;
    expect(itemIncident(watch(b.items, "alive"))?.id).toBe(9);
    expect(b.incidents[0]?.source?.name).toBe("Home Assistant online");
  });
});

describe("names shown in Home Assistant's language", () => {
  it("match by WatchFor's names (check_names), never by the name shown", () => {
    const e = entry([inc({ id: 11, rule_name: "Water leak", acknowledged: true })]);
    e.watches = [{ id: "water", name: "Vandens nuotėkis", state: "failing", severity: "critical", check_names: ["Water leak"] }];
    const b = baseFor(payload(e), { tags: [] }, strings("lt"), "lt", "lt")!;
    const w = watch(b.items, "water");
    expect(itemIncident(w)).toMatchObject({ id: 11, acknowledged: true });
    expect(itemIncidents(b, w)).toMatchObject({ acked: true, ackTarget: null });
    // A rule named after the shown name (never sent to WatchFor) matches nothing.
    const other = entry([inc({ id: 12, rule_name: "Vandens nuotėkis" })]);
    other.watches = e.watches;
    expect(itemIncident(watch(items(other), "water"))).toBeNull();
  });
});

describe("matched by the check's key (QA 3)", () => {
  it("in any language: the key wins, the rule's name is only a fallback", () => {
    const e = entry([
      // Named in English when made; this Home Assistant speaks Lithuanian.
      inc({ id: 21, rule_name: "Zigbee coordinator", check_key: "zigbee", acknowledged: true }),
      inc({ id: 22, rule_name: "Water leak", check_key: "other_check", acknowledged: false }),
    ]);
    e.watches = [
      { id: "zigbee", name: "Zigbee koordinatorius", state: "failing", severity: "warning", check_names: ["Zigbee koordinatorius"], check_keys: ["zigbee"] },
      { id: "water", name: "Vandens nuotėkis", state: "ok", check_names: ["Water leak"], check_keys: ["water_leak"] },
    ];
    const list = items(e);
    expect(itemIncident(watch(list, "zigbee"))).toMatchObject({ id: 21, acknowledged: true });
    // A key that isn't its own: never matched by the name.
    expect(itemIncident(watch(list, "water"))).toBeNull();
  });
});

describe("the hero says a certificate once (QA)", () => {
  it("leaves out a certificate monitor another item already names, and never repeats the noun", async () => {
    const { hostOf, withoutRepeatedCertificates, withoutRepeatedNoun, heroWords } = await import("../src/hero-words");
    expect(hostOf("https://shop.maplestreet.studio/checkout")).toBe("shop.maplestreet.studio");
    expect(hostOf("shop.maplestreet.studio:443")).toBe("shop.maplestreet.studio");
    expect(hostOf(null)).toBe("");
    type T = { name: string; dedicated: boolean; host: string; days: number | null };
    const cert = (i: T) => (i.days === null ? null : { key: i.name, dedicated: i.dedicated, host: i.host, days: i.days });
    const shop: T = { name: "Shop", dedicated: false, host: "shop.maplestreet.studio", days: 9 };
    const certMon: T = { name: "shop.maplestreet.studio certificate", dedicated: true, host: "shop.maplestreet.studio", days: 9 };
    const other: T = { name: "api certificate", dedicated: true, host: "api.maplestreet.studio", days: 9 };
    const dh: T = { name: "Device health", dedicated: false, host: "", days: null };
    expect(withoutRepeatedCertificates([dh, shop, certMon, other], cert).map((i) => i.name)).toEqual(["Device health", "Shop", "api certificate"]);
    // Alone (nothing else names it): it stays.
    expect(withoutRepeatedCertificates([certMon], cert).map((i) => i.name)).toEqual(["shop.maplestreet.studio certificate"]);
    const what = heroWords("en").certIn(9);
    expect(withoutRepeatedNoun("shop.maplestreet.studio certificate", what)).toBe("shop.maplestreet.studio");
    expect(withoutRepeatedNoun("Shop", what)).toBe("Shop");
    expect(withoutRepeatedNoun("certificate", what)).toBe("certificate");
    expect(withoutRepeatedNoun("example.lt domain", heroWords("en").domainIn(20))).toBe("example.lt");
    expect(withoutRepeatedNoun("boutique certificat", heroWords("fr").certIn(9))).toBe("boutique");
    expect(withoutRepeatedNoun("Shop certificate", "Down · HTTP 503")).toBe("Shop certificate");
  });

  it("QA batch 8: a name ending in a status word stays whole", async () => {
    const { withoutRepeatedNoun } = await import("../src/hero-words");
    expect(withoutRepeatedNoun("qa071 down", "Down · qa071-nothing.innospike.invalid.example.com")).toBe("qa071 down");
    expect(withoutRepeatedNoun("qa071 up", "Down · watchfor-stage.innospike.com")).toBe("qa071 up");
    for (const [name, what] of [
      ["Router offline", "Offline"],
      ["API up", "Up · 120 ms"],
      ["Shop paused", "Paused"],
      ["Garage unknown", "Unknown"],
      ["Sandėlis neveikia", "Neveikia · HTTP 503"],
    ] as const) {
      expect(withoutRepeatedNoun(name, what)).toBe(name);
    }
  });
});

describe("QA wording", () => {
  it("a warning reads Warning; counts in words; watches not sent", async () => {
    const { watchStateWord } = await import("../src/pending");
    const { goneStrings } = await import("../src/gone-i18n");
    const { cantCheckStrings } = await import("../src/cant-check-i18n");
    const { homeWatchStrings, HOME_WATCH_LANGS } = await import("../src/home-watch");
    const g = goneStrings("en");
    expect(watchStateWord({}, "failing", t, g, "warning")).toBe("Warning");
    expect(watchStateWord({}, "failing", t, g, "problem")).toBe("Failing");
    expect(watchStateWord({}, "failing", t, g)).toBe("Failing");
    expect(watchStateWord({}, "ok", t, g, "ok")).toBe("OK");
    expect(watchStateWord({}, "failing", strings("de"), goneStrings("de"), "warning")).toBe("Warnung");
    expect(cantCheckStrings("en").unavailableCount(3)).toBe("3 sensors unavailable");
    expect(cantCheckStrings("en").unavailableCount(1)).toBe("1 sensor unavailable");
    expect(cantCheckStrings("lt").unavailableCount(3)).toBe("3 jutikliai nepasiekiami");
    expect(cantCheckStrings("pl").unavailableCount(5)).toBe("5 czujników niedostępnych");
    expect(homeWatchStrings("en").notSent(5)).toBe("5 not sent");
    for (const lang of HOME_WATCH_LANGS) expect(homeWatchStrings(lang).notSent(2), lang).toMatch(/(^2 |: 2$)/);
    expect(homeWatchStrings("lt").notSent(5)).toBe("nesiunčiama: 5");
    expect(g.checkingFrom("03:01")).toBe("checks again at 03:01");
  });
});

describe("an alarm that stands while its sensor can't report (0.7, contract v3.2)", () => {
  it("how many, since the earliest; nothing without", async () => {
    const { alarmOffline, cantCheck } = await import("../src/cant-check");
    const w = { id: "water", name: "Water leak", kind: "custom", state: "failing", alarm_offline: [
      { entity_id: "binary_sensor.a", name: "A", since: "2026-12-19T03:05:00Z" },
      { entity_id: "binary_sensor.b", name: "B", since: "2026-12-19T03:01:00Z" },
    ] } as unknown as WfWatch;
    // 0.7.1 QA: all of them offline (none online without a number).
    const all = { count: 2, since: "2026-12-19T03:01:00.000Z" };
    expect(alarmOffline(w)).toEqual({ ...all, last: null, offline: all, noReading: null });
    expect(alarmOffline({ ...w, alarm_offline: null })).toBeNull();
    const one = { count: 1, since: null };
    expect(alarmOffline({ ...w, alarm_offline: [{ entity_id: "binary_sensor.a", name: "A" }] })).toEqual({ ...one, last: null, offline: one, noReading: null });
    // Never "can't check": the alarm stands.
    expect(cantCheck(w, Date.parse("2026-12-19T04:00:00Z"))).toBe(false);
  });
});

describe("one certificate counts once everywhere (QA: hero = badge = tiles)", () => {
  const certEntry = (certIncident = false, certDown = false): WfEntry => ({
    entry_id: "e",
    monitors: [
      { id: "shop", name: "Shop", status: "up", type: "http", target: "https://shop.maplestreet.studio", ssl_days_left: 9 },
      {
        id: "cert",
        name: "shop.maplestreet.studio certificate",
        status: certDown ? "down" : "up",
        type: "ssl",
        target: "shop.maplestreet.studio:443",
        ssl_days_left: 9,
        ...(certIncident ? { open_incident: { id: 41, acknowledged: false, severity: "warning" } } : {}),
      },
      { id: "api", name: "api certificate", status: "up", type: "ssl", target: "api.maplestreet.studio", ssl_days_left: 9 },
      { id: "web", name: "Website", status: "up", type: "http" },
    ],
    incidents: [],
    watches: [],
  });

  it("folds the certificate monitor into the site that names it; the Monitors tile counts it once", async () => {
    const { repeatedKeys } = await import("../src/overview");
    const b = baseFor(payload(certEntry()), { tags: [] }, t, "en", "en")!;
    const repeated = repeatedKeys(b);
    expect([...repeated].map((k) => k.split(":").pop())).toEqual(["cert"]);
    // Shop, and the api certificate nobody else names: two things, as the hero and Needs attention say.
    expect(computeKpis(b).monitors.warn).toBe(2);
  });

  it("the site's row names the certificate monitor folded into it (0.7.1); nothing else does", async () => {
    const { foldedInto } = await import("../src/overview");
    const b = baseFor(payload(certEntry()), { tags: [] }, t, "en", "en")!;
    const by = (id: string) => b.items.find((i) => i.kind === "monitors" && i.id === id)!;
    expect(foldedInto(b, by("shop")).map((i) => i.name)).toEqual(["shop.maplestreet.studio certificate"]);
    expect(foldedInto(b, by("cert"))).toEqual([]);
    expect(foldedInto(b, by("api"))).toEqual([]);
    expect(foldedInto(b, by("web"))).toEqual([]);
    // With its own incident it is its own row: nothing folded.
    const own = baseFor(payload(certEntry(true)), { tags: [] }, t, "en", "en")!;
    expect(foldedInto(own, own.items.find((i) => i.kind === "monitors" && i.id === "shop")!)).toEqual([]);
  });

  it("never folds one with its own incident, or one that is down: it keeps its row and its count", async () => {
    const { repeatedKeys } = await import("../src/overview");
    for (const b of [baseFor(payload(certEntry(true)), { tags: [] }, t, "en", "en")!, baseFor(payload(certEntry(false, true)), { tags: [] }, t, "en", "en")!]) {
      expect(repeatedKeys(b).size).toBe(0);
    }
    expect(computeKpis(baseFor(payload(certEntry(true)), { tags: [] }, t, "en", "en")!).monitors.warn).toBe(3);
  });
});

describe("a held alarm in its own words (QA safety)", () => {
  it("'Wet when last seen · offline since 07:07', in 9 languages; never for a watch that isn't failing", async () => {
    const { heldLine } = await import("../src/cant-check");
    const { cantCheckStrings } = await import("../src/cant-check-i18n");
    const w = { id: "water", name: "Water leak", kind: "custom", state: "failing", alarm_offline: [
      { entity_id: "binary_sensor.a", name: "A", since: "2026-12-19T07:07:00Z", last: "wet" },
    ] } as unknown as WfWatch;
    const time = () => "07:07";
    expect(heldLine(w, cantCheckStrings("en"), time)?.replace(/\u00a0/g, " ")).toBe("Wet when last seen · offline since 07:07");
    expect(heldLine({ ...w, alarm_offline: [{ entity_id: "binary_sensor.a", name: "A", since: "2026-12-19T07:07:00Z", last: null }] }, cantCheckStrings("en"), time)?.replace(/\u00a0/g, " ")).toBe("Alarm when last seen · offline since 07:07");
    const two = { ...w, alarm_offline: [...(w.alarm_offline ?? []), { entity_id: "binary_sensor.b", name: "B", since: "2026-12-19T07:09:00Z", last: "wet" }] };
    expect(heldLine(two, cantCheckStrings("en"), time)?.replace(/\u00a0/g, " ")).toBe("Wet when last seen · 2 offline since 07:07");
    expect(heldLine({ ...w, alarm_offline: [{ entity_id: "binary_sensor.a", name: "A" }] }, cantCheckStrings("en"), time)).toBe("Alarm when last seen · offline");
    expect(heldLine({ ...w, state: "ok" }, cantCheckStrings("en"), time)).toBeNull();
    for (const lang of ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"]) {
      const line = heldLine(w, cantCheckStrings(lang), time) ?? "";
      expect(line, lang).toMatch(/07:07$/);
      expect(line.toLowerCase(), lang).toContain("wet");
    }
    expect(heldLine(w, cantCheckStrings("de"), time)?.replace(/\u00a0/g, " ")).toBe("Zuletzt: wet · offline seit 07:07");
  });
});
