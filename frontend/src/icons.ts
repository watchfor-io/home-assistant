import {
  mdiAlert,
  mdiAlertCircle,
  mdiBellAlert,
  mdiCheck,
  mdiCheckCircle,
  mdiChevronDown,
  mdiChevronRight,
  mdiChevronUp,
  mdiClockOutline,
  mdiClose,
  mdiDotsHorizontal,
  mdiHelpCircle,
  mdiHelpCircleOutline,
  mdiMagnify,
  mdiMenuDown,
  mdiOpenInNew,
  mdiPauseCircle,
  mdiPulse,
} from "@mdi/js";
import { html, svg, type SVGTemplateResult, type TemplateResult } from "lit";
import type { GroupId, WatchIconKey } from "./groups";
import type { Severity } from "./model";

/*
 * Status/UI glyphs are bundled as SVG paths (tiny, needed everywhere). Domain icons (monitor types, watches,
 * groups) are mdi *names* rendered with Home Assistant's own <ha-icon>, so they cost nothing in the bundle.
 */
export const ICONS = {
  ok: mdiCheckCircle,
  problem: mdiAlertCircle,
  warning: mdiAlert,
  paused: mdiPauseCircle,
  pending: mdiClockOutline,
  unknown: mdiHelpCircle,
  pulse: mdiPulse,
  chevronDown: mdiChevronDown,
  chevronUp: mdiChevronUp,
  chevronRight: mdiChevronRight,
  open: mdiOpenInNew,
  incident: mdiBellAlert,
  check: mdiCheck,
  search: mdiMagnify,
  close: mdiClose,
  /** 0.7.4: a row's own menu ("⋯": Don't watch). */
  more: mdiDotsHorizontal,
  /** 0.7.4: How it works. */
  help: mdiHelpCircleOutline,
  /** 0.7.5: "Ignore ▾" on Needs attention's rows. */
  menuDown: mdiMenuDown,
  web: "mdi:web",
  server: "mdi:server",
  home: "mdi:home-heart",
  dns: "mdi:dns",
  ssl: "mdi:certificate",
  mail: "mdi:email-outline",
  tcp: "mdi:lan-connect",
  heartbeat: "mdi:heart-pulse",
  cron: "mdi:timer-outline",
  ping: "mdi:radar",
  game: "mdi:gamepad-variant",
  puzzle: "mdi:puzzle-outline",
  refresh: "mdi:refresh",
  chevronLeft: "mdi:chevron-left",
  add: "mdi:plus",
  hide: "mdi:eye-off-outline",
  settings: "mdi:cog-outline",
  automation: "mdi:robot-outline",
  pin: "mdi:pin",
  unpin: "mdi:pin-off",
  pause: "mdi:pause",
  play: "mdi:play",
  domain: "mdi:domain",
  cert: "mdi:certificate-outline",
  ha: "mdi:home-assistant",
  devices: "mdi:devices",
  battery: "mdi:battery-alert-variant-outline",
  maintenance: "mdi:wrench-clock",
  speaker: "mdi:speaker",
  light: "mdi:lightbulb-on-outline",
  tip: "mdi:lightbulb-outline",
  backup: "mdi:backup-restore",
  lock: "mdi:lock-outline",
  cloudOff: "mdi:cloud-off-outline",
  bellOff: "mdi:bell-off-outline",
} as const;

export const WATCH_ICONS: Record<WatchIconKey, string> = {
  ha: "mdi:home-assistant",
  backup: "mdi:backup-restore",
  devices: "mdi:devices",
  system: "mdi:heart-pulse",
  water: "mdi:water",
  smoke: "mdi:smoke-detector",
  door: "mdi:door-open",
  window: "mdi:window-open-variant",
  fridge: "mdi:fridge",
  garage: "mdi:garage",
  battery: "mdi:battery-alert-variant-outline",
  temperature: "mdi:thermometer",
  appliance: "mdi:washing-machine",
  motion: "mdi:motion-sensor",
  zigbee: "mdi:zigbee",
  light: "mdi:lightbulb",
  lock: "mdi:lock",
  generic: "mdi:home-heart",
};

export const GROUP_ICONS: Record<GroupId, string> = {
  web: "mdi:web",
  certs: "mdi:certificate",
  dnsmail: "mdi:email-outline",
  heartbeats: "mdi:heart-pulse",
  network: "mdi:lan-connect",
  other: "mdi:gamepad-variant",
};

