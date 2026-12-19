/*
 * A watch of your own, changed in the panel (integration 0.7.1): what `watchfor/watches/get` sends, what the
 * editor keeps while you type (text, as typed), what `watchfor/watches/update` gets back (every editable field),
 * which fields a condition uses, the light checks made before sending, and the words for each error code.
 * Pure functions only (the element is watch-editor.ts).
 */

import { formatEntityStateWord } from "./ha";
import type { HomeAssistant } from "./types";
import type { EditorErrorCode, EditorStrings } from "./watch-editor-i18n";

export interface WatchTarget {
  entity_id?: string[];
  device_id?: string[];
  area_id?: string[];
  label_id?: string[];
}

/** The editable settings, as `watchfor/watches/update` takes them and `watchfor/watches/get` sends them. */
export interface WatchFields {
  name: string;
  condition: string;
  target: WatchTarget;
  integration: string;
  value: string;
  attribute: string;
  for_minutes: number | string;
  stale_hours: number | string;
  stale_basis: string;
  deadline: string;
  trigger: string;
  event_type: string;
  severity: string;
  gone_action: string;
}

export interface EditorWatch extends WatchFields {
  id: string;
}

export interface WatchChoices {
  conditions: string[];
  severities: string[];
  gone_actions: string[];
  triggers: string[];
  stale_bases: string[];
}

/**
 * What the chosen sensors can be (`watchfor/watches/get` → `states`, and `watchfor/watches/states`): the states
 * they all share (raw value, Home Assistant's label: "Wet / Open" for a mix), whether their states are known but
 * shared by none, and whether they're numbers (the unit when they share one).
 */
export interface StateChoices {
  /** `label`: Home Assistant's word in the server's language (shown only when the browser has none, userStateLabels). */
  options: { value: string; label: string }[];
  none_shared: boolean;
  numeric?: boolean;
  unit?: string | null;
  /** 0.7.1: the sensors compared (its area's and device's too), to word the states for this user. */
  entity_ids?: string[] | null;
}

/** A watch's name, at most (watch_edit.NAME_MAX). */
export const NAME_MAX = 80;

/** As the integration joins them ("Wet / Open"), at most 3. */
const MAX_LABELS = 3;

/** A state in this user's words, "" when Home Assistant has none (its raw value counts as none). */
function userStateWord(hass: HomeAssistant, id: string, value: string): string {
  const word = formatEntityStateWord(hass, id, value);
  return word && word !== value ? word : "";
}

/**
 * QA 0.7.1: the states in this user's language, as Home Assistant words them for them (an English server, a
 * Lithuanian user: "Šlapias", not "Wet"). Where the browser has no word for a state (an integration's own it hasn't
 * loaded), the integration's (in the server's language); an older integration without `entity_ids`: as sent.
 */
export function userStateLabels(states: StateChoices | null, hass: HomeAssistant | undefined): StateChoices | null {
  const ids = states?.entity_ids ?? [];
  if (!states || !hass || (typeof hass.formatEntityState !== "function" && typeof hass.localize !== "function") || !ids.length) return states;
  const options = states.options.map((o) => {
    const words: string[] = [];
    for (const id of ids) {
      const word = userStateWord(hass, id, o.value);
      if (word && !words.includes(word)) words.push(word);
    }
    return { ...o, label: words.slice(0, MAX_LABELS).join(" / ") || o.label || o.value };
  });
  return { ...states, options };
}

/** `watchfor/watches/states`. */
export interface StatesResult extends StateChoices {
  entities?: { entity_id: string; name: string }[];
}

/** `watchfor/watches/get`. */
export interface WatchGetResult {
  /** The WatchFor entry the watch belongs to (its update goes there). */
  entry_id?: string | null;
  watch: EditorWatch;
  choices?: Partial<WatchChoices> | null;
  can_edit: boolean;
  reason?: "admin_only" | "read_only" | string | null;
  entities?: { entity_id: string; name: string }[] | null;
  /** 0.7.1: what its sensors can be (older integrations: none, the value is typed). */
  states?: StateChoices | null;
  /** QA 0.7.1: how urgent it is comes from its group in WatchFor; `url`: the home's Alerting tab (administrators). */
  urgency?: { group?: string | null; url?: string | null } | null;
}

