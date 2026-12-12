/*
 * custom:watchfor-panel-card — the building blocks of the WatchFor dashboard (v2).
 * part: hero (status, search, KPI tiles) · attention · watches · monitors · hosts · certificates.
 * All panels share one websocket subscription, one derived model per data push, and one page-wide
 * search/KPI filter (viewstate.ts), so typing in the hero or clicking a KPI filters every panel below.
 */

import { LitElement, html, nothing, type PropertyValues, type TemplateResult } from "lit";
import { statusSource, type SourceSnapshot } from "./data";
import type { WatchforDetail } from "./detail";
import { absoluteTime, compactDuration, formatPercent, formatResponseTime, formatUptime, numberLocale, prettyTarget, relativeTime, shortDate, toMillis } from "./format";
import { detailSummary, expiryTone, GROUP_ORDER, monitorGroup, sinceLabel, watchIconKey, type Expiry, type GroupId } from "./groups";
import { ensureHaForm, fire, hassSignature, languageOf, safeUrl, toast } from "./ha";
import { strings, type Strings } from "./i18n";
import { GROUP_ICONS, icon, ICONS, logomark, monitorTypeIcon, severityIcon, WATCH_ICONS } from "./icons";
import { baseFor, computeKpis, EXPIRING_DAYS, visibleFor, type Base, type Kpis, type Visible } from "./overview";
import { hasResponseTime, itemIncident, needsAttention, RESOURCE_WARN_PCT, SEVERITY_RANK, severityTone, type Item, type MonitorItem } from "./model";
import { panelStyles } from "./panel-styles";
import { highlightRanges, search, type Query, type SearchResult } from "./search";
import { baseStyles } from "./styles";
import type { HomeAssistant } from "./types";
import { loadPins, onPins, pinned, viewState, type KpiFilter, type ViewState } from "./viewstate";

export type PanelPart = "hero" | "attention" | "watches" | "monitors" | "hosts" | "certificates" | "row";
export const PANEL_PARTS: PanelPart[] = ["hero", "attention", "watches", "monitors", "hosts", "certificates"];
type SinglePart = Exclude<PanelPart, "row">;

export interface PanelConfig {
  type: string;
  part?: PanelPart;
  title?: string;
  tags?: string[];
  entry_id?: string;
  /** certificates: rows shown before "All certificates & domains" (0 = all). */
  limit?: number;
  /** hero: show the search box (default true). */
  show_search?: boolean;
  /** certificates: path of the full certificates view, for the "view all" link. */
  view_all_path?: string;
  /** row: panels shown side by side on wide screens, stacked on narrow ones. */
  parts?: PanelPart[];
}

const TICK_MS = 30_000;
const GROUP_PAGE = 24;
const HOVER_MS = 350;

export class WatchforPanelCard extends LitElement {
  static override properties = {
    _config: { state: true },
    _snap: { state: true },
    _vs: { state: true },
    _now: { state: true },
    _sig: { state: true },
    _open: { state: true },
    _shut: { state: true },
    _groupsOpen: { state: true },
    _hover: { state: true },
    _active: { state: true },
    _focused: { state: true },
    _pins: { state: true },
    _busy: { state: true },
  };
  declare _config: PanelConfig | undefined;
  declare _snap: SourceSnapshot;
  declare _vs: ViewState;
  declare _now: number;
  declare _sig: string;
  declare _open: ReadonlySet<string>;
  /** Rows the user collapsed (rows start expanded when only one or two need attention). */
  declare _shut: ReadonlySet<string>;
  declare _groupsOpen: ReadonlySet<string>;
  declare _hover: string;
  declare _active: number;
  declare _focused: boolean;
  declare _pins: string[];
  declare _busy: string;

  private _hass: HomeAssistant | undefined;
  private _t: Strings = strings("en");
  private _unsubs: (() => void)[] = [];
  private _tick: ReturnType<typeof setInterval> | undefined;
  private _hoverTimer: ReturnType<typeof setTimeout> | undefined;
  private _base: Base | null = null;
  private _vis: Visible | null = null;
  private readonly _onVisibility = () => this._syncTicker();
  private readonly _onKey = (e: KeyboardEvent) => this._globalKey(e);

  constructor() {
    super();
    this._snap = { status: "loading", receivedAt: 0 };
    this._vs = viewState.state;
    this._now = Date.now();
    this._sig = "";
    this._open = new Set();
    this._shut = new Set();
    this._groupsOpen = new Set();
    this._hover = "";
    this._active = 0;
    this._focused = false;
    this._pins = [];
    this._busy = "";
  }

  static override styles = [baseStyles, panelStyles];

  static async getConfigElement(): Promise<HTMLElement> {
    await ensureHaForm();
    return document.createElement("watchfor-panel-card-editor");
  }

  static getStubConfig(): Partial<PanelConfig> {
    return { part: "hero" };
  }

  setConfig(config: PanelConfig): void {
    if (!config || typeof config !== "object") throw new Error("Invalid configuration");
    const part = config.part === "row" || (PANEL_PARTS as string[]).includes(String(config.part)) ? config.part : "hero";
    const parts = (Array.isArray(config.parts) ? config.parts : []).filter((p): p is SinglePart => (PANEL_PARTS as string[]).includes(p));
    this._config = { ...config, part, parts };
  }

  getCardSize(): number {
    return this._config?.part === "hero" ? 3 : this._config?.part === "monitors" ? 8 : 4;
  }

