/**
 * 0.7.1 QA: a built-in check's name ("Device health") and a suggested watch's default name ("Water leak") in the
 * user's language, at render time, like the host tile. Home Assistant names them in its own (the server's) language,
 * so a Lithuanian user of an English server saw "Device health" beside "Home Assistant kompiuteris". A name the person
 * typed stays as typed (and WatchFor always gets the stored one).
 */
import { formatEntityStateWord } from "./ha";
import type { HomeAssistant, WfAlarmOffline, WfReading, WfWatch } from "./types";

interface Names {
  /** A built-in check by its key (describe.py preset_*). */
  presets: Record<string, string>;
  /** A suggested watch's default name by its kind (discovery.py). */
  kinds: Record<string, string>;
  /** "leak sensors: {count}": what was found for a suggestion (discovery.py found_*). */
  found: Record<string, string>;
  /** 0.7.1 QA: the integration's sentences the card says itself (describe.py): not seen yet, smoke detected. */
  words: Record<string, string>;
}

// BEGIN NAMES: the integration's own words, kept equal by tests/test_v071_watch_names.py.
const NAMES: Record<string, Names> = {
  "en": {
    "presets": {
      "alive": "Home Assistant online",
      "backups": "Backups",
      "device_health": "Device health",
      "system_health": "System health",
      "zigbee": "Zigbee coordinator"
    },
    "kinds": {
      "leak": "Water leak",
      "smoke": "Smoke, gas or CO alarm",
      "freezer": "Freezer too warm",
      "fridge": "Fridge too warm",
      "doors": "Door or window left open",
      "garage": "Garage door left open",
      "problem": "Appliance reports a problem"
    },
    "found": {
      "leak": "leak sensors: {count}",
      "smoke": "smoke/gas/CO alarms: {count}",
      "freezer": "freezer thermometers: {count}",
      "fridge": "fridge thermometers: {count}",
      "doors": "door/window sensors: {count}",
      "garage": "garage doors: {count}",
      "problem": "appliance problem sensors: {count}"
    },
    "words": {
      "not_seen_yet": "Not in Home Assistant right now ({count}): {items}",
      "and_more": "and {count} more",
      "detected_smoke": "smoke detected",
      "detected_carbon_monoxide": "CO detected",
      "detected_gas": "gas detected"
    }
  },
  "lt": {
    "presets": {
      "alive": "Home Assistant veikia",
      "backups": "Atsarginės kopijos",
      "device_health": "Prietaisų būklė",
      "system_health": "Sistemos būklė",
      "zigbee": "Zigbee koordinatorius"
    },
    "kinds": {
      "leak": "Vandens nuotėkis",
      "smoke": "Dūmų, dujų ar CO aliarmas",
      "freezer": "Šaldiklis per šiltas",
      "fridge": "Šaldytuvas per šiltas",
      "doors": "Paliktos atviros durys ar langas",
      "garage": "Paliktas atviras garažas",
      "problem": "Prietaisas praneša apie gedimą"
    },
    "found": {
      "leak": "nuotėkio jutiklių: {count}",
      "smoke": "dūmų/dujų/CO aliarmų: {count}",
      "freezer": "šaldiklio termometrų: {count}",
      "fridge": "šaldytuvo termometrų: {count}",
      "doors": "durų/langų jutiklių: {count}",
      "garage": "garažo vartų: {count}",
      "problem": "prietaisų gedimo jutiklių: {count}"
    },
    "words": {
      "not_seen_yet": "Šiuo metu nėra Home Assistant ({count}): {items}",
      "and_more": "ir dar {count}",
      "detected_smoke": "aptikti dūmai",
      "detected_carbon_monoxide": "aptiktas CO",
      "detected_gas": "aptiktos dujos"
    }
  },
  "de": {
    "presets": {
      "alive": "Home Assistant online",
      "backups": "Backups",
      "device_health": "Gerätezustand",
      "system_health": "Systemzustand",
      "zigbee": "Zigbee-Koordinator"
    },
    "kinds": {
      "leak": "Wasserleck",
      "smoke": "Rauch-, Gas- oder CO-Alarm",
      "freezer": "Gefrierschrank zu warm",
      "fridge": "Kühlschrank zu warm",
      "doors": "Tür oder Fenster steht offen",
      "garage": "Garagentor steht offen",
      "problem": "Haushaltsgerät meldet ein Problem"
    },
    "found": {
      "leak": "Wassermelder: {count}",
      "smoke": "Rauch-/Gas-/CO-Melder: {count}",
      "freezer": "Gefrierschrank-Thermometer: {count}",
      "fridge": "Kühlschrank-Thermometer: {count}",
      "doors": "Tür-/Fenstersensoren: {count}",
      "garage": "Garagentore: {count}",
      "problem": "Problemsensoren von Haushaltsgeräten: {count}"
    },
    "words": {
      "not_seen_yet": "Gerade nicht in Home Assistant ({count}): {items}",
      "and_more": "und {count} weitere",
      "detected_smoke": "Rauch erkannt",
      "detected_carbon_monoxide": "CO erkannt",
      "detected_gas": "Gas erkannt"
    }
  },
  "nl": {
    "presets": {
      "alive": "Home Assistant online",
      "backups": "Back-ups",
      "device_health": "Apparaatstatus",
      "system_health": "Systeemstatus",
      "zigbee": "Zigbee-coördinator"
    },
    "kinds": {
      "leak": "Waterlek",
      "smoke": "Rook-, gas- of CO-melder",
      "freezer": "Vriezer te warm",
      "fridge": "Koelkast te warm",
      "doors": "Deur of raam staat open",
      "garage": "Garagedeur staat open",
      "problem": "Apparaat meldt een probleem"
    },
    "found": {
      "leak": "lekkagesensoren: {count}",
      "smoke": "rook-/gas-/CO-melders: {count}",
      "freezer": "vriezerthermometers: {count}",
      "fridge": "koelkastthermometers: {count}",
      "doors": "deur-/raamsensoren: {count}",
      "garage": "garagedeuren: {count}",
      "problem": "probleemsensoren van apparaten: {count}"
    },
    "words": {
      "not_seen_yet": "Nu niet in Home Assistant ({count}): {items}",
      "and_more": "en nog {count}",
      "detected_smoke": "rook gedetecteerd",
      "detected_carbon_monoxide": "CO gedetecteerd",
      "detected_gas": "gas gedetecteerd"
    }
  },
  "fr": {
    "presets": {
      "alive": "Home Assistant en ligne",
      "backups": "Sauvegardes",
      "device_health": "Santé des appareils",
      "system_health": "Santé du système",
      "zigbee": "Coordinateur Zigbee"
    },
    "kinds": {
      "leak": "Fuite d'eau",
      "smoke": "Alarme fumée, gaz ou CO",
      "freezer": "Congélateur trop chaud",
      "fridge": "Réfrigérateur trop chaud",
      "doors": "Porte ou fenêtre restée ouverte",
      "garage": "Porte de garage restée ouverte",
      "problem": "Un appareil signale un problème"
    },
    "found": {
      "leak": "capteurs de fuite : {count}",
      "smoke": "alarmes fumée/gaz/CO : {count}",
      "freezer": "thermomètres de congélateur : {count}",
      "fridge": "thermomètres de réfrigérateur : {count}",
      "doors": "capteurs de porte/fenêtre : {count}",
      "garage": "portes de garage : {count}",
      "problem": "capteurs de panne d'appareil : {count}"
    },
    "words": {
      "not_seen_yet": "Absents de Home Assistant pour l'instant ({count}) : {items}",
      "and_more": "et {count} de plus",
      "detected_smoke": "fumée détectée",
      "detected_carbon_monoxide": "CO détecté",
      "detected_gas": "gaz détecté"
    }
  },
  "pl": {
    "presets": {
      "alive": "Home Assistant online",
      "backups": "Kopie zapasowe",
      "device_health": "Kondycja urządzeń",
      "system_health": "Kondycja systemu",
      "zigbee": "Koordynator Zigbee"
    },
    "kinds": {
      "leak": "Wyciek wody",
      "smoke": "Alarm dymu, gazu lub czadu",
      "freezer": "Za ciepła zamrażarka",
      "fridge": "Za ciepła lodówka",
      "doors": "Niezamknięte drzwi lub okno",
      "garage": "Niezamknięta brama garażowa",
      "problem": "Urządzenie AGD zgłasza problem"
    },
    "found": {
      "leak": "czujniki zalania: {count}",
      "smoke": "czujniki dymu/gazu/czadu: {count}",
      "freezer": "termometry w zamrażarce: {count}",
      "fridge": "termometry w lodówce: {count}",
      "doors": "czujniki drzwi/okien: {count}",
      "garage": "bramy garażowe: {count}",
      "problem": "czujniki problemów urządzeń AGD: {count}"
    },
    "words": {
      "not_seen_yet": "Chwilowo nie ma w Home Assistant ({count}): {items}",
      "and_more": "i jeszcze {count}",
      "detected_smoke": "wykryto dym",
      "detected_carbon_monoxide": "wykryto CO",
      "detected_gas": "wykryto gaz"
    }
  },
  "es": {
    "presets": {
      "alive": "Home Assistant en línea",
      "backups": "Copias de seguridad",
      "device_health": "Salud de dispositivos",
      "system_health": "Salud del sistema",
      "zigbee": "Coordinador Zigbee"
    },
    "kinds": {
      "leak": "Fuga de agua",
      "smoke": "Alarma de humo, gas o CO",
      "freezer": "Congelador demasiado caliente",
      "fridge": "Nevera demasiado caliente",
      "doors": "Puerta o ventana abierta",
      "garage": "Puerta del garaje abierta",
      "problem": "Avería de electrodoméstico"
    },
    "found": {
      "leak": "sensores de fugas: {count}",
      "smoke": "detectores de humo/gas/CO: {count}",
      "freezer": "termómetros de congelador: {count}",
      "fridge": "termómetros de nevera: {count}",
      "doors": "sensores de puerta/ventana: {count}",
      "garage": "puertas de garaje: {count}",
      "problem": "sensores de avería de electrodomésticos: {count}"
    },
    "words": {
      "not_seen_yet": "Ahora no están en Home Assistant ({count}): {items}",
      "and_more": "y {count} más",
      "detected_smoke": "humo detectado",
      "detected_carbon_monoxide": "CO detectado",
      "detected_gas": "gas detectado"
    }
  },
  "pt": {
    "presets": {
      "alive": "Home Assistant online",
      "backups": "Cópias de segurança",
      "device_health": "Saúde dos dispositivos",
      "system_health": "Saúde do sistema",
      "zigbee": "Coordenador Zigbee"
    },
    "kinds": {
      "leak": "Fuga de água",
      "smoke": "Alarme de fumo, gás ou CO",
      "freezer": "Congelador demasiado quente",
      "fridge": "Frigorífico demasiado quente",
      "doors": "Porta ou janela esquecida aberta",
      "garage": "Porta da garagem esquecida aberta",
      "problem": "Eletrodoméstico reporta um problema"
    },
    "found": {
      "leak": "sensores de fugas: {count}",
      "smoke": "alarmes de fumo/gás/CO: {count}",
      "freezer": "termómetros de congelador: {count}",
      "fridge": "termómetros de frigorífico: {count}",
      "doors": "sensores de porta/janela: {count}",
      "garage": "portas de garagem: {count}",
      "problem": "sensores de problema de eletrodomésticos: {count}"
    },
    "words": {
      "not_seen_yet": "Neste momento não estão no Home Assistant ({count}): {items}",
      "and_more": "e mais {count}",
      "detected_smoke": "fumo detetado",
      "detected_carbon_monoxide": "CO detetado",
      "detected_gas": "gás detetado"
    }
  },
  "pt-BR": {
    "presets": {
      "alive": "Home Assistant online",
      "backups": "Backups",
      "device_health": "Saúde dos dispositivos",
      "system_health": "Saúde do sistema",
      "zigbee": "Coordenador Zigbee"
    },
    "kinds": {
      "leak": "Vazamento de água",
      "smoke": "Alarme de fumaça, gás ou CO",
      "freezer": "Freezer quente demais",
      "fridge": "Geladeira quente demais",
      "doors": "Porta ou janela esquecida aberta",
      "garage": "Porta da garagem esquecida aberta",
      "problem": "Aparelho informa um problema"
    },
    "found": {
      "leak": "sensores de vazamento: {count}",
      "smoke": "alarmes de fumaça/gás/CO: {count}",
      "freezer": "termômetros de freezer: {count}",
      "fridge": "termômetros de geladeira: {count}",
      "doors": "sensores de porta/janela: {count}",
      "garage": "portas de garagem: {count}",
      "problem": "sensores de problema de aparelhos: {count}"
    },
    "words": {
      "not_seen_yet": "Fora do Home Assistant no momento ({count}): {items}",
      "and_more": "e mais {count}",
      "detected_smoke": "fumaça detectada",
      "detected_carbon_monoxide": "CO detectado",
      "detected_gas": "gás detectado"
    }
  }
};
// END NAMES

