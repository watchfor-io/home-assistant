/* custom:watchfor-monitor-card — one monitor as a tile: status, 24 h sparkline, 30-day uptime bar, optional photo. */

import { LitElement, css, html, nothing, type PropertyValues, type TemplateResult } from "lit";
import { downsample, historyDays, historySeries, sparkline, uptimeBar } from "./charts";
import { MONITOR_CARD_TYPE, normalizeMonitorConfig, type NormalizedMonitorConfig } from "./config";
import { fetchHistory, historyRefreshIn, historySupported, statusSource, type SourceSnapshot } from "./data";
import { checkTime, compactDuration, formatUptime, numberLocale, prettyTarget, relativeTime, toMillis } from "./format";
import { ensureHaForm, hassSignature, languageOf, moreInfo, openUrl, safeUrl, toast } from "./ha";
import { strings, type Strings } from "./i18n";
import { icon, ICONS, monitorTypeIcon, severityIcon } from "./icons";
import { findMonitor, hasResponseTime, monitorItem, severityTone, type MonitorItem } from "./model";
import { accessNoteFor, changesWatchfor } from "./access";
import { goneStrings } from "./gone-i18n";
import { baseStyles } from "./styles";
import type { HistoryDay, HistoryPayload, HomeAssistant, MonitorCardConfig, StatusPayload } from "./types";

const TICK_MS = 30_000;

interface EntityRegistryEntry {
  device_id?: string | null;
  platform?: string;
}

export function resolveMonitor(
  data: StatusPayload | undefined,
  cfg: { monitorId?: string | undefined; entity?: string | undefined; entryId?: string | undefined },
  registry?: Record<string, EntityRegistryEntry>,
) {
  const direct = findMonitor(data, cfg);
  if (direct || !cfg.entity || !registry) return direct;
  // A sensor of the same device (e.g. response time) also points at the monitor.
  const dev = registry[cfg.entity]?.device_id;
  if (!dev) return null;
  for (const e of data?.entries ?? []) {
    for (const m of e.monitors ?? []) {
      if (m?.entity_id && registry[m.entity_id]?.device_id === dev) return { entry: e, monitor: m };
    }
  }
  return null;
}

export class WatchforMonitorCard extends LitElement {
  static override properties = {
    _config: { state: true },
    _snap: { state: true },
    _h24: { state: true },
    _h30: { state: true },
    _now: { state: true },
    _sig: { state: true },
    _image: { state: true },
    _busy: { state: true },
  };

  declare _config: NormalizedMonitorConfig | undefined;
  declare _snap: SourceSnapshot;
  declare _h24: HistoryPayload | null;
  declare _h30: HistoryPayload | null;
  declare _now: number;
  declare _sig: string;
  declare _image: string | null;
  declare _busy: boolean;

  private _hass: HomeAssistant | undefined;
  private _unsub: (() => void) | undefined;
  private _tick: ReturnType<typeof setInterval> | undefined;
  private _io: IntersectionObserver | undefined;
  private _visible = false;
  private _fetchedFor = "";
  private _t: Strings = strings("en");
  private _mediaCache = new Map<string, string>();
  private readonly _onVisibility = () => this._syncTicker();

  constructor() {
    super();
    this._snap = { status: "loading", receivedAt: 0 };
    this._h24 = null;
    this._h30 = null;
    this._now = Date.now();
    this._sig = "";
    this._image = null;
    this._busy = false;
  }

  static async getConfigElement(): Promise<HTMLElement> {
    await ensureHaForm();
    return document.createElement(`${MONITOR_CARD_TYPE}-editor`);
  }

  static async getStubConfig(hass: HomeAssistant): Promise<Partial<MonitorCardConfig>> {
    // Pick a real monitor so the card-picker preview shows something meaningful.
    const src = statusSource(hass);
    const first = (s: SourceSnapshot) => s.data?.entries?.flatMap((e) => e.monitors ?? []).find((m) => m?.id);
    let m = first(src.snapshot);
    if (!m) {
      try {
        const payload = await hass.callWS<StatusPayload>({ type: "watchfor/status" });
        m = payload?.entries?.flatMap((e) => e.monitors ?? []).find((x) => x?.id);
      } catch {
        /* integration not set up: the card explains that */
      }
    }
    return m ? { monitor_id: m.id } : {};
  }

  setConfig(config: MonitorCardConfig): void {
    this._config = normalizeMonitorConfig(config);
  }

  getCardSize(): number {
    const c = this._config;
    return 2 + (c?.showSparkline ? 1 : 0) + (c?.showUptimeBar ? 1 : 0);
  }

