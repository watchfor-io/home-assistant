/* custom:watchfor-status-card — the main WatchFor overview card. */

import { LitElement, html, nothing, type PropertyValues, type TemplateResult } from "lit";
import { normalizeStatusConfig, STATUS_CARD_TYPE, type NormalizedStatusConfig } from "./config";
import { statusSource, type SourceSnapshot } from "./data";
import { fitPlaceholder, shortPlaceholder } from "./fit-placeholder";
import {
  absoluteTime,
  checkTime,
  clockTime,
  compactDuration,
  formatPercent,
  formatUptime,
  noteTimeZones,
  numberLocale,
  prettyTarget,
  profileTimes,
  relativeTime,
  toMillis,
} from "./format";
import { heldLine } from "./cant-check";
import { missedDeadline, missedLine } from "./deadline";
import { watchNames } from "./item-phrase";
import { glueText } from "./nbsp";
import { okMark } from "./status-words";
import { cantCheckStrings } from "./cant-check-i18n";
import { ensureHaForm, fire, hassSignature, languageOf, moreInfo, openUrl, safeUrl, toast } from "./ha";
import { zigbeeHeldState } from "./zigbee-held";
import { strings, type Strings } from "./i18n";
import { icon, ICONS, logomark, monitorTypeIcon, severityIcon } from "./icons";
import {
  applyStatusFilter,
  buildSection,
  collectItems,
  hasResponseTime,
  itemIncident,
  newestUpdate,
  RESOURCE_WARN_PCT,
  severityTone,
  sortItems,
  summarize,
  unwatchedLabel,
  waitingLabel,
  type HostItem,
  type Item,
  type MonitorItem,
  type SectionUi,
  type SectionView,
  type Summary,
  type WatchItem,
} from "./model";
import { goneStrings } from "./gone-i18n";
import { accessNoteFor, changesWatchfor } from "./access";
import { watchChecking } from "./overview";
import { watchDetails, type WatchDetails } from "./groups";
import { watchStateWord } from "./pending";
import { buildIndex, highlightRanges, matchingItemKeys, parseQuery, type Query } from "./search";
import { baseStyles, statusCardStyles } from "./styles";
import type { HomeAssistant, ShowKind, StatusCardConfig } from "./types";
import { heldWordFor } from "./watch-names";

const TICK_MS = 30_000;
const STALE_MS = 10 * 60_000;

interface View {
  summary: Summary;
  sections: SectionView[];
  scopeCount: number;
  filteredCount: number;
  orgName: string | null;
  orgUrl: string | null;
  updatedAt: string | number | null;
  unavailable: boolean;
  truncated: { shown: number; total: number } | null;
  /** 0.7: why Acknowledge is missing (a limited connection), when an incident shown would have it. */
  accessNote: string | null;
}

const DEFAULT_UI: SectionUi = { expanded: false, healthyShown: 0, attentionShown: 0 };

export class WatchforStatusCard extends LitElement {
  static override properties = {
    _config: { state: true },
    _snap: { state: true },
    _now: { state: true },
    _ui: { state: true },
    _query: { state: true },
    _busy: { state: true },
    _sig: { state: true },
  };

  declare _config: NormalizedStatusConfig | undefined;
  declare _snap: SourceSnapshot;
  declare _now: number;
  declare _ui: Partial<Record<ShowKind, SectionUi>>;
  declare _query: string;
  declare _busy: ReadonlySet<string>;
  declare _sig: string;

  private _hass: HomeAssistant | undefined;
  private _rawConfig: StatusCardConfig | undefined;
  private _unsub: (() => void) | undefined;
  private _tick: ReturnType<typeof setInterval> | undefined;
  private _view: View | undefined;
  private _t: Strings = strings("en");
  private _ackedLocal = new Set<string>();
  private _q: Query = parseQuery("");
  private readonly _onVisibility = () => this._syncTicker();
  /** HA sets this on the card-picker preview. */
  preview = false;

  constructor() {
    super();
    this._snap = { status: "loading", receivedAt: 0 };
    this._now = Date.now();
    this._ui = {};
    this._query = "";
    this._busy = new Set();
    this._sig = "";
  }

  static override styles = [baseStyles, statusCardStyles];

  /* ---------------- HA card API ---------------- */

  static async getConfigElement(): Promise<HTMLElement> {
    await ensureHaForm();
    return document.createElement(`${STATUS_CARD_TYPE}-editor`);
  }

  static getStubConfig(): Partial<StatusCardConfig> {
    return { title: "WatchFor", show: ["monitors", "hosts", "watches"] };
  }

  setConfig(config: StatusCardConfig): void {
    this._config = normalizeStatusConfig(config);
    this._rawConfig = config;
  }

  getCardSize(): number {
    const rows = this._view ? this._view.sections.reduce((n, s) => n + s.rows.length + (s.folded.total ? 1 : 0), 0) : 3;
    const header = this._config?.showHeader === false ? 0 : 3;
    const perRow = this._config?.layout === "grid" ? 0.6 : this._config?.layout === "compact" ? 0.7 : 1;
    return Math.max(2, Math.min(30, Math.ceil(header + rows * perRow)));
  }