function names(language: string | undefined): Names {
  const code = String(language ?? "en");
  const exact = Object.keys(NAMES).find((k) => k.toLowerCase() === code.toLowerCase());
  return NAMES[exact ?? code.split("-")[0] ?? "en"] ?? NAMES.en!;
}

/** Every language's name of each built-in check (an untouched one is any of them). */
const PRESET_DEFAULTS = new Map<string, Set<string>>();
/** Every language's default name of a suggested watch → its kind. */
const KIND_BY_NAME = new Map<string, string>();
for (const n of Object.values(NAMES)) {
  for (const [key, name] of Object.entries(n.presets)) {
    if (!PRESET_DEFAULTS.has(key)) PRESET_DEFAULTS.set(key, new Set());
    PRESET_DEFAULTS.get(key)!.add(name);
  }
  for (const [kind, name] of Object.entries(n.kinds)) KIND_BY_NAME.set(name, kind);
}

/** A built-in check's name in this language ("Prietaisų būklė"); null for an unknown key. */
export function presetName(key: string, language: string | undefined): string | null {
  return names(language).presets[key] ?? null;
}

/** A suggested watch's default name in this language ("Vandens nuotėkis"); null for an unknown kind. */
export function suggestionName(kind: string, language: string | undefined): string | null {
  return names(language).kinds[kind] ?? null;
}