  getGridOptions() {
    return { columns: "full" as const, rows: "auto" as const, min_columns: 6 };
  }

  set hass(hass: HomeAssistant | undefined) {
    const first = !this._hass && !!hass;
    this._hass = hass;
    const sig = hassSignature(hass);
    if (sig !== this._sig) {
      this._sig = sig;
      this._t = strings(languageOf(hass));
    }
    if (first && this.isConnected) this._attach();
  }

  get hass(): HomeAssistant | undefined {
    return this._hass;
  }

  private get _part(): PanelPart {
    return this._config?.part ?? "hero";
  }

  private _has(p: SinglePart): boolean {
    return this._part === p || (this._part === "row" && !!this._config?.parts?.includes(p));
  }

  /* ---------------- lifecycle ---------------- */

  override connectedCallback(): void {
    super.connectedCallback();
    if (this._hass) this._attach();
    document.addEventListener("visibilitychange", this._onVisibility);
    if (this._has("hero")) window.addEventListener("keydown", this._onKey);
    this._syncTicker();
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    for (const u of this._unsubs) u();
    this._unsubs = [];
    document.removeEventListener("visibilitychange", this._onVisibility);
    window.removeEventListener("keydown", this._onKey);
    if (this._tick !== undefined) clearInterval(this._tick);
    this._tick = undefined;
    if (this._hoverTimer !== undefined) clearTimeout(this._hoverTimer);
  }

  private _attach(): void {
    if (this._unsubs.length || !this._hass) return;
    this._unsubs.push(
      statusSource(this._hass).add((s) => {
        this._snap = s;
      }),
      viewState.subscribe((s) => {
        this._vs = s;
      }),
    );
    if (this._has("monitors")) {
      this._pins = pinned();
      this._unsubs.push(onPins((p) => (this._pins = p)));
      void loadPins(this._hass);
    }
  }

  private _syncTicker(): void {
    const needs = this._has("hero") || this._has("attention") || this._has("hosts");
    if (needs && this.isConnected && document.visibilityState !== "hidden") {
      if (this._tick === undefined) {
        this._now = Date.now();
        this._tick = setInterval(() => (this._now = Date.now()), TICK_MS);
      }
    } else if (this._tick !== undefined) {
      clearInterval(this._tick);
      this._tick = undefined;
    }
  }

  protected override willUpdate(changed: PropertyValues): void {
    if (changed.has("_snap") || changed.has("_config") || changed.has("_sig") || changed.has("_vs")) {
      const c = this._config;
      this._base = baseFor(this._snap.data, { entryId: c?.entry_id, tags: c?.tags ?? [] }, this._t, this._numLoc, this._lang);
      this._vis = this._base ? visibleFor(this._base, this._vs.query, this._vs.filter) : null;
    }
  }

  protected override updated(): void {
    if (this._has("monitors")) this._syncPins();
  }

  /** Pinned monitors render as the large monitor tile (reused card element, created once per id). */
  private _syncPins(): void {
    const box = this.renderRoot.querySelector<HTMLElement>(".pins");
    if (!box) return;
    const ids = (box.dataset.pins ?? "").split(",").filter(Boolean);
    const have = new Map<string, HTMLElement>();
    for (const el of [...box.children] as HTMLElement[]) have.set(el.dataset.id ?? "", el);
    for (const [id, el] of have) if (!ids.includes(id)) el.remove();
    for (const id of ids) {
      let el = have.get(id) as (HTMLElement & { setConfig(c: unknown): void; hass?: HomeAssistant }) | undefined;
      if (!el) {
        el = document.createElement("watchfor-monitor-card") as HTMLElement & { setConfig(c: unknown): void; hass?: HomeAssistant };
        el.dataset.id = id;
        el.setConfig({ type: "custom:watchfor-monitor-card", monitor_id: id });
      }
      if (el.hass !== this._hass) el.hass = this._hass;
      box.appendChild(el);
    }
  }

  private get _lang(): string {
    return languageOf(this._hass);
  }
  private get _numLoc(): string | undefined {
    return numberLocale(this._hass?.locale, this._lang);
  }
  private get _h12(): boolean | undefined {
    const f = this._hass?.locale?.time_format;
    return f === "12" ? true : f === "24" ? false : undefined;
  }

  /* ---------------- actions ---------------- */

  private _detail(i: Item): void {
    if (!this._hass) return;
    let d = this.renderRoot.querySelector("watchfor-detail") as WatchforDetail | null;
    if (!d) {
      d = document.createElement("watchfor-detail") as WatchforDetail;
      this.renderRoot.appendChild(d);
    }
    d.show(i, this._hass);
  }

