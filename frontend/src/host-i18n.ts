/*
 * Card texts for the machine Home Assistant runs on (integration 0.7): the Host tile, its dialog, its line in
 * Needs attention and its settings. Kept apart from i18n.ts (like gone-i18n.ts): a language missing a text falls
 * back to English instead of failing the build.
 */

import { clockOr } from "./format";
import { glueDict } from "./nbsp";

export interface HostStrings {
  /** The tile's title. */
  tile: string;
  title: string;
  cpu: string;
  ram: string;
  disk: string;
  memory: string;
  database: string;
  updated(ago: string): string;
  last24h: string;
  peak(pct: string, time: string): string;
  usedOf(used: string, total: string): string;
  freeOf(free: string, total: string): string;
  dbSize(size: string): string;
  alertFor(pct: string, time: string): string;
  alertAt(pct: string): string;
  alertDisk(pct: string, free: string): string;
  dbLimited(size: string, limit: string): string;
  alertsOff: string;
  overFor(time: string): string;
  overLimit: string;
  changeLimits: string;
  openInHa: string;
  noHistory: string;
  headDisk(pct: string): string;
  headCpu(pct: string): string;
  headMem(pct: string): string;
  headDb(size: string): string;
  /** QA: a problem names the limit it crossed ("over your 60% limit", "under your 2 GB free minimum"). */
  overYour(limit: string): string;
  underMin(min: string): string;
  free(size: string): string;
  cantRead: string;
  whyPermission: string;
  whyError: string;
  whyFirst: string;
  /** Screen readers: what the tile opens. */
  tileLabel(values: string): string;
  settingsTitle: string;
  settingsSub: string;
  settingsLead: string;
  enabled: string;
  alertAtWord: string;
  forWord: string;
  orUnderWord: string;
  gbFree: string;
  alertAboveWord: string;
  dbNow(size: string): string;
  /** QA batch 8: a database under a gigabyte, in words (never "0 GB"): "database under 1 GB". */
  underOneGb: string;
  notAvailable: string;
  notAvailableHow: string;
  addSystemMonitor: string;
}

const en: HostStrings = {
  tile: "Host",
  title: "Home Assistant host",
  cpu: "CPU",
  ram: "RAM",
  disk: "Disk",
  memory: "Memory",
  database: "Database",
  updated: (ago) => `updated ${ago}`,
  last24h: "24 h",
  peak: (pct, time) => `peak ${pct} at ${time}`,
  usedOf: (used, total) => `${used} of ${total} used`,
  freeOf: (free, total) => `${free} free of ${total}`,
  dbSize: (size) => `database ${size}`,
  alertFor: (pct, time) => `Alert at ≥ ${pct} for ${time}`,
  alertAt: (pct) => `Alert at ≥ ${pct}`,
  alertDisk: (pct, free) => `Alert at ≥ ${pct} or < ${free} free`,
  dbLimited: (size, limit) => `database ${size}, alert above ${limit}`,
  alertsOff: "Alerts off",
  overFor: (time) => `over the limit for ${time}`,
  overLimit: "Over its limit",
  changeLimits: "Change limits",
  openInHa: "Open in Home Assistant",
  noHistory: "No 24-hour history yet",
  headDisk: (pct) => `Disk ${pct} full`,
  headCpu: (pct) => `CPU at ${pct}`,
  headMem: (pct) => `Memory at ${pct}`,
  headDb: (size) => `Database ${size}`,
  free: (size) => `${size} free`,
  overYour: (limit) => `over your ${limit} limit`,
  underMin: (min) => `under your ${min} free minimum`,
  cantRead: "Can't read",
  whyPermission: "access refused",
  whyError: "trying again",
  whyFirst: "reading…",
  tileLabel: (values) => `Home Assistant host: ${values}. Details`,
  settingsTitle: "Host limits",
  settingsSub: "CPU, memory, disk and database",
  settingsLead: "Home Assistant reads these every minute and alerts through the System row in WatchFor.",
  enabled: "Alert when a limit is crossed",
  alertAtWord: "Alert at",
  forWord: "for",
  orUnderWord: "or under",
  gbFree: "GB free",
  alertAboveWord: "Alert above",
  dbNow: (size) => `now ${size}`,
  underOneGb: "under 1 GB",
  notAvailable: "Not available on this install",
  notAvailableHow: "Home Assistant reads these with psutil. Add the System Monitor integration, which installs it; WatchFor finds it within half an hour.",
  addSystemMonitor: "Add System Monitor",
};