/** "nuotėkio jutiklių: 3": what was found for a suggestion, in this language; null for an unknown kind. */
export function foundText(kind: string, count: number, language: string | undefined): string | null {
  return names(language).found[kind]?.replace("{count}", String(count)) ?? null;
}

/**
 * A watch's name as shown: a built-in check still under its default name, or a watch whose name is still a
 * suggestion's default (in any language), in this language; any other name as typed.
 */
export function watchDisplayName(w: Pick<WfWatch, "id" | "name" | "kind">, language: string | undefined): string {
  const id = String(w.id ?? "");
  const typed = String(w.name ?? "");
  const name = typed.trim();
  const preset = w.kind === "preset" || ((w.kind === undefined || w.kind === null) && PRESET_DEFAULTS.has(id));
  if (preset) {
    const defaults = PRESET_DEFAULTS.get(id);
    if (defaults && (!name || defaults.has(name))) return presetName(id, language) ?? typed;
    return typed || id;
  }
  const kind = KIND_BY_NAME.get(name);
  return (kind ? suggestionName(kind, language) : null) ?? (typed || id);
}

/** "Freezer thermometer, Garage freezer and 2 more" (the integration's describe.join_items: five, then how many). */
export function joinNames(list: readonly string[], language: string | undefined, limit = 5): string {
  const shown = list.slice(0, limit).join(", ");
  if (list.length <= limit) return shown;
  const more = names(language).words.and_more;
  return `${shown} ${more ? more.replace("{count}", String(list.length - limit)) : `+${list.length - limit}`}`;
}

