/*
 * Dashboard strategy `custom:watchfor` (v2) — "Settings › Dashboards › Add dashboard › WatchFor".
 * One clear hierarchy on a 4-column sections view (full width on desktop, one column on a phone):
 *   1. status hero: headline, smart search, KPI tiles (click = filter everything below)
 *   2. needs attention (each problem once) · home health (the Home Assistant watches)
 *   3. every monitor in a dense grid grouped by type (pinned favourites as large tiles)
 *   4. servers · certificates & domains (+ a full "Certificates & domains" view)
 * HA regenerates it when the entity registry changes and the layout would too (generatedLayout); every panel
 * updates live by itself.
 */

import { normalizeStrategyConfig } from "./config";
import { languageOf } from "./ha";
import { collectExpiries } from "./groups";
import { strings } from "./i18n";
import type { HomeAssistant, StatusPayload, StrategyConfig, StrategySection } from "./types";

type CardConfig = Record<string, unknown>;
interface SectionConfig {
  type: "grid";
  column_span?: number;
  cards: CardConfig[];
}

export const PANEL_TYPE = "custom:watchfor-panel-card";

export function buildDashboard(config: StrategyConfig | undefined, payload: StatusPayload | undefined, language: string) {
  const c = normalizeStrategyConfig(config);
  const t = strings(language);
  const scope: CardConfig = {};
  if (c.tags.length) scope.tags = c.tags;
  if (c.entryId) scope.entry_id = c.entryId;
  const panel = (part: StrategySection, extra: CardConfig = {}): CardConfig => ({ type: PANEL_TYPE, part, ...scope, ...extra });
  const section = (span: number, card: CardConfig): SectionConfig => ({ type: "grid", column_span: span, cards: [card] });
  const on = (s: StrategySection) => c.sections.includes(s);

  const entries = (payload?.entries ?? []).filter((e) => !c.entryId || e.entry_id === c.entryId);
  const hasWatches = entries.some((e) => (e.watches?.length ?? 0) > 0);
  const hasHosts = entries.some((e) => (e.hosts?.length ?? 0) > 0);
  const expiries = collectExpiries(payload, { entryId: c.entryId, tags: c.tags });
  const tagSet = c.tags.map((x) => x.toLowerCase());
  const inScope = (tags: string[] | null | undefined) => !tagSet.length || (tags ?? []).some((x) => tagSet.includes(String(x).toLowerCase()));
  const hasCerts =
    expiries.length > 0 ||
    entries.some((e) => (e.monitors ?? []).some((m) => ["ssl", "rdap"].includes(String(m?.type ?? "").toLowerCase()) && inScope(m?.tags)));

  const sections: SectionConfig[] = [];
  if (!entries.length) {
    // Not connected yet: the hero explains how to add the integration.
    sections.push(section(4, panel("hero")));
  } else {
    if (on("hero")) sections.push(section(4, panel("hero")));
    // 0.7.5 (owner): one Needs attention block, its open incidents in it, full width; Home health full width under it.
    // "Open incidents" off: the block without them; only "Open incidents": a block of them alone (shown only while
    // there are any).
    if (on("attention")) sections.push(section(4, panel("attention", on("incidents") ? {} : { show_incidents: false })));
    else if (on("incidents")) sections.push(section(4, panel("incidents")));
    if (on("watches") && hasWatches) sections.push(section(4, panel("watches")));
    // Every section spans the full width (HA clamps 4 to the columns that fit) and pairs sit side by side
    // *inside* one card, so a 3-column screen never gets a hole next to a 2-column section.
    const row = (a: StrategySection | null, b: StrategySection | null, extraB: CardConfig = {}) => {
      if (a && b) sections.push(section(4, panel("row" as StrategySection, { parts: [a, b], ...extraB })));
      else if (a || b) sections.push(section(4, panel((a ?? b)!, a ? {} : extraB)));
    };
    // Ignored & paused: a line in Home health's footer and its Review dialog (0.6.4), no card of its own.
    if (on("monitors")) sections.push(section(4, panel("monitors")));
    row(on("hosts") && hasHosts ? "hosts" : null, on("certificates") && hasCerts ? "certificates" : null, { limit: 6, view_all_path: "certificates" });
  }

  const views: Record<string, unknown>[] = [
    { title: "WatchFor", path: "watchfor", type: "sections", max_columns: 4, sections },
  ];
  if (entries.length && hasCerts && on("certificates")) {
    views.push({
      title: t.certsTitle,
      path: "certificates",
      type: "sections",
      max_columns: 4,
      sections: [section(4, panel("certificates"))],
    });
  }
  return { title: "WatchFor", views };
}

