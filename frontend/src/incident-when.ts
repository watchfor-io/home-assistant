/*
 * When an incident in a dialog's Recent incidents happened, in one phrase (QA 3; 0.7.3, owner's B1): a closed one
 * "opened 1 h ago · lasted 59 min", an open one "open for 25 min" (as a closed one's "lasted"), its start on hover.
 */

import { compactDuration, relativeTime, toMillis } from "./format";
import { goneStrings } from "./gone-i18n";
import { heroWords } from "./hero-words";
import { strings } from "./i18n";

export function incidentWhen(
  startedAt: string | number | null | undefined,
  resolvedAt: string | number | null | undefined,
  now: number,
  lang: string,
  open = false,
): { open: boolean; text: string } {
  const t = strings(lang);
  const hw = heroWords(lang);
  const start = toMillis(startedAt ?? null);
  const end = toMillis(resolvedAt ?? null);
  const dur = start !== null ? compactDuration(start, end ?? now, t.durUnits) : null;
  if (open || (start !== null && end === null)) return { open: true, text: dur ? hw.openFor(dur) : goneStrings(lang).openNow };
  const when = relativeTime(startedAt ?? null, now, t);
  return { open: false, text: [when ? hw.opened(when) : null, dur ? hw.lasted(dur) : null].filter(Boolean).join(" · ") };
}