  getGridOptions() {
    return { columns: 6, rows: "auto" as const, min_columns: 4, min_rows: 2 };
  }

  set hass(hass: HomeAssistant | undefined) {
    const first = !this._hass && !!hass;
    this._hass = hass;
    const sig = hassSignature(hass);
    if (sig !== this._sig) {
      this._sig = sig;
      this._t = strings(languageOf(hass));
    }
    this._resolveImage();
    if (first && this.isConnected) this._attach();
  }

  get hass(): HomeAssistant | undefined {
    return this._hass;
  }

  static override styles = [
    baseStyles,
    css`
      ha-card {
        position: relative;
        overflow: hidden;
        height: 100%;
        box-sizing: border-box;
        container-type: inline-size;
      }
      .bg {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        object-fit: cover;
        pointer-events: none;
      }
      .scrim {
        position: absolute;
        inset: 0;
        pointer-events: none;
        background: linear-gradient(
          180deg,
          color-mix(in srgb, var(--card-background-color, #fff) 30%, transparent) 0%,
          color-mix(in srgb, var(--card-background-color, #fff) 72%, transparent) 38%,
          color-mix(in srgb, var(--card-background-color, #fff) 90%, transparent) 70%,
          color-mix(in srgb, var(--card-background-color, #fff) 94%, transparent) 100%
        );
      }
      .content {
        position: relative;
        display: flex;
        flex-direction: column;
        gap: 12px;
        padding: 12px;
      }
      .top {
        display: flex;
        align-items: center;
        gap: 12px;
        min-width: 0;
      }
      .main {
        flex: 1;
        min-width: 0;
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 0;
        margin: 0;
        background: none;
        border: 0;
        color: inherit;
        font: inherit;
        text-align: start;
        border-radius: var(--wf-radius-sm);
      }
      button.main {
        cursor: pointer;
      }
      /* Whole tile is the tap target; inner buttons sit above it. */
      button.main::after {
        content: "";
        position: absolute;
        inset: 0;
        border-radius: var(--wf-radius);
      }
      button.main:focus-visible {
        outline: none;
      }
      button.main:focus-visible::after {
        outline: 2px solid var(--wf-primary);
        outline-offset: -2px;
      }
      ha-card:hover {
        background-image: linear-gradient(var(--wf-hover), var(--wf-hover));
      }
      .open,
      .incident .btn {
        position: relative;
        z-index: 1;
      }
      .text {
        min-width: 0;
        flex: 1;
      }
      .name {
        font-size: var(--wf-fs-m);
        font-weight: var(--wf-fw-medium);
        color: var(--wf-text);
        line-height: 1.3;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .state {
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .state .lead {
        color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
        font-weight: var(--wf-fw-medium);
      }
      .status-icon ha-icon {
        display: flex;
      }
      .chart {
        display: grid;
        gap: 4px;
        --spark-color: var(--tone);
      }
      .tone-success .chart {
        --spark-color: var(--wf-primary);
      }
      .chart-head {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
        gap: 8px;
        font-size: var(--wf-fs-xs);
        color: var(--wf-text2);
      }
      .chart-head b {
        font-size: var(--wf-fs-s);
        font-weight: var(--wf-fw-medium);
        color: var(--wf-text);
        font-variant-numeric: tabular-nums;
      }
      .spark-box {
        height: 40px;
      }
      .spark-box svg {
        width: 100%;
        height: 40px;
      }
      .axis {
        display: flex;
        justify-content: space-between;
        font-size: var(--wf-fs-xs);
        color: var(--wf-text2);
      }
      .placeholder {
        height: 40px;
        border-radius: 6px;
        background: color-mix(in srgb, var(--wf-text) 6%, transparent);
      }
      .incident {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 6px 8px;
        padding: 6px 6px 6px 10px;
        border-radius: var(--wf-radius-sm);
        background: color-mix(in srgb, var(--tone) 12%, transparent);
        font-size: var(--wf-fs-s);
      }
      .incident > .icon {
        width: 16px;
        height: 16px;
        color: color-mix(in srgb, var(--tone) 75%, var(--wf-text));
      }
      /* 0.7: a limited connection: no Acknowledge; the lock says why (its tooltip, read out). */
      .incident .access-note {
        display: inline-flex;
        padding: 4px;
        color: var(--wf-text2);
      }
      .incident .access-note .icon {
        width: 16px;
        height: 16px;
      }
      .incident .access-note {
        border-radius: 6px;
        outline: none;
      }
      .incident .access-note:focus-visible {
        box-shadow: 0 0 0 2px var(--wf-primary);
      }
      .incident .itext {
        flex: 1;
        min-width: 100px;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .incident .chip {
        --tone: var(--wf-ok);
      }
      .msg {
        font-size: var(--wf-fs-m);
        color: var(--wf-text2);
        line-height: 1.4;
      }
      .has-image .top {
        margin: -4px -4px 0;
        padding: 4px;
        border-radius: var(--wf-radius-sm);
        background: color-mix(in srgb, var(--card-background-color, #fff) 80%, transparent);
      }
      @container (max-width: 230px) {
        .name {
          white-space: normal;
          display: -webkit-box;
          -webkit-line-clamp: 2;
          -webkit-box-orient: vertical;
        }
        .open {
          display: none;
        }
        .axis {
          display: none;
        }
        .content {
          padding: 10px;
        }
      }
    `,
  ];