  private async _ack(ev: Event, i: Item): Promise<void> {
    ev.stopPropagation();
    const inc = itemIncident(i);
    if (!inc || !this._hass || this._busy) return;
    this._busy = String(inc.id);
    try {
      await this._hass.callService("watchfor", "acknowledge_incident", { incident_id: inc.id, config_entry_id: i.entryId });
      toast(this, this._t.ackDone);
    } catch (err) {
      toast(this, this._t.ackFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
    } finally {
      this._busy = "";
    }
  }

  private _toggle(set: "_open" | "_groupsOpen" | "_shut", key: string): void {
    const next = new Set(this[set]);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    this[set] = next;
  }

  private _setFilter(f: KpiFilter): void {
    viewState.set({ filter: this._vs.filter === f ? null : f });
  }

  private _visible(i: Item): boolean {
    return !this._vis?.keys || this._vis.keys.has(i.key);
  }

  /* ---------------- search (hero) ---------------- */

  private _globalKey(e: KeyboardEvent): void {
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
    const path = e.composedPath();
    if (path.some((n) => n instanceof HTMLElement && (n.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(n.tagName)))) return;
    const input = this.renderRoot.querySelector("input");
    if (!input) return;
    e.preventDefault();
    input.focus();
  }

  private _results(): SearchResult[] {
    if (!this._base || !this._vis || this._vis.q.empty) return [];
    return search(this._base.docs(), this._vis.q, 8);
  }

  private _onInput(e: Event): void {
    this._active = 0;
    viewState.set({ query: (e.target as HTMLInputElement).value });
  }

  private _onSearchKey(e: KeyboardEvent): void {
    const results = this._results();
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!results.length) return;
      e.preventDefault();
      const d = e.key === "ArrowDown" ? 1 : -1;
      this._active = (this._active + d + results.length) % results.length;
    } else if (e.key === "Enter") {
      const r = results[this._active] ?? results[0];
      if (!r) return;
      e.preventDefault();
      this._openResult(r, e.ctrlKey || e.metaKey || e.shiftKey);
    } else if (e.key === "Escape") {
      if (this._vs.query) {
        e.preventDefault();
        e.stopPropagation();
        viewState.set({ query: "" });
      } else (e.target as HTMLInputElement).blur();
    }
  }

  private _openResult(r: SearchResult, inWatchfor = false): void {
    const d = r.doc;
    if (d.device?.entityId) {
      fire(this, "hass-more-info", { entityId: d.device.entityId });
      return;
    }
    const url = safeUrl(d.item.url);
    if (inWatchfor && url) {
      window.open(url, "_blank", "noopener,noreferrer");
      return;
    }
    void this._detail(d.item);
  }

  /* ---------------- render ---------------- */

  protected override render(): TemplateResult | typeof nothing {
    if (!this._config) return nothing;
    const t = this._t;
    const s = this._snap;
    if (s.status === "not_set_up") {
      return this._has("hero")
        ? html`<div class="panel"><div class="empty tone-neutral"><span class="status-icon">${logomark()}</span><div><div class="et">${t.notSetUpTitle}</div><div class="eb">${t.notSetUpBody}</div></div></div></div>`
        : html``;
    }
    if (!this._base) {
      return html`<div class="panel"><div class="skeleton" role="status" aria-label=${t.loading}><div class="sk" style="width:40%"></div><div class="sk" style="width:85%"></div></div></div>`;
    }
    if (this._part === "row") {
      const parts = (this._config.parts ?? []) as SinglePart[];
      const rendered = parts.map((p) => this._renderPart(p, this._base!)).filter((x) => x.strings.join("").trim() !== "");
      return html`<div class="row n${rendered.length}">${rendered}</div>`;
    }
    return this._renderPart(this._part, this._base);
  }

  private _renderPart(p: SinglePart, b: Base): TemplateResult {
    switch (p) {
      case "hero":
        return this._hero(b);
      case "attention":
        return this._attention(b);
      case "watches":
        return this._watches(b);
      case "monitors":
        return this._monitors(b);
      case "hosts":
        return this._hosts(b);
      default:
        return this._certificates(b);
    }
  }

  private _head(path: string, title: string, extra?: TemplateResult | string | typeof nothing, tone = "neutral"): TemplateResult {
    return html`<div class="ph tone-${tone}">
      <span class="ph-icon">${icon(path)}</span>
      <h2>${this._config?.title || title}</h2>
      ${extra ?? nothing}
    </div>`;
  }

  private _name(text: string, q: Query | undefined): TemplateResult | string {
    if (!q || !q.words.length) return text;
    const ranges = highlightRanges(text, q);
    if (!ranges.length) return text;
    const out: (TemplateResult | string)[] = [];
    let at = 0;
    for (const [a, b] of ranges) {
      if (a > at) out.push(text.slice(at, a));
      out.push(html`<mark>${text.slice(a, b)}</mark>`);
      at = b;
    }
    if (at < text.length) out.push(text.slice(at));
    return html`${out}`;
  }

  /* ----- hero ----- */

  private _hero(b: Base): TemplateResult {
    const t = this._t;
    const s = b.summary;
    const k = computeKpis(b);
    const tone = s.headline ? s.tone : "neutral";
    const updated = relativeTime(b.updatedAt, this._now, t);
    const sub = s.issues.length ? `${s.issues.join(" · ")}${s.moreIssues ? ` · ${t.andMore(s.moreIssues)}` : ""}` : s.detail;
    const showSearch = this._config?.show_search !== false;
    const results = this._focused ? this._results() : [];
    const vis = this._vis;
    const f = this._vs.filter;
    const matchCount = vis?.keys ? vis.keys.size : null;
    return html`<div class="panel hero">
      <div class="hero-top">
        <div class="headline-block tone-${tone}">
          <span class="status-icon big">${icon(tone === "error" ? ICONS.problem : tone === "warning" ? ICONS.warning : tone === "success" ? ICONS.ok : ICONS.paused)}</span>
          <div class="hl">
            <div class="headline" role="status" aria-live="polite">${s.headline || t.noItemsTitle}</div>
            ${sub ? html`<div class="subline">${sub}</div>` : nothing}
            <div class="meta" title=${absoluteTime(b.updatedAt, this._hass?.locale) ?? ""}>${[b.orgName, updated ? t.updated(updated) : null].filter(Boolean).join(" · ")}</div>
          </div>
        </div>
        ${showSearch ? this._search(results) : nothing}
      </div>
      <div class="kpis" role="group" aria-label=${t.overview}>${this._kpiTiles(k, f)}</div>
      ${f || (vis?.q && !vis.q.empty)
        ? html`<div class="active-filter">
            ${f ? html`<span class="chip tone-neutral">${t.filterLabel[f]}</span>` : nothing}
            ${matchCount !== null ? html`<span class="mc">${matchCount ? t.matchesN(matchCount) : t.noMatches}</span>` : nothing}
            <button class="btn outline sm" @click=${() => viewState.set({ query: "", filter: null })}>${icon(ICONS.close)}${t.clearFilter}</button>
          </div>`
        : nothing}
    </div>`;
  }

  private _search(results: SearchResult[]): TemplateResult {
    const t = this._t;
    const open = this._focused && results.length > 0;
    const active = Math.min(this._active, Math.max(0, results.length - 1));
    return html`<div class="search ${this._focused ? "focused" : ""}">
      ${icon(ICONS.search, "icon s-icon")}
      <input
        type="search"
        role="combobox"
        aria-label=${t.searchLabel}
        aria-expanded=${open ? "true" : "false"}
        aria-controls="wf-results"
        aria-autocomplete="list"
        aria-activedescendant=${open ? `wf-r-${active}` : ""}
        placeholder=${t.searchPlaceholder}
        .value=${this._vs.query}
        @input=${this._onInput}
        @keydown=${this._onSearchKey}
        @focus=${() => (this._focused = true)}
        @blur=${() => setTimeout(() => (this._focused = false), 150)}
        autocomplete="off"
        spellcheck="false"
      />
      <kbd aria-hidden="true">/</kbd>
      ${open
        ? html`<ul id="wf-results" role="listbox" aria-label=${t.searchLabel}>
            ${results.map((r, idx) => {
              const d = r.doc;
              const it = d.item;
              const tone = severityTone(d.device ? "problem" : it.severity);
              const kind = d.device ? t.device : it.kind === "monitors" ? String(it.m.type ?? "").toUpperCase() : it.kind === "hosts" ? t.kpiServers : t.homeHealth;
              const path = d.device ? ICONS.devices : it.kind === "monitors" ? monitorTypeIcon(it.m.type) : it.kind === "hosts" ? ICONS.server : WATCH_ICONS[watchIconKey(it.w)];
              const extra = d.device ? `${it.name}${d.device.sinceMs ? ` · ${sinceLabel(d.device.sinceMs, this._now, t, this._lang, this._h12)}` : ""}` : this._statusWord(it);
              return html`<li id="wf-r-${idx}" role="option" aria-selected=${idx === active ? "true" : "false"} class="tone-${tone} ${idx === active ? "act" : ""}"
                @mousedown=${(e: Event) => e.preventDefault()} @click=${() => this._openResult(r)} @mousemove=${() => (this._active = idx)}>
                <span class="r-icon">${icon(path)}</span>
                <span class="r-main"><span class="r-name">${this._name(d.name, this._vis?.q)}</span><span class="r-sub">${extra}</span></span>
                <span class="r-kind">${kind}</span>
              </li>`;
            })}
          </ul>`
        : nothing}
      ${this._focused && !this._vs.query ? html`<div class="hint" aria-hidden="true">${t.searchHint}</div>` : nothing}
    </div>`;
  }

  private _kpiTiles(k: Kpis, f: KpiFilter | null): TemplateResult[] {
    const t = this._t;
    const tiles: { id: KpiFilter; tone: string; path: string; title: string; value: string; sub: string }[] = [];
    tiles.push({
      id: "ha",
      tone: k.ha.state === "ok" ? "success" : k.ha.state === "failing" ? "error" : "neutral",
      path: ICONS.ha,
      title: t.kpiHa,
      value: k.ha.state === "ok" ? t.kpiHaOk : k.ha.state === "failing" ? t.kpiHaDown : k.ha.state === "unknown" ? t.status.unknown! : t.kpiHaNone,
      sub: t.kpiHaSub,
    });
    if (k.health.total) {
      const d = k.health.worst ? this._base?.details.get(k.health.worst.key) : null;
      tiles.push({
        id: "health",
        tone: k.health.failing ? "error" : "success",
        path: k.health.worst ? WATCH_ICONS[watchIconKey((k.health.worst as Extract<Item, { kind: "watches" }>).w)] : WATCH_ICONS.generic,
        title: t.kpiHealth,
        value: k.health.failing ? t.problems(k.health.failing) : t.kpiHealthOk(k.health.ok, k.health.total),
        sub: d ? detailSummary(d, t) : k.health.worst ? k.health.worst.name : t.watchesN(k.health.total),
      });
    }
    if (k.monitors.total) {
      const m = k.monitors;
      tiles.push({
        id: "monitors",
        tone: m.down ? "error" : m.warn ? "warning" : "success",
        path: ICONS.pulse,
        title: t.kpiMonitors,
        value: m.down ? t.kpiDown(m.down) : t.kpiUp(m.up),
        sub: [m.down ? t.kpiUp(m.up) : null, m.warn ? t.needAttention(m.warn) : null, m.paused ? t.paused(m.paused) : null].filter(Boolean).join(" · ") || t.monitorsN(m.total),
      });
    }
    if (k.hosts.total) {
      tiles.push({
        id: "hosts",
        tone: k.hosts.offline ? "error" : "success",
        path: ICONS.server,
        title: t.kpiServers,
        value: k.hosts.offline ? `${k.hosts.offline} ${t.hostStatus.down!.toLowerCase()}` : t.kpiOnline(k.hosts.online),
        sub: t.hostsN(k.hosts.total),
      });
    }
    tiles.push({
      id: "incidents",
      tone: k.incidents.open === 0 ? "success" : k.incidents.acked >= k.incidents.open ? "warning" : "error",
      path: ICONS.incident,
      title: t.kpiIncidents,
      value: k.incidents.open ? String(k.incidents.open) : t.kpiNone,
      sub: k.incidents.open ? (k.incidents.acked ? `${t.acknowledged}: ${k.incidents.acked}` : t.acknowledge) : t.allClearTitle,
    });
    if (k.expiring) {
      tiles.push({
        id: "expiring",
        tone: expiryTone(k.expiring.days),
        path: k.expiring.kind === "domain" ? ICONS.domain : ICONS.cert,
        title: t.kpiExpiring,
        value: k.expiring.days < 0 ? t.expiredAgo(-k.expiring.days) : t.daysLeft(k.expiring.days),
        sub: t.kpiExpiringSub(k.expiring.name),
      });
    }
    return tiles.map(
      (x) => html`<button class="kpi tone-${x.tone} ${f === x.id ? "on" : ""}" aria-pressed=${f === x.id ? "true" : "false"} @click=${() => this._setFilter(x.id)}>
        <span class="k-top"><span class="k-icon">${icon(x.path)}</span><span class="k-title">${x.title}</span></span>
        <span class="k-value">${x.value}</span>
        <span class="k-sub">${x.sub}</span>
      </button>`,
    );
  }

  private _statusWord(i: Item): string {
    const t = this._t;
    if (i.kind === "watches") {
      const d = this._base?.details.get(i.key);
      return i.watchState === "failing" && d ? detailSummary(d, t) : (t.watchState[i.watchState] ?? i.watchState);
    }
    if (i.kind === "hosts") return t.hostStatus[i.status] ?? i.status;
    return t.status[i.status] ?? i.status;
  }

  /* ----- needs attention ----- */

  private _attention(b: Base): TemplateResult {
    const t = this._t;
    const rows = b.items
      .filter((i) => (needsAttention(i) || !!itemIncident(i)) && this._visible(i))
      .sort((a, c) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[c.severity] || a.name.localeCompare(c.name));
    const count = rows.length;
    // The first problem with a device list opens by itself when only a few things need attention.
    const firstExpandable = rows.find((r) => r.kind === "watches" && (this._base?.details.get(r.key)?.items.length ?? 0) > 0);
    return html`<section class="panel" aria-labelledby="wf-att">
      ${this._head(ICONS.warning, t.needsAttention, count ? html`<span class="count tone-${rows.some((r) => r.severity === "problem") ? "error" : "warning"}">${count}</span>` : nothing, count ? "error" : "success")}
      ${count
        ? html`<ul class="att">${rows.map((i) => this._attRow(i, count <= 4 && i === firstExpandable))}</ul>`
        : html`<div class="empty small tone-success"><span class="status-icon">${icon(ICONS.ok)}</span><div><div class="et">${this._vis?.active ? t.noMatches : t.allClearTitle}</div>${this._vis?.active ? nothing : html`<div class="eb">${t.allClearBody}</div>`}</div></div>`}
    </section>`;
  }

  private _attRow(i: Item, autoOpen = false): TemplateResult {
    const t = this._t;
    const tone = severityTone(i.severity === "ok" || i.severity === "neutral" ? "warning" : i.severity);
    const inc = itemIncident(i);
    const d = i.kind === "watches" ? this._base?.details.get(i.key) : null;
    const open = autoOpen ? !this._shut.has(i.key) : this._open.has(i.key);
    let summary = "";
    let sinceMs: number | null = null;
    let path: string;
    if (i.kind === "watches") {
      path = WATCH_ICONS[watchIconKey(i.w)];
      summary = d ? detailSummary(d, t) : (i.w.reason ?? t.watchState[i.watchState] ?? "");
      sinceMs = d?.items.reduce<number | null>((m, x) => (x.sinceMs !== null && (m === null || x.sinceMs < m) ? x.sinceMs : m), null) ?? toMillis(inc?.started_at ?? null);
    } else if (i.kind === "hosts") {
      path = ICONS.server;
      summary = i.hottest ? `${i.hottest.what === "cpu" ? t.cpu : i.hottest.what === "ram" ? t.ram : t.disk} ${formatPercent(i.hottest.pct, this._numLoc, this._lang)}` : (t.hostStatus[i.status] ?? i.status);
      sinceMs = i.status === "down" ? toMillis(i.h.last_seen_at ?? null) : null;
    } else {
      path = i.severity === "ok" ? monitorTypeIcon(i.m.type) : severityIcon(i.severity, i.status);
      const ssl = i.sslWarn && typeof i.m.ssl_days_left === "number" ? t.sslDays(i.m.ssl_days_left) : null;
      summary = [t.status[i.status] ?? i.status, ssl, prettyTarget(i.m.target, i.m.type)].filter(Boolean).join(" · ");
      sinceMs = toMillis(inc?.started_at ?? null);
    }
    const since = sinceLabel(sinceMs, this._now, t, this._lang, this._h12);
    const admin = !!this._hass?.user?.is_admin;
    const url = safeUrl(i.url);
    const expandable = !!d && d.items.length > 0;
    return html`<li class="att-row tone-${tone}">
      <div class="att-main">
        <button class="att-hit" @click=${() => (expandable ? this._toggle(autoOpen ? "_shut" : "_open", i.key) : this._detail(i))} aria-expanded=${expandable ? (open ? "true" : "false") : nothing}>
          <span class="status-icon">${icon(path)}</span>
          <span class="att-text">
            <span class="att-name">${this._name(i.name, this._vis?.q)}</span>
            <span class="att-sum">${summary}</span>
          </span>
          ${since ? html`<span class="since" title=${sinceMs ? (absoluteTime(sinceMs, this._hass?.locale) ?? "") : ""}>${since}</span>` : nothing}
          ${expandable ? icon(open ? ICONS.chevronUp : ICONS.chevronDown, "icon chev") : nothing}
        </button>
        <div class="att-actions">
          ${inc
            ? inc.acknowledged
              ? html`<span class="chip tone-success" title=${inc.title ?? ""}>${icon(ICONS.check)}${t.acknowledged}</span>`
              : admin
                ? html`<button class="btn sm" ?disabled=${this._busy === String(inc.id)} @click=${(e: Event) => this._ack(e, i)} aria-label=${`${t.acknowledge}: ${i.name}`}>${this._busy === String(inc.id) ? t.acknowledging : t.acknowledge}</button>`
                : html`<span class="chip tone-error">${icon(ICONS.incident)}${t.incident}</span>`
            : nothing}
          <button class="icon-btn" @click=${() => this._detail(i)} title=${t.details} aria-label=${`${t.details}: ${i.name}`}>${icon(ICONS.chevronRight)}</button>
          ${url ? html`<a class="icon-btn" href=${url} target="_blank" rel="noopener noreferrer" title=${t.openInWatchfor} aria-label=${`${t.openInWatchfor}: ${i.name}`}>${icon(ICONS.open)}</a>` : nothing}
        </div>
      </div>
      ${open && d
        ? html`<ul class="dev-list">${this._devices(d.items).map(
            (x) => html`<li>
              ${icon(x.kind === "battery" ? ICONS.battery : ICONS.devices)}
              ${x.entityId
                ? html`<button class="link" @click=${() => fire(this, "hass-more-info", { entityId: x.entityId })}>${this._name(x.name, this._vis?.q)}</button>`
                : html`<span class="dn">${this._name(x.name, this._vis?.q)}</span>`}
              <span class="ds">${x.value ?? sinceLabel(x.sinceMs, this._now, t, this._lang, this._h12) ?? ""}</span>
            </li>`,
          )}${d.partial ? html`<li class="more-note">${t.moreItems(d.total - d.items.length)}</li>` : nothing}</ul>`
        : nothing}
    </li>`;
  }

  /** While searching, a device list shows just the matching devices (if any match). */
  private _devices<T extends { name: string }>(items: T[]): T[] {
    const words = this._vis?.q.words ?? [];
    if (!words.length) return items;
    const hit = items.filter((x) => words.every((w) => x.name.toLowerCase().includes(w)));
    return hit.length ? hit : items;
  }

  /* ----- home health ----- */

  private _watches(b: Base): TemplateResult {
    const t = this._t;
    const watches = b.items
      .filter((i): i is Extract<Item, { kind: "watches" }> => i.kind === "watches" && this._visible(i))
      .sort((a, c) => {
        const r = (i: Extract<Item, { kind: "watches" }>) => (i.watchState === "failing" ? 0 : watchIconKey(i.w) === "ha" ? 1 : i.watchState === "unknown" ? 3 : 2);
        return r(a) - r(c) || a.name.localeCompare(c.name);
      });
    const all = b.items.filter((i) => i.kind === "watches");
    const ok = all.filter((i) => i.kind === "watches" && i.watchState === "ok").length;
    if (!all.length) return html``;
    return html`<section class="panel">
      ${this._head(ICONS.home, t.homeHealth, html`<span class="ph-meta">${t.kpiHealthOk(ok, all.length)}</span>`)}
      ${watches.length
        ? html`<ul class="wgrid">${watches.map((i) => {
            const tone = i.watchState === "failing" ? "error" : itemIncident(i) ? "warning" : i.watchState === "ok" ? "success" : "neutral";
            const d = b.details.get(i.key);
            const state = i.watchState === "failing" ? (d ? detailSummary(d, t) : t.watchState.failing) : (t.watchState[i.watchState] ?? i.watchState);
            return html`<li><button class="wtile tone-${tone}" @click=${() => this._detail(i)}>
              <span class="status-icon">${icon(WATCH_ICONS[watchIconKey(i.w)])}</span>
              <span class="wt"><span class="wn">${this._name(i.name, this._vis?.q)}</span><span class="ws">${state}</span></span>
            </button></li>`;
          })}</ul>`
        : html`<div class="empty small"><div class="eb">${t.noMatches}</div></div>`}
    </section>`;
  }

  /* ----- monitors ----- */

  private _monitors(b: Base): TemplateResult {
    const t = this._t;
    const monitors = b.items.filter((i): i is MonitorItem => i.kind === "monitors");
    const visible = monitors.filter((i) => this._visible(i));
    const groups = new Map<GroupId, MonitorItem[]>();
    for (const m of visible) {
      const g = monitorGroup(m.m.type);
      let list = groups.get(g);
      if (!list) groups.set(g, (list = []));
      list.push(m);
    }
    const pins = this._pins.filter((id) => monitors.some((m) => m.id === id && this._visible(m)));
    const up = monitors.filter((m) => m.severity === "ok").length;
    return html`<section class="panel">
      ${this._head(ICONS.pulse, t.kpiMonitors, html`<span class="ph-meta">${this._vis?.active ? t.matchesN(visible.length) : `${t.kpiUp(up)} · ${t.monitorsN(monitors.length)}`}</span>`)}
      ${pins.length ? html`<div class="pins" role="group" aria-label=${t.pinned} data-pins=${pins.join(",")}></div>` : nothing}
      ${visible.length
        ? GROUP_ORDER.filter((g) => groups.has(g)).map((g) => this._group(g, groups.get(g)!))
        : html`<div class="empty small"><div class="eb">${this._vis?.active ? t.noMatches : t.noItemsBody}</div></div>`}
    </section>`;
  }

  private _group(g: GroupId, list: MonitorItem[]): TemplateResult {
    const t = this._t;
    list.sort((a, c) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[c.severity] || a.name.localeCompare(c.name, undefined, { numeric: true }));
    const issues = list.filter((m) => needsAttention(m)).length;
    const open = this._groupsOpen.has(g) || this._vis?.active;
    const shown = open ? list : list.slice(0, Math.max(GROUP_PAGE, issues));
    return html`<div class="group">
      <h3 class="gh">${icon(GROUP_ICONS[g])}<span>${t.group[g]}</span><span class="gc">${list.length}</span>
        <span class="gs tone-${issues ? "error" : "success"}">${issues ? t.groupIssues(issues) : t.groupAllUp(list.length)}</span></h3>
      <ul class="mgrid">${shown.map((m) => this._tile(m))}</ul>
      ${list.length > shown.length || (this._groupsOpen.has(g) && list.length > GROUP_PAGE)
        ? html`<button class="btn outline sm more" @click=${() => this._toggle("_groupsOpen", g)}>${this._groupsOpen.has(g) ? t.showLess : t.showAll(list.length)}</button>`
        : nothing}
    </div>`;
  }

  private _tile(i: MonitorItem): TemplateResult {
    const t = this._t;
    const m = i.m;
    const tone = severityTone(i.severity);
    const att = needsAttention(i);
    let meta = "";
    if (i.status === "down" || i.status === "degraded") {
      const inc = itemIncident(i);
      meta = [t.status[i.status], inc?.started_at ? compactDuration(inc.started_at, this._now) : null].filter(Boolean).join(" · ");
    } else if (i.status === "paused" || m.maintenance) meta = m.maintenance ? t.maintenance : t.status.paused!;
    else if (i.status === "pending" || i.status === "unknown") meta = t.status[i.status] ?? "";
    else
      meta = [hasResponseTime(m) ? formatResponseTime(m.response_time_ms, this._numLoc) : null, formatUptime(m.uptime_pct_30d, this._numLoc, this._lang)]
        .filter(Boolean)
        .join(" · ");
    const badges: TemplateResult[] = [];
    // Certificate / domain monitors: the days left *are* the headline number.
    const certDays = monitorGroup(m.type) === "certs" ? (typeof m.ssl_days_left === "number" ? m.ssl_days_left : typeof m.domain_days_left === "number" ? m.domain_days_left : null) : null;
    if (certDays !== null && (i.status === "up" || i.status === "degraded")) {
      meta = certDays < 0 ? t.expiredAgo(-certDays) : t.daysLeft(certDays);
      if (certDays < EXPIRING_DAYS) badges.push(html`<span class="badge tone-${expiryTone(certDays)}">${t.daysShort(certDays)}</span>`);
    } else if (typeof m.ssl_days_left === "number" && m.ssl_days_left < EXPIRING_DAYS)
      badges.push(html`<span class="badge tone-${expiryTone(m.ssl_days_left)}" title=${t.certificate}>SSL ${t.daysShort(m.ssl_days_left)}</span>`);
    if (certDays === null && typeof m.domain_days_left === "number" && m.domain_days_left < EXPIRING_DAYS)
      badges.push(html`<span class="badge tone-${expiryTone(m.domain_days_left)}" title=${t.domain}>${t.domain} ${t.daysShort(m.domain_days_left)}</span>`);
    const inc = itemIncident(i);
    if (inc) badges.push(html`<span class="badge tone-${inc.acknowledged ? "success" : "error"}" title=${inc.title ?? t.incident}>${icon(ICONS.incident)}</span>`);
    const hovered = this._hover === i.key;
    return html`<li>
      <button class="mtile tone-${tone} ${att ? "att" : ""}" title=${i.name} @click=${() => this._detail(i)}
        @mouseenter=${() => this._hoverIn(i)} @mouseleave=${this._hoverOut} @focus=${() => this._hoverIn(i)}>
        <span class="dot" aria-hidden="true"></span>
        <span class="mt-main">
          <span class="mt-name">${this._name(i.name, this._vis?.q)}<span class="visually-hidden">, ${t.status[i.status] ?? i.status}</span></span>
          <span class="mt-meta">${meta}</span>
        </span>
        <span class="mt-side">${badges}${icon(monitorTypeIcon(m.type), "icon ti")}</span>
        ${hovered && hasResponseTime(m) && i.status !== "paused"
          ? html`<watchfor-spark class="mt-spark" fluid .hass=${this._hass} .monitorId=${i.id} .entryId=${i.entryId} .width=${160} .height=${22} .label=${t.responseTime}></watchfor-spark>`
          : nothing}
      </button>
    </li>`;
  }

  private _hoverIn(i: Item): void {
    if (this._hover === i.key) return;
    if (this._hoverTimer !== undefined) clearTimeout(this._hoverTimer);
    this._hoverTimer = setTimeout(() => {
      this._hoverTimer = undefined;
      this._hover = i.key;
    }, HOVER_MS);
  }

  private _hoverOut = (): void => {
    if (this._hoverTimer !== undefined) clearTimeout(this._hoverTimer);
    this._hoverTimer = undefined;
  };

  /* ----- servers ----- */

  private _hosts(b: Base): TemplateResult {
    const t = this._t;
    const hosts = b.items.filter((i): i is Extract<Item, { kind: "hosts" }> => i.kind === "hosts");
    if (!hosts.length) return html``;
    const visible = hosts.filter((i) => this._visible(i)).sort((a, c) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[c.severity] || a.name.localeCompare(c.name));
    return html`<section class="panel">
      ${this._head(ICONS.server, t.kpiServers, html`<span class="ph-meta">${t.hostsN(hosts.length)}</span>`)}
      ${visible.length
        ? html`<ul class="hlist">${visible.map((i) => {
            const seen = relativeTime(i.h.last_seen_at, this._now, t);
            return html`<li><button class="hrow tone-${severityTone(i.severity)}" @click=${() => this._detail(i)}>
              <span class="status-icon">${icon(i.severity === "ok" ? ICONS.server : severityIcon(i.severity, i.status))}</span>
              <span class="h-text"><span class="h-name">${this._name(i.name, this._vis?.q)}</span>
                <span class="h-sub">${t.hostStatus[i.status] ?? i.status}${seen ? ` · ${t.lastSeen(seen)}` : ""}</span></span>
              <span class="h-bars">${(
                [
                  [t.cpu, i.h.cpu_pct],
                  [t.ram, i.h.mem_pct],
                  [t.disk, i.h.disk_pct],
                ] as const
              )
                .filter(([, v]) => typeof v === "number")
                .map(([k, v]) => {
                  const pct = Math.min(100, Math.max(0, v as number));
                  return html`<span class="hb ${pct >= 95 ? "err" : pct >= RESOURCE_WARN_PCT ? "warn" : ""}"><span class="hb-l">${k} <b>${formatPercent(pct, this._numLoc, this._lang)}</b></span><span class="hb-t"><span style="width:${pct}%"></span></span></span>`;
                })}</span>
            </button></li>`;
          })}</ul>`
        : html`<div class="empty small"><div class="eb">${t.noMatches}</div></div>`}
    </section>`;
  }

  /* ----- certificates & domains ----- */

  private _certificates(b: Base): TemplateResult {
    const t = this._t;
    const limit = this._config?.limit ?? 0;
    const keys = this._vis?.keys;
    const visIds = keys ? new Set(b.items.filter((i) => i.kind === "monitors" && keys.has(i.key)).map((i) => i.id)) : null;
    const all = b.expiries.filter((e) => !visIds || (!!e.monitorId && visIds.has(e.monitorId)));
    const list = limit > 0 ? all.slice(0, limit) : all;
    const path = this._config?.view_all_path;
    return html`<section class="panel">
      ${this._head(ICONS.cert, t.certsTitle, html`<span class="ph-meta">${all.length || ""}</span>`)}
      ${list.length
        ? html`<ul class="certs" role="list">${list.map((e) => this._certRow(e, b))}</ul>`
        : html`<div class="empty small"><div class="eb">${t.noExpiries}</div></div>`}
      ${limit > 0 && all.length > limit && path
        ? html`<a class="btn outline sm more" href=${viewHref(path)} @click=${(ev: Event) => this._navigate(ev, viewHref(path))}>${t.viewAll} (${all.length})</a>`
        : nothing}
    </section>`;
  }

  private _certRow(e: Expiry, b: Base): TemplateResult {
    const t = this._t;
    const tone = expiryTone(e.days);
    const item = b.items.find((i) => i.kind === "monitors" && i.id === e.monitorId);
    const date = e.expiresAt ? shortDate(e.expiresAt.slice(0, 10), this._lang) : null;
    const content = html`<span class="c-icon tone-${tone}">${icon(e.kind === "domain" ? ICONS.domain : ICONS.cert)}</span>
      <span class="c-text"><span class="c-name">${this._name(e.name, this._vis?.q)}</span>
        <span class="c-sub">${[e.kind === "domain" ? t.domain : t.certificate, prettyTarget(e.target)].filter(Boolean).join(" · ")}</span></span>
      ${date ? html`<span class="c-date">${t.expires} ${date}</span>` : nothing}
      <span class="badge tone-${tone}">${e.days < 0 ? t.expiredAgo(-e.days) : t.daysLeft(e.days)}</span>`;
    return html`<li>${item
      ? html`<button class="crow" @click=${() => this._detail(item)}>${content}</button>`
      : html`<div class="crow">${content}</div>`}</li>`;
  }

  private _navigate(ev: Event, path: string): void {
    ev.preventDefault();
    window.history.pushState(null, "", path);
    fire(window, "location-changed", { replace: false });
  }
}

/** "certificates" → the sibling view of the current dashboard ("/dashboard-watchfor/certificates"). */
function viewHref(path: string): string {
  if (path.startsWith("/")) return path;
  return window.location.pathname.replace(/\/[^/]*$/, `/${path}`);
}