/** `watchfor/watches/update`. */
export type WatchUpdateResult = { saved: true; watch: EditorWatch } | { saved: false; errors: Record<string, string> };

export const DEFAULT_CHOICES: WatchChoices = {
  conditions: ["unavailable", "below", "above", "state_is", "state_not", "stale", "attribute_is", "happens_by"],
  severities: ["warning", "critical"],
  gone_actions: ["default", "critical", "warning", "notify"],
  triggers: ["automation", "state", "event"],
  stale_bases: ["last_reported", "last_updated", "last_changed"],
};

/** What the form holds while you edit: numbers as typed, the sensors apart from the rest of the target. */
export interface WatchDraft {
  name: string;
  condition: string;
  /** The target's entity ids (the chips). */
  entities: string[];
  /** Devices, areas and labels: shown, kept as they are. */
  target: WatchTarget;
  integration: string;
  value: string;
  attribute: string;
  forMinutes: string;
  staleHours: string;
  staleBasis: string;
  deadline: string;
  trigger: string;
  eventType: string;
  severity: string;
  goneAction: string;
}

/** The fields one condition uses (the rest stay as they are, hidden). */
export interface EditorFieldSet {
  /** The value field and what it holds: a number (above/below), a state, an attribute's value, the state to reach. */
  value: "number" | "state" | "attribute" | "reach" | null;
  attribute: boolean;
  stale: boolean;
  /** "Must happen by": the time, what has to happen, the event's type (a custom event). */
  deadline: boolean;
  trigger: boolean;
  eventType: boolean;
  /** "Lasts at least" (most), "Grace after that time" (must happen by), none (stops reporting). */
  forMinutes: "for" | "grace" | null;
  /** The sensors: not for a custom event (nothing to pick); automations when one has to run. */
  sensors: "sensors" | "automations" | null;
  targetRequired: boolean;
  gone: boolean;
}

/** The form's fields in the order they're shown (the first one wrong gets the focus). */
export const FIELD_ORDER = [
  "name",
  "target",
  "condition",
  "attribute",
  "value",
  "stale_hours",
  "stale_basis",
  "deadline",
  "trigger",
  "event_type",
  "for_minutes",
  "severity",
  "gone_action",
] as const;
export type EditorField = (typeof FIELD_ORDER)[number];

const str = (v: unknown, fallback = ""): string => (v === null || v === undefined ? fallback : String(v));
const ids = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string" && !!x) : typeof v === "string" && v ? [v] : []);

/** A stored watch as the form holds it. */
export function watchDraft(w: Partial<WatchFields>): WatchDraft {
  const t = (w.target ?? {}) as WatchTarget;
  const rest: WatchTarget = {};
  for (const k of ["device_id", "area_id", "label_id"] as const) {
    const list = ids(t[k]);
    if (list.length) rest[k] = list;
  }
  return {
    name: str(w.name),
    condition: str(w.condition, "unavailable"),
    entities: ids(t.entity_id),
    target: rest,
    integration: str(w.integration),
    value: str(w.value),
    attribute: str(w.attribute),
    forMinutes: str(w.for_minutes, "0"),
    staleHours: str(w.stale_hours, "24"),
    staleBasis: str(w.stale_basis, "last_reported"),
    deadline: str(w.deadline, "07:00").slice(0, 5),
    trigger: str(w.trigger, "state"),
    eventType: str(w.event_type),
    severity: str(w.severity, "warning"),
    goneAction: str(w.gone_action) || "default",
  };
}

/** A number as people type it ("0,5" too); null when it isn't one. */
export function parseNumber(text: string): number | null {
  const s = text.trim().replace(",", ".");
  if (!s || !/^[-+]?(\d+\.?\d*|\.\d+)$/.test(s)) return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
}