/** An SVG path ("M…") or an mdi name ("mdi:water", drawn by HA's <ha-icon>; a neutral glyph without HA). */
export function icon(ref: string, cls = "icon"): TemplateResult {
  if (ref.startsWith("mdi:")) {
    if (customElements.get("ha-icon")) return html`<ha-icon class=${cls} .icon=${ref} aria-hidden="true"></ha-icon>`;
    ref = mdiPulse;
  }
  return html`<svg class=${cls} viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d=${ref}></path></svg>`;
}

export function severityIcon(s: Severity, status?: string): string {
  if (s === "problem") return ICONS.problem;
  if (s === "warning") return ICONS.warning;
  if (s === "paused") return ICONS.paused;
  if (s === "ok") return ICONS.ok;
  return status === "pending" ? ICONS.pending : ICONS.unknown;
}

export function monitorTypeIcon(type: string | null | undefined): string {
  const t = (type || "").toLowerCase();
  if (t.startsWith("http") || t === "keyword" || t === "api" || t === "browser" || t === "website") return ICONS.web;
  if (t === "dns") return ICONS.dns;
  if (t === "ssl" || t === "tls" || t === "certificate") return ICONS.ssl;
  if (["smtp", "imap", "pop3", "email_policy", "email_roundtrip", "blacklist", "mail"].includes(t)) return ICONS.mail;
  if (["tcp", "udp", "port", "ports", "grpc", "ftp", "sftp", "ntp"].includes(t)) return ICONS.tcp;
  if (["playwright", "mcp", "websocket", "cdn", "sitemap", "favicon", "brotli", "cms", "integrity", "seo", "safe_browsing"].includes(t)) return ICONS.web;
  if (t === "heartbeat") return ICONS.heartbeat;
  if (t === "cron") return ICONS.cron;
  if (t === "rdap" || t === "domain") return ICONS.domain;
  if (t === "game") return ICONS.game;
  if (t === "icmp" || t === "ping" || t === "mtr") return ICONS.ping;
  return ICONS.pulse;
}

/** WatchFor logomark (brand gradient), sized by CSS. */
export function logomark(): SVGTemplateResult {
  return svg`<svg class="logomark" viewBox="0 0 596.08 602.56" aria-hidden="true" focusable="false">
    <defs><linearGradient id="wf-g" x1="177" y1="138" x2="397" y2="442" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#00b4e8"/><stop offset="1" stop-color="#0758fc"/></linearGradient></defs>
    <path fill="url(#wf-g)" d="M288.44,143.14c86.9-4.63,165.55,48.35,218.23,113.89.49.6.46,1.47-.06,2.05l-16.87,18.72c-4.81,5.34-13.24,5.15-17.81-.39-91.12-110.64-226.39-129.68-334.15-24.47-19.03,17.53-49.7,50.39-67.59,70.68-.66.75-1.85.7-2.45-.1-5.71-7.63-10.21-14.31-14.91-21.81-3.11-4.96-2.77-11.34.83-15.97,57.75-74.12,136.93-140.48,234.78-142.6Z"/>
    <path fill="url(#wf-g)" d="M360.66,396.45c-.32,0-.58-.26-.58-.58v-110.45c0-.29-.39-.37-.51-.11l-20.52,51.03c-.65,1.39-2.05,2.28-3.59,2.28h-78.62c-.55,0-1-.45-1-1v-.36c0-4.71,3.82-8.53,8.53-8.53h68.1l25.18-61.61c1.71-3.7,5.42-6.06,9.49-6.06h1.32c.44,0,.8.36.8.8v109.94c0,.33.45.43.59.13l13.77-36.2c1.66-3.55,5.12-5.82,9.04-5.92,0,0,2.2-.03,3.35-.04.24,0,.4.24.3.46-2.55,5.41-25.04,61.03-25.04,61.03-1.46,3.15-4.61,5.17-8.09,5.17h-2.53Z"/>
    <path fill="url(#wf-g)" d="M543.25,300.85c-4.7-7.5-9.21-14.18-14.91-21.81-.6-.8-1.78-.86-2.44-.1-10.26,11.65-24.74,27.43-38.8,42.08-4.74,4.94-11.28,7.73-18.13,7.73h-55.52c-4.88,0-8.81,4.18-8.39,9.15.04.42.39.74.81.74h61.36c.93,0,1.39,1.13.73,1.79-3.43,3.37-6.68,6.47-9.64,9.2-107.76,105.21-243.03,86.17-334.15-24.47-4.57-5.54-13-5.73-17.81-.39l-16.87,18.72c-.52.58-.55,1.44-.06,2.05,52.68,65.54,131.33,118.52,218.23,113.89,97.86-2.12,177.04-68.47,234.78-142.6,3.6-4.62,3.94-11,.83-15.97Z"/>
  </svg>`;
}
