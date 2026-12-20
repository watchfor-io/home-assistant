/* Small helpers around the Home Assistant frontend runtime (no HA imports — duck-typed). */

import type { HomeAssistant } from "./types";

export function fire<T>(node: EventTarget, type: string, detail?: T): void {
  node.dispatchEvent(new CustomEvent(type, { detail, bubbles: true, composed: true }));
}

export function moreInfo(node: EventTarget, entityId: string): void {
  fire(node, "hass-more-info", { entityId });
}

export function toast(node: EventTarget, message: string): void {
  fire(node, "hass-notification", { message });
}

/** Home Assistant's in-app navigation (no reload). */
/**
 * Go to a Home Assistant page in the same tab, the way Home Assistant does it: a new history entry that names the
 * page we came from (`from`). Home Assistant's own back arrow returns there only with it (else it goes "up", to
 * the Devices or Integrations list), and the browser's Back returns to the panel either way (0.6.5).
 */
export function navigate(path: string): void {
  history.pushState({ from: window.location.pathname }, "", path);
  window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
}

export function openUrl(url: string): void {
  window.open(url, "_blank", "noopener,noreferrer");
}

/** Only http(s) URLs may become links (data comes from a server; be strict). */
export function safeUrl(url: string | null | undefined): string | null {
  if (!url || typeof url !== "string") return null;
  try {
    const u = new URL(url, window.location.origin);
    return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
  } catch {
    return null;
  }
}

export function languageOf(hass: HomeAssistant | undefined): string {
  return hass?.locale?.language || hass?.language || "en";
}

/**
 * Which WatchFor device this is, from its registry identifier ("org_…", "monitor_…", "host_…"). The device model
 * can't tell: it is shown in the system language ("Organization", "Organisation", …).
 */
export function watchforDeviceKind(device: { identifiers?: [string, string][] | null } | null | undefined): "org" | "monitor" | "host" | null {
  const id = device?.identifiers?.find(([domain]) => domain === "watchfor")?.[1] ?? "";
  if (id.startsWith("org_")) return "org";
  if (id.startsWith("monitor_")) return "monitor";
  if (id.startsWith("host_")) return "host";
  return null;
}

interface CardHelpers {
  createCardElement(config: Record<string, unknown>): HTMLElement;
}
interface ConfigurableElement {
  getConfigElement?: () => Promise<unknown> | unknown;
}

/**
 * Make sure HA's lazily loaded form elements (`ha-form` + selectors) are defined before an editor renders.
 * Built-in card editors import them; loading one editor is the documented trick for custom cards.
 */
export async function ensureHaForm(): Promise<void> {
  if (customElements.get("ha-form") && customElements.get("ha-selector")) return;
  const w = window as unknown as { loadCardHelpers?: () => Promise<CardHelpers> };
  try {
    const helpers = await w.loadCardHelpers?.();
    helpers?.createCardElement({ type: "entities", entities: [] });
    await customElements.whenDefined("hui-entities-card");
    const cls = customElements.get("hui-entities-card") as unknown as ConfigurableElement | undefined;
    await cls?.getConfigElement?.();
  } catch {
    /* the editor still renders a YAML hint if forms are unavailable */
  }
}

/** Compare the bits of `hass` a card actually renders from (avoid re-rendering on every state change). */
export function hassSignature(hass: HomeAssistant | undefined): string {
  if (!hass) return "";
  return [
    hass.locale?.language ?? hass.language ?? "",
    hass.locale?.number_format ?? "",
    hass.locale?.time_format ?? "",
    hass.locale?.time_zone ?? "",
    hass.config?.time_zone ?? "",
    hass.user?.is_admin ? "1" : "0",
    hass.themes?.darkMode ? "d" : "l",
  ].join("|");
}

/**
 * 0.7.1 QA: a state in Home Assistant's own words in the user's language ("closed" → "Uždaryta" for a Lithuanian
 * user), for a state the integration sent raw. Home Assistant's `formatEntityState` on the entity (its translation
 * key, its device class), else its translations by domain and device class, else the state as it came. The entity
 * may be gone: then what is known of it (`hint`) stands in.
 */
export function formatEntityStateWord(
  hass: HomeAssistant | undefined,
  entityId: string,
  state: string,
  hint: { domain?: string | undefined; device_class?: string | undefined } = {},
): string {
  if (!hass || !state) return state;
  const live = hass.states?.[entityId];
  const deviceClass = hint.device_class || (typeof live?.attributes?.device_class === "string" ? live.attributes.device_class : "");
  if (typeof hass.formatEntityState === "function") {
    try {
      const stateObj = { entity_id: entityId, state, ...live, attributes: { ...(live?.attributes ?? {}), ...(deviceClass ? { device_class: deviceClass } : {}) } };
      const word = hass.formatEntityState({ ...stateObj, state }, state);
      // Its raw value back is no word: its translations below may have one.
      if (word && word !== state) return word;
    } catch {
      // An older or partial frontend: its translations below.
    }
  }
  const domain = hint.domain || entityId.split(".")[0] || "";
  if (typeof hass.localize === "function" && domain) {
    for (const key of [
      deviceClass ? `component.${domain}.entity_component.${deviceClass}.state.${state}` : null,
      `component.${domain}.entity_component._.state.${state}`,
    ]) {
      if (!key) continue;
      const word = hass.localize(key);
      if (word) return word;
    }
  }
  return state;
}