const lt: Partial<HostStrings> = {
  tile: "Kompiuteris",
  title: "Home Assistant kompiuteris",
  disk: "Diskas",
  memory: "Atmintis",
  database: "Duomenų bazė",
  updated: (ago) => `atnaujinta ${ago}`,
  last24h: "24 val.",
  peak: (pct, time) => `daugiausia ${pct} ${time}`,
  usedOf: (used, total) => `naudojama ${used} iš ${total}`,
  freeOf: (free, total) => `laisva ${free} iš ${total}`,
  dbSize: (size) => `duomenų bazė ${size}`,
  alertFor: (pct, time) => `Įspėti, kai ≥ ${pct} ilgiau nei ${time}`,
  alertAt: (pct) => `Įspėti, kai ≥ ${pct}`,
  alertDisk: (pct, free) => `Įspėti, kai ≥ ${pct} arba laisva < ${free}`,
  dbLimited: (size, limit) => `duomenų bazė ${size}, įspėti, kai > ${limit}`,
  alertsOff: "Įspėjimai išjungti",
  overFor: (time) => `virš ribos jau ${time}`,
  overLimit: "Viršija ribą",
  changeLimits: "Keisti ribas",
  openInHa: "Atverti Home Assistant",
  noHistory: "24 val. istorijos dar nėra",
  headDisk: (pct) => `Diskas užpildytas ${pct}`,
  headCpu: (pct) => `Procesorius ${pct}`,
  headMem: (pct) => `Atmintis ${pct}`,
  headDb: (size) => `Duomenų bazė ${size}`,
  free: (size) => `laisva ${size}`,
  overYour: (limit) => `viršija jūsų ribą ${limit}`,
  underMin: (min) => `mažiau nei jūsų minimumas ${min} laisvos vietos`,
  cantRead: "Nenuskaityta",
  whyPermission: "prieiga atmesta",
  whyError: "bandoma vėl",
  whyFirst: "skaitoma…",
  tileLabel: (values) => `Home Assistant kompiuteris: ${values}. Išsamiau`,
  settingsTitle: "Kompiuterio ribos",
  settingsSub: "Procesorius, atmintis, diskas ir duomenų bazė",
  settingsLead: "Home Assistant juos nuskaito kas minutę ir įspėja per WatchFor eilutę Sistema.",
  enabled: "Įspėti, kai riba viršijama",
  alertAtWord: "Įspėti nuo",
  forWord: "jei trunka",
  orUnderWord: "arba kai laisva mažiau nei",
  gbFree: "GB",
  alertAboveWord: "Įspėti, kai daugiau nei",
  dbNow: (size) => `dabar ${size}`,
  underOneGb: "mažesnė nei 1 GB",
  notAvailable: "Šiame diegime nepasiekiama",
  notAvailableHow: "Home Assistant šiuos skaičius nuskaito per psutil. Pridėkite integraciją System Monitor (ji jį įdiegia); WatchFor jį ras per pusvalandį.",
  addSystemMonitor: "Pridėti System Monitor",
};