  getGridOptions() {
    return { columns: 12, rows: "auto" as const, min_columns: 6, min_rows: 2 };
  }

  set hass(hass: HomeAssistant | undefined) {
    const first = !this._hass && !!hass;
    this._hass = hass;
    // Re-render only when something we display from `hass` changed (HA replaces it on every state change).
    const sig = hassSignature(hass);
    if (sig !== this._sig) {
      this._sig = sig;
      noteTimeZones(hass);
      this._t = strings(languageOf(hass));
    }
    if (first && this.isConnected) this._attach();
  }

  get hass(): HomeAssistant | undefined {
    return this._hass;
  }

  /* ---------------- lifecycle ---------------- */

  /** True inside HA's card picker: keep the live preview short. */
  private _inPicker = false;

  override connectedCallback(): void {
    super.connectedCallback();
    const host = (this.getRootNode() as ShadowRoot).host as Element | undefined;
    this._inPicker = !!this.parentElement?.classList.contains("preview") && host?.localName === "hui-card-picker";
    if (this._hass) this._attach();
    document.addEventListener("visibilitychange", this._onVisibility);
    this._syncTicker();
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._detach();
    document.removeEventListener("visibilitychange", this._onVisibility);
    this._stopTicker();
  }

  private _attach(): void {
    if (this._unsub || !this._hass) return;
    this._unsub = statusSource(this._hass).add((snap) => {
      this._snap = snap;
    });
  }

  private _detach(): void {
    this._unsub?.();
    this._unsub = undefined;
  }

  private _syncTicker(): void {
    if (this.isConnected && document.visibilityState !== "hidden") {
      if (this._tick === undefined) {
        this._now = Date.now();
        this._tick = setInterval(() => {
          this._now = Date.now();
        }, TICK_MS);
      }
    } else {
      this._stopTicker();
    }
  }

  private _stopTicker(): void {
    if (this._tick !== undefined) clearInterval(this._tick);
    this._tick = undefined;
  }

  protected override willUpdate(changed: PropertyValues): void {
    if (changed.has("_config") || changed.has("_snap") || changed.has("_ui") || changed.has("_sig") || changed.has("_query")) {
      this._view = this._computeView();
    }
  }

  protected override updated(changed: PropertyValues): void {
    if (changed.has("_snap") && this._config?.showSparklines) {
      // Let visible sparklines refresh their (cached, 5-min) history after a data push.
      for (const el of this.renderRoot.querySelectorAll("watchfor-spark")) (el as unknown as { poke(): void }).poke();
    }
  }

  /* ---------------- view model ---------------- */

  private get _lang(): string {
    return languageOf(this._hass);
  }

  private get _numLocale(): string | undefined {
    return numberLocale(this._hass?.locale, this._lang);
  }

  private _computeView(): View | undefined {
    const c = this._config;
    if (!c) return undefined;
    const data = this._snap.data;
    // Optimistic acknowledgements: hide our local flag once the server reports it (or the incident is gone).
    if (this._ackedLocal.size && data) {
      const open = new Set<string>();
      for (const e of data.entries ?? []) {
        for (const m of e.monitors ?? []) if (m?.open_incident && !m.open_incident.acknowledged) open.add(String(m.open_incident.id));
        // 0.7: a home watch's incidents are on the home's monitor (the list has every open one).
        for (const x of e.incidents ?? []) if (x && !x.acknowledged) open.add(String(x.id));
      }
      for (const id of [...this._ackedLocal]) if (!open.has(id)) this._ackedLocal.delete(id);
    }
    const scope = collectItems(data, {
      entryId: c.entryId,
      show: c.show,
      tags: c.tags,
      monitorTypes: c.monitorTypes,
      statusFilter: "all",
      language: this._lang,
    });
    let filtered = applyStatusFilter(scope, c.statusFilter);
    this._q = parseQuery(this._query);
    if (!this._q.empty) {
      const now = Date.now();
      const details = new Map<string, WatchDetails | null>();
      for (const i of scope) if (i.kind === "watches") details.set(i.key, watchDetails(i.w, now));
      const keys = matchingItemKeys(buildIndex(scope, details, (g) => this._t.group[g] ?? g), this._q);
      if (keys) filtered = filtered.filter((i) => keys.has(i.key));
    }
    const summary = summarize(
      scope,
      data,
      {
        entryId: c.entryId,
        tagsOrTypesFiltered: c.tags.length > 0 || c.monitorTypes.length > 0,
        held: (i) => this._held(i, true),
        // QA 0.7.1: one rule during the start hold, as the panel: grey "Checking", never a green "All good".
        checking: (i) => watchChecking(i, Date.now()),
      },
      this._t,
      this._numLocale,
      this._lang,
    );
    const sections: SectionView[] = [];
    for (const kind of c.show) {
      const items = filtered.filter((i) => i.kind === kind);
      if (!items.length) continue;
      const sorted = sortItems(items, c.sort, this._lang);
      sections.push(buildSection(kind, sorted, c.maxRows, this._ui[kind] ?? DEFAULT_UI, c.sort));
    }
    const entries = (data?.entries ?? []).filter((e) => !c.entryId || e.entry_id === c.entryId);
    const org = entries.length === 1 ? entries[0]?.organization : undefined;
    let shownSum = 0;
    let totalSum = 0;
    for (const e of entries) {
      const shown = e.monitors?.length ?? 0;
      if (e.monitors_truncated && typeof e.monitors_total === "number" && e.monitors_total > shown) {
        shownSum += shown;
        totalSum += e.monitors_total;
      }
    }
    const truncated: View["truncated"] = totalSum ? { shown: shownSum, total: totalSum } : null;
    const admin = !!this._hass?.user?.is_admin;
    const unacked = admin ? filtered.find((i) => { const inc = itemIncident(i); return !!inc && !inc.acknowledged && !changesWatchfor(entries, i.entryId); }) : undefined;
    return {
      accessNote: unacked ? accessNoteFor(entries, unacked.entryId, goneStrings(this._lang)) : null,
      summary,
      sections,
      unavailable: entries.some((e) => e.available === false),
      truncated: c.show.includes("monitors") && c.statusFilter === "all" ? truncated : null,
      scopeCount: scope.length,
      filteredCount: filtered.length,
      orgName: entries.length === 1 ? org?.name || null : null,
      orgUrl: safeUrl(org?.dashboard_url ?? (entries.length ? entries[0]?.organization?.dashboard_url : null)),
      updatedAt: newestUpdate(data, c.entryId),
    };
  }