  override connectedCallback(): void {
    super.connectedCallback();
    if (this._hass) this._attach();
    document.addEventListener("visibilitychange", this._onVisibility);
    this._syncTicker();
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._unsub?.();
    this._unsub = undefined;
    this._io?.disconnect();
    this._io = undefined;
    this._visible = false;
    document.removeEventListener("visibilitychange", this._onVisibility);
    if (this._tick !== undefined) clearInterval(this._tick);
    this._tick = undefined;
  }

  protected override firstUpdated(): void {
    this._observe();
  }

  private _observe(): void {
    if (this._io || typeof IntersectionObserver === "undefined") return;
    this._io = new IntersectionObserver((entries) => {
      this._visible = entries.some((e) => e.isIntersecting);
      if (this._visible) this._maybeFetchHistory();
    });
    this._io.observe(this);
  }

  private _attach(): void {
    if (this._unsub || !this._hass) return;
    this._unsub = statusSource(this._hass).add((s) => {
      this._snap = s;
    });
    if (this.hasUpdated) this._observe();
  }

  private _syncTicker(): void {
    if (this.isConnected && document.visibilityState !== "hidden") {
      if (this._tick === undefined) {
        this._now = Date.now();
        this._tick = setInterval(() => {
          this._now = Date.now();
        }, TICK_MS);
      }
    } else if (this._tick !== undefined) {
      clearInterval(this._tick);
      this._tick = undefined;
    }
  }

  protected override updated(changed: PropertyValues): void {
    if (changed.has("_snap") || changed.has("_config")) this._maybeFetchHistory();
  }

  private get _resolved() {
    const c = this._config;
    if (!c) return null;
    const registry = (this._hass as unknown as { entities?: Record<string, EntityRegistryEntry> } | undefined)?.entities;
    return resolveMonitor(this._snap.data, { monitorId: c.monitorId, entity: c.entity, entryId: c.entryId }, registry);
  }

  private _maybeFetchHistory(): void {
    const c = this._config;
    if (!c || !this._hass || !this._visible || !historySupported()) return;
    const r = this._resolved;
    if (!r) return;
    const id = r.monitor.id;
    if (this._fetchedFor !== id) {
      this._fetchedFor = id;
      this._h24 = null;
      this._h30 = null;
    }
    const want: ["24h" | "30d", boolean][] = [
      ["24h", c.showSparkline],
      ["30d", c.showUptimeBar],
    ];
    for (const [range, on] of want) {
      if (!on) continue;
      const have = range === "24h" ? this._h24 : this._h30;
      if (have && historyRefreshIn(id, range) > 0) continue;
      void fetchHistory(this._hass, id, r.entry.entry_id, range).then((p) => {
        if (this._fetchedFor !== id) return;
        // No answer (error / rate limit before any data): an empty payload hides the chart instead of a grey box.
        const value = p ?? (range === "24h" ? this._h24 : this._h30) ?? { monitor_id: id };
        if (range === "24h") this._h24 = value;
        else this._h30 = value;
      });
    }
  }

  private _resolveImage(): void {
    const c = this._config;
    let url: string | null = null;
    if (c?.imageEntity) {
      const pic = this._hass?.states?.[c.imageEntity]?.attributes?.entity_picture;
      url = typeof pic === "string" ? pic : null;
    } else if (c?.image) {
      if (c.image.startsWith("media-source://")) {
        url = this._mediaCache.get(c.image) ?? null;
        if (url === null && this._hass && !this._mediaCache.has(c.image)) {
          const id = c.image;
          this._mediaCache.set(id, "");
          void this._hass
            .callWS<{ url: string }>({ type: "media_source/resolve_media", media_content_id: id })
            .then((r) => {
              this._mediaCache.set(id, r.url);
              this._resolveImage();
            })
            .catch(() => undefined);
        }
        url = url || null;
      } else if (c.image.startsWith("/") && !c.image.startsWith("//")) {
        url = c.image;
      } else {
        url = safeUrl(c.image);
      }
    }
    if (url !== this._image) this._image = url;
  }