/** Which fields a condition uses. */
export function editorFields(condition: string, trigger: string): EditorFieldSet {
  const base: EditorFieldSet = {
    value: null,
    attribute: false,
    stale: false,
    deadline: false,
    trigger: false,
    eventType: false,
    forMinutes: "for",
    sensors: "sensors",
    targetRequired: true,
    gone: true,
  };
  switch (condition) {
    case "above":
    case "below":
      return { ...base, value: "number" };
    case "state_is":
    case "state_not":
      return { ...base, value: "state" };
    case "attribute_is":
      return { ...base, attribute: true, value: "attribute" };
    case "stale":
      return { ...base, stale: true, forMinutes: null };
    case "happens_by": {
      const event = trigger === "event";
      return {
        ...base,
        deadline: true,
        trigger: true,
        eventType: event,
        value: trigger === "state" ? "reach" : null,
        forMinutes: "grace",
        sensors: event ? null : trigger === "automation" ? "automations" : "sensors",
        targetRequired: false,
        gone: !event,
      };
    }
    default:
      return base;
  }
}

/** Is this field shown for the condition (and trigger)? */
export function fieldShown(field: string, f: EditorFieldSet): boolean {
  switch (field) {
    case "value":
      return f.value !== null;
    case "attribute":
      return f.attribute;
    case "stale_hours":
    case "stale_basis":
      return f.stale;
    case "deadline":
      return f.deadline;
    case "trigger":
      return f.trigger;
    case "event_type":
      return f.eventType;
    case "for_minutes":
      return f.forMinutes !== null;
    case "target":
      return f.sensors !== null;
    case "gone_action":
      return f.gone;
    default:
      return true;
  }
}

/**
 * A new condition (or trigger) keeps what still means the same; a value that would mean something else (a number
 * that became a state, or back) is cleared instead of saved by mistake.
 */
export function withCondition(d: WatchDraft, condition: string, trigger = d.trigger): WatchDraft {
  const was = editorFields(d.condition, d.trigger).value;
  const now = editorFields(condition, trigger).value;
  const keep = (was === "number") === (now === "number");
  return { ...d, condition, trigger, value: keep ? d.value : "" };
}

/** What Save sends: every editable field (the target with its devices, areas and labels as they were). */
export function draftPayload(d: WatchDraft): WatchFields {
  const num = (text: string): number | string => parseNumber(text) ?? text.trim();
  return {
    name: d.name.trim(),
    condition: d.condition,
    target: { ...d.target, entity_id: [...d.entities] },
    integration: d.integration,
    value: d.value.trim(),
    attribute: d.attribute.trim(),
    for_minutes: num(d.forMinutes),
    stale_hours: num(d.staleHours),
    stale_basis: d.staleBasis,
    deadline: d.deadline,
    trigger: d.trigger,
    event_type: d.eventType.trim(),
    severity: d.severity,
    gone_action: d.goneAction,
  };
}

/** Same settings? (The order of the sensors doesn't matter; "10" and "10.0" minutes are the same.) */
export function samePayload(a: WatchFields, b: WatchFields): boolean {
  const norm = (p: WatchFields) => {
    const t: Record<string, string[]> = {};
    for (const k of ["entity_id", "device_id", "area_id", "label_id"] as const) {
      const list = [...(p.target[k] ?? [])].sort();
      if (list.length) t[k] = list;
    }
    return JSON.stringify({ ...p, target: t, for_minutes: String(p.for_minutes), stale_hours: String(p.stale_hours) });
  };
  return norm(a) === norm(b);
}

/** Edits not saved yet. */
export function draftDirty(d: WatchDraft, base: WatchDraft): boolean {
  return !samePayload(draftPayload(d), draftPayload(base));
}

const DEADLINE = /^([01]\d|2[0-3]):[0-5]\d$/;

/** Spaces as the integration counts them (runs of spaces are one, none at the ends). */
const words = (text: string): string => text.split(/\s+/).filter(Boolean).join(" ");