/** The layout each dashboard was last generated with (its config as the key), once WatchFor had reported entries. */
const generated = new Map<string, string>();
/** The layout each dashboard was last generated with, whatever the status (none yet, no entries). */
const shown = new Map<string, string>();
/** The status each dashboard's layout was last compared with (a report since then is asked about once). */
const compared = new Map<string, StatusPayload | undefined>();
/** As Home Assistant hands it to generate() (shouldRegenerate gets it raw): a legacy `{ type, options }` flattened. */
const asGenerated = (config: StrategyConfig | undefined): StrategyConfig | undefined => {
  const c = config as (StrategyConfig & { options?: unknown }) | undefined;
  return c && Object.keys(c).length === 2 && c.options && typeof c.options === "object" ? ({ ...c, ...c.options, options: undefined } as StrategyConfig) : c;
};
const layoutKey = (config: StrategyConfig | undefined) => JSON.stringify(normalizeStrategyConfig(asGenerated(config)));

/** The dashboard as generated now, remembered to tell later whether a registry change needs a new one. */
export function generatedLayout(config: StrategyConfig | undefined, payload: StatusPayload | undefined, language: string) {
  const layout = buildDashboard(config, payload, language);
  const key = layoutKey(config);
  if (payload?.entries?.length) generated.set(key, JSON.stringify(layout));
  else generated.delete(key);
  shown.set(key, JSON.stringify(layout));
  compared.set(key, payload);
  return layout;
}

/** The layout a status gives (the last one remembered: asked again on every change while a dialog waits). */
let built: { key: string; payload: StatusPayload | undefined; language: string; json: string } | null = null;
function layoutJson(config: StrategyConfig | undefined, key: string, payload: StatusPayload | undefined, language: string): string {
  if (built?.key === key && built.payload === payload && built.language === language) return built.json;
  built = { key, payload, language, json: JSON.stringify(buildDashboard(asGenerated(config), payload, language)) };
  return built.json;
}

/**
 * The strategy's shouldRegenerate (Home Assistant 2026.7+ asks it on every hass change; without it, the entity
 * registry alone decides): a new language, or the layout would differ after a registry change or a report.
 *
 * QA 0.7.1: Home Assistant regenerates a strategy dashboard (every card new, an open dialog gone) whenever the entity
 * registry changes. A watch renamed in the editor renames its entity a second after Save, so the editor vanished with
 * its Undo. The layout comes from WatchFor's status alone: once WatchFor is set up, only a different layout (a section
 * appears or goes) needs a new dashboard; before that, every registry change does (WatchFor's entities are being added).
 *
 * 0.7.1 review: the report that adds a section (a first server) can land after the registry change that came with it;
 * that change found the layout unchanged, and nothing asked again, so the section stayed missing. A report not yet
 * compared is asked about at the next change of any kind (Home Assistant hands its panel a new hass on every state
 * change). While a WatchFor dialog is open (`dialogOpen`) a new layout waits, asked again at each change until it is
 * closed, so an editor or a dialog is never closed under the user.
 */
export function dashboardStale(
  config: StrategyConfig | undefined,
  oldHass: HomeAssistant,
  newHass: HomeAssistant,
  payload: StatusPayload | undefined,
  dialogOpen = false,
): boolean {
  const language = languageOf(newHass);
  if (languageOf(oldHass) !== language) return true;
  const key = layoutKey(config);
  const registry = oldHass.entities !== newHass.entities;
  if (!registry && compared.has(key) && compared.get(key) === payload) return false;
  // Before WatchFor is set up, or a dashboard never generated here (as Home Assistant without the hook): the registry.
  if (registry && (!generated.has(key) || !payload?.entries?.length)) return true;
  const was = shown.get(key);
  const changed = was !== undefined && was !== layoutJson(config, key, payload, language);
  if (changed && dialogOpen) {
    compared.delete(key);
    return false;
  }
  compared.set(key, payload);
  return changed;
}