const de: Partial<HostStrings> = {
  tile: "Host",
  title: "Home Assistant-Host",
  disk: "Datenträger",
  memory: "Arbeitsspeicher",
  database: "Datenbank",
  updated: (ago) => `aktualisiert ${ago}`,
  last24h: "24 Std.",
  peak: (pct, time) => `Spitze ${pct} ${clockOr(time, "um", "am")}`,
  usedOf: (used, total) => `${used} von ${total} belegt`,
  freeOf: (free, total) => `${free} von ${total} frei`,
  dbSize: (size) => `Datenbank ${size}`,
  alertFor: (pct, time) => `Warnung ab ${pct} für ${time}`,
  alertAt: (pct) => `Warnung ab ${pct}`,
  alertDisk: (pct, free) => `Warnung ab ${pct} oder unter ${free} frei`,
  dbLimited: (size, limit) => `Datenbank ${size}, Warnung über ${limit}`,
  alertsOff: "Warnungen aus",
  overFor: (time) => `seit ${time} über der Grenze`,
  overLimit: "Über der Grenze",
  changeLimits: "Grenzen ändern",
  openInHa: "In Home Assistant öffnen",
  noHistory: "Noch kein 24-Stunden-Verlauf",
  headDisk: (pct) => `Datenträger zu ${pct} voll`,
  headCpu: (pct) => `CPU bei ${pct}`,
  headMem: (pct) => `Arbeitsspeicher bei ${pct}`,
  headDb: (size) => `Datenbank ${size}`,
  free: (size) => `${size} frei`,
  overYour: (limit) => `über deiner Grenze von ${limit}`,
  underMin: (min) => `unter deinem Minimum von ${min} frei`,
  cantRead: "Nicht lesbar",
  whyPermission: "Zugriff verweigert",
  whyError: "neuer Versuch läuft",
  whyFirst: "wird gelesen…",
  tileLabel: (values) => `Home Assistant-Host: ${values}. Details`,
  settingsTitle: "Grenzen des Hosts",
  settingsSub: "CPU, Arbeitsspeicher, Datenträger und Datenbank",
  settingsLead: "Home Assistant liest sie jede Minute und warnt über die Zeile System in WatchFor.",
  enabled: "Warnen, wenn eine Grenze überschritten wird",
  alertAtWord: "Warnen ab",
  forWord: "für",
  orUnderWord: "oder unter",
  gbFree: "GB frei",
  alertAboveWord: "Warnen über",
  dbNow: (size) => `jetzt ${size}`,
  underOneGb: "unter 1 GB",
  notAvailable: "Auf dieser Installation nicht verfügbar",
  notAvailableHow: "Home Assistant liest diese Werte mit psutil. Füge die Integration System Monitor hinzu, sie installiert es; WatchFor findet es innerhalb einer halben Stunde.",
  addSystemMonitor: "System Monitor hinzufügen",
};

const nl: Partial<HostStrings> = {
  tile: "Host",
  title: "Home Assistant-host",
  disk: "Schijf",
  memory: "Geheugen",
  database: "Database",
  updated: (ago) => `bijgewerkt ${ago}`,
  last24h: "24 u",
  peak: (pct, time) => `piek ${pct} ${clockOr(time, "om", "op")}`,
  usedOf: (used, total) => `${used} van ${total} in gebruik`,
  freeOf: (free, total) => `${free} vrij van ${total}`,
  dbSize: (size) => `database ${size}`,
  alertFor: (pct, time) => `Melding bij ≥ ${pct} gedurende ${time}`,
  alertAt: (pct) => `Melding bij ≥ ${pct}`,
  alertDisk: (pct, free) => `Melding bij ≥ ${pct} of < ${free} vrij`,
  dbLimited: (size, limit) => `database ${size}, melding boven ${limit}`,
  alertsOff: "Meldingen uit",
  overFor: (time) => `al ${time} boven de grens`,
  overLimit: "Boven de grens",
  changeLimits: "Grenzen wijzigen",
  openInHa: "Openen in Home Assistant",
  noHistory: "Nog geen geschiedenis van 24 uur",
  headDisk: (pct) => `Schijf ${pct} vol`,
  headCpu: (pct) => `CPU op ${pct}`,
  headMem: (pct) => `Geheugen op ${pct}`,
  headDb: (size) => `Database ${size}`,
  free: (size) => `${size} vrij`,
  overYour: (limit) => `boven je grens van ${limit}`,
  underMin: (min) => `onder je minimum van ${min} vrij`,
  cantRead: "Niet te lezen",
  whyPermission: "toegang geweigerd",
  whyError: "nieuwe poging",
  whyFirst: "wordt gelezen…",
  tileLabel: (values) => `Home Assistant-host: ${values}. Details`,
  settingsTitle: "Grenzen van de host",
  settingsSub: "CPU, geheugen, schijf en database",
  settingsLead: "Home Assistant leest ze elke minuut en meldt via de rij Systeem in WatchFor.",
  enabled: "Melden als een grens wordt overschreden",
  alertAtWord: "Melding bij",
  forWord: "gedurende",
  orUnderWord: "of onder",
  gbFree: "GB vrij",
  alertAboveWord: "Melding boven",
  dbNow: (size) => `nu ${size}`,
  underOneGb: "kleiner dan 1 GB",
  notAvailable: "Niet beschikbaar op deze installatie",
  notAvailableHow: "Home Assistant leest deze met psutil. Voeg de integratie System Monitor toe, die het installeert; WatchFor vindt het binnen een half uur.",
  addSystemMonitor: "System Monitor toevoegen",
};