/**
 * The checks made before sending (the integration checks everything again): field → error code. `base`: the watch as
 * stored; its name kept as it is passes whatever its length (0.7.1 review: a longer name from before the limit blocked
 * saving its other settings), as the integration does.
 */
export function clientErrors(d: WatchDraft, base?: WatchDraft | null): Record<string, EditorErrorCode> {
  const f = editorFields(d.condition, d.trigger);
  const out: Record<string, EditorErrorCode> = {};
  const name = words(d.name);
  if (!name) out.name = "name_required";
  // QA 0.7.1: as the integration checks it (it used to cut a longer one to 80 and save it).
  else if (name.length > NAME_MAX && !(base && name === words(base.name))) out.name = "too_long";
  const hasTarget = d.entities.length > 0 || Object.values(d.target).some((l) => (l?.length ?? 0) > 0) || !!d.integration.trim();
  if (f.targetRequired && !hasTarget) out.target = "target_required";
  if (f.value === "number") {
    if (!d.value.trim()) out.value = "value_required";
    else if (parseNumber(d.value) === null) out.value = "value_number";
  } else if (f.value === "state" && !d.value.trim()) out.value = "value_required";
  if (f.attribute && !d.attribute.trim()) out.attribute = "value_required";
  if (f.forMinutes) {
    const m = parseNumber(d.forMinutes);
    if (m === null || m < 0 || m > 1440) out.for_minutes = "for_minutes_range";
  }
  if (f.stale) {
    const h = parseNumber(d.staleHours);
    if (h === null || h < 0.25 || h > 720) out.stale_hours = "stale_hours_range";
  }
  if (f.deadline && !DEADLINE.test(d.deadline)) out.deadline = "deadline_invalid";
  if (f.eventType && !d.eventType.trim()) out.event_type = "event_type_required";
  return out;
}

/** The words for an error code (one the card doesn't know yet: a plain "can't be saved as it is"). */
export function errorText(code: string, s: EditorStrings): string {
  return (s.errors as Record<string, string>)[code] ?? s.errors.other;
}

/** The first field with an error, in the order they're shown. */
export function firstError(errors: Record<string, string>, f: EditorFieldSet): EditorField | null {
  return FIELD_ORDER.find((k) => k in errors && fieldShown(k, f)) ?? null;
}

/** Errors on fields this condition doesn't show (they can't be marked): said once, above the Save row. */
export function hiddenErrors(errors: Record<string, string>, f: EditorFieldSet): string[] {
  return Object.keys(errors).filter((k) => !(FIELD_ORDER as readonly string[]).includes(k) || !fieldShown(k, f));
}

/**
 * A condition with its value in place of "…" ("a number drops below 20 %", "ein Wert unter 20 % fällt"). QA batch 9:
 * only doubled plain spaces are merged, so the value keeps its no-break space ("20 %" never wraps).
 */
export function withValue(label: string, value: string): string {
  if (!value) return label.replace(/\s*…\s*/, " ").trim();
  return label.includes("…") ? label.replace(/\s*…\s*/, ` ${value} `).replace(/ {2,}/g, " ").trim() : `${label} ${value}`;
}

/** The label of a choice: the card's words, else the choice itself (a newer integration's). */
export function choiceLabel(map: Record<string, string>, key: string): string {
  return map[key] ?? key;
}

export interface EntityLike {
  entity_id: string;
  state?: string;
  attributes?: Record<string, unknown>;
}

