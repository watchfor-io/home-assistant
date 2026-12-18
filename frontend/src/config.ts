import { DEFAULT_MAX_ROWS } from "./model";
import type {
  Layout,
  MonitorCardConfig,
  ShowKind,
  SortMode,
  StatusCardConfig,
  StatusFilter,
  StrategyConfig,
  StrategySection,
  TapAction,
} from "./types";

export const STATUS_CARD_TYPE = "watchfor-status-card";
export const MONITOR_CARD_TYPE = "watchfor-monitor-card";
export const ALL_KINDS: ShowKind[] = ["monitors", "hosts", "watches"];
export const ALL_SECTIONS: StrategySection[] = ["hero", "incidents", "attention", "watches", "monitors", "hosts", "certificates"];
const LEGACY_SECTIONS: Record<string, StrategySection> = {
  problems: "attention",
  websites: "monitors",
  servers: "hosts",
  home: "watches",
};
/** Monitor types that belong under "Websites & APIs". */
export const WEB_TYPES = [
  "http", "ssl", "dns", "browser", "api", "mcp", "grpc", "websocket", "cdn", "sitemap", "favicon",
  "brotli", "cms", "integrity", "playwright", "seo", "safe_browsing", "breach", "rdap",
];

export interface NormalizedStatusConfig {
  title: string | null;
  entryId: string | undefined;
  show: ShowKind[];
  tags: string[];
  monitorTypes: string[];
  statusFilter: StatusFilter;
  layout: Layout;
  sort: SortMode;
  showResponseTime: boolean;
  showUptime: boolean;
  showSparklines: boolean;
  showHeader: boolean;
  showSearch: boolean;
  tap: TapAction;
  maxRows: number;
}

function oneOf<T extends string>(v: unknown, allowed: readonly T[], fallback: T): T {
  return typeof v === "string" && (allowed as readonly string[]).includes(v) ? (v as T) : fallback;
}

function strList(v: unknown): string[] {
  if (Array.isArray(v)) return v.map((x) => String(x).trim()).filter(Boolean);
  if (typeof v === "string") return v.trim() ? [v.trim()] : [];
  return [];
}

export function normalizeTap(v: unknown, fallback: TapAction = "more-info"): TapAction {
  const raw = v && typeof v === "object" && "action" in v ? (v as { action?: unknown }).action : v;
  if (raw === "url" || raw === "open" || raw === "open-watchfor") return "open-watchfor";
  if (raw === "none") return "none";
  if (raw === "more-info") return "more-info";
  if (raw === "details") return "details";
  return fallback;
}

export function normalizeStatusConfig(c: StatusCardConfig): NormalizedStatusConfig {
  if (!c || typeof c !== "object") throw new Error("Invalid configuration");
  const show = strList(c.show).filter((k): k is ShowKind => (ALL_KINDS as string[]).includes(k));
  const maxRows = typeof c.max_rows === "number" && Number.isFinite(c.max_rows) ? Math.max(0, Math.floor(c.max_rows)) : DEFAULT_MAX_ROWS;
  return {
    title: typeof c.title === "string" ? c.title : null,
    entryId: typeof c.entry_id === "string" && c.entry_id ? c.entry_id : undefined,
    show: show.length ? ALL_KINDS.filter((k) => show.includes(k)) : [...ALL_KINDS],
    tags: strList(c.tags),
    monitorTypes: strList(c.monitor_types),
    statusFilter: oneOf(c.status_filter, ["all", "problems", "incidents"] as const, "all"),
    layout: oneOf(c.layout, ["list", "grid", "compact"] as const, "list"),
    sort: oneOf(c.sort, ["problems_first", "name"] as const, "problems_first"),
    showResponseTime: c.show_response_time !== false,
    showUptime: c.show_uptime !== false,
    showSparklines: c.show_sparklines === true,
    showHeader: c.show_header !== false,
    showSearch: c.show_search === true,
    tap: normalizeTap(c.tap_action),
    maxRows,
  };
}

export interface NormalizedMonitorConfig {
  monitorId: string | undefined;
  entity: string | undefined;
  entryId: string | undefined;
  name: string | undefined;
  icon: string | undefined;
  image: string | undefined;
  imageEntity: string | undefined;
  showSparkline: boolean;
  showUptimeBar: boolean;
  tap: TapAction;
}

export function normalizeMonitorConfig(c: MonitorCardConfig): NormalizedMonitorConfig {
  if (!c || typeof c !== "object") throw new Error("Invalid configuration");
  const s = (v: unknown) => (typeof v === "string" && v.trim() ? v.trim() : undefined);
  return {
    monitorId: s(c.monitor_id),
    entity: s(c.entity),
    entryId: s(c.entry_id),
    name: s(c.name),
    icon: s(c.icon),
    image: s(c.image),
    imageEntity: s(c.image_entity),
    showSparkline: c.show_sparkline !== false,
    showUptimeBar: c.show_uptime_bar !== false,
    tap: normalizeTap(c.tap_action),
  };
}

export function normalizeStrategyConfig(c: StrategyConfig | undefined): {
  tags: string[];
  entryId: string | undefined;
  sections: StrategySection[];
} {
  const sections = strList(c?.sections)
    .map((s) => LEGACY_SECTIONS[s] ?? s)
    .filter((s): s is StrategySection => (ALL_SECTIONS as string[]).includes(s));
  // A v0.1 config listed sections explicitly; the hero (search + KPIs) is new and always welcome.
  // "incidents" alone is a v0.1 config too: v0.2+ always wrote at least one of its own names.
  const raw = strList(c?.sections);
  const v02 = ["hero", "attention", "watches", "monitors", "hosts", "certificates"];
  const legacy = raw.some((s) => s in LEGACY_SECTIONS) || (raw.includes("incidents") && !raw.some((s) => v02.includes(s)));
  if (sections.length && !sections.includes("hero") && legacy) sections.push("hero");
  // v0.1 listed "incidents" next to its problem list; the open-incidents panel is its own section now.
  return {
    tags: strList(c?.tags),
    entryId: typeof c?.entry_id === "string" && c.entry_id ? c.entry_id : undefined,
    sections: sections.length ? ALL_SECTIONS.filter((s) => sections.includes(s)) : [...ALL_SECTIONS],
  };
}
