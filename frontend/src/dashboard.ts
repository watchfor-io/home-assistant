/*
 * Dashboard strategy `custom:watchfor` — "Settings › Dashboards › Add dashboard › WatchFor" builds a full
 * dashboard in one click. HA calls the static `generate` when the dashboard opens and again when the entity
 * registry changes (new monitors → new entities), and every generated card updates live by itself.
 */

import { ALL_KINDS, normalizeStrategyConfig, WEB_TYPES } from "./config";
import { strings } from "./i18n";
import type { StatusPayload, StrategyConfig, WfMonitor } from "./types";

type CardConfig = Record<string, unknown>;
interface SectionConfig {
  type: "grid";
  column_span?: number;
  cards: CardConfig[];
}

/** Above this many tiles a section switches to the compact status-card grid (keeps big orgs light). */
export const MAX_TILES = 12;

export function buildDashboard(config: StrategyConfig | undefined, payload: StatusPayload | undefined, language: string) {
  const c = normalizeStrategyConfig(config);
  const t = strings(language);
  const scope: CardConfig = {};
  if (c.tags.length) scope.tags = c.tags;
  if (c.entryId) scope.entry_id = c.entryId;
  const heading = (text: string, icon: string): CardConfig => ({ type: "heading", heading: text, icon, heading_style: "title" });
  const status = (extra: CardConfig): CardConfig => ({ type: "custom:watchfor-status-card", ...scope, ...extra });

  const entries = (payload?.entries ?? []).filter((e) => !c.entryId || e.entry_id === c.entryId);
  const tagSet = c.tags.map((x) => x.toLowerCase());
  const watchMonitorIds = new Set<string>();
  for (const e of entries) for (const w of e.watches ?? []) if (w?.monitor_id) watchMonitorIds.add(w.monitor_id);
  const monitors: WfMonitor[] = [];
  for (const e of entries)
    for (const m of e.monitors ?? []) {
      if (!m?.id) continue;
      if (tagSet.length && !(m.tags ?? []).some((x) => tagSet.includes(String(x).toLowerCase()))) continue;
      monitors.push(m);
    }
  const isWeb = (m: WfMonitor) => WEB_TYPES.includes(String(m.type ?? "").toLowerCase());
  const web = monitors.filter(isWeb);
  const other = monitors.filter((m) => !isWeb(m) && !watchMonitorIds.has(m.id));
  const otherTypes = [...new Set(other.map((m) => String(m.type ?? "")).filter(Boolean))];
  const hasHosts = entries.some((e) => (e.hosts?.length ?? 0) > 0);
  const hasWatches = entries.some((e) => (e.watches?.length ?? 0) > 0);

  const sections: SectionConfig[] = [];
  if (!entries.length) {
    // Not connected yet: the status card explains how to add the integration.
    sections.push({ type: "grid", cards: [status({ title: "WatchFor" })] });
  }
  if (entries.length && c.sections.includes("problems")) {
    sections.push({
      type: "grid",
      cards: [
        heading(t.editor["sections.problems"] ?? "Problems now", "mdi:alert-circle-outline"),
        status({ title: "", status_filter: "problems", show: [...ALL_KINDS] }),
      ],
    });
  }
  if (entries.length && c.sections.includes("incidents")) {
    sections.push({
      type: "grid",
      cards: [
        heading(t.editor["sections.incidents"] ?? "Open incidents", "mdi:bell-alert-outline"),
        // All kinds, so a watch's incident shows on the watch row (not as a raw heartbeat monitor).
        status({ title: "", show: [...ALL_KINDS], status_filter: "incidents", show_header: false }),
      ],
    });
  }
  const tilesOrGrid = (list: WfMonitor[], types: string[]): CardConfig[] =>
    list.length <= MAX_TILES
      ? list
          .slice()
          .sort((a, b) => a.name.localeCompare(b.name))
          .map((m) => ({ type: "custom:watchfor-monitor-card", monitor_id: m.id, grid_options: { columns: 12 } }))
      : [status({ title: "", show: ["monitors"], monitor_types: types, layout: "grid", show_header: false, max_rows: 0 })];
  if (entries.length && c.sections.includes("websites") && web.length) {
    sections.push({
      type: "grid",
      column_span: web.length > 4 ? 2 : 1,
      cards: [heading(t.editor["sections.websites"] ?? "Websites & APIs", "mdi:web"), ...tilesOrGrid(web, WEB_TYPES)],
    });
  }
  if (entries.length && c.sections.includes("websites") && other.length) {
    sections.push({
      type: "grid",
      column_span: other.length > 4 ? 2 : 1,
      cards: [heading(t.lang === "lt" ? "Kiti monitoriai" : "Other monitors", "mdi:pulse"), ...tilesOrGrid(other, otherTypes)],
    });
  }
  if (entries.length && c.sections.includes("servers") && hasHosts) {
    sections.push({
      type: "grid",
      cards: [heading(t.editor["sections.servers"] ?? "Servers", "mdi:server"), status({ title: "", show: ["hosts"], show_header: false })],
    });
  }
  if (entries.length && c.sections.includes("home") && hasWatches) {
    sections.push({
      type: "grid",
      cards: [
        heading(t.editor["sections.home"] ?? "Home health", "mdi:home-heart"),
        status({ title: "", show: ["watches"], show_header: false }),
      ],
    });
  }
  return {
    title: "WatchFor",
    views: [
      {
        title: "WatchFor",
        path: "watchfor",
        icon: "mdi:pulse",
        type: "sections",
        max_columns: 3,
        sections,
      },
    ],
  };
}