const fr: Partial<HostStrings> = {
  tile: "Hôte",
  title: "Hôte Home Assistant",
  disk: "Disque",
  memory: "Mémoire",
  database: "Base de données",
  updated: (ago) => `mis à jour ${ago}`,
  last24h: "24 h",
  peak: (pct, time) => `pic ${pct} ${clockOr(time, "à", "le")}`,
  usedOf: (used, total) => `${used} utilisés sur ${total}`,
  freeOf: (free, total) => `${free} libres sur ${total}`,
  dbSize: (size) => `base de données ${size}`,
  alertFor: (pct, time) => `Alerte à ≥ ${pct} pendant ${time}`,
  alertAt: (pct) => `Alerte à ≥ ${pct}`,
  alertDisk: (pct, free) => `Alerte à ≥ ${pct} ou < ${free} libres`,
  dbLimited: (size, limit) => `base de données ${size}, alerte au-delà de ${limit}`,
  alertsOff: "Alertes désactivées",
  overFor: (time) => `au-delà de la limite depuis ${time}`,
  overLimit: "Au-delà de sa limite",
  changeLimits: "Modifier les limites",
  openInHa: "Ouvrir dans Home Assistant",
  noHistory: "Pas encore d'historique sur 24 heures",
  headDisk: (pct) => `Disque plein à ${pct}`,
  headCpu: (pct) => `Processeur à ${pct}`,
  headMem: (pct) => `Mémoire à ${pct}`,
  headDb: (size) => `Base de données ${size}`,
  free: (size) => `${size} libres`,
  overYour: (limit) => `au-delà de votre limite de ${limit}`,
  underMin: (min) => `sous votre minimum de ${min} libres`,
  cantRead: "Illisible",
  whyPermission: "accès refusé",
  whyError: "nouvel essai en cours",
  whyFirst: "lecture…",
  tileLabel: (values) => `Hôte Home Assistant : ${values}. Détails`,
  settingsTitle: "Limites de l'hôte",
  settingsSub: "Processeur, mémoire, disque et base de données",
  settingsLead: "Home Assistant les lit chaque minute et alerte via la ligne Système de WatchFor.",
  enabled: "Alerter quand une limite est dépassée",
  alertAtWord: "Alerte à",
  forWord: "pendant",
  orUnderWord: "ou sous",
  gbFree: "GB libres",
  alertAboveWord: "Alerte au-delà de",
  dbNow: (size) => `actuellement ${size}`,
  underOneGb: "inférieure à 1 GB",
  notAvailable: "Indisponible sur cette installation",
  notAvailableHow: "Home Assistant lit ces valeurs avec psutil. Ajoutez l'intégration System Monitor, qui l'installe ; WatchFor le trouve en une demi-heure.",
  addSystemMonitor: "Ajouter System Monitor",
};

const pl: Partial<HostStrings> = {
  tile: "Host",
  title: "Host Home Assistant",
  disk: "Dysk",
  memory: "Pamięć",
  database: "Baza danych",
  updated: (ago) => `zaktualizowano ${ago}`,
  last24h: "24 h",
  peak: (pct, time) => `szczyt ${pct} ${clockOr(time, "o", "")}`,
  usedOf: (used, total) => `zajęte ${used} z ${total}`,
  freeOf: (free, total) => `wolne ${free} z ${total}`,
  dbSize: (size) => `baza danych ${size}`,
  alertFor: (pct, time) => `Alert przy ≥ ${pct} przez ${time}`,
  alertAt: (pct) => `Alert przy ≥ ${pct}`,
  alertDisk: (pct, free) => `Alert przy ≥ ${pct} lub < ${free} wolnego`,
  dbLimited: (size, limit) => `baza danych ${size}, alert powyżej ${limit}`,
  alertsOff: "Alerty wyłączone",
  overFor: (time) => `ponad limitem od ${time}`,
  overLimit: "Ponad limitem",
  changeLimits: "Zmień limity",
  openInHa: "Otwórz w Home Assistant",
  noHistory: "Brak jeszcze historii z 24 godzin",
  headDisk: (pct) => `Dysk zajęty w ${pct}`,
  headCpu: (pct) => `Procesor na ${pct}`,
  headMem: (pct) => `Pamięć na ${pct}`,
  headDb: (size) => `Baza danych ${size}`,
  free: (size) => `wolne ${size}`,
  overYour: (limit) => `ponad Twój limit ${limit}`,
  underMin: (min) => `poniżej Twojego minimum ${min} wolnego miejsca`,
  cantRead: "Brak odczytu",
  whyPermission: "odmowa dostępu",
  whyError: "ponowna próba",
  whyFirst: "odczyt…",
  tileLabel: (values) => `Host Home Assistant: ${values}. Szczegóły`,
  settingsTitle: "Limity hosta",
  settingsSub: "Procesor, pamięć, dysk i baza danych",
  settingsLead: "Home Assistant odczytuje je co minutę i alarmuje przez wiersz System w WatchFor.",
  enabled: "Alarmuj po przekroczeniu limitu",
  alertAtWord: "Alert przy",
  forWord: "przez",
  orUnderWord: "lub poniżej",
  gbFree: "GB wolnego",
  alertAboveWord: "Alert powyżej",
  dbNow: (size) => `teraz ${size}`,
  underOneGb: "poniżej 1 GB",
  notAvailable: "Niedostępne w tej instalacji",
  notAvailableHow: "Home Assistant odczytuje je przez psutil. Dodaj integrację System Monitor, która go instaluje; WatchFor znajdzie go w ciągu pół godziny.",
  addSystemMonitor: "Dodaj System Monitor",
};