/**
 * 0.7.1 QA: "Not in Home Assistant right now (1): Freezer thermometer" in the user's language, from the sensors the
 * watch waits for (`pending_sensors`); null when the integration didn't send them (its own sentence stands).
 */
export function notSeenYet(w: Pick<WfWatch, "pending" | "pending_sensors">, language: string | undefined): string | null {
  const list = (w.pending_sensors ?? []).filter((x): x is string => typeof x === "string" && !!x.trim());
  if (w.pending !== "not_seen_yet" || !list.length) return null;
  const say = names(language).words.not_seen_yet;
  return say ? say.replace("{count}", String(list.length)).replace("{items}", joinNames(list, language)) : null;
}

/** Binary sensors whose "on" Home Assistant words as a bare "Detected": the integration says what (describe.py). */
const DETECTED = new Set(["smoke", "carbon_monoxide", "gas"]);

/**
 * 0.7.1 QA: a held alarm's reading in the user's language ("wet", "uždaryta", "-2 °C", "smoke detected"), worded
 * here as the integration words it (describe.reading_word) but with the user's translations; null when nothing was
 * kept (an alarm kept before 0.7.1, a private sensor): the integration's word stands.
 */
export function readingWord(
  reading: WfReading | null | undefined,
  entityId: string,
  language: string | undefined,
  format: (entityId: string, state: string, hint: { domain?: string | undefined; device_class?: string | undefined }) => string,
): string | null {
  const state = reading?.state ?? "";
  const kind = reading?.kind ?? "";
  if (!state || !kind) return null;
  if (kind === "number") return reading?.unit ? `${state} ${reading.unit}` : state;
  if (kind !== "state") return state;
  const dc = reading?.device_class ?? "";
  if (reading?.domain === "binary_sensor" && state === "on" && DETECTED.has(dc)) return names(language).words[`detected_${dc}`] ?? null;
  const word = format(entityId, state, { domain: reading?.domain, device_class: dc || undefined });
  // A state as a word in a sentence: "Wet" → "wet"; "UV", "OK" stay (describe.lower_state).
  const two = word.slice(0, 2);
  return two === two.toLocaleUpperCase(language) && two !== two.toLocaleLowerCase(language) ? word : word.charAt(0).toLocaleLowerCase(language) + word.slice(1);
}

/** A held alarm's reading in the user's language, with Home Assistant's own state words (cant-check's HeldWord). */
export function heldWordFor(hass: HomeAssistant | undefined, language: string | undefined): (row: WfAlarmOffline) => string | null {
  return (row) => readingWord(row.reading, row.entity_id, language, (id, state, hint) => formatEntityStateWord(hass, id, state, hint));
}