  protected override willUpdate(changed: PropertyValues): void {
    if (changed.has("_config")) this._resolveImage();
  }

  private _activate(item: MonitorItem): void {
    const tap = this._config?.tap ?? "more-info";
    if (tap === "none") return;
    // Pinned on the WatchFor dashboard: the dashboard opens the same Details as the monitor's tile.
    if (tap === "details") {
      this.dispatchEvent(new CustomEvent("watchfor-monitor-details", { detail: { monitorId: item.id }, bubbles: true, composed: true }));
      return;
    }
    const url = safeUrl(item.url);
    if (tap === "more-info" && item.entityId) moreInfo(this, item.entityId);
    else if (url) openUrl(url);
    else if (item.entityId) moreInfo(this, item.entityId);
  }

  private async _ack(ev: Event, item: MonitorItem): Promise<void> {
    ev.stopPropagation();
    const inc = item.m.open_incident;
    if (!inc || !this._hass || this._busy) return;
    this._busy = true;
    try {
      await this._hass.callService("watchfor", "acknowledge_incident", { incident_id: inc.id, config_entry_id: item.entryId });
      toast(this, this._t.ackDone);
    } catch (err) {
      toast(this, this._t.ackFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
    } finally {
      this._busy = false;
    }
  }

  private _days(): HistoryDay[] | null {
    return historyDays(this._h30, this._now) ?? (this._h24?.days ? historyDays(this._h24, this._now) : null);
  }

  protected override render(): TemplateResult | typeof nothing {
    const c = this._config;
    if (!c) return nothing;
    const t = this._t;
    const snap = this._snap;
    if (snap.status === "not_set_up") {
      return html`<ha-card><div class="content tone-neutral"><div class="msg">${t.notSetUpTitle}. ${t.notSetUpBody}</div></div></ha-card>`;
    }
    if (!snap.data) {
      return html`<ha-card><div class="content"><div class="top"><span class="status-icon tone-neutral">${icon(ICONS.pending)}</span><div class="text"><div class="name">${c.name ?? "WatchFor"}</div><div class="state">${t.loading}</div></div></div></div></ha-card>`;
    }
    if (!c.monitorId && !c.entity) {
      return html`<ha-card><div class="content tone-neutral"><div class="msg">${t.pickMonitor}</div></div></ha-card>`;
    }
    const r = this._resolved;
    if (!r) {
      return html`<ha-card><div class="content tone-warning"><div class="top"><span class="status-icon">${icon(ICONS.unknown)}</span><div class="msg">${t.monitorNotFound}</div></div></div></ha-card>`;
    }
    const item = monitorItem(r.entry.entry_id, r.monitor);
    const m = r.monitor;
    const tone = severityTone(item.severity);
    const numLoc = numberLocale(this._hass?.locale, languageOf(this._hass));
    const lang = languageOf(this._hass);
    const statusLabel = t.status[item.status] ?? item.status;
    const rt = (item.status === "up" || item.status === "degraded") && hasResponseTime(m) ? checkTime(m, t, numLoc) : null;
    const checked = relativeTime(m.last_check_at, this._now, t);
    const stateBits = [rt ?? (checked ? (hasResponseTime(m) ? t.checked(checked) : t.lastPing(checked)) : null)].filter(Boolean).join(" · ");
    const name = c.name ?? item.name;
    const actionable = c.tap !== "none" && (!!item.entityId || !!safeUrl(item.url));
    const iconPath = item.severity === "ok" ? monitorTypeIcon(m.type) : severityIcon(item.severity, item.status);
    const iconTpl = c.icon && customElements.get("ha-icon") ? html`<ha-icon .icon=${c.icon}></ha-icon>` : icon(iconPath);
    const top = html`<span class="status-icon">${iconTpl}</span>
      <span class="text">
        <span class="name" style="display:block">${name}</span>
        <span class="state" style="display:block" title=${prettyTarget(m.target, m.type) ?? ""}><span class=${item.severity === "ok" ? "" : "lead"}>${statusLabel}</span>${stateBits ? ` · ${stateBits}` : ""}</span>
      </span>`;
    const url = safeUrl(item.url);
    return html`<ha-card class="tone-${tone} ${this._image ? "has-image" : ""}">
      ${this._image ? html`<img class="bg" src=${this._image} alt="" loading="lazy" decoding="async" /><div class="scrim"></div>` : nothing}
      <div class="content tone-${tone}">
        <div class="top">
          ${actionable
            ? html`<button class="main" aria-label=${`${name}: ${statusLabel}`} @click=${() => this._activate(item)}>${top}</button>`
            : html`<div class="main">${top}</div>`}
          ${url && c.tap !== "open-watchfor"
            ? html`<a class="icon-btn open" href=${url} target="_blank" rel="noopener noreferrer" title=${t.openInWatchfor} aria-label=${`${t.openInWatchfor}: ${name}`}>${icon(ICONS.open)}</a>`
            : nothing}
        </div>
        ${c.showSparkline && hasResponseTime(m) ? this._renderSpark(rt, lang) : nothing}
        ${c.showUptimeBar ? this._renderUptime(m.uptime_pct_30d ?? this._h30?.uptime_pct ?? this._h24?.uptime_30d ?? null, numLoc, lang) : nothing}
        ${this._renderIncident(item)}
      </div>
    </ha-card>`;
  }

  private _renderSpark(current: string | null, _lang: string): TemplateResult | typeof nothing {
    const t = this._t;
    const pts = historySeries(this._h24);
    if (!historySupported() && !pts) return nothing;
    const values = pts?.length ? downsample(pts, 96) : null;
    const chart = values ? sparkline(values, 240, 40, `${t.responseTime} (24 h)`) : null;
    // Loaded but nothing to draw (heartbeats, brand-new monitors): no empty box.
    if (!chart && this._h24) return nothing;
    return html`<div class="chart">
      <div class="chart-head"><span>${t.responseTime} · 24 h</span>${current ? html`<b>${current}</b>` : nothing}</div>
      <div class="spark-box">${chart ?? html`<div class="placeholder"></div>`}</div>
    </div>`;
  }

  private _renderUptime(pct: number | null, numLoc: string | undefined, lang: string): TemplateResult | typeof nothing {
    const t = this._t;
    const days = this._days();
    const value = formatUptime(pct, numLoc, lang);
    if (!days && !value) return nothing;
    return html`<div class="chart">
      <div class="chart-head"><span>${t.uptime30d}</span>${value ? html`<b>${value}</b>` : nothing}</div>
      ${days ? uptimeBar(days, t, numLoc, lang, `${t.uptime30d}: ${value ?? t.noData}`) : nothing}
      ${days ? html`<div class="axis"><span>${t.daysAgoShort(days.length)}</span><span>${t.today}</span></div>` : nothing}
    </div>`;
  }

  private _renderIncident(item: MonitorItem): TemplateResult | typeof nothing {
    const inc = item.m.open_incident;
    if (!inc) return nothing;
    const t = this._t;
    const since = compactDuration(inc.started_at ?? null, this._now, t.durUnits);
    const admin = !!this._hass?.user?.is_admin;
    // 0.7: a limited connection (only this home, or read-only) can't acknowledge: it says why instead.
    const entries = this._snap.data?.entries ?? [];
    const canAck = !inc.acknowledged && admin && changesWatchfor(entries, item.entryId);
    const why = !inc.acknowledged && admin && !canAck ? accessNoteFor(entries, item.entryId, goneStrings(languageOf(this._hass))) : null;
    const started = toMillis(inc.started_at ?? null);
    return html`<div class="incident tone-${item.severity === "ok" ? "warning" : severityTone(item.severity)}">
      ${icon(ICONS.incident)}
      <span class="itext" title=${started ? new Date(started).toLocaleString() : ""}>${inc.title || t.incident}${since ? ` · ${since}` : ""}</span>
      ${inc.acknowledged ? html`<span class="chip">${icon(ICONS.check)}${t.acknowledged}</span>` : nothing}
      ${canAck
        ? html`<button class="btn" ?disabled=${this._busy} @click=${(e: Event) => this._ack(e, item)}>${this._busy ? t.acknowledging : t.acknowledge}</button>`
        : why
          ? // Focusable, so a keyboard reaches its tooltip too; read out as its words.
            html`<span class="access-note" tabindex="0" role="img" aria-label=${why} title=${why}>${icon(ICONS.lock)}</span>`
          : nothing}
    </div>`;
  }
}