const es: Partial<HostStrings> = {
  tile: "Host",
  title: "Host de Home Assistant",
  disk: "Disco",
  memory: "Memoria",
  database: "Base de datos",
  updated: (ago) => `actualizado ${ago}`,
  last24h: "24 h",
  peak: (pct, time) => `pico ${pct} ${clockOr(time, "a las", "el")}`,
  usedOf: (used, total) => `${used} de ${total} en uso`,
  freeOf: (free, total) => `${free} libres de ${total}`,
  dbSize: (size) => `base de datos ${size}`,
  alertFor: (pct, time) => `Alerta a ≥ ${pct} durante ${time}`,
  alertAt: (pct) => `Alerta a ≥ ${pct}`,
  alertDisk: (pct, free) => `Alerta a ≥ ${pct} o < ${free} libres`,
  dbLimited: (size, limit) => `base de datos ${size}, alerta por encima de ${limit}`,
  alertsOff: "Alertas desactivadas",
  overFor: (time) => `por encima del límite desde hace ${time}`,
  overLimit: "Por encima de su límite",
  changeLimits: "Cambiar límites",
  openInHa: "Abrir en Home Assistant",
  noHistory: "Aún no hay historial de 24 horas",
  headDisk: (pct) => `Disco al ${pct}`,
  headCpu: (pct) => `CPU al ${pct}`,
  headMem: (pct) => `Memoria al ${pct}`,
  headDb: (size) => `Base de datos de ${size}`,
  free: (size) => `${size} libres`,
  overYour: (limit) => `por encima de tu límite del ${limit}`,
  underMin: (min) => `por debajo de tu mínimo de ${min} libres`,
  cantRead: "Sin lectura",
  whyPermission: "acceso denegado",
  whyError: "reintentando",
  whyFirst: "leyendo…",
  tileLabel: (values) => `Host de Home Assistant: ${values}. Detalles`,
  settingsTitle: "Límites del host",
  settingsSub: "CPU, memoria, disco y base de datos",
  settingsLead: "Home Assistant los lee cada minuto y avisa por la fila Sistema de WatchFor.",
  enabled: "Avisar cuando se supere un límite",
  alertAtWord: "Alerta a",
  forWord: "durante",
  orUnderWord: "o por debajo de",
  gbFree: "GB libres",
  alertAboveWord: "Alerta por encima de",
  dbNow: (size) => `ahora ${size}`,
  underOneGb: "menos de 1 GB",
  notAvailable: "No disponible en esta instalación",
  notAvailableHow: "Home Assistant los lee con psutil. Añade la integración System Monitor, que lo instala; WatchFor lo encuentra en media hora.",
  addSystemMonitor: "Añadir System Monitor",
};

