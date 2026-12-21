/* Entry point: defines the WatchFor cards, editors and dashboard strategy, and registers them with HA. */

import { MONITOR_CARD_TYPE, STATUS_CARD_TYPE } from "./config";
import { statusSource } from "./data";
import { WatchforConfirm } from "./confirm";
import { WatchforDetail } from "./detail";
import { WatchforEntryRow } from "./entry-row";
import { WatchforGone } from "./gone";
import { WatchforHostDialog } from "./host-dialog";
import { WatchforIgnore } from "./ignore";
import { WatchforServerCharts } from "./server-charts";
import { WatchforSettings } from "./settings";
import { WatchforWatchEditor } from "./watch-editor";
import { WatchforMonitorCardEditor, WatchforPanelCardEditor, WatchforStatusCardEditor, WatchforStrategyEditor } from "./editors";
import { WatchforPanelCard } from "./panel-card";
import { resolveMonitor, WatchforMonitorCard } from "./monitor-card";
import { WatchforSpark } from "./spark";
import { WatchforStatusCard } from "./status-card";
import { WatchforDashboardStrategy } from "./strategy";
import { watchFromPage } from "./dashboard-note";
import { pageLanguage, strategyDescription } from "./strategy-i18n";
import { watchforDeviceKind } from "./ha";
import type { HomeAssistant } from "./types";

declare const __VERSION__: string;
const VERSION = typeof __VERSION__ === "string" ? __VERSION__ : "dev";
const DOCS = "https://watchfor.io/docs/integrations/home-assistant";

function define(name: string, ctor: CustomElementConstructor): void {
  if (!customElements.get(name)) customElements.define(name, ctor);
}

define(STATUS_CARD_TYPE, WatchforStatusCard);
define(`${STATUS_CARD_TYPE}-editor`, WatchforStatusCardEditor);
define(MONITOR_CARD_TYPE, WatchforMonitorCard);
define(`${MONITOR_CARD_TYPE}-editor`, WatchforMonitorCardEditor);
define("watchfor-strategy-editor", WatchforStrategyEditor);
define("watchfor-spark", WatchforSpark);
define("watchfor-panel-card", WatchforPanelCard);
define("watchfor-panel-card-editor", WatchforPanelCardEditor);
define("watchfor-detail", WatchforDetail);
define("watchfor-settings", WatchforSettings);
define("watchfor-confirm", WatchforConfirm);
define("watchfor-ignore", WatchforIgnore);
define("watchfor-entry-row", WatchforEntryRow);
define("watchfor-gone", WatchforGone);
define("watchfor-host-dialog", WatchforHostDialog);
define("watchfor-server-charts", WatchforServerCharts);
define("watchfor-watch-editor", WatchforWatchEditor);
define("ll-strategy-dashboard-watchfor", WatchforDashboardStrategy as unknown as CustomElementConstructor);

interface CustomCardEntry {
  type: string;
  name: string;
  description: string;
  preview?: boolean;
  documentationURL?: string;
  getEntitySuggestion?: (hass: HomeAssistant, entityId: string) => { label?: string; config: Record<string, unknown> } | null;
}
interface CustomStrategyEntry {
  type: string;
  strategyType: "dashboard" | "view" | "section";
  name?: string;
  description?: string;
  documentationURL?: string;
}

const w = window as unknown as { customCards?: CustomCardEntry[]; customStrategies?: CustomStrategyEntry[] };
w.customCards = w.customCards || [];
w.customStrategies = w.customStrategies || [];

function addCard(entry: CustomCardEntry): void {
  if (!w.customCards!.some((c) => c.type === entry.type)) w.customCards!.push(entry);
}

addCard({
  type: STATUS_CARD_TYPE,
  name: "WatchFor status",
  description: "Your WatchFor monitors, servers and Home Assistant watches at a glance — problems first, with incident acknowledge.",
  preview: true,
  documentationURL: DOCS,
  getEntitySuggestion: (hass, entityId) => {
    const h = hass as unknown as {
      entities?: Record<string, { platform?: string; device_id?: string | null }>;
      devices?: Record<string, { identifiers?: [string, string][] | null }>;
    };
    const ent = h.entities?.[entityId];
    if (ent?.platform !== "watchfor" || !ent.device_id) return null;
    // The organization's entities (open incidents, health score, …) suggest the overview card.
    return watchforDeviceKind(h.devices?.[ent.device_id]) === "org" ? { config: { type: `custom:${STATUS_CARD_TYPE}` } } : null;
  },
});

addCard({
  type: MONITOR_CARD_TYPE,
  name: "WatchFor monitor",
  description: "One monitor as a tile: status, 24-hour response-time sparkline and a 30-day uptime bar. Optional background photo.",
  preview: true,
  documentationURL: DOCS,
  getEntitySuggestion: (hass, entityId) => {
    const h = hass as unknown as {
      entities?: Record<string, { platform?: string; device_id?: string | null }>;
      devices?: Record<string, { identifiers?: [string, string][] | null }>;
    };
    const ent = h.entities?.[entityId];
    if (ent?.platform !== "watchfor") return null;
    const hit = resolveMonitor(statusSource(hass).snapshot.data, { entity: entityId }, h.entities);
    if (hit) return { config: { type: `custom:${MONITOR_CARD_TYPE}`, monitor_id: hit.monitor.id } };
    // No status loaded yet (no WatchFor card on screen): the tile resolves the monitor from the entity's device.
    if (!ent.device_id || watchforDeviceKind(h.devices?.[ent.device_id]) !== "monitor") return null;
    return { config: { type: `custom:${MONITOR_CARD_TYPE}`, entity: entityId } };
  },
});

addCard({
  type: "watchfor-panel-card",
  name: "WatchFor panels",
  description:
    "The building blocks of the WatchFor dashboard: status with smart search and key numbers, needs attention, home health, all monitors by type, servers, certificates & domains.",
  preview: true,
  documentationURL: DOCS,
});

if (!w.customStrategies.some((s) => s.type === "watchfor" && s.strategyType === "dashboard")) {
  w.customStrategies.push({
    type: "watchfor",
    strategyType: "dashboard",
    name: "WatchFor",
    // Read when Home Assistant shows the list, so it is in the person's language (0.7.3).
    get description(): string {
      return strategyDescription(pageLanguage());
    },
    documentationURL: DOCS,
  });
}

// 0.7.4: the note on adding the WatchFor dashboard goes on any page once one is there (dashboard-note.ts).
watchFromPage();

console.info(`%c WATCHFOR-CARD %c ${VERSION} `, "color:#fff;background:#0758fc;font-weight:600", "color:#0758fc;background:transparent");