/** "Add a sensor": Home Assistant's entities whose id or name has every word typed (names first), not already in. */
export function sensorMatches(
  states: Record<string, EntityLike>,
  query: string,
  exclude: readonly string[],
  automationsOnly = false,
  limit = 8,
): { entity_id: string; name: string }[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const skip = new Set(exclude);
  const out: { entity_id: string; name: string; rank: number }[] = [];
  for (const [id, st] of Object.entries(states)) {
    if (skip.has(id)) continue;
    if (automationsOnly !== id.startsWith("automation.")) continue;
    const name = String(st?.attributes?.friendly_name ?? id);
    const hay = `${name} ${id}`.toLowerCase();
    if (!words.every((w) => hay.includes(w))) continue;
    const lower = name.toLowerCase();
    out.push({ entity_id: id, name, rank: lower.startsWith(words[0]!) ? 0 : lower.includes(words[0]!) ? 1 : 2 });
  }
  out.sort((a, b) => a.rank - b.rank || a.name.localeCompare(b.name));
  return out.slice(0, limit).map(({ entity_id, name }) => ({ entity_id, name }));
}

/** A sensor's name: the one the integration sent, else Home Assistant's, else its id. */
export function entityName(id: string, known: readonly { entity_id: string; name: string }[] | null | undefined, states: Record<string, EntityLike>): string {
  return known?.find((e) => e.entity_id === id)?.name || String(states[id]?.attributes?.friendly_name ?? "") || id;
}

/** The state select's "Other value…" (never a state: a NUL can't be typed). */
export const OTHER_VALUE = "\u0000other";

/** How the state field shows: a select of the sensors' states, or free text (their states unknown, or none shared). */
export interface StateField {
  mode: "select" | "text" | "none_shared";
  /** The select's value: a state, "" (nothing picked, or "any change"), or OTHER_VALUE. */
  selected: string;
  /** The free-text input under the select ("Other value…"). */
  showText: boolean;
  options: { value: string; label: string }[];
}

/**
 * The state field for a value: a select when the sensors share states (a value among none of them, or "Other
 * value…" picked: "Other value…" with the text); free text when their states aren't known or they share none.
 * An empty value selects "" (nothing picked yet, or "must happen by"'s "Any change").
 */
export function stateField(states: StateChoices | null | undefined, value: string, other: boolean): StateField {
  const options = states?.options ?? [];
  if (!options.length) return { mode: states?.none_shared ? "none_shared" : "text", selected: value, showText: true, options };
  const known = options.some((o) => o.value === value);
  const selected = other || (value !== "" && !known) ? OTHER_VALUE : value;
  return { mode: "select", selected, showText: selected === OTHER_VALUE, options };
}

/** Starts at "Other value…"? (A value the sensors' states don't have; "" is "choose" or "any change".) */
export function startsOther(states: StateChoices | null | undefined, value: string): boolean {
  const options = states?.options ?? [];
  return options.length > 0 && value !== "" && !options.some((o) => o.value === value);
}

/** A state as Home Assistant shows it ("on" → "Wet"); a value it doesn't know, as it is. */
export function stateLabel(states: StateChoices | null | undefined, value: string): string {
  return states?.options?.find((o) => o.value === value)?.label ?? value;
}

/** The unit next to a number: the sensors' shared one, else the first sensor's. */
export function valueUnit(states: StateChoices | null | undefined, fallback = ""): string {
  return states?.unit || fallback;
}

/** Devices, areas, labels and an integration the watch also checks: "Basement (area)". */
export function targetExtras(
  target: WatchTarget,
  integration: string,
  kinds: EditorStrings["kinds"],
  names: { device?: (id: string) => string | undefined; area?: (id: string) => string | undefined } = {},
): string[] {
  return [
    ...(target.device_id ?? []).map((id) => `${names.device?.(id) || id} (${kinds.device})`),
    ...(target.area_id ?? []).map((id) => `${names.area?.(id) || id} (${kinds.area})`),
    ...(target.label_id ?? []).map((id) => `${id} (${kinds.label})`),
    ...(integration.trim() ? [`${integration.trim()} (${kinds.integration})`] : []),
  ];
}

/** Why the watch is shown read-only (null: it can be changed). */
export function readOnlyReason(admin: boolean, r: Pick<WatchGetResult, "can_edit" | "reason">, s: EditorStrings): string | null {
  if (!admin) return s.adminOnly;
  if (r.can_edit) return null;
  return r.reason === "admin_only" ? s.adminOnly : s.readOnly;
}