const pt: Partial<HostStrings> = {
  tile: "Anfitrião",
  title: "Anfitrião do Home Assistant",
  disk: "Disco",
  memory: "Memória",
  database: "Base de dados",
  updated: (ago) => `atualizado ${ago}`,
  last24h: "24 h",
  peak: (pct, time) => `pico ${pct} ${clockOr(time, "às", "a")}`,
  usedOf: (used, total) => `${used} de ${total} em uso`,
  freeOf: (free, total) => `${free} livres de ${total}`,
  dbSize: (size) => `base de dados ${size}`,
  alertFor: (pct, time) => `Alerta a ≥ ${pct} durante ${time}`,
  alertAt: (pct) => `Alerta a ≥ ${pct}`,
  alertDisk: (pct, free) => `Alerta a ≥ ${pct} ou < ${free} livres`,
  dbLimited: (size, limit) => `base de dados ${size}, alerta acima de ${limit}`,
  alertsOff: "Alertas desligados",
  overFor: (time) => `acima do limite há ${time}`,
  overLimit: "Acima do limite",
  changeLimits: "Alterar limites",
  openInHa: "Abrir no Home Assistant",
  noHistory: "Ainda sem histórico de 24 horas",
  headDisk: (pct) => `Disco a ${pct}`,
  headCpu: (pct) => `CPU a ${pct}`,
  headMem: (pct) => `Memória a ${pct}`,
  headDb: (size) => `Base de dados com ${size}`,
  free: (size) => `${size} livres`,
  overYour: (limit) => `acima do seu limite de ${limit}`,
  underMin: (min) => `abaixo do seu mínimo de ${min} livres`,
  cantRead: "Sem leitura",
  whyPermission: "acesso recusado",
  whyError: "a tentar de novo",
  whyFirst: "a ler…",
  tileLabel: (values) => `Anfitrião do Home Assistant: ${values}. Detalhes`,
  settingsTitle: "Limites do anfitrião",
  settingsSub: "CPU, memória, disco e base de dados",
  settingsLead: "O Home Assistant lê-os a cada minuto e alerta pela linha Sistema do WatchFor.",
  enabled: "Alertar quando um limite é ultrapassado",
  alertAtWord: "Alerta a",
  forWord: "durante",
  orUnderWord: "ou abaixo de",
  gbFree: "GB livres",
  alertAboveWord: "Alerta acima de",
  dbNow: (size) => `agora ${size}`,
  underOneGb: "menos de 1 GB",
  notAvailable: "Indisponível nesta instalação",
  notAvailableHow: "O Home Assistant lê estes valores com psutil. Adicione a integração System Monitor, que o instala; o WatchFor encontra-o em meia hora.",
  addSystemMonitor: "Adicionar System Monitor",
};

const ptBR: Partial<HostStrings> = {
  ...pt,
  tile: "Host",
  title: "Host do Home Assistant",
  peak: (pct, time) => `pico ${pct} ${clockOr(time, "às", "em")}`,
  database: "Banco de dados",
  dbSize: (size) => `banco de dados ${size}`,
  alertFor: (pct, time) => `Alerta em ≥ ${pct} por ${time}`,
  alertAt: (pct) => `Alerta em ≥ ${pct}`,
  alertDisk: (pct, free) => `Alerta em ≥ ${pct} ou < ${free} livres`,
  dbLimited: (size, limit) => `banco de dados ${size}, alerta acima de ${limit}`,
  overFor: (time) => `acima do limite há ${time}`,
  headDisk: (pct) => `Disco em ${pct}`,
  headCpu: (pct) => `CPU em ${pct}`,
  headMem: (pct) => `Memória em ${pct}`,
  headDb: (size) => `Banco de dados com ${size}`,
  overYour: (limit) => `acima do seu limite de ${limit}`,
  underMin: (min) => `abaixo do seu mínimo de ${min} livres`,
  whyError: "tentando de novo",
  whyFirst: "lendo…",
  tileLabel: (values) => `Host do Home Assistant: ${values}. Detalhes`,
  settingsTitle: "Limites do host",
  settingsSub: "CPU, memória, disco e banco de dados",
  settingsLead: "O Home Assistant lê esses valores a cada minuto e alerta pela linha Sistema do WatchFor.",
  alertAtWord: "Alerta em",
  forWord: "por",
  notAvailable: "Indisponível nesta instalação",
  notAvailableHow: "O Home Assistant lê esses valores com psutil. Adicione a integração System Monitor, que o instala; o WatchFor o encontra em meia hora.",
};

const LANGS: Record<string, Partial<HostStrings>> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

/** The texts in `language` (base language, then English, key by key). */

/** Each language's texts over English's, every count in them joined to its unit (nbsp.ts), made once. */
const glued = new Map<object, HostStrings>();
export function hostStrings(language: string | undefined): HostStrings {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(LANGS).find((k) => k.toLowerCase() === code);
  const base = LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en;
  let g = glued.get(base);
  if (!g) {
    g = glueDict({ ...en, ...base });
    glued.set(base, g);
  }
  return g;
}

/** Every language's texts, for the tests (same keys as English). */
export const HOST_LANGS = LANGS;