  /* ---------------- actions ---------------- */

  private _activate(item: Item): void {
    const tap = this._config?.tap ?? "more-info";
    if (tap === "none") return;
    const url = safeUrl(item.url);
    if (tap === "more-info" && item.entityId) moreInfo(this, item.entityId);
    else if (url) openUrl(url);
    else if (item.entityId) moreInfo(this, item.entityId);
  }

  private _isActionable(item: Item): boolean {
    const tap = this._config?.tap ?? "more-info";
    return tap !== "none" && (!!item.entityId || !!safeUrl(item.url));
  }

  private async _acknowledge(ev: Event, item: Item): Promise<void> {
    ev.stopPropagation();
    const inc = itemIncident(item);
    if (!inc || !this._hass) return;
    const id = String(inc.id);
    if (this._busy.has(id)) return;
    this._busy = new Set([...this._busy, id]);
    try {
      await this._hass.callService("watchfor", "acknowledge_incident", { incident_id: inc.id, config_entry_id: item.entryId });
      this._ackedLocal.add(id);
      toast(this, this._t.ackDone);
    } catch (err) {
      const msg = err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err);
      toast(this, this._t.ackFailed(msg));
    } finally {
      const next = new Set(this._busy);
      next.delete(id);
      this._busy = next;
    }
  }

  private _setUi(kind: ShowKind, patch: Partial<SectionUi>): void {
    this._ui = { ...this._ui, [kind]: { ...(this._ui[kind] ?? DEFAULT_UI), ...patch } };
  }

  private _toggleFold(kind: ShowKind): void {
    const cur = this._ui[kind] ?? DEFAULT_UI;
    this._setUi(kind, { expanded: !cur.expanded, healthyShown: 0 });
  }

  private _showMore(section: SectionView): void {
    const cur = this._ui[section.kind] ?? DEFAULT_UI;
    if (section.remainingKind === "attention") this._setUi(section.kind, { attentionShown: Math.max(cur.attentionShown, 50) + 50 });
    else this._setUi(section.kind, { healthyShown: Math.max(cur.healthyShown, 50) + 50 });
  }

  /* ---------------- render ---------------- */

  protected override render(): TemplateResult | typeof nothing {
    const c = this._config;
    if (!c) return nothing;
    const t = this._t;
    const snap = this._snap;
    const title = c.title === null ? "WatchFor" : c.title;
    let body: TemplateResult;
    let header: TemplateResult | typeof nothing = nothing;
    let titleOnly = false;
    if (snap.status === "not_set_up") {
      body = this._renderNotSetUp();
    } else if (!snap.data && snap.status === "error") {
      titleOnly = true;
      body = this._renderStateBlock("error", ICONS.problem, t.loadError, `${snap.error ?? ""} ${t.retrying}`.trim());
    } else if (!snap.data) {
      body = this._renderLoading();
    } else {
      header = c.showHeader ? this._renderHeader(title) : nothing;
      titleOnly = !c.showHeader;
      body = this._renderBody();
    }
    const showTitleOnly = titleOnly && !!title;
    return html`<ha-card role="region" aria-label=${title || "WatchFor"}>
      ${showTitleOnly ? html`<div class="header"><div class="title-row"><h2 class="title">${title}</h2></div></div>` : nothing}
      ${header}${c.showSearch && snap.data && snap.status !== "not_set_up" ? this._searchBox() : nothing}${body}
    </ha-card>`;
  }

  private _renderHeader(title: string): TemplateResult {
    const v = this._view;
    const t = this._t;
    if (!v) return html``;
    const s = v.summary;
    const updated = relativeTime(v.updatedAt, this._now, t);
    const updatedMs = toMillis(v.updatedAt);
    const stale = updatedMs !== null && this._now - updatedMs > STALE_MS;
    const sub = s.issues.length
      ? `${s.issues.join(" · ")}${s.moreIssues ? ` · ${t.andMore(s.moreIssues)}` : ""}`
      : s.detail;
    const meta = [v.orgName, updated ? t.updated(updated) : null].filter(Boolean).join(" · ");
    const tone = s.headline ? s.tone : "neutral";
    return html`<div class="header">
      ${title
        ? html`<div class="title-row">
            <h2 class="title">${title}</h2>
            ${v.orgUrl
              ? html`<a class="icon-btn brand" href=${v.orgUrl} target="_blank" rel="noopener noreferrer"
                  title=${t.openInWatchfor} aria-label=${t.openInWatchfor}>${logomark()}</a>`
              : nothing}
          </div>`
        : nothing}
      ${s.headline
        ? html`<div class="summary tone-${tone}">
            <span class="status-icon">${icon(tone === "error" ? ICONS.problem : tone === "warning" ? ICONS.warning : tone === "success" ? ICONS.ok : s.checking ? ICONS.pending : ICONS.paused)}</span>
            <div class="summary-text">
              <div class="headline" role="status" aria-live="polite">${s.headline}</div>
              ${sub ? html`<div class="subline">${sub}</div>` : nothing}
              ${meta ? html`<div class="meta" title=${absoluteTime(v.updatedAt, this._hass?.locale) ?? ""}>${meta}</div>` : nothing}
            </div>
          </div>`
        : nothing}
      ${v.unavailable
        ? html`<div class="stale" role="status">${icon(ICONS.warning)}<span>${t.unavailable}</span></div>`
        : stale && updated
          ? html`<div class="stale">${icon(ICONS.warning)}<span>${t.stale(updated)}</span></div>`
          : nothing}
      ${v.accessNote ? html`<div class="access-note" role="note">${icon(ICONS.lock)}<span>${v.accessNote}</span></div>` : nothing}
    </div>`;
  }

  private _renderBody(): TemplateResult {
    const c = this._config!;
    const v = this._view;
    const t = this._t;
    if (!v) return html``;
    if (v.scopeCount === 0) {
      const anyData = (this._snap.data?.entries ?? []).some(
        (e) => (e.monitors?.length ?? 0) + (e.hosts?.length ?? 0) + (e.watches?.length ?? 0) > 0,
      );
      if (anyData && c.tags.length) {
        return this._renderStateBlock("neutral", ICONS.puzzle, t.filteredEmptyTitle(c.tags.map((x) => `“${x}”`).join(", ")), t.filteredEmptyBody);
      }
      return this._renderStateBlock("neutral", ICONS.pulse, t.noItemsTitle, t.noItemsBody, v.orgUrl ? { label: t.openWatchfor, href: v.orgUrl } : undefined);
    }
    if (v.filteredCount === 0 && !this._q.empty) return this._renderStateBlock("neutral", ICONS.search, t.noMatches, "", undefined, true);
    if (v.filteredCount === 0) {
      if (c.statusFilter === "incidents") return this._renderStateBlock("success", ICONS.ok, t.noIncidentsTitle, "", undefined, true);
      return this._renderStateBlock("success", ICONS.ok, t.allClearTitle, t.allClearBody, undefined, true);
    }
    if (this._inPicker) {
      // Card picker preview: summary + the first three rows are enough to show what the card does.
      const first = v.sections[0];
      if (!first) return html``;
      const short: SectionView = { ...first, rows: first.rows.slice(0, 3), folded: { ok: 0, paused: 0, neutral: 0, waiting: [], unwatched: [], total: 0 }, remaining: 0 };
      return html`<div class="sections layout-${c.layout}">${this._renderSection(short, false)}</div>`;
    }
    const multi = v.sections.length > 1;
    return html`<div class="sections layout-${c.layout}">
      ${v.sections.map((s) => this._renderSection(s, multi))}
    </div>`;
  }

  private _searchBox(): TemplateResult {
    const t = this._t;
    return html`<div class="local-search">
      ${icon(ICONS.search, "icon s-icon")}
      <input type="search" aria-label=${t.searchLabel} ${fitPlaceholder(t.searchPlaceholder, shortPlaceholder(this._lang))} .value=${this._query} autocomplete="off" spellcheck="false"
        @input=${(e: Event) => (this._query = (e.target as HTMLInputElement).value)}
        @keydown=${(e: KeyboardEvent) => {
          if (e.key === "Escape" && this._query) {
            e.stopPropagation();
            this._query = "";
          }
        }} />
    </div>`;
  }

  private _hl(text: string): TemplateResult | string {
    if (!this._q.words.length) return text;
    const ranges = highlightRanges(text, this._q);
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

  private _sectionTitle(kind: ShowKind): string {
    const t = this._t;
    return kind === "monitors" ? t.sectionMonitors : kind === "hosts" ? t.sectionHosts : t.sectionWatches;
  }

  private _renderSection(s: SectionView, multi: boolean): TemplateResult {
    const c = this._config!;
    const title = this._sectionTitle(s.kind);
    const headingId = `wf-sec-${s.kind}`;
    // Plain map (not the keyed `repeat` directive): repeat retained one comment node per removed row
    // in our soak test (expand/collapse of 500 rows); rows here are cheap to re-bind.
    const rows =
      c.layout === "grid"
        ? html`<ul class="grid" role="list">${s.rows.map((i) => this._renderTile(i))}</ul>`
        : html`<ul role="list">${s.rows.map((i) => (c.layout === "compact" ? this._renderCompact(i) : this._renderRow(i)))}</ul>`;
    return html`<section class="section" aria-labelledby=${multi ? headingId : nothing} aria-label=${multi ? nothing : title}>
      ${multi ? html`<h3 class="section-title" id=${headingId}>${title} <span class="count">${s.total}</span></h3>` : nothing}
      ${rows}
      ${s.folded.total ? this._renderFold(s) : nothing}
      ${s.remaining
        ? html`<button class="btn outline more" @click=${() => this._showMore(s)}>${this._t.showMore(Math.min(50, s.remaining))}</button>`
        : nothing}
      ${s.kind === "monitors" && this._view?.truncated ? this._renderTruncated(this._view.truncated) : nothing}
    </section>`;
  }

  private _renderTruncated(tr: { shown: number; total: number }): TemplateResult {
    const url = this._view?.orgUrl;
    return html`<p class="note">${this._t.truncated(tr.shown, tr.total)}
      ${url ? html`<a href=${url} target="_blank" rel="noopener noreferrer">${this._t.openWatchfor}</a>` : nothing}</p>`;
  }

  private _renderFold(s: SectionView): TemplateResult {
    const t = this._t;
    const extra: string[] = [];
    if (s.folded.paused) extra.push(t.paused(s.folded.paused));
    if (s.folded.neutral) extra.push(t.pending(s.folded.neutral));
    if (s.folded.waiting.length) extra.push(waitingLabel(this._lang, s.folded.waiting));
    if (s.folded.unwatched.length) extra.push(unwatchedLabel(this._lang, s.folded.unwatched));
    // 0.7.1: "36 monitors up" when nothing is listed above it ("36 more up" said "more" than what?).
    const main = s.folded.ok
      ? s.rows.length
        ? t.moreUp(s.folded.ok, s.kind)
        : s.kind === "monitors"
          ? t.monitorsUp(s.folded.ok)
          : s.kind === "hosts"
            ? t.hostsOnline(s.folded.ok)
            : t.watchesOk(s.folded.ok)
      : "";
    const label = [main, ...extra].filter(Boolean);
    const compact = this._config?.layout === "compact";
    return html`<button class="fold tone-success" aria-expanded=${s.expanded ? "true" : "false"} @click=${() => this._toggleFold(s.kind)}>
      ${compact ? html`<span class="dot"></span>` : html`<span class="status-icon">${icon(ICONS.ok)}</span>`}
      <span class="label">${label[0] ?? ""}${label.length > 1 ? html`<span class="extra"> · ${label.slice(1).join(" · ")}</span>` : nothing}</span>
      <span class="action">${s.expanded ? t.hide : t.show}${icon(s.expanded ? ICONS.chevronUp : ICONS.chevronDown)}</span>
    </button>`;
  }

  /* ----- item pieces ----- */

  private _statusLabel(i: Item): string {
    const t = this._t;
    if (i.kind === "watches") return watchStateWord(i.w, i.watchState, t, goneStrings(t.lang), i.severity);
    if (i.kind === "hosts") return String(i.h.status).toLowerCase() === "stale" ? t.hostStale : (t.hostStatus[i.status] ?? i.status);
    if (i.m.maintenance) return i.status === "up" ? `${t.status.up} · ${t.maintenance}` : t.maintenance;
    return t.status[i.status] ?? i.status;
  }

  private _itemIcon(i: Item): string {
    if (i.severity !== "ok") return severityIcon(i.severity, i.status);
    if (i.kind === "monitors") return monitorTypeIcon(i.m.type);
    if (i.kind === "hosts") return ICONS.server;
    return ICONS.home;
  }

  private _secondary(i: Item): TemplateResult {
    const t = this._t;
    const now = this._now;
    if (i.kind === "monitors") {
      const m = i.m;
      const target = prettyTarget(m.target, m.type);
      const rel = relativeTime(m.last_check_at, now, t);
      const checked = rel ? (hasResponseTime(m) ? t.checked(rel) : t.lastPing(rel)) : null;
      if (i.severity === "ok") {
        // 0.7.1: up says so, green with its check mark, then where and when.
        return html`${okMark()}${[m.maintenance ? t.maintenance : t.status.up, target, checked].filter(Boolean).join(" · ")}`;
      }
      const lead = i.sslWarn && i.status === "up" && typeof m.ssl_days_left === "number" ? t.sslDays(m.ssl_days_left) : this._statusLabel(i);
      const rest = [target, checked].filter(Boolean).join(" · ");
      return html`<span class="lead">${lead}</span>${rest ? ` · ${rest}` : ""}`;
    }
    if (i.kind === "hosts") {
      const seen = relativeTime(i.h.last_seen_at, now, t);
      const label = this._statusLabel(i);
      if (i.hottest && i.status === "up") {
        const what = i.hottest.what === "cpu" ? t.cpu : i.hottest.what === "ram" ? t.ram : t.disk;
        return html`<span class="lead">${what} ${formatPercent(i.hottest.pct, this._numLocale, this._lang)}</span> · ${label}${seen ? ` · ${t.lastSeen(seen)}` : ""}`;
      }
      return html`${i.severity === "ok" ? html`${okMark()}${label}` : html`<span class="lead">${label}</span>`}${seen ? ` · ${t.lastSeen(seen)}` : ""}`;
    }
    if (i.watchState === "failing") {
      // QA (safety): an alarm that stands while its sensor can't report says what it read: "Wet when last seen · offline
      // since 07:07" (the reason says the same about the sensor: not twice).
      const held = this._held(i, false);
      if (held) return html`<span class="lead">${held}</span>`;
      // QA batch 10: a reading in the integration's words keeps its unit ("-5 °C"), display only.
      // 0.7.3: a missed deadline in the user's words and time format; the integration's times in the profile's format.
      const missed = missedDeadline(i.w);
      const missedAt = missed !== null ? clockTime(missed, this._hass?.locale, this._now) : null;
      const reason = missedAt ? missedLine(this._lang, missedAt) : profileTimes(i.w.reason, this._hass?.locale, watchNames(i.w));
      return html`<span class="lead">${this._statusLabel(i)}</span>${reason ? html` · ${glueText(reason, watchNames(i.w))}` : nothing}`;
    }
    const kind = i.w.kind === "custom" ? t.watchCustom : t.watchPreset;
    // 0.7.2 QA: some of it held by a Zigbee coordinator away: "Not checked: 6 of 7 (…)", never with a green tick.
    const ok = i.severity === "ok" && zigbeeHeldState(i.w, t.lang) === null;
    return html`${ok ? html`${okMark()}${this._statusLabel(i)} · ${kind}` : html`<span class="lead">${this._statusLabel(i)}</span> · ${kind}`}`;
  }

  /** A held alarm in words ("Wet when last seen · offline since 07:07"), mid-sentence in lower case; null otherwise. */
  private _held(i: WatchItem, lower: boolean): string | null {
    const line = glueText(heldLine(i.w, cantCheckStrings(this._lang), (iso) => clockTime(iso, this._hass?.locale, this._now), heldWordFor(this._hass, this._lang)), watchNames(i.w));
    return line && lower ? line.charAt(0).toLowerCase() + line.slice(1) : line;
  }

  private _monitorMetrics(i: MonitorItem): TemplateResult | typeof nothing {
    const c = this._config!;
    const t = this._t;
    const parts: TemplateResult[] = [];
    const rt = c.showResponseTime && i.status !== "paused" && i.status !== "down" && hasResponseTime(i.m) ? checkTime(i.m, this._t, this._numLocale) : null;
    const up = c.showUptime ? formatUptime(i.m.uptime_pct_30d, this._numLocale, this._lang) : null;
    if (rt) parts.push(html`<span class="metric" title=${t.responseTime}><span class="v">${rt}</span><span class="k visually-hidden">${t.responseTime}</span></span>`);
    if (up) {
      const cls = typeof i.m.uptime_pct_30d === "number" && i.m.uptime_pct_30d < 99 ? "metric err" : typeof i.m.uptime_pct_30d === "number" && i.m.uptime_pct_30d < 99.9 ? "metric warn" : "metric";
      parts.push(html`<span class=${cls} title=${t.uptime30d}><span class="v">${up}</span><span class="k visually-hidden">${t.uptime30d}</span></span>`);
    }
    if (!parts.length) return nothing;
    return html`<span class="metrics">${parts}</span>`;
  }

  private _hostBars(i: HostItem): TemplateResult | typeof nothing {
    const t = this._t;
    const h = i.h;
    const bars: TemplateResult[] = [];
    for (const [label, v] of [
      [t.cpu, h.cpu_pct],
      [t.ram, h.mem_pct],
      [t.disk, h.disk_pct],
    ] as const) {
      if (typeof v !== "number" || !Number.isFinite(v)) continue;
      const pct = Math.min(100, Math.max(0, v));
      const cls = pct >= 95 ? "bar err" : pct >= RESOURCE_WARN_PCT ? "bar warn" : "bar";
      bars.push(html`<span class=${cls} role="meter" aria-valuemin="0" aria-valuemax="100" aria-valuenow=${Math.round(pct)} aria-label=${label}>
        <span class="bar-label"><span>${label}</span><span class="v">${formatPercent(pct, this._numLocale, this._lang)}</span></span>
        <span class="bar-track"><span class="bar-fill" style="width:${pct}%"></span></span>
      </span>`);
    }
    if (!bars.length || i.status === "down") return nothing;
    return html`<span class="metrics"><span class="bars">${bars}</span></span>`;
  }

  private _incidentLine(i: Item): TemplateResult | typeof nothing {
    const inc = itemIncident(i);
    if (!inc) return nothing;
    const t = this._t;
    const acked = !!inc.acknowledged || this._ackedLocal.has(String(inc.id));
    const since = compactDuration(inc.started_at ?? null, this._now, t.durUnits);
    const busy = this._busy.has(String(inc.id));
    const canAck = !acked && !!this._hass?.user?.is_admin && changesWatchfor(this._snap.data?.entries ?? [], i.entryId);
    // 0.7.3: a home check the card knows by key, in the card's words as on the dashboard (incident-lead.ts).
    const names = i.kind === "watches" ? watchNames(i.w) : [];
    // The reason is already the row's own line while the watch fails ("Failing · Hall door: open"): then the incident
    // line is just "Incident · 4 min" (never the same words twice); once it is OK again, the line says what happened.
    const saidAbove = inc.lead === "reason" && i.kind === "watches" && i.watchState === "failing";
    const title = saidAbove ? t.incident : inc.title && inc.lead === "reason" ? glueText(profileTimes(inc.title, this._hass?.locale, [inc.wf_title ?? "", ...names], inc.started_at ?? undefined) ?? inc.title, names) : inc.title;
    return html`<div class="incident tone-${severityTone(i.severity === "ok" ? "warning" : i.severity)}">
      ${icon(ICONS.incident)}
      <span class="itext"><span>${title || t.incident}</span>${since ? html`<span class="since"> · ${since}</span>` : nothing}</span>
      ${acked ? html`<span class="chip">${icon(ICONS.check)}${t.acknowledged}</span>` : nothing}
      ${canAck
        ? html`<button class="btn" ?disabled=${busy} @click=${(e: Event) => this._acknowledge(e, i)}
            aria-label=${`${t.acknowledge}: ${title || i.name}`}>${busy ? t.acknowledging : t.acknowledge}</button>`
        : nothing}
    </div>`;
  }

  private _openLink(i: Item): TemplateResult | typeof nothing {
    const url = safeUrl(i.url);
    if (!url || this._config?.tap === "open-watchfor") return nothing;
    const label = `${this._t.openInWatchfor}: ${i.name}`;
    return html`<a class="icon-btn open" href=${url} target="_blank" rel="noopener noreferrer" title=${this._t.openInWatchfor} aria-label=${label}
      @click=${(e: Event) => e.stopPropagation()}>${icon(ICONS.open)}</a>`;
  }

  private _a11yLabel(i: Item): string {
    return `${i.name}: ${this._statusLabel(i)}`;
  }

  private _renderRow(i: Item): TemplateResult {
    const c = this._config!;
    const tone = severityTone(i.severity);
    const content = html`
      <span class="status-icon">${icon(this._itemIcon(i))}</span>
      <span class="row-text">
        <span class="name" style="display:block">${this._hl(i.name)}<span class="visually-hidden">, ${this._statusLabel(i)}</span></span>
        <span class=${i.kind === "watches" && i.watchState === "failing" ? "secondary reason" : "secondary"} style="display:block">${this._secondary(i)}</span>
      </span>
      ${c.showSparklines && i.kind === "monitors" && i.status !== "paused" && hasResponseTime(i.m)
        ? html`<watchfor-spark class="spark-slot" .hass=${this._hass} .monitorId=${i.id} .entryId=${i.entryId} .label=${this._t.responseTime}></watchfor-spark>`
        : nothing}
      ${i.kind === "monitors" ? this._monitorMetrics(i) : i.kind === "hosts" ? this._hostBars(i) : nothing}
    `;
    const actionable = this._isActionable(i);
    return html`<li class="row tone-${tone}">
      <div class="row-head">
        ${actionable
          ? html`<button class="row-main" @click=${() => this._activate(i)}>${content}</button>`
          : html`<div class="row-main">${content}</div>`}
        ${this._openLink(i)}
      </div>
      ${i.kind === "hosts" ? nothing : this._incidentLine(i)}
    </li>`;
  }

  private _renderCompact(i: Item): TemplateResult {
    const tone = severityTone(i.severity);
    const t = this._t;
    let right: string | null = null;
    if (i.kind === "hosts" && i.hottest) right = `${i.hottest.what === "cpu" ? t.cpu : i.hottest.what === "ram" ? t.ram : t.disk} ${formatPercent(i.hottest.pct, this._numLocale, this._lang)}`;
    else if (i.severity !== "ok") right = this._statusLabel(i);
    else if (i.kind === "monitors" && this._config!.showResponseTime && hasResponseTime(i.m)) right = checkTime(i.m, this._t, this._numLocale);
    else if (i.kind === "hosts" && typeof i.h.cpu_pct === "number") right = `${t.cpu} ${formatPercent(i.h.cpu_pct, this._numLocale, this._lang)}`;
    const incident = itemIncident(i);
    const content = html`<span class="dot"></span>
      <span class="row-text"><span class="name" style="display:block">${this._hl(i.name)}<span class="visually-hidden">, ${this._statusLabel(i)}</span></span></span>
      <span class="compact-right">
        ${incident ? html`<span class="chip tone-${incident.acknowledged ? "success" : "error"}" title=${t.incident}>${icon(ICONS.incident)}</span>` : nothing}
        ${right ? html`<span class="num">${right}</span>` : nothing}
      </span>`;
    return html`<li class="row tone-${tone}">
      <div class="row-head">
        ${this._isActionable(i)
          ? html`<button class="row-main" @click=${() => this._activate(i)}>${content}</button>`
          : html`<div class="row-main">${content}</div>`}
      </div>
    </li>`;
  }

  private _renderTile(i: Item): TemplateResult {
    const t = this._t;
    const tone = severityTone(i.severity);
    const att = i.severity === "problem" || i.severity === "warning";
    let metric: string | null = null;
    if (i.kind === "monitors") {
      metric =
        (this._config!.showResponseTime && i.status === "up" && hasResponseTime(i.m) ? checkTime(i.m, this._t, this._numLocale) : null) ??
        (this._config!.showUptime ? formatUptime(i.m.uptime_pct_30d, this._numLocale, this._lang) : null);
    } else if (i.kind === "hosts") {
      if (i.hottest) metric = `${i.hottest.what === "cpu" ? t.cpu : i.hottest.what === "ram" ? t.ram : t.disk} ${formatPercent(i.hottest.pct, this._numLocale, this._lang)}`;
      else if (typeof i.h.cpu_pct === "number") metric = `${t.cpu} ${formatPercent(i.h.cpu_pct, this._numLocale, this._lang)}`;
    }
    const inc = itemIncident(i);
    const acked = !!inc && (!!inc.acknowledged || this._ackedLocal.has(String(inc.id)));
    const inner = html`<span class="tile-top">
        <span class="status-icon">${icon(this._itemIcon(i))}</span>
        <span class="name">${this._hl(i.name)}</span>
      </span>
      <span class="tile-state">
        <span class=${att ? "lead" : ""}>${this._statusLabel(i)}</span>
        ${metric ? html`<span class="num">${metric}</span>` : nothing}
      </span>
      ${inc ? html`<span class="chip tone-${acked ? "success" : tone}">${icon(acked ? ICONS.check : ICONS.incident)}${acked ? t.acknowledged : t.incident}</span>` : nothing}`;
    const busy = !!inc && this._busy.has(String(inc.id));
    const ackBtn =
      inc && !acked && this._hass?.user?.is_admin && changesWatchfor(this._snap.data?.entries ?? [], i.entryId)
        ? html`<button class="btn tile-ack" ?disabled=${busy} @click=${(e: Event) => this._acknowledge(e, i)}
            aria-label=${`${t.acknowledge}: ${inc.title || i.name}`}>${busy ? t.acknowledging : t.acknowledge}</button>`
        : nothing;
    const actionable = this._isActionable(i);
    return html`<li class="tile tone-${tone} ${att ? "att" : ""}">
      ${actionable
        ? html`<button class="tile-hit" aria-label=${this._a11yLabel(i)} @click=${() => this._activate(i)}></button>`
        : nothing}
      <span class="tile-body" aria-hidden=${actionable ? "true" : "false"}>${inner}</span>
      ${ackBtn}
    </li>`;
  }

  /* ----- states ----- */

  private _renderStateBlock(
    tone: string,
    path: string,
    title: string,
    body: string,
    action?: { label: string; href: string },
    small = false,
  ): TemplateResult {
    return html`<div class="state tone-${tone} ${small ? "small" : ""}" role=${tone === "error" ? "alert" : "status"}>
      <span class="status-icon">${icon(path)}</span>
      <div>
        <div class="state-title">${title}</div>
        ${body ? html`<div class="state-body">${body}</div>` : nothing}
      </div>
      ${action ? html`<a class="btn" href=${action.href} target=${action.href.startsWith("/") ? "_self" : "_blank"} rel="noopener noreferrer">${action.label}</a>` : nothing}
    </div>`;
  }

  private _renderNotSetUp(): TemplateResult {
    const t = this._t;
    const isAdmin = !!this._hass?.user?.is_admin;
    return html`<div class="state tone-neutral" role="status">
      <span class="status-icon">${logomark()}</span>
      <div class="state-title">${t.notSetUpTitle}</div>
      <div class="state-body">${t.notSetUpBody}</div>
      ${isAdmin
        ? html`<a class="btn" href="/config/integrations/dashboard/add?domain=watchfor" @click=${this._navigate}>${icon(ICONS.puzzle)}${t.addIntegration}</a>`
        : nothing}
    </div>`;
  }

  private _navigate = (ev: Event): void => {
    // Use HA's client-side router instead of a full page load.
    const a = ev.currentTarget as HTMLAnchorElement;
    ev.preventDefault();
    window.history.pushState({ from: window.location.pathname }, "", a.getAttribute("href") ?? "/");
    fire(window, "location-changed", { replace: false });
  };

  private _renderLoading(): TemplateResult {
    return html`<div class="header"><div class="title-row"><span class="title">${this._config?.title ?? "WatchFor"}</span></div></div>
      <div class="skeleton" role="status" aria-label=${this._t.loading}>
        <div class="sk" style="width:70%"></div>
        <div class="sk" style="width:90%"></div>
        <div class="sk" style="width:55%"></div>
      </div>`;
  }
}
